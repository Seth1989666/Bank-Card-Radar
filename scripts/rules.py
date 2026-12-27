"""Shared public source, verification and card identity rules. No network access."""
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
from unicodedata import normalize
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def normalized(value):
    return "".join(normalize("NFKC", value or "").casefold().split())


def trusted_domains(root=ROOT):
    hosts = {}
    for s in load(root/"sources.json") + load(root/"channels.json"):
        if s.get("domain"):
            hosts.setdefault(s.get("bank") or s["channel"], set()).add(s["domain"])
    return hosts


def trusted(o, hosts):
    url = urlsplit(o["url"])
    if url.scheme != "https" or url.username is not None or url.password is not None or url.port not in (None, 443):
        return False
    return any(("."+(url.hostname or "")).endswith("."+domain)
               for domain in hosts.get(o.get("publisher", o["bank"]), set()))


def flags(scan):
    return {(r["id"],r["url"]):r for r in (scan or {}).get("offer_checks", []) if r.get("review_required")}


def blocked(o, evidence):
    if o.get("review_required"):
        return True
    r = evidence.get((o["id"],o["url"]))
    return bool(r and (not r.get("flagged_at") or datetime.fromisoformat(r["flagged_at"]) >
                        datetime.fromisoformat(o["checked_at"])))


@lru_cache(maxsize=2)
def catalog(root=ROOT):
    data = load(root/"data/catalog.json")
    names = {b["id"]: b["name"] for b in data["banks"]}
    products, labels = {}, {}
    for card in data["products"]:
        bank = names[card["bank_id"]]
        products[card["id"]] = dict(card,bank=bank)
        for name in [card["name"], *card["aliases"]]:
            key = bank,card["type"],normalized(name)
            if key in labels and labels[key] != card["id"]:
                labels[key] = None  # ambiguous alias
            else:
                labels[key] = card["id"]
    return products, labels


def resolve(c, root=ROOT):
    products, labels = catalog(root)
    key = c["bank"], c["type"], normalized(c.get("product"))
    product = products.get(c.get("product_id") or labels.get(key))
    if product and (product["bank"], product["type"]) == key[:2]:
        return product


def product_ids(o, root=ROOT):
    ids = set(o.get("product_ids", []))
    for name in o["products"]:
        card = resolve(dict(bank=o["bank"],type=o["type"],product=name), root)
        if card:
            ids.add(card["id"])
    return sorted(ids)
