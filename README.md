# 🏪 UPantt Mini Store

A full-stack, bilingual (Myanmar & English) mini-store management and point-of-sale (POS) system. This application features a real-time smart AI assistant, barcode scanning checkout, and automated Telegram stock alerts.

## ✨ Key Features

### For the Store Owner (Admin Dashboard)
* **Inventory Management:** Add, update, and delete items with ease.
* **Automated Barcodes:** Automatically generates a scannable Barcode image for every new registered item.
* **Sales Analytics:** Tracks recent orders and displays a weekly sales chart.
* **Telegram Alerts:** Automatically sends a notification to a designated Telegram group/bot when an item's stock drops below 5 or goes completely out of stock.

### For the Customer (Customer Dashboard)
* **Bilingual Smart AI Assistant:** A built-in chatbot that answers questions about item prices, availability, and descriptions. Features memory context and bilingual alias mapping.
* **Instant Live Search:** Search through products instantly without reloading the page.
* **Smart Barcode Scanner:** Customers can use their mobile phone camera or upload a photo from their gallery to scan an item's barcode and add it directly to their cart.
* **Interactive Cart & Checkout:** A smooth shopping cart experience that generates a beautiful, responsive, print-ready receipt with KPay integration.

---

## 🔄 Project Flow (How it Works)

1. **Item Registration:** The store owner enters product details (Name, Price, Quantity, Category, Image) into the Owner Dashboard. The system saves this to the SQLite database and generates a unique Barcode image.
2. **Browsing & Searching:** A customer opens the web app. They can scroll through categories, use the instant live search, or click the floating toggle to ask the AI Assistant a question (e.g., "သွားတိုက်ဆေး ဘယ်လောက်လဲ" / "How much is toothpaste?").
3. **Scanning & Cart:** The customer uses the `Scan` feature to open their phone camera, reads the barcode on a physical product, and the system automatically drops that specific item into their digital cart.
4. **Checkout:** The customer clicks "Buy Now". The system generates a receipt. Once payment is confirmed, the database reduces the item's stock quantity.
5. **Low Stock Alert:** If the checkout causes the item's stock to drop below the threshold (5 items), the backend triggers a REST API call to Telegram, alerting the owner to restock.

---

## 🛠️ Prerequisites & Requirements (The Need)

To run this project on your local machine, you need **Python 3.8+** installed. 

**Required Python Libraries:**
* `Flask` (Web framework)
* `Flask-SQLAlchemy` (Database ORM)
* `python-barcode` (Barcode generation)
* `pyzbar` & `Pillow` (Barcode decoding/reading from images)
* `requests` (For Telegram API alerts)

*(Frontend uses Tailwind CSS via CDN and HTML5-QRCode for the camera scanner, which require an active internet connection but no local installation).*

---


## 🚀 Setup & Installation Guide

Follow these steps to run the UPantt Mini Store on your local device.

### 1. Clone the Repository
Download the project to your computer and navigate into the folder:

git clone [https://github.com/your-username/UPantt-Mini-Store.git](https://github.com/your-username/UPantt-Mini-Store.git)
cd UPantt-Mini-Store

### 2. Create a Virtual Environment (Recommended)
Keep your dependencies isolated:

# Windows
python -m venv venv
venv\Scripts\activate

# Mac/Linux
python3 -m venv venv
source venv/bin/activate

### 3. Install Dependencies
Install all required libraries using pip:

pip install Flask Flask-SQLAlchemy python-barcode pyzbar Pillow requests

### 4. Configuration (Telegram Bot)
If you want to receive Low Stock Alerts, open app.py and replace the Telegram configuration variables with your own Bot Token and Chat ID:

TELEGRAM_BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
TELEGRAM_CHAT_ID = "YOUR_CHAT_ID_HERE"

### 5. Run the Application
Start the Flask server:

python app.py

### 6. Access the Store
Open your web browser and go to:

Admin/Owner Dashboard: http://127.0.0.1:5000/owner

Customer Storefront: http://127.0.0.1:5000/customer

(Note: To test the camera barcode scanner on a mobile phone, you will need to host the app over HTTPS using a service like Ngrok or Localtunnel).

📂 Folder Structure

UPantt-Mini-Store/
│
├── app.py                   # Main backend server & application logic
├── store.db                 # SQLite Database (auto-generated)
├── static/
│   ├── barcodes/            # Auto-generated item barcodes
│   └── uploads/             # User-uploaded item images
└── templates/
    ├── index.html               # Landing Page
    ├── owner_dashboard.html     # Store Admin Panel
    ├── customer_dashboard.html  # Customer Storefront & AI Chat
    └── update.html              # Item Edit Page

## 🚀 Setup & Installation Guide

e
