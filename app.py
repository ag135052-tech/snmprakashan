from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3, os
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret")
DB = os.path.join(os.path.dirname(__file__), "database.db")

def db():
    con=sqlite3.connect(DB)
    con.row_factory=sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            author TEXT NOT NULL, category TEXT DEFAULT 'General',
            isbn TEXT DEFAULT '', quantity INTEGER NOT NULL DEFAULT 0,
            price REAL NOT NULL DEFAULT 0, supplier TEXT DEFAULT '')""")
        if con.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
            con.executemany("INSERT INTO books(title,author,category,isbn,quantity,price,supplier) VALUES(?,?,?,?,?,?,?)", [
                ("Python Programming","John Smith","Programming","978000000001",15,450,"ABC Books"),
                ("Database Systems","Jane Doe","Computer Science","978000000002",8,520,"XYZ Suppliers"),
                ("Web Development","Alex Brown","Programming","978000000003",3,399,"ABC Books")])

@app.route("/")
def dashboard():
    with db() as con:
        total_titles=con.execute("SELECT COUNT(*) FROM books").fetchone()[0]
        total_stock=con.execute("SELECT COALESCE(SUM(quantity),0) FROM books").fetchone()[0]
        low=con.execute("SELECT COUNT(*) FROM books WHERE quantity <= 5").fetchone()[0]
        inventory_value=con.execute("SELECT COALESCE(SUM(quantity*price),0) FROM books").fetchone()[0]
        books=con.execute("SELECT * FROM books ORDER BY id DESC LIMIT 6").fetchall()
    return render_template("dashboard.html", total_titles=total_titles,total_stock=total_stock,low=low,inventory_value=inventory_value,books=books)

@app.route("/books")
def books():
    q=request.args.get("q","").strip()
    with db() as con:
        rows=con.execute("SELECT * FROM books WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ? ORDER BY title",
                         (f"%{q}%",f"%{q}%",f"%{q}%")).fetchall()
    return render_template("books.html", books=rows, q=q)

@app.route("/purchase")
def purchase_page():
    with db() as con:
        books=con.execute("SELECT id,title,author,isbn,quantity,price,supplier FROM books ORDER BY title").fetchall()
    return render_template("barcode_stock.html", action="purchase", heading="Purchase Books", books=books)

@app.route("/sell")
def sell_page():
    with db() as con:
        books=con.execute("SELECT id,title,author,isbn,quantity,price,supplier FROM books ORDER BY title").fetchall()
    return render_template("barcode_stock.html", action="sell", heading="Sell Books", books=books)

@app.route("/api/books/by-isbn/<isbn>")
def book_by_isbn(isbn):
    normalized="".join(ch for ch in isbn if ch.isdigit() or ch.upper()=="X")
    if not normalized:
        return {"found": False}, 404
    with db() as con:
        book=con.execute("SELECT * FROM books WHERE replace(replace(isbn,'-',''),' ','')=?",(normalized,)).fetchone()
    if not book:
        return {"found": False}, 404
    return {
        "found": True,
        "id": book["id"],
        "title": book["title"],
        "author": book["author"],
        "category": book["category"],
        "isbn": book["isbn"],
        "quantity": book["quantity"],
        "price": book["price"],
        "supplier": book["supplier"],
    }

@app.route("/books/add", methods=["GET","POST"])
def add_book():
    if request.method=="POST":
        title=request.form.get("title","").strip(); author=request.form.get("author","").strip()
        if not title or not author:
            flash("Title and author are required."); return redirect(url_for("add_book"))
        try:
            quantity=max(0,int(request.form.get("quantity",0)))
            price=max(0,float(request.form.get("price",0)))
        except ValueError:
            flash("Quantity and price must be valid numbers."); return redirect(url_for("add_book"))
        with db() as con:
            con.execute("INSERT INTO books(title,author,category,isbn,quantity,price,supplier) VALUES(?,?,?,?,?,?,?)",
                (title,author,request.form.get("category","General"),request.form.get("isbn",""),quantity,price,request.form.get("supplier","")))
        flash("Book added successfully."); return redirect(url_for("books"))
    return render_template("book_form.html", book=None)

@app.route("/books/<int:book_id>/edit", methods=["GET","POST"])
def edit_book(book_id):
    with db() as con: book=con.execute("SELECT * FROM books WHERE id=?",(book_id,)).fetchone()
    if not book: return redirect(url_for("books"))
    if request.method=="POST":
        try: quantity=max(0,int(request.form.get("quantity",0))); price=max(0,float(request.form.get("price",0)))
        except ValueError: flash("Quantity and price must be valid."); return redirect(url_for("edit_book",book_id=book_id))
        with db() as con:
            con.execute("UPDATE books SET title=?,author=?,category=?,isbn=?,quantity=?,price=?,supplier=? WHERE id=?",
                (request.form["title"],request.form["author"],request.form.get("category","General"),request.form.get("isbn",""),quantity,price,request.form.get("supplier",""),book_id))
        flash("Book updated."); return redirect(url_for("books"))
    return render_template("book_form.html", book=book)

@app.route("/books/<int:book_id>/delete", methods=["POST"])
def delete_book(book_id):
    with db() as con: con.execute("DELETE FROM books WHERE id=?",(book_id,))
    flash("Book deleted."); return redirect(url_for("books"))

@app.route("/stock/<int:book_id>", methods=["POST"])
def stock_update(book_id):
    action=request.form.get("action"); amount=request.form.get("amount","0")
    try: amount=int(amount)
    except ValueError: amount=0
    if amount<=0: flash("Enter a positive quantity."); return redirect(url_for("books"))
    with db() as con:
        row=con.execute("SELECT quantity FROM books WHERE id=?",(book_id,)).fetchone()
        if row:
            qty=row["quantity"] + amount if action=="in" else row["quantity"]-amount
            if qty<0: flash("Not enough stock available.")
            else:
                con.execute("UPDATE books SET quantity=? WHERE id=?",(qty,book_id))
                flash("Stock updated.")
    return redirect(url_for("books"))

@app.route("/stock/barcode", methods=["POST"])
def stock_update_by_barcode():
    isbn=request.form.get("isbn","")
    action=request.form.get("action","")
    normalized="".join(ch for ch in isbn if ch.isdigit() or ch.upper()=="X")
    try:
        amount=int(request.form.get("amount","0"))
    except ValueError:
        amount=0
    if action not in ("purchase","sell"):
        flash("Choose purchase or sell.")
        return redirect(url_for("books"))
    if amount<=0:
        flash("Enter a positive quantity.")
        return redirect(url_for("books"))
    with db() as con:
        book=con.execute("SELECT id,title,quantity FROM books WHERE replace(replace(isbn,'-',''),' ','')=?",(normalized,)).fetchone()
        if not book:
            flash("No book found for this barcode.")
            return redirect(url_for("books"))
        quantity=book["quantity"] + amount if action=="purchase" else book["quantity"]-amount
        if quantity<0:
            flash(f"Not enough stock available for {book['title']}.")
        else:
            con.execute("UPDATE books SET quantity=? WHERE id=?",(quantity,book["id"]))
            flash(f"{'Purchased' if action=='purchase' else 'Sold'} {amount} copy/copies of {book['title']}.")
    return redirect(url_for("books"))

init_db()

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
