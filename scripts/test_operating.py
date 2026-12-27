import json
import shutil
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

from publish import publish
from radar import ROOT, CN, read, match
from rules import resolve, trusted, trusted_domains


class Operations(unittest.TestCase):
    def setUp(self):
        self.day = date(2026, 12, 28)
        self.profile = dict(province="", city="", cards=[
            dict(bank="中国邮政储蓄银行",type="借记卡",product="绿卡通")
        ],categories=[],claimed=[],ineligible=[],registered=[])
        self.offer = dict(read(ROOT/"data/first-scan-2026-12-26.json")[0],
                          checked_at="2026-12-28T00:30:00+08:00",payments=["微信支付"])

    def test_stale_withdrawal_and_rss(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            (root/"data").mkdir()
            for name in ["sources.json","channels.json","data/catalog.json"]:
                shutil.copyfile(ROOT/name,root/name)
            rows=[self.offer,dict(self.offer,id="manual",review_required=True)]
            (root/"offers.json").write_text(json.dumps(rows))
            def publish_at(day):
                result=publish(datetime(2026,12,day,8,tzinfo=CN),root)
                rss=ElementTree.parse(root/"data/feed.xml")
                return [r["status"] for r in result["offers"]],len(rss.findall(".//item"))
            self.assertEqual(publish_at(28), (["verified_today","needs_recheck"],1))
            self.assertEqual(publish_at(29), (["needs_recheck","needs_recheck"],0))
            log=dict(coverage={},offer_checks=[dict(id=self.offer["id"],url=self.offer["url"],
                     review_required=True,flagged_at="2026-12-28T00:31:00+08:00")])
            (root/"data/scan.json").write_text(json.dumps(log))
            self.assertEqual(publish_at(28), (["needs_recheck","needs_recheck"],0))
            queue=read(root/"data/review.json")
            self.assertEqual(len(queue["pending_pages"]),1)
            self.assertEqual(len(queue["pending_pages"][0]["items"]),2)
            self.assertFalse(match(rows,self.profile,self.day,[],log)[0])
            self.assertTrue(match([dict(self.offer,checked_at="2026-12-28T00:32:00+08:00")],
                                  self.profile,self.day,[],log)[0])

    def test_verified_profile_and_exclusion(self):
        c=self.profile["cards"][0]
        card=resolve(c)
        c["product_id"]=card["id"]
        o=dict(self.offer,excluded_product_ids=[card["id"]])
        self.assertFalse(match([o],self.profile,self.day,[])[0])
        c["product_id"]="other"
        with self.assertRaises(ValueError):
            match([o],self.profile,self.day,[])

    def test_precise_matches(self):
        self.profile.update(platforms=["支付宝"])
        self.assertFalse(match([self.offer],self.profile,self.day,[])[0])
        self.profile.update(platforms=["微信支付"],province="浙江",city="杭州")
        o=dict(self.offer,region="指定城市",cities=["杭州"],main=True)
        self.assertFalse(match([o],self.profile,self.day,[])[0])
        self.profile["cards"][0]["main"]=True
        self.assertTrue(match([o],self.profile,self.day,[])[0])
        self.profile["city"]="宁波"
        self.assertFalse(match([o],self.profile,self.day,[])[0])

    def test_change_and_timestamp_only(self):
        _,state=match([self.offer],self.profile,self.day,[])
        o=dict(self.offer,checked_at="2026-12-28T00:45:00+08:00")
        self.assertFalse(match([o],self.profile,self.day,state)[0])
        o["quota"]="测试变更"
        items,state=match([o],self.profile,self.day,state)
        self.assertEqual(items[0]["reminders"],["条款变更"])
        self.assertFalse(match([o],self.profile,self.day,state)[0])

    def test_trust(self):
        for url in ["http://www.psbc.com","https://user@www.psbc.com","https://www.psbc.com:8443"]:
            self.assertFalse(trusted(dict(self.offer,url=url),trusted_domains()))
