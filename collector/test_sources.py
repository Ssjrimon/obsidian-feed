#!/usr/bin/env python3
"""Test current and candidate public feeds: HTTP, parsing, freshness and conditional requests.
Candidates are tested only; they are never added to the published event collection.
Run: python3 collector/test_sources.py [--feeds-kt /path/to/Feeds.kt]
"""
import argparse, calendar, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import feedparser, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run import RSS, UA, IDENTIFIED_UA, IDENTIFIED_FIRST

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "etag-support.json")

# Snapshot of the app's additional public feeds on main, 2027-01-01.
APP_EXTRA = {
 "DW all":"https://rss.dw.com/rdf/rss-en-all",
 "BBC News US and Canada":"https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml",
 "NPR 1001":"https://feeds.npr.org/1001/rss.xml",
 "Reuters via Google News":"https://news.google.com/rss/search?q=site:reuters.com+when:1d&hl=en-US&gl=US&ceid=US:en",
 "Jerusalem Post":"https://www.jpost.com/rss/rssfeedsisraelnews.aspx",
 "Jerusalem Post Middle East":"https://www.jpost.com/rss/rssfeedsmiddleeastnews.aspx",
 "Ynet":"https://www.ynet.co.il/Integration/StoryRss3082.xml",
 "Al-Monitor":"https://www.al-monitor.com/rss",
 "GN Levant":"https://news.google.com/rss/search?q=Syria+OR+Lebanon+OR+Iraq+when:2d&hl=en-US&gl=US&ceid=US:en",
 "GN Houthis":"https://news.google.com/rss/search?q=Houthi+OR+Hezbollah+OR+Iraq+militia+OR+Syria+drone+when:1d&hl=en&gl=US&ceid=US:en",
 "Stars and Stripes":"https://subscribe.stripes.com/rss/top-news.xml",
 "The War Zone":"https://www.twz.com/feed",
 "Ars Technica":"https://feeds.arstechnica.com/arstechnica/index",
 "MIT Technology Review":"https://www.technologyreview.com/feed/",
 "BBC Tech":"https://feeds.bbci.co.uk/news/technology/rss.xml",
 "NASA":"https://www.nasa.gov/feed/",
 "Cybersecurity Dive":"https://www.cybersecuritydive.com/feeds/news/",
 "CISA advisories":"https://www.cisa.gov/cybersecurity-advisories/all.xml",
 "CISA KEV":"https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
 "DVIDS":"https://www.dvidshub.net/rss/unit/72",
 "US War Department":"https://www.war.gov/DesktopModules/ArticleCS/RSS.ashx?ContentType=1&Site=945&max=10",
 "gCaptain":"https://gcaptain.com/feed/",
 "PBS NewsHour":"https://www.pbs.org/newshour/feeds/rss/world",
 "Axios":"https://api.axios.com/feed/",
 "RNZ Pacific":"https://www.rnz.co.nz/rss/pacific.xml",
 "Post-Courier":"https://postcourier.com.pg/feed/",
 "Islands Business":"https://islandsbusiness.com/feed/",
 "The Irrawaddy":"https://www.irrawaddy.com/feed",
 "Bangkok Post":"https://www.bangkokpost.com/rss/data/most-recent.xml",
 "Straits Times":"https://www.straitstimes.com/news/singapore/rss.xml",
 "Taipei Times":"https://www.taipeitimes.com/xml/index.rss",
 "38 North":"https://www.38north.org/feed/",
 "The Hindu":"https://www.thehindu.com/feeder/default.rss",
 "Somali Guardian":"https://www.somaliguardian.com/feed/",
 "Radio Dabanga":"https://www.dabangasudan.org/en/all-news/feed",
 "Premium Times":"https://www.premiumtimesng.com/feed/",
 "Punch":"https://punchng.com/feed/",
 "Ethiopia Insight":"https://www.ethiopia-insight.com/feed/",
 "Fana":"https://www.fanamc.com/english/feed/",
 "Sahelien":"https://sahelien.com/en/feed/",
 "InSight Crime":"https://insightcrime.org/feed/",
 "Sana'a Center":"https://sanaacenter.org/feed",
 "Eye on the Arctic":"https://www.rcinet.ca/eye-on-the-arctic/feed/",
 "Polar Journal":"https://polarjournal.net/feed/",
 "ReliefWeb app headlines":"https://reliefweb.int/updates/rss.xml?view=headlines",
 "USGS significant week":"https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_week.geojson",
 "USGS 4.5 day":"https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson",
 "GDACS events":"https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=EQ;TC;FL;VO;WF;DR&alertlevel=Orange;Red",
 "WHO outbreaks":"https://www.who.int/api/news/diseaseoutbreaknews?$orderby=PublicationDateAndTime%20desc&$top=8&$select=Title,OverrideTitle,UseOverrideTitle,PublicationDateAndTime,UrlName,Summary,DonId",
 "EONET storms":"https://eonet.gsfc.nasa.gov/api/v3/events?status=open&limit=8&category=severeStorms",
 "EONET volcanoes":"https://eonet.gsfc.nasa.gov/api/v3/events?status=open&limit=8&category=volcanoes",
 "FEMA declarations":"https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries?$top=80&$orderby=declarationDate%20desc&$select=disasterNumber,declarationTitle,state,declarationDate,incidentType",
 "US Tsunami messages":"https://www.tsunami.gov/events/xml/PHEBAtom.xml",
}
CANDIDATES = {
 "Japan Times":("Japan","https://www.japantimes.co.jp/feed/"),
 "ANTARA English":("Indonesia","https://en.antaranews.com/rss/news.xml"),
 "BMKG earthquakes":("Indonesia","https://data.bmkg.go.id/DataMKG/TEWS/gempaterkini.json"),
 "CBC Canada":("Canada","https://www.cbc.ca/webfeed/rss/rss-canada"),
 "Yemen Monitor English":("Yemen","https://www.yemenmonitor.com/en/feed"),
 "Haitian Times":("Caribbean / Cuba and Haiti","https://haitiantimes.com/feed/"),
 "The Haitian Times news":("Caribbean / Cuba and Haiti","https://haitiantimes.com/category/news/feed/"),
 "SCMP China":("China","https://www.scmp.com/rss/4/feed"),
 "NOAA SWPC alerts":("Global hazards","https://services.swpc.noaa.gov/products/alerts.json"),
 "UK FCDO travel advice":("Global travel","https://www.gov.uk/foreign-travel-advice.atom"),
 "Smithsonian weekly volcanoes":("Global hazards","https://volcano.si.edu/news/WeeklyVolcanoRSS.xml"),
 "CDC travel health notices":("Global health","https://wwwnc.cdc.gov/travel/rss/notices.xml"),
 "NOAA NHC Atlantic":("Atlantic / Caribbean hazards","https://www.nhc.noaa.gov/index-at.xml"),
 "NOAA NHC current storms":("Global hazards","https://www.nhc.noaa.gov/CurrentStorms.json"),
 "NWS severe alerts":("United States hazards","https://api.weather.gov/alerts/active?status=actual&message_type=alert&severity=Extreme,Severe"),
 "USAF":(None,None),
}
for k in ["USAF","The Haitian Times news"]:
 CANDIDATES.pop(k,None)

EMPTY_OK = {"USGS significant week","USGS 4.5 day","GDACS events","EONET storms","EONET volcanoes","US Tsunami messages","NOAA NHC Atlantic","NOAA NHC current storms","NWS severe alerts"}

def count_content(r):
    text=r.content
    ctype=r.headers.get("Content-Type","").lower()
    strip=text.lstrip(b"\xef\xbb\xbf \r\n\t")
    if "json" in ctype or strip[:1] in (b"{",b"["):
        d=json.loads(text)
        if isinstance(d,list): return "json",len(d),None,[]
        for key in ("features","value","events","activeStorms","vulnerabilities","FederalDisasterDeclarationsSummaries"):
            if isinstance(d,list): break
        for key in ("features","value","events","activeStorms","vulnerabilities","DisasterDeclarationsSummaries"):
            if isinstance(d.get(key),list): return "json",len(d[key]),None,[]
        if isinstance(d.get("Infogempa"),dict):
            g=d["Infogempa"].get("gempa")
            if isinstance(g,dict): g=[g]
            if isinstance(g,list): return "json",len(g),None,[]
        raise ValueError("unrecognized JSON structure")
    f=feedparser.parse(text)
    if not f.get("version"):
        if b"Just a moment..." in text[:3000]:
            raise ValueError("challenge page instead of feed")
        raise ValueError("not a recognized RSS/Atom feed")
    dates=[calendar.timegm(e.get("published_parsed") or e.get("updated_parsed")) for e in f.entries if e.get("published_parsed") or e.get("updated_parsed")]
    newest=max(dates) if dates else None
    samples=[{"title":re.sub("<[^>]+>","",e.get("title","")).strip(),"url":e.get("link",""),"published":e.get("published") or e.get("updated")} for e in f.entries[:3]]
    return f.version,len(f.entries),newest,samples

def probe(job):
    name,url,group,region=job
    row={"url":url,"group":group,"etag":None,"lastModified":None,"http":None,"items":0,"parsed":False,"conditionalHttp":None,"newestItemUtc":None,"status":"error","error":None}
    if region: row["region"]=region
    identifying={"User-Agent":IDENTIFIED_UA["User-Agent"]}
    headers={**UA,**identifying} if group in ("candidate","app") or name in IDENTIFIED_FIRST else dict(UA)
    try:
        r=requests.get(url,headers=headers,timeout=20)
        # One retry with the other ordinary client identification when the same
        # public feed answers nothing usable. Do not retry rate limits.
        if group!="candidate" and r.status_code in (200,202,403):
            try:
                _,n0,_,_=count_content(r) if r.status_code==200 else ("",0,None,[])
            except ValueError:
                n0=0
            if not n0 and name not in EMPTY_OK:
                alt={**UA,**identifying} if headers.get("User-Agent")==UA["User-Agent"] else dict(UA)
                if alt.get("User-Agent")!=headers.get("User-Agent"):
                    try:
                        r2=requests.get(url,headers=alt,timeout=20)
                        if r2.status_code==200 and count_content(r2)[1]>0:
                            r=r2;headers=alt
                    except (requests.RequestException,ValueError):
                        pass
        row["client"]="identifying" if headers.get("User-Agent")==IDENTIFIED_UA["User-Agent"] else "browser-compatible"
        row["http"]=r.status_code
        row["etag"]=r.headers.get("ETag")
        row["lastModified"]=r.headers.get("Last-Modified")
        if r.status_code==204 and name in EMPTY_OK:
            row.update(parsed=True,status="empty")
            return name,row
        if r.status_code!=200:
            row["error"]=f"http {r.status_code}"
            row["etag"]=None;row["lastModified"]=None
            return name,row
        fmt,n,newest,samples=count_content(r)
        row.update(format=fmt,items=n,parsed=True)
        if newest:
            row["newestItemUtc"]=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(newest))
        if group=="candidate": row["samples"]=samples
        row["status"]="live" if n else ("empty" if name in EMPTY_OK else "empty")
        if n and newest and time.time()-newest>14*86400 and name not in EMPTY_OK:
            row["status"]="stale"
        cond={}
        if row["etag"]: cond["If-None-Match"]=row["etag"]
        if row["lastModified"]: cond["If-Modified-Since"]=row["lastModified"]
        if cond:
            try:
                c=requests.get(url,headers={**headers,**cond},timeout=20,stream=True)
                row["conditionalHttp"]=c.status_code
                c.close()
            except Exception as ex:
                row["conditionalError"]=str(ex)[:160]
    except Exception as ex:
        row["error"]=str(ex)[:160]
    return name,row

def app_from_file(path):
    text=open(path,encoding="utf-8").read()
    start=text.index("val ALL")
    end=text.index("val PRIMARY_PUBLISHERS",start)
    urls={}
    for m in re.finditer(r'"(https://(?:[^"\\]|\\.)*)"',text[start:end]):
        u=m.group(1).replace("\\$","$").replace('\\"','"')
        urls[u]=True
    return list(urls)

def probe_with_fallback(job):
    name,row=probe(job)
    if name=="ReliefWeb Headlines" and row["status"]=="error":
        alt="https://reliefweb.int/updates/rss.xml?view=headlines"
        _,fallback=probe((name,alt,job[2],job[3]))
        fallback["originalUrl"]=job[1]
        fallback["originalError"]=row["error"]
        if fallback["status"]=="live":
            return name,fallback
    return name,row

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--feeds-kt",help="current app Feeds.kt; refreshes the list of app feeds")
    args=ap.parse_args()
    jobs=[]; seen=set()
    def add(name,url,group,region=None):
        if url in seen:return
        seen.add(url);jobs.append((name,url,group,region))
    for n,u in RSS.items():add(n,u,"collector")
    app=APP_EXTRA
    if args.feeds_kt:
        known={u:n for n,u in APP_EXTRA.items()}
        app={known.get(u,f"App feed {i+1}"):u for i,u in enumerate(app_from_file(args.feeds_kt))}
    for n,u in app.items():add(n,u,"app")
    for n,(region,u) in CANDIDATES.items():add(n,u,"candidate",region)
    with ThreadPoolExecutor(10) as ex:
        results=dict(ex.map(probe_with_fallback,jobs))
    seen_urls={}
    for n,row in results.items():
        print(f'{row["group"]}: {n}: {row["status"]} http={row["http"]} items={row["items"]} conditional={row["conditionalHttp"]}'+(f' error={row["error"]}' if row["error"] else ""))
    summary={}
    for row in results.values():
        g=summary.setdefault(row["group"],{"total":0,"live":0,"empty":0,"stale":0,"error":0,"advertisesConditional":0,"returned304":0})
        g["total"]+=1;g[row["status"]]+=1
        g["advertisesConditional"]+=bool(row["etag"] or row["lastModified"])
        g["returned304"]+=row["conditionalHttp"]==304
    with open(OUT,"w",encoding="utf-8") as fh:
        json.dump({"generatedMs":int(time.time()*1000),"summary":summary,"feeds":results},fh,indent=2,ensure_ascii=False)
        fh.write("\n")
    print(json.dumps(summary,indent=1))

if __name__=="__main__":main()
