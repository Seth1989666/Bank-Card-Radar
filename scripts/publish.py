"""Build public feeds and a review queue. A scan is never an editorial check."""
import html
import json
import shutil
import xml.etree.ElementTree as ET
from datetime import datetime, date
from email.utils import format_datetime
from radar import ROOT, CN, read
from rules import blocked, flags, product_ids, trusted, trusted_domains

SITE = "https://seth1989666.github.io/Bank-Card-Radar/"


def status(o, now):
    day = now.astimezone(CN).date()
    if date.fromisoformat(o["end"]) < day:
        return "expired"
    checked = datetime.fromisoformat(o["checked_at"]).astimezone(CN).date()
    if o.get("review_required") or checked != day:
        return "needs_recheck"
    return "upcoming" if day < date.fromisoformat(o["start"]) else "verified_today"


def review_queue(offers, scan, stamp):
    groups = {}
    for o in offers:
        if o["status"] != "needs_recheck":
            continue
        reason = "核查来源或条款冲突" if o.get("review_required") else "当日待复核"
        groups.setdefault(o["url"], []).append(dict(id=o["id"],end=o["end"],reason=reason))
    pages = [dict(url=url, items=items) for url,items in groups.items()]
    pages.sort(key=lambda g: min(i["end"] for i in g["items"]))
    known = {o["url"] for o in offers}
    leads = [{k:r[k] for k in ("title","url","bank_or_publisher","first_seen","last_seen")}
             for r in (scan or {}).get("leads",[]) if not r.get("related_offers") and r["url"] not in known]
    return dict(generated_at=stamp, pending_pages=pages, unverified_leads=leads,
                notice="同一官方页合并复核，分开核对各档规则。线索未经核实，不得用于提醒。")


def publish(now=None, root=ROOT):
    now = (now or datetime.now(CN)).astimezone(CN)
    data = root/"data"
    data.mkdir(exist_ok=True)
    scan = read(data/"scan.json") if (data/"scan.json").exists() else None
    hosts, evidence = trusted_domains(root), flags(scan)
    rows, seen = [], set()
    for o in read(root/"offers.json"):
        if o["id"] in seen or not trusted(o, hosts) or date.fromisoformat(o["end"]) < date.fromisoformat(o["start"]):
            raise ValueError("重复 ID、非登记来源或日期错误 "+o["id"])
        seen.add(o["id"])
        if blocked(o, evidence):
            o["review_required"] = True
        if o["products"]:
            o["product_ids"] = product_ids(o, root)
        rows.append(dict(o, status=status(o, now)))
    stamp = now.isoformat()
    result = dict(version=3,generated_at=stamp,scan=scan["coverage"] if scan else None,offers=rows,
                  notice="公开条款不代表个人资格或库存。请按北京时间重算当日状态，过期、未开始或待核验不推送。")
    for filename,obj in [("feed",result),("review",review_queue(rows, scan, stamp))]:
        (data/(filename+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    rss = ET.Element("rss",version="2.0")
    channel = ET.SubElement(rss,"channel")
    for k,v in {"title":"银行卡权益雷达 · 核验权益","link":SITE,
                "description":"仅生成时当日已复核且在活动期内的公开规则，个人资格和名额请另行确认。",
                "lastBuildDate":format_datetime(now),"language":"zh-CN"}.items():
        ET.SubElement(channel,k).text = v
    for o in rows:
        if o["status"] != "verified_today":
            continue
        item = ET.SubElement(channel,"item")
        detail = " ｜ ".join(o[k] for k in ("bank","type","threshold","benefit","channel","conditions","quota","end"))
        for k,v in {"title":o["title"], "link":o["url"],"description":detail,
                    "pubDate":format_datetime(datetime.fromisoformat(o["checked_at"]))}.items():
            ET.SubElement(item,k).text = v
        ET.SubElement(item,"guid",isPermaLink="false").text = o["id"]
    ET.ElementTree(rss).write(data/"feed.xml", encoding="utf-8", xml_declaration=True)
    return result


def stage(root=ROOT):
    # Explicit allowlist only. Never publish a working tree, profiles or push secrets.
    site = root/"_site"
    for file in ["index.html","push-ui.js","push-config.js","sw.js","icon.svg","manifest.webmanifest",
                 "web/app.mjs","web/model.mjs","web/view.mjs","web/regions.mjs","web/style.css","web/cards.svg",
                 "data/catalog.json","data/feed.json","data/feed.xml","data/review.json","data/scan.json"]:
        (site/file).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(root/file,site/file)

    # Keep the first paint independent of additional network requests.
    # Escape all HTML syntax, even a literal closing template in a public rule.
    snapshot = json.dumps(read(site/"data/feed.json"), ensure_ascii=False, separators=(",",":"))
    if len(snapshot.encode()) <= 400_000:
        index = site/"index.html"
        markup = index.read_text(encoding="utf-8")
        marker = '<template id="public-feed">'
        index.write_text(markup.replace(marker,marker+html.escape(snapshot,quote=False),1),encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--site",action="store_true")
    args=parser.parse_args()
    publish()
    if args.site:
        stage()
