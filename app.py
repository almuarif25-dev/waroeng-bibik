import os, secrets, sqlite3
from datetime import datetime
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

BASE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(BASE, ".secret_key")
if not os.path.exists(KEY):
    with open(KEY, "w") as f:
        f.write(secrets.token_hex(32))

app = Flask(__name__)
with open(KEY) as f:
    app.secret_key = f.read()
app.config["DB"] = os.path.join(BASE, "toko.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, balance INTEGER NOT NULL DEFAULT 10000 CHECK(balance>=0));
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT UNIQUE, price INTEGER, stock INTEGER CHECK(stock>=0), image TEXT);
CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY, user_id INTEGER, total INTEGER, before INTEGER, after INTEGER, created TEXT);
CREATE TABLE IF NOT EXISTS items(transaction_id INTEGER, name TEXT, price INTEGER, qty INTEGER);
"""

PRODUCTS = [
    ("Air Mineral", 3000, 20, "air.svg"),
    ("Roti Cokelat", 4000, 10, "roti.svg"),
    ("Mi Instan", 3500, 15, "mi.svg"),
    ("Susu Kotak", 5000, 8, "susu.svg"),
    ("Cokelat Batang", 2500, 1, "cokelat.svg"),
    ("Payung Lipat", 12000, 5, "payung.svg"),
]

def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DB"], isolation_level=None)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.pop("db").close()

def init_db():
    with app.app_context():
        db().executescript(SCHEMA)
        db().executemany("INSERT OR IGNORE INTO products(name,price,stock,image) VALUES(?,?,?,?)", PRODUCTS)

def user():
    row = db().execute("SELECT * FROM users WHERE id=?", (session.get("uid"),)).fetchone()
    if not row:
        session["uid"] = db().execute("INSERT INTO users DEFAULT VALUES").lastrowid
        session["cart"] = {}
        return user()
    return row

def cart_items():
    items = []
    for pid, qty in session.get("cart", {}).items():
        p = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if p:
            items.append({**dict(p), "qty": qty, "subtotal": p["price"] * qty})
    return items

@app.before_request
def csrf():
    if request.method == "POST" and request.form.get("token") != session.get("token"):
        abort(400)
    session.setdefault("token", secrets.token_hex(16))

@app.context_processor
def inject():
    return {"buyer": user(), "count": sum(session.get("cart", {}).values())}

@app.template_filter("rp")
def rp(n):
    return "Rp" + f"{n:,}".replace(",", ".")

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    products = db().execute("SELECT * FROM products WHERE name LIKE ? ORDER BY id", (f"%{q}%",)).fetchall()
    return render_template("index.html", products=products, q=q)

@app.post("/add/<int:pid>")
def add(pid):
    user()
    p = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not p or p["stock"] < 1:
        flash("Produk tidak tersedia.", "error")
    else:
        cart = session.get("cart", {})
        cart[str(pid)] = cart.get(str(pid), 0) + 1
        session["cart"] = cart
        flash(f"{p['name']} masuk ke keranjang.", "ok")
    return redirect(url_for("index"))

@app.route("/cart")
def cart():
    user()
    items = cart_items()
    return render_template("cart.html", items=items, total=sum(i["subtotal"] for i in items))

@app.post("/update/<int:pid>")
def update(pid):
    cart = session.get("cart", {})
    qty = request.form.get("qty", type=int)
    if str(pid) in cart and qty is not None and 0 <= qty <= 999:
        if qty:
            cart[str(pid)] = qty
        else:
            del cart[str(pid)]
        session["cart"] = cart
    return redirect(url_for("cart"))

@app.post("/checkout")
def checkout():
    uid = user()["id"]
    con = db()
    con.execute("BEGIN IMMEDIATE")
    try:
        items = cart_items()
        if not items:
            raise ValueError("Keranjang masih kosong.")
        for i in items:
            if i["qty"] > i["stock"]:
                raise ValueError(f"Stok {i['name']} tidak cukup. Tersisa {i['stock']}.")
        total = sum(i["subtotal"] for i in items)
        before = user()["balance"]
        if total > before:
            raise ValueError(f"Saldo tidak cukup. Total {rp(total)}, saldo {rp(before)}.")
        con.execute("UPDATE users SET balance=? WHERE id=?", (before - total, uid))
        tid = con.execute(
            "INSERT INTO transactions(user_id,total,before,after,created) VALUES(?,?,?,?,?)",
            (uid, total, before, before - total, datetime.now().strftime("%d-%m-%Y %H:%M:%S")),
        ).lastrowid
        for i in items:
            con.execute("UPDATE products SET stock=stock-? WHERE id=?", (i["qty"], i["id"]))
            con.execute("INSERT INTO items VALUES(?,?,?,?)", (tid, i["name"], i["price"], i["qty"]))
        con.execute("COMMIT")
    except ValueError as e:
        con.execute("ROLLBACK")
        flash(f"Transaksi ditolak. {e}", "error")
        return redirect(url_for("cart"))
    except Exception:
        con.execute("ROLLBACK")
        raise
    session["cart"] = {}
    flash("Transaksi berhasil.", "ok")
    return redirect(url_for("history"))

@app.route("/history")
def history():
    rows = db().execute("SELECT * FROM transactions WHERE user_id=? ORDER BY id DESC", (user()["id"],)).fetchall()
    data = [(t, db().execute("SELECT * FROM items WHERE transaction_id=?", (t["id"],)).fetchall()) for t in rows]
    return render_template("history.html", data=data)

@app.post("/reset")
def reset():
    session.clear()
    return redirect(url_for("index"))

init_db()

if __name__ == "__main__":
    app.run()
