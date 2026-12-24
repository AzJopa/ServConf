import re
VENDOR_SHORT = {
    "intel corporation":"Intel","intel":"Intel","samsung electronics":"Samsung","samsung":"Samsung",
    "shenzhen kingspec electronics technology co ltd":"KingSpec","kingspec":"KingSpec",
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
    "eltex":"Eltex","huawei":"Huawei","foxline":"FoxLine","wd virtual":"WD",
}
def vendor_short(v):
    s = (v or "").strip()
    k = re.sub(r"\s+", " ", re.sub(r"[^0-9a-zа-я ]", " ", s.lower())).strip()
    if k in VENDOR_SHORT: return VENDOR_SHORT[k]
    s2 = re.sub(r"\b(CO|LTD|LIMITED|INC|LLC|GMBH|CORPORATION|CORP|TECHNOLOGY|TECHNOLOGIES|ELECTRONICS|SHENZHEN|INTERNATIONAL|GROUP|COMPANY)\b", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s2).strip(" ,.") or s
CONSUMER_DISK_VENDORS = {"kingspec","netac","kingdian","goldenfir","walram","fanxiang","smartbuy","digma",
    "hikvision","hiksemi","dahua","apacer","patriot","silicon power","teamgroup","team group","adata",
    "transcend","crucial","pny","goodram","lexar","move speed","oscoo","foxline"}
ENTERPRISE_DISK = re.compile(
    r"PM8[0-9]{2}|PM9[0-9A-Z]{2}|PM1[67][0-9]{2}|MZ7L|MZQL|MZWL|MZIL|D3-S4|D7-P5|D5-P5|P4[56][0-9]{2}|"
    r"SSDSC|SSDPF|Solidigm|Micron\s*[579][0-9]{3}|MTFDD|MTFDK|\bCD[68]\b|\bCM[67]\b|KCD[0-9]|KCM[0-9]|Kioxia|"
    r"Exos|Nytro|Constellation|Ultrastar|WD\s*Gold|DC\s*HC[0-9]|SN[68]40|\bMG0[6-9]\b|\bMG1[0-9]\b|PX0[45]|"
    r"\bDC[0-9]{3,4}\b|PE[689][0-9]{3}|ES3[0-9]{3}|DWPD|Enterprise|Read\s*Intensive|Mixed\s*Use|"
    r"Write\s*Intensive|Data\s?Cent(?:er|re)|\bPLP\b|Power\s*Loss|\bU\.[23]\b|\bSAS\b", re.I)
CPU_REF = {
    "100-000000046":{"model":"EPYC 7402","cores":24,"threads":48,"freq":2.8,"boost":3.35,"tdp":200,"socket":"SP3","max_s":2},
    "100-000000794":{"model":"EPYC 9274F","cores":24,"threads":48,"freq":4.05,"boost":4.3,"tdp":320,"socket":"SP5","max_s":2},
    "CM8071505024905":{"model":"Xeon E-2456","cores":6,"threads":12,"freq":3.3,"boost":5.1,"tdp":80,"socket":"LGA1700","max_s":1},
}
GPU_REF = {
    "ESC8000A-E13X":{"max":8,"width":2},"ESC8000A-E13":{"max":8,"width":2},"ESC8000A-E12":{"max":8,"width":2},
    "ESC4000A-E12":{"max":4,"width":2},"ESC8000":{"max":8,"width":2},"SYS-821GE":{"max":8,"width":2},
    "SYS-421GE":{"max":4,"width":2},"GPU SuperServer":{"max":8,"width":2},
}
GPU_PROFILE = [
    (r"RTX PRO 6000|RTX 6000 Ada",2,600),(r"\bH100\b|\bH200\b",2,700),(r"\bA100\b",2,400),
    (r"L40S",1,300),(r"\bL4\b|\bT4\b|\bA2\b",1,72),(r"Instinct MI\d+",2,300),
]
def gpu_profile(name):
    for rx,w,tdp in GPU_PROFILE:
        if re.search(rx,name,re.I): return w,tdp
    return None,None
