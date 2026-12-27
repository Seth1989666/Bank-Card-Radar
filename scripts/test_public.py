import unittest
from datetime import datetime,date
from radar import ROOT,CN,read,match
from scan import allowed,candidates,scan
from publish import status
class Public(unittest.TestCase):
    def test_allowlist(self):
        self.assertTrue(allowed("https://www.abchina.com/x.htm","abchina.com"))
        for u in ["http://abchina.com/x","https://abchina.com.example.org/x","https://abc:pass@abchina.com/x"]:
            self.assertFalse(allowed(u,"abchina.com"))
    def test_link_discovery(self):
        html='<a href="x.htm">信用卡开卡优惠活动</a><a href="https://fake.org/x.htm">信用卡优惠活动</a><a href="x.htm?token=secret">信用卡优惠活动</a><a href="login.htm">登录查询账户优惠</a>'
        _,r=candidates(html,"https://www.abchina.com/list/","abchina.com")
        self.assertEqual(r,{"https://www.abchina.com/list/x.htm":"信用卡开卡优惠活动"})
    def test_scan_no_false_verification(self):
        src=[dict(url="https://www.abchina.com/",domain="abchina.com",bank="中国农业银行")]
        html='<a href="x.htm">信用卡开卡优惠活动</a>'
        r=scan(src,{},fetch=lambda url,d:html,permit=lambda *a:True,delay=0)
        self.assertEqual(r["coverage"]["read"],1)
        self.assertTrue(all(x["status"]=="unverified" for x in r["leads"]))
        self.assertFalse(scan(src,r,fetch=lambda url,d:html,permit=lambda *a:True,delay=0)["sources"][0]["changed"])
        self.assertEqual(scan(src,r,permit=lambda *a:False,delay=0)["coverage"]["read"],0)
    def test_expired_and_stale(self):
        o=dict(read(ROOT/"offers.json")[0],end="2026-12-31",checked_at="2026-12-26T09:00:00+08:00")
        self.assertEqual(status(o,datetime(2027,1,1,tzinfo=CN)),"expired")
        self.assertEqual(status(o,datetime(2026,12,27,tzinfo=CN)),"needs_recheck")
    def test_open_card_opt_in(self):
        row=[x for x in read(ROOT/"offers.json") if x.get("kind")=="opening_offer"][0]
        row=dict(row,checked_at="2027-01-01T08:00:00+08:00")
        p=dict(province="",city="",cards=[],categories=[],claimed=[],ineligible=[],registered=[])
        self.assertFalse(match([row],p,date(2027,1,1),[])[0])
        p["watch_opening"]=["中国农业银行"]
        self.assertEqual(len(match([row],p,date(2027,1,1),[])[0]),1)
    def test_platform_offer(self):
        row=dict(read(ROOT/"data/first-scan-2026-12-26.json")[0],bank="不限银行卡",publisher="支付宝",type="任意银行卡",eligible_banks=["中国邮政储蓄银行"],url="https://www.alipay.com/example",category=["餐饮"])
        p=read(ROOT/"profile.example.json")
        self.assertTrue(match([row],p,date(2026,12,26),[])[0])
        p["cards"]=[{"bank":"中国农业银行","type":"信用卡"}]
        self.assertFalse(match([row],p,date(2026,12,26),[])[0])
    def test_product_normalization(self):
        row=dict(read(ROOT/"data/first-scan-2026-12-26.json")[0],bank="中国工商银行",url="https://www.icbc.com.cn/column/1438058389145272634.html",type="信用卡",products=["工银光芒信用卡（Plus版）"])
        p=read(ROOT/"profile.example.json")
        p["cards"]=[{"bank":row["bank"],"type":row["type"],"product":"工银光芒信用卡 (ＰＬＵＳ版)"}]
        self.assertTrue(match([row],p,date(2026,12,26),[])[0])
        p["cards"][0]["product"]="另一张卡"
        self.assertFalse(match([row],p,date(2026,12,26),[])[0])
    def test_product_reject_sensitive_digits(self):
        p=read(ROOT/"profile.example.json")
        p["cards"][0]["product"]="１２３４ ５６７８"
        with self.assertRaises(ValueError): match([],p,date(2026,12,26),[])
    def test_optional_region(self):
        p=read(ROOT/"profile.example.json")
        p.pop("city"); p.pop("province")
        self.assertTrue(match(read(ROOT/"data/first-scan-2026-12-26.json"),p,date(2026,12,26),[])[0])
if __name__=="__main__": unittest.main()
