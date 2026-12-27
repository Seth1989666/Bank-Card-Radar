"""Reproduce the CN directory and stage public card candidates for review.

The checked-in catalog is an editorial record, never overwritten by discovery.
Only discovery needs beautifulsoup4. Reading the regulator PDF needs pypdf.
"""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
from http.client import HTTPException
import json
from pathlib import Path
import re
import time
from unicodedata import normalize
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = {
    "name": "国家金融监督管理总局《银行业金融机构法人名单》",
    "as_of": "2025-12-31", "published": "2026-08-14",
    "url": "https://www.nfra.gov.cn/cn/view/pages/governmentDetail.html?docId=1268142&itemId=863",
    "pdf_url": "https://www.nfra.gov.cn/chinese/docfile/2026/1dcdad9de86f4d9d889356bb64cb313e.pdf",
    "sha256": "c2103c834996762b2508b0e983894a06c494a6e2a037dede867ae6f2da1073b3",
}
COUNTS = {"国有大型商业银行": 6, "股份制商业银行": 12, "城市商业银行": 123,
          "农村商业银行": 1398, "农村合作银行": 18, "村镇银行": 1177, "民营银行": 19,
          "直销银行": 1, "外资法人银行": 41, "住房储蓄银行": 1}
ALIASES = {
    "中国工商银行": ["工商银行", "工行", "工银", "ICBC"],
    "中国农业银行": ["农业银行", "农行", "农银", "ABC"],
    "中国银行": ["中行", "中银", "BOC"],
    "中国建设银行": ["建设银行", "建行", "建银", "CCB"],
    "交通银行": ["交行", "交银", "BOCOM", "BankComm"],
    "中国邮政储蓄银行": ["邮储", "邮储银行", "邮政储蓄银行", "邮政银行", "PSBC"],
    "中信银行": ["中信", "CITIC"], "招商银行": ["招行", "招商", "CMB"],
    "上海浦东发展银行": ["浦发", "浦发银行", "SPDB"],
    "中国光大银行": ["光大", "光大银行", "CEB"],
    "中国民生银行": ["民生", "民生银行", "CMBC"],
    "平安银行": ["平安", "PAB"], "广发银行": ["广发", "CGB"],
    "兴业银行": ["兴业", "CIB"], "华夏银行": ["华夏", "HXB"],
    "浙商银行": ["浙商", "CZBank"], "渤海银行": ["渤海", "CBHB"],
    "恒丰银行": ["恒丰", "HFB"], "深圳前海微众银行": ["微众银行", "微众", "WeBank"],
    "浙江网商银行": ["网商银行", "网商", "MYbank"], "中信百信银行": ["百信银行"],
    "宁波银行": ["宁行", "NBCB"], "北京银行": ["北银", "BOB"],
}


def read_registry(path):
    from pypdf import PdfReader
    if sha256(path.read_bytes()).hexdigest() != REGISTRY["sha256"]:
        raise ValueError("名单与备案版本不符。更新来源、摘要与分类计数后再复核。")
    rows = []
    total = 0
    for page, doc in enumerate(PdfReader(path).pages, 1):
        # Some official English names wrap over several lines. Never split by line alone.
        for row in re.split(r"\n(?=\d+ )", "\n" + doc.extract_text())[1:]:
            total += 1
            seq, full_name = row.split()[:2]
            code, group = re.search(r"([A-Z]\d{4}[A-Z]\d{9}) +(\S+)", row).groups()
            if int(seq) != total:
                raise ValueError(f"Unexpected numbering at {seq}")
            if group not in COUNTS:
                continue
            name = re.sub(r"(?:股份有限公司|股份公司|有限责任公司|有限公司)$", "", full_name)
            aliases = [s for s in ALIASES.get(name, []) if s != name]
            if "农村商业银行" in name:
                aliases.append(name.replace("农村商业银行", "农商银行"))
            rows.append(dict(id=code, name=name, aliases=aliases, group=group, market="CN",
                             url=f"{REGISTRY['pdf_url']}#page={page}"))
    if total != 3619 or Counter(x["group"] for x in rows) != COUNTS:
        raise ValueError("PDF layout or counts changed")
    return rows


# Each adapter reads a published product directory. No direct application links.
SOURCES = {
    "psbc": ("中国邮政储蓄银行", "信用卡", "https://www.psbc.com/cn/grfw/xyk/xxplzq/xykqjf/"),
    "psbc-d": ("中国邮政储蓄银行", "借记卡", "https://www.psbc.com/cn/grfw/yxk/jjkqjf/"),
    "boc": ("中国银行", "信用卡", "https://www.boc.cn/bcservice/bc1/index.html"),
    "boc-d": ("中国银行", "借记卡", "https://www.boc.cn/bcservice/bc2/"),
    "icbc": ("中国工商银行", "信用卡", "https://www.icbc.com.cn/page/721852485039063041.html"),
    "citic": ("中信银行", "信用卡", "https://creditcard.ecitic.com/"),
    "hxb": ("华夏银行", "信用卡", "https://creditcard.hxb.com.cn/creditcard/khfw/cjwt/2026081622260613736/index.shtml"),
    "bjrcb": ("北京农村商业银行", "信用卡", "https://www.bjrcb.com/pc/cn/card/fhjzk/xyk/list_1.shtml"),
    "bjrcb-d": ("北京农村商业银行", "借记卡", "https://www.bjrcb.com/pc/cn/card/fhjzk/jjk/list_1.shtml"),
    "cbhb-d": ("渤海银行", "借记卡", "https://www.cbhb.com.cn/cbhbank/gryw/jjkcp/jjkjs/pk/index.shtml"),
    "cbhb-special": ("渤海银行", "借记卡", "https://www.cbhb.com.cn/cbhbank/gryw/jjkcp/jjkjs/tsjjk/index.shtml"),
}


def card_entries(key, doc):
    if key == "hxb":
        level = None
        for tr in doc.select("table tr")[1:]:
            cols = [td.get_text(strip=True) for td in tr.select("td")]
            if len(cols) == 2:
                level = cols[0]
            if cols and "卡" in cols[-1] and not cols[-1].startswith("备注"):
                yield cols[-1], "", level
        return
    if key == "citic":
        for p in doc.select("p.gcon01_tit"):
            yield p.get_text(strip=True), "", None
        return
    if key.startswith("boc"):
        tabs = doc.select("#tab1 .tab_content")
        if len(tabs) < 4:
            raise ValueError("Missing overseas card exclusion list")
        excluded = {a["href"] for tab in tabs[3:] for a in tab.select("a[href]")}
        links = [a for a in tabs[0].select("a[href]") if a["href"] not in excluded]
    else:
        links = doc.select("a[href]")
    for a in links:
        href = a["href"]
        name = a.get_text(strip=True).removesuffix("立即申请").rstrip(" >")
        if "卡" not in name:
            continue
        if key.startswith("psbc") and not re.fullmatch(r"\./\w+/\d{6}/t\d+_\d+\.html", href):
            continue
        if key.startswith("bjrcb"):
            part = "jjk" if key.endswith("-d") else "xyk"
            if not re.fullmatch(rf"/pc/cn/card/fhjzk/{part}/\w+/\w+\.shtml", href):
                continue
        if key.startswith("cbhb") and not re.match(r"/cbhbank/\d{4}-\d+/\d+/article_", href):
            continue
        if key == "icbc" and (not href.startswith("/column/") or
                              not re.search("信用卡|贷记卡|联名卡|工银|牡丹", name) or
                              name in ("信用卡", "信用卡首页", "联名卡产品系列")):
            continue
        if name == "长城钻石信用卡和长城世界之极信用卡":
            yield "长城钻石信用卡", href, "钻石卡"
            yield "长城世界之极信用卡", href, "世界之极卡"
        else:
            yield name, href, None


def norm(s):
    return re.sub(r"\s+", "", normalize("NFKC", s)).casefold()


def card(bank_id, kind, name, url, *, level=None, network=None, aliases=()):
    # Freeze this on first acceptance. A later rename must keep the published id.
    key = f"{bank_id}:{kind}:{norm(name)}"
    pid = "cn-" + sha256(key.encode()).hexdigest()[:20]
    return dict(id=pid, bank_id=bank_id, type=kind, name=name, aliases=list(aliases),
                network=network, level=level, url=url)


def parse_directory(key, html, banks):
    from bs4 import BeautifulSoup
    bank_name, kind, url = SOURCES[key]
    out = {}
    for name, href, level in card_entries(key, BeautifulSoup(html, "html.parser")):
        dest = urljoin(url, href)
        if (urlsplit(dest).netloc != urlsplit(url).netloc or not dest.startswith("https://")
                or urlsplit(dest).query or urlsplit(dest).fragment):
            continue
        if not 2 <= len(name) < 55 or re.search("停止|停发|停办|截止发行|申请|更多|章程|活动", name):
            continue
        p = card(banks[bank_name], kind, name, dest, level=level)
        out[p["id"]] = p
    return list(out.values())


def discover(catalog):
    from scan import request, robots_allowed
    known = {p["id"] for p in catalog["products"]}
    banks = {b["name"]: b["id"] for b in catalog["banks"]}
    robots = {}
    checks, pending = [], []
    for key, (_, _, url) in SOURCES.items():
        domain = urlsplit(url).hostname
        check = {"url": url, "status": "unconfirmed"}
        checks.append(check)
        try:
            if not robots_allowed(url, domain, robots):
                check["status"] = "robots_or_access_unconfirmed"
                continue
            rows = parse_directory(key, request(url, domain), banks)
            if rows:
                check.update(status="read", count=len(rows))
                pending.extend(row for row in rows if row["id"] not in known)
        except (OSError, ValueError, HTTPException, LookupError):
            check["status"] = "unavailable_or_layout_changed"
        finally:
            time.sleep(1.25)
    return {"generated_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
            "checks": checks, "unverified_candidates": pending}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, help="Official registry PDF, pinned edition")
    args = parser.parse_args()
    if args.registry:
        result = {"registry": REGISTRY, "banks": read_registry(args.registry)}
    else:
        result = discover(json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8")))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
