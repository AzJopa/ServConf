import pathlib
p = pathlib.Path("ui/index.html"); s = p.read_text(encoding="utf-8")
log = []

old1 = 'const gp=items.find(i=>i.type==="gpu"); S.gpu=gp?gp.code:"";'
new1 = 'const gp=items.find(i=>i.type==="gpu"); S.gpu=gp?gp.code:""; S.gpuQty=gp?(gp.qty||1):1;'
if "S.gpuQty=gp?" in s:
    log.append("qty GPU уже восстанавливается")
elif old1 in s:
    s = s.replace(old1, new1, 1); log.append("drawerEdit: запомнили количество GPU")
else:
    log.append("ЯКОРЬ 1 НЕ НАЙДЕН")

old2 = 'closeDrawer(); switchTab("cfg"); renderAll(); scheduleCheck(0); toast("Загружено в конфигуратор");'
new2 = ('closeDrawer(); switchTab("cfg"); renderAll(); '
        '$("gpuQty").value=S.gpuQty||1; updateGpuMax(); scheduleCheck(0); toast("Загружено в конфигуратор");')
if '$("gpuQty").value=S.gpuQty' in s:
    log.append("счетчик уже выставляется")
elif old2 in s:
    s = s.replace(old2, new2, 1); log.append("drawerEdit: счетчик GPU выставляется из спеки")
else:
    log.append("ЯКОРЬ 2 НЕ НАЙДЕН")

if any("НЕ НАЙДЕН" not in x and "уже" not in x for x in log):
    p.write_text(s, encoding="utf-8")
print("; ".join(log))