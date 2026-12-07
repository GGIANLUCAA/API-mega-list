"""Public read-only gateway. No tokens, arbitrary URLs, redirects or paid jobs."""
import json, re, sys, time, socket
from datetime import datetime, timezone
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
    if op in ("product.food","prices.open"):
        if not isinstance(arg,str) or not re.fullmatch(r"[0-9]{8,14}",arg): raise ValueError("barcode required")
        if op=="product.food":
            return "https://world.openfoodfacts.org/api/v2/product/"+arg+".json?fields=code,product_name,brands,quantity", lambda d: {"found":d.get("status")==1,"product":d.get("product",{})}
        return "https://prices.openfoodfacts.org/api/v1/prices?"+urlencode({"product_code":arg,"size":3}), lambda d: {"total":d["total"],"observations":[{"price":x.get("price"),"currency":x.get("currency"),"date":x.get("date"),"unit":x.get("price_per"),"product_code":x.get("product_code")} for x in d["items"][:3]]}
    if op=="knowledge.wikidata":
        return "https://www.wikidata.org/w/api.php?"+urlencode({"action":"wbsearchentities","search":query(arg),"language":"en","format":"json","limit":3}), lambda d: {"matches":[{k:x.get(k) for k in ("id","label","description")} for x in d["search"]]}
    if op=="vehicle.models":
        if not isinstance(arg,str) or not re.fullmatch(r"[A-Za-z0-9 -]{1,50}",arg): raise ValueError("vehicle make")
        from urllib.parse import quote
        return "https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/"+quote(arg,safe="")+"?format=json", lambda d: {"count":d["Count"],"models":[x.get("Model_Name") for x in d["Results"][:8]],"scope":"US-market vPIC"}
    if op=="books.openlibrary":
        return "https://openlibrary.org/search.json?"+urlencode({"q":query(arg),"fields":"key,title,author_name,first_publish_year","limit":3}), lambda d: {"total":d["numFound"],"matches":[{k:x.get(k) for k in ("key","title","author_name","first_publish_year")} for x in d["docs"]]}
    if op=="art.artic":
        return "https://api.artic.edu/api/v1/artworks/search?"+urlencode({"q":query(arg),"query[term][is_public_domain]":"true","limit":3,"fields":"id,title,artist_display,image_id,is_public_domain"}), lambda d: {"total":d["pagination"]["total"],"matches":[{k:x.get(k) for k in ("id","title","artist_display","image_id","is_public_domain")} for x in d["data"] if x.get("is_public_domain") is True],"image_rights_review_required":True}
    if op=="research.crossref":
        return "https://api.crossref.org/works?"+urlencode({"query.bibliographic":query(arg),"rows":3,"select":"DOI,title,published"}), lambda d: {"total":d["message"]["total-results"],"matches":d["message"]["items"]}
    if op=="companies.gleif":
        return "https://api.gleif.org/api/v1/lei-records?"+urlencode({"filter[entity.legalName]":query(arg),"page[size]":3}), lambda d: {"total":d["meta"]["pagination"]["total"],"matches":[{"lei":x["id"],"name":x["attributes"]["entity"]["legalName"]["name"],"jurisdiction":x["attributes"]["entity"].get("jurisdiction"),"status":x["attributes"]["registration"]["status"]} for x in d["data"]]}
    if op=="art.cleveland":
        return "https://openaccess-api.clevelandart.org/api/artworks/?"+urlencode({"q":query(arg),"cc0":1,"has_image":1,"limit":3}), lambda d: {"matches":[{k:x.get(k) for k in ("id","title","creation_date","url","share_license_status")} for x in d["data"]],"image_rights_review_required":True}
    if op=="images.commons":
        return "https://commons.wikimedia.org/w/api.php?"+urlencode({"action":"query","generator":"search","gsrsearch":query(arg),"gsrnamespace":6,"gsrlimit":3,"prop":"imageinfo","iiprop":"url|extmetadata","iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist","format":"json","formatversion":2}), lambda d: {"matches":[{"title":x.get("title"),"url":i.get("descriptionurl"),"image_url":i.get("url"),"license":i.get("extmetadata",{}).get("LicenseShortName",{}).get("value"),"license_url":i.get("extmetadata",{}).get("LicenseUrl",{}).get("value")} for x in d.get("query",{}).get("pages",[]) for i in x.get("imageinfo",[])],"image_rights_review_required":True}
    if op=="research.europepmc":
        return "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"+urlencode({"query":query(arg),"format":"json","pageSize":3,"resultType":"lite"}), lambda d: {"total":d["hitCount"],"matches":[{k:x.get(k) for k in ("title","doi","pmid","pubYear","isOpenAccess")} for x in d["resultList"]["result"]]}
    if op=="software.npm":
        return "https://registry.npmjs.org/-/v1/search?"+urlencode({"text":query(arg),"size":3}), lambda d: {"total":d["total"],"matches":[{k:x["package"].get(k) for k in ("name","version","description","links")} for x in d["objects"]]}
    if op=="vehicle.recalls.us":
        if not isinstance(arg,str) or not re.fullmatch(r"[A-Za-z0-9 -]{1,30},[A-Za-z0-9 -]{1,40},(19|20)[0-9]{2}",arg): raise ValueError("make,model,year required")
        make,model,year=arg.split(",")
        return "https://api.nhtsa.gov/recalls/recallsByVehicle?"+urlencode({"make":make,"model":model,"modelYear":year}), lambda d: {"count":d["Count"],"matches":[{"campaign":x.get("NHTSACampaignNumber"),"component":x.get("Component"),"reported":x.get("ReportReceivedDate"),"summary":str(x.get("Summary",""))[:300]} for x in d["results"][:3]],"scope":"US recalls by model year; not VIN-specific"}
    if op=="data.fr":
        return "https://www.data.gouv.fr/api/1/datasets/?"+urlencode({"q":query(arg),"page_size":3}), lambda d: {"total":d["total"],"matches":[{"title":x.get("title"),"url":x.get("page"),"last_modified":x.get("last_modified"),"license":x.get("license")} for x in d["data"]]}
    if op=="economy.worldbank":
        if not isinstance(arg,str) or not re.fullmatch(r"[A-Z]{3}",arg): raise ValueError("country ISO3 required")
        return "https://api.worldbank.org/v2/country/"+arg+"/indicator/NY.GDP.MKTP.CD?format=json&mrv=3", lambda d: {"matches":[{"country":x["country"]["value"],"year":x["date"],"gdp_usd":x["value"]} for x in d[1] if x["value"] is not None],"indicator":"GDP current US dollars"}
    if op=="software.github.search":
        return "https://api.github.com/search/repositories?"+urlencode({"q":query(arg),"sort":"stars","per_page":3}), lambda d: {"total":d["total_count"],"matches":[{k:x.get(k) for k in ("full_name","html_url","stargazers_count","description","updated_at")} for x in d["items"]]}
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
    receipts=[]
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
                req=Request(url,headers={"User-Agent":"KeylessGateway/1.5 (https://github.com/GGIANLUCAA/API-mega-list)","Accept":"application/json"})
                with build_opener(NoRedirect()).open(req,timeout=10) as r:
                    receipt["http"]=r.status
                    raw=r.read(524289)
                if len(raw)>524288: raise ValueError("response cap")
                data=extract(json.loads(raw))
                empty=any(data.get(k)==0 for k in ("total","count") if k in data) or data.get("found") is False or ("matches" in data and not data["matches"]) or ("actors" in data and not data["actors"])
                receipt.update(status="NO_MATCH" if empty else "DATA_OK",data=data)
            except socket.gaierror:
                receipt.update(dns="FAIL",status="DNS_ERROR")
            except HTTPError as e:
                receipt.update(status="HTTP_ERROR",http=e.code)
                if e.code in (401,403,429): blocked.add(host)
            except Exception as e:
                receipt.update(status="UNVERIFIED",error=type(e).__name__)
        receipt["ms"]=round((time.monotonic()-start)*1000)
        receipt["checked_at"]=datetime.now(timezone.utc).isoformat()
        receipts.append(receipt)
        print("GATEWAY_RECEIPT "+json.dumps(receipt,ensure_ascii=True),flush=True)
        time.sleep(2)
    return receipts

def read_request(path):
    if path.stat().st_size>4096: raise ValueError("request cap")
    doc=json.loads(path.read_text(encoding="utf-8"))
    validate(doc)
    if path.parent==Path("gateway/requests") and path.name!=doc["id"]+".json":
        raise ValueError("request id must match filename")
    return doc

def run_request(path):
    doc=read_request(path)
    receipts=execute(doc)
    report={"schema":1,"id":doc["id"],"request":doc,"receipts":receipts,"credential_used":False,"paid_actor_executed":False}
    Path("gateway-result.json").write_text(json.dumps(report,ensure_ascii=True,indent=2)+"\n",encoding="utf-8")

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
    for op,arg in (("product.food","3017620422003"),("prices.open","3017620422003"),("knowledge.wikidata","linoleum"),("vehicle.models","Fiat")):
        assert operation({"op":op,"arg":arg})[0].startswith("https://")
    for op,arg in (("books.openlibrary","Italian design"),("art.artic","Monet"),("research.crossref","linoleum"),("companies.gleif","Ferrari")):
        assert operation({"op":op,"arg":arg})[0].startswith("https://")
    for op,arg in (("art.cleveland","Monet"),("images.commons","linoleum"),("research.europepmc","vinyl flooring"),("software.npm","json schema")):
        assert operation({"op":op,"arg":arg})[0].startswith("https://")
    for op,arg in (("vehicle.recalls.us","Dodge,Journey,2018"),("data.fr","caravanes"),("economy.worldbank","ITA"),("software.github.search","price comparison")):
        assert operation({"op":op,"arg":arg})[0].startswith("https://")
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"test.json"
        path.write_text(json.dumps(good))
        assert read_request(path)==good
        path.write_text("x"*4097)
        try: read_request(path)
        except ValueError: pass
        else: raise AssertionError("oversized request accepted")
    with patch.object(Path,"stat",return_value=type("S",(),{"st_size":100})()), patch.object(Path,"read_text",return_value=json.dumps(good)):
        try: read_request(Path("gateway/requests/mismatch.json"))
        except ValueError: pass
        else: raise AssertionError("mismatched id accepted")
    print("GATEWAY_OFFLINE_TEST_OK: 28 checks")

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]: self_test()
    elif sys.argv[1:]==["--run"]:
        run_request(Path("gateway/request.json"))
    elif len(sys.argv)==3 and sys.argv[1]=="--run-request":
        path=Path(sys.argv[2])
        if path.parent!=Path("gateway/requests") or not re.fullmatch(r"[a-z0-9-]{1,64}\.json",path.name) or path.is_symlink():
            raise ValueError("invalid request path")
        run_request(path)
    else: raise SystemExit("use --self-test, --run or --run-request PATH")
