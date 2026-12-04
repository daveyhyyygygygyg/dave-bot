import os
import random
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

# --- GREEN API ---
GREEN_API_ID_INSTANCE = os.environ.get("710722823153")
GREEN_API_TOKEN = os.environ.get("a7ea831f4ca2450ebfc3e5e2f2bf846f3146e58495c24a6da4")

# --- OWNER NUMBER FOR BOOKING ALERTS ---
# In Render, set OWNER_CHAT_ID = 2348012345678@c.us (your WhatsApp number + @c.us)
OWNER_CHAT_ID = os.environ.get("+19723884648")

# --- SHOPS: ALL OF THEM + IBADAN ---
SHOPS_NG = {
    "1": "Dave's Barbershop - Lekki, NG",
    "2": "Dave's Barbershop - Ikeja, NG",
    "3": "Dave's Barbershop - Abuja, NG",
    "4": "Dave's Barbershop - Ibadan, NG"
}

SHOPS_US = {
    "1": "Dave's Barbershop - Houston, US",
    "2": "Dave's Barbershop - Atlanta, US"
}

# --- PLANS: WEEKLY / MONTHLY / ANNUAL / VIP ---
PLANS = {
    "1": {"name": "Weekly", "ng": "₦15,000 / week", "us": "$30 / week", "desc": "1 cut per week, any style"},
    "2": {"name": "Monthly", "ng": "₦50,000 / month", "us": "$100 / month", "desc": "Unlimited cuts + beard trim"},
    "3": {"name": "Annual", "ng": "₦500,000 / year", "us": "$1000 / year", "desc": "Unlimited cuts all year + VIP line, you never wait"},
    "4": {"name": "VIP", "ng": "₦120,000 / month", "us": "$250 / month", "desc": "Private barber, home service, priority anytime"},
    "5": {"name": "One-time cut", "ng": "₦10,000", "us": "$25", "desc": "Just one fresh cut, no plan"}
}

sessions = {}
bookings = []

def send_whatsapp_message(chat_id, text):
    url = f"https://api.green-api.com/waInstance{GREEN_API_ID_INSTANCE}/sendMessage/{GREEN_API_TOKEN}"
    payload = {
        "chatId": chat_id,
        "message": text
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        print("Sent:", response.text)
        return response.json()
    except Exception as e:
        print("Send error:", e)
        return None

def get_country_text():
    return (
        "Where you dey? 🌍\n\n"
        "Type:\n"
        "US - if you dey America\n"
        "NG - if you dey Nigeria"
    )

def get_shop_list_text(country):
    shops = SHOPS_US if country == "US" else SHOPS_NG
    label = "America" if country == "US" else "Nigeria"
    text = f"Sharp! Which shop for {label}? Just send the number:\n\n"
    for key, name in shops.items():
        text += f"{key}. {name}\n"
    return text

def get_all_shops_text():
    text = "All Shops:\n\nNG:\n"
    for key, name in SHOPS_NG.items():
        text += f"{key}. {name}\n"
    text += "\nUS:\n"
    for key, name in SHOPS_US.items():
        text += f"{key}. {name}\n"
    return text

def get_plan_list_text(country):
    is_us = country == "US"
    text = "Sharp! Now which plan you want? Send number:\n\n"
    for key, plan in PLANS.items():
        price = plan["us"] if is_us else plan["ng"]
        text += f"{key}. {plan['name']} - {price}\n   {plan['desc']}\n\n"
    return text

def human_greeting():
    return random.choice([
        "Heyy! Welcome to Dave's 👌",
        "Yo yo! Dave's here, what's up?",
        "Hey boss! Welcome to Dave's, you don come right place.",
        "Wassup! Welcome to Dave's, make we give you fresh cut."
    ])

def human_ask_name(shop_name):
    return random.choice([
        f"Nice! {shop_name} — good choice, that shop na correct.\n\nAbeg, wetin be your name?",
        f"Omo {shop_name} na solid pick!\n\nWhat name make I call you?",
        f"Locked in — {shop_name}.\n\nWhat's your name my guy?"
    ])

def human_ask_date(name):
    return random.choice([
        f"Nice to meet you {name}!\n\nWhen you wan come? E.g. Tomorrow or Saturday",
        f"Okay {name}, I got you.\n\nWhich day you wan show? Like Tomorrow or Friday",
        f"Bet {name} 👊\n\nWhat day works for you?"
    ])

def human_ask_time():
    return random.choice([
        "Got it.\n\nWhat time you dey come? E.g. 2pm or 4:30pm",
        "Cool cool.\n\nWhat time make I hold for you? E.g. 2pm",
        "Noted.\n\nWhat time you prefer?"
    ])

def human_confirm(name, shop, plan, date, time):
    return random.choice([
        f"Perfect {name} 👌\n\nSo we get you for:\nShop: {shop}\nPlan: {plan}\nDay: {date}\nTime: {time}\n\nCome 10 mins early, we go make you fresh. If you wan change anything, just type 'cancel'.",
        f"Done deal {name} ✅\n\n{shop}\n{plan}\n{date} by {time}\n\nYou go love am. See you soon! Type 'cancel' if you wan change am.",
        f"Locked in my guy 🔥\n\n{name} — {shop} — {plan} — {date} — {time}\n\nNo stress, just show up. Type 'cancel' to start again."
    ])

def calc_reinvestment(amount):
    reinvest = amount * 0.90
    take = amount * 0.10
    return reinvest, take

def reset_session(chat_id, step):
    sessions[chat_id] = {
        "step": step,
        "country": "",
        "shop": "",
        "plan": "",
        "name": "",
        "date": "",
        "time": ""
    }

@app.route("/", methods=["GET"])
def home():
    return "Dave is online!", 200

@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json()
    print("Webhook received:", data)

    if not data or data.get("typeWebhook") != "incomingMessageReceived":
        return jsonify({"status": "ignored"}), 200

    message_data = data.get("messageData", {})
    sender_data = data.get("senderData", {})

    if message_data.get("typeMessage") != "textMessage":
        return jsonify({"status": "not text"}), 200

    chat_id = sender_data.get("chatId")
    incoming_text = message_data.get("textMessageData", {}).get("textMessage", "").strip()
    lower_text = incoming_text.lower()

    if not chat_id or not incoming_text:
        return jsonify({"status": "empty"}), 200

    if chat_id not in sessions:
        reset_session(chat_id, "start")

    session = sessions[chat_id]
    step = session["step"]
    is_owner = chat_id == OWNER_CHAT_ID

    # --- OWNER: ADD NEW SHOP - IT SAVES ---
    # Owner types: "add shop NG Port Harcourt" or "add shop US Dallas"
    if lower_text.startswith("add shop"):
        try:
            parts = incoming_text.split(" ", 3)
            # parts = ["add", "shop", "NG", "Port Harcourt"]
            if len(parts) >= 4:
                country = parts[2].upper()
                shop_name = parts[3].strip()
                full_name = f"Dave's Barbershop - {shop_name}, {country}"
                if country == "NG":
                    new_id = str(len(SHOPS_NG) + 1)
                    SHOPS_NG[new_id] = full_name
                elif country == "US":
                    new_id = str(len(SHOPS_US) + 1)
                    SHOPS_US[new_id] = full_name
                else:
                    reply = "Use NG or US. Example: add shop NG Port Harcourt"
                    send_whatsapp_message(chat_id, reply)
                    return jsonify({"status": "ok"}), 200
                reply = f"Saved ✅\n\nNew shop added:\n{full_name}\n\nCustomers will now see it when they pick shops."
                send_whatsapp_message(chat_id, reply)
                return jsonify({"status": "ok"}), 200
            else:
                reply = "Type like this: add shop NG Port Harcourt\nOr: add shop US Dallas"
                send_whatsapp_message(chat_id, reply)
                return jsonify({"status": "ok"}), 200
        except Exception as e:
            print("Add shop error:", e)

    # --- OWNER: SEE ALL SHOPS ---
    if lower_text in ["shops", "show shops", "list shops"]:
        reply = get_all_shops_text()
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- OWNER: SEE ALL BOOKINGS ---
    if lower_text in ["bookings", "show bookings", "my bookings"]:
        if not bookings:
            reply = "No bookings yet boss."
        else:
            reply = "All Bookings:\n\n"
            for i, b in enumerate(bookings, 1):
                reply += f"{i}. {b['name']} — {b['shop']} — {b['plan']} — {b['date']} {b['time']} — {b['customer_number']}\n\n"
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- 90% REINVESTMENT ---
    if "reinvest" in lower_text or "profit" in lower_text:
        digits = "".join(c for c in incoming_text if c.isdigit())
        if digits:
            amount = float(digits)
            reinvest, take = calc_reinvestment(amount)
            reply = (
                f"Sharp! For {amount:,.0f} profit:\n\n"
                f"90% Reinvest: {reinvest:,.0f}\n"
                f"10% For you: {take:,.0f}\n\n"
                f"That na the Dave rule — 90% back into the business, 10% chop. Business go grow fast like that."
            )
        else:
            reply = "How much profit we dey talk? Type like this: 'reinvest 500000'"
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- PRICE / PLAN QUESTIONS ---
    if any(w in lower_text for w in ["price", "cost", "how much", "plan", "vip", "monthly", "weekly", "annual", "subscription"]):
        reply = (
            "Ah good question! Make I break am down for you:\n\n"
            "NG Prices:\n"
            "Weekly: ₦15,000\n"
            "Monthly: ₦50,000\n"
            "Annual: ₦500,000\n"
            "VIP: ₦120,000 / month\n"
            "One-time: ₦10,000\n\n"
            "US Prices:\n"
            "Weekly: $30\n"
            "Monthly: $100\n"
            "Annual: $1000\n"
            "VIP: $250 / month\n"
            "One-time: $25\n\n"
            "Which one you dey feel? Type 'hi' to book am."
        )
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- GREETINGS - ASKS US OR NG FIRST ---
    if lower_text in ["hi", "hello", "hey", "yo", "good morning", "good afternoon", "good evening", "wassup", "sup"]:
        reset_session(chat_id, "country")
        reply = human_greeting() + "\n\n" + get_country_text()
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    if lower_text in ["cancel", "restart", "start over"]:
        reset_session(chat_id, "country")
        reply = "No wahala, let's start again my guy.\n\n" + get_country_text()
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- STEP 0: US OR NG ---
    if step == "start" or step == "country":
        if lower_text in ["us", "usa", "america", "united states"]:
            session["country"] = "US"
            session["step"] = "shop"
            reply = "America! Bet 🇺🇸\n\n" + get_shop_list_text("US")
        elif lower_text in ["ng", "nigeria", "naija", "nigeria 🇳🇬"]:
            session["country"] = "NG"
            session["step"] = "shop"
            reply = "Naija! No wahala 🇳🇬\n\n" + get_shop_list_text("NG")
        else:
            reply = "Abeg, make I know where you dey first.\n\n" + get_country_text()
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- STEP 1: SHOP ---
    if step == "shop":
        shops = SHOPS_US if session["country"] == "US" else SHOPS_NG
        if incoming_text in shops:
            session["shop"] = shops[incoming_text]
            session["step"] = "plan"
            reply = get_plan_list_text(session["country"])
        else:
            reply = "Hmm, I no catch that one. Pick one like this:\n\n" + get_shop_list_text(session["country"])
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- STEP 2: PLAN ---
    if step == "plan":
        if incoming_text in PLANS:
            plan = PLANS[incoming_text]
            is_us = session["country"] == "US"
            price = plan["us"] if is_us else plan["ng"]
            session["plan"] = f"{plan['name']} - {price}"
            session["step"] = "name"
            reply = human_ask_name(session["shop"])
        else:
            reply = "Pick plan number abeg:\n\n" + get_plan_list_text(session["country"])
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- STEP 3: NAME ---
    if step == "name":
        session["name"] = incoming_text
        session["step"] = "date"
        reply = human_ask_date(incoming_text)
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- STEP 4: DATE ---
    if step == "date":
        session["date"] = incoming_text
        session["step"] = "time"
        reply = human_ask_time()
        send_whatsapp_message(chat_id, reply)
        return jsonify({"status": "ok"}), 200

    # --- STEP 5: TIME + CONFIRM + TELL OWNER ---
    if step == "time":
        session["time"] = incoming_text
        session["step"] = "done"
        customer_number = chat_id.replace("@c.us", "")
        booking = {
            "chat_id": chat_id,
            "customer_number": customer_number,
            "country": session["country"],
            "shop": session["shop"],
            "plan": session["plan"],
            "name": session["name"],
            "date": session["date"],
            "time": session["time"]
        }
        bookings.append(booking)

        # 1. Reply to customer - human style
        reply = human_confirm(
            session["name"],
            session["shop"],
            session["plan"],
            session["date"],
            session["time"]
        )
        send_whatsapp_message(chat_id, reply)

        # 2. Tell OWNER the booking details to send to shop owner
        if OWNER_CHAT_ID and OWNER_CHAT_ID != chat_id:
            owner_msg = (
                "🔥 NEW BOOKING - DAVE'S 🔥\n\n"
                f"Name: {session['name']}\n"
                f"Phone: {customer_number}\n"
                f"Country: {session['country']}\n"
                f"Shop: {session['shop']}\n"
                f"Plan: {session['plan']}\n"
                f"Date: {session['date']}\n"
                f"Time: {session['time']}\n\n"
                f"Forward this to the {session['shop']} owner."
            )
            send_whatsapp_message(OWNER_CHAT_ID, owner_msg)

        return jsonify({"status": "ok"}), 200

    # --- FALLBACK ---
    reply = random.choice([
        "Sorry my guy, I no catch that. Type 'hi' make we start again.",
        "Hmm, that one pass me small. Type 'hi' let's run am back.",
        "My bad, I no understand. Type 'hi' to start fresh."
    ])
    send_whatsapp_message(chat_id, reply)
    return jsonify({"status": "ok"}), 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
