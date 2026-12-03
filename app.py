import os
import json
import time
import threading
import random
import re
import requests
import traceback
from datetime import datetime, timedelta
from flask import Flask, request, jsonify

# ============================================================
# CONFIG
# ============================================================
GREEN_API_ID = os.environ.get("710722822841")
GREEN_API_TOKEN = os.environ.get("11981aba8c81418cbbbf21b7e6379433b199d60b09fa4ef6aa")
OWNER_CHAT_ID = "19723884648@c.us"
OWNER_PHONE = "19723884648"
DATA_FILE = "dave_data.json"
ADMIN_PHONES = ["19723884648"]

app = Flask(__name__)

# ============================================================
# DATA STORAGE
# ============================================================
DEFAULT_DATA = {
    "customers": {},
    "bookings": [],
    "shops": {},
    "payments": [],
    "reminders_sent": [],
    "feedbacks": [],
    "blocked": [],
    "broadcasts": []
}

data = dict(DEFAULT_DATA)

if os.path.exists(DATA_FILE):
    try:
        with open(DATA_FILE, "r") as f:
            loaded = json.load(f)
            for k in DEFAULT_DATA:
                if k in loaded:
                    data[k] = loaded[k]
    except Exception as e:
        print("LOAD ERROR:", e)

def save():
    try:
        with open(DATA_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print("SAVE ERROR:", e)

# ============================================================
# GREEN API HELPERS
# ============================================================
def green_url(method):
    return f"https://api.green-api.com/waInstance{GREEN_API_ID}/{method}/{GREEN_API_TOKEN}"

def send(to, text):
    try:
        r = requests.post(
            green_url("sendMessage"),
            json={"chatId": to, "message": text},
            timeout=15
        )
        print(f"SENT to {to}: {r.status_code}", flush=True)
        return r.ok
    except Exception as e:
        print("SEND FAIL:", e, flush=True)
        return False

def alert_owner(msg):
    return send(OWNER_CHAT_ID, msg)

def is_admin(chat_id):
    phone = chat_id.replace("@c.us", "")
    return phone in ADMIN_PHONES

def mark_read(chat_id, msg_id):
    try:
        requests.post(
            green_url("readChat"),
            json={"chatId": chat_id, "idMessage": msg_id},
            timeout=5
        )
    except Exception:
        pass

# ============================================================
# PLANS - NG & US, WEEKLY & ANNUAL + VIP
# Annual = Pay 10 months, Get 12 months FREE
# ============================================================
PLANS = {
    "NG": {
        "STARTER": {"weekly": 4000, "annual": 40000, "features": "1 Shop, Bookings, Auto-Reply"},
        "PRO": {"weekly": 8000, "annual": 80000, "features": "2 Shops, Bookings, Reminders, Reports"},
        "PREMIUM": {"weekly": 13000, "annual": 130000, "features": "5 Shops, VIP Support, Broadcast, Analytics"},
        "VIP": {"weekly": 20000, "annual": 200000, "features": "Unlimited Shops, VIP Manager, All Features, Priority"},
        "setup": 10000,
        "setup_old": 20000,
        "currency": "₦"
    },
    "US": {
        "STARTER": {"weekly": 5, "annual": 50, "features": "1 Shop, Bookings, Auto-Reply"},
        "PRO": {"weekly": 8, "annual": 80, "features": "2 Shops, Bookings, Reminders, Reports"},
        "PREMIUM": {"weekly": 12, "annual": 120, "features": "5 Shops, VIP Support, Broadcast, Analytics"},
        "VIP": {"weekly": 20, "annual": 200, "features": "Unlimited Shops, VIP Manager, All Features, Priority"},
        "setup": 25,
        "setup_old": 50,
        "currency": "$"
    }
}

UPGRADE_COST = {
    "NG": {
        ("STARTER", "PRO"): 4000,
        ("STARTER", "PREMIUM"): 9000,
        ("STARTER", "VIP"): 16000,
        ("PRO", "PREMIUM"): 5000,
        ("PRO", "VIP"): 12000,
        ("PREMIUM", "VIP"): 7000
    },
    "US": {
        ("STARTER", "PRO"): 3,
        ("STARTER", "PREMIUM"): 7,
        ("STARTER", "VIP"): 15,
        ("PRO", "PREMIUM"): 4,
        ("PRO", "VIP"): 12,
        ("PREMIUM", "VIP"): 8
    }
}

PLAN_ORDER = ["STARTER", "PRO", "PREMIUM", "VIP"]

# ============================================================
# SHOP DEFAULTS
# ============================================================
SHOP_SERVICES = {
    "salon": ["Braids", "Wigs", "Weave", "Haircut", "Dye", "Treatment", "Nails", "Makeup"],
    "barber": ["Haircut", "Beard Trim", "Shave", "Fade", "Dye"],
    "nails": ["Manicure", "Pedicure", "Acrylic", "Gel", "Design"],
    "spa": ["Massage", "Facial", "Body Scrub", "Sauna"],
    "restaurant": ["Breakfast", "Lunch", "Dinner", "Takeaway", "Delivery"],
    "boutique": ["Dresses", "Shoes", "Bags", "Accessories"],
    "bakery": ["Bread", "Cake", "Cupcakes", "Pastries"],
    "cafe": ["Coffee", "Tea", "Sandwich", "Pastry"],
    "gym": ["Day Pass", "Monthly", "Personal Training"],
    "pharmacy": ["Drugs", "Consultation", "Delivery"],
    "laundry": ["Wash & Fold", "Dry Clean", "Ironing"],
    "photography": ["Portrait", "Wedding", "Event", "Studio"],
    "makeup": ["Soft Glam", "Full Glam", "Bridal", "Tutorial"]
}

SHOP_HOURS = "Mon - Sat: 9am - 8pm | Sun: 12pm - 6pm"
SHOP_ADDRESS = "Glow Beauty Salon - Ask us for directions! 📍"
SHOP_MENU_TEXT = (
    "💅 OUR SERVICES & PRICES\n\n"
    "Braids - From ₦8,000 / $15\n"
    "Wigs - From ₦15,000 / $25\n"
    "Nails - From ₦5,000 / $10\n"
    "Makeup - From ₦10,000 / $20\n"
    "Haircut - From ₦3,000 / $8\n\n"
    "Type BOOK to book now! 🔥"
)

# ============================================================
# LANGUAGE DETECTION
# ============================================================
def detect_lang(text):
    t = text.lower()
    if any(w in t for w in ["how far", "wetin", "abeg", "wahala", "dey ", "na wa"]):
        return "Pidgin"
    if any(w in t for w in ["hola", "gracias", "quiero", "como", "precio"]):
        return "Spanish"
    if any(w in t for w in ["bonjour", "merci", "je veux", "prix"]):
        return "French"
    if any(w in t for w in ["bawo", "e nle", "mo fe", "e se"]):
        return "Yoruba"
    if any(w in t for w in ["ndewo", "kedu", "daalu", "biko"]):
        return "Igbo"
    if any(w in t for w in ["sannu", "na gode", "ina kwana", "don allah"]):
        return "Hausa"
    if any(w in t for w in ["salam", "shukran", "as-salam"]):
        return "Arabic"
    if any(w in t for w in ["ni hao", "xie xie", "qing"]):
        return "Chinese"
    if any(w in t for w in ["olá", "obrigado", "quero"]):
        return "Portuguese"
    return "English"

def get_greeting(lang):
    greetings = {
        "Pidgin": "How far! 😍",
        "Spanish": "¡Hola! 😍",
        "French": "Bonjour! 😍",
        "Yoruba": "Bawo! 😍",
        "Igbo": "Ndewo! 😍",
        "Hausa": "Sannu! 😍",
        "Arabic": "Salam! 😍",
        "Chinese": "Ni Hao! 😍",
        "Portuguese": "Olá! 😍",
        "English": "Heyy! 😍"
    }
    return greetings.get(lang, "Heyy! 😍")

# ============================================================
# HUMAN REPLIES - NO OPENAI, 100% FREE
# ============================================================
def human_reply(user_text, lang, shop_name):
    t = user_text.lower()

    if any(w in t for w in ["price", "cost", "how much", "fee", "charge", "owo", "cuanto", "precio", "prix"]):
        if lang == "Pidgin":
            return "No wahala! Price dey depend on wetin you want. 😊 Which service you wan do? Braids, Wigs, Nails? Tell me make I tell you price."
        if lang == "Spanish":
            return "¡Claro! 😊 ¿Qué servicio quieres? ¿Trencitas, peluca, uñas? Dime y te doy el precio."
        if lang == "French":
            return "Bien sûr! 😊 Quel service tu veux? Tresses, perruque, ongles? Dis-moi et je te donne le prix."
        return "Ooh good question! 😊 Which service do you want? Braids, Wigs, Nails? Tell me and I'll give you the price!"

    if any(w in t for w in ["open", "close", "hours", "when", "abierto", "ouvert"]):
        return f"Yes we're open! 😍 {SHOP_HOURS} Want me to book you? Just type BOOK!"

    if any(w in t for w in ["where", "location", "address", "donde", "ou es", "where are you"]):
        return f"We're at {SHOP_ADDRESS} 😍 Want to book? Type BOOK!"

    if any(w in t for w in ["thank", "thanks", "gracias", "merci", "daalu", "e se", "na gode", "obrigado"]):
        return "You're so welcome, love! 🥰 Anything else for you?"

    if any(w in t for w in ["bye", "goodbye", "adios", "au revoir", "later", "see you"]):
        return "Bye love! Take care! 😘 Come back soon!"

    if any(w in t for w in ["how are you", "how far", "how you dey", "como estas", "comment ca va"]):
        if lang == "Pidgin":
            return "I dey fine o! 😊 How you dey? Wetin I fit do for you today?"
        return "I'm doing great! 😍 How are you? What can I do for you today?"

    if any(w in t for w in ["love you", "you are nice", "you are good", "i like you"]):
        return "Aww thank you! You're the sweetest! 🥰 What can I do for you?"

    if any(w in t for w in ["help", "assist", "support", "ayuda", "aide"]):
        return "I'm here for you! 💛 Type:\nBOOK - Book appointment\nMENU - See services\nPRICE - Check prices\nHOURS - Opening hours\nLOCATION - Find us\nCANCEL - Cancel booking"

    if any(w in t for w in ["menu", "services", "service", "what do you do", "what you offer"]):
        return SHOP_MENU_TEXT

    if any(w in t for w in ["human", "real person", "agent", "talk to someone", "owner"]):
        return "Yes I'm here! I'm Dave, your real assistant! 😊 How can I help you, love? If you need the owner, type OWNER and I'll alert them."

    defaults = {
        "Pidgin": [
            "Got you! 😊 Wetin you wan do today? Book appointment or check price?",
            "Ooh okay! Tell me more, I dey listen. You wan book?",
            "No wahala! You wan book? Just type BOOK make I help you."
        ],
        "Spanish": [
            "¡Te entiendo! 😊 ¿Quieres reservar? Escribe BOOK y te ayudo.",
            "¡Ooh nice! ¿Qué servicio quieres? Dime y te ayudo.",
            "¡Got you! ¿Quieres ver precios o reservar?"
        ],
        "French": [
            "Je te comprends! 😊 Tu veux réserver? Écris BOOK et je t'aide.",
            "Ooh nice! Quel service tu veux?",
            "Got you! Tu veux voir les prix ou réserver?"
        ],
        "English": [
            "Got you! 😊 What can I do for you today? Want to book or check prices?",
            "Ooh nice! Tell me more, I'm listening. Do you want to book?",
            "I hear you! 💅 Want to book? Just type BOOK and I'll sort you out!",
            "Hmm okay! Are you looking to book an appointment or check a service?"
        ]
    }
    options = defaults.get(lang, defaults["English"])
    return random.choice(options)

# ============================================================
# HELPERS - BOOKINGS, PAYMENTS, STATS
# ============================================================
def format_booking(b):
    return (
        f"📅 {b.get('name', '')} | {b.get('service', '')}\n"
        f"{b.get('day', '')} at {b.get('time', '')} | {b.get('shop', '')}\n"
        f"Phone: {b.get('phone', '')} | Status: {b.get('status', 'CONFIRMED')}"
    )

def get_user_bookings(phone):
    return [b for b in data["bookings"] if b.get("phone") == phone and b.get("status") != "CANCELLED"]

def get_today_bookings():
    today = datetime.now().strftime("%A")
    return [b for b in data["bookings"] if b.get("status") != "CANCELLED"]

def calc_total(country, plan, billing):
    p = PLANS[country][plan]
    cur = PLANS[country]["currency"]
    setup = PLANS[country]["setup"]
    setup_old = PLANS[country]["setup_old"]
    price = p["annual"] if billing == "ANNUAL" else p["weekly"]
    total = setup + price
    return cur, setup, setup_old, price, total

def plans_text(country):
    cur = PLANS[country]["currency"]
    lines = [f"💎 PLANS - {country} ({cur})\n"]
    for plan in PLAN_ORDER:
        p = PLANS[country][plan]
        lines.append(
            f"{plan}:\n"
            f"  Weekly: {cur}{p['weekly']:,}/week\n"
            f"  Annual: {cur}{p['annual']:,} (Pay 10, Get 12 FREE!)\n"
            f"  Includes: {p['features']}\n"
        )
    lines.append(f"Setup: {cur}{PLANS[country]['setup']:,} (was {cur}{PLANS[country]['setup_old']:,}) - TODAY ONLY!")
    return "\n".join(lines)

# ============================================================
# ROUTES
# ============================================================
@app.route("/", methods=["GET"])
def home():
    return "Dave is LIVE! 👑 NO OpenAI - 100% FREE - All Features ON", 200

@app.route("/webhook", methods=["POST"])
def webhook():
    try:
        body = request.get_json(force=True, silent=True) or {}
        print("WEBHOOK:", json.dumps(body)[:1000], flush=True)
        return jsonify({"ok": True}), 200
    except Exception:
        return jsonify({"ok": True}), 200

@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "customers": len(data["customers"]),
        "bookings": len(data["bookings"]),
        "shops": len(data["shops"]),
        "payments": len(data["payments"]),
        "feedbacks": len(data["feedbacks"])
    }), 200

@app.route("/stats", methods=["GET"])
def stats_api():
    return jsonify({
        "customers": len(data["customers"]),
        "bookings": data["bookings"][-20:],
        "shops": data["shops"],
        "payments": data["payments"][-20:]
    }), 200

@app.route("/bookings", methods=["GET"])
def bookings_api():
    return jsonify(data["bookings"]), 200

# ============================================================
# MAIN MESSAGE HANDLER - EVERY FEATURE
# ============================================================
def handle_message(chat_id, text, msg_id):
    if not text:
        return

    mark_read(chat_id, msg_id)

    t = text.strip()
    up = t.upper()
    phone = chat_id.replace("@c.us", "")

    if phone in data["blocked"]:
        return

    is_new = phone not in data["customers"]
    lang = detect_lang(t)

    if is_new:
        data["customers"][phone] = {
            "lang": lang,
            "step": "start",
            "shop": "Glow Beauty Salon",
            "type": "salon",
            "name": "",
            "joined": datetime.now().isoformat(),
            "total_bookings": 0,
            "is_vip_customer": False
        }
        save()
        alert_owner(
            f"👋 NEW CUSTOMER!\n"
            f"Phone: {phone}\n"
            f"Shop: Glow Beauty Salon\n"
            f"Language: {lang}\n"
            f"Said: '{t}'"
        )

    cust = data["customers"][phone]
    cust["lang"] = lang
    step = cust.get("step", "start")
    shop = cust.get("shop", "Glow Beauty Salon")
    stype = cust.get("type", "salon")

    # ---------------- ADMIN COMMANDS ----------------
    if is_admin(chat_id):
        if up == "STATS":
            total_revenue = sum(p.get("amount", 0) for p in data["payments"])
            send(
                chat_id,
                f"📊 DAVE STATS\n\n"
                f"Customers: {len(data['customers'])}\n"
                f"Bookings: {len(data['bookings'])}\n"
                f"Shops: {len(data['shops'])}\n"
                f"Payments: {len(data['payments'])}\n"
                f"Revenue Logged: {total_revenue}\n"
                f"Feedbacks: {len(data['feedbacks'])}\n"
                f"Blocked: {len(data['blocked'])}"
            )
            return

        if up == "TODAY":
            todays = get_user_bookings(phone)
            all_b = [b for b in data["bookings"] if b.get("status") != "CANCELLED"]
            if not all_b:
                send(chat_id, "No bookings yet today! 😊")
            else:
                msg = "📅 ALL BOOKINGS:\n\n" + "\n\n".join([format_booking(b) for b in all_b[-10:]])
                send(chat_id, msg)
            return

        if up.startswith("BROADCAST "):
            msg_text = t[len("BROADCAST "):].strip()
            count = 0
            for c_phone in list(data["customers"].keys()):
                c_chat = f"{c_phone}@c.us"
                if send(c_chat, f"📢 From {shop}:\n\n{msg_text}"):
                    count += 1
                    time.sleep(1)
            send(chat_id, f"✅ Broadcast sent to {count} customers!")
            data["broadcasts"].append({"text": msg_text, "count": count, "at": datetime.now().isoformat()})
            save()
            return

        if up.startswith("BLOCK "):
            target = up.replace("BLOCK ", "").strip().replace("+", "").replace(" ", "")
            if target not in data["blocked"]:
                data["blocked"].append(target)
                save()
            send(chat_id, f"🚫 Blocked {target}")
            return

        if up.startswith("UNBLOCK "):
            target = up.replace("UNBLOCK ", "").strip().replace("+", "").replace(" ", "")
            if target in data["blocked"]:
                data["blocked"].remove(target)
                save()
            send(chat_id, f"✅ Unblocked {target}")
            return

        if up == "HELP ADMIN":
            send(
                chat_id,
                "👑 ADMIN COMMANDS:\n\n"
                "STATS - See stats\n"
                "TODAY - See bookings\n"
                "BROADCAST <msg> - Message all customers\n"
                "BLOCK <phone> - Block user\n"
                "UNBLOCK <phone> - Unblock user\n"
                "HELP ADMIN - This list"
            )
            return

    # ---------------- QUICK COMMANDS ----------------
    if up in ["MENU", "SERVICES", "PRICE", "PRICES"]:
        send(chat_id, SHOP_MENU_TEXT)
        return

    if up in ["HOURS", "OPEN", "TIMING"]:
        send(chat_id, f"🕐 OPENING HOURS\n\n{SHOP_HOURS}\n\nWant to book? Type BOOK!")
        return

    if up in ["LOCATION", "ADDRESS", "WHERE"]:
        send(chat_id, f"📍 LOCATION\n\n{SHOP_ADDRESS}\n\nType BOOK to book!")
        return

    if up in ["PLANS", "PRICING", "PLAN"]:
        send(chat_id, "Which country? Reply NG or US for plans.\n\nOr type PLANS NG / PLANS US")
        cust["step"] = "plans_country"
        save()
        return

    if step == "plans_country":
        country = "US" if "US" in up else "NG"
        cust["step"] = "start"
        save()
        send(chat_id, plans_text(country))
        return

    if up in ["MY BOOKINGS", "MY BOOKING", "BOOKINGS"]:
        my = get_user_bookings(phone)
        if not my:
            send(chat_id, "You have no bookings yet! 😊 Type BOOK to book one!")
        else:
            msg = "📅 YOUR BOOKINGS:\n\n" + "\n\n".join([format_booking(b) for b in my])
            send(chat_id, msg)
        return

    if up in ["CANCEL", "CANCEL BOOKING"]:
        my = get_user_bookings(phone)
        if not my:
            send(chat_id, "You have no booking to cancel! 😊")
            return
        last = my[-1]
        last["status"] = "CANCELLED"
        save()
        send(chat_id, f"❌ Cancelled! Your booking for {last.get('service')} on {last.get('day')} at {last.get('time')} is cancelled. Hope to see you soon! 💛")
        alert_owner(f"❌ CANCELLED BOOKING\n{last.get('name')} | {last.get('service')} | {last.get('day')} at {last.get('time')} | {phone}")
        return

    if up in ["RESCHEDULE", "CHANGE BOOKING"]:
        cust["step"] = "reschedule_day"
        save()
        send(chat_id, "No problem! Let's reschedule. 🔄 What new day works for you?")
        return

    if step == "reschedule_day":
        cust["temp_new_day"] = t
        cust["step"] = "reschedule_time"
        save()
        send(chat_id, "Got it! And what new time?")
        return

    if step == "reschedule_time":
        my = get_user_bookings(phone)
        if my:
            last = my[-1]
            old = f"{last.get('day')} at {last.get('time')}"
            last["day"] = cust.get("temp_new_day", last.get("day"))
            last["time"] = t
            last["status"] = "RESCHEDULED"
            save()
            send(chat_id, f"✅ Rescheduled! From {old} → To {last.get('day')} at {t}. See you then! 😍")
            alert_owner(f"🔄 RESCHEDULED\n{last.get('name')} | {last.get('service')} | {old} → {last.get('day')} at {t} | {phone}")
        else:
            send(chat_id, "You have no booking to reschedule! Type BOOK to book one.")
        cust["step"] = "start"
        save()
        return

    if up in ["FEEDBACK", "REVIEW", "RATE"]:
        cust["step"] = "feedback"
        save()
        send(chat_id, "We love feedback! 🥰 How was your experience? 1-5 stars? Tell us!")
        return

    if step == "feedback":
        data["feedbacks"].append({"phone": phone, "text": t, "at": datetime.now().isoformat()})
        cust["step"] = "start"
        save()
        send(chat_id, "Thank you so much for your feedback! 🥰 It means the world to us!")
        alert_owner(f"⭐ NEW FEEDBACK from {phone}:\n{t}")
        return

    if up in ["OWNER", "TALK TO OWNER", "HUMAN"]:
        send(chat_id, "Got you! I've alerted the owner! They'll reply soon! 💛 Meanwhile, how else can I help?")
        alert_owner(f"📞 OWNER REQUEST! Customer {phone} wants to talk to you! Last message: '{t}'")
        return

    if up in ["HELP", "COMMANDS", "OPTIONS"]:
        send(
            chat_id,
            "💛 WHAT CAN I DO?\n\n"
            "BOOK - Book appointment\n"
            "MY BOOKINGS - See your bookings\n"
            "CANCEL - Cancel booking\n"
            "RESCHEDULE - Change booking\n"
            "MENU - See services & prices\n"
            "HOURS - Opening hours\n"
            "LOCATION - Find us\n"
            "PLANS - Shop plans\n"
            "NEW SHOP - Create your shop\n"
            "UPGRADE - Upgrade plan\n"
            "FEEDBACK - Leave review\n"
            "OWNER - Talk to owner"
        )
        return

    # ---------------- NEW SHOP FLOW ----------------
    if up in ["NEW SHOP", "START SHOP", "CREATE SHOP"]:
        cust["step"] = "shop_name"
        save()
        send(chat_id, "Ooh nice! Let's set up your shop! 🔥 What's your shop name?")
        return

    if step == "shop_name":
        cust["temp_shop"] = t
        cust["step"] = "shop_type"
        save()
        send(
            chat_id,
            "Love that name! 😍 What type? Salon / Barber / Restaurant / Boutique / Nails / Spa / Bakery / Cafe / Gym / Pharmacy / Laundry / Photography / Makeup"
        )
        return

    if step == "shop_type":
        cust["temp_type"] = t.lower()
        cust["step"] = "shop_country"
        save()
        send(chat_id, "Got you! Where's your shop? Reply US or NG")
        return

    if step == "shop_country":
        country = "US" if "US" in up else "NG"
        cust["temp_country"] = country
        cust["step"] = "shop_services"
        save()
        send(chat_id, "Perfect! What services do you offer? (e.g. Braids, Wigs, Nails)")
        return

    if step == "shop_services":
        cust["temp_services"] = t
        cust["step"] = "shop_plan"
        save()
        send(
            chat_id,
            "Nice! Which plan do you want?\n"
            "⭐ Starter - Best to start\n"
            "🔥 Pro - Growing\n"
            "👑 Premium - Most Popular\n"
            "💎 VIP - Full VIP Treatment"
        )
        return

    if step == "shop_plan":
        if "VIP" in up:
            plan = "VIP"
        elif "PREMIUM" in up:
            plan = "PREMIUM"
        elif "PRO" in up:
            plan = "PRO"
        else:
            plan = "STARTER"
        cust["temp_plan"] = plan
        cust["step"] = "shop_billing"
        save()
        send(chat_id, "Almost done! Weekly or Annual? (Annual = Pay 10 months, Get 12 months FREE! 🎉)")
        return

    if step == "shop_billing":
        billing = "ANNUAL" if ("ANNUAL" in up or "YEAR" in up) else "WEEKLY"
        country = cust.get("temp_country", "NG")
        plan = cust.get("temp_plan", "STARTER")
        cur, setup, setup_old, price, total = calc_total(country, plan, billing)
        shop_name = cust.get("temp_shop", "My Shop")

        data["shops"][phone] = {
            "name": shop_name,
            "type": cust.get("temp_type", "salon"),
            "country": country,
            "plan": plan,
            "billing": billing,
            "price": price,
            "setup": setup,
            "total": total,
            "created_at": datetime.now().isoformat(),
            "status": "PENDING_PAYMENT"
        }
        cust["step"] = "start"
        cust["shop"] = shop_name
        cust["type"] = cust.get("temp_type", "salon")
        save()

        send(
            chat_id,
            f"✅ DONE {shop_name}! 🎉\n"
            f"Ooh I'm so excited for you!\n\n"
            f"Plan: {plan} ({billing})\n"
            f"Setup: {cur}{setup:,} (was {cur}{setup_old:,}) - TODAY ONLY!\n"
            f"Plan: {cur}{price:,}\n"
            f"TOTAL: {cur}{total:,}\n\n"
            f"Send payment now, then reply PAID and I'll activate you! 🔥"
        )
        alert_owner(
            f"🔔 NEW SHOP!\n"
            f"{shop_name} ({cust.get('temp_type')}) wants {plan} ({billing})\n"
            f"Setup {cur}{setup:,} + Plan {cur}{price:,} = TOTAL {cur}{total:,}\n"
            f"Owner: {phone}\n"
            f"Services: {cust.get('temp_services')}"
        )
        return

    # ---------------- UPGRADE ----------------
    if up in ["UPGRADE", "CHANGE PLAN"]:
        cust["step"] = "upgrade_to"
        save()
        send(chat_id, "Want to level up? 🔥 Which plan? Pro / Premium / VIP")
        return

    if step == "upgrade_to":
        if "VIP" in up:
            new_plan = "VIP"
        elif "PREMIUM" in up:
            new_plan = "PREMIUM"
        else:
            new_plan = "PRO"

        shop_info = data["shops"].get(phone, {"plan": "STARTER", "country": "NG", "name": "My Shop"})
        old = shop_info.get("plan", "STARTER")
        country = shop_info.get("country", "NG")
        cur = PLANS[country]["currency"]
        extra = UPGRADE_COST[country].get((old, new_plan), 0)

        shop_info["plan"] = new_plan
        data["shops"][phone] = shop_info
        cust["step"] = "start"
        save()

        send(
            chat_id,
            f"✅ UPGRADED! {old} -> {new_plan} 👑\n"
            f"Extra to pay: {cur}{extra:,}\n"
            f"Send payment and reply PAID! You're VIP now! 💎"
        )
        alert_owner(
            f"💰 PLAN UPGRADE!\n"
            f"{shop_info.get('name', 'Shop')} | {old} -> {new_plan} | Extra: {cur}{extra:,} | Owner: {phone}"
        )
        return

    # ---------------- PAID ----------------
    if up == "PAID" or up.startswith("PAID "):
        amount_text = t[4:].strip() if len(t) > 4 else "Not specified"
        data["payments"].append({
            "phone": phone,
            "amount_text": amount_text,
            "at": datetime.now().isoformat(),
            "shop": cust.get("shop", "Glow Beauty Salon")
        })
        if phone in data["shops"]:
            data["shops"][phone]["status"] = "ACTIVE"
        save()
        send(chat_id, "Payment received! 🎉 Thank you so much! Your shop is now ACTIVE! Let's gooo! 🔥")
        alert_owner(f"💰 PAID! Customer {phone} says they paid! Amount: {amount_text} | Check your account!")
        return

    # ---------------- BOOKING FLOW ----------------
    if up in ["BOOK", "BOOKING", "BOOK APPOINTMENT"]:
        cust["step"] = "book_name"
        save()
        send(chat_id, "Ooh let's get you booked! 💅 What's your name, love?")
        return

    if step == "book_name":
        cust["name"] = t
        cust["step"] = "book_service"
        save()
        services = SHOP_SERVICES.get(stype.lower(), SHOP_SERVICES["salon"])
        send(chat_id, f"Nice to meet you {t}! 😍 What service do you want?\n\n" + ", ".join(services))
        return

    if step == "book_service":
        cust["temp_service"] = t
        cust["step"] = "book_day"
        save()
        send(chat_id, "Ooh nice choice! 🔥 What day works for you? (e.g. Saturday, Tomorrow, Monday)")
        return

    if step == "book_day":
        cust["temp_day"] = t
        cust["step"] = "book_time"
        save()
        send(chat_id, "Perfect! And what time? (e.g. 2pm, 10am)")
        return

    if step == "book_time":
        booking = {
            "shop": shop,
            "name": cust.get("name", ""),
            "service": cust.get("temp_service", ""),
            "day": cust.get("temp_day", ""),
            "time": t,
            "phone": phone,
            "status": "CONFIRMED",
            "created_at": datetime.now().isoformat()
        }
        data["bookings"].append(booking)
        cust["total_bookings"] = cust.get("total_bookings", 0) + 1
        if cust.get("total_bookings", 0) >= 5:
            cust["is_vip_customer"] = True
        cust["step"] = "start"
        save()

        vip_note = "\n\n⭐ You're now a VIP Customer! Thank you for 5 bookings! 🎉" if cust.get("is_vip_customer") else ""
        send(
            chat_id,
            f"✅ DONE {cust.get('name')}! You're booked! 🎉\n"
            f"{booking['service']} on {booking['day']} at {t} at {shop}. "
            f"We can't wait to see you! 😍{vip_note}\n\n"
            f"Type MY BOOKINGS to see it, CANCEL to cancel, RESCHEDULE to change."
        )
        alert_owner(
            f"🔔 NEW BOOKING at {shop}!\n"
            f"{booking['name']} | {booking['service']} | {booking['day']} at {t} | Customer: {phone}"
        )
        return

    # ---------------- GREETING ----------------
    if up in ["HI", "HELLO", "HEY", "HOW FAR", "YO", "HELLO DAVE"]:
        greeting = get_greeting(lang)
        send(chat_id, f"{greeting} Welcome to {shop}! How are you doing today? What can I do for you? Type HELP to see all I can do! 😍")
        return

    # ---------------- HUMAN FALLBACK ----------------
    reply = human_reply(t, lang, shop)
    send(chat_id, reply)
    save()

# ============================================================
# POLLING + REMINDERS
# ============================================================
def poll():
    print(f"Dave polling started... Alerts to {OWNER_CHAT_ID}", flush=True)
    seen = set()

    while True:
        try:
            r = requests.get(green_url("receiveNotification"), timeout=20)
            if r.ok and r.text.strip() not in ["", "null"]:
                j = r.json()
                if j:
                    receipt_id = j.get("receiptId")
                    body = j.get("body", {})

                    try:
                        requests.delete(
                            green_url("deleteNotification") + f"/{receipt_id}",
                            timeout=5
                        )
                    except Exception:
                        pass

                    if body.get("typeWebhook") == "incomingMessageReceived":
                        msg_data = body.get("messageData", {})
                        sender = body.get("senderData", {})
                        chat_id = sender.get("chatId", "")
                        msg_id = body.get("idMessage", "")

                        if chat_id and chat_id != "status@broadcast" and msg_id not in seen:
                            seen.add(msg_id)
                            text = ""
                            if "textMessageData" in msg_data:
                                text = msg_data["textMessageData"].get("textMessage", "")
                            elif "extendedTextMessageData" in msg_data:
                                text = msg_data["extendedTextMessageData"].get("text", "")

                            if text:
                                handle_message(chat_id, text, msg_id)

        except Exception as e:
            print("Poll error:", e, flush=True)
            traceback.print_exc()

        time.sleep(3)

threading.Thread(target=poll, daemon=True).start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
