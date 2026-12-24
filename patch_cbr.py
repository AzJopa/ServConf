import pathlib

CBR = '''# cbr.py — курс ЦБ РФ: cbr.ru XML -> cbr-xml-daily JSON -> frankfurter(ECB) -> кэш БД.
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
'''

pathlib.Path("cbr.py").write_text(CBR, encoding="utf-8")
print("cbr.py: переписан (3 источника + Mozilla UA)")

p = pathlib.Path("app.py"); s = p.read_text(encoding="utf-8")
helpers = '''
def _rub(res, vals):
    out = {}
    for k, v in res["totals"].items():
        r = cbr.to_rub(v, k, vals)
        out[k] = round(r, 2) if r is not None else None
    return out

def _total(rub):
    return round(sum(x for x in rub.values() if x), 2)
'''
if "_rub(res, vals)" not in s:
    s = s.replace('COOKIE = "skp_session"', 'COOKIE = "skp_session"' + helpers, 1)
s = s.replace('rub = {k: round(cbr.to_rub(v, k, vals), 2) for k, v in res["totals"].items()}', 'rub = _rub(res, vals)')
s = s.replace('rub = {k: round(cbr.to_rub(v,k,vals),2) for k,v in res["totals"].items()}', 'rub = _rub(res, vals)')
s = s.replace('round(sum(rub.values()), 2)', '_total(rub)')
s = s.replace('round(sum(rub.values()),2)', '_total(rub)')
p.write_text(s, encoding="utf-8")
print("app.py: None-безопасный пересчёт (_rub/_total)")

u = pathlib.Path("ui/index.html"); t = u.read_text(encoding="utf-8")
t = t.replace(
  '$("chipRate").innerHTML=\'ЦБ \'+esc(rates.date)+\' · <b>$\'+Number(rates.rates.USD).toFixed(2)+\'</b>\';',
  '$("chipRate").innerHTML=(rates.rates&&rates.rates.USD)?(\'ЦБ \'+esc(rates.date)+\' · <b>$\'+Number(rates.rates.USD).toFixed(2)+\'</b>\'):\'<b>курс ЦБ недоступен</b> — суммы в валюте\';')
t = t.replace(
  '$("rateLine").textContent="курс ЦБ "+rates.date;',
  '$("rateLine").textContent=(rates.rates&&rates.rates.USD)?("курс ЦБ "+rates.date):"курс ЦБ недоступен, пересчёт в ₽ не выполнен";')
t = t.replace(
  '$("total").textContent=RUB(r.total_rub);',
  '$("total").textContent=(r.total_rub!=null)?RUB(r.total_rub):Object.entries(r.totals).map(([k,v])=>v.toFixed(2)+" "+k).join(" + ");')
u.write_text(t, encoding="utf-8")
print("ui/index.html: заглушки при недоступном курсе")