import unittest
from datetime import datetime, timedelta
from urllib.error import HTTPError
from unittest.mock import patch

import scan
from radar import CN, ROOT, read


class Discovery(unittest.TestCase):
    def setUp(self):
        self.src = dict(bank="测试行", domain="example.org", channel="银行官网", scope="detail",
                        url="https://www.example.org/rules.html")
        self.offer = dict(id="one", bank=self.src["bank"], url=self.src["url"],
                          end="2099-12-31", checked_at="2025-12-01T00:00:00+08:00")
        self.text = "<title>银行卡支付优惠活动</title>" + "本页公开活动细则" * 10

    def run_scan(self, fetch=None, previous=None, **kwargs):
        args = dict(delay=0, permit=lambda *_: True, offers=[self.offer])
        args.update(kwargs)
        return scan.scan([self.src], previous or {}, fetch=fetch or (lambda *_: self.text), **args)

    def test_registry_has_explicit_provenance(self):
        sources = read(ROOT / "sources.json")
        channels = read(ROOT / "channels.json")
        names = {item["channel"] for item in channels}
        self.assertEqual(len(sources), len({x["url"] for x in sources}))
        for item in sources:
            self.assertTrue(scan.allowed(item["url"], item["domain"]))
            self.assertIn(item["channel"], names)
            self.assertIn(item["scope"], {"directory", "share", "detail"})
            self.assertNotRegex(item["url"], r"(?i)(referrer|cookie|password|token|email|phone|userId|trackCode)=")

    def test_withdrawal_is_sticky_until_rechecked(self):
        def not_found(url, domain):
            raise HTTPError(url, 410, "Gone", {}, None)

        first = self.run_scan()
        self.assertFalse(first["offer_checks"][0]["review_required"])
        gone = self.run_scan(not_found, first)
        self.assertEqual(gone["offer_checks"][0]["reason"], "http_410")
        self.assertTrue(self.run_scan(previous=gone)["offer_checks"][0]["review_required"])
        self.offer["checked_at"] = (datetime.now(CN) + timedelta(minutes=1)).isoformat()
        self.assertFalse(self.run_scan(previous=gone)["offer_checks"][0]["review_required"])

    def test_change_after_outage_and_no_silent_autoapproval(self):
        first = self.run_scan()
        denied = self.run_scan(previous=first, permit=lambda *_: False)
        self.assertEqual(denied["coverage"]["read"], 0)
        self.assertEqual(denied["sources"][0]["digest"], first["sources"][0]["digest"])
        self.text += "名额调整"
        changed = self.run_scan(previous=denied)
        evidence = changed["offer_checks"][0]
        self.assertTrue(evidence["changed"])
        self.assertTrue(evidence["review_required"])
        self.assertEqual(evidence["reason"], "page_changed")
        self.assertNotIn("checked_at", evidence)
        self.assertEqual(self.offer["checked_at"], "2025-12-01T00:00:00+08:00")
        self.assertTrue(all(r["status"] == "unverified" for r in changed["leads"]))
        self.assertNotIn("本页公开活动细则", str(changed))

    def test_false_success_and_robots_denial(self):
        for body in ("<script>var s='优惠活动'</script>", "<title>访问受限</title>" + self.text,
                     "<title>活动已结束</title>", "<title>优惠活动</title>"):
            self.assertEqual(self.run_scan(lambda *_: body)["coverage"]["read"], 0)
        with patch("scan.request", return_value="User-agent: *\nDisallow: /rules"):
            result = self.run_scan(lambda *_: self.fail("should not request"), permit=scan.robots_allowed)
            self.assertEqual(result["sources"][0]["status"], "robots_or_access_unconfirmed")

    def test_robots_scope_wildcards_and_bad_files(self):
        for rules in ("\ufeffUser-agent: *\nAllow: /\nDisallow: /*.html$",
                      "User-agent: *\nDisallow: /ru*es",
                      "User-agent: Other\nAllow: / User-agent: *\nDisallow: /",
                      "<html>访问验证</html>"):
            with self.subTest(rules=rules), patch("scan.request", return_value=rules):
                self.assertFalse(scan.robots_allowed(self.src["url"], self.src["domain"], {}))
        with patch("scan.request", return_value="User-agent: *\nDisallow: /private/*"):
            self.assertTrue(scan.robots_allowed(self.src["url"], self.src["domain"], {}))

    def test_robots_redirect_denial_and_404_are_distinct(self):
        for code in (302, 401, 403, 404, 503):
            error = HTTPError(self.src["url"], code, "Robots test", {}, None)
            with self.subTest(code=code), patch("scan.request", side_effect=error):
                allowed = scan.robots_allowed(self.src["url"], self.src["domain"], {})
                self.assertEqual(allowed, code == 404)

    def test_transport_stops_at_redirect_and_rejects_unregistered_host(self):
        handler = scan.NoRedirect()
        target = "https://outside.invalid/"
        self.assertIsNone(handler.redirect_request(None, None, 302, "Moved", {}, target))
        for url in (target, "http://example.org/", "https://example.org:8080/",
                    "https://example.org:bad/", "https://example.org.evil.invalid/",
                    "https://a@example.org/", "https://example.org@other.invalid/"):
            with self.subTest(url=url), patch("scan.urllib.request.build_opener") as opener:
                with self.assertRaises(ValueError):
                    scan.request(url, self.src["domain"])
                opener.assert_not_called()

    def test_rule_page_transport_error_does_not_prove_withdrawal(self):
        for code in (302, 403, 429, 500):
            def blocked(url, domain):
                raise HTTPError(url, code, "Unavailable", {}, None)
            result = self.run_scan(blocked)
            self.assertFalse(result["offer_checks"][0]["review_required"])
            self.assertEqual(result["coverage"]["read"], 0)

    def test_budget_and_rate_limit(self):
        zero = self.run_scan(lambda *_: self.fail("should not request"), budget=0)
        self.assertEqual(zero["coverage"]["attempted"], 0)
        self.assertEqual(zero["coverage"]["skipped"], 1)

        def throttled(url, domain):
            raise HTTPError(url, 429, "Slow down", {}, None)

        self.offer["url"] = "https://www.example.org/another.html"
        result = self.run_scan(throttled)
        self.assertEqual(result["coverage"]["attempted"], 1)
        self.assertEqual(result["coverage"]["skipped"], 1)

    def test_only_registered_anonymous_rules_can_be_added(self):
        self.offer.update(url="https://www.example.org/another.html")
        offers = [self.offer, dict(self.offer, id="two"),
                  dict(self.offer, id="three", url="https://unknown.org/x.html"),
                  dict(self.offer, id="four", url="https://www.example.org/a?token=test")]
        result = self.run_scan(offers=offers)
        self.assertEqual(result["coverage"]["attempted"], 2)
        self.assertNotIn("token=test", str(result))
        self.assertEqual([r["status"] for r in result["offer_checks"]],
                         ["read", "read", "not_scanned", "not_scanned"])
        self.assertEqual(sorted(r.get("related_offers", []) for r in result["leads"]),
                         [[], ["one", "two"]])

    def test_partner_mentions_and_official_account_links_are_not_direct_reads(self):
        self.text += '使用支付宝或微信支付<a href="https://mp.weixin.qq.com/s/abcd1234Abcd1234">公众号活动</a>'
        self.text += '<a href="https://mp.weixin.qq.com/s/share?token=private">不要记录</a>'
        result = self.run_scan(channels=read(ROOT / "channels.json"))
        for row in result["channels"]:
            if row["channel"] in {"微信支付", "支付宝", "微信公众号"}:
                self.assertEqual(row["partner_hits"], 1)
                self.assertEqual(row["read"], 0)
        self.assertNotIn("token", str(result))

    def test_mirrors_keep_all_public_links(self):
        a = "https://www3.ccb.com/chn/2099-01/01/article_123.shtml"
        b = a.replace("www3.", "m.")
        lead = dict(title="测试活动", url=a, first_seen="2026-01-01", last_seen="2026-02-03")
        items = scan.merge_leads([lead, dict(lead, url=b, first_seen="2026-02-01")], {b: ["known"]})
        self.assertEqual(list(items), [b])
        self.assertEqual(items[b]["alternate_urls"], [a])
        self.assertEqual(items[b]["first_seen"], lead["first_seen"])
        self.assertEqual(items[b]["related_offers"], ["known"])

    def test_only_payment_related_platform_links(self):
        html = ('<a href="/food-delivery/new">会员新店返现活动</a>'
                '<a href="/hotel/travel">美团周末演唱会活动</a>'
                '<a href="/hotel/city?token=secret">酒店支付活动</a>'
                '<a href="/2014-11/af.htm">历史银行卡优惠活动</a>')
        _, links = scan.candidates(html, "https://source.meituan.com/activities", "meituan.com")
        self.assertEqual(list(links), ["https://source.meituan.com/food-delivery/new"])


if __name__ == "__main__":
    unittest.main()
