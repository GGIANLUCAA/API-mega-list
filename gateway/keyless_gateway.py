"""Public read-only gateway. No tokens, arbitrary URLs, redirects or paid jobs."""
import json, re, sys, time, socket
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None

def query(value):
    if not isinstance(value,str) or not 1<=len(value)<=100 or not re.fullmatch(r"[\w .,'-]+",value):
        raise ValueError("invalid public search term")
    return value

def operation(item):
    if not isinstance(item,dict) or set(item)!={"op","arg"}: raise ValueError("invalid operation fields")
    op,arg=item["op"],item["arg"]
    if op=="currency.ecb":
        if not isinstance(arg,str) or not re.fullmatch(r"[A-Z]{3}(,[A-Z]{3}){0,3}",arg): raise ValueError("currency codes")
        return "https://api.frankfurter.dev/v1/latest?"+urlencode({"base":"EUR","symbols":arg}), lambda d: {"date":d["date"],"base":d["base"],"rates":d["rates"]}
    if op=="supplier.fr":
        return "https://recherche-entreprises.api.gouv.fr/search?"+urlencode({"q":query(arg),"per_page":3}), lambda d: {"total":d["total_results"],"companies":[{"name":x.get("nom_complet"),"siren":x.get("siren"),"activity":x.get("activite_principale")} for x in d["results"]]}
    if op=="catalog.apify":
        return "https://api.apify.com/v2/store?"+urlencode({"search":query(arg),"limit":3}), lambda d: {"actors":[{"id":x["username"]+"/"+x["name"],"title":x.get("title")} for x in d["data"]["items"]],"executed":False}
    if op=="github.public":
        if not isinstance(arg,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,39}/[A-Za-z0-9_.-]{1,100}",arg) or any(x in (".","..") for x in arg.split("/")): raise ValueError("repository name")
        return "https://api.github.com/repos/"+arg, lambda d: {"repo":d["full_name"],"private":d["private"],"stars":d["stargazers_count"]}
    raise ValueError("operation not approved")

def validate(doc):
    if not isinstance(doc,dict) or set(doc)!={"version","id","operations"} or doc["version"]!=1: raise ValueError("request schema")
    if not isinstance(doc["id"],str) or not re.fullmatch(r"[a-z0-9-]{1,64}",doc["id"]): raise ValueError("request id")
    ops=doc["operations"]
    if not isinstance(ops,list) or not 1<=len(ops)<=4: raise ValueError("operation count")
    prepared=[operation(x) for x in ops]
    if len({u for u,_ in prepared})!=len(prepared): raise ValueError("duplicate operations")
    return prepared

def execute(doc):
    prepared=validate(doc)
    blocked=set()
    for item,(url,extract) in zip(doc["operations"],prepared):
        host=urlsplit(url).hostname
        receipt={"id":doc["id"],"op":item["op"],"host":host,"credential_used":False,"paid_actor_executed":False}
        start=time.monotonic()
        if host in blocked:
            receipt["status"]="HOST_HOLD"
        else:
            try:
                socket.getaddrinfo(host,443)
                receipt["dns"]="OK"
                req=Request(url,headers={"User-Agent":"KeylessGateway/1.0","Accept":"application/json"})
                with build_opener(NoRedirect()).open(req,timeout=10) as r:
                    receipt["http"]=r.status
                    raw=r.read(524289)
                if len(raw)>524288: raise ValueError("response cap")
                receipt.update(status="DATA_OK",data=extract(json.loads(raw)))
            except socket.gaierror:
                receipt.update(dns="FAIL",status="DNS_ERROR")
            except HTTPError as e:
                receipt.update(status="HTTP_ERROR",http=e.code)
                if e.code in (401,403,429): blocked.add(host)
            except Exception as e:
                receipt.update(status="UNVERIFIED",error=type(e).__name__)
        receipt["ms"]=round((time.monotonic()-start)*1000)
        print("GATEWAY_RECEIPT "+json.dumps(receipt,ensure_ascii=True),flush=True)
        time.sleep(2)

def self_test():
    good={"version":1,"id":"test","operations":[{"op":"supplier.fr","arg":"revetement sol"}]}
    assert validate(good)[0][0].startswith("https://recherche-entreprises.api.gouv.fr/")
    bad=[{"op":"arbitrary","arg":"https://example.com"},{"op":"supplier.fr","arg":"https://example.com"},{"op":"currency.ecb","arg":"USD&token=x"},{"op":"github.public","arg":"../foo"},{"op":"catalog.apify","arg":"x","token":"x"}]
    for item in bad:
        try: validate({**good,"operations":[item]})
        except ValueError: pass
        else: raise AssertionError("invalid request accepted")
    for ops in ([],good["operations"]*2,good["operations"]*5):
        try: validate({**good,"operations":ops})
        except ValueError: pass
        else: raise AssertionError("invalid count or duplicate")
    print("GATEWAY_OFFLINE_TEST_OK: 9 checks")

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]: self_test()
    elif sys.argv[1:]==["--run"]:
        path=Path("gateway/request.json")
        if path.stat().st_size>4096: raise ValueError("request cap")
        execute(json.loads(path.read_text(encoding="utf-8")))
    else: raise SystemExit("use --self-test or --run")
