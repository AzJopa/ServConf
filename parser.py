# parser.py — импорт прайса OCS. Только Rack-платформы с полным паспортом, новый товар с ценой.

import sys, os, re, json, collections
import openpyxl
from store import con
import refs

CHANNELS = {"LGA3647": 6, "LGA4189": 8, "LGA4677": 8, "LGA4710": 12,
            "LGA7529": 12, "SP3": 8, "SP5": 12, "LGA1200": 2,
            "LGA1700": 2, "LGA1151": 2}
SOCKET_DDR = {"SP3": "DDR4", "LGA4189": "DDR4", "LGA3647": "DDR4",
              "LGA1200": "DDR4", "SP5": "DDR5", "LGA4677": "DDR5",
              "LGA4710": "DDR5", "LGA7529": "DDR5", "LGA1700": "DDR5"}
MAX_MOD = {"DDR3": 64, "DDR4": 256, "DDR5": 512}
ENTRY = ("LGA1700", "LGA1200", "LGA1151")
AIC_BOARD = {"vega": "LGA4677", "tucana": "LGA4189", "virgo": "LGA3647", "vela": "LGA3647"}
SM_BOARD = {"H11": "SP3", "H12": "SP3", "H13": "SP5",
            "X11": "LGA3647", "X12": "LGA4189", "X13": "LGA4677"}
CSE_U = {"749": 4, "747": 4, "846": 4, "847": 4, "946": 4,
         "HS829": 2, "829": 2, "826": 2, "825": 2, "815": 1,
         "116": 1, "119": 1, "514": 1, "515": 1}
ASUS_U = {"ESC8000": 4, "ESC4000": 2, "RS720": 2, "RS700": 1,
          "RS520": 1, "RS500": 1}

REFURB = re.compile(r"\bpulled\b|\bpull\b|\brefurb|\bused\b|\bБУ\b|\bб/у\b|\bref\b", re.I)
LOCKED = re.compile(r"ProLiant|Option Kit|PowerEdge|ThinkSystem|Infortrend|EonStor|\bQNAP\b|\bHPE\b|Hewlett|4XB7|4M17|SR17A|540-BB|406-BB|P\d{5}-B21|P\d{5}-425", re.I)
LOCKED_V = {"hewlett packard enterprise", "hpe", "dell", "lenovo", "infortrend", "qnap", "ibm"}
ENT_DISK = re.compile(r"PM9A3|PM893|PM883|PM897|PM9D3|MZQL|MZ7L|MZWL|D3-S4|D7-P5|S45[12]0|S4620|SSDSC|Exos|Constellation|Nytro|Ultrastar|HC[35]\d0|WD Gold|MG0[6-9]|MG10|Kioxia|\bCD[68]\b|\bCM[67]\b|Micron (74|54|94|95)|Solidigm|\bSAS\b|U\.[23]|DWPD|Enterprise|Read Intensive|Mixed Use", re.I)
CONSUMER = re.compile(r"\b(990|980|970|960)\s*(PRO|EVO)|SN770|SN850|SN570|\bNV2\b|\bNV3\b|Legend|KC3000|MP600|Crucial P[35]|SA400|A400|BX500|MX500|P4-\d|P3[0-9]-\d", re.I)
DC_GPU = re.compile(r"RTX PRO|\bA100\b|\bH100\b|\bH200\b|L40S|\bL4\b|\bA30\b|\bA16\b|Tesla|RTX 6000 Ada|Quadro|\bT4\b|\bV100\b|\bA10\b|\bA40\b|\bL20\b|T1000|Instinct MI\d+", re.I)
VIEWS = {k.lower().replace("ё", "е"): v for k, v in {
    "Серверные платформы": "platform", "Серверные процессоры": "cpu",
    "Серверная оперативная память": "ram",
    "Серверные жёсткие диски (HDD)": "hdd",
    "Серверные твердотельные накопители (SSD)": "ssd",
    "Серверные контроллеры": "controller",
    "Ускорители и сопроцессоры": "gpu"}.items()}

def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower().replace("ё", "е")

def num(x):
    if x in (None, ""):
        return None
    try:
        return float(str(x).replace(",", ".").replace("\u00a0", "").replace(" ", ""))
    except ValueError:
        return None

def _i(m, g=1):
    return int(m.group(g)) if m else None

def _f(m, g=1):
    return float(m.group(g)) if m else None

def socket_hint(n):
    n2 = re.sub(r"pci-?e\s*(?:gen\s*)?[3-5](?:\.0)?", " ", n, flags=re.I)
    m = re.search(r"(?:LGA[\s-]?|\bs)(4710|4677|4189|3647|1700|1200|1151|7529|6096)\b", n2, re.I)
    if m:
        return "SP5" if m.group(1) == "6096" else "LGA" + m.group(1)
    if re.search(r"\bSP5\b|\b900[45]\b|EPYC\s*9\d{3}|Turin|Genoa", n2, re.I):
        return "SP5"
    if re.search(r"\bSP3\b|\b700[123]\b|EPYC\s*7\d{3}|Milan|\bRome\b", n2, re.I):
        return "SP3"
    if re.search(r"Granite|Xeon\s*6\d{3}P", n2, re.I):
        return "LGA4710"
    if re.search(r"sapphire|emerald|4th/5th|Gen[ .]?4/Gen[ .]?5", n2, re.I):
        return "LGA4677"
    if re.search(r"ice lake|Gen3|Gen 3|\b3rd\b", n2, re.I):
        return "LGA4189"
    if re.search(r"cascade|skylake|Xeon E5-2\d{3}|Bronze 32\d\d", n2, re.I):
        return "LGA3647"
    if re.search(r"Xeon E-|P12R", n2, re.I):
        return "LGA1200"
    for k, v in AIC_BOARD.items():
        if re.search(r"\b" + k + r"\b", n2, re.I):
            return v
    m = re.search(r"\b(H1[123]|X1[123])[A-Z]{2,}", n2)
    if m:
        return SM_BOARD[m.group(1)]
    m = re.search(r"(ESC\d+A?-E1[12]|RS\d+A?-E1[01])", n2, re.I)
    if m:
        s = m.group(1).upper()
        if "A-E12" in s:
            return "SP5"
        if "A-E11" in s or "A-E10" in s:
            return "SP3"
        if s.endswith("E11"):
            return "LGA4677"
        if s.endswith("E10"):
            return "LGA4189"
    return None

def ff_u(n):
    v = _i(re.search(r"\b(\d)\s*u\b", n, re.I))
    if v:
        return v
    m = re.search(r"CSE-([A-Z]{0,2}\d{3})", n, re.I)
    if m and m.group(1).upper() in CSE_U:
        return CSE_U[m.group(1).upper()]
    for k, v in ASUS_U.items():
        if re.search(r"\b" + k, n, re.I):
            return v
    return 4 if re.search(r"GPU SuperServer|ESC8000", n, re.I) else None

def dimm_info(n):
    m = re.search(r"(\d+)\s*[xх*]?\s*(?:ATX PWR/)?\s*DDR\s?([45])", n, re.I)
    if m:
        return int(m[1]), "DDR" + m[2]
    m = re.search(r"DDR\s?([45])[^,;]{0,18}?[xх*]\s*(\d+)", n, re.I)
    if m:
        return int(m[2]), "DDR" + m[1]
    m = re.search(r"(?<!DDR)(\d+)\s*[xх*]?\s*(?:U|R|LR)?DIMM", n, re.I)
    if m:
        return int(m[1]), None
    return None, None

def psu_info(n):
    best, bs = None, -1
    for m in re.finditer(r"(\d{3,4})\s*(?:W|Вт)\b", n, re.I):
        w = int(m[1])
        L = n[max(0, m.start() - 32):m.start()].lower()
        R = n[m.end():m.end() + 45].lower()
        if re.search(r"heatsink|cooler|tdp|радиатор", L):
            continue
        sc = 2 if re.search(r"redundant|platinum|titanium|gold|psu|power|crps|блок", L + R) else 0
        if re.search(r"crps|acbel|psu|power supply|блок питания", L):
            sc += 1
        if sc > bs or (sc == bs and best and w > best):
            best, bs = w, sc
    if best is None:
        m = re.search(r"(\d+(?:\.\d+)?)\s*KW", n, re.I)
        if m:
            best = int(float(m[1]) * 1000)
    if best is None:
        return None, None, False
    cnt = _i(re.search(r"(\d+)\s*[xх*]\s*" + str(best) + r"\s*(?:W|Вт)", n, re.I))
    red = bool(re.search(r"1\+1|redundant|\(\d\+\d\)", n, re.I))
    return best, (cnt or (2 if red else 1)), red

def cool_limit(n):
    lim = []
    for m in re.finditer(r"(?:heatsink|cooler|радиатор)[^,;]{0,30}?(\d{2,3})\s*(?:W|Вт)", n, re.I):
        if re.search(r"optional|опцион", n[max(0, m.start() - 30):m.start()], re.I):
            continue
        lim.append(int(m[1]))
    m = re.search(r"(?:LGA[\s-]?\d{4}|SP[356])[^,;]{0,40}?(\d{2,3})\s*(?:W|Вт)", n, re.I)
    if m:
        lim.append(int(m[1]))
    return min(lim) if lim else None

def sockets_of(n):
    m = re.search(r"(\d+)\s*[xх]\s*(?:\d+\s*)?LGA", n, re.I)
    if m:
        return int(m[1])
    if re.search(r"dual socket|dual intel|dual amd|2\s*[xх]\s*(?:AMD|EPYC|Xeon)", n, re.I):
        return 2
    if re.search(r"single socket|sigle socket|1\s*[xх]\s*(?:AMD|EPYC|Xeon)", n, re.I):
        return 1
    return 2

def pcie_slots(n):
    x16 = x8 = 0
    for m in re.finditer(r"(\d+)\s*[xх*]\s*PCI-?E[^,;]{0,25}?[xх]\s*(16|8)", n, re.I):
        c, w = int(m[1]), int(m[2])
        if w == 16:
            x16 += c
        else:
            x8 += c
    return x16, x8

def gpu_info(n, model, x16):
    for key, val in refs.GPU_REF.items():
        if not isinstance(val, dict):
            continue
        mx = val.get("max") or val.get("gpu_max")
        wd = val.get("width") or val.get("gpu_width") or 2
        if mx is None:
            continue
        if key.lower() in (model or "").lower() or key.lower() in n.lower():
            return mx, wd
    if not re.search(r"\bGPU\b|graphics|ускорител", n, re.I):
        return 0, None
    width = 1 if re.search(r"single[ -]?slot|1[ -]?slot", n, re.I) else 2
    m = (re.search(r"(\d+)\s*[xх*]?\s*(?:double-width|dual-slot|single-width|single-slot|double-deck)?\s*GPU", n, re.I)
         or re.search(r"(?:up to|supports?|for)\s*(\d+)\s*GPU", n, re.I))
    cnt = int(m[1]) if m else None
    if cnt is None:
        m = re.search(r"(\d+)\s*[xх*]\s*PCI-?E[^,;]{0,20}?x16", n, re.I)
        cnt = int(m[1]) if m else (x16 or 1)
    return cnt, width

def lan_info(n):
    m = re.search(r"(\d+)\s*[xх]\s*(\d+(?:\.\d+)?)\s*GbE", n, re.I)
    if m and not re.search(r"QSFP|OSFP|InfiniBand|\bHDR\b|\bNDR\b|\b400G\b|\b800G\b",
                           n[max(0, m.start() - 24):m.end() + 24], re.I):
        return f"{m.group(1)}x{m.group(2)}GbE"
    m = re.search(r"(\d+)\s*[xх]\s*(\d+)\s*G\s*(?:SFP\+|RJ-?45|Base-?T)", n, re.I)
    if m:
        return f"{m.group(1)}x{m.group(2)}G"
    m = re.search(r"onboard[^,;]{0,30}?(\d+)\s*[xх]\s*(\d+(?:\.\d+)?)\s*G", n, re.I)
    if m:
        return f"{m.group(1)}x{m.group(2)}G"
    if re.search(r"no LAN|without LAN", n, re.I):
        return "no LAN"
    return None

def cap_gb(n):
    m = re.search(r"([\d.]+)\s*TB(?!W)", n, re.I)
    if m and float(m[1]) <= 200:
        return int(round(float(m[1]) * 1000))
    m = re.search(r"(\d{2,5})\s*GB", n, re.I)
    return int(m[1]) if m else None

def classify(g, k, v, name):
    G, K, V = norm(g), norm(k), norm(v)
    if G == "серверы" and K == "комплектующие для серверов":
        return VIEWS.get(V)
    if G == "комплектующие для пк":
        if K == "процессоры" and re.search(r"xeon|epyc", name, re.I):
            return "cpu"
        if K == "оперативная память" and re.search(r"rdimm|lrdimm|\becc\b", name, re.I) and not re.search(r"non-?ecc|so-?dimm", name, re.I):
            return "ram"
        if K == "накопители информации" and ENT_DISK.search(name):
            return "ssd" if ("ssd" in V or re.search(r"ssd|nvme|m\.2", name, re.I)) else "hdd"
        if K == "видеокарты" and DC_GPU.search(name):
            return "gpu"
    if G == "сетевое оборудование" and V == "серверные сетевые адаптеры":
        return "nic"
    return None

def extract(t, n, pn):
    a = {}
    if t == "platform":
        a["u"] = ff_u(n)
        a["socket"] = socket_hint(n)
        a["sockets"] = sockets_of(n)
        d, ddr = dimm_info(n)
        a["dimm"] = d
        a["ddr"] = ddr or SOCKET_DDR.get(a["socket"])
        if not a["dimm"] and a["socket"]:
            a["dimm"] = CHANNELS.get(a["socket"], 8) * a["sockets"]
            a["dimm_derived"] = True
        a["channels"] = CHANNELS.get(a["socket"])
        a["slots_per_socket"] = round((a["dimm"] or 0) / (a["sockets"] or 1)) or None
        a["max_ram_gb"] = (a["dimm"] or 0) * MAX_MOD.get(a["ddr"], 256)
        m = re.search(r"up to\s*(\d+)\s*TB", n, re.I)
        if m:
            a["max_ram_gb"] = int(m[1]) * 1024
        a["psu_w"], a["psu_n"], a["psu_red"] = psu_info(n)
        a["bays"] = _i(re.search(r"(\d+)\s*[- ]?bay", n, re.I) or re.search(r"(\d+)\s*[xх]\s*(?:2\.5|3\.5)", n))
        m = re.search(r"(2\.5|3\.5)", n)
        a["bay_size"] = m.group(1) if m else None
        a["sata"] = True
        a["sas"] = bool(re.search(r"SAS3\d{3}|LSI3\d{3}|tri-?mode|onboard SAS|integrated SAS|SAS IOC|12G SAS|24G SAS", n, re.I))
        a["nvme"] = bool(re.search(r"NVMe|U\.[23]|tri-?mode", n, re.I))
        a["m2"] = bool(re.search(r"M\.2", n, re.I))
        m = re.search(r"(\d+)\s*[xх*]\s*M\.2", n, re.I)
        a["m2_slots"] = int(m[1]) if m else (1 if a["m2"] else 0)
        a["rdimm"] = bool(re.search(r"RDIMM", n, re.I))
        x16, x8 = pcie_slots(n)
        a["pcie_x16"], a["pcie_x8"] = x16, x8
        a["ocp"] = bool(re.search(r"OCP", n, re.I))
        a["gpu_max"], a["gpu_width"] = gpu_info(n, a.get("model"), x16)
        a["cool_limit"] = cool_limit(n)
        a["lan"] = lan_info(n)
        if a["lan"]:
            sp = re.findall(r"(\d+(?:\.\d+)?)\s*G", a["lan"])
            a["onboard_nic"] = {
                "speed": max(map(float, sp)) if sp else None,
                "ports": _i(re.search(r"(\d+)\s*[xх]", a["lan"])) or 1,
                "medium": "SFP" if re.search(r"SFP|QSFP|fiber|optical", a["lan"], re.I) else "RJ45"
            }
        m = re.search(r"\b(SYS-[A-Z0-9-]+|AS-\d[A-Z0-9-]+|RS\d+[A-Z0-9-]*|ESC\d+[A-Z0-9-]*|SL\d+[A-Z0-9-]*|SR\d+[A-Z0-9-]*|ASR\d+[A-Z0-9-]*|SYR\d+[A-Z0-9-]*|SB\d+-[A-Z0-9]+|HA\d+-[A-Z0-9]+|A\d-[A-Z0-9-]+|RMC-[A-Z0-9]+)\b", n)
        a["model"] = m.group(1) if m else pn
    elif t == "cpu":
        ref = refs.CPU_REF.get((pn or "").strip().upper(), {})
        m = re.search(r"(LGA[\s-]?\d{4}|SP[356])", n, re.I)
        a["socket"] = m.group(1).upper().replace(" ", "").replace("-", "") if m else socket_hint(n)
        m = (re.search(r"(\d+)\s*C\s*/\s*(\d+)\s*T", n, re.I)
             or re.search(r"(\d+)\s*(?:Cores?|ядер\w*)[,\s/]+(\d+)\s*(?:Threads?|поток\w*)", n, re.I)
             or re.search(r"\((\d+)\s*/\s*(\d+)\)", n))
        if m:
            a["cores"], a["threads"] = int(m[1]), int(m[2])
        else:
            a["cores"] = _i(re.search(r"(\d+)[\s-]*(?:Core|ядер)", n, re.I))
            a["threads"] = _i(re.search(r"(\d+)[\s-]*(?:Thread|поток)", n, re.I))
        m = re.search(r"([\d.]+)\s*/\s*([\d.]+)\s*GHz", n, re.I) or re.search(r"([\d.]+)\s*GHz\s*[-–]\s*([\d.]+)\s*GHz", n, re.I)
        if m:
            a["freq"], a["boost"] = float(m[1]), float(m[2])
        else:
            a["freq"] = _f(re.search(r"([\d.]+)\s*GHz", n, re.I))
        m = re.search(r"(\d{2,3})\s*/\s*(\d{2,3})\s*(?:W|Вт)", n, re.I)
        if m:
            a["tdp"], a["tdp_max"] = int(m[1]), int(m[2])
        else:
            a["tdp"] = _i(re.search(r"(\d{2,3})\s*(?:W|Вт)\b", n))
            a["tdp_max"] = a["tdp"]
        m = re.search(r"(Xeon\s+(?:Silver|Gold|Platinum|Bronze)\s+\d{4}[A-Z+]*|Xeon\s+E-\d{4}[A-Z]*|Xeon\s+6\d{3}[A-Z]*|EPYC\s+\d{4}[A-Z]*)", n, re.I)
        a["model"] = m.group(1) if m else None
        for k, v in ref.items():
            if a.get(k) is None:
                a[k] = v
        if not a.get("model"):
            a["model"] = ref.get("model") or pn
        one_s = bool(re.search(r"\b1S\b", n, re.I)) or a["socket"] in ENTRY or bool(re.search(r"EPYC\s+\d{4}P\b", a.get("model") or "", re.I))
        a["max_s"] = 1 if one_s else 2
        if ref.get("max_s"):
            a["max_s"] = ref["max_s"]
    elif t == "ram":
        a["gb"] = _i(re.search(r"(\d+)\s*GB", n, re.I))
        m = re.search(r"DDR([345])", n, re.I)
        a["ddr"] = "DDR" + m.group(1) if m else None
        a["ecc"] = bool(re.search(r"\becc\b|rdimm|lrdimm", n, re.I))
        a["reg"] = bool(re.search(r"rdimm|lrdimm|\breg\b", n, re.I))
        m = re.search(r"(\d{4})\s*(?:MT/s|MHz)|DDR[345]-?(\d{4})", n, re.I)
        a["speed"] = int(m.group(1) or m.group(2)) if m else None
    elif t in ("ssd", "hdd"):
        a["gb"] = cap_gb(n)
        a["iface"] = "NVMe" if re.search(r"nvme|pcie|u\.[23]", n, re.I) else ("SAS" if re.search(r"\bsas\b", n, re.I) else "SATA")
        m = re.search(r"(2[.,]5|3[.,]5|M\.2|E1\.S|E3\.S|\bLFF\b|\bSFF\b)", n, re.I)
        if m:
            v = m.group(1).upper().replace(",", ".")
            a["ff"] = {"LFF": "3.5", "SFF": "2.5"}.get(v, v)
        else:
            a["ff"] = None
        m = re.search(r"([\d.]+)\s*DWPD", n, re.I)
        a["dwpd"] = float(m[1]) if m else None
        if t == "hdd":
            m = re.search(r"(5400|7200|10000|15000|10K|15K)", n, re.I)
            if m:
                a["rpm"] = {"10K": 10000, "15K": 15000}.get(m.group(1).upper()) or int(m.group(1))
        if a["ff"] is None:
            a["ff"] = "2.5" if (a.get("rpm") or 0) >= 10000 else "3.5"
        if a["ff"] is None:
            a["ff"] = "2.5"
    elif t == "controller":
        a["kind"] = "raid" if re.search(r"raid|megaraid", n, re.I) else "hba"
        a["sas"] = bool(re.search(r"\bSAS\b|12G|24G", n, re.I))
        a["ports"] = _i(re.search(r"(\d+)\s*(?:port|порт|-?\s*\d+i\b)", n, re.I))
    elif t == "gpu":
        m = re.search(r"(RTX PRO \d{4}|RTX A\d{4}|A100|H100|H200|L40S|L20|L4|A10|A16|A30|A40|T1000|T4|V100|MI\d{3})", n, re.I)
        a["model"] = m.group(1).upper() if m else None
        a["vram"] = _i(re.search(r"(\d+)\s*GB\b", n, re.I) or re.search(r"(\d+)\s*G\b", n, re.I))
        a["tdp"] = _i(re.search(r"(\d{2,3})\s*W\b", n))
        a["width"] = 2 if re.search(r"2\s*[x-]?\s*slot|dual|double", n, re.I) else 1
        w, tdp = refs.gpu_profile((a.get("model") or "") + " " + n)
        a["width"] = w or a["width"]
        a["tdp"] = tdp or a.get("tdp")
    elif t == "nic":
        sp = re.findall(r"(\d{1,3})\s*G(?:bE|b/s|bps|base|\b)", n, re.I)
        a["speed"] = max(map(int, sp)) if sp else None
        a["ports"] = _i(re.search(r"(\d+)\s*(?:port|порт|x\s*SFP|x\s*RJ45|x\s*QSFP)", n, re.I)) or (2 if re.search(r"dual|2x", n, re.I) else 1)
        a["ocp"] = bool(re.search(r"OCP", n, re.I))
    return {k: v for k, v in a.items() if v is not None}

def short_of(t, a, pn):
    j = lambda parts: " ".join(str(x) for x in parts if x not in (None, ""))
    if t == "platform":
        bays = f"{a['bays']}x{a['bay_size']}" if a.get("bay_size") else (f"{a['bays']} bay" if a.get("bays") else "")
        return j([a.get("model") or pn, f"{a['u']}U" if a.get("u") else "", bays])
    if t == "cpu":
        spec = []
        if a.get("cores"):
            spec.append(f"{a['cores']}C/{a.get('threads', '?')}T".replace("/?T", ""))
        if a.get("freq"):
            spec.append(f"{a['freq']}–{a['boost']}GHz" if a.get("boost") else f"{a['freq']}GHz")
        if a.get("tdp"):
            spec.append(f"{a['tdp']}W")
        return j([a.get("model") or pn, "(" + ", ".join(spec) + ")" if spec else ""])
    if t == "ram":
        return j([f"{a['gb']}GB" if a.get("gb") else "", a.get("ddr"),
                  "RDIMM" if a.get("reg") else "UDIMM",
                  "ECC" if a.get("ecc") else "",
                  f"{a['speed']}MT/s" if a.get("speed") else ""])
    if t in ("ssd", "hdd"):
        return j([f"{a['gb']}GB" if a.get("gb") else "", a.get("iface"), a.get("ff"),
                  f"{a['dwpd']}DWPD" if a.get("dwpd") else ""])
    if t == "controller":
        return j([a.get("kind", "ctrl").upper(), "SAS" if a.get("sas") else "",
                  f"{a['ports']}p" if a.get("ports") else ""])
    if t == "gpu":
        return j([a.get("model") or pn, f"{a['vram']}GB" if a.get("vram") else "",
                  f"{a['tdp']}W" if a.get("tdp") else ""])
    if t == "nic":
        return j([f"{a['speed']}GbE" if a.get("speed") else "",
                  f"x{a['ports']}" if a.get("ports") else "",
                  "OCP" if a.get("ocp") else ""])
    return pn

def gate(a):
    if not a.get("u"):
        return "не Rack / нет юнитов"
    if not a.get("socket"):
        return "не распознан сокет"
    if not a.get("dimm"):
        return "нет DIMM"
    if not a.get("psu_w"):
        return "нет БП"
    if not a.get("bays"):
        return "нет отсеков"
    return None

def build_index(header):
    idx = {}
    exact = {"группа оборудования": "g", "категория оборудования": "k",
             "вид оборудования": "v", "производитель": "vendor",
             "номенклатурный номер": "code", "каталожный номер": "pn",
             "некондиция/распродажа": "sale", "наименование": "name",
             "цена": "price", "валюта": "cur"}
    for i, h in enumerate(header):
        if norm(h) in exact:
            idx[exact[norm(h)]] = i
    miss = [k for k in exact.values() if k not in idx]
    if miss:
        raise SystemExit(f"В шапке нет колонок: {miss}")
    return idx

def main(path):
    c = con()
    c.execute("CREATE TEMP TABLE IF NOT EXISTS _seen(code TEXT PRIMARY KEY)")
    c.execute("DELETE FROM _seen")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    it = ws.iter_rows(values_only=True)
    idx = build_index(next(it))
    G = lambda r, k: (r[idx[k]] if idx[k] < len(r) else None)
    cand = {}
    excl = collections.Counter()
    gate_rej = collections.Counter()
    gate_ex = []
    total = 0
    for r in it:
        total += 1
        if not r or G(r, "code") in (None, ""):
            continue
        name = str(G(r, "name") or "")
        vendor_raw = str(G(r, "vendor") or "")
        vendor = refs.vendor_short(vendor_raw)
        t = classify(G(r, "g"), G(r, "k"), G(r, "v"), name)
        if not t:
            excl["вне scope"] += 1
            continue
        if REFURB.search(name):
            excl["refurbished"] += 1
            continue
        if LOCKED.search(name) or norm(vendor_raw) in LOCKED_V:
            excl["vendor-locked"] += 1
            continue
        price = num(G(r, "price"))
        if price is None:
            excl["без цены"] += 1
            continue
        if t in ("ssd", "hdd"):
            if not ENT_DISK.search(name) or CONSUMER.search(name) or vendor.lower() in refs.CONSUMER_DISK_VENDORS:
                excl["не enterprise-накопитель"] += 1
                continue
        if t == "gpu" and CONSUMER.search(name):
            excl["потребительская линейка"] += 1
            continue
        a = extract(t, name, str(G(r, "pn") or ""))
        if t == "ram" and not (a.get("ecc") or a.get("reg")):
            excl["несерверная память"] += 1
            continue
        if t == "platform":
            why = gate(a)
            if why:
                gate_rej[why] += 1
                if len(gate_ex) < 15:
                    gate_ex.append({"pn": G(r, "pn"), "why": why, "name": name[:90]})
                continue
        cand.setdefault(str(G(r, "code")), []).append((t, r, a, price, vendor))
    dups = 0
    per = collections.Counter()
    for code, lst in cand.items():
        lst.sort(key=lambda x: bool(x[1][idx["sale"]]))
        t, r, a, price, vendor = lst[0]
        dups += len(lst) - 1
        c.execute("""INSERT INTO component(code,vendor,pn,name,type,price,currency,short,attrs)
                     VALUES(?,?,?,?,?,?,?,?,?)
                     ON CONFLICT(code) DO UPDATE SET vendor=excluded.vendor,pn=excluded.pn,name=excluded.name,
                     type=excluded.type,price=excluded.price,currency=excluded.currency,short=excluded.short,attrs=excluded.attrs""",
                  (code, vendor, str(G(r, "pn") or ""), str(G(r, "name") or ""), t, price, G(r, "cur"),
                   short_of(t, a, str(G(r, "pn") or "")), json.dumps(a, ensure_ascii=False)))
        per[t] += 1
        c.execute("INSERT OR IGNORE INTO _seen(code) VALUES(?)", (code,))
    stale = c.execute("DELETE FROM component WHERE code NOT IN (SELECT code FROM _seen)").rowcount
    c.commit()
    rep = {"rows_total": total, "accepted": sum(per.values()), "per_type": dict(per),
           "duplicates": dups, "excluded": dict(excl), "removed_stale": stale,
           "platform_gate_rejected": dict(gate_rej), "gate_examples": gate_ex}
    json.dump(rep, open("import_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Строк: {total} | принято: {rep['accepted']} | дублей: {dups} | удалено устаревших: {stale}")
    print("По типам:", dict(per))
    print("Исключено:", dict(excl))
    print("Платформы отсеяны гейтом:", dict(gate_rej))
    c.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python parser.py <price.xlsx>")
    main(sys.argv[1])