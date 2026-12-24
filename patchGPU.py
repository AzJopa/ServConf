import pathlib
EDITS = []

# --- parser.py: форм-фактор накопителей (запятая, LFF/SFF, эвристики) ---
EDITS.append(("parser.py",
'''        m = re.search(r"(2\\.5|3\\.5|M\\.2|E1\\.S|E3\\.S)",n,re.I); a["ff"] = m.group(1) if m else None
        m = re.search(r"([\\d.]+)\\s*DWPD",n,re.I); a["dwpd"] = float(m[1]) if m else None
        if t == "hdd":
            m = re.search(r"(5400|7200|10000|15000|10K|15K)",n,re.I)
            if m: a["rpm"] = {"10K":10000,"15K":15000}.get(m.group(1).upper()) or int(m.group(1))''',
'''        m = re.search(r"(2[.,]5|3[.,]5|M\\.2|E1\\.S|E3\\.S|\\bLFF\\b|\\bSFF\\b)",n,re.I)
        if m:
            v = m.group(1).upper().replace(",",".")
            a["ff"] = {"LFF":"3.5","SFF":"2.5"}.get(v, v)
        else:
            a["ff"] = None
        m = re.search(r"([\\d.]+)\\s*DWPD",n,re.I); a["dwpd"] = float(m[1]) if m else None
        if t == "hdd":
            m = re.search(r"(5400|7200|10000|15000|10K|15K)",n,re.I)
            if m: a["rpm"] = {"10K":10000,"15K":15000}.get(m.group(1).upper()) or int(m.group(1))
            if a["ff"] is None: a["ff"] = "2.5" if (a.get("rpm") or 0) >= 10000 else "3.5"
        if a["ff"] is None: a["ff"] = "2.5"'''))

# --- parser.py: onboard LAN шире + структурировано ---
EDITS.append(("parser.py",
'''        m = re.search(r"(\\d+\\s*[xх]\\s*\\d+(?:\\.\\d+)?\\s*GbE[^,;]*|\\d+\\s*[xх]\\s*\\d+\\s*G\\s*SFP\\+?|no LAN)",n,re.I)
        a["lan"] = m.group(1).strip() if m else None''',
'''        m = re.search(r"(\\d+\\s*[xх]\\s*\\d+(?:\\.\\d+)?\\s*G(?:bE|base)?[^,;]{0,14}|\\d+(?:\\.\\d+)?\\s*G(?:bE|base)?\\s*[xх]\\s*\\d+|dual\\s+\\d+G|onboard\\s+\\d+G|\\d+G\\s*LAN|no LAN)",n,re.I)
        a["lan"] = re.sub(r"\\s+"," ",m.group(1)).strip() if m else None
        if a["lan"]:
            sp = re.findall(r"(\\d+(?:\\.\\d+)?)\\s*G", a["lan"])
            a["onboard_nic"] = {"speed": max(map(float, sp)) if sp else None,
                                "ports": _i(re.search(r"(\\d+)\\s*[xх]", a["lan"])) or 1,
                                "medium": "SFP" if re.search(r"SFP|QSFP|fiber|optical", a["lan"], re.I) else "RJ45"}'''))

# --- rules.py: GPU с учётом ширины и PCIe x16 ---
EDITS.append(("rules.py",
'''    n_gpu = sum(i["qty"] for i in gpus)
    if n_gpu:
        if not p.get("gpu_max"):
            add("FAIL", "gpu.support", "Платформа не заявляет GPU — запрещено")
        elif n_gpu > p["gpu_max"]:
            add("FAIL", "gpu.count", f"GPU {n_gpu} > {p['gpu_max']}")
        for g in gpus:
            w = g["attrs"].get("width") or 1
            if p.get("gpu_width") and w > p["gpu_width"]:
                add("FAIL", "gpu.width", f"{g['pn']}: {w}-slot > {p['gpu_width']}-slot")''',
'''    n_gpu = sum(i["qty"] for i in gpus)
    if n_gpu:
        if not p.get("gpu_max"):
            add("FAIL", "gpu.support", "Платформа не заявляет GPU — запрещено")
        else:
            cap = p["gpu_max"]
            w_max = max((g["attrs"].get("width") or 1) for g in gpus)
            if n_gpu > cap:
                add("FAIL", "gpu.count", f"GPU {n_gpu} > {cap}")
            if n_gpu * w_max > cap:
                add("FAIL", "gpu.slots", f"GPU {n_gpu}×{w_max}-slot = {n_gpu*w_max} слотов > ёмкости платформы {cap} (single-slot)")
            x16 = p.get("pcie_x16") or 0
            if x16 and n_gpu > x16:
                add("FAIL", "gpu.pcie", f"GPU {n_gpu} > слотов PCIe x16 {x16}")
        for g in gpus:
            w = g["attrs"].get("width") or 1
            if p.get("gpu_width") and w > p["gpu_width"]:
                add("FAIL", "gpu.width", f"{g['pn']}: {w}-slot > {p['gpu_width']}-slot")'''))

# --- ui: состояние gpuQty ---
EDITS.append(("ui/index.html",
'  disks:[{code:"",qty:1}], nic:"", ctrl:"", gpu:"",',
'  disks:[{code:"",qty:1}], nic:"", ctrl:"", gpu:"", gpuQty:1,'))

# --- ui: GPU select + степпер ---
EDITS.append(("ui/index.html",
'''          <label class="fl" for="selGpu">Ускоритель GPU</label>
          <select id="selGpu"></select>
          <p class="note" id="gpuNote"></p>''',
'''          <label class="fl" for="selGpu">Ускоритель GPU</label>
          <div class="row">
            <select id="selGpu"></select>
            <div class="step"><button type="button" data-step="gpuQty:-1">−</button><input id="gpuQty" type="number" min="1" max="1" value="1"><button type="button" data-step="gpuQty:1">+</button></div>
          </div>
          <p class="note" id="gpuNote"></p>'''))

# --- ui: items() с количеством GPU ---
EDITS.append(("ui/index.html",
'  if(S.gpu) out.push({code:S.gpu,qty:1});',
'  if(S.gpu) out.push({code:S.gpu,qty:S.gpuQty||1});'))

# --- ui: selGpu onchange пересчитывает максимум ---
EDITS.append(("ui/index.html",
'$("selGpu").onchange=()=>{ S.gpu=$("selGpu").value; scheduleCheck(); };',
'$("selGpu").onchange=()=>{ S.gpu=$("selGpu").value; updateGpuMax(); scheduleCheck(); };'))

# --- ui: updateGpuMax + обработчик степпера ---
EDITS.append(("ui/index.html",
'function scheduleCheck(ms){',
'''function updateGpuMax(){
  const p=S.byCode.get(S.platform); const g=S.byCode.get(S.gpu);
  const gmax=(p&&p.attrs.gpu_max)||0; const gw=(g&&g.attrs.width)||1; const x16=(p&&p.attrs.pcie_x16)||0;
  const eff=gmax?Math.max(1,Math.min(gmax,Math.floor(gmax/gw),x16?x16:gmax)):1;
  $("gpuQty").max=eff; if(+$("gpuQty").value>eff){$("gpuQty").value=eff;}
  S.gpuQty=+$("gpuQty").value||1; $("gpuQty").disabled=!gmax;
  $("gpuNote").textContent=gmax
    ?("Платформа: до "+gmax+" однокслотовых GPU; выбрана "+gw+"-slot → до "+eff+(x16?" · PCIe x16: "+x16:""))
    :"Платформа не заявляет поддержку GPU — установка запрещена.";
}
$("gpuQty").onchange=()=>{ S.gpuQty=Math.max(1,Math.min(+$("gpuQty").max||1,+$("gpuQty").value||1)); $("gpuQty").value=S.gpuQty; scheduleCheck(); };
function scheduleCheck(ms){'''))

# --- ui: renderAll вызывает updateGpuMax вместо старого текста ---
EDITS.append(("ui/index.html",
'''  $("selGpu").disabled=!gmax;
  $("gpuNote").textContent=gmax
    ? ("Платформа заявляет до "+gmax+" GPU"+(p.attrs.gpu_width?" · ширина до "+p.attrs.gpu_width+" слотов":""))
    : "Платформа не заявляет поддержку GPU — установка запрещена.";''',
'''  $("selGpu").disabled=!gmax;
  updateGpuMax();'''))

# --- ui: тег onboard LAN ---
EDITS.append(("ui/index.html",
"  if(a.nvme) t.push('<span class=\"tag\">NVMe</span>');",
"  if(a.lan) t.push('<span class=\"tag\">LAN onboard '+esc(a.lan)+'</span>');\n  if(a.nvme) t.push('<span class=\"tag\">NVMe</span>');"))

# --- ui: openSpec восстанавливает количество GPU ---
EDITS.append(("ui/index.html",
"if(sel==='disk')$('q_disk').value=it.qty}}",
"if(sel==='disk')$('q_disk').value=it.qty;if(sel==='gpu'){$('gpuQty').value=it.qty;S.gpuQty=it.qty;}}}"))

report = []
for fn, old, new in EDITS:
    p = pathlib.Path(fn)
    if not p.exists():
        report.append(f"{fn}: НЕТ ФАЙЛА"); continue
    s = p.read_text(encoding="utf-8")
    if old in s:
        p.write_text(s.replace(old, new, 1), encoding="utf-8")
        report.append(f"{fn}: применено")
    else:
        report.append(f"{fn}: ЯКОРЬ НЕ НАЙДЕН -> {old[:60]!r}")
print("\n".join(report))