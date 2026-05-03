from flask import Flask, request, jsonify
from flask_pymongo import PyMongo
from flask_cors import CORS
from bson.objectid import ObjectId
import bcrypt
import datetime
import logging
import os

app = Flask(__name__)
CORS(app)

# ================= MONGODB CONFIG =================
# Use environment variable (Render) OR fallback to local
app.config["MONGO_URI"] = os.getenv(
    "MONGO_URI",
    "mongodb://localhost:27017/bookstore"  # fallback for local testing
)

mongo = PyMongo(app)

users_collection = mongo.db.users
books_collection = mongo.db.books
orders_collection = mongo.db.orders

# ================= LOGGING =================
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ================= HOME =================
@app.route('/')
def home():
    return jsonify({
        "message": "Bookstore API Running ✅",
        "version": "2.0.0"
    })

# ================= AUTH ROUTES =================
@app.route('/api/signup', methods=['POST'])
def signup():
    try:
        data = request.get_json()
        name = data.get("name", "").strip()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "").strip()

        if not name or not email or not password:
            return jsonify({"success": False, "error": "All fields required"}), 400

        if users_collection.find_one({"email": email}):
            return jsonify({"success": False, "error": "Email already exists"}), 400

        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

        users_collection.insert_one({
            "name": name,
            "email": email,
            "password": hashed_password,
            "role": "user",
            "created_at": datetime.datetime.utcnow()
        })

        return jsonify({"success": True, "message": "Signup successful"}), 201

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "").strip()

        if not email or not password:
            return jsonify({"success": False, "error": "Missing credentials"}), 400

        # 🔥 Permanent Admin Login
        if email == "admin@company.com" and password == "Admin@123":
            return jsonify({
                "success": True,
                "message": "Admin Login successful",
                "user": {
                    "id": "admin",
                    "name": "System Administrator",
                    "email": "admin@company.com",
                    "role": "admin"
                }
            }), 200

        user = users_collection.find_one({"email": email})
        if not user:
            return jsonify({"success": False, "error": "User not found"}), 401

        if bcrypt.checkpw(password.encode('utf-8'), user["password"].encode('utf-8')):
            return jsonify({
                "success": True,
                "message": "Login successful",
                "user": {
                    "id": str(user["_id"]),
                    "name": user.get("name"),
                    "email": user.get("email"),
                    "role": user.get("role", "user")
                }
            }), 200
        else:
            return jsonify({"success": False, "error": "Invalid password"}), 401

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ================= PROFILE =================
@app.route('/api/profile/update', methods=['POST'])
def update_profile():
    try:
        data = request.get_json()
        user_id = data.get("id")
        name = data.get("name", "").strip()
        email = data.get("email", "").strip().lower()
        current_password = data.get("currentPassword", "")
        new_password = data.get("newPassword", "")

        if not user_id or not name or not email:
            return jsonify({"success": False, "error": "Missing required fields"}), 400

        if user_id == "admin":
            return jsonify({"success": True, "message": "Admin profile simulated update"}), 200

        existing_user = users_collection.find_one({"email": email, "_id": {"$ne": ObjectId(user_id)}})
        if existing_user:
            return jsonify({"success": False, "error": "Email already in use"}), 400

        user = users_collection.find_one({"_id": ObjectId(user_id)})
        if not user:
            return jsonify({"success": False, "error": "User not found"}), 404

        update_fields = {"name": name, "email": email}

        if new_password:
            if not current_password:
                return jsonify({"success": False, "error": "Current password required"}), 400

            if not bcrypt.checkpw(current_password.encode('utf-8'), user["password"].encode('utf-8')):
                return jsonify({"success": False, "error": "Incorrect current password"}), 401

            hashed_new_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            update_fields["password"] = hashed_new_password

        users_collection.update_one({"_id": ObjectId(user_id)}, {"$set": update_fields})

        return jsonify({"success": True, "message": "Profile updated successfully"}), 200

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ================= BOOK ROUTES =================
@app.route('/api/books', methods=['POST'])
def add_book():
    try:
        data = request.json
        new_book = {
            "title": data["title"],
            "author": data["author"],
            "price": float(data["price"]),
            "isbn": data.get("isbn", ""),
            "category": data.get("category", ""),
            "stock": int(data.get("stock", 0)),
            "description": data.get("description", ""),
            "cover_image": data.get("cover_image", ""),
            "status": "available" if int(data.get("stock", 0)) > 0 else "out_of_stock",
            "created_at": datetime.datetime.utcnow()
        }
        result = books_collection.insert_one(new_book)
        return jsonify({"success": True, "id": str(result.inserted_id)}), 201

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/books', methods=['GET'])
def get_books():
    books = []
    for book in books_collection.find():
        book["_id"] = str(book["_id"])
        books.append(book)
    return jsonify(books)


@app.route('/api/books/<id>', methods=['DELETE'])
def delete_book(id):
    result = books_collection.delete_one({"_id": ObjectId(id)})
    if result.deleted_count == 0:
        return jsonify({"error": "Book not found"}), 404
    return jsonify({"message": "Book deleted"})


# ================= ORDERS =================
@app.route('/api/orders', methods=['POST'])
def create_order():
    try:
        data = request.json
        book_id = data.get("book_id")

        book = books_collection.find_one({"_id": ObjectId(book_id)})
        if not book or book.get("stock", 0) <= 0:
            return jsonify({"success": False, "error": "Out of stock"}), 400

        books_collection.update_one({"_id": ObjectId(book_id)}, {"$inc": {"stock": -1}})

        orders_collection.insert_one({
            "book_id": book_id,
            "book_title": book.get("title"),
            "customer_email": data.get("email"),
            "amount": book.get("price"),
            "status": "completed",
            "order_date": datetime.datetime.utcnow()
        })

        return jsonify({"success": True, "message": "Order placed"}), 201

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/orders', methods=['GET'])
def get_orders():
    orders = []
    for order in orders_collection.find().sort("order_date", -1):
        order["_id"] = str(order["_id"])
        orders.append(order)
    return jsonify(orders)


# ================= RUN =================
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)