import unittest
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
from radar import ROOT, match, read, commit


class Radar(unittest.TestCase):
    def setUp(self):
        self.p = read(ROOT / "profile.example.json")
        self.rows = read(ROOT / "data/first-scan-2026-12-26.json")
        self.d = date(2026, 12, 26)

    def scan(self, rows=None, state=()):
        return match(self.rows if rows is None else rows, self.p, self.d, state)

    def test_demo(self):
        self.assertEqual(len(self.scan()[0]), 4)

    def test_preference(self):
        self.assertFalse(self.scan(self.rows[2:3])[0])
        self.p["categories"].append("商超")
        self.assertTrue(self.scan(self.rows[2:3])[0])

    def test_duplicate(self):
        self.assertEqual(self.scan(), self.scan(self.rows * 2))
        self.assertFalse(self.scan(state=self.scan()[1])[0])

    def test_hidden(self):
        self.p.update(claimed=["psbc-wx-2611"], ineligible=["abc-fuel-2612"])
        self.assertEqual(len(self.scan()[0]), 3)

    def test_dates(self):
        for patch in (dict(end="2026-12-25"), dict(start="2026-12-27"),
                      dict(checked_at="2026-12-25T13:00:00+08:00")):
            self.assertFalse(self.scan([dict(self.rows[0], **patch)])[0])
        self.assertTrue(self.scan([dict(self.rows[0], start=str(self.d), end=str(self.d))])[0])

    def test_expiring(self):
        state = self.scan()[1]
        self.d = date(2026, 12, 28)
        rows = [dict(x, checked_at="2026-12-28T09:00:00+08:00") for x in self.rows]
        alerts, saved = self.scan(rows, state)
        self.assertEqual(len(alerts), 4)
        self.assertEqual(alerts[0]["reminders"], ["即将结束"])
        self.assertFalse(self.scan(rows, saved)[0])

    def test_issuer(self):
        self.rows[7]["products"] = []  # isolate issuer scope
        self.p["cards"] = [dict(bank="中国建设银行", type="信用卡", issuer="上海", main=True)]
        self.assertFalse(self.scan()[0])
        self.p["cards"][0]["issuer"] = "北京"
        self.assertEqual(len(self.scan()[0]), 1)

    def test_region_product(self):
        fuel = self.rows[5:6]
        self.assertFalse(self.scan(fuel)[0])  # prefix in a legacy name is not a catalog identity
        fuel = [dict(fuel[0], products=["美团联名信用卡"])]
        self.p["cards"][-1]["product"] = "农行美团卡"
        self.assertTrue(self.scan(fuel)[0])
        self.p["cards"][-1]["product"] = "其他"
        self.assertFalse(self.scan(fuel)[0])
        self.p["cards"][-1].pop("product")
        self.assertFalse(self.scan(fuel)[0])
        self.p["cards"][-1]["product"] = "农行美团卡"
        self.p["province"] = "广东"
        self.assertFalse(self.scan(fuel)[0])

    def test_invite(self):
        self.assertFalse(self.scan(self.rows[8:9])[0])
        self.p["cards"][2].pop("invited")
        self.assertFalse(self.scan(self.rows[8:9])[0])
        self.p["cards"][2]["invited"] = True
        self.assertIn("待核实", self.scan(self.rows[8:9])[0][0]["eligibility"])

    def test_action(self):
        rows = self.rows[3:4]
        self.assertIn("需报名", self.scan(rows)[0][0]["reminders"])
        self.p["registered"] = [rows[0]["id"]]
        self.assertNotIn("需报名", self.scan(rows)[0][0]["reminders"])

    def test_storage(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            commit(path, self.scan()[1])
            self.assertFalse(self.scan(state=read(path))[0])

    def test_reject_unknown(self):
        self.p["unexpected"] = True
        with self.assertRaises(ValueError):
            self.scan()

    def test_source(self):
        with self.assertRaises(ValueError):
            self.scan([dict(self.rows[0], url="https://psbc.com.example.org")])


if __name__ == "__main__":
    unittest.main()
