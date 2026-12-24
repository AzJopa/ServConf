import pathlib

GPU_REF = '''

# Эталонные ширины/TDP GPU по модели (перекрывает парсинг имени).
GPU_REF = {
    "A100": {"width": 2, "tdp": 300},
    "H100": {"width": 2, "tdp": 350},
    "H200": {"width": 2, "tdp": 600},
    "A40": {"width": 2, "tdp": 300},
    "A30": {"width": 2, "tdp": 165},
    "L40S": {"width": 2, "tdp": 350},
    "L40": {"width": 2, "tdp": 300},
    "RTX PRO 6000": {"width": 2, "tdp": 600},
    "RTX 6000 ADA": {"width": 2, "tdp": 300},
    "V100": {"width": 2, "tdp": 300},
    "L4": {"width": 1, "tdp": 72},
    "T4": {"width": 1, "tdp": 70},
    "A10": {"width": 1, "tdp": 150},
    "A16": {"width": 1, "tdp": 250},
    "A2": {"width": 1, "tdp": 60},
    "T1000": {"width": 1, "tdp": 50},
}
'''

log = []

# refs.py: справочник GPU
p = pathlib.Path("refs.py"); s = p.read_text(encoding="utf-8")
if "GPU_REF" not in s:
    p.write_text(s + GPU_REF, encoding="utf-8"); log.append("refs.py: +GPU_REF")

# parser.py: ширина/TDP GPU из справочника
p = pathlib.Path("parser.py"); s = p.read_text(encoding="utf-8")
old = '        a["width"] = 2 if re.search(r"2\\s*[x-]?\\s*slot|dual|double",n,re.I) else 1'
new = old + '''
        gref = next((v for k, v in refs.GPU_REF.items() if k in ((a.get("model") or "") + " " + n).upper()), None)
        if gref:
            a["width"] = gref.get("width", a["width"]); a["tdp"] = gref.get("tdp", a.get("tdp"))'''
if old in s and "gref" not in s:
    p.write_text(s.replace(old, new, 1), encoding="utf-8"); log.append("parser.py: GPU width/tdp из GPU_REF")

# parser.py: память без ECC и без REG не серверная -> вне каталога
old = '        a = extract(t,name,str(G(r,"pn") or ""))\n        if t == "platform":'
new = ('        a = extract(t,name,str(G(r,"pn") or ""))\n'
       '        if t == "ram" and not (a.get("ecc") or a.get("reg")):\n'
       '            excl["несерверная память"] += 1; continue\n'
       '        if t == "platform":')
if old in s and "несерверная память" not in s:
    p.write_text(s.replace(old, new, 1), encoding="utf-8"); log.append("parser.py: память без ECC/REG отсекается")

# rules.py: каналы на сокет в limits
p = pathlib.Path("rules.py"); s = p.read_text(encoding="utf-8")
old = '        "step": ch * n_cpu,'
new = '        "step": ch * n_cpu,\n        "channels": ch,'
if old in s and '"channels"' not in s:
    p.write_text(s.replace(old, new, 1), encoding="utf-8"); log.append("rules.py: limits +channels")

# rules.py: кратность по сокетам, а не по сумме каналов
old = '''    if n_dimm and lim["step"] and n_dimm % lim["step"]:
        add("WARN", "ram.population", f"{n_dimm} не кратно {lim['step']} каналам (рекомендация)")'''
new = '''    if n_dimm:
        ch = lim.get("channels") or lim["step"]
        if n_dimm % n_cpu:
            add("WARN", "ram.population", f"Модули неравномерно по {n_cpu} процессорам ({n_dimm} шт)")
        else:
            per = n_dimm // n_cpu
            if per % ch:
                add("WARN", "ram.population", f"{per} мод. на процессор не кратно {ch} каналам (рекомендация)")'''
if old in s:
    p.write_text(s.replace(old, new, 1), encoding="utf-8"); log.append("rules.py: кратность по сокетам")

# ui: не сбрасывать платформу при смене CPU/вендора/кол-ва CPU
p = pathlib.Path("ui/index.html"); s = p.read_text(encoding="utf-8")
n = s.count('S.platform=""; S._ramTouched=false;')
if n:
    s = s.replace('S.platform=""; S._ramTouched=false;', 'S._ramTouched=false;')
    p.write_text(s, encoding="utf-8"); log.append(f"ui/index.html: платформа сохраняется ({n} мест)")

print("\n".join(log) or "ничего не применено")