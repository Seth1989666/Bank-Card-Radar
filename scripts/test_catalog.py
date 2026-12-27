"""Offline invariants for the public bank registry and reviewed products."""
from collections import Counter
from datetime import datetime
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from catalog import COUNTS, REGISTRY, ROOT, card, norm
from scan import allowed

OFFICIAL = {
    "中国农业银行": ["abchina.com"], "中国银行": ["boc.cn"], "中国建设银行": ["ccb.com"],
    "中国工商银行": ["icbc.com.cn"], "中国邮政储蓄银行": ["psbc.com"],
    "交通银行": ["bankcomm.com"], "招商银行": ["cmbchina.com"],
    "中信银行": ["ecitic.com", "citicbank.com"], "兴业银行": ["cib.com.cn"],
    "上海浦东发展银行": ["spdb.com.cn"], "中国民生银行": ["cmbc.com.cn"],
    "中国光大银行": ["cebbank.com"], "华夏银行": ["hxb.com.cn"], "广发银行": ["cgbchina.com.cn"],
    "浙商银行": ["czbank.com"], "渤海银行": ["cbhb.com.cn"], "平安银行": ["pingan.com"],
    "恒丰银行": ["hfbank.com.cn"], "宁波银行": ["nbcb.com.cn"], "北京银行": ["bankofbeijing.com.cn"],
    "杭州银行": ["hzbank.com.cn"], "北京农村商业银行": ["bjrcb.com"],
}


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))
        cls.banks = {b["id"]: b for b in cls.data["banks"]}

    def test_registry_edition_and_identifiers(self):
        self.assertEqual(self.data["registry"], REGISTRY)
        self.assertEqual(len(self.banks), len(self.data["banks"]))
        cn = [b for b in self.banks.values() if b["market"] == "CN"]
        self.assertEqual(Counter(b["group"] for b in cn), COUNTS)
        self.assertEqual(len(cn), len({b["name"] for b in cn}))
        for bank in cn:
            self.assertRegex(bank["id"], r"^[A-Z]\d{4}[A-Z]\d{9}$")
            self.assertIn("银行", bank["name"])
            self.assertIsInstance(bank["aliases"], list)
            self.assertTrue(bank["url"].startswith(REGISTRY["pdf_url"] + "#page="))
            self.assertIn(int(bank["url"].split("#page=")[1]), range(1, 260))

    def test_unique_product_identity_and_sources(self):
        seen, names = set(), {}
        for p in self.data["products"]:
            with self.subTest(id=p["id"]):
                bank = self.banks[p["bank_id"]]
                self.assertNotIn(p["id"], seen)
                seen.add(p["id"])
                self.assertIn(p["type"], ("信用卡", "借记卡"))
                self.assertTrue(any(allowed(p["url"], d) for d in OFFICIAL[bank["name"]]))
                params = parse_qs(urlsplit(p["url"]).query, keep_blank_values=True)
                self.assertTrue(set(params) <= {"channelId", "column", "guid", "cardId"})
                self.assertIsNotNone(datetime.fromisoformat(p["checked_at"]).utcoffset())
                for field in ("network", "level"):
                    self.assertTrue(p[field] is None or p[field].strip())
                self.assertIsInstance(p["aliases"], list)
                for name in [p["name"], *p["aliases"]]:
                    self.assertTrue(name.strip())
                    key = p["bank_id"], p["type"], norm(name)
                    self.assertEqual(names.setdefault(key, p["id"]), p["id"])

    def test_new_product_id_ignores_formatting_and_url(self):
        a = card("a", "借记卡", "主题卡Ａ", "https://example.org/")
        b = card("a", "借记卡", "主题卡 a", "https://example.org/new")
        c = card("b", "借记卡", "主题卡Ａ", "https://example.org/")
        self.assertEqual(a["id"], b["id"])
        self.assertNotEqual(a["id"], c["id"])
        self.assertNotIn("checked_at", a)
