"""BASIYRA 1 ariza boti.

Saytdagi "30 daqiqalik bepul konsultatsiya" formasi mijozni t.me/<bot>?start=<payload> ga yuboradi.
Mijoz "Start"ni bosganda bot arizani ochadi, adminlarga yuboradi, mijozga rahmat aytadi va
bi/seats.json dagi bo'sh joylar sonini kamaytiradi (sayt shu fayldan o'qiydi).

Muhit o'zgaruvchilari: BOT_TOKEN (majburiy), ADMIN_CHAT_ID (vergul bilan bir nechta bo'lishi mumkin),
RUN_SECONDS (standart 17400 — 4 soat 50 daqiqa), SEATS_FILE (standart bi/seats.json).
"""
import base64, datetime, json, os, subprocess, sys, time, urllib.error, urllib.request

TOKEN = os.environ.get("BOT_TOKEN", "").strip()
if not TOKEN:
    # Xato bilan tugatmaymiz: har 30 daqiqada "failed" xati kelmasin.
    print("::warning::LEAD_BOT_TOKEN secret qo'shilmagan: GitHub → Settings → Secrets and variables → Actions.")
    sys.exit(0)
ADMINS = [x.strip() for x in os.environ.get("ADMIN_CHAT_ID", "").split(",") if x.strip()]
API = f"https://api.telegram.org/bot{TOKEN}/"
RUN_SECONDS = float(os.environ.get("RUN_SECONDS", 17400))
SEATS_FILE = os.environ.get("SEATS_FILE", "bi/seats.json")
SITE_URL = os.environ.get("SITE_URL", "https://muradjanov-dev.github.io/basiyra-1/bi/")

# Saytdagi ro'yxatlar bilan bir xil tartibda bo'lishi shart.
SOHA = ["Savdo va distribyutorlik", "Chakana / ulgurji", "Ishlab chiqarish", "Oziq-ovqat", "Tekstil",
        "Xizmatlar", "Logistika", "Qurilish", "Boshqa"]
EMP = ["5", "10", "15", "20", "25", "30", "40", "50", "75", "100", "150", "200", "300", "400", "500+"]


def call(method, **params):
    req = urllib.request.Request(API + method, data=json.dumps(params).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=75) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        print("API xato", method, e.code, e.read()[:300], flush=True)
    except Exception as e:  # tarmoq uzilishi — keyingi aylanishda qayta urinadi
        print("Tarmoq xatosi", method, e, flush=True)
        time.sleep(3)
    return {}


def send(chat, text):
    return call("sendMessage", chat_id=chat, text=text, disable_web_page_preview=True)


def decode(p):
    """L + telefon(9) + soha + xodim + raqamlashtirish + egasiz + ism(base64url)."""
    if len(p) < 14 or p[0] != "L" or not p[1:10].isdigit():
        return None
    s = p[10]
    soha = SOHA[int(s)] if s.isdigit() and int(s) < len(SOHA) else "Ko'rsatilmagan"
    try:
        emp = EMP[int(p[11], 36)]
        dig, own = int(p[12], 36) * 10, int(p[13], 36) * 10
    except (ValueError, IndexError):
        return None
    raw = p[14:]
    try:
        name = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8", "ignore").strip()
    except Exception:
        name = ""
    return {"ism": name or "-", "telefon": "+998" + p[1:10], "soha": soha, "xodimlar": emp,
            "raqamlashtirish": f"{dig}%", "egasiz": f"{own}%"}


def tg_who(u):
    full = " ".join(x for x in [u.get("first_name"), u.get("last_name")] if x)
    return (f"@{u['username']} " if u.get("username") else "") + f"{full} (id {u.get('id')})"


def git_commit(path, msg):
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    subprocess.run(["git", "add", path], check=False)
    subprocess.run(["git", "-c", "user.name=basiyra-lead-bot", "-c",
                    "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                    "commit", "-q", "-m", msg], check=False)
    subprocess.run(["git", "pull", "-q", "--rebase"], check=False)
    subprocess.run(["git", "push", "-q"], check=False)


def publish_username(username):
    """Sayt formasi botni topishi uchun bi/bot.json ga bot nomini yozadi."""
    path = os.path.join(os.path.dirname(SEATS_FILE), "bot.json")
    try:
        with open(path) as f:
            if json.load(f).get("username") == username:
                return False
    except Exception:
        pass
    with open(path, "w") as f:
        json.dump({"username": username}, f)
    git_commit(path, f"bot: @{username}")
    return True


def update_seats():
    """bi/seats.json dagi bo'sh joylarni bittaga kamaytiradi va repoga yozadi (oy boshida qayta 10)."""
    month = datetime.date.today().strftime("%Y-%m")
    try:
        subprocess.run(["git", "pull", "-q", "--rebase"], check=False)
        with open(SEATS_FILE) as f:
            d = json.load(f)
    except Exception:
        d = {"total": 10, "left": 10, "month": month}
    if d.get("month") != month:
        d = {"total": d.get("total", 10), "left": d.get("total", 10), "month": month}
    d["left"] = max(0, int(d.get("left", 10)) - 1)
    with open(SEATS_FILE, "w") as f:
        json.dump(d, f)
    git_commit(SEATS_FILE, f"seats: {d['left']} ta joy qoldi")
    return d["left"]


def handle(msg, seen):
    chat = msg["chat"]["id"]
    user = msg.get("from", {})
    text = (msg.get("text") or "").strip()
    if text.startswith("/id"):
        send(chat, f"Chat ID: {chat}")
        return
    if text.startswith("/start"):
        payload = text[6:].strip()
        lead = decode(payload) if payload else None
        if lead:
            body = ("🆕 Yangi ariza: BASIYRA 1 ni o'rnatish va sun'iy intellekt joriy qilish bo'yicha 30 daqiqalik bepul konsultatsiya\n"
                    f"Ism: {lead['ism']}\nTelefon: {lead['telefon']}\nSoha: {lead['soha']}\n"
                    f"Xodimlar: {lead['xodimlar']}\nRaqamlashtirish: {lead['raqamlashtirish']}\n"
                    f"Mensiz ishlash: {lead['egasiz']}\nTelegram: {tg_who(user)}")
            for a in ADMINS:
                send(a, body)
            if not ADMINS:
                print("ADMIN_CHAT_ID yo'q — ariza faqat logga yozildi:\n" + body, flush=True)
            left = None
            if lead["telefon"] not in seen:
                seen.add(lead["telefon"])
                left = update_seats()
                for a in ADMINS:
                    send(a, f"Bepul konsultatsiya joylari: {left} ta qoldi.")
            send(chat, f"Rahmat, {lead['ism']}! Arizangiz qabul qilindi.\n"
                       "Tez orada BASIYRA 1 mutaxassisi siz bilan bog'lanib, 30 daqiqalik bepul konsultatsiya vaqtini kelishib oladi.")
            return
        call("sendMessage", chat_id=chat, disable_web_page_preview=True,
             text="BASIYRA 1 — biznesingiz kelajagini ichki va tashqi omillar orqali bashorat qiling va "
                  "foydangizni oshiring (+Sun'iy intellekt).\n\n👇 Saytni ko'rish uchun tugmani bosing.",
             reply_markup={"inline_keyboard": [
                 [{"text": "🌐 Saytni ko'rish", "web_app": {"url": SITE_URL + "?src=tg"}}],
                 [{"text": "📋 30 daqiqalik bepul konsultatsiya", "web_app": {"url": SITE_URL + "?src=tg#ariza"}}],
                 [{"text": "↗️ Brauzerda ochish", "url": SITE_URL}]]})
        return
    if str(chat) in ADMINS:
        return
    if text or msg.get("contact"):
        c = msg.get("contact")
        extra = f"\nKontakt: {c.get('phone_number')}" if c else ""
        for a in ADMINS:
            send(a, f"✉️ Botga xabar\nKimdan: {tg_who(user)}\nMatn: {text or '-'}{extra}")
        send(chat, "Rahmat! Xabaringiz qabul qilindi, BASIYRA 1 mutaxassisi tez orada javob beradi.")


def main():
    me = call("getMe").get("result", {})
    print(f"Bot ishga tushdi: @{me.get('username')} | adminlar: {len(ADMINS)}", flush=True)
    # Chat pastidagi doimiy "Sayt" tugmasi va Start'dan oldin ko'rinadigan tavsif.
    call("setChatMenuButton", menu_button={"type": "web_app", "text": "Sayt",
                                           "web_app": {"url": SITE_URL + "?src=tg"}})
    call("setMyShortDescription", short_description="BASIYRA 1 — biznes kelajagini bashorat qiling va foydani oshiring (+Sun'iy intellekt).")
    call("setMyDescription", description="BASIYRA 1 — biznesingiz kelajagini ichki va tashqi omillar orqali bashorat qiladigan "
                                         "Business Intelligence va sun'iy intellekt platformasi.\n\nSTART tugmasini bosing — sayt shu yerda ochiladi. "
                                         "30 daqiqalik bepul konsultatsiyaga yoziling.")
    first = publish_username(me["username"]) if me.get("username") else False
    if first or os.environ.get("NOTIFY_START"):
        for a in ADMINS:
            send(a, "✅ BASIYRA 1 ariza boti ishga tushdi. Saytdagi barcha arizalar shu yerga keladi.")
    call("deleteWebhook", drop_pending_updates=False)
    deadline, offset, seen = time.time() + RUN_SECONDS, None, set()
    while time.time() < deadline:
        params = {"timeout": 50, "allowed_updates": ["message"]}
        if offset is not None:
            params["offset"] = offset
        for u in call("getUpdates", **params).get("result", []):
            offset = u["update_id"] + 1
            if "message" in u:
                try:
                    handle(u["message"], seen)
                except Exception as e:
                    print("Xabarni qayta ishlashda xato:", e, flush=True)
    if offset is not None:  # oxirgi ko'rilgan yangilanishlarni tasdiqlash
        call("getUpdates", offset=offset, timeout=0)


if __name__ == "__main__":
    main()
