import pathlib
p = pathlib.Path("app.py"); s = p.read_text(encoding="utf-8")
add = '''

@app.get("/health")
def health():
    c = con(); n = c.execute("SELECT COUNT(*) FROM component").fetchone()[0]; c.close()
    return {"status": "ok", "components": n}

@app.get("/rates")
def get_rates():
    c = con(); d, v, src = cbr.rates(c); c.close()
    return {"date": d, "source": src, "rates": {k: x for k, x in v.items() if k != "RUB"}}
'''
if "@app.get(\"/health\")" not in s:
    s += add
    p.write_text(s, encoding="utf-8")
    print("app.py: добавлены /health и /rates")
else:
    print("/health уже есть — ничего не делаю")