"""Public-only discovery. No credentials, private APIs, or financial actions."""
import argparse
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser
from radar import ROOT, CN, read

AGENT = "BankCardRadar/0.2 (+public offer discovery)"
KEYWORDS = re.compile(r"优惠|活动|权益|开卡|新客|领券|立减|满减|积分|返现|返刷卡金|年费|达标|联名卡|支付|返利")
BANNED = re.compile(r"登录|注册|身份证|账户查询|立即申请|下载App|安全中心|个人网银|联系我们|客户服务|忘记密码|验证码")
TIMEOUT = 8
CAP = 2_000_000

def allowed(url, domain):
    p = urlsplit(url)
    host = p.hostname or ""
    return p.scheme == "https" and not p.username and not p.password and p.port in (None, 443) and (host == domain or host.endswith("." + domain))

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def request(url, domain):
    if not allowed(url, domain):
        raise ValueError("outside registered domain")
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept":"text/html,text/plain,*/*;q=.2"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=TIMEOUT) as res:
        b = res.read(CAP + 1)
        if len(b) > CAP:
            raise ValueError("response too large")
        enc = res.headers.get_content_charset() or "utf-8"
        if not res.headers.get_content_type().startswith("text/"):
            raise ValueError("non-text source")
        return b.decode(enc, errors="replace")

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.a = None
        self.label = []
        self.text = []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style","noscript"):
            self.skip += 1
        if not self.skip and tag == "a":
            d=dict(attrs)
            self.a=d.get("href")
            self.label=[]
            if d.get("title"):
                self.label.append(d["title"])
    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)
            if self.a:
                self.label.append(data)
    def handle_endtag(self, tag):
        if tag in ("script","style","noscript"):
            self.skip=max(0,self.skip-1)
        if tag == "a" and self.a is not None:
            self.links.append((self.a," ".join(self.label)))
            self.a=None
            self.label=[]

def candidates(html, url, domain):
    p=Page()
    p.feed(html)
    result={}
    for href,label in p.links:
        title = re.sub(r"\s+"," ",label).replace("\u200d","").strip()
        words=title.split()
        if len(words)%2==0 and words[:len(words)//2]==words[len(words)//2:]: title=" ".join(words[:len(words)//2])
        if not (5 < len(title) <= 90 and KEYWORDS.search(title)) or BANNED.search(title):
            continue
        dest=urlsplit(urljoin(url,href))
        # Do not follow or reproduce unreviewed tracking/affiliate query strings.
        if dest.query or dest.fragment or not allowed(dest.geturl(),domain):
            continue
        u=urlunsplit((dest.scheme,dest.netloc,dest.path,"",""))
        if u==url or not dest.path.lower().endswith((".html",".htm",".shtml")):
            continue
        result[u]=title[:80]
    normalized = " ".join(" ".join(p.text).split())
    # Hash only. Do not republish page body.
    digest=hashlib.sha256(normalized.encode()).hexdigest()
    return digest, result

def robots_allowed(url, domain, cache):
    p=urlsplit(url)
    root=f"{p.scheme}://{p.netloc}/robots.txt"
    if root not in cache:
        rp=RobotFileParser()
        try:
            rp.parse(request(root,domain).splitlines())
        except urllib.error.HTTPError as e:
            # 404 means robots absent. Other denials are not worked around.
            if e.code==404:
                rp.parse([])
            else:
                cache[root]=None
                return False
        except Exception:
            cache[root]=None
            return False
        cache[root]=rp
    rp=cache[root]
    return bool(rp and rp.can_fetch(AGENT,url))

def scan(sources, old, fetch=request, permit=robots_allowed, delay=1.2, limit=None):
    now=datetime.now(CN).isoformat(timespec="seconds")
    seen=set()
    robots={}
    prior={x["url"]:x for x in old.get("sources",[])}
    prior_leads={x["url"]:x for x in old.get("leads",[])}
    leads=dict(prior_leads)
    rows=[]
    for src in sources[:limit]:
        url,domain,bank=src["url"],src["domain"],src["bank"]
        if url in seen: continue
        seen.add(url)
        row=dict(bank=bank,url=url,attempted_at=now,status="unavailable")
        if not allowed(url,domain):
            row["status"]="outside_registry"; rows.append(row); continue
        try:
            if not permit(url,domain,robots):
                row["status"]="robots_or_access_unconfirmed"
                rows.append(row); continue
            html=fetch(url,domain)
            digest,new=candidates(html,url,domain)
            if not html.strip() or not KEYWORDS.search(html) or re.search(r"<title>[^<]*(?:captcha|访问验证|访问受限|安全验证|人机验证|access denied|forbidden)",html,re.I):
                row["status"]="unreadable_or_access_gate"
            else:
                row.update(status="read",digest=digest,changed=digest!=prior.get(url,{}).get("digest"),candidate_count=len(new))
                for u,title in new.items():
                    existing=leads.get(u,{})
                    leads[u]={**existing,"url":u,"title":title,"bank_or_publisher":bank,"status":"unverified","first_seen":existing.get("first_seen",now),"last_seen":now,"source_index":url}
                if row["changed"]:
                    existing=leads.get(url,{})
                    leads[url]={**existing,"url":url,"title":f"{bank}：活动页首次读取或内容变化","bank_or_publisher":bank,"status":"unverified","first_seen":existing.get("first_seen",now),"last_seen":now,"source_index":url}
        except urllib.error.HTTPError as e:
            row["status"]="http_"+str(e.code)
        except (OSError, ValueError, UnicodeError, TimeoutError):
            row["status"]="unavailable"
        rows.append(row)
        if delay: time.sleep(delay)
    # Light, bounded public detail retrieval; hash changes, with no copied text.
    domains={x["bank"]:x["domain"] for x in sources}
    detail_count=0
    for lead in sorted(leads.values(),key=lambda x:(x.get("detail_attempted_at",""),x["first_seen"])):
        if detail_count>=8: break
        u=lead["url"]; domain=domains.get(lead["bank_or_publisher"])
        if not domain or u in seen or not allowed(u,domain): continue
        lead["detail_attempted_at"]=now; detail_count+=1
        try:
            if not permit(u,domain,robots):
                lead["detail_status"]="robots_or_access_unconfirmed"; continue
            html=fetch(u,domain)
            if not html.strip() or not KEYWORDS.search(html) or re.search(r"<title>[^<]*(?:captcha|访问验证|安全验证|access denied)",html,re.I):
                lead["detail_status"]="unreadable_or_access_gate"; continue
            digest,_=candidates(html,u,domain)
            lead["detail_changed"]=digest!=lead.get("detail_digest")
            lead["detail_digest"]=digest; lead["detail_status"]="read"
        except (OSError, ValueError, UnicodeError, TimeoutError):
            lead["detail_status"]="unavailable"
        finally:
            if delay: time.sleep(delay)
    # Retain pending leads for at most 30 days, bounded for public feed.
    leads=[v for v in leads.values() if (datetime.now(CN)-datetime.fromisoformat(v["last_seen"])).days<=30]
    leads=sorted(leads,key=lambda x:(x["last_seen"],x["url"]),reverse=True)[:800]
    return {"version":2,"generated_at":now,"coverage":{"attempted":len(rows),"read":sum(x["status"]=="read" for x in rows),"failed_or_unverified":sum(x["status"]!="read" for x in rows),"detail_attempts":detail_count},"sources":rows,"leads":leads,"notice":"机器发现线索；尚未核验有效期、资格、名额。不可直接当成可领优惠。"}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--limit",type=int)
    ap.add_argument("--output",type=Path,default=ROOT/"data/scan.json")
    args=ap.parse_args()
    old=read(args.output) if args.output.exists() else {}
    o=scan(read(ROOT/"sources.json"),old,limit=args.limit)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(o,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(o["coverage"],ensure_ascii=False))
if __name__=="__main__": main()
