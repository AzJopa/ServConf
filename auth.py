# auth.py — вход по одноразовому коду на почту. Настройки почты шифруются Fernet (key.key рядом).
# Инициализация: python auth.py init   (спросит SMTP и список разрешённых email)
# Для демо без SMTP: set SKP_DEV_OTP=1  -> код печатается в консоль сервера.
import os, sys, json, secrets, hashlib, smtplib, ssl, datetime
from email.message import EmailMessage
from cryptography.fernet import Fernet
from store import con

KEY, MAIL = "key.key", "mail.enc"

def _fernet():
    if not os.path.exists(KEY):
        open(KEY, "wb").write(Fernet.generate_key())
    return Fernet(open(KEY, "rb").read())

def init():
    cfg = {}
    cfg["smtp_host"] = input("SMTP host: ").strip()
    cfg["smtp_port"] = int(input("SMTP port (465 SSL / 587 STARTTLS): ").strip() or "465")
    cfg["smtp_user"] = input("SMTP login: ").strip()
    cfg["smtp_pass"] = input("SMTP password / app-password: ").strip()
    cfg["from"] = input("From email: ").strip() or cfg["smtp_user"]
    cfg["allow_emails"] = [e.strip().lower() for e in input("Разрешённые email (через запятую): ").split(",") if e.strip()]
    cfg["use_ssl"] = cfg["smtp_port"] == 465
    open(MAIL, "wb").write(_fernet().encrypt(json.dumps(cfg).encode()))
    print("mail.enc создан. key.key и mail.enc не коммитить.")

def mail():
    return json.loads(_fernet().decrypt(open(MAIL, "rb").read()).decode())

def _now(): return datetime.datetime.now(datetime.timezone.utc)

def request_otp(email):
    cfg = mail()
    if email not in cfg["allow_emails"]: return False, "email не в списке доступа"
    c = con()
    last = c.execute("SELECT sent_at FROM otp WHERE email=? ORDER BY id DESC LIMIT 1", (email,)).fetchone()
    if last and (_now() - datetime.datetime.fromisoformat(last[0])).total_seconds() < 60:
        c.close(); return False, "код уже отправлен, подождите минуту"
    code = f"{secrets.randbelow(1000000):06d}"
    h = hashlib.sha256(code.encode()).hexdigest()
    exp = (_now() + datetime.timedelta(minutes=5)).isoformat()
    c.execute("INSERT INTO otp(email,code_hash,expires_at,sent_at) VALUES(?,?,?,?)", (email, h, exp, _now().isoformat()))
    c.commit(); c.close()
    if os.environ.get("SKP_DEV_OTP"):
        print(f"[DEV OTP] {email}: {code}", file=sys.stderr)
        return True, "DEV-режим: код в консоли сервера"
    msg = EmailMessage()
    msg["Subject"] = "Код входа — Конфигуратор серверов"
    msg["From"] = cfg["from"]; msg["To"] = email
    msg.set_content(f"Ваш одноразовый код: {code}\nДействителен 5 минут, 3 попытки.")
    try:
        if cfg.get("use_ssl", True):
            with smtplib.SMTP_SSL(cfg["smtp_host"], cfg["smtp_port"], context=ssl.create_default_context(), timeout=20) as s:
                s.login(cfg["smtp_user"], cfg["smtp_pass"]); s.send_message(msg)
        else:
            with smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"], timeout=20) as s:
                s.starttls(context=ssl.create_default_context()); s.login(cfg["smtp_user"], cfg["smtp_pass"]); s.send_message(msg)
    except Exception as e:
        return False, f"SMTP ошибка: {e}"
    return True, "код отправлен на почту"

def verify(email, code):
    c = con()
    r = c.execute("SELECT id,code_hash,expires_at,attempts,used FROM otp WHERE email=? ORDER BY id DESC LIMIT 1", (email,)).fetchone()
    if not r: c.close(); return None, "код не запрашивался"
    oid, h, exp, att, used = r
    if used: c.close(); return None, "код уже использован"
    if _now() > datetime.datetime.fromisoformat(exp): c.close(); return None, "код истёк"
    if att >= 3: c.close(); return None, "превышено число попыток"
    if hashlib.sha256(code.encode()).hexdigest() != h:
        c.execute("UPDATE otp SET attempts=attempts+1 WHERE id=?", (oid,)); c.commit(); c.close()
        return None, "неверный код"
    c.execute("UPDATE otp SET used=1 WHERE id=?", (oid,))
    tok = secrets.token_urlsafe(32)
    c.execute("INSERT INTO session VALUES(?,?,?)", (tok, email, (_now() + datetime.timedelta(hours=8)).isoformat()))
    c.commit(); c.close()
    return tok, None

def session_email(tok):
    if not tok: return None
    c = con(); r = c.execute("SELECT email,expires_at FROM session WHERE token=?", (tok,)).fetchone(); c.close()
    if not r or _now() > datetime.datetime.fromisoformat(r[1]): return None
    return r[0]

def logout(tok):
    c = con(); c.execute("DELETE FROM session WHERE token=?", (tok,)); c.commit(); c.close()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "init": init()
    else: print("usage: python auth.py init")