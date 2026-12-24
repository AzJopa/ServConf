# rules.py — проверка сборки, расчёт ОТ ПРОЦЕССОРА. Чистые функции, без БД/HTTP.
import refs

POWER = {"base": 100, "drive": 10, "dimm": 5, "gpu_default": 300}
CHANNELS = {"LGA3647": 6, "LGA4189": 8, "LGA4677": 8, "LGA4710": 12, "LGA7529": 12,
            "SP3": 8, "SP5": 12, "LGA1200": 2, "LGA1700": 2, "LGA1151": 2, "AM5": 2}
MAX_MOD = {"DDR3": 64, "DDR4": 256, "DDR5": 512}
RDIMM_SOCKETS = {"SP3", "SP5", "LGA3647", "LGA4189", "LGA4677", "LGA4710", "LGA7529"}
UDIMM_SOCKETS = {"LGA1700", "LGA1200", "LGA1151", "AM5", "AM4"}
M2_BASELINE = 1  # минимум один M.2 2280 есть у любой серверной платформы


def mem_req(socket):
    if socket in RDIMM_SOCKETS:
        return "RDIMM"
    if socket in UDIMM_SOCKETS:
        return "UDIMM"
    return None


def _platform(p, pn=None):
    q = dict(p or {})
    if pn:
        q["pn"] = pn
    ref = refs.PLATFORM_REF.get(str(q.get("pn") or "").strip().upper())
    if ref:
        q.update(ref)
    q["m2_slots"] = max(M2_BASELINE, int(q.get("m2_slots") or 0))
    q.setdefault("m2_size", "2280")
    return q


def limits(p, cpu_attrs, n_cpu):
    q = _platform(p)
    sock = cpu_attrs.get("socket") or q.get("socket")
    ch = CHANNELS.get(sock) or 8
    per_socket = q.get("slots_per_socket") or round((q.get("dimm") or 0) / (q.get("sockets") or 1)) or ch
    usable = per_socket * n_cpu
    ddr = q.get("ddr")
    max_cpu = min(q.get("sockets") or 1, cpu_attrs.get("max_s") or 2)
    return {
        "slots": usable,
        "per_socket": per_socket,
        "min": n_cpu,
        "ddr": ddr,
        "max_gb": usable * MAX_MOD.get(ddr, 256),
        "step": ch * n_cpu,
        "mem": mem_req(sock),
        "m2": q["m2_slots"],
        "m2_size": q.get("m2_size") or "2280",
        "sockets": q.get("sockets") or 1,
        "max_cpu": max_cpu,
        "gpu_max": q.get("gpu_max") or 0,
        "gpu_width": q.get("gpu_width"),
        "bays": q.get("bays") or 0,
    }


def check(p, items):
    iss = []

    def add(level, rule, msg):
        iss.append({"level": level, "rule": rule, "msg": msg})

    if not p:
        add("FAIL", "base", "Не выбрана платформа")
        return {"issues": iss, "power_w": 0, "totals": {}, "verdict": "НЕВАЛИДНА", "limits": {}}

    pf_item = next((i for i in items if i.get("type") == "platform"), None)
    p = _platform(p, (pf_item or {}).get("pn"))

    cpus = [i for i in items if i["type"] == "cpu"]
    rams = [i for i in items if i["type"] == "ram"]
    disks = [i for i in items if i["type"] in ("ssd", "hdd")]
    gpus = [i for i in items if i["type"] == "gpu"]
    ctrls = [i for i in items if i["type"] == "controller"]
    nics = [i for i in items if i["type"] == "nic"]

    if not cpus:
        add("FAIL", "cpu", "Не выбран процессор — расчёт ведётся от CPU")
        return {"issues": iss, "power_w": 0, "totals": {}, "verdict": "НЕВАЛИДНА", "limits": {}}
    if len(cpus) > 1:
        add("FAIL", "cpu.model", "Выберите одну модель CPU (количество задаётся отдельно)")

    cpu = cpus[0]
    ca = cpu["attrs"]
    n_cpu = cpu["qty"]
    lim = limits(p, ca, n_cpu)

    if ca.get("socket") != p.get("socket"):
        add("FAIL", "cpu.socket", f"{cpu['pn']} ({ca.get('socket')}) ≠ платформа ({p.get('socket')})")
    if n_cpu < 1 or n_cpu > lim["max_cpu"]:
        add("FAIL", "cpu.count", f"CPU {n_cpu} шт вне 1..{lim['max_cpu']} (ограничение 1S/2S и сокетов платформы)")

    cpu_tdp = max((x["attrs"].get("tdp_max") or x["attrs"].get("tdp") or 0) for x in cpus)
    if p.get("cool_limit") and cpu_tdp > p["cool_limit"]:
        add("FAIL", "cool.tdp", f"Охлаждение {p['cool_limit']} Вт < TDP CPU {cpu_tdp} Вт")

    n_dimm = sum(i["qty"] for i in rams)
    ram_gb = 0
    for m in rams:
        a = m["attrs"]
        gb = a.get("gb") or 0
        ram_gb += gb * m["qty"]
        if a.get("ddr") != lim["ddr"]:
            add("FAIL", "ram.ddr", f"{m['pn']}: {a.get('ddr')} ≠ {lim['ddr']}")
        if a.get("ecc") is False:
            add("FAIL", "ram.ecc", f"{m['pn']}: без ECC")
        if lim["mem"] == "RDIMM" and not a.get("reg"):
            add("FAIL", "ram.reg", f"{m['pn']}: серверный CPU требует RDIMM, не UDIMM")
        if lim["mem"] == "UDIMM" and a.get("reg"):
            add("FAIL", "ram.udimm", f"{m['pn']}: entry-сокет требует UDIMM, не RDIMM")
    if n_dimm and n_dimm < lim["min"]:
        add("FAIL", "ram.min", f"Планок {n_dimm} < минимума {lim['min']} (по числу CPU)")
    if n_dimm > lim["slots"]:
        add("FAIL", "ram.slots", f"Планок {n_dimm} > доступных {lim['slots']} (слоты пустого сокета не используются)")
    if n_dimm and lim["step"] and n_dimm % lim["step"]:
        add("WARN", "ram.population", f"{n_dimm} не кратно {lim['step']} каналам (рекомендация)")
    if ram_gb > lim["max_gb"]:
        add("FAIL", "ram.max", f"ОЗУ {ram_gb} ГБ > максимума {lim['max_gb']} ГБ")

    has_sas = any(x["attrs"].get("sas") for x in ctrls)
    n_disk = 0
    n_m2 = 0
    for d in disks:
        a = d["attrs"]
        ff = a.get("ff")
        iface = a.get("iface")
        if ff == "M.2":
            n_m2 += d["qty"]
            continue
        n_disk += d["qty"]
        if iface == "NVMe" and not p.get("nvme"):
            add("FAIL", "disk.nvme", f"{d['pn']}: нет NVMe-бэкплейна")
        if iface == "SAS" and not (p.get("sas") or has_sas):
            add("FAIL", "disk.sas", f"{d['pn']}: SAS требует RAID/HBA или SAS-бэкплейн")
        if ff == "3.5" and p.get("bay_size") == "2.5":
            add("FAIL", "disk.ff", f"{d['pn']}: 3.5\" в 2.5\" отсек")
        if ff == "2.5" and p.get("bay_size") == "3.5":
            add("WARN", "disk.ff25", f"{d['pn']}: 2.5\" в отсек 3.5\" — проверьте салазки/конвертер")
    if n_m2 > lim["m2"]:
        add("FAIL", "disk.m2", f"M.2 {n_m2} > слотов {lim['m2']} ({lim['m2_size']})")
    if n_disk > (p.get("bays") or 0):
        add("FAIL", "disk.bays", f"Дисков {n_disk} > отсеков {p.get('bays')}")

    n_gpu = sum(i["qty"] for i in gpus)
    if n_gpu:
        if not p.get("gpu_max"):
            add("FAIL", "gpu.support", "Платформа не заявляет GPU — запрещено")
        elif n_gpu > p["gpu_max"]:
            add("FAIL", "gpu.count", f"GPU {n_gpu} > {p['gpu_max']}")
        for g in gpus:
            w = g["attrs"].get("width") or 1
            if p.get("gpu_width") and w > p["gpu_width"]:
                add("FAIL", "gpu.width", f"{g['pn']}: {w}-slot > {p['gpu_width']}-slot")
    cards = n_gpu + sum(i["qty"] for i in ctrls) + sum(i["qty"] for i in nics if not i["attrs"].get("ocp"))
    slots = (p.get("pcie_x16") or 0) + (p.get("pcie_x8") or 0)
    if cards and slots and cards > slots:
        add("FAIL", "pcie", f"Карт {cards} > слотов {slots}")
    if any(i["attrs"].get("ocp") for i in nics) and not p.get("ocp"):
        add("FAIL", "ocp", "OCP-карта без OCP-слота")

    load = POWER["base"] + n_disk * POWER["drive"] + n_dimm * POWER["dimm"] + cpu_tdp * n_cpu
    for g in gpus:
        load += (g["attrs"].get("tdp") or POWER["gpu_default"]) * g["qty"]
    if p.get("psu_w"):
        n_psu = p.get("psu_n") or 1
        avail = p["psu_w"] * (n_psu - 1 if p.get("psu_red") and n_psu > 1 else n_psu)
        if load > avail:
            add("FAIL", "power", f"Нагрузка {load} Вт > {avail} Вт")
        elif load > 0.8 * avail:
            add("WARN", "power", f"Запас мал: {load} из {avail} Вт")

    totals = {}
    for i in items:
        if i.get("price") is not None:
            totals[i["currency"]] = totals.get(i["currency"], 0) + i["price"] * i["qty"]
    f = sum(1 for x in iss if x["level"] == "FAIL")
    return {
        "issues": iss,
        "power_w": load,
        "totals": totals,
        "ram_gb": ram_gb,
        "limits": lim,
        "verdict": "НЕВАЛИДНА" if f else ("ВАЛИДНА с оговорками" if iss else "ВАЛИДНА"),
    }