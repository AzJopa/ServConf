# refs.py — справочники: короткие вендоры, потребительские бренды, эталонные CPU и платформы по PN.
import re

VENDOR_SHORT = {
 "intel corporation":"Intel","intel":"Intel","samsung electronics":"Samsung","samsung":"Samsung",
 "shenzhen kingspec electronics technology co ltd":"KingSpec","kingspec":"KingSpec","foxline":"Foxline",
 "hewlett packard enterprise":"HPE","hpe":"HPE","supermicro":"Supermicro","super micro":"Supermicro",
 "kingston technology":"Kingston","kingston":"Kingston","micron technology":"Micron","micron":"Micron",
 "seagate technology":"Seagate","seagate":"Seagate","western digital":"WD","wd":"WD",
 "nvidia":"NVIDIA","mellanox":"NVIDIA","mellanox technologies":"NVIDIA","amd":"AMD",
 "broadcom":"Broadcom","lsi":"Broadcom","kioxia":"Kioxia","toshiba":"Kioxia","solidigm":"Solidigm",
 "sk hynix":"SK hynix","hynix":"SK hynix","gooxi":"Gooxi","aic":"AIC","asus":"ASUS",
 "asrock rack":"ASRock Rack","gigabyte":"Gigabyte","msi":"MSI","tyan":"Tyan","inventec":"Inventec",
 "chelsio":"Chelsio","qlogic":"QLogic","dell":"Dell","lenovo":"Lenovo","vandor":"Vandor",
 "learsun":"Learsun","aquarius":"Аквариус","kraftway":"Kraftway","delta":"Delta","acbel":"Acbel",
 "lite-on":"Lite-On","fsp":"FSP","ablecom":"Ablecom","alseye":"Alseye","snr":"SNR","qtech":"QTECH",
 "eltex":"Eltex","huawei":"Huawei",
}

def vendor_short(v):
    s = (v or "").strip()
    k = re.sub(r"\s+", " ", re.sub(r"[^0-9a-zа-я ]", " ", s.lower())).strip()
    if k in VENDOR_SHORT: return VENDOR_SHORT[k]
    s2 = re.sub(r"\b(CO|LTD|LIMITED|INC|LLC|GMBH|CORPORATION|CORP|TECHNOLOGY|TECHNOLOGIES|ELECTRONICS|SHENZHEN|INTERNATIONAL|GROUP|COMPANY)\b","",s,flags=re.I)
    return re.sub(r"\s+"," ",s2).strip(" ,.") or s

CONSUMER_DISK_VENDORS = {"kingspec","netac","kingdian","goldenfir","walram","fanxiang","smartbuy","digma",
 "hikvision","hiksemi","dahua","apacer","patriot","silicon power","teamgroup","team group","adata",
 "transcend","crucial","pny","goodram","lexar","move speed","oscoo","foxline"}

# Эталонные CPU по партномеру: перекрывает пробелы парсинга наименования.
CPU_REF = {
 "100-000000046": {"model":"EPYC 7402","cores":24,"threads":48,"freq":2.8,"boost":3.35,"tdp":200,"socket":"SP3","max_s":2},
 "CM8071505024905": {"model":"Xeon E-2456","cores":6,"threads":12,"freq":3.3,"boost":5.1,"tdp":80,"socket":"LGA1700","max_s":1},
}

# Паспорт платформы по партномеру. Приоритетнее парсинга наименования.
# Базовое правило: у любой серверной платформы есть минимум 1 слот M.2 2280 (rules._platform).
# Сюда добавляются подтверждённые по документации значения, чтобы не гадать.
PLATFORM_REF = {
 "90SF03X1-M000E0": {"m2_slots": 2, "m2_size": "22110"},          # ASUS RS521A-E12-RS24U
 "90SF03A1-M00060": {"m2_slots": 2, "m2_size": "2280/22110"},     # ASUS RS300-E12-PS4
 "90SF04I1-M000E0": {"m2_slots": 2, "m2_size": "22110", "gpu_max": 8, "gpu_width": 2},  # ASUS ESC8000A-E12
}