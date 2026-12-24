import pathlib
log = []

# 1) parser: ширина/TDP GPU через refs.gpu_profile
p = pathlib.Path("parser.py"); s = p.read_text(encoding="utf-8")
if "refs.gpu_profile(" not in s:
    anchor = r'        a["width"] = 2 if re.search(r"2\s*[x-]?\s*slot|dual|double",n,re.I) else 1'
    if anchor in s:
        add = ('\n        w, tdp = refs.gpu_profile((a.get("model") or "") + " " + n)'
               '\n        a["width"] = w; a["tdp"] = tdp or a.get("tdp")')
        p.write_text(s.replace(anchor, anchor + add, 1), encoding="utf-8")
        log.append("parser.py: ширина/TDP GPU из gpu_profile")
    else:
        log.append("parser.py: ЯКОРЬ width НЕ НАЙДЕН")
else:
    log.append("parser.py: gpu_profile уже подключён")

# 2) parser: память без ECC и без REG — вне каталога
p = pathlib.Path("parser.py"); s = p.read_text(encoding="utf-8")
if "несерверная память" not in s:
    anchor = '        a = extract(t,name,str(G(r,"pn") or ""))\n        if t == "platform":'
    if anchor in s:
        new = ('        a = extract(t,name,str(G(r,"pn") or ""))\n'
               '        if t == "ram" and not (a.get("ecc") or a.get("reg")):\n'
               '            excl["несерверная память"] += 1; continue\n'
               '        if t == "platform":')
        p.write_text(s.replace(anchor, new, 1), encoding="utf-8")
        log.append("parser.py: отсев памяти без ECC/REG")
    else:
        log.append("parser.py: ЯКОРЬ extract НЕ НАЙДЕН")
else:
    log.append("parser.py: отсев памяти уже есть")

# 3) rules: каналы на сокет в limits
p = pathlib.Path("rules.py"); s = p.read_text(encoding="utf-8")
if '"channels": ch,' not in s:
    anchor = '        "step": ch * n_cpu,'
    if anchor in s:
        p.write_text(s.replace(anchor, anchor + '\n        "channels": ch,', 1), encoding="utf-8")
        log.append("rules.py: limits +channels")
    else:
        log.append("rules.py: ЯКОРЬ step НЕ НАЙДЕН")
else:
    log.append("rules.py: channels уже есть")

# 4) rules: кратность по сокетам, а не по сумме каналов
p = pathlib.Path("rules.py"); s = p.read_text(encoding="utf-8")
old = ('    if n_dimm and lim["step"] and n_dimm % lim["step"]:\n'
       '        add("WARN", "ram.population", f"{n_dimm} не кратно {lim[\'step\']} каналам (рекомендация)")')
new = ('    if n_dimm:\n'
       '        ch = lim.get("channels") or lim["step"]\n'
       '        if n_dimm % n_cpu:\n'
       '            add("WARN", "ram.population", f"Модули неравномерно по {n_cpu} процессорам ({n_dimm} шт)")\n'
       '        else:\n'
       '            per = n_dimm // n_cpu\n'
       '            if per % ch:\n'
       '                add("WARN", "ram.population", f"{per} мод. на процессор не кратно {ch} каналам (рекомендация)")')
if "мод. на процессор не кратно" in s:
    log.append("rules.py: кратность по сокетам уже есть")
elif old in s:
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    log.append("rules.py: кратность по сокетам")
else:
    log.append("rules.py: ЯКОРЬ population НЕ НАЙДЕН")

# 5) ui: OCP-карты только если у платформы есть OCP (RACKFORGE использует fill + S.cat)
p = pathlib.Path("ui/index.html"); s = p.read_text(encoding="utf-8")
if "filter(x=>(p&&p.attrs.ocp)" not in s:
    anchor = 'fill("selNic",S.cat.nic,S.nic,"— без адаптера —");'
    if anchor in s:
        new = 'fill("selNic",S.cat.nic.filter(x=>(p&&p.attrs.ocp)||!x.attrs.ocp),S.nic,"— без адаптера —");'
        p.write_text(s.replace(anchor, new, 1), encoding="utf-8")
        log.append("ui/index.html: OCP-фильтр в fill(selNic)")
    else:
        log.append("ui/index.html: ЯКОРЬ selNic НЕ НАЙДЕН")
else:
    log.append("ui/index.html: OCP-фильтр уже есть")

# 6) ui: не сбрасывать платформу при смене CPU/вендора/кол-ва CPU
p = pathlib.Path("ui/index.html"); s = p.read_text(encoding="utf-8")
n = s.count('S.platform=""; S._ramTouched=false;')
if n:
    p.write_text(s.replace('S.platform=""; S._ramTouched=false;', 'S._ramTouched=false;'), encoding="utf-8")
    log.append(f"ui/index.html: платформа сохраняется ({n} мест)")
else:
    log.append("ui/index.html: платформа уже сохраняется")

print("\n".join(log))