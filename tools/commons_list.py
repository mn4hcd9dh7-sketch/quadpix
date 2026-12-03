import json, sys, urllib.parse, urllib.request, time
UA = {"User-Agent": "VLSI-course-project/1.0 (Technion student project)"}
def members(cat, limit=200):
    out, cont = [], {}
    while len(out) < limit:
        q = {"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "100",
             "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiextmetadatafilter": "LicenseShortName", "format": "json", **cont}
        for attempt in range(6):
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(q), headers=UA), timeout=60))
                break
            except Exception:
                time.sleep(10 * (attempt + 1))
        else:
            raise RuntimeError("rate limited")
        for p in d.get("query", {}).get("pages", {}).values():
            i = p["imageinfo"][0]
            out.append((p["title"][5:], i["width"], i["height"], i["mime"], i["extmetadata"].get("LicenseShortName", {}).get("value", "?"), i["url"]))
        if "continue" not in d: break
        cont = d["continue"]; time.sleep(3)
    return out
for cat in sys.argv[1:]:
    try:
        m = members(cat)
    except Exception as e:
        print("##", cat, "ERR", e); continue
    print("##", cat, len(m), flush=True); time.sleep(4)
    for t in m:
        print("\t".join(map(str, t)))
