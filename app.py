import os, datetime
from flask import Flask, request, jsonify
from twilio.twiml.messaging_response import MessagingResponse
import google.generativeai as genai

app = Flask(__name__)

# --- YOUR BOSS NUMBER ---
ADMIN_PHONE = "+19723884648"  # YOU - You approve everything
ADMIN_WHATSAPP = "whatsapp:+19723884648"

GEMINI_KEY = os.environ.get("GEMINI_API_KEY")
TWILIO_SID = os.environ.get("TWILIO_ACCOUNT_SID")
TWILIO_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP = os.environ.get("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886")

if GEMINI_KEY:
    genai.configure(api_key=GEMINI_KEY)
    model = genai.GenerativeModel("gemini-1.5-flash")
else:
    model = None

# --- TRY TO LOAD TWILIO CLIENT TO SEND TO YOU ---
try:
    from twilio.rest import Client
    twilio_client = Client(TWILIO_SID, TWILIO_TOKEN) if TWILIO_SID and TWILIO_TOKEN else None
except:
    twilio_client = None

def send_to_boss(message):
    # Dave sends approval request to YOU
    print(f"📩 TO BOSS {ADMIN_PHONE}: {message}")
    if twilio_client:
        try:
            twilio_client.messages.create(from_=TWILIO_WHATSAPP, to=ADMIN_WHATSAPP, body=message)
            return True
        except Exception as e:
            print(f"Twilio send to boss failed: {e}")
    return False

users = {}
pending_approvals = {}  # id -> {type, from_phone, shop_name, details, status}
pending_counter = [0]

PLANS = {
    "NG": {
        "WEEKLY": {"price": "₦5,000", "days": 7},
        "MONTHLY": {"price": "₦15,000", "days": 30},
        "ANNUAL": {"price": "₦120,000", "days": 365},
        "VIP": {"price": "₦250,000", "days": 365},
        "VIP_MONTHLY": {"price": "₦30,000", "days": 30},
    },
    "US": {
        "WEEKLY": {"price": "$10", "days": 7},
        "MONTHLY": {"price": "$30", "days": 30},
        "ANNUAL": {"price": "$250", "days": 365},
        "VIP": {"price": "$500", "days": 365},
        "VIP_MONTHLY": {"price": "$60", "days": 30},
    }
}

def get_user(phone):
    if phone not in users:
        users[phone] = {"phone": phone, "type": "CUSTOMER", "shop_name": "", "country": "NG", "plan": "FREE", "plan_expiry": None, "vip": False, "alerts_on": False, "approved": False}
    return users[phone]

def detect_country(text, user):
    t = text.lower()
    if any(x in t for x in ["us", "usa", "america", "dollar", "$"]): return "US"
    if any(x in t for x in ["ng", "nigeria", "naira", "₦", "naija", "lagos"]): return "NG"
    return user.get("country", "NG")

def get_plans_text(country):
    p = PLANS[country]
    return f"""🔥 DAVE FOR SHOPOWNERS - {country}

CUSTOMER pay SHOP. SHOPOWNER pay DAVE. BOSS (You) approve everything.

1️⃣ WEEKLY - {p['WEEKLY']['price']}
2️⃣ MONTHLY - {p['MONTHLY']['price']}
3️⃣ ANNUAL - {p['ANNUAL']['price']} ⭐ BEST
👑 VIP MONTHLY - {p['VIP_MONTHLY']['price']}
👑👑 VIP ANNUAL - {p['VIP']['price']}

Shopowner? Type *I AM SHOPOWNER*
Customer? Type *I AM CUSTOMER*"""

def create_approval(approval_type, from_phone, shop_name, details):
    pending_counter[0] += 1
    aid = f"#{pending_counter[0]}"
    pending_approvals[aid] = {"id": aid, "type": approval_type, "from": from_phone, "shop": shop_name, "details": details, "status": "PENDING", "time": str(datetime.datetime.now())}
    # SEND TO YOU - THE BOSS
    boss_msg = f"""🔔 DAVE NEEDS YOUR APPROVAL - {aid}

Type: {approval_type}
From: {from_phone}
Shop: {shop_name or 'No shop name yet'}
Details: {details}

Reply:
✅ *APPROVE {aid}* to approve
❌ *REJECT {aid}* to reject
Type *PENDING* to see all waiting"""
    send_to_boss(boss_msg)
    return aid

@app.route("/")
def home():
    return "Dave Boss Approval is Live!"

@app.route("/health")
def health():
    return jsonify({"status": "healthy", "admin": ADMIN_PHONE, "pending": len([x for x in pending_approvals.values() if x['status']=='PENDING']), "users": len(users)})

@app.route("/admin/pending")
def view_pending():
    # Open this link to see all waiting approvals
    return jsonify(list(pending_approvals.values()))

@app.route("/whatsapp", methods=["POST"])
def whatsapp():
    incoming = request.values.get("Body", "").strip()
    phone = request.values.get("From", "unknown")
    resp = MessagingResponse()
    msg = resp.message()
    is_boss = "+19723884648" in phone  # YOU

    if not incoming:
        msg.body("Heyy! Na Dave be this. Type *MENU*")
        return str(resp)

    user = get_user(phone)
    text_lower = incoming.lower()
    country = detect_country(incoming, user)
    user["country"] = country

    # ========== BOSS COMMANDS - ONLY YOU ==========
    if is_boss:
        # APPROVE #1
        if "approve" in text_lower:
            # Find ID like #1, #2
            import re
            m = re.search(r"#(\d+)", incoming)
            if m:
                aid = f"#{m.group(1)}"
                if aid in pending_approvals:
                    ap = pending_approvals[aid]
                    ap["status"] = "APPROVED"
                    # Activate shop if na shop approval
                    if ap["type"] == "SHOP_JOIN":
                        shop_user = get_user(ap["from"])
                        shop_user["approved"] = True
                        shop_user["type"] = "SHOPOWNER"
                        send_to_boss(f"✅ You approved {aid}. Shop notified.")
                        # Tell shopowner (via log + next time they message, plus try send)
                        try:
                            if twilio_client:
                                twilio_client.messages.create(from_=TWILIO_WHATSAPP, to=ap["from"], body=f"🎉 BOSS DON APPROVE YOU! Welcome {ap['shop']}! Your Dave don activate. Type *MY PLAN* to see am.")
                        except: pass
                        msg.body(f"✅ Approved {aid} - {ap['shop']} - Shop don activate!")
                    elif ap["type"] == "ORDER":
                        msg.body(f"✅ Approved ORDER {aid} - {ap['details']}. Customer go get confirmation.")
                        try:
                            if twilio_client:
                                twilio_client.messages.create(from_=TWILIO_WHATSAPP, to=ap["from"], body=f"✅ BOSS DON APPROVE YOUR ORDER! {ap['details']} - Pay shop directly, your order dey come!")
                        except: pass
                    return str(resp)
                else:
                    msg.body(f"That {aid} no dey. Type *PENDING* to see waiting ones.")
                    return str(resp)
            else:
                msg.body("Type *APPROVE #1* - put the number. Example: *APPROVE #1*. Type *PENDING* to see list.")
                return str(resp)

        if "reject" in text_lower:
            import re
            m = re.search(r"#(\d+)", incoming)
            if m:
                aid = f"#{m.group(1)}"
                if aid in pending_approvals:
                    pending_approvals[aid]["status"] = "REJECTED"
                    msg.body(f"❌ Rejected {aid}.")
                    return str(resp)
            msg.body("Type *REJECT #1*")
            return str(resp)

        if "pending" in text_lower or "approvals" in text_lower:
            pend = [v for v in pending_approvals.values() if v["status"]=="PENDING"]
            if not pend:
                msg.body("✅ No pending approvals. You don clear everything Boss!")
            else:
                txt = "🔔 PENDING APPROVALS:\n\n"
                for p in pend:
                    txt += f"{p['id']} - {p['type']} - {p['shop']} - {p['details']}\nReply *APPROVE {p['id']}*\n\n"
                msg.body(txt)
            return str(resp)

        if "boss menu" in text_lower or text_lower == "menu" and is_boss:
            msg.body("""👑 BOSS MENU - Only You:

*PENDING* - See all waiting approvals
*APPROVE #1* - Approve
*REJECT #1* - Reject
*MY PLAN* - See stats
*MENU* - Normal menu

Dave go send you message anytime new shop or order come.""")
            return str(resp)

    # ========== NORMAL COMMANDS ==========

    if any(x in text_lower for x in ["menu", "help", "start", "hi", "hello", "hey"]):
        if user["type"] == "SHOPOWNER" and user["shop_name"]:
            shop_greet = f"Welcome back, {user['shop_name']}!"
        else:
            shop_greet = "Welcome!"
        msg.body(f"""👋 Dave for Shops! {shop_greet}

🛍️ CUSTOMER pay SHOP
🏪 SHOPOWNER pay DAVE
👑 BOSS approve everything

Type *I AM CUSTOMER* or *I AM SHOPOWNER*
Type *PLANS* - Shopowner prices
Type *MY SHOP IS [name]* - Set shop name
Type *ALERT ON* - Alerts""")
        return str(resp)

    # SHOP NAME
    if "my shop is" in text_lower:
        shop_name = incoming.split("MY SHOP IS",1)[-1].split("my shop is",1)[-1].strip() if "MY SHOP IS" in incoming else incoming.lower().split("my shop is",1)[-1].strip()
        # Clean: take original after phrase
        parts = incoming.lower().split("my shop is")
        shop_name = incoming[len(incoming.lower().split("my shop is")[0]) + len("my shop is"):].strip() if len(parts)>1 else shop_name
        shop_name = shop_name.title()
        user["shop_name"] = shop_name
        user["type"] = "SHOPOWNER"
        msg.body(f"🏪 Nice! Your shop name don save: *{shop_name}*\n\nFrom now Dave go call you {shop_name}. Type *PLANS* to see your shop plan.")
        return str(resp)

    if "i am customer" in text_lower or text_lower == "customer":
        user["type"] = "CUSTOMER"
        msg.body("🛍️ Welcome Customer! You pay SHOP directly, no be Dave. Tell me wetin you wan buy? E.g. *I want shoes* - Dave go ask Boss to approve and connect you.")
        return str(resp)

    if "i am shopowner" in text_lower or "shopowner" in text_lower:
        user["type"] = "SHOPOWNER"
        msg.body(f"🏪 Welcome Shopowner! {user['shop_name'] or ''}\n\nYou pay DAVE, customers pay YOU. Boss go approve you first.\n\nType *MY SHOP IS [your shop name]* then *SUBSCRIBE MONTHLY {country}*")
        return str(resp)

    if any(x in text_lower for x in ["plan", "price", "pricing"]):
        msg.body(get_plans_text(user["country"]))
        return str(resp)

    if "subscribe" in text_lower:
        user["type"] = "SHOPOWNER"
        plan_found = "MONTHLY"
        if "weekly" in text_lower: plan_found = "WEEKLY"
        if "annual" in text_lower: plan_found = "ANNUAL"
        if "vip" in text_lower: plan_found = "VIP" if "annual" in text_lower else "VIP_MONTHLY"
        user["plan"] = plan_found
        shop = user["shop_name"] or "No shop name yet - Type MY SHOP IS ..."
        aid = create_approval("SHOP_JOIN", phone, shop, f"Plan: {plan_found} {country} - {PLANS[country][plan_found]['price']}")
        msg.body(f"""✅ Request sent to BOSS for approval!

Shop: {shop}
Plan: *{plan_found} - {country}* = {PLANS[country][plan_found]['price']}
Approval ID: *{aid}*

Wait small, Boss go approve you. Once Boss approve, Dave go activate your shop. Your customers go still pay YOU.""")
        return str(resp)

    if "i want to pay" in text_lower or text_lower == "pay":
        msg.body("🏪 To pay Dave, type *SUBSCRIBE MONTHLY NG* or *SUBSCRIBE VIP US*. Dave go send am to Boss for approval. No bank details here.")
        return str(resp)

    # ORDER - CUSTOMER ORDER NEEDS BOSS APPROVAL
    if any(x in text_lower for x in ["i want", "i need", "i wan buy", "order"]):
        # If customer dey order, create approval
        shop = user["shop_name"] or "General"
        aid = create_approval("ORDER", phone, shop, incoming)
        msg.body(f"""⏳ Order received! Dave don send am to BOSS for approval.

Your order: *{incoming}*
Approval ID: *{aid}*

Wait small, once Boss approve, Dave go tell you: *Pay shop directly.*""")
        return str(resp)

    if "alert on" in text_lower:
        user["alerts_on"] = True
        msg.body("🔔 ALERTS ON!")
        return str(resp)
    if "alert off" in text_lower:
        user["alerts_on"] = False
        msg.body("🔕 ALERTS OFF.")
        return str(resp)

    if any(x in text_lower for x in ["my plan", "my status"]):
        msg.body(f"""📊 YOUR ACCOUNT:

You be: {user['type']}
Shop: {user['shop_name'] or 'No shop name - Type MY SHOP IS ...'}
Plan: {user['plan']}
Approved by Boss: {'YES ✅' if user['approved'] else 'NO ⏳ - Waiting for Boss'}
Alerts: {'ON' if user['alerts_on'] else 'OFF'}
Expires: {user['plan_expiry'] or 'No active plan'}

Customer pay SHOP. Shop pay DAVE. Boss approve ALL.""")
        return str(resp)

    if "paid" in text_lower:
        msg.body("⏳ Noted! Dave don send am to Boss. Boss go approve and activate you. Type *MY PLAN* to check.")
        return str(resp)

    # SMART AI
    if model:
        try:
            prompt = f"""You are Dave. BUSINESS: Customers pay SHOP, Shopowners pay DAVE, BOSS (+19723884648) approves EVERYTHING (shop join + orders). Never give bank details. Reply in user's language. User type {user['type']}, shop {user['shop_name']}, plan {user['plan']}. User: {incoming}"""
            reply = model.generate_content(prompt).text
            msg.body(reply.strip())
        except:
            msg.body("Heyy! Type *MENU*")
    else:
        msg.body("Heyy! Type *MENU*")
    return str(resp)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
