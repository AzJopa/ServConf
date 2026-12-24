# cbr.py — курс ЦБ РФ: cbr.ru XML -> cbr-xml-daily JSON -> frankfurter(ECB) -> кэш БД.
import sys, json, datetime, urllib.request, xml.etree.ElementTree as ET
from store import con

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) serverkp/2.0"}
CODES = ("USD", "EUR", "CNY")

def _get(url, t=15):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=t).read()

def _today():
    return datetime.date.today().isoformat()

def fetch():
    try:
        root = ET.fromstring(_get("https://www.cbr.ru/scripts/XML_daily.asp"))
        d = root.attrib.get("Date")
        date = datetime.datetime.strptime(d, "%d.%m.%Y").date().isoformat() if d else _today()
        out = {}
        for v in root.findall("Valute"):
            cc = v.findtext("CharCode")
            if cc in CODES:
                out[cc] = float((v.findtext("Value") or "0").replace(",", ".")) / int(v.findtext("Nominal") or 1)
        if out: return date, out, "cbr.ru"
    except Exception as e:
        print("ЦБ XML недоступен:", e, file=sys.stderr)
    try:
        js = json.loads(_get("https://www.cbr-xml-daily.ru/daily_json.js").decode("utf-8"))
        out = {cc: js["Valute"][cc]["Value"] / js["Valute"][cc]["Nominal"] for cc in CODES if cc in js["Valute"]}
        if out: return js["Date"][:10], out, "cbr-xml-daily"
    except Exception as e:
        print("Зеркало недоступно:", e, file=sys.stderr)
    try:
        a = json.loads(_get("https://api.frankfurter.app/latest?from=USD&to=RUB,CNY").decode())
        b = json.loads(_get("https://api.frankfurter.app/latest?from=EUR&to=RUB").decode())
        usd = a["rates"]["RUB"]; cny_usd = a["rates"]["CNY"]; eur = b["rates"]["RUB"]
        return a.get("date", _today()), {"USD": usd, "EUR": eur, "CNY": usd / cny_usd}, "frankfurter(ECB)"
    except Exception as e:
        print("Резервный источник недоступен:", e, file=sys.stderr)
    return None, {}, None

def rates(c=None):
    own = c is None
    if own: c = con()
    date, vals, src = fetch()
    if vals:
        for cc, v in vals.items():
            c.execute("INSERT OR REPLACE INTO cbr_rate VALUES(?,?,?,?)", (date, cc, v, datetime.datetime.now().isoformat(timespec="seconds")))
        c.commit()
    else:
        rows = c.execute("SELECT rate_date,code,value FROM cbr_rate ORDER BY rate_date DESC").fetchall()
        if rows:
            date = rows[0][0]; vals = {cc: v for d, cc, v in rows if d == date}; src = "кэш БД"
    if own: c.close()
    vals["RUB"] = 1.0
    return date, vals, src

def to_rub(amount, cur, vals):
    r = vals.get(cur)
    return None if r is None else amount * r
