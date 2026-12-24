# app.py — FastAPI: авторизация, каталог, проверка, спецификации (просмотр/правка), КП.
import json, datetime, os
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from store import con
import rules, cbr, kp, auth

app = FastAPI(title="ServerKP")
COOKIE = "skp_session"
def _rub(res, vals):
    out = {}
    for k, v in res["totals"].items():
        r = cbr.to_rub(v, k, vals)
        out[k] = round(r, 2) if r is not None else None
    return out

def _total(rub):
    return round(sum(x for x in rub.values() if x), 2)


def user(req: Request):
    e = auth.session_email(req.cookies.get(COOKIE))
    if not e: raise HTTPException(401, "не авторизован")
    return e

@app.get("/", response_class=HTMLResponse)
def index(): return open("ui/index.html", encoding="utf-8").read()

@app.post("/auth/request")
def auth_request(body: dict):
    ok, msg = auth.request_otp(body.get("email", "").strip().lower())
    return {"ok": ok, "msg": msg}

@app.post("/auth/verify")
def auth_verify(body: dict, resp: Response):
    tok, err = auth.verify(body.get("email", "").strip().lower(), body.get("code", "").strip())
    if err: raise HTTPException(400, err)
    resp.set_cookie(COOKIE, tok, httponly=True, samesite="lax", max_age=8*3600)
    return {"ok": True}

@app.get("/auth/me")
def me(req: Request): return {"email": user(req)}

@app.post("/auth/logout")
def logout(req: Request, resp: Response):
    auth.logout(req.cookies.get(COOKIE)); resp.delete_cookie(COOKIE); return {"ok": True}

@app.get("/api/components")
def components(req: Request, type: str = None, q: str = None, socket: str = None, ddr: str = None, iface: str = None, limit: int = 300):
    user(req)
    c = con(); w, p = ["1=1"], []
    if type: w.append("type=?"); p.append(type)
    if q: w.append("(pn LIKE ? OR name LIKE ? OR short LIKE ?)"); p += [f"%{q}%"]*3
    if socket: w.append("json_extract(attrs,'$.socket')=?"); p.append(socket)
    if ddr: w.append("json_extract(attrs,'$.ddr')=?"); p.append(ddr)
    if iface: w.append("json_extract(attrs,'$.iface')=?"); p.append(iface)
    rows = c.execute(f"SELECT code,pn,vendor,type,price,currency,short,attrs FROM component WHERE {' AND '.join(w)} ORDER BY price LIMIT ?", p+[limit]).fetchall()
    c.close()
    out = []
    for r in rows:
        d = dict(r); d["attrs"] = json.loads(d["attrs"]); out.append(d)
    return out

def load_items(c, platform_code, items):
    r = c.execute("SELECT code,vendor,pn,type,price,currency,short,attrs FROM component WHERE code=?", (platform_code,)).fetchone()
    if not r: raise HTTPException(404, "platform not found")
    P = dict(r); P["attrs"] = json.loads(P["attrs"]); P["qty"] = 1
    its = [P]
    for it in items:
        r = c.execute("SELECT code,vendor,pn,type,price,currency,short,attrs FROM component WHERE code=?", (it["code"],)).fetchone()
        if not r: raise HTTPException(404, it["code"])
        d = dict(r); d["attrs"] = json.loads(d["attrs"]); d["qty"] = int(it.get("qty", 1)); its.append(d)
    return P, its

@app.post("/api/check")
def check(req: Request, body: dict):
    user(req)
    c = con(); P, its = load_items(c, body["platform"], body.get("items", []))
    res = rules.check(P["attrs"], its)
    date, vals, src = cbr.rates(c)
    rub = _rub(res, vals)
    name = kp.build_name(P["attrs"], its)
    c.close()
    return {**res, "items": its, "totals_rub": rub, "total_rub": _total(rub),
            "rate_date": date, "name": name}

@app.get("/api/specs")
def specs_list(req: Request):
    user(req); c = con()
    rows = c.execute("SELECT id,code,name,rate_date,created_at,updated_at FROM spec ORDER BY id DESC").fetchall()
    c.close(); return [dict(r) for r in rows]

def _totals(c, its):
    date, vals, src = cbr.rates(c)
    res = rules.check(its[0]["attrs"], its)
    rub = _rub(res, vals)
    return res, rub, date

@app.post("/api/specs")
def specs_create(req: Request, body: dict):
    user(req); c = con(); P, its = load_items(c, body["platform"], body.get("items", []))
    res, rub, date = _totals(c, its)
    if res["verdict"] == "НЕВАЛИДНА": c.close(); raise HTTPException(400, "конфигурация невалидна")
    name = kp.build_name(P["attrs"], its)
    items = [{"code": i["code"], "qty": i["qty"], "type": i["type"]} for i in its[1:]]
    now = datetime.datetime.now().isoformat(timespec="seconds")
    code = kp.make_code(c.execute("SELECT COUNT(*) FROM spec").fetchone()[0])
    cur = c.execute("INSERT INTO spec(code,name,items,meta,totals,rate_date,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
        (code, name, json.dumps({"platform": P["code"], "items": items}), json.dumps(body.get("meta", {})),
         json.dumps({"rub": rub, "total": _total(rub)}), date, now, now))
    c.commit(); sid = cur.lastrowid; c.close()
    return {"id": sid, "code": code, "name": name}

@app.get("/api/specs/{sid}")
def specs_get(req: Request, sid: int):
    user(req); c = con(); r = c.execute("SELECT * FROM spec WHERE id=?", (sid,)).fetchone(); c.close()
    if not r: raise HTTPException(404)
    d = dict(r); d["items"] = json.loads(d["items"]); d["meta"] = json.loads(d["meta"]); d["totals"] = json.loads(d["totals"])
    return d

@app.put("/api/specs/{sid}")
def specs_put(req: Request, sid: int, body: dict):
    user(req); c = con(); P, its = load_items(c, body["platform"], body.get("items", []))
    res, rub, date = _totals(c, its)
    if res["verdict"] == "НЕВАЛИДНА": c.close(); raise HTTPException(400, "конфигурация невалидна")
    name = kp.build_name(P["attrs"], its)
    items = [{"code": i["code"], "qty": i["qty"], "type": i["type"]} for i in its[1:]]
    c.execute("UPDATE spec SET name=?,items=?,meta=?,totals=?,rate_date=?,updated_at=? WHERE id=?",
        (name, json.dumps({"platform": P["code"], "items": items}), json.dumps(body.get("meta", {})),
         json.dumps({"rub": rub, "total": _total(rub)}), date,
         datetime.datetime.now().isoformat(timespec="seconds"), sid))
    c.commit(); c.close(); return {"ok": True, "name": name}

@app.get("/api/specs/{sid}/kp")
def spec_kp(req: Request, sid: int):
    user(req); c = con(); r = c.execute("SELECT items,meta FROM spec WHERE id=?", (sid,)).fetchone()
    if not r: c.close(); raise HTTPException(404)
    data = json.loads(r[0]); meta = json.loads(r[1])
    P, its = load_items(c, data["platform"], data["items"])
    date, vals, src = cbr.rates(c); c.close()
    doc, name, total = kp.build_kp(P["attrs"], its, vals, date,
        {"supplier": meta.get("supplier", "ООО «Поставщик»"), "customer": meta.get("customer", "—"),
         "num": f"КП-{sid}", "warranty": meta.get("warranty", "1Y")})
    path = f"kp_{sid}.docx"; kp.save(doc, path); pdf = kp.to_pdf(path)
    return FileResponse(pdf or path, filename=os.path.basename(pdf or path))

@app.get("/health")
def health():
    c = con(); n = c.execute("SELECT COUNT(*) FROM component").fetchone()[0]; c.close()
    return {"status": "ok", "components": n}

@app.get("/rates")
def get_rates():
    c = con(); d, v, src = cbr.rates(c); c.close()
    return {"date": d, "source": src, "rates": {k: x for k, x in v.items() if k != "RUB"}}
