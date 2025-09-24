from flask import Flask, render_template, request, redirect, url_for, session
from datetime import datetime, timedelta
import sqlite3

app = Flask(__name__)
app.secret_key = "your_secret_key"

def get_db():
    conn = sqlite3.connect('library.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.before_request
def setup():
    db = get_db()
    db.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT CHECK(role IN ('student', 'librarian'))
    )''')
    db.execute('''CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        author TEXT,
        available INTEGER DEFAULT 1
    )''')
    db.execute('''CREATE TABLE IF NOT EXISTS borrow (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        book_id INTEGER,
        borrow_date TEXT,
        due_date TEXT,
        returned INTEGER DEFAULT 0,
        FOREIGN KEY(student_id) REFERENCES users(id),
        FOREIGN KEY(book_id) REFERENCES books(id)
    )''')
    # Add default librarian
    db.execute("INSERT OR IGNORE INTO users (username, password, role) VALUES (?, ?, ?)",
               ('admin', 'admin123', 'librarian'))
    db.commit()

@app.route('/')
def home():
    return redirect('/login')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username=? AND password=?",
                          (request.form['username'], request.form['password'])).fetchone()
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            return redirect('/dashboard')
        else:
            return render_template('login.html', error="Invalid credentials")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')
    db = get_db()
    books = db.execute("SELECT * FROM books").fetchall()
    return render_template('dashboard.html', books=books, role=session['role'])

@app.route('/books')
def books():
    db = get_db()
    books = db.execute("SELECT * FROM books").fetchall()
    return render_template('books.html', books=books)

@app.route('/borrow/<int:book_id>')
def borrow(book_id):
    if session['role'] != 'student':
        return redirect('/dashboard')
    db = get_db()
    book = db.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
    if book and book['available']:
        due = datetime.now() + timedelta(days=14)
        db.execute("INSERT INTO borrow (student_id, book_id, borrow_date, due_date) VALUES (?, ?, ?, ?)",
                   (session['user_id'], book_id, datetime.now().date(), due.date()))
        db.execute("UPDATE books SET available=0 WHERE id=?", (book_id,))
        db.commit()
    return redirect('/dashboard')

@app.route('/return/<int:book_id>')
def return_book(book_id):
    if session['role'] != 'student':
        return redirect('/dashboard')
    db = get_db()
    borrow = db.execute("SELECT * FROM borrow WHERE student_id=? AND book_id=? AND returned=0",
                        (session['user_id'], book_id)).fetchone()
    if borrow:
        due_date = datetime.strptime(borrow['due_date'], "%Y-%m-%d").date()
        today = datetime.now().date()
        fine = max(0, (today - due_date).days * 10)
        db.execute("UPDATE borrow SET returned=1 WHERE id=?", (borrow['id'],))
        db.execute("UPDATE books SET available=1 WHERE id=?", (book_id,))
        db.commit()
        return f"Book returned. Fine: Rs.{fine}"
    return "Invalid return."

@app.route('/add_book', methods=['GET', 'POST'])
def add_book():
    if session.get('role') != 'librarian':
        return redirect('/dashboard')
    if request.method == 'POST':
        db = get_db()
        db.execute("INSERT INTO books (title, author) VALUES (?, ?)",
                   (request.form['title'], request.form['author']))
        db.commit()
        return redirect('/dashboard')
    return render_template('add_book.html')

@app.route('/delete_book/<int:book_id>')
def delete_book(book_id):
    if session.get('role') != 'librarian':
        return redirect('/dashboard')
    db = get_db()
    db.execute("DELETE FROM books WHERE id=?", (book_id,))
    db.commit()
    return redirect('/dashboard')

# -----------------------------
# Librarian: Manage Users
# -----------------------------
@app.route('/manage_users')
def manage_users():
    if session.get('role') != 'librarian':
        return redirect('/dashboard')
    db = get_db()
    users = db.execute("SELECT * FROM users WHERE role='student'").fetchall()
    return render_template('manage_users.html', users=users)

@app.route('/add_user', methods=['GET', 'POST'])
def add_user():
    if session.get('role') != 'librarian':
        return redirect('/dashboard')
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        try:
            db.execute("INSERT INTO users (username, password, role) VALUES (?, ?, 'student')",
                       (username, password))
            db.commit()
            return redirect('/manage_users')
        except sqlite3.IntegrityError:
            return render_template('add_user.html', error="Username already exists")
    return render_template('add_user.html')

@app.route('/delete_user/<int:user_id>')
def delete_user(user_id):
    if session.get('role') != 'librarian':
        return redirect('/dashboard')
    db = get_db()
    db.execute("DELETE FROM users WHERE id=? AND role='student'", (user_id,))
    db.commit()
    return redirect('/manage_users')

if __name__ == '__main__':
    app.run(debug=True)
