from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client
import os
import json
import threading
import time
import random
import string
from datetime import datetime, date, timedelta
from collections import Counter

app = Flask(__name__)

OWNER_NUMBER = "+19038642858"
TWILIO_NUMBER = "whatsapp:++1 737 258 3742"
TRIAL_DAYS = 30

PLANS = {
"BASIC NG WEEKLY": {
"price": "₦5,000/week",
"features": "prices + booking + stock"
},
"PREMIUM NG WEEKLY": {
"price": "₦10,000/week",
"features": "prices + booking + stock + auto-replies + best sellers"
},
"VIP NG WEEKLY": {
"price": "₦20,000/week",
"features": "everything + VIP + custom menu + monthly report"
},
"BASIC NG ANNUAL": {
"price": "₦200,000/year",
"features": "prices + booking + stock for 1 year"
},
"PREMIUM NG ANNUAL": {
"price": "₦400,000/year",
"features": "prices + booking + stock + best sellers for 1 year"
},
"VIP NG ANNUAL": {
"price": "₦700,000/year",
"features": "everything + VIP + monthly report for 1 year"
},
"BASIC US WEEKLY": {
"price": "$10/week",
"features": "prices + booking + stock"
},
"PREMIUM US WEEKLY": {
"price": "$20/week",
"features": "prices + booking + stock + best sellers"
},
"VIP US WEEKLY": {
"price": "$40/week",
"features": "everything + VIP + monthly report"
},
"BASIC US ANNUAL": {
"price": "$400/year",
"features": "prices + booking + stock for 1 year"
},
"PREMIUM US ANNUAL": {
"price": "$800/year",
"features": "prices + booking + stock + best sellers for 1 year"
},
"VIP US ANNUAL": {
"price": "$1,500/year",
"features": "everything + VIP + monthly report for 1 year"
},
}

def detect_lang(text):
t = text.lower()
if any(w in t for w in ["e n le", "bawo"]):
return "yoruba"
if any(w in t for w in ["ndewo", "kedu"]):
return "igbo"
if any(w in t for w in ["sannu", "ina kwana"]):
return "hausa"
if any(w in t for w in ["how far", "abeg", "wahala", "wetin"]):
return "pidgin"
if any(w in t for w in ["hola", "gracias"]):
return "spanish"
if any(w in t for w in ["bonjour", "merci", "salut"]):
return "french"
return "english"

def load_file(name, default=None):
if default is None:
if name in ["transactions.json", "expenses.json", "reminders.json", "feedbacks.json", "complaints.json", "waitlist.json"]:
default = []
else:
default = {}
if not os.path.exists(name):
return default
try:
with open(name) as f:
return json.load(f)
except Exception:
return default

def save_file(name, data):
with open(name, "w") as f:
json.dump(data, f)
return True

def send_to_owner(text):
try:
client = Client(os.environ.get("TWILIO_SID"), os.environ.get("TWILIO_TOKEN"))
client.messages.create(
from_=TWILIO_NUMBER,
to="whatsapp:" + OWNER_NUMBER,
body=text
)
except Exception:
pass

def send_whatsapp(to, text):
try:
client = Client(os.environ.get("TWILIO_SID"), os.environ.get("TWILIO_TOKEN"))
client.messages.create(
from_=TWILIO_NUMBER,
to=to,
body=text
)
except Exception:
pass

def plans_text():
out = "Choose your plan:\n"
for key, value in PLANS.items():
out += f"- {key} - {value['price']} ({value['features']})\n"
out += "\nSay: 'I want premium plan' or 'I want VIP annual'"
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
days_used = 7 - days_left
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

@app.route("/whatsapp", methods=["POST"])
def whatsapp():
incoming = request.values.get("Body", "").strip()
sender = request.values.get("From", "")
media = request.values.get("MediaUrl0", "")
low = incoming.lower()

resp = MessagingResponse()
msg = resp.message()

shops, days_used, days_left = trial_info()

pending = load_file("pending.json")
bookings = load_file("bookings.json")
customers = load_file("customers.json")
transactions = load_file("transactions.json")
if not isinstance(transactions, list):
transactions = []

client_shops = load_file("client_shops.json")
inventory = load_file("inventory.json")
sales = load_file("sales.json")
coupons = load_file("coupons.json")
loyalty = load_file("loyalty.json")
notes = load_file("notes.json")
debts = load_file("debts.json")
staff = load_file("staff.json")
expenses = load_file("expenses.json", [])
blocked = load_file("blocked.json")
reminders = load_file("reminders.json", [])
goals = load_file("goals.json")
settings = load_file("settings.json")
feedbacks = load_file("feedbacks.json", [])
complaints = load_file("complaints.json", [])
waitlist = load_file("waitlist.json", [])

if sender in blocked:
msg.body("You are blocked.")
return str(resp)

lang = detect_lang(incoming)
if "speak yoruba" in low:
lang = "yoruba"
if "speak igbo" in low:
lang = "igbo"
if "speak hausa" in low:
lang = "hausa"
if "speak pidgin" in low:
lang = "pidgin"
if "speak spanish" in low:
lang = "spanish"
if "speak french" in low:
lang = "french"
if "speak english" in low:
lang = "english"

if sender not in customers:
customers[sender] = {
"first_seen": str(date.today()),
"lang": lang,
"points": 0
}
else:
if lang != "english":
customers[sender]["lang"] = lang
else:
lang = customers[sender].get("lang", "english")

customers[sender]["last_seen"] = str(date.today())
save_file("customers.json", customers)

is_owner = sender == "whatsapp:" + OWNER_NUMBER

if is_owner:
if low in ["customers", "how many customers"]:
msg.body(f"You have {len(customers)} customers.")
return str(resp)

if low in ["stats", "how is business"]:
total_sales = sum(int(t.get("amount", 0)) for t in transactions if t.get("type") == "SALE")
total_exp = sum(int(e.get("amount", 0)) for e in expenses)
msg.body(
f"BUSINESS:\n"
f"Plan: {shops.get('plan')} | Days left: {days_left}\n"
f"Customers: {len(customers)} | Bookings: {len(bookings)}\n"
f"Sales: {total_sales} | Expenses: {total_exp} | Profit: {total_sales - total_exp}\n"
f"Staff: {len(staff)} | Debts: {len(debts)} | Complaints: {len(complaints)}"
)
return str(resp)

if low in ["daily report", "send report"]:
send_daily()
msg.body("Daily report sent.")
return str(resp)

if low.startswith("approve"):
if pending:
last = list(pending.keys())[-1]
plan = pending[last]
shops["plan"] = plan
shops["paid"] = True
shops["paid_until"] = str(date.today() + timedelta(days=365 if "ANNUAL" in plan else 7))
save_file("shops.json", shops)
transactions.append({
"date": str(date.today()),
"from": last,
"type": "APPROVED",
"detail": plan
})
save_file("transactions.json", transactions)
msg.body(f"Approved {last} now on {plan}")
send_whatsapp(last, f"Congrats! You are now on {plan}. Welcome!")
else:
msg.body("No pending upgrades.")
return str(resp)

if low.startswith("extend"):
shops["trial_start"] = str(date.today())
shops["paid"] = False
save_file("shops.json", shops)
msg.body("Extended. New 7-day trial started.")
return str(resp)

if low.startswith("block "):
blocked[incoming[6:].strip()] = True
save_file("blocked.json", blocked)
msg.body("Blocked")
return str(resp)

if low.startswith("unblock "):
target = incoming[8:].strip()
if target in blocked:
del blocked[target]
save_file("blocked.json", blocked)
msg.body("Unblocked")
return str(resp)

if low.startswith("broadcast "):
text = incoming[10:].strip()
count = 0
for cu in customers:
if cu != sender:
send_whatsapp(cu, f"From Your Shop: {text}")
count += 1
msg.body(f"Broadcast sent to {count} customers!")
return str(resp)

if low.startswith("export"):
msg.body(
f"EXPORT - {date.today()}\n"
f"Customers: {len(customers)}\n"
f"Transactions: {len(transactions)}\n"
f"Sales: {sum(int(t.get('amount', 0)) for t in transactions if t.get('type') == 'SALE')}"
)
return str(resp)

if low.startswith("save shop"):
lst = load_file("myshops.json", [])
lst.append({"name": incoming[9:].strip(), "date": str(date.today())})
save_file("myshops.json", lst)
msg.body(f"Saved Shop #{len(lst)}")
return str(resp)

if low in ["my shops", "list shops"]:
lst = load_file("myshops.json", [])
if lst:
msg.body("\n".join([f"{i + 1}. {s.get('name')}" for i, s in enumerate(lst)]))
else:
msg.body("0 shops yet.")
return str(resp)

if days_left < 0 and not is_owner:
msg.body("Your trial / plan has ended.\n\n" + plans_text())
return str(resp)

if media:
transactions.append({
"date": str(date.today()),
"from": sender,
"type": "RECEIPT",
"detail": incoming or "receipt",
"media": media
})
save_file("transactions.json", transactions)
send_to_owner(f"NEW RECEIPT!\nFrom: {sender}\nSaid: {incoming}")
msg.body("Receipt received! Sent to owner.")
return str(resp)

if "receipt" in low or "i paid" in low or "proof" in low:
msg.body("Please send a photo of your receipt here.")
return str(resp)

# NO DELIVERY / NO HOME SERVICE
if any(w in low for w in ["delivery", "do you deliver", "do you bring", "ship", "home service", "come to my house", "house call", "bring it to me"]):
msg.body("Sorry, we don't do delivery or home service. 🙏 Please visit the shop or book in-shop. Type 'book' to book, or 'where are you' for location.")
return str(resp)

if any(w in low for w in ["talk to human", "talk to owner", "talk to real person", "speak to human", "human please", "real person", "customer service"]):
send_to_owner(f"🚨 HUMAN REQUEST!\nCustomer {sender} wants to talk!\nSaid: '{incoming}'")
msg.body("Connecting you to owner now! They will reply shortly. Thank you!")
return str(resp)

if any(w in low for w in ["complaint", "not happy", "angry", "bad service", "disappointed", "upset", "you cheat", "scam"]):
complaints.append({"from": sender, "text": incoming, "date": str(date.today())})
save_file("complaints.json", complaints)
send_to_owner(f"⚠️ COMPLAINT!\nFrom: {sender}\nSaid: {incoming}")
msg.body("I'm so sorry! 😔 I sent your complaint to owner immediately. They will contact you and fix it.")
return str(resp)

if any(w in low for w in ["emergency", "urgent", "help me now"]):
send_to_owner(f"🚨 EMERGENCY from {sender}: {incoming}")
msg.body("Emergency sent to owner! They will call you now!")
return str(resp)

if any(w in low for w in ["where are you", "location", "address", "where is your shop"]):
my_shop = client_shops.get(sender, {})
msg.body(f"Our shop: {my_shop.get('detail', 'Please ask owner for location')}\nType 'hours' for opening hours.")
return str(resp)

if any(w in low for w in ["are you open", "open now", "when do you open", "closing time", "opening hours"]):
msg.body(f"Hours: {settings.get(sender, 'Open 9am - 8pm daily. Type: open 9am close 8pm to set yours')}\nType 'book' to book now!")
return str(resp)

if any(w in low for w in ["do you accept", "payment method", "how can i pay", "can i pay with", "pay with"]):
msg.body("We accept: Transfer, Cash, Card, USSD! 💳 Type: 'pay with transfer'. Send receipt photo after payment.")
return str(resp)

if low.startswith("pay with"):
msg.body(f"Perfect! Pay with {incoming[8:].strip()}. After payment, send receipt photo. Owner will confirm!")
return str(resp)

if any(w in low for w in ["refund", "i want my money back", "return"]):
send_to_owner(f"REFUND REQUEST from {sender}: {incoming}")
msg.body("Refund request sent to owner. They will review within 24 hours. Sorry for stress!")
return str(resp)

if any(w in low for w in ["discount", "promo", "any offer", "cheap", "reduce price", "last price"]):
msg.body("Yes! We have promos! 🎉 Use coupon: use coupon SAVE10 for 10% off. Loyalty: 100 points = free gift! Type 'points'.")
return str(resp)

if any(w in low for w in ["how long", "when will it be ready", "when is it ready", "how long will it take"]):
msg.body("Usually ready same day / 1-2 days depending on service! Owner will confirm exact time after you book. Type 'book'!")
return str(resp)

if any(w in low for w in ["vacancy", "i want to work", "hiring", "job"]):
send_to_owner(f"JOB REQUEST from {sender}: {incoming}")
msg.body("Thanks! We sent your request to owner.")
return str(resp)

if any(w in low for w in ["instagram", "tiktok", "facebook", "social media", "your handle"]):
msg.body("Follow us! 📱 Instagram / TikTok: Ask owner to set it with 'my shop is' + handle. Type 'menu'!")
return str(resp)

if any(w in low for w in ["order for someone", "for my friend", "for my sister", "for my mother", "gift for"]):
msg.body("Yes! You can order for someone else! 🎁 Type: book [service] for [person name, date].")
return str(resp)

if any(w in low for w in ["what do you sell", "what do you have", "show me", "menu", "catalogue", "catalog", "price list"]):
my_shop = client_shops.get(sender, {})
inv = inventory.get(sender, {})
out = f"MENU / CATALOGUE:\nShop: {my_shop.get('detail', 'Your Shop')}\nPrices: {my_shop.get('prices', 'Ask owner for price list')}\n"
if inv:
out += "In Stock:\n" + "\n".join([f"- {k.title()}: {v} left" for k, v in inv.items()])
msg.body(out + "\nType 'book' to order!")
return str(resp)

if any(w in low for w in ["cancel", "i want to cancel"]):
send_to_owner(f"CANCEL REQUEST from {sender}: {incoming}")
msg.body("Cancel request sent to owner. They will confirm. Hope you come back soon.")
return str(resp)

if any(w in low for w in ["reschedule", "change my booking", "move my booking", "change date"]):
send_to_owner(f"RESCHEDULE REQUEST from {sender}: {incoming}")
msg.body("Reschedule noted! Tell us new date: 'book [service] [new date]'. Owner will confirm.")
return str(resp)

if any(w in low for w in ["what did i book", "my booking", "my order", "forgot my booking", "check my booking"]):
my_bookings = [v for k, v in bookings.items() if sender in k]
if my_bookings:
msg.body("Your bookings:\n" + "\n".join(my_bookings))
else:
msg.body("No booking found. Type 'book [service] [date]'")
return str(resp)

if low.startswith("feedback "):
feedbacks.append({"from": sender, "text": incoming[9:], "date": str(date.today())})
save_file("feedbacks.json", feedbacks)
send_to_owner(f"FEEDBACK from {sender}: {incoming[9:]}")
msg.body("Thank you for feedback! ❤️ We appreciate you!")
return str(resp)

if low.startswith("waitlist "):
item = incoming[9:].strip()
waitlist.append({"item": item, "from": sender, "date": str(date.today())})
save_file("waitlist.json", waitlist)
send_to_owner(f"WAITLIST: {sender} wants {item}")
msg.body(f"Added to waitlist for {item}! We will notify you when it's back!")
return str(resp)

if low.startswith("my birthday is"):
birthday = incoming[15:].strip()
customers[sender]["birthday"] = birthday
save_file("customers.json", customers)
msg.body(f"Birthday saved: {birthday}! We will surprise you! 🎂")
return str(resp)

if low.startswith("my shop is") or low.startswith("setup shop") or low.startswith("my business is"):
client_shops[sender] = {"detail": incoming, "date": str(date.today())}
save_file("client_shops.json", client_shops)
msg.body(f"Perfect! Saved your shop\n{incoming}\nNow: add stock [product] [qty] OR my prices are [product price]\nType 'help shop'")
return str(resp)

if "my prices are" in low:
client_shops.setdefault(sender, {})["prices"] = incoming
save_file("client_shops.json", client_shops)
msg.body("Prices saved. Now: add stock [product] [number]")
return str(resp)

if low in ["help shop", "help"]:
msg.body(
"ALL COMMANDS:\n"
"- my shop is [name] / my prices are [price]\n"
"- add stock / stock / sell / best sellers / missing / restock\n"
"- book / cancel / reschedule / my booking\n"
"- invoice / coupon / points / note / debt / expense / profit\n"
"- remind me / add staff / goal / open / search\n"
"- refund / complaint / talk to human / feedback / waitlist / menu\n"
"- speak yoruba / igbo / hausa / pidgin / spanish / french / english\n"
"- Just chat like human! Ask me anything!"
)
return str(resp)

if low.startswith("add stock"):
try:
parts = incoming.split()
qty = int(parts[-1])
product = " ".join(parts[2:-1]).lower()
inv = inventory.get(sender, {})
inv[product] = inv.get(product, 0) + qty
inventory[sender] = inv
save_file("inventory.json", inventory)
msg.body(f"Added {product}: +{qty} = {inv[product]} in stock.")
except Exception:
msg.body("Use: add stock [product] [number]")
return str(resp)

if low in ["stock", "my stock", "inventory"]:
inv = inventory.get(sender, {})
if inv:
msg.body("YOUR STOCK:\n" + "\n".join([f"- {k.title()}: {v}" for k, v in inv.items()]))
else:
msg.body("No stock yet. Add: add stock braids 20")
return str(resp)

if low.startswith("sell ") or low.startswith("sold "):
try:
parts = incoming.split()
amount = int(parts[-1]) if parts[-1].isdigit() else 0
if parts[-1].isdigit():
product = " ".join(parts[1:-1]).lower()
else:
product = " ".join(parts[1:]).lower()
inv = inventory.get(sender, {})
if product in inv and inv[product] > 0:
inv[product] -= 1
inventory[sender] = inv
save_file("inventory.json", inventory)
sale_list = sales.get(sender, [])
sale_list.append({"product": product, "date": str(date.today()), "amount": amount})
sales[sender] = sale_list
save_file("sales.json", sales)
transactions.append({
"date": str(date.today()),
"from": sender,
"type": "SALE",
"detail": product,
"amount": amount
})
save_file("transactions.json", transactions)
points = loyalty.get(sender, 0) + 10
loyalty[sender] = points
save_file("loyalty.json", loyalty)
msg.body(f"Sold {product} for {amount} | Left: {inv[product]} | +10 points! Total: {points}")
send_to_owner(f"SALE: {product} for {amount} by {sender}")
else:
msg.body(f"{product} is out of stock")
except Exception:
msg.body("Use: sell [product] [price]")
return str(resp)

if low in ["best sellers", "best selling", "top sellers"]:
sale_list = sales.get(sender, [])
if not sale_list:
msg.body("No sales yet.")
else:
counter = Counter([x["product"] for x in sale_list])
msg.body("BEST SELLERS:\n" + "\n".join([f"{i + 1}. {k.title()} - sold {v}" for i, (k, v) in enumerate(counter.most_common(5))]))
return str(resp)

if low in ["what to buy again", "restock", "buy again"]:
inv = inventory.get(sender, {})
sale_list = sales.get(sender, [])
counter = Counter([x["product"] for x in sale_list])
low_stock = [k for k, v in inv.items() if v <= 3]
out = "BUY AGAIN:\n"
if low_stock:
out += "\n".join([f"- {k.title()}: only {inv[k]} left" for k in low_stock]) + "\n"
if counter:
out += "Best to restock:\n" + "\n".join([f"- {k.title()} - sold {v}" for k, v in counter.most_common(3)])
msg.body(out)
return str(resp)

if low in ["missing", "out of stock"]:
inv = inventory.get(sender, {})
missing_items = [k for k, v in inv.items() if v == 0]
if missing_items:
msg.body("MISSING:\n" + "\n".join([f"- {k.title()}" for k in missing_items]))
else:
msg.body("Nothing missing.")
return str(resp)

wants = any(w in low for w in ["want", "need", "get", "give me", "upgrade", "sign me", "subscribe", "pay for", "i wan"])
has_tier = any(w in low for w in ["premium", "vip", "basic", "pro", "gold", "plus"])
has_period = any(w in low for w in ["annual", "yearly", "year", "weekly", "week", "monthly", "month"])

if wants and (has_tier or has_period):
if "vip" in low or "gold" in low:
tier = "VIP"
elif "premium" in low or "pro" in low or "plus" in low:
tier = "PREMIUM"
else:
tier = "BASIC"

if any(w in low for w in ["us", "usa", "dollar", "$", "america"]):
country = "US"
else:
country = "NG"

if any(w in low for w in ["annual", "yearly", "year", "12 months"]):
period = "ANNUAL"
else:
period = "WEEKLY"

plan = f"{tier} {country} {period}"
if plan in PLANS:
pending[sender] = plan
save_file("pending.json", pending)
send_to_owner(
f"🔥 UPGRADE REQUEST 🔥\n"
f"Client: {sender}\n"
f"Wants: {plan} - {PLANS[plan]['price']}\n"
f"Said: '{incoming}'\n"
f"Ask for receipt. When paid, text me: approve"
)
msg.body(
f"Perfect! You want {plan} ({PLANS[plan]['price']}).\n"
f"Features: {PLANS[plan]['features']}\n\n"
f"Please send receipt after payment. Owner has been alerted!"
)
else:
msg.body(plans_text())
return str(resp)

if low == "upgrade":
msg.body(plans_text())
return str(resp)

if low.startswith("upgrade "):
plan = incoming[8:].strip().upper()
if plan in PLANS:
pending[sender] = plan
save_file("pending.json", pending)
send_to_owner(f"UPGRADE REQUEST Client: {sender} Wants: {plan}")
msg.body(f"Got it! {plan} ({PLANS[plan]['price']}). Send receipt after payment.")
else:
msg.body("No such plan.\n\n" + plans_text())
return str(resp)

if low.startswith("invoice "):
try:
parts = incoming.split()
amount = parts[-1]
product = " ".join(parts[1:-1])
number = "".join(random.choices(string.digits, k=6))
msg.body(f"INVOICE #{number}\nDate: {date.today()}\nItem: {product}\nAmount: {amount}\nThank you!")
except Exception:
msg.body("Use: invoice [product] [price]")
return str(resp)

if low.startswith("coupon "):
try:
parts = incoming.split()
coupons[parts[1].upper()] = parts[2]
save_file("coupons.json", coupons)
msg.body(f"Coupon created: {parts[1].upper()} = {parts[2]}% off!")
except Exception:
msg.body("Use: coupon SAVE10 10")
return str(resp)

if low.startswith("use coupon "):
code = incoming[11:].strip().upper()
if code in coupons:
msg.body(f"Coupon {code} applied! You get {coupons[code]}% off!")
else:
msg.body("Invalid coupon.")
return str(resp)

if low in ["points", "my points", "loyalty"]:
msg.body(f"You have {loyalty.get(sender, 0)} points! Every sale = 10 points. 100 points = free gift!")
return str(resp)

if low.startswith("note "):
notes.setdefault(sender, []).append({"text": incoming[5:], "date": str(date.today())})
save_file("notes.json", notes)
msg.body(f"Note saved: {incoming[5:]}")
return str(resp)

if low == "notes":
lst = notes.get(sender, [])
if lst:
msg.body("Your notes:\n" + "\n".join([f"- {n['text']}" for n in lst[-10:]]))
else:
msg.body("No notes yet.")
return str(resp)

if low.startswith("debt "):
try:
parts = incoming.split()
debts[" ".join(parts[1:-1]).lower()] = {
"amount": int(parts[-1]),
"date": str(date.today()),
"from": sender
}
save_file("debts.json", debts)
msg.body(f"Debt saved: {' '.join(parts[1:-1])} owes {parts[-1]}")
except Exception:
msg.body("Use: debt Mary 5000")
return str(resp)

if low == "debts":
if debts:
msg.body("Debts:\n" + "\n".join([f"- {k.title()}: {v['amount']}" for k, v in debts.items()]))
else:
msg.body("No debts.")
return str(resp)

if low.startswith("paid "):
name = incoming[5:].strip().lower()
if name in debts:
del debts[name]
save_file("debts.json", debts)
msg.body(f"{name.title()} has paid!")
else:
msg.body("No debt found.")
return str(resp)

if low.startswith("expense "):
try:
parts = incoming.split()
expenses.append({
"amount": int(parts[1]),
"item": " ".join(parts[2:]),
"date": str(date.today()),
"from": sender
})
save_file("expenses.json", expenses)
msg.body(f"Expense saved: {' '.join(parts[2:])} = {parts[1]}")
except Exception:
msg.body("Use: expense 5000 fuel")
return str(resp)

if low in ["expenses", "my expenses"]:
my_expenses = [e for e in expenses if e.get("from") == sender]
if my_expenses:
msg.body(
f"Expenses: {sum(int(e.get('amount', 0)) for e in my_expenses)}\n"
+ "\n".join([f"- {e['item']}: {e['amount']}" for e in my_expenses[-10:]])
)
else:
msg.body("No expenses.")
return str(resp)

if low == "profit":
my_sales = sum(int(t.get("amount", 0)) for t in transactions if t.get("from") == sender and t.get("type") == "SALE")
my_exp = sum(int(e.get("amount", 0)) for e in expenses if e.get("from") == sender)
msg.body(f"PROFIT:\nSales: {my_sales}\nExpenses: {my_exp}\nProfit: {my_sales - my_exp}")
return str(resp)

if low.startswith("remind me "):
reminders.append({"text": incoming[10:], "date": str(date.today()), "from": sender, "sent": False})
save_file("reminders.json", reminders)
msg.body(f"Reminder saved: {incoming[10:]}")
return str(resp)

if low == "reminders":
my_reminders = [r for r in reminders if r.get("from") == sender]
if my_reminders:
msg.body("Reminders:\n" + "\n".join([f"- {r['text']}" for r in my_reminders]))
else:
msg.body("No reminders.")
return str(resp)

if low.startswith("add staff "):
staff[incoming[10:].strip().lower()] = {"name": incoming[10:].strip(), "date": str(date.today())}
save_file("staff.json", staff)
msg.body(f"Staff added: {incoming[10:].strip()}")
return str(resp)

if low == "staff":
if staff:
msg.body("Staff:\n" + "\n".join([f"- {v['name']}" for v in staff.values()]))
else:
msg.body("No staff.")
return str(resp)

if low.startswith("goal "):
try:
goals[sender] = int(incoming.split()[1])
save_file("goals.json", goals)
msg.body(f"Goal set: {incoming.split()[1]}!")
except Exception:
msg.body("Use: goal 100000")
return str(resp)

if low in ["goal status", "my goal"]:
goal = goals.get(sender, 0)
if goal:
made = sum(int(t.get("amount", 0)) for t in transactions if t.get("from") == sender and t.get("type") == "SALE")
msg.body(f"Goal: {goal} | Made: {made} | {int(made / goal * 100)}% done!")
else:
msg.body("No goal. Type: goal 100000")
return str(resp)

if low.startswith("open ") or low.startswith("close "):
settings[sender] = incoming
save_file("settings.json", settings)
msg.body(f"Hours saved: {incoming}")
return str(resp)

if low == "hours":
msg.body(f"Your hours: {settings.get(sender, 'Not set. Type: open 9am close 8pm')}")
return str(resp)

if low.startswith("search "):
query = incoming[7:].strip().lower()
inv = inventory.get(sender, {})
found = [f"{k.title()}: {v}" for k, v in inv.items() if query in k]
if found:
msg.body("Found:\n" + "\n".join(found))
else:
msg.body(f"No '{query}' found.")
return str(resp)

if "price" in low or "how much" in low:
my_shop = client_shops.get(sender, {})
if my_shop.get("prices"):
msg.body(f"Your shop prices:\n{my_shop['prices']}\nType 'book' to book.")
else:
msg.body(f"Are you NG or US? Reply NG or US (Plan: {shops.get('plan')} - {days_left} days left)")
return str(resp)

if low in ["ng", "us"]:
msg.body("Got it! Now: my shop is [Name, Type, Location]")
return str(resp)

if "book" in low:
bookings[sender + " - " + str(date.today())] = incoming
save_file("bookings.json", bookings)
transactions.append({
"date": str(date.today()),
"from": sender,
"type": "BOOKING",
"detail": incoming
})
save_file("transactions.json", transactions)
send_to_owner("NEW BOOKING from " + sender + ": " + incoming)
msg.body("Booking received! Sent to owner.")
return str(resp)

if any(w in low for w in ["hi", "hello", "hey", "hola", "bonjour", "sannu", "ndewo", "how far"]):
msg.body(
f"Hi! Welcome! I work for ANY shop - hair, food, clothes, nails, boutique, anything.\n\n"
f"Setup: my shop is [Name, Type, Location]\n"
f"Then: my prices are [product price]\n"
f"Then: add stock [product] [qty]\n"
f"Type 'help shop' for ALL features. Plan: {shops.get('plan')} - {days_left} days left."
)
return str(resp)

# HUMAN AI FALLBACK - ANY RANDOM QUESTION
msg.body(human_ai(incoming, client_shops.get(sender, {})))
return str(resp)

@app.route("/", methods=["GET"])
def home():
return "Dave's AI is Live - ULTIMATE PERFECT VERSION!"

if __name__ == "__main__":
port = int(os.environ.get("PORT", 5000))
app.run(host="0.0.0.0", port=port)
