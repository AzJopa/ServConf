import urllib.request
for u in ["https://www.cbr.ru/scripts/XML_daily.asp",
          "https://www.cbr-xml-daily.ru/daily_json.js",
          "https://api.frankfurter.app/latest?from=USD&to=RUB"]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"}), timeout=15)
        print(u, "->", r.status, r.read()[:70])
    except Exception as e:
        print(u, "-> ERR:", type(e).__name__, e)