from pymongo import MongoClient
from flask import Flask, render_template, request, session, redirect, jsonify
from bson.objectid import ObjectId
from datetime import datetime

app = Flask(__name__)
app.secret_key = "secret_key"

# ---------------- MongoDB Connection ----------------
client = MongoClient("mongodb://localhost:27017/")
db = client["watch_store"]
users = db["users"]
products = db["products"]
carts_collection = db["cart"] 
orders_collection = db["orders"]

# ---------------- Insert Sample Products ----------------
def insert_default_products():
    if products.count_documents({}) == 0:  
        default_products = [
            {
                "name": "Rolex Submariner",
                "price": 12000,
                "image": "https://source.unsplash.com/600x600/?rolex,watch",
                "description": "Luxury waterproof automatic watch."
            },
            {
                "name": "Casio G-Shock",
                "price": 8000,
                "image": "https://source.unsplash.com/600x600/?casio,watch",
                "description": "Tough and durable digital watch."
            },
            {
                "name": "Omega Seamaster",
                "price": 15000,
                "image": "https://source.unsplash.com/600x600/?omega,watch",
                "description": "Elegant and timeless design."
            },
            {
                "name": "Fossil Grant Chronograph",
                "price": 9500,
                "image": "https://source.unsplash.com/600x600/?fossil,watch",
                "description": "Classic chronograph with leather strap."
            },
        ]
        products.insert_many(default_products)
        print("Default products inserted successfully!")

insert_default_products()


# ---------------------- HOME ----------------------
@app.route("/")
def home():
    return render_template("index.html")

# ---------------------- SIGNUP ----------------------
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        # Check if email already exists
        existing_user = users.find_one({'email': email})
        if existing_user:
            return render_template('signup.html', message="Email already exists!")

        users.insert_one({
            "name": name,
            "email": email,
            "password": password
        })

        return redirect('/login')

    return render_template('signup.html')

# ---------------------- LOGIN ----------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        if not email or not password:
            return render_template('login.html', message="Please fill all fields!")

        user = users.find_one({'email': email})

        if user:
            if password == user['password']:
                session['user'] = str(user['_id'])
                return redirect('/products')  
            else:
                return render_template('login.html', message="Invalid password!")
        else:
            return render_template('login.html', message="Email not found!")
    
    return render_template('login.html')

# ---------------------- PRODUCTS ----------------------
@app.route('/products')
def view_products():
 
    if 'user' not in session:
        return redirect('/login') 

    all_products = list(products.find()) 
    return render_template('products.html', products=all_products)


# ---------------------- ADD TO CART ----------------------
@app.route('/add_to_cart/<product_id>', methods=['POST'])
def add_to_cart(product_id):
    if 'user' not in session:
        return redirect('/login')

    user_id = session['user']

    product = products.find_one({"_id": ObjectId(product_id)})
    if not product:
        return "Product not found", 404
    
    user_cart = carts_collection.find_one({'user_id': ObjectId(user_id)})

    if user_cart:
        cart_products = user_cart.get('products', [])
        cart_products.append(product)
        carts_collection.update_one({'_id': user_cart['_id']}, {'$set': {'products': cart_products}})
    else:
        carts_collection.insert_one({'user_id': ObjectId(user_id), 'products': [product]})

    return redirect('/cart')

# ---------------------- VIEW CART ----------------------

@app.route('/cart')
def view_cart():
    if 'user' not in session:
        return redirect('/login')

    user_id = session['user']

    user_cart = carts_collection.find_one({'user_id': ObjectId(user_id)})

    if user_cart:
        cart_products = user_cart.get('products', [])
    else:
        cart_products = []

    total_price = sum([p['price'] for p in cart_products])

    return render_template('cart.html', products=cart_products, total=total_price)

# ---------------------- REMOVE FROM CART ----------------------

@app.route('/remove_from_cart/<product_id>', methods=['POST'])
def remove_from_cart(product_id):
    if 'user' not in session:
        return jsonify({"error": "Not logged in"}), 401

    user_id = session['user']

    user_cart = carts_collection.find_one({'user_id': ObjectId(user_id)})
    if not user_cart:
        return jsonify({"error": "Cart not found"}), 404

    updated_products = [p for p in user_cart['products'] if str(p['_id']) != product_id]
    carts_collection.update_one({'_id': user_cart['_id']}, {'$set': {'products': updated_products}})

    total_price = sum([p['price'] for p in updated_products])

    return jsonify({"total": total_price})
# ---------------------- CHECKOUT ----------------------

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'user' not in session:
        return redirect('/login')

    user_id = session['user']
    user_cart = carts_collection.find_one({'user_id': ObjectId(user_id)})

    if not user_cart or not user_cart.get('products'):
        return "Your cart is empty!", 400

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        address = request.form.get('address')
        phone = request.form.get('phone')

        if not name or not email or not address or not phone:
            return render_template('checkout.html', message="Please fill all fields!", products=user_cart['products'], total=sum(p['price'] for p in user_cart['products']))

        order = {
            "user_id": ObjectId(user_id),
            "products": user_cart['products'],
            "name": name,
            "email": email,
            "address": address,
            "phone": phone,
            "total": sum(p['price'] for p in user_cart['products']),
            "date": datetime.now() 
        }

        orders_collection.insert_one(order)

        carts_collection.update_one({'_id': user_cart['_id']}, {'$set': {'products': []}})

        return jsonify({"success": True})
    
    return render_template('checkout.html', products=user_cart['products'], total=sum(p['price'] for p in user_cart['products']))
# ----------------------------------------------------
@app.route('/buy/<product_id>', methods=['POST'])
def buy_product(product_id):
    product = products.find_one({"_id": ObjectId(product_id)})
    if not product:
        return "Product not found", 404

    return render_template('checkout_success.html', product=product)


# ---------------------- LOGOUT ----------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)
