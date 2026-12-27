"""Rate-limited public discovery. Page reads cannot verify an offer or renew its date."""
import argparse
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from fnmatch import fnmatchcase
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from radar import ROOT, CN, read

AGENT = "BankCardRadar/1.0 (+https://github.com/Seth1989666/Bank-Card-Radar)"
KEYWORDS = re.compile(r"优惠|活动|权益|开卡|新客|领券|立减|满减|积分|返现|返刷卡金|年费|达标|联名卡|支付|返利|首绑|好礼|随机减|折扣|减\d+元")
BANNED = re.compile(r"登录|注册|身份证|账户查询|立即申请|下载App|安全中心|个人网银|联系我们|客户服务|忘记密码|验证码|消费者权益保护|联名卡产品|更多优惠|^优惠资讯|贷款|保险|透支转账|联名卡\s*>")
GATE = re.compile(r"captcha|访问验证|访问受限|安全验证|人机验证|访问被拒|access denied|forbidden|浏览器不兼容|环境异常|just a moment|请先登录|^登录", re.I)
GONE = re.compile(r"^(?:404\b|页面不存在|该页面已删除|该活动已下线|本活动已结束|活动已结束|页面已失效|链接已过期|该内容已被发布者删除)")
WECHAT = re.compile(r"https://mp\.weixin\.qq\.com/s/[a-zA-Z0-9_-]{15,40}\Z")
TIMEOUT = 8
CAP = 2_000_000


def allowed(url, domain):
    try:
        p = urlsplit(url)
        host = p.hostname or ""
        return (p.scheme == "https" and p.username is None and p.password is None
                and p.port in (None, 443) and bool(re.fullmatch(r"[a-z0-9.-]+", host))
                and (host == domain or host.endswith("." + domain)))
    except ValueError:
        return False


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, domain):
    if not allowed(url, domain):
        raise ValueError("outside registered domain")
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,text/plain"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=TIMEOUT) as res:
        if not res.headers.get_content_type().startswith("text/"):
            raise ValueError("non-text source")
        data = res.read(CAP + 1)
        if len(data) > CAP:
            raise ValueError("response too large")
        declared = re.search(rb'charset\s*=\s*["\x27]?([a-zA-Z0-9_-]+)', data[:4096], re.I)
        enc = res.headers.get_content_charset() or (declared[1].decode() if declared else "utf-8")
        if enc.lower() in ("gb2312", "gbk", "gb_2312-80"):
            enc = "gb18030"
        return data.decode(enc, errors="replace")


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.text, self.title = [], [], []
        self.a = None
        self.label = []
        self.skip = 0
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        if not self.skip and tag == "title":
            self.in_title = True
        if not self.skip and tag == "a":
            d = dict(attrs)
            self.a = d.get("href")
            self.label = [d.get("title") or ""]

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)
            if self.a:
                self.label.append(data)
            if self.in_title:
                self.title.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.a is not None:
            self.links.append((self.a, " ".join(self.label)))
            self.a = None


def parse(html, url, domain):
    p = Page()
    p.feed(html)
    result = {}
    wechat = set()
    for href, label in p.links:
        if WECHAT.fullmatch(href):
            wechat.add(href)
            continue
        title = " ".join(label.replace("\u200d", "").split())
        words = title.split()
        if len(words) % 2 == 0 and words[:len(words)//2] == words[len(words)//2:]:
            title = " ".join(words[:len(words)//2])
        if not (5 < len(title) <= 110 and KEYWORDS.search(title)) or BANNED.search(title):
            continue
        try:
            dest = urlsplit(urljoin(url, href))
        except ValueError:
            continue
        # Never copy parameters from an unreviewed link. Only fixed public paths.
        if dest.query or dest.fragment or not allowed(dest.geturl(), domain):
            continue
        path = dest.path
        if dest.hostname == "source.meituan.com":
            if not re.fullmatch(r"/[\w-]+/[\w-]+", path) or not re.search("银行|支付|立减|满减|返现|领券|折起|信用卡|借记卡", title):
                continue
        elif not (path.lower().endswith((".html", ".htm", ".shtml", ".jsp"))
                  or (domain == "cgbchina.com.cn" and re.fullmatch(r"/Info/\d+", path))):
            continue
        target = urlunsplit(("https", dest.hostname, path, "", ""))
        # Old archive folders are poor discovery targets. This is not an expiry inference.
        marker = re.search(r"/(20\d\d)(?:-?\d{2})/", path)
        if marker and int(marker[1]) < datetime.now(CN).year - 1:
            continue
        if target != url and target.isascii():
            result[target] = title[:80]
    normalized = " ".join(" ".join(p.text).split())
    title = " ".join(" ".join(p.title).split())
    digest = hashlib.sha256(normalized.encode()).hexdigest()
    return digest, result, normalized, title, sorted(wechat)[:10]


def candidates(html, url, domain):
    return parse(html, url, domain)[:2]


def robots_url(url):
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}/robots.txt"


class PublicRules(RobotFileParser):
    """Conservative supplement for wildcards and broad Allow before Disallow."""

    def parse(self, lines):
        super().parse(lines)
        self.denied = []
        applicable = False
        consecutive_agents = False
        for line in lines:
            instruction = line.split("#", 1)[0].strip()
            if not instruction:
                continue
            key, _, value = instruction.partition(":")
            key, value = key.lower().strip(), value.strip()
            if key == "user-agent":
                if not consecutive_agents:
                    applicable = False
                applicable |= value.lower() in {"*", AGENT.split("/")[0].lower()}
                consecutive_agents = True
                continue
            consecutive_agents = False
            if applicable and key == "disallow" and value:
                pattern = unquote(value).replace("[", "[[]").replace("?", "[?]")
                self.denied.append(pattern[:-1] if pattern.endswith("$") else pattern + "*")

    def can_fetch(self, useragent, url):
        parts = urlsplit(url)
        target = unquote(parts.path or "/") + ("?" + unquote(parts.query) if parts.query else "")
        return super().can_fetch(useragent, url) and not any(fnmatchcase(target, pat) for pat in self.denied)


def robots_allowed(url, domain, cache):
    root = robots_url(url)
    if root not in cache:
        rp = PublicRules()
        try:
            rules = request(root, domain).lstrip("\ufeff")
            if re.search(r"(?im)^[ \t]*(?:allow|disallow|user-agent)[ \t]*:[^#\n\r]*[ \t]+user-agent[ \t]*:", rules):
                raise ValueError("ambiguous robots groups")
            if "<html" in rules.lower() or GATE.search(rules[:100]):
                raise ValueError("access page instead of robots")
            rp.parse(rules.splitlines())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                rp.parse([])
            elif e.code == 429:
                cache[root] = None
                raise
            else:
                rp = None
        except (OSError, ValueError, LookupError, HTTPException):
            rp = None
        cache[root] = rp
    rp = cache[root]
    return bool(rp and rp.can_fetch(AGENT, url))


def observe(src, previous, channels, fetch, now):
    url, domain = src["url"], src["domain"]
    html = fetch(url, domain)
    digest, links, text, title, articles = parse(html, url, domain)
    if GONE.search(title) or GONE.search(text):
        return {"status": "withdrawn"}, {}
    if (GATE.search(title) or GATE.search(text[:100]) or not KEYWORDS.search(text)
            or (len(text) < 60 and not links) or (title and text == title)):
        return {"status": "unreadable_or_access_gate"}, {}
    if src.get("channel") == "得物" and not re.search("银行|立减|支付", text):
        return {"status": "no_payment_content"}, {}
    channel = src.get("channel", "银行官网")
    hits = [c["channel"] for c in channels if c["channel"] != channel
            and any(term in text for term in c.get("terms", []))]
    # Discovery on directories only. A detail page's navigation is not an offer list.
    if src.get("scope", "directory") != "directory":
        links = {}
    prior = previous.get("digest")
    row = dict(status="read", digest=digest, changed=bool(prior and prior != digest),
               first_read=not prior, last_read_at=now, candidate_count=len(links), partner_mentions=hits)
    if channel in {"银行官网", "银行手机App"} and articles:
        row["article_links_for_review"] = articles
        hits.append("微信公众号")
    if (row["first_read"] or row["changed"]) and src.get("scope", "directory") != "directory":
        if not KEYWORDS.search(title) or BANNED.search(title):
            title = f'{src["bank"]}：活动页首次读取或内容变化'
        links[url] = title[:80]
    return row, links


def lead_key(lead):
    """Recognize mirrored CCB articles and same-day, same-title PSBC cross-posts."""
    url, title = lead["url"], lead["title"]
    path = urlsplit(url).path
    if allowed(url, "ccb.com") and re.search(r"/article_\d+\.shtml$", path):
        return ("ccb", path)
    published = re.search(r"/t(20\d{6})_\d+\.html$", path)
    if (allowed(url, "psbc.com") and published and len(title) >= 10
            and "首次读取或内容变化" not in title):
        return ("psbc", published[1], "".join(title.split()))
    return ("url", url)


def merge_leads(leads, by_url):
    # Preserve evidence URLs. Never merge different offers sharing a rules page.
    merged = {}
    for lead in sorted(leads, key=lambda r: (r["url"] not in by_url, r["first_seen"], r["url"])):
        item = merged.setdefault(lead_key(lead), lead)
        aliases = set(item.get("alternate_urls", [])) | set(lead.get("alternate_urls", []))
        aliases.add(lead["url"])
        aliases.discard(item["url"])
        if aliases:
            item["alternate_urls"] = sorted(aliases)
        item["first_seen"] = min(item["first_seen"], lead["first_seen"])
        item["last_seen"] = max(item["last_seen"], lead["last_seen"])
        ids = {uid for url in aliases | {item["url"]} for uid in by_url.get(url, [])}
        if ids:
            item["related_offers"] = sorted(ids)
        else:
            item.pop("related_offers", None)
    return {item["url"]: item for item in merged.values()}


def registry_for(sources, offers, today, limit):
    registry = {x["url"]: x for x in sources[:limit]}
    by_url = defaultdict(list)
    for offer in offers:
        url = offer["url"]
        by_url[url].append(offer["id"])
        if url in registry or limit is not None or offer["end"] < today:
            continue
        publisher = offer.get("publisher", offer["bank"])
        # A registered publisher may supply additional public rules. Query URLs
        # and article identities must be explicitly vetted in sources.json.
        for src in sources:
            if publisher != src["bank"] or not allowed(url, src["domain"]):
                continue
            if src.get("channel") == "微信公众号" or urlsplit(url).query or urlsplit(url).fragment:
                continue
            registry[url] = dict(bank=publisher, domain=src["domain"], url=url, scope="offer",
                                 channel=src.get("channel", "银行官网"))
            break
    return registry, by_url


def scan(sources, old, fetch=request, permit=robots_allowed, delay=1.2, limit=None,
         offers=(), channels=(), budget=620, detail_limit=16):
    """Parallelize only across independent registrable domains. Bound every phase."""
    now = datetime.now(CN)
    stamp = now.isoformat(timespec="seconds")
    deadline = time.monotonic() + budget
    prior = {x["url"]: x for x in old.get("sources", [])}
    registry, by_url = registry_for(sources, offers, now.date().isoformat(), limit)
    robots, next_at = {}, {}
    leads = {x["url"]: dict(x) for x in old.get("leads", []) if x["status"] == "unverified"}

    def batch(group):
        for src in group:
            domain, url = src["domain"], src["url"]
            channel = src.get("channel", "银行官网")
            previous = prior.get(url, {})
            row = dict(bank=src["bank"], url=url, channel=channel, scope=src.get("scope", "directory"),
                       trust="official_host" if channel != "微信公众号" else "publisher_review",
                       status="outside_registry")
            if previous.get("digest"):
                row.update(digest=previous["digest"], last_read_at=previous.get("last_read_at") or previous.get("attempted_at"))
            links = {}
            if not allowed(url, domain):
                row["trust"] = "outside_registry"
            elif max(time.monotonic(), next_at.get(domain, 0)) >= deadline:
                row["status"] = "budget_exhausted"
            else:
                interval = delay
                try:
                    wait = next_at.get(domain, 0) - time.monotonic()
                    if wait > 0:
                        time.sleep(wait)
                    row["attempted_at"] = datetime.now(CN).isoformat(timespec="seconds")
                    root = robots_url(url)
                    fresh = root not in robots
                    allowed_by_site = permit(url, domain, robots)
                    rp = robots.get(root)
                    interval = max(delay, (rp.crawl_delay(AGENT) or 0) if rp else 0)
                    rate = rp.request_rate(AGENT) if rp else None
                    if rate and rate.requests:
                        interval = max(interval, rate.seconds / rate.requests)
                    next_at[domain] = time.monotonic() + interval
                    if not allowed_by_site:
                        row["status"] = "robots_or_access_unconfirmed"
                    elif time.monotonic() + interval >= deadline:
                        row["status"] = "budget_exhausted"
                    else:
                        if fresh and interval:
                            time.sleep(interval)
                        result, links = observe(src, previous, channels, fetch, row["attempted_at"])
                        row.update(result)
                except urllib.error.HTTPError as e:
                    row["status"] = f"http_{e.code}"
                    if e.code == 429:
                        next_at[domain] = deadline
                except (OSError, ValueError, LookupError, HTTPException):
                    row["status"] = "unavailable"
                finally:
                    next_at[domain] = max(next_at.get(domain, 0), time.monotonic() + interval)
            yield row, links

    def collect(entries):
        grouped = defaultdict(list)
        for entry in entries:
            grouped[entry["domain"]].append(entry)
        with ThreadPoolExecutor(max_workers=5) as pool:
            return {row["url"]: (row, links) for results in
                    pool.map(lambda group: list(batch(group)), grouped.values()) for row, links in results}

    results = collect(registry.values())
    rows = []
    for url in registry:
        row, new = results[url]
        rows.append(row)
        for u, title in new.items():
            lead = leads.setdefault(u, dict(url=u, first_seen=stamp))
            if u != url or not lead.get("title"):
                lead.update(title=title, source_index=url, bank_or_publisher=row["bank"])
            lead.update(last_seen=stamp, status="unverified", trust="official_host")
    leads = merge_leads(leads.values(), by_url)
    pending = []
    for lead in sorted(leads.values(), key=lambda x: (x.get("detail_attempted_at", ""), x["first_seen"])):
        u = lead["url"]
        if u in registry or lead.get("related_offers") or len(pending) >= detail_limit:
            continue
        src = registry.get(lead.get("source_index"))
        if not src or not allowed(u, src["domain"]) or urlsplit(u).query:
            continue
        pending.append(dict(src, url=u, scope="detail"))
    details = collect(pending)
    for u, (row, _) in details.items():
        lead = leads[u]
        if row.get("attempted_at"):
            lead.update(detail_attempted_at=row["attempted_at"], detail_status=row["status"])
        if row["status"] == "read":
            lead["detail_changed"] = bool(lead.get("detail_digest") and row["digest"] != lead["detail_digest"])
            lead["detail_digest"] = row["digest"]
    for row in rows:
        if row["url"] in leads:
            leads[row["url"]]["detail_status"] = row["status"]
    leads = [v for v in leads.values() if (now - datetime.fromisoformat(v["last_seen"])).days <= 30]
    leads = sorted(leads, key=lambda x: (x["last_seen"], x["first_seen"], x["url"]), reverse=True)[:800]
    evidence = checks(offers, old.get("offer_checks", []), results)
    coverage = counts(rows)
    detail_rows = [row for row, _ in details.values()]
    coverage.update(detail_attempts=counts(detail_rows)["attempted"], detail_read=counts(detail_rows)["read"],
                    offer_checks=len(evidence), offer_checks_read=sum(c["status"] == "read" for c in evidence),
                    review_required=sum(x["review_required"] for x in evidence))
    breakdown = [dict(channel=c["channel"], mode=c["mode"],
                      partner_hits=sum(c["channel"] in row.get("partner_mentions", []) for row in rows),
                      **counts([row for row in rows if row["channel"] == c["channel"]]))
                 for c in channels]
    return dict(version=3, generated_at=stamp, completed_at=datetime.now(CN).isoformat(timespec="seconds"),
                coverage=coverage, sources=rows, leads=leads,
                offer_checks=evidence, channels=breakdown,
                notice="读取成功只说明公开页面可读。合作方提及、公众号外链和机器线索均未核验，不代表可领取。")


def counts(rows):
    attempted = sum(bool(row.get("attempted_at")) for row in rows)
    nread = sum(row["status"] == "read" for row in rows)
    return dict(registered=len(rows), attempted=attempted, read=nread,
                failed_or_unverified=attempted-nread, skipped=len(rows)-attempted)


def checks(offers, previous, results):
    prior = {(r["id"], r["url"]): r for r in previous}
    records = []
    for offer in offers:
        uid, url = offer["id"], offer["url"]
        prev = prior.get((uid, url), {})
        row = results.get(url, ({"status": "not_scanned"},))[0]
        record = {k: row[k] for k in ("status", "attempted_at", "changed", "digest", "last_read_at") if k in row}
        reason = prev.get("reason")
        flagged = prev.get("flagged_at")
        if row["status"] in {"http_404", "http_410", "withdrawn"}:
            reason, flagged = row["status"], row["attempted_at"]
        elif row.get("changed"):
            reason, flagged = "page_changed", row["attempted_at"]
        # Never clear an unresolved signal just because the next response is unchanged.
        if flagged and datetime.fromisoformat(flagged) > datetime.fromisoformat(offer["checked_at"]):
            record.update(reason=reason, flagged_at=flagged)
        # Do not republish parameters of unregistered links in public scan data.
        record.update(id=uid, url=url if url in results else None, review_required="reason" in record)
        records.append(record)
    return records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--output", type=Path, default=ROOT/"data/scan.json")
    args = ap.parse_args()
    old = read(args.output) if args.output.exists() else {}
    result = scan(read(ROOT/"sources.json"), old, limit=args.limit, offers=read(ROOT/"offers.json"),
                  channels=read(ROOT/"channels.json"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_suffix(".tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    temp.replace(args.output)
    print(json.dumps(result["coverage"], ensure_ascii=False))


if __name__ == "__main__":
    main()
