"""Offline matching only. Python 3.10+."""
import argparse
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from rules import blocked, flags, resolve, product_ids, trusted, trusted_domains

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home() / ".config" / "bank-card-radar"
CN = timezone(timedelta(hours=8))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_profile(p):
    if set(p) - set("province city categories platforms cards claimed ineligible registered watch_opening".split()):
        raise ValueError("请仅使用示例配置字段")
    for key in ("province", "city"):
        if key in p and not isinstance(p[key], str):
            raise ValueError("省市为可选字符串")
    for key in ("categories", "claimed", "ineligible", "registered"):
        if not isinstance(p[key], list) or not all(isinstance(v, str) for v in p[key]):
            raise ValueError("偏好和状态应为列表")
    if not isinstance(p.get("watch_opening", []), list) or not all(isinstance(v, str) for v in p.get("watch_opening", [])):
        raise ValueError("开卡关注银行应为列表")
    if not isinstance(p.get("platforms", []), list) or not all(isinstance(v, str) for v in p.get("platforms", [])):
        raise ValueError("平台应为列表")
    for c in p["cards"]:
        if "product_id" in c and (not isinstance(c["product_id"], str) or not resolve(c)):
            raise ValueError("卡种 ID 与银行或卡类不符")
        if set(c) - set("bank type product product_id issuer main invited".split()):
            raise ValueError("未知卡片字段")
        for k in ("main", "invited"):
            if k in c and type(c[k]) is not bool:
                raise ValueError("资格应为布尔值")
        product = c.get("product", "")
        if not isinstance(product, str) or len(product) > 60 or "@" in product or len(re.sub(r"\D", "", unicodedata.normalize("NFKC", product))) >= 7:
            raise ValueError("仅填写卡片产品名称，不得填写卡号、手机号或邮箱")
        if not c["bank"] or c["type"] not in ("信用卡", "借记卡"):
            raise ValueError("请检查银行或卡类")
    safe = dict(p, cards=[{k:v for k,v in c.items() if k != "product_id"} for c in p["cards"]])
    if re.search(r"\d{7,}", json.dumps(safe, ensure_ascii=False)):
        raise ValueError("请勿填写卡号或身份信息")


def normalize_product(value):
    return "".join(unicodedata.normalize("NFKC", value or "").casefold().split())


def compatible(c, o):
    if (o["bank"] not in ("不限银行卡", c["bank"])
            or (o.get("eligible_banks") and c["bank"] not in o["eligible_banks"])
            or o["type"] not in ("任意银行卡", c["type"])
            or o["issuer"] not in ("不限", c.get("issuer"))
            or (o.get("invited") and not c.get("invited"))
            or (o.get("main") and c.get("main") is not True)
            or o.get("card_requirement")):
        return False
    card = resolve(c)
    if o.get("excluded_product_ids") and (not card or card["id"] in o["excluded_product_ids"]):
        return False
    if o.get("network") and (not card or card.get("network") != o["network"]):
        return False
    if not (o.get("product_ids") or o["products"]):
        return True
    return bool(card and card["id"] in (o.get("product_ids") or product_ids(o)))


def match(offers, p, day, state, scan=None):
    check_profile(p)
    areas = {p.get("province", ""), p.get("city", "")} - {""}
    hidden = set(p["claimed"] + p["ineligible"])
    domains = trusted_domains()
    evidence = flags(scan)
    seen = set(state)
    items = []
    for o in offers:
        uid = o["id"]
        if not trusted(o,domains):
            raise ValueError("来源非注册银行域名")
        if blocked(o,evidence):
            continue
        if p.get("platforms") and not set(p["platforms"]).intersection(o.get("platforms",[])+o.get("payments",[])):
            continue
        start, end = map(date.fromisoformat, (o["start"], o["end"]))
        checked = datetime.fromisoformat(o["checked_at"]).astimezone(CN).date()
        if not start <= day <= end or checked != day or uid in hidden:
            continue
        if (p["categories"] and not set(o["category"]).intersection(p["categories"])) or areas.intersection(o["exclude"]):
            continue
        if o["region"] == "境外":
            if "跨境" not in p["categories"]:
                continue
        elif o.get("cities"):
            if not areas.intersection(o["cities"]):
                continue
        elif o["region"] not in areas | {"全国"}:
            continue
        if o.get("kind") == "opening_offer":
            if o["bank"] not in p.get("watch_opening", []):
                continue
        elif not any(compatible(c, o) for c in p["cards"]):
            continue
        keys = "bank type products product_ids excluded_product_ids region cities exclude issuer start end threshold benefit quota conditions channel action main invited network card_requirement".split()
        fingerprint = hashlib.sha256(json.dumps([o.get(k) for k in keys], ensure_ascii=False).encode()).hexdigest()[:16]
        prefix = uid + "/条款/"
        revision = prefix + fingerprint
        changed = any(k.startswith(prefix) for k in seen) and revision not in seen
        if changed:
            seen = {k for k in seen if not k.startswith(prefix)}
        seen.add(revision)
        events = ["首次匹配"]
        if o["action"] in ("报名", "领券") and uid not in p["registered"]:
            events.append("需" + o["action"])
        if (end - day).days <= 3:
            events.append("即将结束")
        new = [e for e in events if uid + "/" + e not in seen]
        if changed:
            new.append("条款变更")
        if new:
            seen.update(uid + "/" + e for e in new)
            items.append(dict(o, reminders=new, registered=uid in p["registered"], region_note="全国活动；具体城市和商户仍待本人确认" if not areas else "按配置地区匹配，实际资格待确认"))
    items.sort(key=lambda o: (o["threshold"] != "无消费要求", o["end"],
                              o["action"] == "购买", o["id"]))
    return items, sorted(seen)


def commit(path, state):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as tmp:
        json.dump(state, tmp, ensure_ascii=False)
    os.replace(tmp.name, path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--offers", type=Path, default=HOME / "offers.json")
    parser.add_argument("--commit", action="store_true", help="仅在确认送达后使用")
    args = parser.parse_args()
    if args.demo and args.commit:
        parser.error("演示不会写入状态")
    day = date(2026, 12, 26) if args.demo else datetime.now(CN).date()
    profile = read(ROOT / "profile.example.json" if args.demo else HOME / "profile.json")
    offers = read(ROOT / "data/first-scan-2026-12-26.json" if args.demo else args.offers)
    path = HOME / "state.json"
    previous = [] if args.demo or not path.exists() else read(path)
    scan = read(ROOT/"data/scan.json") if not args.demo and (ROOT/"data/scan.json").exists() else None
    items, state = match(offers, profile, day, previous, scan)
    print(json.dumps({"date": str(day), "demo": args.demo, "alerts": items,
                      "unverified_today": [o["id"] for o in offers if
                       datetime.fromisoformat(o["checked_at"]).astimezone(CN).date() != day]},
                     ensure_ascii=False, indent=2))
    if args.commit:
        commit(path, state)


if __name__ == "__main__":
    main()
