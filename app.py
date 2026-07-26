import os
import re
import requests
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text, func
from werkzeug.utils import secure_filename
import barcode
from barcode.writer import ImageWriter
from pyzbar.pyzbar import decode
from PIL import Image

app = Flask(__name__)
app.secret_key = "mini_store_secret_key" 
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///store.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['BARCODE_FOLDER'] = 'static/barcodes'

# ==========================================
# TELEGRAM BOT CONFIGURATION
# ==========================================
TELEGRAM_BOT_TOKEN = "8964097122:AAFtOw4VrM0FBgvKg22LVQ_D_QbrP0YMeL4"
TELEGRAM_CHAT_ID = "-1003269373502"
LOW_STOCK_THRESHOLD = 5

def send_telegram_alert(message):
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "YOUR_TELEGRAM_CHAT_ID_HERE":
        return 
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, json=payload, timeout=5)
    except Exception as e:
        print(f"Telegram Alert Failed: {e}")

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['BARCODE_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)

# ==========================================
# DATABASE MODELS
# ==========================================
class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_code = db.Column(db.String(100), unique=True, nullable=False)
    item_name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100))
    shelf_location = db.Column(db.String(100))
    price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    image_file = db.Column(db.String(200))
    description = db.Column(db.String(500), default="No description provided.")
    how_to_use = db.Column(db.String(500), default="No usage instructions provided.")

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    total_amount = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.now)
    items = db.relationship('OrderItem', backref='order', lazy=True)

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    item_name = db.Column(db.String(200), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)

with app.app_context():
    db.create_all()
    inspector = inspect(db.engine)
    if inspector.has_table('item'):
        existing_columns = [col['name'] for col in inspector.get_columns('item')]
        with db.engine.connect() as conn:
            if 'description' not in existing_columns:
                conn.execute(text("ALTER TABLE item ADD COLUMN description VARCHAR(500) DEFAULT 'No description provided.'"))
            if 'how_to_use' not in existing_columns:
                conn.execute(text("ALTER TABLE item ADD COLUMN how_to_use VARCHAR(500) DEFAULT 'No usage instructions provided.'"))
            conn.commit()

def generate_barcode(code_string, save_path):
    os.makedirs(save_path, exist_ok=True)
    code128 = barcode.get_barcode_class('code128')
    my_barcode = code128(code_string, writer=ImageWriter())
    file_path = os.path.join(save_path, code_string)
    return my_barcode.save(file_path)

# ==========================================
# ADMIN DASHBOARD
# ==========================================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/owner', methods=['GET'])
def owner_dashboard():
    search_query = request.args.get('search', '')
    if search_query:
        items = Item.query.filter(
            (Item.item_code.contains(search_query)) |
            (Item.item_name.contains(search_query)) |
            (Item.category.contains(search_query))
        ).all()
    else:
        items = Item.query.all()

    today = datetime.today()
    start_of_week = today - timedelta(days=today.weekday())
    start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)
    
    recent_orders = Order.query.order_by(Order.timestamp.desc()).limit(20).all()
    weekly_sales = {0:0, 1:0, 2:0, 3:0, 4:0, 5:0, 6:0}
    orders_this_week = Order.query.filter(Order.timestamp >= start_of_week).all()
    for o in orders_this_week:
        day_index = o.timestamp.weekday()
        weekly_sales[day_index] += o.total_amount

    return render_template('owner_dashboard.html', items=items, search_query=search_query, orders=recent_orders, weekly_sales=weekly_sales)

@app.route('/owner/register', methods=['POST'])
def register_item():
    raw_code = request.form.get('item_code').strip()
    item_code = f"ITEM-{raw_code.upper()}" if len(raw_code) < 6 else raw_code.upper()
    if Item.query.filter_by(item_code=item_code).first():
        flash("ဤ Item Code ဖြင့် ပစ္စည်းစာရင်းသွင်းပြီးဖြစ်ပါသည်။", "error")
        return redirect(url_for('owner_dashboard'))

    image_file = request.files.get('image_file')
    image_path = None
    if image_file and image_file.filename != '':
        filename = secure_filename(image_file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        image_file.save(filepath)
        image_path = f"static/uploads/{filename}"

    try:
        generate_barcode(item_code, app.config['BARCODE_FOLDER'])
    except: pass

    new_item = Item(
        item_code=item_code, item_name=request.form.get('item_name'),
        category=request.form.get('category'), shelf_location=request.form.get('shelf_location'),
        price=float(request.form.get('price', 0)), quantity=int(request.form.get('quantity', 0)),
        description=request.form.get('description', 'No description provided.'),
        how_to_use=request.form.get('how_to_use', 'No usage instructions provided.'),
        image_file=image_path
    )
    db.session.add(new_item)
    db.session.commit()
    flash("ကုန်ပစ္စည်းအသစ် အောင်မြင်စွာ ထည့်သွင်းပြီးပါပြီ။", "success")
    return redirect(url_for('owner_dashboard'))

@app.route('/owner/update/<int:id>', methods=['GET', 'POST'])
def update_item(id):
    item = db.session.get(Item, id)
    if not item: return "Item not found", 404
    if request.method == 'POST':
        raw_code = request.form.get('item_code').strip()
        new_item_code = f"ITEM-{raw_code.upper()}" if len(raw_code) < 6 else raw_code.upper()
        if item.item_code != new_item_code:
            try:
                generate_barcode(new_item_code, app.config['BARCODE_FOLDER'])
            except: pass
        item.item_code = new_item_code
        item.item_name = request.form.get('item_name')
        item.category = request.form.get('category')
        item.shelf_location = request.form.get('shelf_location')
        item.price = float(request.form.get('price', 0))
        item.quantity = int(request.form.get('quantity', 0))
        item.description = request.form.get('description', item.description)
        item.how_to_use = request.form.get('how_to_use', item.how_to_use)
        
        image_file = request.files.get('image_file')
        if image_file and image_file.filename != '':
            filename = secure_filename(image_file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(filepath)
            item.image_file = f"static/uploads/{filename}"
            
        db.session.commit()
        flash("ကုန်ပစ္စည်းအချက်အလက် ပြင်ဆင်မှု အောင်မြင်ပါသည်။", "success")
        return redirect(url_for('owner_dashboard'))
    return render_template('update.html', item=item)

@app.route('/owner/delete/<int:id>', methods=['POST'])
def delete_item(id):
    item = db.session.get(Item, id)
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("ကုန်ပစ္စည်းကို စာရင်းမှ ပယ်ဖျက်လိုက်ပါပြီ။", "success")
    return redirect(url_for('owner_dashboard'))

@app.route('/search/barcode-upload', methods=['POST'])
def barcode_upload():
    if 'image_file' not in request.files:
        return jsonify({'status': 'error', 'message': 'No image provided.'})
    try:
        image = Image.open(request.files['image_file']).convert('RGB')
        decoded_objects = decode(image)
        if decoded_objects:
            return jsonify({'status': 'success', 'barcode': decoded_objects[0].data.decode('utf-8')})
        return jsonify({'status': 'error', 'message': 'ပုံထဲတွင် Barcode ကို ရှာမတွေ့ပါ။'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Error reading image: {str(e)}'})

# ==========================================
# CUSTOMER SYSTEM
# ==========================================
@app.route('/customer', methods=['GET'])
def customer_dashboard():
    search_query = request.args.get('search', '')
    
    top_sold_items = db.session.query(OrderItem.item_id, func.sum(OrderItem.quantity).label('total_sold')).group_by(OrderItem.item_id).order_by(text('total_sold DESC')).limit(4).all()
    best_sellers = []
    for sold_item in top_sold_items:
        item = db.session.get(Item, sold_item.item_id)
        if item: best_sellers.append(item)

    if search_query:
        items = Item.query.filter((Item.item_code.contains(search_query)) | (Item.item_name.contains(search_query))).all()
    else:
        items = Item.query.all()
    return render_template('customer_dashboard.html', items=items, search_query=search_query, best_sellers=best_sellers)

@app.route('/api/get-item-by-barcode', methods=['GET'])
def get_item_by_barcode():
    item = Item.query.filter_by(item_code=request.args.get('barcode', '')).first()
    if item:
        return jsonify({'status': 'success', 'item': {'id': item.id, 'item_name': item.item_name, 'price': item.price, 'quantity': item.quantity}})
    return jsonify({'status': 'error', 'message': 'Item not found'})

@app.route('/api/cart-checkout', methods=['POST'])
def cart_checkout():
    data = request.json
    cart = data.get('cart', [])
    
    grouped_cart = {}
    total_cart_amount = 0
    for cart_item in cart:
        item_id = int(cart_item['id'])
        if item_id in grouped_cart:
            grouped_cart[item_id]['qty'] += 1
        else:
            grouped_cart[item_id] = {'id': item_id, 'qty': 1, 'price': float(cart_item['price']), 'name': cart_item['name']}
        total_cart_amount += float(cart_item['price'])

    if total_cart_amount > 0:
        new_order = Order(total_amount=total_cart_amount)
        db.session.add(new_order)
        db.session.flush() 

        for item_id, info in grouped_cart.items():
            item = db.session.get(Item, item_id)
            if item and item.quantity >= info['qty']:
                orig_qty = item.quantity
                item.quantity -= info['qty']
                new_order_item = OrderItem(order_id=new_order.id, item_id=item.id, item_name=item.item_name, quantity=info['qty'], price=info['price'])
                db.session.add(new_order_item)

                if orig_qty > 0 and item.quantity == 0:
                    send_telegram_alert(f"🚨 <b>OUT OF STOCK</b> 🚨\n📦 Item: {item.item_name}\nThis item is now completely out of stock!")
                elif orig_qty > LOW_STOCK_THRESHOLD and item.quantity <= LOW_STOCK_THRESHOLD:
                    send_telegram_alert(f"⚠️ <b>LOW STOCK WARNING</b> ⚠️\n📦 Item: {item.item_name}\n📉 Only {item.quantity} left in stock!")

        db.session.commit()
    return jsonify({'status': 'success'})

# ==========================================
# FULL BILINGUAL KNOWLEDGE BASE WITH DESCRIPTIONS
# ==========================================
PREDEFINED_KNOWLEDGE = {
    # 🥤 Beverages & Energy
    "cocacola": {"en": "A popular carbonated soft drink.", "my": "လူကြိုက်များသော ကာဗွန်နိတ် အချိုရည်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "water": {"en": "Purified drinking water.", "my": "သန့်စင်သော သောက်ရေသန့်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "lactasov": {"en": "Soy milk beverage.", "my": "ပဲနို့အချိုရည်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "royald": {"en": "Electrolyte energy drink.", "my": "ဓာတ်ဆားရည်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "pespi": {"en": "A popular carbonated soft drink.", "my": "လူကြိုက်များသော ကာဗွန်နိတ် အချိုရည်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "milo": {"en": "Chocolate malt energy beverage.", "my": "အာဟာရပြည့် ချောကလက် မောလ်အချိုရည်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "overtine": {"en": "Malt extract chocolate drink.", "my": "အာဟာရပြည့် ချောကလက်အချိုရည်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "sunkist": {"en": "Orange flavored soft drink.", "my": "လိမ္မော်ရည်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "carabao": {"en": "Energy drink to keep you active.", "my": "တက်ကြွလန်းဆန်းစေသော အားဖြည့်အချိုရည်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "birdy": {"en": "Instant coffee mix for a quick energy boost.", "my": "အသင့်ဖျော် ကော်ဖီမစ်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "sundaycoffee": {"en": "A popular instant coffee mix.", "my": "လူကြိုက်များသော အသင့်ဖျော် ကော်ဖီမစ်ဖြစ်ပါတယ်။", "cat": "Beverage"},
    "sundaytea": {"en": "A delicious instant Myanmar tea mix.", "my": "အရသာရှိသော အသင့်ဖျော် လက်ဖက်ရည်မစ်ဖြစ်ပါတယ်။", "cat": "Beverage"},

    # 🍪 Snacks & Food
    "eieiကဏနးလကမ": {"en": "Crab claw shaped crunchy snack.", "my": "ကဏန်းလက်မပုံစံ မုန့်ခြောက်ဖြစ်ပါတယ်။", "cat": "Snack"},
    "eieiမကလး": {"en": "Eye shaped snack.", "my": "မျက်လုံးပုံစံ မုန့်ခြောက်ဖြစ်ပါတယ်။", "cat": "Snack"},
    "mameeဆခက": {"en": "Instant noodles (garlic oil flavor).", "my": "အသင့်စား ဆီချက်ခေါက်ဆွဲဖြစ်ပါတယ်။", "cat": "Snack"},
    "ရငးရငးကဏဆ": {"en": "Instant vermicelli.", "my": "အသင့်စား ကြာဆံဖြစ်ပါတယ်။", "cat": "Snack"},
    "mama": {"en": "Classic instant noodles.", "my": "အသင့်စား ခေါက်ဆွဲခြောက်ဖြစ်ပါတယ်။", "cat": "Snack"},
    "buldakspicy": {"en": "Spicy Korean instant noodles.", "my": "ကိုရီးယား အစပ်ခေါက်ဆွဲဖြစ်ပါတယ်။", "cat": "Snack"},
    "oreo": {"en": "Famous chocolate sandwich cookie.", "my": "နာမည်ကြီး ချောကလက် ကွတ်ကီးဖြစ်ပါတယ်။", "cat": "Snack"},
    "amico": {"en": "A delicious wafer and biscuit snack.", "my": "အရသာရှိသော ဝေဖာနှင့် ဘီစကွတ် မုန့်ဖြစ်ပါတယ်။", "cat": "Snack"},
    "fudo": {"en": "A sweet cake and roll snack.", "my": "အချိုအရသာရှိသော ကိတ်မုန့်ဖြစ်ပါတယ်။", "cat": "Snack"},
    "oishi": {"en": "A crunchy and tasty snack.", "my": "ကြွပ်ကြွပ်ရွရွနဲ့ စားကောင်းတဲ့ မုန့်ဖြစ်ပါတယ်။", "cat": "Snack"},
    "အလးကရ": {"en": "Crispy potato chips.", "my": "ကြွပ်ရွသော အာလူးကြော်ဖြစ်ပါတယ်။", "cat": "Snack"},
    "yasa": {"en": "A savory crunchy snack.", "my": "အရသာရှိသော မုန့်ကြွပ်ဖြစ်ပါတယ်။", "cat": "Snack"},

    # 💊 Medicines
    "fluza": {"en": "Medicine used to treat flu symptoms.", "my": "တုပ်ကွေးနှင့် အအေးမိဖျားနာ ပျောက်ဆေးဖြစ်ပါတယ်။", "cat": "Medicine"},
    "paracetamol": {"en": "Pain reliever and fever reducer.", "my": "အဖျားကျစေရန်နှင့် ကိုက်ခဲမှုသက်သာစေသော ဆေးဖြစ်ပါတယ်။", "cat": "Medicine"},
    "biogesic": {"en": "Paracetamol brand for headache and fever.", "my": "ခေါင်းကိုက်နှင့် အဖျားကျဆေးဖြစ်ပါတယ်။", "cat": "Medicine"},
    "decolgen": {"en": "Medicine for cold and nasal congestion.", "my": "နှာစေး၊ ချောင်းဆိုး ပျောက်ဆေးဖြစ်ပါတယ်။", "cat": "Medicine"},
    "cetrine": {"en": "Anti-allergy medicine.", "my": "နှာစေးနှင့် အလာဂျီအတွက် သောက်ဆေးဖြစ်ပါတယ်။", "cat": "Medicine"},

    # 🧼 Personal Care & Household
    "tissue": {"en": "Soft paper for wiping.", "my": "သန့်ရှင်းရေးလုပ်ရန် တစ်ရှူးဖြစ်ပါတယ်။", "cat": "Personal"},
    "bermantoothbrush": {"en": "Toothbrush for oral hygiene.", "my": "သွားတိုက်တံဖြစ်ပါတယ်။", "cat": "Personal"},
    "pond": {"en": "Facial skincare product.", "my": "မျက်နှာသစ်ဆေး (သို့) လိမ်းဆေးဖြစ်ပါတယ်။", "cat": "Personal"},
    "lux": {"en": "A scented beauty soap.", "my": "အမွှေးနံ့သာပါဝင်သော အလှဆပ်ပြာဖြစ်ပါတယ်။", "cat": "Personal"},
    "benice": {"en": "Body wash / soap.", "my": "ရေချိုးဆပ်ပြာရည်ဖြစ်ပါတယ်။", "cat": "Personal"},
    "familycare": {"en": "Household care product.", "my": "မိသားစုသုံး သန့်ရှင်းရေးပစ္စည်းဖြစ်ပါတယ်။", "cat": "Personal"},
    "fujiအမွးဆ": {"en": "Air freshener.", "my": "အခန်းတွင်းသုံး အမွှေးဆီဖြစ်ပါတယ်။", "cat": "Personal"},
    "ကပနးဆပပမန": {"en": "Laundry detergent powder.", "my": "အဝတ်လျှော် ဆပ်ပြာမှုန့်ဖြစ်ပါတယ်။", "cat": "Personal"},
    "closeup": {"en": "Toothpaste for fresh breath.", "my": "သွားတိုက်ဆေးဖြစ်ပါတယ်။", "cat": "Personal"},
    "signal": {"en": "Toothpaste for cavity protection.", "my": "သွားတိုက်ဆေးဖြစ်ပါတယ်။", "cat": "Personal"},
    "colgate": {"en": "Toothpaste for oral hygiene.", "my": "သွားတိုက်ဆေးဖြစ်ပါတယ်။", "cat": "Personal"}
}

def normalize_str(s):
    # Spaces are preserved, punctuation removed.
    return re.sub(r'[^\w\s\u1000-\u109f]', '', s.lower()).strip()

@app.route('/api/chat', methods=['POST'])
def ai_chat():
    data = request.json
    user_message = data.get('message', '').lower()
    chat_history = data.get('history', [])
    
    # 1. DETECT LANGUAGE & NORMALIZE
    is_mm = any('\u1000' <= char <= '\u109f' for char in user_message)
    norm_user_msg = normalize_str(user_message)
    all_items = Item.query.all()

    # 2. ALIAS MAPPING (Ordered from longest to shortest to prevent overlaps)
    alias_map = {
        "sunday tea": "sundaytea",
        "sunday coffee": "sundaycoffee",
        "potato chips": "အာလူးကြော်",
        "သွားတိုက်ဆေး": "colgate", # Defaults generic toothpaste to colgate
        "သွားတိုက်တံ": "berman",
        "ခေါင်းလျှော်ရည်": "familycare",
        "ရေချိုးဆပ်ပြာ": "benice",
        "ဆပ်ပြာမှုန့်": "ကြာပန်း",
        "မျက်နှာသစ်": "pond",
        "အမွှေးဆီ": "fuji",
        "lactasoy": "lactasov",
        "ovaltine": "overtine",
        "corrine": "cetrine", # Catch common typo
        "setrine": "cetrine",
        "sunday": "sundaycoffee",
        "pepsi": "pespi",
        "crab": "eiei",
        "pill": "epill",
        "tissue": "tissue",
        "water": "water",
        "ရေသန့်": "water",
        "သောက်ရေ": "water",
        "ဓာတ်ဆား": "royald",
        "chips": "အာလူးကြော်",
        "အာလူး": "အာလူးကြော်",
        "wafer": "amico",
        "cake": "fudo"
    }
    
    def apply_aliases(text):
        for k, v in alias_map.items():
            if k in text:
                text = text.replace(k, v)
        return text

    norm_user_msg = apply_aliases(norm_user_msg)

    # 3. CONTEXT MEMORY
    last_item_context = None
    if len(chat_history) >= 2:
        last_user_msg = apply_aliases(normalize_str(chat_history[-2].get('content', '')))
        last_bot_msg = apply_aliases(normalize_str(chat_history[-1].get('content', '')))
        
        # Check both the previous user message and bot reply for context
        text_to_check = last_user_msg + " " + last_bot_msg
        
        for item in all_items:
            if not item.item_name: continue
            norm_name = normalize_str(item.item_name)
            if norm_name in text_to_check:
                last_item_context = item
                break

    # 4. GREETINGS INTENT
    greetings = ['hello', 'hi', 'hey', 'mingalaba', 'မင်္ဂလာပါ', 'ဟိုင်း']
    words = norm_user_msg.split()
    if words and words[0] in greetings and len(words) <= 3:
        reply = "မင်္ဂလာပါ! ကျွန်တော် ကူညီပေးနိုင်တာရှိမလားခင်ဗျာ? (ဥပမာ - 'သွားတိုက်တံ ဘယ်လောက်လဲ' လို့ မေးမြန်းနိုင်ပါတယ်)" if is_mm else "Hello! How can I help you today? (Try asking: 'price of toothbrush?')"
        return jsonify({'reply': reply})

    # 5. GRATITUDE INTENT
    thanks = ['thank', 'thx', 'ကျေးဇူး', 'ေက်းဇူး']
    if any(t in norm_user_msg for t in thanks) and len(words) <= 4:
        reply = "ရပါတယ်ခင်ဗျာ! ဝယ်ယူအားပေးမှုကို ကျေးဇူးတင်ပါတယ်။" if is_mm else "You're welcome! Thank you for shopping with us."
        return jsonify({'reply': reply})

    # 6. BEST SELLER INTENT
    if any(b in norm_user_msg for b in ['best seller', 'popular', 'top', 'ရောင်းအားအကောင်းဆုံး', 'လူကြိုက်အများဆုံး']):
        reply = "ရောင်းအားအကောင်းဆုံး ပစ္စည်းတွေကို အပေါ်ဆုံးက '🔥 Weekly Best Sellers' စာရင်းမှာ ကြည့်ရှုနိုင်ပါတယ်ခင်ဗျာ။" if is_mm else "You can find our most popular items right at the top of the page under the '🔥 Weekly Best Sellers' section!"
        return jsonify({'reply': reply})

    # 7. INTENT: SPECIFIC ITEM QUERY
    target_item = None
    is_asking_list = any(k in norm_user_msg for k in ['ဘာရှိ', 'ဘာတွေ', 'စာရင်း', 'what do you have', 'what kind', 'what item', 'what other'])
    
    if not is_asking_list:
        for item in all_items:
            if not item.item_name: continue
            norm_item_name = normalize_str(item.item_name)
            if norm_item_name in norm_user_msg or (len(norm_user_msg) >= 3 and norm_user_msg in norm_item_name):
                target_item = item
                break
                
    # Use Memory for follow-ups (e.g. "how much is it?")
    if not target_item and last_item_context:
        if any(q in norm_user_msg for q in ['how much', 'price', 'ဘယ်လောက်', 'စျေး', 'have', 'left', 'stock', 'ရှိလား', 'ကျန်', 'it']):
            target_item = last_item_context

    if target_item:
        dict_key = normalize_str(target_item.item_name).replace(" ", "")
        kb = PREDEFINED_KNOWLEDGE.get(dict_key, {})
        desc_en = kb.get("en", target_item.description or "No description available.")
        desc_my = kb.get("my", target_item.description or "အချက်အလက်မရှိပါ။")
        
        if any(p in norm_user_msg for p in ['price', 'how much', 'ဘယ်လောက်', 'စျေး']):
            reply = f"'{target_item.item_name}' က {target_item.price:,.0f} MMK ပါ။" if is_mm else f"'{target_item.item_name}' costs {target_item.price:,.0f} MMK."
            return jsonify({'reply': reply})
            
        elif any(s in norm_user_msg for s in ['have', 'left', 'stock', 'ရှိလား', 'ကျန်']):
            if target_item.quantity > 0:
                reply = f"ဟုတ်ကဲ့ ရှိပါတယ်။ လက်ကျန် {target_item.quantity} ခုကျန်ပါသေးတယ်။" if is_mm else f"Yes, we have {target_item.quantity} in stock."
            else:
                reply = f"တောင်းပန်ပါတယ်။ '{target_item.item_name}' ကုန်နေပါတယ်။" if is_mm else f"Sorry, '{target_item.item_name}' is currently out of stock."
            return jsonify({'reply': reply})
            
        else:
            reply = f"{desc_my} (စျေးနှုန်း: {target_item.price:,.0f} MMK)" if is_mm else f"{desc_en} (Price: {target_item.price:,.0f} MMK)"
            return jsonify({'reply': reply})

    # 8. BROWSE BY CATEGORY
    # Note: Removed "ရေ" to prevent "ရော" overlap bugs. 
    # Mapped '၁', '၂', '၃', '၄' directly into categories.
    cat_medicine = ['medicine', 'pill', 'ဆေး', 'ဖျား', 'ခေါင်းကိုက်', 'နှာစေး', '3', '၃']
    cat_drink = ['drink', 'water', 'beverage', 'အအေး', 'သောက်', 'juice', '1', '၁']
    cat_snack = ['snack', 'food', 'biscuit', 'cookie', 'မုန့်', 'စား', 'ကြာဆံ', 'ခေါက်ဆွဲ', 'noodle', '2', '၂']
    cat_personal = ['personal care', 'soap', 'tissue', 'clean', 'wash', 'ဆပ်ပြာ', 'သန့်ရှင်းရေး', 'မျက်နှာသစ်', 'သွားတိုက်', 'အလှကုန်', 'လူသုံးကုန်', 'အမွှေးဆီ', '4', '၄']

    def get_category_items(cat_keyword):
        matched_items = []
        for i in all_items:
            db_cat = (i.category or "").lower()
            dict_key = normalize_str(i.item_name).replace(" ", "")
            kb_cat = PREDEFINED_KNOWLEDGE.get(dict_key, {}).get("cat", "").lower()
            if cat_keyword.lower() in db_cat or cat_keyword.lower() in kb_cat:
                matched_items.append(i.item_name)
        return matched_items

    if any(c in norm_user_msg for c in cat_medicine):
        items = get_category_items('Medicine')
        reply = f"ဆေးဝါးများ: {', '.join(items)} တို့ရနိုင်ပါတယ်။" if is_mm else f"Medicines: {', '.join(items)}."
        return jsonify({'reply': reply})
        
    if any(c in norm_user_msg for c in cat_drink):
        items = get_category_items('Beverage')
        reply = f"အအေးနှင့် သောက်စရာများ: {', '.join(items)} တို့ရနိုင်ပါတယ်။" if is_mm else f"Drinks: {', '.join(items)}."
        return jsonify({'reply': reply})
        
    if any(c in norm_user_msg for c in cat_snack):
        items = get_category_items('Snack')
        reply = f"မုန့်နှင့် စားစရာများ: {', '.join(items)} တို့ရနိုင်ပါတယ်။" if is_mm else f"Snacks & Food: {', '.join(items)}."
        return jsonify({'reply': reply})

    if any(c in norm_user_msg for c in cat_personal):
        items = get_category_items('Personal')
        reply = f"လူသုံးကုန်နှင့် အလှကုန်များ: {', '.join(items)} တို့ရနိုင်ပါတယ်။" if is_mm else f"Personal Care & Household: {', '.join(items)}."
        return jsonify({'reply': reply})

    # 9. GENERAL INQUIRY (Menu prompt)
    cat_general = ['all', 'what do you have', 'what item', 'what are having', 'what other', 'item', 'items', 'available', 'store', 'list', 'menu', 'ဘာတွေရှိ', 'ဘာရှိ', 'ရောင်း', 'စာရင်း', 'ပစ္စည်း']
    if any(c in norm_user_msg for c in cat_general): 
        reply = "ကျွန်တော်တို့ ဆိုင်မှာ (၁) အအေးများ 🥤၊ (၂) မုန့်နှင့်စားစရာများ 🍪၊ (၃) ဆေးဝါးများ 💊၊ (၄) အလှကုန်နှင့် လူသုံးကုန်များ 🧼 ရရှိနိုင်ပါတယ်။ ဘယ်အမျိုးအစားကို ကြည့်ချင်ပါသလဲခင်ဗျာ? (၁, ၂, ၃, ၄ လို့ ရိုက်ထည့်နိုင်ပါတယ်)" if is_mm else "Our store has (1) Drinks 🥤, (2) Snacks 🍪, (3) Medicines 💊, and (4) Personal Care items 🧼. Which category would you like to see? (Reply with 1, 2, 3, or 4)"
        return jsonify({'reply': reply})

    # 10. FALLBACK
    reply = "တောင်းပန်ပါတယ်။ မေးခွန်းကို သေချာနားမလည်ပါဘူး။ (ဥပမာ 'အအေးဘာရှိလဲ'၊ 'oreo စျေးဘယ်လောက်လဲ' စသည်ဖြင့် မေးနိုင်ပါတယ်)" if is_mm else "I'm sorry, I didn't understand. (You can ask: 'what items do you have?', 'drinks?', or 'price of oreo?')"
    return jsonify({'reply': reply})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)