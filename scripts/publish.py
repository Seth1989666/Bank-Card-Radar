"""Generate static public feed. An automated scan NEVER refreshes verification dates."""
import json
import xml.etree.ElementTree as ET
from datetime import datetime,date
from email.utils import format_datetime
from pathlib import Path
from radar import ROOT,CN,read

def status(o, now):
    day=now.date()
    if date.fromisoformat(o["end"]) < day: return "expired"
    checked=datetime.fromisoformat(o["checked_at"]).astimezone(CN).date()
    if checked!=day: return "needs_recheck"
    if day<date.fromisoformat(o["start"]): return "upcoming"
    return "verified_today"

def publish(now=None, root=ROOT):
    now=now or datetime.now(CN)
    offers=read(root/"offers.json")
    data=root/"data"; data.mkdir(exist_ok=True)
    scan=read(data/"scan.json") if (data/"scan.json").exists() else None
    result={"version":2,"generated_at":now.isoformat(),"scan":scan["coverage"] if scan else None,"offers":[dict(o,status=status(o,now)) for o in offers],"notice":"公开条款不代表个人资格或库存；过期/待复核信息不直接推送。"}
    (data/"feed.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    rss=ET.Element("rss",version="2.0"); c=ET.SubElement(rss,"channel")
    ET.SubElement(c,"title").text="银行卡权益雷达 · 核验权益"
    ET.SubElement(c,"link").text="https://github.com/Seth1989666/Bank-Card-Radar"
    ET.SubElement(c,"description").text="仅当天复核且活动开始的公开权益，仍须本人核对资格。"
    for o in result["offers"]:
        if o["status"]!="verified_today": continue
        item=ET.SubElement(c,"item")
        for k,v in {"title":o["title"],"link":o["url"],"description":o["benefit"]+"；"+o["conditions"],"pubDate":format_datetime(datetime.fromisoformat(o["checked_at"]))}.items(): ET.SubElement(item,k).text=v
        ET.SubElement(item,"guid",isPermaLink="false").text=o["id"]
    ET.ElementTree(rss).write(data/"feed.xml",encoding="utf-8",xml_declaration=True)
    return result
if __name__=="__main__": publish()
