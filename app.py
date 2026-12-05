import os
import requests
from flask import Flask, request, jsonify
from twilio.twiml.messaging_response import MessagingResponse
from pymongo import MongoClient
from datetime import datetime

app = Flask(__name__)

# ===== CONFIG =====
MONGO_URI = os.environ.get("MONGO_URI", "")
GROQ_KEY = os.environ.get("GROQ_API_KEY", "")
ADMIN_NUMBER = os.environ.get("ADMIN_NUMBER", "")

# ===== DB =====
client = MongoClient(MONGO_URI) if MONGO_URI else None
db = client["dave_db"] if client else None
users = db["users"] if db is not None else None
shops = db["shops"] if db is not None else None
products = db["products"] if db is not None else None
orders = db["orders"] if db is not None else None
customers = db["customers"] if db is not None else None
alerts = db["alerts"] if db is not None else None

# ===== GROQ AI =====
def ask_groq(prompt, shop=""):
    if not GROQ_KEY: return None
    try:
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"},
            json={
                "model": "llama-3.1-8b-instant",
                "messages": [
                    {"role": "system", "content": f"You are Dave, friendly Nigerian WhatsApp assistant for shop owners in Lagos. Shop: {shop}. Reply short, friendly, Pidgin sometimes. Use *bold*. Always end with next step."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.7, "max_tokens": 350
            }, timeout=20
        )
        return r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        print("Groq error:", e)
        return None

def get_user(phone):
    if users is None: return {"phone": phone, "plan": "free", "shop": "", "balance": 0}
    u = users.find_one({"phone": phone})
    if not u:
        u = {"phone": phone, "plan": "free", "shop": "", "balance": 0, "created": datetime.now(), "alerts_used": 0}
        users.insert_one(u)
    return u

def main_menu(user):
    return (
        "Heyy! Na *DAVE* be this 👋 Your Shop Assistant\n\n"
        f"🏪 Shop: *{user.get('shop') or 'Not set yet'}*\n"
        f"💳 Plan: *{user.get('plan','free').upper()}*\n"
        f"💰 Balance: *₦{user.get('balance',0):,}*\n\n"
        "*MENU* - This menu\n"
        "*PLANS* - Plans & Prices\n"
        "*MY SHOP IS* + name - Set shop\n"
        "*ADD* + product + price - Add product\n"
        "*PRODUCTS* - See products\n"
        "*REMOVE* + product - Remove product\n"
        "*SALE* + product + amount - Record sale\n"
        "*TODAY* - Today's sales\n"
        "*TOTAL* - Total sales\n"
        "*CUSTOMER* + name + number - Add customer\n"
        "*CUSTOMERS* - See customers\n"
        "*ALERT* + message - Send alert\n"
        "*BALANCE* - Check balance\n"
        "*APPROVE* + number - Admin approve\n"
        "*HELP* - Help\n\n"
        "Or just chat with me!"
    )

@app.route("/")
def home():
    return jsonify({"status": "Dave is running ✅", "ai": "Groq"})

@app.route("/health")
def health():
    return jsonify({"ok": True})

@app.route("/webhook", methods=["POST"])
def webhook():
    incoming = request.values.get("Body", "").strip()
    sender = request.values.get("From", "").replace("whatsapp:", "").strip()
    lower = incoming.lower().strip()
    msg = MessagingResponse()
    user = get_user(sender)
    shop = user.get("shop", "")

    if lower in ["hi", "hello", "hey", "menu", "start", "dave", "help", "0"]:
        msg.body(main_menu(user)); return str(msg)

    if lower in ["plans", "plan", "price", "pricing", "upgrade"]:
        msg.body("*DAVE PLANS* 💰\n\n*FREE* - ₦0/mo\n✅ Menu, Chat, 5 Alerts\n✅ 10 Products, 20 Customers\n\n*BASIC* - ₦2,000/mo\n✅ Unlimited Alerts\n✅ 100 Products, 200 Customers\n\n*PRO* - ₦5,000/mo\n✅ Everything Unlimited\n✅ AI + Priority\n\nType *MENU*"); return str(msg)

    if lower.startswith("my shop is"):
        name = incoming[10:].strip()
        if not name: msg.body("Type: *MY SHOP IS Mama Nkechi Store*")
        else:
            if users: users.update_one({"phone": sender}, {"$set": {"shop": name}})
            if shops: shops.update_one({"phone": sender}, {"$set": {"phone": sender, "name": name, "updated": datetime.now()}}, upsert=True)
            msg.body(f"Done! ✅ Your shop na now *{name}*\n\nType *ADD Bread 1500*")
        return str(msg)

    if lower.startswith("add "):
        try:
            parts = incoming[4:].strip().rsplit(" ", 1)
            pname = parts[0].strip(); price = int(parts[1].replace(",", "").replace("₦", ""))
            if products: products.insert_one({"phone": sender, "name": pname, "price": price, "created": datetime.now()})
            msg.body(f"✅ Added *{pname}* - ₦{price:,}\n\nType *PRODUCTS*")
        except: msg.body("Use am like: *ADD Bread 1500*")
        return str(msg)

    if lower in ["products", "my products", "list", "stock"]:
        if products is None: msg.body("No DB yet. Add MONGO_URI for Render.")
        else:
            items = list(products.find({"phone": sender}).limit(30))
            if not items: msg.body("No product yet.\nType *ADD Bread 1500*")
            else:
                txt = "*YOUR PRODUCTS* 🏪\n\n"
                for i, p in enumerate(items, 1): txt += f"{i}. {p['name']} - ₦{p['price']:,}\n"
                txt += "\nTo sell: *SALE Bread 1500*"
                msg.body(txt)
        return str(msg)

    if lower.startswith("remove "):
        pname = incoming[7:].strip()
        if products: products.delete_one({"phone": sender, "name": {"$regex": f"^{pname}$", "$options": "i"}})
        msg.body(f"✅ Removed *{pname}*"); return str(msg)

    if lower.startswith("sale "):
        try:
            parts = incoming[5:].strip().rsplit(" ", 1)
            pname = parts[0].strip(); amt = int(parts[1].replace(",", "").replace("₦", ""))
            if orders: orders.insert_one({"phone": sender, "product": pname, "amount": amt, "date": datetime.now()})
            if users: users.update_one({"phone": sender}, {"$inc": {"balance": amt}})
            msg.body(f"✅ Sale recorded!\n*{pname}* - ₦{amt:,}\n\nType *TODAY*")
        except: msg.body("Use am like: *SALE Bread 1500*")
        return str(msg)

    if lower in ["today", "today sales"]:
        if orders is None: msg.body("No sales yet today.")
        else:
            today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            sales = list(orders.find({"phone": sender, "date": {"$gte": today_start}}))
            total = sum(s.get("amount", 0) for s in sales)
            txt = f"*TODAY SALES* 📊\n\nTotal: *₦{total:,}*\nCount: *{len(sales)}*\n\n"
            for s in sales[-10:]: txt += f"- {s['product']} - ₦{s['amount']:,}\n"
            msg.body(txt)
        return str(msg)

    if lower in ["total", "total sales", "report"]:
        if orders is None: msg.body("No sales yet.")
        else:
            sales = list(orders.find({"phone": sender}))
            total = sum(s.get("amount", 0) for s in sales)
            msg.body(f"*TOTAL SALES* 💰\n\nAll Time: *₦{total:,}*\nOrders: *{len(sales)}*")
        return str(msg)

    if lower in ["balance", "my balance", "money"]:
        msg.body(f"Your Balance: *₦{user.get('balance',0):,}*"); return str(msg)

    if lower.startswith("customer "):
        try:
            parts = incoming[9:].strip().rsplit(" ", 1)
            cname = parts[0].strip(); cnum = parts[1].strip()
            if customers: customers.insert_one({"phone": sender, "name": cname, "number": cnum, "created": datetime.now()})
            msg.body(f"✅ Customer added: *{cname}* - {cnum}")
        except: msg.body("Use am like: *CUSTOMER John 08012345678*")
        return str(msg)

    if lower in ["customers", "my customers"]:
        if customers is None: msg.body("No customers yet.")
        else:
            clist = list(customers.find({"phone": sender}).limit(30))
            if not clist: msg.body("No customers yet.\nAdd: *CUSTOMER John 08012345678*")
            else:
                txt = "*YOUR CUSTOMERS* 👥\n\n"
                for i, c in enumerate(clist, 1): txt += f"{i}. {c['name']} - {c['number']}\n"
                msg.body(txt)
        return str(msg)

    if lower.startswith("alert"):
        alert_text = incoming[5:].strip()
        if not alert_text: msg.body("Type: *ALERT Fresh bread don come!*")
        else:
            if alerts: alerts.insert_one({"phone": sender, "shop": shop, "text": alert_text, "date": datetime.now()})
            msg.body(f"✅ Alert saved!\n\n\"{alert_text}\"\nShop: *{shop or 'Your Shop'}*")
        return str(msg)

    if lower.startswith("approve"):
        parts = incoming.split()
        if len(parts) >= 2:
            target = parts[1].replace("whatsapp:", "").strip()
            plan = parts[2].lower() if len(parts) >= 3 else "pro"
            if users: users.update_one({"phone": target}, {"$set": {"plan": plan}}, upsert=True)
            msg.body(f"✅ Approved *{target}* to *{plan.upper()}*")
        else: msg.body("Use: *APPROVE +2348012345678*")
        return str(msg)

    if lower in ["reset", "clear"]:
        if users: users.update_one({"phone": sender}, {"$set": {"shop": "", "balance": 0, "plan": "free"}})
        msg.body("✅ Reset done. Type *MENU*"); return str(msg)

    reply = ask_groq(incoming, shop)
    if reply: msg.body(reply.strip())
    else: msg.body("Heyy! Type *MENU* to see wetin I fit do.")
    return str(msg)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
