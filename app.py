import os
import json
import random
import threading
import time
from datetime import date, datetime
from collections import Counter
from flask import Flask, request, jsonify
import requests

app = Flask(__name__)

OWNER_NUMBER = os.environ.get("OWNER_NUMBER", "+19723884648")
TRIAL_DAYS = 30

GREEN_API_ID = os.environ.get("710722822841", "")
GREEN_API_TOKEN = os.environ.get("GREEN_API_TOKEN", "11981aba8c81418cbbbf21b7e6379433b199d60b09fa4ef6aa")

OUR_PLANS = {
    "BASIC WEEKLY NG": {"price": "₦3,000/week", "features": "prices + booking"},
    "PREMIUM WEEKLY NG": {"price": "₦6,000/week", "features": "prices + booking + auto-replies + owner alerts"},
    "VIP WEEKLY NG": {"price": "₦15,000/week", "features": "ALL Premium + priority + 1-on-1 setup + early features"},
    "BASIC MONTHLY NG": {"price": "₦10,000/mo", "features": "prices + booking"},
    "PREMIUM MONTHLY NG": {"price": "₦20,000/mo", "features": "prices + booking + auto-replies + owner alerts"},
    "VIP MONTHLY NG": {"price": "₦50,000/mo", "features": "ALL Premium + priority + 1-on-1 setup + early features"},
    "BASIC ANNUAL NG": {"price": "₦100,000/year", "features": "prices + booking - 2 months FREE"},
    "PREMIUM ANNUAL NG": {"price": "₦200,000/year", "features": "prices + booking + auto-replies + owner alerts - 2 months FREE"},
    "VIP ANNUAL NG": {"price": "₦500,000/year", "features": "ALL Premium + priority + 1-on-1 setup + early features - 2 months FREE"},
    "BASIC WEEKLY US": {"price": "$3/week", "features": "prices + booking"},
    "PREMIUM WEEKLY US": {"price": "$6/week", "features": "prices + booking + auto-replies + owner alerts"},
    "VIP WEEKLY US": {"price": "$15/week", "features": "ALL Premium + priority + 1-on-1 setup + early features"},
    "BASIC MONTHLY US": {"price": "$10/mo", "features": "prices + booking"},
    "PREMIUM MONTHLY US": {"price": "$20/mo", "features": "prices + booking + auto-replies + owner alerts"},
    "VIP MONTHLY US": {"price": "$50/mo", "features": "ALL Premium + priority + 1-on-1 setup + early features"},
    "BASIC ANNUAL US": {"price": "$100/year", "features": "prices + booking - 2 months FREE"},
    "PREMIUM ANNUAL US": {"price": "$200/year", "features": "prices + booking + auto-replies + owner alerts - 2 months FREE"},
    "VIP ANNUAL US": {"price": "$500/year", "features": "ALL Premium + priority + 1-on-1 setup + early features - 2 months FREE"},
}

def load_file(name, default=None):
    if default is None:
        default = {}
    try:
        if os.path.exists(name):
            with open(name, "r") as f:
                return json.load(f)
    except Exception:
        pass
    return default

def save_file(name, data):
    try:
        with open(name, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

def send_whatsapp(to, body):
    try:
        if not GREEN_API_ID or not GREEN_API_TOKEN:
            return
        clean_to = to.replace("whatsapp:", "").replace("+", "").replace(" ", "")
        url = f"https://api.green-api.com/waInstance{GREEN_API_ID}/sendMessage/{GREEN_API_TOKEN}"
        payload = {"chatId": f"{clean_to}@c.us", "message": body}
        requests.post(url, json=payload, timeout=10)
    except Exception:
        pass

def send_to_owner(body):
    send_whatsapp(OWNER_NUMBER, body)

def plans_text():
    out = "Our Plans:\n\n"
    out += "🇳🇬 NIGERIA\n"
    for k, v in OUR_PLANS.items():
        if "NG" in k:
            out += f"- {k} - {v['price']} ({v['features']})\n"
    out += "\n🇺🇸 US\n"
    for k, v in OUR_PLANS.items():
        if "US" in k:
            out += f"- {k} - {v['price']} ({v['features']})\n"
    out += "\nTo pay, type 'I want to pay' and owner will contact you!"
    out += "\nOr type: UPGRADE VIP MONTHLY NG"
    return out

def trial_info():
    shops = load_file("shops.json")
    if "trial_start" not in shops:
        shops["trial_start"] = str(date.today())
        shops["paid"] = False
        shops["plan"] = "FREE TRIAL"
        save_file("shops.json", shops)
    if shops.get("paid") and shops.get("paid_until"):
        try:
            until = datetime.strptime(shops["paid_until"], "%Y-%m-%d").date()
            days_left = (until - date.today()).days
            total_days = 365 if "ANNUAL" in shops.get("plan", "") else 30
            days_used = total_days - days_left
            return shops, days_used, days_left
        except Exception:
            pass
    start = datetime.strptime(shops["trial_start"], "%Y-%m-%d").date()
    days_used = (date.today() - start).days
    days_left = TRIAL_DAYS - days_used
    return shops, days_used, days_left

def human_ai(text, shop):
    t = text.lower().strip()
    if any(w in t for w in ["how are you", "how are u", "how far", "what's up", "wassup"]):
        return random.choice([
            "I'm doing great, thanks for asking! 😊 How are you today? What can I do for you?",
            "I'm good o! Blessed and busy! 😄 How can I help you today? You want to book or check prices?"
        ])
    if any(w in t for w in ["are you a robot", "are you human", "are you real", "are you ai", "who are you"]):
        return "Haha good question! 😄 I'm Dave, the shop assistant here. I help with booking, prices, stock, everything! What do you need?"
    if any(w in t for w in ["tell me a joke", "make me laugh", "bored"]):
        return random.choice([
            "Why did the hairdresser win an award? Because she was a cut above the rest! 😂😂 So, what style are we doing today?",
            "What do you call a fish without eyes? A fsh! 😂😂 Now let's get you booked in!"
        ])
    if any(w in t for w in ["i love you", "marry me", "are you single"]):
        return "Aww you're so sweet! 🥰 I'm already married to my job - helping you look good! Type 'menu'!"
    if any(w in t for w in ["thank you", "thanks", "thx", "god bless"]):
        return "You're so welcome! ❤️ Anytime! Type 'book' to book or 'menu' to see more!"
    if any(w in t for w in ["good morning", "good afternoon", "good evening", "good night"]):
        return "Good day! 😊 Welcome! How can I help you today? Type 'menu' or 'book'!"
    if any(w in t for w in ["bye", "goodbye", "see you", "later"]):
        return "Bye bye! Take care! 👋 Come back anytime! Tell your friends about us! ❤️"
    if any(w in t for w in ["sad", "depressed", "lonely", "crying", "feel bad"]):
        return "Oh no, I'm sorry you're feeling like that. 💛 Hope your day gets better. Type 'menu' and let's find you a little happiness."
    if any(w in t for w in ["best", "recommend", "suggest", "advice", "which one", "what suits me", "what should i get"]):
        return "Great question! I'd recommend our BEST SELLER! 🔥 Tell me: 1) Hair / Nails / Food / Clothes? 2) Budget? 3) Party or everyday? Or type 'best sellers'!"
    if any(w in t for w in ["is it good", "is it nice", "is it quality", "is it original", "does it last"]):
        return "Yes! Very good quality! 💯 Our customers love it. Want me to book you in? Type 'book'!"
    if "?" in t:
        if shop.get("prices"):
            return f"Good question! Here's what I know:\n{shop.get('prices')}\n\nTell me more - what product / service? Or type 'book'!"
        return "Good question! 😊 Our shop does hair, food, clothes, nails, boutique, everything! Tell me what product or service you mean? Or type 'menu' / 'price'."
    return random.choice([
        "Hmm interesting! Tell me more - what exactly do you mean? 😊 Meanwhile type 'menu' or 'book'!",
        "I hear you! 😊 Can you explain a little more? I'll help you right away!",
        "Ohh I see! Let's figure this out together. What are you looking for - booking, price, or something else? Type 'help shop'!"
    ])

def send_daily():
    today = str(date.today())
    transactions = load_file("transactions.json", [])
    inventory = load_file("inventory.json", {})
    expenses = load_file("expenses.json", [])
    today_sales = [t for t in transactions if t.get("date") == today and t.get("type") == "SALE"]
    money = sum(int(t.get("amount", 0)) for t in today_sales)
    exp_total = sum(int(e.get("amount", 0)) for e in expenses if e.get("date") == today)
    best = "No sales today"
    if today_sales:
        top = Counter([t.get("detail") for t in today_sales]).most_common(1)[0]
        best = f"{top[0].title()} - {top[1]}"
    low_list = []
    missing = []
    for shop_inv in inventory.values():
        if isinstance(shop_inv, dict):
            for k, v in shop_inv.items():
                if v == 0:
                    missing.append(k.title())
                elif v <= 3:
                    low_list.append(f"{k.title()} ({v})")
    send_to_owner(
        f"DAILY REPORT - {today}\n"
        f"Plan: {load_file('shops.json', {}).get('plan', 'FREE TRIAL')}\n"
        f"Sales: {len(today_sales)} | Money: {money} | Expenses: {exp_total} | Profit: {money - exp_total}\n"
        f"Best: {best}\n"
        f"Low: {', '.join(low_list) or 'None'}\n"
        f"Missing: {', '.join(missing) or 'None'}"
    )

def daily_loop():
    sent_daily = ""
    while True:
        now = datetime.now()
        if now.hour == 20 and now.minute == 0 and sent_daily != str(date.today()):
            try:
                send_daily()
                sent_daily = str(date.today())
            except Exception:
                pass
        reminders = load_file("reminders.json", [])
        for r in reminders:
            if r.get("date") == str(date.today()) and not r.get("sent"):
                send_to_owner(f"REMINDER: {r.get('text')}")
                r["sent"] = True
        if reminders:
            save_file("reminders.json", reminders)
        customers = load_file("customers.json", {})
        for c, info in customers.items():
            if info.get("birthday") == str(date.today())[5:]:
                send_whatsapp(c, "Happy Birthday! 🎂 From your shop! You get 10% off today!")
        time.sleep(50)

threading.Thread(target=daily_loop, daemon=True).start()

@app.route("/")
def home():
    return "Dave AI is running! Go to WhatsApp!"

@app.route("/whatsapp", methods=["POST"])
def whatsapp():
    data = request.get_json(force=True, silent=True) or {}
    body_data = data.get("body", {}) if isinstance(data, dict) else {}
    message_data = body_data.get("messageData", {}) if isinstance(body_data, dict) else {}
    text_data = message_data.get("textMessageData", {}) if isinstance(message_data, dict) else {}
    incoming = text_data.get("textMessage", "") or request.values.get("Body", "")
    incoming = incoming.strip()
    from_number = ""
    if body_data.get("senderData"):
        from_number = body_data["senderData"].get("sender", "")
    if not from_number:
        from_number = request.values.get("From", "")
    t = incoming.lower().strip()
    shops, days_used, days_left = trial_info()
    shop = shops
    customers = load_file("customers.json", {})
    if from_number not in customers:
        customers[from_number] = {"joined": str(date.today()), "points": 0}
        save_file("customers.json", customers)

    def reply_text(text):
        return jsonify({"reply": text})

    if days_left < 0 and not shops.get("paid"):
        return reply_text("Your FREE TRIAL ended! 😢 To continue, choose a plan:\n\n" + plans_text())
    if t in ["menu", "hi", "hello", "hey", "start", "help", "help shop"]:
        return reply_text(
            "Welcome to Dave AI! 😊\n"
            "1. Type 'price' - See prices\n"
            "2. Type 'book' - Book appointment\n"
            "3. Type 'stock' - Check stock\n"
            "4. Type 'best sellers' - See best sellers\n"
            "5. Type 'plans' - See plans\n"
            "6. Type 'my points' - Your points\n"
            f"\nTrial: {days_left} days left | Plan: {shops.get('plan')}"
        )
    if t in ["plans", "plan", "pricing", "subscribe", "upgrade"]:
        return reply_text(plans_text())
    if t.startswith("upgrade "):
        plan = incoming[8:].strip().upper()
        if plan in OUR_PLANS:
            pending = load_file("pending.json", {})
            pending[from_number] = plan
            save_file("pending.json", pending)
            send_to_owner(f"NEW UPGRADE REQUEST!\nFrom: {from_number}\nWants: {plan} - {OUR_PLANS[plan]['price']}")
            return reply_text(f"Got it! You want {plan} ({OUR_PLANS[plan]['price']}). I've alerted the owner. They will approve you after payment.")
        return reply_text("That plan doesn't exist.\n\n" + plans_text())
    if t in ["approve"]:
        if from_number == OWNER_NUMBER or from_number.endswith(OWNER_NUMBER.replace("+", "")):
            pending = load_file("pending.json", {})
            if pending:
                last_client = list(pending.keys())[-1]
                plan = pending[last_client]
                shops["plan"] = plan
                shops["paid"] = True
                shops["paid_until"] = str(date.today())
                save_file("shops.json", shops)
                return reply_text(f"Approved ✅ Client now on {plan}")
            return reply_text("No pending upgrades.")
        return reply_text("Only owner can approve.")
    if t in ["price", "prices", "how much"]:
        prices = shop.get("prices", "No prices set yet. Owner, type 'add price Haircut 5000' to add.")
        return reply_text(f"Our Prices:\n{prices}\n\nType 'book' to book!")
    if t.startswith("add price"):
        parts = incoming.split(" ", 2)
        if len(parts) >= 3:
            item = parts[2].rsplit(" ", 1)[0]
            price_val = parts[2].rsplit(" ", 1)[-1]
            cur = shop.get("prices", "")
            shop["prices"] = cur + f"\n{item}: {price_val}" if cur else f"{item}: {price_val}"
            save_file("shops.json", shop)
            return reply_text(f"Added! ✅ {item}: {price_val}")
        return reply_text("Use: add price Haircut 5000")
    if t in ["book", "booking", "book appointment"]:
        return reply_text("Let's book you! 😊\nWhat do you want to book? Example: 'Book Haircut tomorrow 2pm'\nOr type: Book + service + day + time")
    if t.startswith("book "):
        customers[from_number]["last_booking"] = incoming
        save_file("customers.json", customers)
        transactions = load_file("transactions.json", [])
        transactions.append({"date": str(date.today()), "type": "BOOKING", "detail": incoming, "amount": 0, "from": from_number})
        save_file("transactions.json", transactions)
        send_to_owner(f"NEW BOOKING! 📅\nFrom: {from_number}\nDetails: {incoming}")
        return reply_text(f"Booked! ✅\n{incoming}\nWe will confirm soon! Thank you! ❤️\nType 'menu' for more.")
    if t in ["stock", "inventory", "check stock"]:
        inv = load_file("inventory.json", {})
        if not inv:
            return reply_text("Stock is empty. Owner, type 'add stock Hair 10' to add.")
        out = "Current Stock:\n"
        for k, v in inv.items():
            if isinstance(v, dict):
                for k2, v2 in v.items():
                    out += f"- {k2.title()}: {v2}\n"
            else:
                out += f"- {k.title()}: {v}\n"
        return reply_text(out)
    if t.startswith("add stock"):
        parts = incoming.split(" ")
        if len(parts) >= 4:
            item = parts[2].lower()
            qty = int(parts[3])
            inv = load_file("inventory.json", {})
            if "main" not in inv:
                inv["main"] = {}
            inv["main"][item] = inv["main"].get(item, 0) + qty
            save_file("inventory.json", inv)
            return reply_text(f"Stock added! ✅ {item.title()}: {inv['main'][item]}")
        return reply_text("Use: add stock Hair 10")
    if t in ["best sellers", "best seller", "bestsellers", "top sellers"]:
        transactions = load_file("transactions.json", [])
        sales = [x for x in transactions if x.get("type") == "SALE"]
        if not sales:
            return reply_text("No best sellers yet. Type 'menu'!")
        top = Counter([x.get("detail") for x in sales]).most_common(3)
        out = "🔥 BEST SELLERS:\n"
        for i, (name, count) in enumerate(top, 1):
            out += f"{i}. {name.title()} - {count} sold\n"
        return reply_text(out)
    if t in ["my points", "points", "my point"]:
        pts = customers.get(from_number, {}).get("points", 0)
        return reply_text(f"You have {pts} points! ⭐\nEarn 10 points per booking! 100 points = FREE service!")
    if t in ["daily report", "report", "sales today"]:
        if from_number == OWNER_NUMBER or from_number.endswith(OWNER_NUMBER.replace("+", "")):
            send_daily()
            return reply_text("Daily report sent to owner! ✅")
        return reply_text("Only owner can see report. Type 'menu'!")
    if t.startswith("feedback"):
        fb = load_file("feedbacks.json", [])
        fb.append({"date": str(date.today()), "from": from_number, "text": incoming})
        save_file("feedbacks.json", fb)
        return reply_text("Thank you for your feedback! ❤️ We appreciate you!")
    if t.startswith("complaint"):
        comp = load_file("complaints.json", [])
        comp.append({"date": str(date.today()), "from": from_number, "text": incoming})
        save_file("complaints.json", comp)
        send_to_owner(f"COMPLAINT! ⚠️\nFrom: {from_number}\n{incoming}")
        return reply_text("Sorry! 😢 We have noted your complaint and owner will contact you. Thank you!")
    if t.startswith("remind"):
        rem = load_file("reminders.json", [])
        rem.append({"date": str(date.today()), "text": incoming, "sent": False})
        save_file("reminders.json", rem)
        return reply_text(f"Reminder saved! ✅ {incoming}")
    if t in ["i want to pay", "want to pay", "pay"]:
        send_to_owner(f"PAYMENT REQUEST!\nFrom: {from_number}\nThey want to pay for a plan!")
        return reply_text("Perfect! ✅ I've alerted the owner. They will contact you with payment details. Which plan do you want? Type 'plans' to see all!")
    reply = human_ai(incoming, shop)
    return reply_text(reply)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
