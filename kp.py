# kp.py — нейминг сборки и коммерческое предложение (DOCX, PDF при наличии LibreOffice).
import datetime, subprocess, os
from docx import Document
import cbr

def _tb(gb):
    return f"{gb/1000:g}TB" if gb and gb >= 1000 else f"{gb}GB"

def make_code(seq=0):
    return datetime.date.today().strftime("%d%m%y") + chr(65+seq//26) + chr(65+seq%26)

def cpu_short(a):
    m = a.get("model","") or a.get("pn","")
    for t in ("Silver ","Gold ","Platinum ","Bronze "): m = m.replace(t,"")
    return m

def build_name(p, items, code=None, warranty="1Y"):
    cpu  = [i for i in items if i["type"]=="cpu"]
    ram  = [i for i in items if i["type"]=="ram"]
    disks= [i for i in items if i["type"] in ("ssd","hdd")]
    nics = [i for i in items if i["type"]=="nic"]
    ram_gb = sum(i["attrs"].get("gb",0)*i["qty"] for i in ram)
    ram_type = "RDIMM" if any(i["attrs"].get("reg") for i in ram) else "UDIMM"
    groups = {}
    for d in disks:
        key = (d["attrs"].get("iface"), d["type"], d["attrs"].get("gb"))
        groups[key] = groups.get(key,0)+d["qty"]
    storage = " + ".join(f"{q}x{_tb(g)} {iface} {'SSD' if t=='ssd' else 'HDD'}"
                         for (iface,t,g),q in groups.items()) or "без дисков"
    lan = p.get("lan") or (f"{nics[0]['attrs'].get('ports',1)}x{nics[0]['attrs'].get('speed',1)}GbE" if nics else "no LAN")
    if "LAN" not in lan: lan += " LAN"
    psu = f"{p.get('psu_n',1)}x{p.get('psu_w',0)}W"
    return (f"Сервер {p.get('u','?')}U {code or make_code()} {cpu_short(cpu[0]['attrs']) if cpu else 'no CPU'} / "
            f"{ram_gb}GB {ram_type} / {storage} / {lan} / {psu} / {warranty}")

def build_kp(p, items, vals, date, meta, name=None, valid_days=1):
    d = Document()
    d.add_paragraph(meta.get("supplier","ООО «Поставщик»"), style="Title")
    d.add_paragraph(f"Коммерческое предложение № {meta.get('num','1')} от {datetime.date.today().isoformat()}")
    d.add_paragraph(f"Заказчик: {meta.get('customer','—')}")
    name = name or build_name(p, items, meta.get("code"), meta.get("warranty","1Y"))
    d.add_paragraph(name, style="Heading 2")
    t = d.add_table(rows=1, cols=6); t.style = "Light Grid Accent 1"
    for i,h in enumerate(["№","Партномер","Краткое описание","Кол-во","Цена","Сумма, ₽"]):
        t.rows[0].cells[i].text = h
    total = 0.0
    for i,it in enumerate(items,1):
        rub = cbr.to_rub(it["price"]*it["qty"], it["currency"], vals) if it.get("price") is not None else None
        if rub: total += rub
        cc = t.add_row().cells
        cc[0].text=str(i)
        cc[1].text=f"{it.get('vendor','')} {it['pn']}".strip()   # <-- вендор в начале строки
        cc[2].text=it.get("short",""); cc[3].text=str(it["qty"])
        cc[4].text=f"{it['price']:,.2f} {it['currency']}" if it.get("price") is not None else "по запросу"
        cc[5].text=f"{rub:,.2f}" if rub else "—"
    d.add_paragraph(f"ИТОГО: {total:,.2f} ₽")
    d.add_paragraph(f"Курс ЦБ РФ на {date}: " + ", ".join(f"{cc} = {v:.4f} ₽" for cc,v in vals.items() if cc!="RUB"))
    d.add_paragraph(f"Срок действия предложения: {valid_days} день(дней), если не указаны иные сроки.")
    d.add_paragraph("Внимание: КП необходимо актуализировать перед закупкой — цены и курс подлежат перепроверке.")
    return d, name, total

def save(doc, path): doc.save(path); return path

def to_pdf(path):
    base = path.rsplit(".",1)[0]+".pdf"
    for cmd in ("soffice","libreoffice"):
        try: r = subprocess.run([cmd,"--headless","--convert-to","pdf","--outdir",os.path.dirname(path) or ".",path],capture_output=True)
        except FileNotFoundError: continue
        if r.returncode==0 and os.path.exists(base): return base
    return None