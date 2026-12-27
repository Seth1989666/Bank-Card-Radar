"""Public content contracts. CI runs these checks offline with the standard library."""
from datetime import date, datetime
import unittest

from radar import ROOT, compatible, read
from scan import allowed


class PublicOffers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.offers = read(ROOT / "offers.json")
        cls.contract = read(ROOT / "offers.schema.json")["items"]
        catalog = read(ROOT / "data/catalog.json")
        cls.banks = {b["id"]: b["name"] for b in catalog["banks"]}
        cls.products = {p["id"]: p for p in catalog["products"]}

    def test_public_fields_and_types(self):
        props = self.contract["properties"]
        # The schema accepts previous records. Current editorial entries also
        # need the facets and a concise benefit for the public listing.
        required = set(self.contract["required"]) | {
            "payments", "platforms", "deal_type", "short_benefit"}
        types = {"boolean": bool, "integer": int, "string": str, "array": list}
        for row in self.offers:
            with self.subTest(offer=row["id"]):
                self.assertFalse(required - row.keys(), required - row.keys())
                self.assertFalse(row.keys() - props.keys(), row.keys() - props.keys())
                for field, value in row.items():
                    rule = props[field]
                    if "enum" in rule:
                        self.assertIn(value, rule["enum"], field)
                    if "type" in rule:
                        self.assertIs(type(value), types[rule["type"]], field)
                    if isinstance(value, str):
                        self.assertTrue(value.strip(), field)
                    if isinstance(value, list):
                        self.assertTrue(all(isinstance(v, str) and v.strip() for v in value), field)
                        self.assertGreaterEqual(len(value), rule.get("minItems", 0), field)
                        self.assertEqual(len(set(value)), len(value), field)

    def test_dates_and_identity(self):
        self.assertEqual(len({o["id"] for o in self.offers}), len(self.offers))
        keys = set()
        for row in self.offers:
            with self.subTest(offer=row["id"]):
                start, end = map(date.fromisoformat, (row["start"], row["end"]))
                self.assertLessEqual(start, end)
                self.assertIsNotNone(datetime.fromisoformat(row["checked_at"]).utcoffset())
                if row.get("application_end"):
                    self.assertLessEqual(start, date.fromisoformat(row["application_end"]))
                if row["region"] == "指定城市":
                    self.assertTrue(row.get("cities"))
                # One source may contain several independently redeemable offers.
                key = (row["url"], row["title"], row["type"], start, end)
                self.assertNotIn(key, keys)
                keys.add(key)

    def test_official_sources(self):
        registry = {}
        for row in read(ROOT / "sources.json") + read(ROOT / "channels.json"):
            if row.get("domain"):
                publisher = row.get("bank") or row["channel"]
                registry.setdefault(publisher, set()).add(row["domain"])
        for row in self.offers:
            with self.subTest(offer=row["id"]):
                if row["bank"] == "不限银行卡":
                    self.assertTrue(row.get("publisher"))
                else:
                    self.assertIn(row["bank"], self.banks.values())
                publisher = row.get("publisher", row["bank"])
                self.assertTrue(any(allowed(row["url"], host)
                                    for host in registry.get(publisher, ())), row["url"])
                for name in row.get("eligible_banks", []):
                    self.assertIn(name, self.banks.values())

    def test_exclusions_apply_per_card(self):
        for row in self.offers:
            excluded = set(row.get("excluded_product_ids", []))
            with self.subTest(offer=row["id"]):
                self.assertFalse(excluded.intersection(row.get("product_ids", [])))
                for uid in excluded:
                    card = self.products[uid]
                    bank = self.banks[card["bank_id"]]
                    self.assertIn(row["bank"], (bank, "不限银行卡"))
                    if row.get("eligible_banks"):
                        self.assertIn(bank, row["eligible_banks"])
                    self.assertIn(row["type"], (card["type"], "任意银行卡"))
                    # Isolate this gate from invitation, region and network checks.
                    offer = dict(bank=bank, type=card["type"], issuer="不限",
                                 products=[], excluded_product_ids=[uid])
                    selection = dict(bank=bank, type=card["type"], product_id=uid, main=True)
                    self.assertFalse(compatible(selection, offer))
                    self.assertTrue(compatible(selection, dict(offer, excluded_product_ids=[])))

    def test_product_id_scope(self):
        for row in self.offers:
            with self.subTest(offer=row["id"]):
                for uid in row.get("product_ids", []):
                    card = self.products[uid]
                    bank = self.banks[card["bank_id"]]
                    self.assertIn(row["bank"], (bank, "不限银行卡"))
                    if row.get("eligible_banks"):
                        self.assertIn(bank, row["eligible_banks"])
                    self.assertIn(row["type"], (card["type"], "任意银行卡"))
                    names = {card["name"], *card["aliases"]}
                    self.assertTrue(names.intersection(row["products"]), uid)


if __name__ == "__main__":
    unittest.main()
