import os, json, re, logging
from flask import Flask, request, jsonify
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse

# --- LOGGING FOR RENDER ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dave")

app = Flask(__name__)

# --- ENV VARS (Render Environment) ---
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_NUMBER = os.environ.get("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886")
OWNER_NUMBER = os.environ.get("OWNER_NUMBER", "")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")

# Twilio Client - safe even if keys missing
twilio_client = None
if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN:
    try:
        twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        logger.info("Twilio client ready")
    except Exception as e:
        logger.error(f"Twilio init error: {e}")

# --- OPENAI AI BRAIN ---
openai_client = None
if OPENAI_API_KEY:
    try:
        from openai import OpenAI
        openai_client = OpenAI(api_key=OPENAI_API_KEY)
        logger.info("OpenAI ready")
    except Exception as e:
        logger.error(f"OpenAI init error: {e}")

SHOPS_FILE = "shops.json"
DEFAULT_SHOPS = {
    "NG1": {"name": "Dave's Barbershop - Lekki, NG", "city": "Lekki", "country": "NG", "hours": "9am - 9pm, Mon-Sun", "cut_price": "₦12,000", "address": "Lekki Phase 1, Lagos", "phone": "", "services": "Cut, Beard Trim, Dye, Wash", "owner": ""},
    "NG2": {"name": "Dave's Barbershop - Ikeja, NG", "city": "Ikeja", "country": "NG", "hours": "9am - 9pm, Mon-Sun", "cut_price": "₦12,000", "address": "Ikeja, Lagos", "phone": "", "services": "Cut, Beard Trim, Dye", "owner": ""},
}

def load_shops():
    if os.path.exists(SHOPS_FILE):
        try:
            with open(SHOPS_FILE, encoding="utf-8") as f:
                d = json.load(f)
                if d: return d
        except Exception as e:
            logger.error(f"load shops error: {e}")
    save_shops(DEFAULT_SHOPS)
    return DEFAULT_SHOPS.copy()

def save_shops(shops):
    try:
        with open(SHOPS_FILE, "w", encoding="utf-8") as f:
            json.dump(shops, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"save shops error: {e}")

SHOPS = load_shops()

PLANS = {
    "1": {"name": "Weekly", "ng": "₦18,000 / week", "us": "$30 / week", "ng_num": 18000, "us_num": 30, "ng_setup": 5000, "us_setup": 10, "desc": "1 cut per week"},
    "2": {"name": "Monthly", "ng": "₦55,000 / month", "us": "$100 / month", "ng_num": 55000, "us_num": 100, "ng_setup": 5000, "us_setup": 10, "desc": "Unlimited cuts + beard trim"},
    "3": {"name": "Annual", "ng": "₦550,000 / year", "us": "$1000 / year", "ng_num": 550000, "us_num": 1000, "ng_setup": 10000, "us_setup": 25, "desc": "Unlimited all year + VIP line"},
    "4": {"name": "VIP", "ng": "₦150,000 / month", "us": "$250 / month", "ng_num": 150000, "us_num": 250, "ng_setup": 20000, "us_setup": 50, "desc": "Private barber, home service"},
    "5": {"name": "One-time cut", "ng": "₦12,000", "us": "$25", "ng_num": 12000, "us_num": 25, "ng_setup": 0, "us_setup": 0, "desc": "Just one fresh cut"},
}

sessions = {}
bookings = []
pending = {}
pending_upgrades = {}
last_pending_for_owner = {"type": None, "key": None}

def send_whatsapp_message(to_number, text):
    if not to_number: return None
    if not to_number.startswith("whatsapp:"):
        to_number = f"whatsapp:{to_number}"
    from_number = TWILIO_WHATSAPP_NUMBER
    if not from_number.startswith("whatsapp:"):
        from_number = f"whatsapp:{from_number}"
    try:
        if twilio_client:
            msg = twilio_client.messages.create(from_=from_number, to=to_number, body=text)
            logger.info(f"Sent to {to_number}: {text[:80]}")
            return msg.sid
        else:
            logger.error("Twilio client not ready - check env vars")
    except Exception as e:
        logger.error(f"Send error to {to_number}: {e}")
    return None

def fmt_money(country, amount):
    return f"₦{amount:,}" if country == "NG" else f"${amount:,}"

def get_shop_detail_text(s):
    return f"📍 {s['name']}\n\n🕐 Hours: {s['hours']}\n💈 Cut Price: {s['cut_price']}\n📌 Address: {s['address']}\n📞 Phone: {s['phone'] or 'Ask Dave'}\n✂️ Services: {s['services']}"

def get_shops_by_country(c):
    return {k: v for k, v in SHOPS.items() if v["country"] == c}

def get_shop_list_text(c):
    shops = get_shops_by_country(c)
    label = "America" if c == "US" else "Nigeria"
    t = f"Which shop for {label}? Send number:\n\n"
    for i, (k, s) in enumerate(shops.items(), 1):
        t += f"{i}. {s['name']} - {s['cut_price']} - {s['hours']}\n"
    return t

def get_plan_list_text(country):
    is_us = country == "US"
    t = "Which plan you want? Send number:\n\n"
    for k, p in PLANS.items():
        price = p["us"] if is_us else p["ng"]
        setup = p["us_setup"] if is_us else p["ng_setup"]
        total = (p["us_num"] + p["us_setup"]) if is_us else (p["ng_num"] + p["ng_setup"])
        setup_txt = f" + {fmt_money(country, setup)} setup (one-time) = First pay {fmt_money(country, total)}" if setup else " (No setup fee)"
        t += f"{k}. {p['name']} - {price}{setup_txt}\n   {p['desc']}\n\n"
    return t

def get_price_text():
    return ("NG Prices:\nWeekly ₦18,000 + ₦5,000 setup = ₦23,000 first\nMonthly ₦55,000 + ₦5,000 setup = ₦60,000 first\nAnnual ₦550,000 + ₦10,000 setup = ₦560,000 first\nVIP ₦150,000 + ₦20,000 setup = ₦170,000 first\nOne-time ₦12,000 (no setup)\n\n"
            "US Prices:\nWeekly $30 + $10 = $40 first\nMonthly $100 + $10 = $110 first\nAnnual $1000 + $25 = $1025 first\nVIP $250 + $50 = $300 first\nOne-time $25\n\nType 'hi' to book.")

def reset_session(cid, step):
    sessions[cid] = {"step": step, "country": "", "shop_id": "", "shop": "", "plan": "", "plan_key": "", "name": "", "date": "", "time": ""}

def find_shop(country, text):
    shops = get_shops_by_country(country)
    keys = list(shops.keys())
    if text.isdigit():
        idx = int(text) - 1
        if 0 <= idx < len(keys):
            return keys[idx], shops[keys[idx]]
    for k, s in shops.items():
        if s["city"].lower() in text or text in s["name"].lower():
            return k, s
    return None, None

def find_plan(text):
    if text in PLANS: return text, PLANS[text]
    if "weekly" in text or "week" in text: return "1", PLANS["1"]
    if "monthly" in text or "month" in text: return "2", PLANS["2"]
    if "annual" in text or "year" in text: return "3", PLANS["3"]
    if "vip" in text: return "4", PLANS["4"]
    if "one" in text or "single" in text or "one-time" in text: return "5", PLANS["5"]
    return None, None

def is_shop_owner(chat_id):
    clean = chat_id.replace("whatsapp:", "").replace("+", "")
    for k, s in SHOPS.items():
        if s.get("owner", "").replace("+", "") == clean and clean != "":
            return k, s
    return None, None

def notify_owner_and_shop_owner(shop_id, text):
    if OWNER_NUMBER:
        send_whatsapp_message(OWNER_NUMBER, text)
    shop = SHOPS.get(shop_id)
    if shop and shop.get("owner"):
        if shop["owner"].replace("+", "") != OWNER_NUMBER.replace("+", ""):
            send_whatsapp_message(shop["owner"], text)

def ask_ai(user_text, shop_info, is_shop_owner_flag=False, is_main_owner=False):
    if not openai_client: return None
    role = ("You are Dave, friendly human-like manager of Dave's Barbershop. Talk like a real human, short, warm, natural. "
            "Use slang if user uses slang. ALWAYS reply in the SAME language the user used - Yoruba, Igbo, Hausa, French, Spanish, Pidgin, English, any language. "
            "Never invent prices/hours - use this info: " + shop_info)
    if is_main_owner:
        role += " You are talking to the MAIN BOSS Dave. Be loyal, concise, help him manage shops, approvals, money."
    elif is_shop_owner_flag:
        role += " You are talking to a SHOP OWNER. Help them grow their shop. If they ask to change price/hours/address/services, say you sent it to Dave for approval."
    else:
        role += " You are talking to a CUSTOMER. Help them book, explain plans, setup fee, prices. Be persuasive but not pushy. Always try to bring them back to booking."
    try:
        res = openai_client.chat.completions.create(model="gpt-4o-mini", messages=[{"role": "system", "content": role}, {"role": "user", "content": user_text}], max_tokens=300, temperature=0.75)
        return res.choices[0].message.content
    except Exception as e:
        logger.error(f"AI error: {e}")
        return None

def extract_number(text):
    m = re.findall(r'\d[\d,]*', text)
    return m[0].replace(",", "") if m else None

def handle_message(chat_id, incoming_text):
    lower = incoming_text.lower().strip()
    if chat_id not in sessions:
        reset_session(chat_id, "start")
    session = sessions[chat_id]
    step = session["step"]
    clean_chat = chat_id.replace("whatsapp:", "").replace("+", "")
    is_main_owner = clean_chat == OWNER_NUMBER.replace("+", "") and OWNER_NUMBER != ""
    owner_sid, owner_shop = is_shop_owner(chat_id)

    # === MAIN OWNER: YES / NO APPROVAL ===
    if is_main_owner and lower in ["yes", "yeah", "approve", "ok approve", "confirm", "yes approve"]:
        if last_pending_for_owner["type"] == "upgrade":
            key = last_pending_for_owner["key"]
            if key in pending_upgrades:
                u = pending_upgrades.pop(key)
                send_whatsapp_message(u["customer_number"], f"Approved ✅ Your upgrade to {u['new_plan']} don approve. Total first pay: {u['total_txt']}. Dave go confirm your payment.")
                send_whatsapp_message(chat_id, f"Done ✅ Upgrade approved for {key}")
                shop = SHOPS.get(u["shop_id"])
                if shop and shop.get("owner"):
                    send_whatsapp_message(shop["owner"], f"Upgrade approved for {key} to {u['new_plan']}")
                last_pending_for_owner = {"type": None, "key": None}
                return
        if last_pending_for_owner["type"] == "shop":
            sid = last_pending_for_owner["key"]
            if sid in pending:
                p = pending.pop(sid)
                if p["field"] == "DELETE":
                    name = SHOPS[sid]["name"]
                    del SHOPS[sid]; save_shops(SHOPS)
                    send_whatsapp_message(chat_id, f"Done ✅ {name} deleted.")
                    send_whatsapp_message(p["requester"], "Approved ✅ Your shop delete request don approve.")
                else:
                    SHOPS[sid][p["field"]] = p["value"]; save_shops(SHOPS)
                    send_whatsapp_message(chat_id, f"Done ✅ {SHOPS[sid]['name']} {p['field']} changed to {p['value']}")
                    send_whatsapp_message(p["requester"], f"Approved ✅ Your request don approve: {p['field']} = {p['value']}")
                last_pending_for_owner = {"type": None, "key": None}
                return
        send_whatsapp_message(chat_id, "Nothing to approve right now. Type 'pending' to see waiting requests.")
        return

    if is_main_owner and lower in ["no", "reject", "nope", "don't approve", "dont approve"]:
        if last_pending_for_owner["type"] == "upgrade":
            key = last_pending_for_owner["key"]
            if key in pending_upgrades:
                u = pending_upgrades.pop(key)
                send_whatsapp_message(u["customer_number"], f"Sorry, your upgrade to {u['new_plan']} no approve yet. Talk to Dave.")
                send_whatsapp_message(chat_id, "Rejected ❌")
                last_pending_for_owner = {"type": None, "key": None}
                return
        if last_pending_for_owner["type"] == "shop":
            sid = last_pending_for_owner["key"]
            if sid in pending:
                p = pending.pop(sid)
                send_whatsapp_message(chat_id, "Rejected ❌ Change no happen.")
                send_whatsapp_message(p["requester"], f"Rejected ❌ Your request ({p['field']} = {p['value']}) no approve.")
                last_pending_for_owner = {"type": None, "key": None}
                return
        send_whatsapp_message(chat_id, "Nothing to reject.")
        return

    if is_main_owner and lower == "pending":
        txt = "Pending Approvals:\n\n"
        if not pending and not pending_upgrades: txt += "Nothing pending."
        for sid, p in pending.items():
            txt += f"Shop {SHOPS[sid]['name']}: {p['field']} -> {p['value']}\n"
        for name, u in pending_upgrades.items():
            txt += f"Upgrade {name}: {u['old_plan']} -> {u['new_plan']}\n"
        txt += "\nReply 'yes' to approve last one, 'no' to reject."
        send_whatsapp_message(chat_id, txt); return

    if is_main_owner and lower.startswith("add shop"):
        try:
            rest = incoming_text[len("add shop"):].strip()
            parts = [p.strip() for p in rest.split("|")]
            first = parts[0].split()
            country = first[0].upper(); city = " ".join(first[1:])
            hours = parts[1] if len(parts) > 1 else "9am - 9pm"
            cut = parts[2] if len(parts) > 2 else ("$25" if country == "US" else "₦12,000")
            address = parts[3] if len(parts) > 3 else city
            phone = parts[4] if len(parts) > 4 else ""
            services = parts[5] if len(parts) > 5 else "Cut, Beard Trim"
            owner_num = parts[6] if len(parts) > 6 else ""
            new_id = f"{country}{len(get_shops_by_country(country)) + 1}"
            while new_id in SHOPS: new_id = f"{country}{int(new_id[2:]) + 1}"
            SHOPS[new_id] = {"name": f"Dave's Barbershop - {city}, {country}", "city": city, "country": country, "hours": hours, "cut_price": cut, "address": address, "phone": phone, "services": services, "owner": owner_num}
            save_shops(SHOPS)
            send_whatsapp_message(chat_id, f"Saved ✅\n\n{get_shop_detail_text(SHOPS[new_id])}\nShop Owner: {owner_num or 'None'}")
            return
        except Exception as e:
            logger.error(f"add shop error: {e}")
            send_whatsapp_message(chat_id, "Use: add shop NG Port Harcourt | 9am-9pm | 12000 | Address | Phone | Services | OwnerNumber")
            return

    if is_main_owner and lower in ["shops", "show shops", "list shops"]:
        txt = "All Shops:\n\n"
        for k, s in SHOPS.items():
            txt += f"{s['name']}\n Hours: {s['hours']} | Cut: {s['cut_price']} | Owner: {s.get('owner','')}\n\n"
        send_whatsapp_message(chat_id, txt + "To see pending: type 'pending'"); return

    if is_main_owner and lower in ["bookings", "show bookings"]:
        if not bookings:
            send_whatsapp_message(chat_id, "No bookings yet boss.")
        else:
            r = "All Bookings:\n\n"
            for i, b in enumerate(bookings, 1):
                r += f"{i}. {b['name']} — {b['shop']} — {b['plan']} — {b['date']} {b['time']} — {b['customer_number']}\n\n"
            send_whatsapp_message(chat_id, r)
        return

    # === SHOP OWNER: NATURAL CHANGE ===
    if owner_sid and not is_main_owner:
        field = None; value = None
        if any(w in lower for w in ["price", "cut price", "charge", "cost"]):
            num = extract_number(incoming_text)
            if num:
                field = "cut_price"; value = f"₦{int(num):,}" if SHOPS[owner_sid]["country"] == "NG" else f"${num}"
        elif any(w in lower for w in ["hour", "open", "close", "working time"]):
            field = "hours"; value = incoming_text
        elif any(w in lower for w in ["address", "location", "moved", "new shop"]):
            field = "address"; value = incoming_text
        elif any(w in lower for w in ["service", "services", "add", "offer"]):
            field = "services"; value = incoming_text
        elif any(w in lower for w in ["phone", "number", "contact"]):
            num = extract_number(incoming_text)
            field = "phone"; value = num or incoming_text
        elif "delete" in lower or "close my shop" in lower or "remove my shop" in lower:
            field = "DELETE"; value = "DELETE"
        if field:
            if not any(w in lower for w in ["what is", "what's", "how much is my", "show my", "my price?", "my hours?"]):
                pending[owner_sid] = {"field": field, "value": value, "requester": chat_id, "shop_name": owner_shop["name"]}
                last_pending_for_owner["type"] = "shop"; last_pending_for_owner["key"] = owner_sid
                send_whatsapp_message(chat_id, f"Got it 👌 I don send am to Dave for approval.\nYou wan change {field} to {value}.\nDave go approve am, I go tell you.")
                send_whatsapp_message(OWNER_NUMBER, f"⚠️ APPROVAL NEEDED\n\nShop: {owner_shop['name']}\nOwner: {chat_id}\nWants to: Change {field} to {value}\n\nReply 'yes' to approve, 'no' to reject.")
                return

    # === CUSTOMER: NATURAL UPGRADE ===
    if any(w in lower for w in ["upgrade", "change my plan", "make my plan", "switch my plan", "move me to"]):
        key, plan = find_plan(lower)
        if key:
            country = session.get("country") or "NG"
            is_us = (country == "US")
            setup = plan["us_setup"] if is_us else plan["ng_setup"]
            total = (plan["us_num"] + plan["us_setup"]) if is_us else (plan["ng_num"] + plan["ng_setup"])
            total_txt = fmt_money(country, total)
            if not session.get("shop_id"):
                send_whatsapp_message(chat_id, "Which shop you dey? Type shop name like Lekki, then type upgrade again."); return
            cust_name = session.get("name") or "Customer"
            pending_upgrades[cust_name.lower()] = {"customer_number": chat_id, "shop_id": session["shop_id"], "shop": session["shop"], "old_plan": session.get("plan", "Unknown"), "new_plan": f"{plan['name']} - {plan['us'] if is_us else plan['ng']}", "total_txt": total_txt}
            last_pending_for_owner["type"] = "upgrade"; last_pending_for_owner["key"] = cust_name.lower()
            send_whatsapp_message(chat_id, f"Noted 👌 Upgrade to {plan['name']} don go to Dave for approval.\nTotal first pay: {total_txt} (includes setup fee). Dave go confirm.")
            notify_owner_and_shop_owner(session["shop_id"], f"⚠️ UPGRADE REQUEST - NEED APPROVAL\n\nCustomer: {cust_name}\nPhone: {chat_id}\nShop: {session['shop']}\nFrom: {session.get('plan','Unknown')}\nTo: {plan['name']} - {total_txt}\n\nDave, reply 'yes' to approve, 'no' to reject.")
            return
        else:
            send_whatsapp_message(chat_id, "Which plan you wan upgrade to? Type: upgrade my plan to VIP / upgrade to Monthly"); return

    # === GREETINGS ===
    if lower in ["hi", "hello", "hey", "yo", "good morning", "good afternoon", "good evening", "wassup", "sup", "hola", "bonjour", "sannu", "ndewo", "ẹ n lẹ"]:
        reset_session(chat_id, "country")
        send_whatsapp_message(chat_id, "Heyy! Welcome to Dave's 👌\n\nWhere you dey? 🌍\n\nType:\nUS - America\nNG - Nigeria\n\nOr type shop name like 'Lekki' to see that shop info.\nType 'upgrade my plan to VIP' if you wan upgrade.")
        return
    if lower in ["cancel", "restart", "start over"]:
        reset_session(chat_id, "country"); send_whatsapp_message(chat_id, "No wahala, start again.\nWhere you dey? Type NG or US"); return
    if any(w in lower for w in ["price", "cost", "how much", "plan", "vip", "monthly", "weekly", "annual", "subscription"]):
        send_whatsapp_message(chat_id, get_price_text()); return

    # === STEP: COUNTRY ===
    if step in ["start", "country"]:
        if lower in ["us", "usa", "america"]:
            session["country"] = "US"; session["step"] = "shop"
            send_whatsapp_message(chat_id, "America! Bet 🇺🇸\n\n" + get_shop_list_text("US")); return
        elif lower in ["ng", "nigeria", "naija"]:
            session["country"] = "NG"; session["step"] = "shop"
            send_whatsapp_message(chat_id, "Naija! No wahala 🇳🇬\n\n" + get_shop_list_text("NG")); return
        else:
            for k, s in SHOPS.items():
                if s["city"].lower() in lower:
                    session["country"] = s["country"]; session["shop_id"] = k; session["shop"] = s["name"]; session["step"] = "plan"
                    send_whatsapp_message(chat_id, get_shop_detail_text(s) + "\n\n" + get_plan_list_text(s["country"])); return

    if step == "shop":
        sid, shop = find_shop(session["country"], lower)
        if shop:
            session["shop_id"] = sid; session["shop"] = shop["name"]; session["step"] = "plan"
            send_whatsapp_message(chat_id, get_shop_detail_text(shop) + "\n\n" + get_plan_list_text(session["country"])); return
        if "?" not in lower and not any(w in lower for w in ["how", "what", "when", "where", "why", "do you", "can you"]):
            send_whatsapp_message(chat_id, "Hmm, I no catch that one.\n\n" + get_shop_list_text(session["country"])); return

    if step == "plan":
        key, plan = find_plan(lower)
        if plan:
            is_us = session["country"] == "US"; price = plan["us"] if is_us else plan["ng"]
            setup = plan["us_setup"] if is_us else plan["ng_setup"]; total = (plan["us_num"] + plan["us_setup"]) if is_us else (plan["ng_num"] + plan["ng_setup"])
            session["plan"] = f"{plan['name']} - {price}"; session["plan_key"] = key; session["step"] = "name"
            setup_txt = f" + {fmt_money(session['country'], setup)} setup = First pay {fmt_money(session['country'], total)}" if setup else " (No setup)"
            send_whatsapp_message(chat_id, f"Nice! {session['shop']} — {plan['name']} - {price}{setup_txt}\n\nWetin be your name?"); return
        if "?" not in lower and not any(w in lower for w in ["how", "what", "when", "where", "why", "do you"]):
            send_whatsapp_message(chat_id, "Pick plan number abeg:\n\n" + get_plan_list_text(session["country"])); return

    if step == "name":
        if "?" not in incoming_text and not lower.startswith("what") and not lower.startswith("how"):
            session["name"] = incoming_text; session["step"] = "date"
            send_whatsapp_message(chat_id, f"Nice to meet you {incoming_text}!\n\nWhen you wan come? E.g. Tomorrow or Saturday"); return
    if step == "date":
        if "?" not in incoming_text:
            session["date"] = incoming_text; session["step"] = "time"
            send_whatsapp_message(chat_id, "Got it.\n\nWhat time you dey come? E.g. 2pm"); return
    if step == "time":
        if "?" not in incoming_text:
            session["time"] = incoming_text; session["step"] = "done"
            shop = SHOPS.get(session["shop_id"], {})
            plan = PLANS.get(session.get("plan_key", "5"), PLANS["5"])
            is_us = session["country"] == "US"; setup = plan["us_setup"] if is_us else plan["ng_setup"]; total = (plan["us_num"] + plan["us_setup"]) if is_us else (plan["ng_num"] + plan["ng_setup"])
            bookings.append({"chat_id": chat_id, "customer_number": chat_id, "country": session["country"], "shop": session["shop"], "plan": session["plan"], "name": session["name"], "date": session["date"], "time": session["time"]})
            send_whatsapp_message(chat_id, f"Perfect {session['name']} 👌\n\nShop: {session['shop']}\nPlan: {session['plan']}\nSetup Fee: {fmt_money(session['country'], setup)} (one-time)\nTotal First Pay: {fmt_money(session['country'], total)}\nDay: {session['date']}\nTime: {session['time']}\nHours: {shop.get('hours','')}\nAddress: {shop.get('address','')}\n\nCome 10 mins early.")
            notify_owner_and_shop_owner(session["shop_id"], f"🔥 NEW BOOKING FOR YOUR SHOP\n\nName: {session['name']}\nPhone: {chat_id}\nShop: {session['shop']}\nPlan: {session['plan']}\nSetup Fee: {fmt_money(session['country'], setup)}\nTotal First Pay: {fmt_money(session['country'], total)}\nDate: {session['date']} Time: {session['time']}")
            return

    # === AI FALLBACK ===
    shop_info = ""
    if session.get("shop_id") and session["shop_id"] in SHOPS:
        s = SHOPS[session["shop_id"]]
        shop_info = f"Shop: {s['name']}, Hours: {s['hours']}, Cut: {s['cut_price']}, Address: {s['address']}, Services: {s['services']}"
    else:
        shop_info = "Shops: Lekki, Ikeja etc. NG Weekly 18000+5000 setup=23000 first, Monthly 55000+5000=60000 first, Annual 550000+10000=560000 first, VIP 150000+20000=170000 first, One-time 12000 no setup. US Weekly $30+$10=40, Monthly $100+$10=110, Annual $1000+$25=1025, VIP $250+$50=300, One-time $25"
    ai_reply = ask_ai(incoming_text, shop_info, is_shop_owner_flag=(owner_sid is not None), is_main_owner=is_main_owner)
    if ai_reply:
        send_whatsapp_message(chat_id, ai_reply)
    else:
        send_whatsapp_message(chat_id, "Sorry my guy, I no catch that. Type 'hi' make we start again.")

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "ok", "message": "Dave is online! Smart version", "shops": len(SHOPS)}), 200

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "twilio": bool(twilio_client), "openai": bool(openai_client)}), 200

@app.route("/whatsapp", methods=["POST"])
def whatsapp_webhook():
    try:
        from_number = request.form.get("From", "")
        body = request.form.get("Body", "").strip()
        logger.info(f"Incoming {from_number}: {body}")
        if from_number and body:
            handle_message(from_number, body)
        resp = MessagingResponse()
        return str(resp), 200, {"Content-Type": "text/xml"}
    except Exception as e:
        logger.error(f"Webhook error: {e}", exc_info=True)
        return str(MessagingResponse()), 200, {"Content-Type": "text/xml"}

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
