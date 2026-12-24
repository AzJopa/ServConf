# diag.py — сколько позиций в каталоге и какую БД открыли
import os, store
c = store.con()
print("DB file:", os.path.abspath(store.DB))
print("cwd    :", os.getcwd())
print("total  :", c.execute("SELECT COUNT(*) FROM component").fetchone()[0])
for t in ("platform","cpu","ram","ssd","hdd","nic","controller","gpu"):
    print(f"  {t:<10}", c.execute("SELECT COUNT(*) FROM component WHERE type=?", (t,)).fetchone()[0])