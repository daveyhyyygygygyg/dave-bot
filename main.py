from flask import Flask, request, jsonify
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client
import os, json, threading, time
from datetime import datetime, date, timedelta
from collections import Counter

app = Flask(__name__)
OWNER_NUMBER = "+19038642858"
TWILIO_NUMBER = "whatsapp:++1 737 258 3742"
TRIAL_DAYS = 30

PLANS = {
"BASIC NG WEEKLY": {"price": "₦5,000/week", "features": "prices + booking + stock tracking"},
"PREMIUM NG WEEKLY": {"price": "₦10,000/week", "features": "prices + booking + stock + auto-replies + owner alerts + best sellers"},
"VIP NG WEEKLY": {"price": "₦20,000/week", "features": "everything + VIP priority + custom menu + 2 staff + monthly report + restock alerts"},
"BASIC NG ANNUAL": {"price": "₦200,000/year", "features": "prices + booking + stock tracking for 1 year"},
"PREMIUM NG ANNUAL": {"price": "₦400,000/year", "features": "prices + booking + stock + auto-replies + best sellers for 1 year"},
"VIP NG ANNUAL": {"price": "₦700,000/year", "features": "everything + VIP + custom menu + monthly report for 1 year"},
"BASIC US WEEKLY": {"price": "$10/week", "features": "prices + booking + stock tracking"},
"PREMIUM US WEEKLY": {"price": "$20/week", "features": "prices + booking + stock + auto-replies + best sellers"},
"VIP US WEEKLY": {"price": "$40/week", "features": "everything + VIP priority + custom menu + monthly report"},
"BASIC US ANNUAL": {"price": "$400/year", "features": "prices + booking + stock for 1 year"},
"PREMIUM US ANNUAL": {"price": "$800/year", "features": "prices + booking + stock + best sellers for 1 year"},
"VIP US ANNUAL": {"price": "$1,500/year", "features": "everything + VIP + monthly report for 1 year"},
}

LANG = {
"english": {"hi": "Hi! 👋 Welcome! I work for ANY shop - hair, food, clothes, nails, boutique, anything.", "stock_title": "📦 YOUR STOCK:", "best": "🔥 BEST SELLERS:", "missing": "❌ MISSING / OUT OF STOCK:", "restock": "🛒 BUY AGAIN / RESTOCK:", "booking_ok": "Booking received! ✅ Sent to owner.", "receipt_ok": "Receipt received! ✅ Sent to owner. They will confirm soon.", "help": "Type 'help shop' to see everything."},
"pidgin": {"hi": "How far! 👋 Welcome! I fit work for any shop - hair, food, clothes, nails, boutique, anything.", "stock_title": "📦 YOUR MARKET:", "best": "🔥 BEST SELLERS:", "missing": "❌ WETIN DON FINISH:", "restock": "🛒 BUY AGAIN:", "booking_ok": "Booking don enter! ✅ I don send am to owner.", "receipt_ok": "Receipt don enter! ✅ I don send am to owner.", "help": "Type 'help shop' make you see everything."},
"yoruba": {"hi": "Ẹ n lẹ! 👋 Kaabo! Mo le ṣiṣẹ fun ile itaja eyikeyi - irun, ounjẹ, aṣọ, eekanna, ohunkohun.", "stock_title": "📦 ỌJA RẸ:", "best": "🔥 OHUN TI O TA JU:", "missing": "❌ OHUN TI KO SI:", "restock": "🛒 RA LẸẸKANSI:", "booking_ok": "A ti gba booking! ✅ Mo ti fi ranṣẹ si owner.", "receipt_ok": "A ti gba receipt! ✅ Mo ti fi ranṣẹ si owner.", "help": "Kọ 'help shop' lati ri gbogbo."},
"igbo": {"hi": "Ndewo! 👋 Nnọọ! Enwere m ike ịrụ ọrụ maka ụlọ ahịa ọ bụla - ntutu, nri, uwe, ntu, ihe ọ bụla.", "stock_title": "📦 NGWAAHỊA GỊ:", "best": "🔥 IHE KACHA ERE:", "missing": "❌ IHE NA-EFUGHỊ:", "restock": "🛒 ZỤTA ỌZỌ:", "booking_ok": "Anatala booking! ✅ Ezigaara m ya onye nwe ya.", "receipt_ok": "Anatala receipt! ✅ Ezigaara m ya onye nwe ya.", "help": "Pịnye 'help shop' ka ị hụ ihe niile."},
"hausa": {"hi": "Sannu! 👋 Barka da zuwa! Zan iya aiki ga kowace shago - gashi, abinci, tufafi, ƙusa, komai.", "stock_title": "📦 KAYAN KA:", "best": "🔥 MAFI SAYARWA:", "missing": "❌ ABIN DA YA ƘARE:", "restock": "🛒 SIYA SAKE:", "booking_ok": "An karɓi booking! ✅ Na aika wa mai shi.", "receipt_ok": "An karɓi receipt! ✅ Na aika wa mai shi.", "help": "Rubuta 'help shop' don ganin komai."},
"spanish": {"hi": "¡Hola! 👋 ¡Bienvenido! Puedo trabajar para cualquier tienda - cabello, comida, ropa, uñas, boutique, todo.", "stock_title": "📦 TU INVENTARIO:", "best": "🔥 MÁS VENDIDOS:", "missing": "❌ AGOTADO:", "restock": "🛒 COMPRAR DE NUEVO:", "booking_ok": "¡Reserva recibida! ✅ Enviada al dueño.", "receipt_ok": "¡Recibo recibido! ✅ Enviado al dueño.", "help": "Escribe 'help shop' para ver todo."},
"french": {"hi": "Salut! 👋 Bienvenue! Je peux travailler pour n'importe quel magasin - cheveux, nourriture, vêtements, ongles, boutique, tout.", "stock_title": "📦 TON STOCK:", "best": "🔥 MEILLEURES VENTES:", "missing": "❌ RUPTURE DE STOCK:", "restock": "🛒 RACHETER:", "booking_ok": "Réservation reçue! ✅ Envoyée au propriétaire.", "receipt_ok": "Reçu reçu! ✅ Envoyé au propriétaire.", "help": "Tape 'help shop' pour tout voir."},
}

def detect_lang(text):
t = text.lower()
if any(w in t for w in ["ẹ n lẹ", "bawo", "ṣe", "e nle"]): return "yoruba"
if any(w in t for w in ["ndewo", "kedu", "daalụ", "nnoo"]): return "igbo"
if any(w in t for w in ["sannu", "ina kwana", "na gode", "yaya"]): return "hausa"
if any(w in t for w in ["how far", "abeg", "wahala", "na wa", "wetin"]): return "pidgin"
if any(w in t for w in ["hola", "gracias", "cuánto", "cuanto", "precio"]): return "spanish"
if any(w in t for w in ["bonjour", "merci", "combien", "prix", "salut"]): return "french"
return "english"

def load_file(name, default=None):
if default is None:
default = {} if name != "transactions.json" else []
if not os.path.exists(name):
return default
try:
with open(name) as f: return json.load(f)
except Exception:
return default

def save_file(name, data):
with open(name, "w") as f: json.dump(data, f)
return True

def send_to_owner(text):
try:
client = Client(os.environ.get("TWILIO_SID"), os.environ.get("TWILIO_TOKEN"))
client.messages.create(from_=TWILIO_NUMBER, to="whatsapp:" + OWNER_NUMBER, body=text)
except Exception: pass
return True

def plans_text():
out = "Choose your plan:\n"
for k, v in PLANS.items(): out += f"- {k} - {v['price']} ({v['features']})\n"
out += "\nSay: 'I want premium plan' or 'I want VIP annual'"
return out

def trial_info():
shops = load_file("shops.json")
if "trial_start" not in shops:
shops["trial_start"] = str(date.today()); shops["paid"] = False; shops["plan"] = "FREE TRIAL"
save_file("shops.json", shops)
if shops.get("paid") and shops.get("paid_until"):
try:
until = datetime.strptime(shops["paid_until"], "%Y-%m-%d").date()
days_left = (until - date.today()).days
return shops, TRIAL_DAYS - days_left, days_left
except Exception: pass
start = datetime.strptime(shops["trial_start"], "%Y-%m-%d").date()
days_used = (date.today() - start).days
return shops, days_used, TRIAL_DAYS - days_used

def send_daily_report():
today = str(date.today())
transactions = load_file("transactions.json", [])
if not isinstance(transactions, list): transactions = []
bookings = load_file("bookings.json", {}); customers = load_file("customers.json", {}); inventory = load_file("inventory.json", {})
today_trans = [t for t in transactions if t.get("date") == today]
today_sales = [t for t in today_trans if t.get("type") == "SALE"]
today_bookings = [t for t in today_trans if t.get("type") == "BOOKING"]
today_receipts = [t for t in today_trans if t.get("type") == "RECEIPT"]
today_money = sum(int(t.get("amount", 0)) for t in today_sales)
best_text = f"{Counter([t.get('detail') for t in today_sales]).most_common(1)[0][0].title()} - sold {Counter([t.get('detail') for t in today_sales]).most_common(1)[0][1]} today" if today_sales else "No sales today"
low_list = []; missing_list = []
for shop_inv in inventory.values():
if not isinstance(shop_inv, dict): continue
for k, v in shop_inv.items():
if v == 0: missing_list.append(k.title())
elif v <= 3: low_list.append(f"{k.title()} ({v} left)")
send_to_owner(f"""📊 DAILY REPORT - {today}
Plan: {load_file('shops.json', {}).get('plan', 'FREE TRIAL')}
Today: Sales {len(today_sales)} | Money today: {today_money} | Bookings {len(today_bookings)} | Receipts {len(today_receipts)}
🔥 Best seller today: {best_text}
📦 Low stock: {', '.join(low_list) if low_list else 'None ✅'}
❌ Missing: {', '.join(missing_list) if missing_list else 'None ✅'}
Total: Customers {len(customers)} | Bookings {len(bookings)} | Transactions {len(transactions)}""")

def send_weekly_report():
today = date.today(); week_start = today - timedelta(days=today.weekday())
transactions = load_file("transactions.json", [])
if not isinstance(transactions, list): transactions = []
customers = load_file("customers.json", {})
week_trans = []; total_money = 0
for t in transactions:
try:
d = datetime.strptime(t.get("date"), "%Y-%m-%d").date()
if week_start <= d <= today and t.get("type") == "SALE":
week_trans.append(t); total_money += int(t.get("amount", 0))
except Exception: pass
best_text = f"{Counter([t.get('detail') for t in week_trans]).most_common(1)[0][0].title()} - sold {Counter([t.get('detail') for t in week_trans]).most_common(1)[0][1]} times" if week_trans else "No sales this week"
per_day = {}
for t in week_trans: per_day[t.get("date")] = per_day.get(t.get("date"), 0) + int(t.get("amount", 0))
per_day_text = "\n".join([f"- {k}: {v}" for k, v in sorted(per_day.items())]) if per_day else "No money yet"
send_to_owner(f"""💰 WEEKLY MONEY REPORT
{week_start} to {today}
💵 TOTAL MONEY MADE THIS WEEK: {total_money}
🧾 Total sales: {len(week_trans)}
📅 Money per day:\n{per_day_text}
🔥 Best seller this week: {best_text}
👥 Total customers: {len(customers)} | Transactions: {len(transactions)}""")

def daily_report_loop():
sent_daily = ""; sent_weekly = ""
while True:
now = datetime.now()
if now.hour == 20 and now.minute == 0 and sent_daily != str(date.today()):
try: send_daily_report(); sent_daily = str(date.today())
except Exception: pass
if now.weekday() == 6 and sent_weekly != str(date.today()):
try: send_weekly_report(); sent_weekly = str(date.today())
except Exception: pass
time.sleep(50)
threading.Thread(target=daily_report_loop, daemon=True).start()

@app.route("/whatsapp", methods=["POST"])
def whatsapp():
incoming = request.values.get("Body", "").strip()
sender = request.values.get("From", "")
media_url = request.values.get("MediaUrl0", "")
low = incoming.lower()
resp = MessagingResponse(); msg = resp.message()
shops, days_used, days_left = trial_info()
pending = load_file("pending.json"); bookings = load_file("bookings.json"); customers = load_file("customers.json")
transactions = load_file("transactions.json")
if not isinstance(transactions, list): transactions = []
client_shops = load_file("client_shops.json"); inventory = load_file("inventory.json"); sales = load_file("sales.json")

user_lang = detect_lang(incoming)
if "speak yoruba" in low or low.startswith("yoruba"): user_lang = "yoruba"
if "speak igbo" in low: user_lang = "igbo"
if "speak hausa" in low: user_lang = "hausa"
if "speak pidgin" in low: user_lang = "pidgin"
if "speak spanish" in low or "habla" in low: user_lang = "spanish"
if "speak french" in low or "parle" in low: user_lang = "french"
if "speak english" in low: user_lang = "english"
T = LANG.get(user_lang, LANG["english"])

if sender not in customers:
customers[sender] = {"first_seen": str(date.today()), "lang": user_lang}
save_file("customers.json", customers)
else:
if user_lang != "english":
customers[sender]["lang"] = user_lang; save_file("customers.json", customers)
else:
user_lang = customers[sender].get("lang", "english"); T = LANG.get(user_lang, LANG["english"])
if sender in customers:
customers[sender]["last_seen"] = str(date.today()); save_file("customers.json", customers)

if sender == "whatsapp:" + OWNER_NUMBER:
if "how many customers" in low or low == "customers":
msg.body(f"You have {len(customers)} customers.\n" + "\n".join(list(customers.keys())[:20])); return str(resp)
if "how many transactions" in low or low == "transactions":
out = f"You have {len(transactions)} transactions.\nLast 5:\n"
for t in transactions[-5:]: out += f"- {t.get('date')} {t.get('from')} {t.get('type')} {t.get('detail')} {t.get('amount', '')}\n"
msg.body(out); return str(resp)
if low == "stats" or "how is business" in low:
myshops = load_file("myshops.json", [])
if not isinstance(myshops, list): myshops = []
msg.body(f"📊 BUSINESS:\nPlan: {shops.get('plan')}\nDays left: {days_left}\nCustomers: {len(customers)}\nBookings: {len(bookings)}\nTransactions: {len(transactions)}\nShops saved: {len(myshops)}\nPending: {len(pending)}"); return str(resp)
if low in ["daily report", "send report"]:
send_daily_report(); msg.body("Daily report sent ✅ Check WhatsApp."); return str(resp)
if low in ["weekly report", "money this week", "how much money", "how much did i make", "money made"]:
send_weekly_report(); msg.body("Weekly money report sent ✅ Check WhatsApp."); return str(resp)
if low.startswith("save shop"):
name = incoming[9:].strip(); lst = load_file("myshops.json", [])
if not isinstance(lst, list): lst = []
lst.append({"name": name, "date": str(date.today())}); save_file("myshops.json", lst)
msg.body(f"Saved ✅ Shop #{len(lst)}: {name}\nTotal shops: {len(lst)}"); return str(resp)
if low in ["my shops", "list shops", "how many shops"]:
lst = load_file("myshops.json", [])
if not isinstance(lst, list): lst = []
if not lst: msg.body("0 shops yet. Text: save shop [Name]")
else: msg.body(f"You have {len(lst)} shops:\n" + "\n".join([f"{i+1}. {s.get('name')} - {s.get('date')}" for i, s in enumerate(lst)]))
return str(resp)
if low.startswith("approve"):
if pending:
last = list(pending.keys())[-1]; plan = pending[last]
shops["plan"] = plan; shops["paid"] = True; shops["paid_until"] = str(date.today() + timedelta(days=365 if "ANNUAL" in plan else 7)); shops["trial_start"] = str(date.today())
save_file("shops.json", shops)
transactions.append({"date": str(date.today()), "from": last, "type": "APPROVED", "detail": plan}); save_file("transactions.json", transactions)
send_to_owner(f"Approved ✅ {last} now on {plan}"); msg.body(f"Approved ✅ Client now on {plan}")
else: msg.body("No pending upgrades.")
return str(resp)
if low.startswith("extend"):
shops["trial_start"] = str(date.today()); shops["paid"] = False; save_file("shops.json", shops); msg.body("Extended ✅ New 7-day trial started today."); return str(resp)
if low.startswith("status"):
msg.body(f"Plan: {shops.get('plan')} | {days_used} used, {days_left} left | Customers: {len(customers)} | Transactions: {len(transactions)}"); return str(resp)

if days_left < 0:
msg.body("Your 7-day trial / plan has ended.\n\n" + plans_text()); return str(resp)

if media_url:
transactions.append({"date": str(date.today()), "from": sender, "type": "RECEIPT", "detail": incoming or "receipt image", "media": media_url}); save_file("transactions.json", transactions)
send_to_owner(f"🧾 NEW RECEIPT!\nFrom: {sender}\nSaid: {incoming}\nTotal: {len(transactions)}\n👉 Check photo above.\nIf real, text me: approve")
msg.body(T["receipt_ok"]); return str(resp)
if "receipt" in low or "i paid" in low or "i have paid" in low or "proof" in low:
msg.body("Please send a photo / screenshot of your receipt here 📸 I will forward it to owner immediately."); return str(resp)

if low.startswith("my shop is") or low.startswith("my shop:") or low.startswith("setup shop") or low.startswith("my business is"):
client_shops[sender] = {"detail": incoming, "date": str(date.today())}; save_file("client_shops.json", client_shops)
msg.body(f"Perfect! Saved your shop ✅\n{incoming}\n\nNow: add stock [product] [qty] OR my prices are [product price]\nType 'help shop'"); return str(resp)
if "my prices are" in low or "my price list" in low:
client_shops.setdefault(sender, {})["prices"] = incoming; save_file("client_shops.json", client_shops)
msg.body("Prices saved ✅ Now add stock: add stock [product] [number]"); return str(resp)
if low == "help shop" or low == "shop help":
msg.body(f"🏪 SHOP COMMANDS ({user_lang}):\n- my shop is [name, type, location]\n- my prices are [product price]\n- add stock [product] [qty]\n- stock\n- sell [product] [price]\n- best sellers\n- what to buy again\n- missing\n- book [name, service, date]\n- speak yoruba / igbo / hausa / pidgin / spanish / french / english\n- price / upgrade / receipt"); return str(resp)

if low.startswith("add stock"):
try:
parts = incoming.split(); qty = int(parts[-1]); product = " ".join(parts[2:-1]).lower()
inv = inventory.get(sender, {}); inv[product] = inv.get(product, 0) + qty; inventory[sender] = inv; save_file("inventory.json", inventory)
msg.body(f"Added ✅ {product}: +{qty} = {inv[product]} in stock.")
except Exception: msg.body("Use: add stock [product] [number]\nExample: add stock braids 20")
return str(resp)
if low in ["stock", "my stock", "how much in stock", "inventory"]:
inv = inventory.get(sender, {})
if not inv: msg.body("No stock yet. Add: add stock braids 20")
else: msg.body(T["stock_title"] + "\n" + "\n".join([f"- {k.title()}: {v}" for k, v in inv.items()]))
return str(resp)
if low.startswith("sell ") or low.startswith("sold "):
try:
parts = incoming.split()
if parts[-1].isdigit(): amount = int(parts[-1]); product = " ".join(parts[1:-1]).lower()
else: amount = 0; product = " ".join(parts[1:]).lower()
inv = inventory.get(sender, {})
if product in inv and inv[product] > 0:
inv[product] -= 1; inventory[sender] = inv; save_file("inventory.json", inventory)
s = sales.get(sender, []); s.append({"product": product, "date": str(date.today()), "amount": amount}); sales[sender] = s; save_file("sales.json", sales)
transactions.append({"date": str(date.today()), "from": sender, "type": "SALE", "detail": product, "amount": amount}); save_file("transactions.json", transactions)
msg.body(f"Sold ✅ {product} for {amount} | Left: {inv[product]} in stock.")
else: msg.body(f"{product} is out of stock ❌")
except Exception: msg.body("Use: sell [product] [price]\nExample: sell braids 15000")
return str(resp)
if low in ["best sellers", "best selling", "top sellers", "what sells most"]:
s = sales.get(sender, [])
if not s: msg.body("No sales yet. Type: sell [product] [price]")
else:
c = Counter([x["product"] for x in s])
msg.body(T["best"] + "\n" + "\n".join([f"{i+1}. {k.title()} - sold {v} times" for i, (k, v) in enumerate(c.most_common(5))]))
return str(resp)
if low in ["what to buy again", "what should i buy again", "restock", "what to restock", "buy again"]:
inv = inventory.get(sender, {}); s = sales.get(sender, []); c = Counter([x["product"] for x in s]); low_stock = [k for k, v in inv.items() if v <= 3]
out = T["restock"] + "\n"
if low_stock: out += "Low stock:\n" + "\n".join([f"- {k.title()}: only {inv[k]} left" for k in low_stock]) + "\n"
if c: out += "Best sellers to restock:\n" + "\n".join([f"- {k.title()} - sold {v}" for k, v in c.most_common(3)])
if not low_stock and not c: out += "Nothing to restock yet."
msg.body(out); return str(resp)
if low in ["missing", "out of stock", "anything missing", "what is missing"]:
inv = inventory.get(sender, {}); missing = [k for k, v in inv.items() if v == 0]
if not missing: msg.body("Nothing missing ✅ All products have stock.")
else: msg.body(T["missing"] + "\n" + "\n".join([f"- {k.title()}" for k in missing]))
return str(resp)

if ("want" in low or "need" in low or "get" in low) and ("premium" in low or "vip" in low or "basic" in low or "annual" in low):
tier = "VIP" if "vip" in low else "PREMIUM" if "premium" in low else "BASIC"
country = "US" if "us" in low or "usa" in low or "dollar" in low or "$" in low else "NG"
period = "ANNUAL" if "annual" in low or "year" in low else "WEEKLY"
plan = f"{tier} {country} {period}"
if plan in PLANS:
pending[sender] = plan; save_file("pending.json", pending)
send_to_owner(f"🔔 UPGRADE REQUEST\nClient: {sender}\nWants: {plan} - {PLANS[plan]['price']}\nSaid: '{incoming}'\nAsk for receipt 📸\nWhen paid, text me: approve")
msg.body(f"Perfect! You want {plan} ({PLANS[plan]['price']}).\nFeatures: {PLANS[plan]['features']}\n\nPlease send receipt 📸 after payment.")
else: msg.body(plans_text())
return str(resp)
if low == "upgrade": msg.body(plans_text()); return str(resp)
if low.startswith("upgrade "):
plan = incoming[8:].strip().upper()
if plan in PLANS:
pending[sender] = plan; save_file("pending.json", pending); send_to_owner(f"🔔 UPGRADE REQUEST Client: {sender} Wants: {plan}")
msg.body(f"Got it! {plan} ({PLANS[plan]['price']}). Send receipt 📸 after payment.")
else: msg.body("No such plan.\n\n" + plans_text())
return str(resp)

if "price" in low or "how much" in low or "cuánto" in low or "combien" in low or "nawa" in low:
my = client_shops.get(sender, {})
if my.get("prices"): msg.body(f"Your shop prices:\n{my['prices']}\nType 'book' to book.")
else: msg.body(f"Are you NG or US? Reply NG or US (Plan: {shops.get('plan')} - {days_left} days left)")
return str(resp)
if low in ["ng", "us"]:
msg.body("Got it! Now: my shop is [Name, Type, Location]"); return str(resp)
if "book" in low:
bookings[sender + " - " + str(date.today())] = incoming; save_file("bookings.json", bookings)
transactions.append({"date": str(date.today()), "from": sender, "type": "BOOKING", "detail": incoming}); save_file("transactions.json", transactions)
send_to_owner("NEW BOOKING from " + sender + ": " + incoming)
msg.body(T["booking_ok"]); return str(resp)
if "hi" in low or "hello" in low or "hey" in low or "hola" in low or "bonjour" in low or "sannu" in low or "ndewo" in low or "how far" in low:
msg.body(f"{T['hi']}\n\nSetup: my shop is [Name, Type, Location]\nThen: my prices are [product price]\nThen: add stock [product] [qty]\nType 'help shop'. Plan: {shops.get('plan')} - {days_left} days left.\nSpeak: speak yoruba / igbo / hausa / pidgin / spanish / french / english")
return str(resp)
msg.body(f"Hi! {T['help']} Or 'price', 'book', 'upgrade'.")
return str(resp)

@app.route("/", methods=["GET"])
def home():
return "Dave's AI is Live!"

if __name__ == "__main__":
port = int(os.environ.get("PORT", 5000))
app.run(host="0.0.0.0", port=port)

