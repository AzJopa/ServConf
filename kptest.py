# kptest.py — демо-сборка от CPU, нейминг и КП с вендором в начале строк.
import json
from store import con
import rules, cbr, kp

c = con()
def pick(t, where="", args=()):
    r = c.execute(f"SELECT code,vendor,pn,type,price,currency,short,attrs FROM component WHERE type=? {where} ORDER BY price LIMIT 1",(t,)+args).fetchone()
    if not r: return None
    d = dict(r); d["attrs"] = json.loads(d["attrs"]); d["qty"] = 1; return d

P = pick("platform"); p = P["attrs"]
cpu = pick("cpu","AND json_extract(attrs,'$.socket')=? AND json_extract(attrs,'$.cores')>=8",(p["socket"],))
ca = cpu["attrs"] if cpu else {}
lim = rules.limits(p, ca, 1)
need_reg = 1 if lim["mem"]=="RDIMM" else 0
ram = pick("ram","AND json_extract(attrs,'$.ddr')=? AND COALESCE(json_extract(attrs,'$.reg'),0)=? AND json_extract(attrs,'$.gb')=32",(p["ddr"],need_reg))
iface = "NVMe" if p.get("nvme") else "SATA"
disk = pick("ssd","AND json_extract(attrs,'$.iface')=? AND COALESCE(json_extract(attrs,'$.ff'),'2.5')!='M.2'",(iface,))
items = [P] + [x for x in (cpu,ram,disk) if x]
if ram: ram["qty"] = max(lim["min"], min(lim["step"], lim["slots"]))
if disk: disk["qty"] = min(4, p.get("bays") or 4)

date, vals, src = cbr.rates(c)
doc, name, total = kp.build_kp(p, items, vals, date,
    {"supplier":"ООО «Пример»","customer":"АО «Заказчик»","num":"КП-1"})
kp.save(doc, "kp_demo.docx")
print("НЕЙМИНГ:", name)
print(f"ИТОГО: {total:,.2f} ₽ | курс {date} ({src})")
for it in items: print("  ", it["vendor"], it["pn"], "|", it["short"], "| x", it["qty"])
print("PDF:", kp.to_pdf("kp_demo.docx") or "нет LibreOffice -> DOCX")
c.close()