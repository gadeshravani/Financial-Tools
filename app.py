from flask import Flask, render_template, request, redirect, session
import sqlite3
from PIL import Image
from PyPDF2 import PdfMerger, PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from flask import send_file
import os
from PyPDF2 import PdfMerger



app = Flask(__name__)
app.secret_key = "financeportal123"

# DATABASE
def get_db():
    return sqlite3.connect("database.db")
def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS user (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS tax (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        pan TEXT,
        age INTEGER,
        gender TEXT,
        income REAL,
        deduction REAL,
        tax REAL,
        slab TEXT,
        username TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS gst (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        gstin TEXT,
        amount REAL,
        rate REAL,
        gst REAL,
        cgst REAL,
        sgst REAL,
        total REAL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS contact (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        message TEXT
    )
    """)

    conn.commit()
    conn.close()

init_db()

# HOME
@app.route('/')
def home():
    return render_template('home.html')

# SIGNUP
@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == 'POST':
        u = request.form['username']
        p = request.form['password']

        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO user (username,password) VALUES (?,?)",(u,p))
        conn.commit()
        conn.close()

        return redirect('/login')

    return render_template('signup.html')

# LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db()
        cur = conn.cursor()

        cur.execute(
            "SELECT * FROM user WHERE username=? AND password=?",
            (username, password)
        )
        user = cur.fetchone()

        conn.close()

        if user:
            session['username'] = username
            return redirect('/dashboard')   # existing dashboard page
        else:
            return "Invalid Username or Password ❌"

    return render_template('login.html')

# DASHBOARD
@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

# INCOME TAX
@app.route('/income_tax', methods=['GET','POST'])
def income_tax():
    result = None

    if request.method == 'POST':
        name = request.form['name']
        pan = request.form['pan']
        age = int(request.form['age'])
        gender = request.form['gender']
        income = float(request.form['income'])
        deduction = float(request.form['deduction'])

        taxable = income - deduction
        tax = 0

        if taxable <= 250000:
            tax = 0
            slab = "0%"
        elif taxable <= 500000:
            tax = (taxable - 250000) * 0.05
            slab = "5%"
        elif taxable <= 1000000:
            tax = (250000 * 0.05) + (taxable - 500000) * 0.2
            slab = "20%"
        else:
            tax = (250000 * 0.05) + (500000 * 0.2) + ((taxable - 1000000) * 0.3)
            slab = "30%"
        tax = round(tax, 2)
        username = session.get('username', 'guest')
        
        conn = get_db()
        cur = conn.cursor()
        print("Saving:", name, pan, tax, slab)
        cur.execute("""
        INSERT INTO tax (name, pan, age, gender, income, deduction, tax, slab, username)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,(name,pan,age,gender,income,deduction,tax, slab, username))
        conn.commit()
        conn.close()

        result = {"name":name,"pan":pan,"tax":tax}

    return render_template('income_tax.html', result=result)

# VIEW TAX
@app.route('/view_tax')
def view_tax():
    conn = get_db()
    cur = conn.cursor()

    username = session['username']

    cur.execute("SELECT * FROM tax WHERE username=?", (username,))
    data = cur.fetchall()

    conn.close()

    return render_template('view_tax.html', data=data)
#delete tax
@app.route('/delete_tax/<int:id>')
def delete_tax(id):
    conn = get_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM tax WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect('/view_tax')

# GST (INVOICE SYSTEM)
@app.route('/gst', methods=['GET','POST'])
def gst():
    result = None

    if request.method == 'POST':
        gstin = request.form['gstin']
        rate = float(request.form['rate'])

        qty_list = request.form.getlist('qty[]')
        price_list = request.form.getlist('price[]')

        total_amount = 0

        for q,p in zip(qty_list,price_list):
            total_amount += int(q) * float(p)

        gst_amt = total_amount * rate / 100
        cgst = gst_amt / 2
        sgst = gst_amt / 2
        total = total_amount + gst_amt

        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
        INSERT INTO gst (gstin, amount, rate, gst, cgst, sgst, total)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,(gstin,total_amount,rate,gst_amt,cgst,sgst,total))
        conn.commit()
        conn.close()

        result = {"amount":total_amount,"gst":gst_amt,"cgst":cgst,"sgst":sgst,"total":total}

    return render_template('gst.html', result=result)

# VIEW GST
@app.route('/view_gst')
def view_gst():
    conn = get_db()
    cur = conn.cursor()

    search = request.args.get('search')

    if search:
        cur.execute("SELECT * FROM gst WHERE gstin LIKE ?",('%'+search+'%',))
    else:
        cur.execute("SELECT * FROM gst")

    data = cur.fetchall()
    conn.close()

    return render_template('view_gst.html', data=data)
#delete gst
@app.route('/delete_gst/<int:id>')
def delete_gst(id):
    conn = get_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM gst WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect('/view_gst')

# PDF TOOLS
@app.route('/pdf')
def pdf():
    return render_template('pdf_tools.html')


# ---------------- MERGE PDF ----------------
@app.route('/merge_pdf', methods=['POST'])
def merge_pdf():
    files = request.files.getlist('files')

    merger = PdfMerger()

    for file in files:
        merger.append(file)

    output = "static/merged.pdf"
    merger.write(output)
    merger.close()

    return send_file(output, as_attachment=True)
# ---------------- SPLIT PDF ----------------
from flask import send_file

@app.route('/split_pdf', methods=['POST'])
def split_pdf():
    file = request.files['file']

    reader = PdfReader(file)
    writer = PdfWriter()
    writer.add_page(reader.pages[0])

    output = "static/split.pdf"
    with open(output, "wb") as f:
        writer.write(f)

    return send_file(output, as_attachment=True)
# ---------------- IMAGE TO PDF ----------------
@app.route('/image_to_pdf', methods=['POST'])
def image_to_pdf():
    file = request.files['file']

    # file save करो पहले
    image_path = os.path.join("static", file.filename)
    file.save(image_path)

    # PDF बनाओ
    output = "static/output.pdf"
    c = canvas.Canvas(output)
    c.drawImage(image_path, 100, 500, width=300, height=300)
    c.save()

    return send_file(output, as_attachment=True)
# PDF TO WORD
@app.route('/pdf_to_word', methods=['POST'])
def pdf_to_word():
    file = request.files['pdf']
    with open("static/output.docx","wb") as f:
        f.write(file.read())
    return "<a href='/static/output.docx'>Download Word</a>"

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact', methods=['GET','POST'])
def contact():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        message = request.form['message']

        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO contact (name,email,message) VALUES (?,?,?)",
                    (name,email,message))
        conn.commit()
        conn.close()

        return "Message Sent Successfully ✅"

    return render_template('contact.html')

@app.route('/view_contact')
def view_contact():
    if session.get('username') != "shravani":
        return "Access Denied ❌"

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM contact")
    data = cur.fetchall()

    conn.close()

    return render_template('view_contact.html', data=data)
@app.route('/emi', methods=['GET','POST'])
def emi():
    result = None

    if request.method == 'POST':
        p = float(request.form['amount'])
        r = float(request.form['rate']) / 12 / 100
        n = int(request.form['months'])

        emi = (p * r * (1+r)**n) / ((1+r)**n - 1)
        emi = round(emi, 2)

        total_payment = round(emi * n, 2)
        total_interest = round(total_payment - p, 2)

        # Smart suggestion
        if total_interest > p:
            suggestion = "High interest! Try reducing loan tenure."
        elif total_interest > p * 0.5:
            suggestion = "Moderate interest. Plan wisely."
        else:
            suggestion = "Good loan plan 👍"

        result = {
            "emi": emi,
            "total": total_payment,
            "interest": total_interest,
            "suggestion": suggestion
        }

    return render_template('emi.html', result=result)
@app.route('/investment', methods=['GET','POST'])
def investment():
    result = None

    if request.method == 'POST':
        principal = float(request.form['principal'])
        rate = float(request.form['rate'])
        time = float(request.form['time'])

        amount = principal * ((1 + rate/100) ** time)
        interest = amount - principal
        profit_percent = (interest / principal) * 100

        # Smart status
        if profit_percent < 20:
            status = "Low Return ⚠"
            suggestion = "Consider increasing tenure or interest options."
        elif profit_percent < 50:
            status = "Good Return 👍"
            suggestion = "This is a balanced investment plan."
        else:
            status = "Excellent Return ✅"
            suggestion = "Very profitable investment plan."

        result = {
            "principal": principal,
            "amount": round(amount, 2),
            "interest": round(interest, 2),
            "profit_percent": round(profit_percent, 2),
            "status": status,
            "suggestion": suggestion
        }

    return render_template('investment.html', result=result)

# LOGOUT
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    app.run(debug=True)