REM Первая часть
pip install -r requirements.txt
python parser.py SKLAD_OCS_18.12.2026.xlsx
python selftest.py
REM Вторая часть
python kptest.py
REM Третья часть
python auth.py init REM SMTP + разрешённые email -> mail.enc (+key.key)
python -m uvicorn app:app --host 0.0.0.0 --port 8080
