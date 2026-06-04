from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sqlite3
import webview
import threading
import uvicorn
import os

app = FastAPI(title="نظام شركة المصطفى")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def init_db():
    conn = sqlite3.connect("winch_system.db")
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS operations (
        id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, winch_name TEXT, op_type TEXT, amount REAL, client TEXT, notes TEXT)''')
    
    cursor.execute('''CREATE TABLE IF NOT EXISTS salaries (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        emp_name TEXT, role TEXT, winch_name TEXT, basic REAL, 
        attended_days INTEGER, absent_days INTEGER, 
        advances REAL, deductions REAL, bonuses REAL, net REAL, date TEXT)''')
        
    cursor.execute('''CREATE TABLE IF NOT EXISTS invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT, inv_id TEXT, date TEXT, client TEXT, total REAL, paid REAL, remaining REAL, status TEXT)''')
    conn.commit()
    conn.close()

init_db()

class LoginData(BaseModel):
    username: str
    password: str

class Operation(BaseModel):
    date: str
    winch_name: str
    op_type: str
    amount: float
    client: str
    notes: str

# هنا السطر 39 اللي كان فيه المشكلة.. اتفك واتكتب صح عشان ميحصلش أي خطأ
class Salary(BaseModel):
    emp_name: str
    role: str
    winch_name: str
    basic: float
    attended_days: int
    absent_days: int
    advances: float
    deductions: float
    bonuses: float
    date: str

class Invoice(BaseModel):
    inv_id: str
    date: str
    client: str
    total: float
    paid: float

@app.post("/api/login")
def login(data: LoginData):
    if data.username == "mohamed" and data.password == "123":
        return {"success": True}
    raise HTTPException(status_code=401, detail="بيانات الدخول غير صحيحة")

@app.post("/api/operations")
def add_op(op: Operation):
    conn = sqlite3.connect("winch_system.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO operations (date, winch_name, op_type, amount, client, notes) VALUES (?, ?, ?, ?, ?, ?)",
                   (op.date, op.winch_name, op.op_type, op.amount, op.client, op.notes))
    conn.commit()
    conn.close()
    return {"success": True}

@app.get("/api/operations")
def get_ops():
    conn = sqlite3.connect("winch_system.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM operations ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.post("/api/salaries")
def add_salary(s: Salary):
    net = s.basic + s.bonuses - s.advances - s.deductions
    conn = sqlite3.connect("winch_system.db")
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO salaries 
                   (emp_name, role, winch_name, basic, attended_days, absent_days, advances, deductions, bonuses, net, date) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                   (s.emp_name, s.role, s.winch_name, s.basic, s.attended_days, s.absent_days, s.advances, s.deductions, s.bonuses, net, s.date))
    conn.commit()
    conn.close()
    return {"success": True}

@app.get("/api/salaries")
def get_salaries():
    conn = sqlite3.connect("winch_system.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM salaries ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.post("/api/invoices")
def add_invoice(inv: Invoice):
    remaining = inv.total - inv.paid
    status = "خالصة" if remaining <= 0 else "متبقي"
    conn = sqlite3.connect("winch_system.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO invoices (inv_id, date, client, total, paid, remaining, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (inv.inv_id, inv.date, inv.client, inv.total, inv.paid, remaining, status))
    conn.commit()
    conn.close()
    return {"success": True}

@app.get("/api/invoices")
def get_invoices():
    conn = sqlite3.connect("winch_system.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM invoices ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.get("/api/dashboard")
def get_dashboard():
    conn = sqlite3.connect("winch_system.db")
    cursor = conn.cursor()
    
    cursor.execute("SELECT SUM(amount) FROM operations WHERE op_type = 'إيراد'")
    rev_ops = cursor.fetchone()[0] or 0.0
    cursor.execute("SELECT SUM(amount) FROM operations WHERE op_type = 'مصروف'")
    exp_ops = cursor.fetchone()[0] or 0.0
    cursor.execute("SELECT SUM(net) FROM salaries")
    total_salaries = cursor.fetchone()[0] or 0.0
    cursor.execute("SELECT SUM(paid) FROM invoices")
    inv_paid = cursor.fetchone()[0] or 0.0

    total_revenue = rev_ops + inv_paid
    total_expenses = exp_ops + total_salaries
    net_profit = total_revenue - total_expenses

    winches = ["الونش الكبير", "الونش الصغير", "الورشة"]
    winch_stats = {}
    for w in winches:
        cursor.execute("SELECT SUM(amount) FROM operations WHERE op_type = 'إيراد' AND winch_name = ?", (w,))
        w_rev = cursor.fetchone()[0] or 0.0
        
        cursor.execute("SELECT SUM(amount) FROM operations WHERE op_type = 'مصروف' AND winch_name = ?", (w,))
        w_exp = cursor.fetchone()[0] or 0.0
        
        cursor.execute("SELECT SUM(net) FROM salaries WHERE winch_name = ?", (w,))
        w_sals = cursor.fetchone()[0] or 0.0
        
        total_w_expenses = w_exp + w_sals
        
        winch_stats[w] = {
            "revenue": w_rev,
            "expenses": total_w_expenses,
            "profit": w_rev - total_w_expenses
        }
        
    conn.close()
    
    return {
        "overall": {
            "revenue": total_revenue, "expenses": total_expenses, "profit": net_profit
        },
        "winches": winch_stats
    }

# مسار الويب عشان الموبايل
@app.get("/")
def home():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    return FileResponse(os.path.join(current_dir, "index.html"))

def run_server():
    uvicorn.run(app, host="0.0.0.0", port=8000)

if __name__ == "__main__":
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    
    current_dir = os.path.dirname(os.path.abspath(__file__))
    html_path = os.path.join(current_dir, "index.html")
    webview.create_window("شركة المصطفى - النظام المحاسبي المتكامل", html_path, width=1200, height=800)
    webview.start()