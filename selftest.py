# selftest.py — демо + негативные тесты (с CPU, т.к. расчёт от процессора).
import json
from store import con
import rules

c = con()
def pick(t, where="", args=()):
    r = c.execute(f"SELECT code,vendor,pn,type,price,currency,short,attrs FROM component WHERE type=? {where} ORDER BY price LIMIT 1",(t,)+args).fetchone()
    if not r: return None
    d = dict(r); d["attrs"] = json.loads(d["attrs"]); d["qty"] = 1; return d

P = pick("platform"); p = P["attrs"]
cpu = pick("cpu","AND json_extract(attrs,'$.socket')=? AND json_extract(attrs,'$.cores')>=8",(p["socket"],))
lim = rules.limits(p, cpu["attrs"], 1)
need = 1 if lim["mem"]=="RDIMM" else 0
ram = pick("ram","AND json_extract(attrs,'$.ddr')=? AND COALESCE(json_extract(attrs,'$.reg'),0)=? AND json_extract(attrs,'$.gb')=32",(p["ddr"],need))
iface = "NVMe" if p.get("nvme") else "SATA"
disk = pick("ssd","AND json_extract(attrs,'$.iface')=? AND COALESCE(json_extract(attrs,'$.ff'),'2.5')!='M.2'",(iface,))
items = [x for x in (cpu,ram,disk) if x]
if ram: ram["qty"] = max(lim["min"], min(lim["step"], lim["slots"]))
if disk: disk["qty"] = min(4, p.get("bays") or 4)
res = rules.check(p, items)
print("ДЕМО:", P["pn"], "|", res["verdict"], "| мощность", res["power_w"], "Вт | ОЗУ", res["ram_gb"], "ГБ")
for i in res["issues"]: print("  ", i["level"], i["rule"], i["msg"])

print("\nНЕГАТИВНЫЕ ТЕСТЫ:")
if ram:
    bad = [dict(x) for x in items]
    for b in bad:
        if b["type"]=="ram": b["qty"] = lim["slots"]+1
    r = rules.check(p, bad)
    print("  RAM сверх слотов ->", "PASS" if any(i["rule"]=="ram.slots" and i["level"]=="FAIL" for i in r["issues"]) else "FAIL")

nogpu = c.execute("SELECT attrs FROM component WHERE type='platform' AND COALESCE(json_extract(attrs,'$.gpu_max'),0)=0 LIMIT 1").fetchone()
gpu = pick("gpu")
if nogpu and gpu:
    np_ = json.loads(nogpu[0]); ncpu = pick("cpu","AND json_extract(attrs,'$.socket')=?",(np_["socket"],))
    r = rules.check(np_, [x for x in (ncpu,gpu) if x])
    print("  GPU без поддержки ->", "PASS" if any(i["rule"]=="gpu.support" for i in r["issues"]) else "FAIL")

sas = pick("hdd","AND json_extract(attrs,'$.iface')='SAS'") or pick("ssd","AND json_extract(attrs,'$.iface')='SAS'")
nosas = c.execute("SELECT attrs FROM component WHERE type='platform' AND COALESCE(json_extract(attrs,'$.sas'),0)=0 LIMIT 1").fetchone()
if sas and nosas:
    np2 = json.loads(nosas[0]); ncpu2 = pick("cpu","AND json_extract(attrs,'$.socket')=?",(np2["socket"],))
    r = rules.check(np2, [x for x in (ncpu2,sas) if x])
    print("  SAS без контроллера ->", "PASS" if any(i["rule"]=="disk.sas" for i in r["issues"]) else "FAIL")
c.close()