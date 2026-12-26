#!/usr/bin/env python3
import csv
import datetime as dt
import io
import os
import statistics
import time
from functools import wraps
from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for
import psycopg2
from psycopg2.extras import RealDictCursor
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "pc-retail-erp-v3-2026")

def _load_dotenv():
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                os.environ.setdefault(k, v)

_load_dotenv()

PG_CONFIG = {
    "host": os.environ.get("PGHOST", "localhost"),
    "port": int(os.environ.get("PGPORT", "5432")),
    "dbname": os.environ.get("PGDATABASE", "retail_dw"),
    "user": os.environ.get("PGUSER", "postgres"),
    "password": os.environ.get("PGPASSWORD", "123"),
}

def get_db():
    return psycopg2.connect(**PG_CONFIG)

def _ensure_olist_data():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('oltp.orders')")
            has_oltp = cur.fetchone()[0] is not None
            olist_cnt = 0
            fact_cnt = 0
            if has_oltp:
                cur.execute("SELECT COUNT(*) FROM oltp.orders WHERE order_code LIKE 'OL-%'")
                olist_cnt = cur.fetchone()[0]
                cur.execute("SELECT to_regclass('dw.fact_sales')")
                if cur.fetchone()[0] is not None:
                    cur.execute("SELECT COUNT(*) FROM dw.fact_sales")
                    fact_cnt = cur.fetchone()[0]
        if olist_cnt > 50000 and fact_cnt > 50000:
            return
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('olist_stg.orders')")
            has_stg = cur.fetchone()[0] is not None
            stg_cnt = 0
            if has_stg:
                cur.execute("SELECT COUNT(*) FROM olist_stg.orders")
                stg_cnt = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    if stg_cnt > 0:
        print("Dang nap & chuan hoa du lieu Olist (BRL)...", flush=True)
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "load_olist", os.path.join(root, "scripts", "load_olist_to_oltp_dw.py")
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.main()
    else:
        import subprocess
        import sys
        subprocess.run([sys.executable, os.path.join(root, "scripts", "download_olist.py")], check=True)

def init_app_schema():
    _ensure_olist_data()
    sql_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "sql",
        "07_webapp_tables.sql",
    )
    with get_db() as conn:
        with conn.cursor() as cur:
            if os.path.exists(sql_path):
                with open(sql_path, encoding="utf-8") as f:
                    cur.execute(f.read())
            defaults = [
                ("admin", "admin123", "Nguyễn Quản Trị", "admin", None),
                ("nhanvien", "staff123", "Trần Thu Ngân", "staff", 1),
                ("nhanvien2", "staff123", "Lê Kho Vận", "staff", 2),
            ]
            for uname, raw_pw, fname, role, sid in defaults:
                cur.execute("SELECT 1 FROM app.users WHERE username = %s", (uname,))
                if not cur.fetchone():
                    cur.execute(
                        """
                        INSERT INTO app.users (username, password_hash, full_name, role, store_id)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (uname, generate_password_hash(raw_pw), fname, role, sid),
                    )
        conn.commit()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for("login"))
        if session["user"]["role"] != "admin":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Forbidden"}), 403
            return redirect(url_for("staff_dashboard"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/")
def index():
    if "user" not in session:
        return redirect(url_for("login"))
    return redirect(url_for("admin_dashboard" if session["user"]["role"] == "admin" else "staff_dashboard"))

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        with get_db() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    "SELECT user_id, username, password_hash, full_name, role, store_id, is_active FROM app.users WHERE username = %s",
                    (username,),
                )
                u = cur.fetchone()
        if not u or not check_password_hash(u["password_hash"], password):
            error = "Sai tài khoản hoặc mật khẩu."
        elif not u["is_active"]:
            error = "Tài khoản đang bị khóa."
        else:
            session["user"] = {
                "user_id": u["user_id"], "username": u["username"],
                "full_name": u["full_name"], "role": u["role"], "store_id": u["store_id"],
            }
            return redirect(url_for("admin_dashboard" if u["role"] == "admin" else "staff_dashboard"))
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/staff")
@login_required
def staff_dashboard():
    return render_template("staff.html", user=session["user"])

@app.route("/admin")
@admin_required
def admin_dashboard():
    return render_template("admin.html", user=session["user"])

@app.route("/api/meta")
@login_required
def api_meta():
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT store_id, store_name, channel_type FROM oltp.stores ORDER BY store_id")
            stores = cur.fetchall()
            cur.execute("SELECT category_id, category_code, category_name FROM oltp.categories ORDER BY category_id")
            categories = cur.fetchall()
            cur.execute("SELECT brand_id, brand_name FROM oltp.brands ORDER BY brand_id")
            brands = cur.fetchall()
            cur.execute("SELECT DISTINCT d.year FROM dw.fact_sales f JOIN dw.dim_date d ON f.date_key = d.date_key ORDER BY d.year")
            years = [r["year"] for r in cur.fetchall()]
    return jsonify({"stores": stores, "categories": categories, "brands": brands, "years": years})

@app.route("/api/products")
@login_required
def api_products():
    q = (request.args.get("q") or "").strip().lower()
    cat = (request.args.get("category") or "ALL").strip()
    brand = (request.args.get("brand") or "ALL").strip()
    stock_filter = (request.args.get("stock") or "ALL").strip()
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT p.product_id, p.sku, p.product_name, p.category_id, c.category_code, c.category_name,
                       p.brand_id, b.brand_name, p.list_price, p.standard_cost,
                       ROUND(100.0 * (p.list_price - p.standard_cost) / NULLIF(p.list_price, 0), 1) AS margin_pct,
                       COALESCE(inv.qty_on_hand, 0) AS qty_on_hand,
                       COALESCE(inv.min_stock, 5) AS min_stock,
                       TO_CHAR(inv.updated_at, 'DD/MM/YYYY HH24:MI') AS updated_at
                FROM oltp.products p
                JOIN oltp.categories c ON p.category_id = c.category_id
                JOIN oltp.brands b ON p.brand_id = b.brand_id
                LEFT JOIN app.inventory_stock inv ON p.product_id = inv.product_id
                ORDER BY p.product_id LIMIT 300
            """)
            rows = cur.fetchall()
    if q:
        rows = [r for r in rows if q in r["sku"].lower() or q in r["product_name"].lower() or q in r["brand_name"].lower()]
    if cat != "ALL":
        rows = [r for r in rows if r["category_code"] == cat]
    if brand != "ALL":
        rows = [r for r in rows if r["brand_name"] == brand]
    if stock_filter == "LOW":
        rows = [r for r in rows if 0 < r["qty_on_hand"] <= r["min_stock"]]
    elif stock_filter == "OUT":
        rows = [r for r in rows if r["qty_on_hand"] == 0]
    elif stock_filter == "OK":
        rows = [r for r in rows if r["qty_on_hand"] > r["min_stock"]]
    return jsonify(rows)

@app.route("/api/customers/search")
@login_required
def api_customers_search():
    q = (request.args.get("q") or "").strip()
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if q:
                cur.execute(
                    "SELECT customer_id, customer_code, segment, city FROM oltp.customers WHERE customer_code ILIKE %s OR segment ILIKE %s OR city ILIKE %s ORDER BY customer_id LIMIT 30",
                    (f"%{q}%", f"%{q}%", f"%{q}%"),
                )
            else:
                cur.execute("SELECT customer_id, customer_code, segment, city FROM oltp.customers ORDER BY customer_id LIMIT 30")
            return jsonify(cur.fetchall())

@app.route("/api/pos/checkout", methods=["POST"])
@login_required
def api_pos_checkout():
    data = request.get_json(force=True)
    store_id = int(data["store_id"])
    customer_id = int(data.get("customer_id") or 1)
    payment_method = (data.get("payment_method") or "Tiền mặt").strip()
    split_pay = bool(data.get("split_payment", False))
    items = data.get("items") or []
    note = (data.get("note") or "").strip()
    if not items:
        return jsonify({"error": "Giỏ hàng trống."}), 400

    today = dt.date.today()
    date_key = int(today.strftime("%Y%m%d"))

    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            prepared, order_total = [], 0
            for it in items:
                pid, qty = int(it["product_id"]), int(it["quantity"])
                disc = float(it.get("discount_pct") or 0) / 100.0
                if qty <= 0:
                    return jsonify({"error": "Số lượng phải > 0"}), 400
                cur.execute("""
                    SELECT p.product_id, p.sku, p.product_name, p.list_price, p.standard_cost,
                           COALESCE(inv.qty_on_hand, 0) AS qty_on_hand
                    FROM oltp.products p
                    LEFT JOIN app.inventory_stock inv ON p.product_id = inv.product_id
                    WHERE p.product_id = %s FOR UPDATE OF inv
                """, (pid,))
                prod = cur.fetchone()
                if not prod or prod["qty_on_hand"] < qty:
                    return jsonify({"error": f"SKU {prod['sku'] if prod else pid} không đủ tồn kho."}), 400
                up = round(float(it.get("unit_price") or prod["list_price"]), 2)
                uc = round(float(prod["standard_cost"]), 2)
                lrev = round(up * qty * (1.0 - disc), 2)
                lcost = round(uc * qty, 2)
                order_total += lrev
                prepared.append({
                    "product_id": pid, "sku": prod["sku"], "product_name": prod["product_name"],
                    "qty": qty, "unit_price": up, "unit_cost": uc, "disc": disc,
                    "line_rev": lrev, "line_cost": lcost, "new_stock": prod["qty_on_hand"] - qty,
                })

            cur.execute(
                "INSERT INTO dw.dim_date (date_key, full_date, year, quarter, month, month_label) VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (date_key) DO NOTHING",
                (date_key, today, today.year, (today.month - 1) // 3 + 1, today.month, today.strftime("%Y-%m")),
            )
            cur.execute("SELECT COALESCE(MAX(order_id), 0) + 1 AS nid FROM oltp.orders")
            order_id = cur.fetchone()["nid"]
            order_code = f"ORD{order_id:05d}"

            cur.execute(
                "INSERT INTO oltp.orders VALUES (%s,%s,%s,%s,%s,'Completed',%s)",
                (order_id, order_code, today, customer_id, store_id, order_total),
            )
            cur.execute("SELECT COALESCE(MAX(order_item_id), 0) AS mid FROM oltp.order_items")
            next_iid = cur.fetchone()["mid"] + 1
            for p in prepared:
                cur.execute(
                    "INSERT INTO oltp.order_items VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (next_iid, order_id, p["product_id"], p["qty"], p["unit_price"], p["unit_cost"], p["disc"], p["line_rev"], p["line_cost"]),
                )
                cur.execute("""
                    INSERT INTO dw.fact_sales (order_item_id, order_id, date_key, product_key, customer_key, store_key,
                        order_status, quantity, gross_revenue, cost_of_goods, gross_profit)
                    VALUES (%s,%s,%s,%s,%s,%s,'Completed',%s,%s,%s,%s) ON CONFLICT (order_item_id) DO NOTHING
                """, (next_iid, order_id, date_key, p["product_id"], customer_id, store_id, p["qty"], p["line_rev"], p["line_cost"], p["line_rev"] - p["line_cost"]))
                cur.execute("UPDATE app.inventory_stock SET qty_on_hand=%s, updated_at=CURRENT_TIMESTAMP WHERE product_id=%s", (p["new_stock"], p["product_id"]))
                cur.execute(
                    "INSERT INTO app.stock_movements (product_id, store_id, movement_type, quantity, unit_price, note, created_by) VALUES (%s,%s,'OUT',%s,%s,%s,%s)",
                    (p["product_id"], store_id, p["qty"], p["unit_price"], f"POS {order_code}" + (f" - {note}" if note else ""), session["user"]["username"]),
                )
                next_iid += 1

            cur.execute("SELECT COALESCE(MAX(payment_id), 0) AS pid FROM oltp.payments")
            npid = cur.fetchone()["pid"] + 1
            if split_pay and order_total >= 500:
                dep = round(order_total * 0.4, 2)
                cur.execute("INSERT INTO oltp.payments VALUES (%s,%s,'Chuyển khoản',%s,%s)", (npid, order_id, dep, today))
                cur.execute("INSERT INTO oltp.payments VALUES (%s,%s,'Tiền mặt',%s,%s)", (npid + 1, order_id, order_total - dep, today))
            else:
                cur.execute("INSERT INTO oltp.payments VALUES (%s,%s,%s,%s,%s)", (npid, order_id, payment_method, order_total, today))

            cur.execute(
                "INSERT INTO app.cash_transactions (store_id, tx_type, payment_method, amount_vnd, description, created_by) VALUES (%s,'IN',%s,%s,%s,%s)",
                (store_id, payment_method, order_total, f"Thu đơn hàng {order_code}", session["user"]["username"]),
            )
        conn.commit()
    return jsonify({"status": "ok", "order_code": order_code, "order_date": today.strftime("%d/%m/%Y"), "order_total": order_total, "items": prepared})

@app.route("/api/stock-movements", methods=["GET", "POST"])
@login_required
def api_stock_movements():
    if request.method == "POST":
        d = request.get_json(force=True)
        pid, sid, mt, qty, up = int(d["product_id"]), int(d["store_id"]), d["movement_type"], int(d["quantity"]), round(float(d.get("unit_price") or 0), 2)
        note = (d.get("note") or "").strip()
        if mt not in ("IN", "OUT") or qty <= 0:
            return jsonify({"error": "Dữ liệu không hợp lệ"}), 400
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT qty_on_hand FROM app.inventory_stock WHERE product_id=%s FOR UPDATE", (pid,))
                row = cur.fetchone()
                cur_q = row[0] if row else 0
                if mt == "OUT" and cur_q < qty:
                    return jsonify({"error": f"Tồn kho ({cur_q}) không đủ xuất {qty}"}), 400
                new_q = cur_q + qty if mt == "IN" else cur_q - qty
                cur.execute("UPDATE app.inventory_stock SET qty_on_hand=%s, updated_at=CURRENT_TIMESTAMP WHERE product_id=%s", (new_q, pid))
                cur.execute(
                    "INSERT INTO app.stock_movements (product_id, store_id, movement_type, quantity, unit_price, note, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (pid, sid, mt, qty, up, note, session["user"]["username"]),
                )
            conn.commit()
        return jsonify({"status": "ok", "new_qty": new_q})

    mt = request.args.get("type", "ALL")
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT m.movement_id, m.movement_type, m.quantity, m.unit_price, (m.quantity*m.unit_price) AS total_value,
                       m.note, m.created_by, TO_CHAR(m.created_at, 'DD/MM/YYYY HH24:MI') AS created_at,
                       p.sku, p.product_name, s.store_name
                FROM app.stock_movements m
                JOIN oltp.products p ON m.product_id = p.product_id
                JOIN oltp.stores s ON m.store_id = s.store_id
            """
            params = []
            if mt in ("IN", "OUT"):
                sql += " WHERE m.movement_type = %s"
                params.append(mt)
            sql += " ORDER BY m.movement_id DESC LIMIT 150"
            cur.execute(sql, params)
            return jsonify(cur.fetchall())

@app.route("/api/inventory/adjust", methods=["POST"])
@login_required
def api_inventory_adjust():
    d = request.get_json(force=True)
    pid, qty = int(d["product_id"]), int(d["qty_on_hand"])
    if qty < 0:
        return jsonify({"error": "Số lượng không hợp lệ"}), 400
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE app.inventory_stock SET qty_on_hand=%s, updated_at=CURRENT_TIMESTAMP WHERE product_id=%s", (qty, pid))
        conn.commit()
    return jsonify({"status": "ok"})

@app.route("/api/cash", methods=["GET", "POST"])
@login_required
def api_cash():
    if request.method == "POST":
        d = request.get_json(force=True)
        sid, tt, amt = int(d["store_id"]), d["tx_type"], round(float(d["amount_vnd"]), 2)
        if tt not in ("IN", "OUT") or amt <= 0:
            return jsonify({"error": "Dữ liệu không hợp lệ"}), 400
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO app.cash_transactions (store_id, tx_type, payment_method, amount_vnd, description, created_by) VALUES (%s,%s,%s,%s,%s,%s)",
                    (sid, tt, d.get("payment_method") or "Tiền mặt", amt, (d.get("description") or "").strip(), session["user"]["username"]),
                )
            conn.commit()
        return jsonify({"status": "ok"})

    tt = request.args.get("type", "ALL")
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT c.tx_id, c.tx_type, c.payment_method, c.amount_vnd, c.description,
                       c.created_by, TO_CHAR(c.created_at, 'DD/MM/YYYY HH24:MI') AS created_at, s.store_name
                FROM app.cash_transactions c JOIN oltp.stores s ON c.store_id = s.store_id
            """
            params = []
            if tt in ("IN", "OUT"):
                sql += " WHERE c.tx_type = %s"
                params.append(tt)
            sql += " ORDER BY c.tx_id DESC LIMIT 150"
            cur.execute(sql, params)
            items = cur.fetchall()
            cur.execute("""
                SELECT COALESCE(SUM(CASE WHEN tx_type='IN' THEN amount_vnd ELSE 0 END),0) AS total_in,
                       COALESCE(SUM(CASE WHEN tx_type='OUT' THEN amount_vnd ELSE 0 END),0) AS total_out
                FROM app.cash_transactions
            """)
            summary = cur.fetchone()
    return jsonify({"items": items, "summary": summary})

@app.route("/api/export/<target>")
@login_required
def api_export_csv(target):
    buf = io.StringIO()
    w = csv.writer(buf)
    with get_db() as conn:
        with conn.cursor() as cur:
            if target == "inventory":
                cur.execute("""
                    SELECT p.sku, p.product_name, c.category_code, b.brand_name, p.list_price, p.standard_cost, inv.qty_on_hand
                    FROM oltp.products p JOIN oltp.categories c ON p.category_id=c.category_id
                    JOIN oltp.brands b ON p.brand_id=b.brand_id JOIN app.inventory_stock inv ON p.product_id=inv.product_id ORDER BY p.product_id
                """)
                w.writerow(["SKU", "TenSanPham", "DanhMuc", "Hang", "GiaBan", "GiaVon", "TonKho"])
            elif target == "cash":
                cur.execute("SELECT c.tx_id, TO_CHAR(c.created_at,'YYYY-MM-DD HH24:MI'), c.tx_type, s.store_name, c.payment_method, c.amount_vnd, c.description, c.created_by FROM app.cash_transactions c JOIN oltp.stores s ON c.store_id=s.store_id ORDER BY c.tx_id DESC")
                w.writerow(["MaPhieu", "ThoiGian", "Loai", "CuaHang", "HinhThuc", "SoTien", "NoiDung", "NguoiLap"])
            elif target == "movements":
                cur.execute("SELECT m.movement_id, TO_CHAR(m.created_at,'YYYY-MM-DD HH24:MI'), m.movement_type, p.sku, p.product_name, s.store_name, m.quantity, m.unit_price, m.note, m.created_by FROM app.stock_movements m JOIN oltp.products p ON m.product_id=p.product_id JOIN oltp.stores s ON m.store_id=s.store_id ORDER BY m.movement_id DESC")
                w.writerow(["MaPhieu", "ThoiGian", "Loai", "SKU", "TenSanPham", "Kho", "SL", "DonGia", "GhiChu", "NguoiLap"])
            else:
                return jsonify({"error": "Invalid"}), 400
            for r in cur.fetchall():
                w.writerow(r)
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={target}_{dt.date.today().isoformat()}.csv"})

@app.route("/api/admin/bi-summary")
@admin_required
def api_admin_bi_summary():
    granularity = request.args.get("granularity", "month")  # week | month | quarter | year
    year = request.args.get("year", "ALL")
    quarter = request.args.get("quarter", "ALL")
    channel = request.args.get("channel", "ALL")
    category = request.args.get("category", "ALL")
    brand = request.args.get("brand", "ALL")
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()

    where_clauses = ["f.order_status = 'Completed'"]
    params = []
    if year.isdigit():
        where_clauses.append("d.year = %s")
        params.append(int(year))
    if quarter in ("1", "2", "3", "4"):
        where_clauses.append("d.quarter = %s")
        params.append(int(quarter))
    if channel in ("Offline", "Online"):
        where_clauses.append("ds.channel_type = %s")
        params.append(channel)
    if category != "ALL":
        where_clauses.append("dp.category_code = %s")
        params.append(category)
    if brand != "ALL":
        where_clauses.append("dp.brand_name = %s")
        params.append(brand)
    if date_from:
        where_clauses.append("d.full_date >= %s::DATE")
        params.append(date_from)
    if date_to:
        where_clauses.append("d.full_date <= %s::DATE")
        params.append(date_to)
    where_sql = " AND ".join(where_clauses)

    if granularity == "week":
        period_expr = "TO_CHAR(d.full_date, 'IYYY-\"W\"IW')"
    elif granularity == "quarter":
        period_expr = "d.year::TEXT || '-Q' || d.quarter::TEXT"
    elif granularity == "year":
        period_expr = "d.year::TEXT"
    else:
        period_expr = "d.month_label"

    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(f"""
                WITH filtered AS (
                    SELECT f.*
                    FROM dw.fact_sales f
                    JOIN dw.dim_date d ON f.date_key = d.date_key
                    JOIN dw.dim_store ds ON f.store_key = ds.store_key
                    JOIN dw.dim_product dp ON f.product_key = dp.product_key
                    WHERE {where_sql}
                ),
                cust AS (SELECT customer_key, COUNT(DISTINCT order_id) AS cnt FROM filtered GROUP BY customer_key)
                SELECT
                    COALESCE(SUM(gross_revenue), 0) AS total_revenue,
                    COALESCE(SUM(cost_of_goods), 0) AS total_freight,
                    COALESCE(SUM(quantity), 0) AS total_units,
                    COUNT(DISTINCT order_id) AS completed_orders,
                    COALESCE(ROUND(SUM(gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT order_id), 0), 2), 0) AS aov,
                    COALESCE(SUM(gross_profit), 0) AS total_profit,
                    COALESCE(ROUND(100.0 * SUM(gross_profit) / NULLIF(SUM(gross_revenue), 0), 2), 0) AS gross_margin_pct,
                    (SELECT COUNT(*) FROM cust WHERE cnt >= 2) AS repeat_customers,
                    (SELECT COUNT(*) FROM cust) AS total_customers,
                    COALESCE(ROUND(100.0 * (SELECT COUNT(*) FROM cust WHERE cnt >= 2) / NULLIF((SELECT COUNT(*) FROM cust), 0), 2), 0) AS repeat_rate_pct
                FROM filtered
            """, params)
            kpis = cur.fetchone()

            cur.execute("""
                SELECT COALESCE(SUM(inv.qty_on_hand * p.standard_cost), 0) AS stock_value,
                       COALESCE(SUM(inv.qty_on_hand), 0) AS stock_units,
                       COUNT(*) FILTER (WHERE inv.qty_on_hand <= inv.min_stock) AS low_stock_count
                FROM app.inventory_stock inv JOIN oltp.products p ON inv.product_id = p.product_id
            """)
            inv_kpi = cur.fetchone()

            cur.execute(f"""
                SELECT {period_expr} AS period_label,
                       COUNT(DISTINCT f.order_id) AS orders,
                       SUM(f.gross_revenue) AS revenue,
                       SUM(f.gross_profit) AS profit,
                       ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS margin_pct
                FROM dw.fact_sales f
                JOIN dw.dim_date d ON f.date_key = d.date_key
                JOIN dw.dim_store ds ON f.store_key = ds.store_key
                JOIN dw.dim_product dp ON f.product_key = dp.product_key
                WHERE {where_sql}
                GROUP BY period_label
                ORDER BY period_label
            """, params)
            trend = cur.fetchall()

            cur.execute(f"""
                SELECT dp.category_name, dp.category_code, SUM(f.quantity) AS qty,
                       SUM(f.gross_revenue) AS revenue, SUM(f.gross_profit) AS profit,
                       ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS margin_pct
                FROM dw.fact_sales f
                JOIN dw.dim_date d ON f.date_key = d.date_key
                JOIN dw.dim_store ds ON f.store_key = ds.store_key
                JOIN dw.dim_product dp ON f.product_key = dp.product_key
                WHERE {where_sql}
                GROUP BY dp.category_name, dp.category_code ORDER BY revenue DESC
            """, params)
            categories = cur.fetchall()

            cur.execute(f"""
                SELECT dp.brand_name, COUNT(DISTINCT f.order_id) AS orders,
                       SUM(f.gross_revenue) AS revenue,
                       ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS margin_pct
                FROM dw.fact_sales f
                JOIN dw.dim_date d ON f.date_key = d.date_key
                JOIN dw.dim_store ds ON f.store_key = ds.store_key
                JOIN dw.dim_product dp ON f.product_key = dp.product_key
                WHERE {where_sql}
                GROUP BY dp.brand_name ORDER BY revenue DESC LIMIT 10
            """, params)
            brands = cur.fetchall()

            cur.execute(f"""
                SELECT ds.store_name, ds.channel_type, COUNT(DISTINCT f.order_id) AS orders,
                       SUM(f.gross_revenue) AS revenue, SUM(f.gross_profit) AS profit,
                       ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2) AS margin_pct
                FROM dw.fact_sales f
                JOIN dw.dim_date d ON f.date_key = d.date_key
                JOIN dw.dim_store ds ON f.store_key = ds.store_key
                JOIN dw.dim_product dp ON f.product_key = dp.product_key
                WHERE {where_sql}
                GROUP BY ds.store_name, ds.channel_type ORDER BY revenue DESC
            """, params)
            stores = cur.fetchall()

            cur.execute(f"""
                SELECT dc.segment, COUNT(DISTINCT f.order_id) AS orders, SUM(f.gross_revenue) AS revenue,
                       ROUND(SUM(f.gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS aov
                FROM dw.fact_sales f
                JOIN dw.dim_date d ON f.date_key = d.date_key
                JOIN dw.dim_store ds ON f.store_key = ds.store_key
                JOIN dw.dim_product dp ON f.product_key = dp.product_key
                JOIN dw.dim_customer dc ON f.customer_key = dc.customer_key
                WHERE {where_sql}
                GROUP BY dc.segment ORDER BY revenue DESC
            """, params)
            segments = cur.fetchall()

            cur.execute("""
                SELECT 'OLTP (3NF)' AS nguon, COUNT(DISTINCT o.order_id) AS all_orders, COUNT(oi.order_item_id) AS all_items,
                       COUNT(DISTINCT CASE WHEN o.order_status='Completed' THEN o.order_id END) AS comp_orders,
                       SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue ELSE 0 END) AS rev,
                       SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue - oi.line_cost ELSE 0 END) AS prof
                FROM oltp.orders o JOIN oltp.order_items oi ON o.order_id = oi.order_id
                UNION ALL
                SELECT 'Star Schema (DW)', COUNT(DISTINCT order_id), COUNT(order_item_id),
                       COUNT(DISTINCT CASE WHEN order_status='Completed' THEN order_id END),
                       SUM(CASE WHEN order_status='Completed' THEN gross_revenue ELSE 0 END),
                       SUM(CASE WHEN order_status='Completed' THEN gross_profit ELSE 0 END)
                FROM dw.fact_sales
                UNION ALL
                SELECT 'OLTP JOIN payments (1-N)', COUNT(DISTINCT o.order_id), COUNT(*),
                       COUNT(DISTINCT CASE WHEN o.order_status='Completed' THEN o.order_id END),
                       SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue ELSE 0 END),
                       SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue - oi.line_cost ELSE 0 END)
                FROM oltp.orders o JOIN oltp.order_items oi ON o.order_id = oi.order_id JOIN oltp.payments p ON o.order_id = p.order_id
            """)
            reconciliation = cur.fetchall()

    return jsonify({
        "granularity": granularity, "kpis": kpis, "inventory": inv_kpi,
        "trend": trend, "categories": categories, "brands": brands,
        "stores": stores, "segments": segments, "reconciliation": reconciliation,
    })

@app.route("/api/admin/orders")
@admin_required
def api_admin_orders():
    q = (request.args.get("q") or "").strip()
    status = request.args.get("status", "ALL")
    store_id = request.args.get("store_id", "ALL")
    clauses, params = ["1=1"], []
    if q:
        clauses.append("(o.order_code ILIKE %s OR c.customer_code ILIKE %s)")
        params.extend([f"%{q}%", f"%{q}%"])
    if status in ("Completed", "Cancelled", "Returned"):
        clauses.append("o.order_status = %s")
        params.append(status)
    if store_id.isdigit():
        clauses.append("o.store_id = %s")
        params.append(int(store_id))
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(f"""
                SELECT o.order_id, o.order_code, TO_CHAR(o.order_date, 'DD/MM/YYYY') AS order_date,
                       o.order_status, o.order_total, c.customer_code, c.segment, s.store_name,
                       (SELECT COUNT(*) FROM oltp.order_items oi WHERE oi.order_id = o.order_id) AS item_count
                FROM oltp.orders o
                JOIN oltp.customers c ON o.customer_id = c.customer_id
                JOIN oltp.stores s ON o.store_id = s.store_id
                WHERE {' AND '.join(clauses)}
                ORDER BY o.order_id DESC LIMIT 120
            """, params)
            return jsonify(cur.fetchall())

@app.route("/api/admin/orders/<int:oid>")
@admin_required
def api_admin_order_detail(oid):
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT o.order_id, o.order_code, TO_CHAR(o.order_date, 'DD/MM/YYYY') AS order_date,
                       o.order_status, o.order_total, c.customer_code, c.segment, c.city, s.store_name
                FROM oltp.orders o JOIN oltp.customers c ON o.customer_id = c.customer_id
                JOIN oltp.stores s ON o.store_id = s.store_id WHERE o.order_id = %s
            """, (oid,))
            order = cur.fetchone()
            cur.execute("SELECT p.sku, p.product_name, oi.quantity, oi.unit_price, oi.discount_pct, oi.line_revenue FROM oltp.order_items oi JOIN oltp.products p ON oi.product_id=p.product_id WHERE oi.order_id=%s", (oid,))
            items = cur.fetchall()
            cur.execute("SELECT payment_method, payment_amount, TO_CHAR(payment_date,'DD/MM/YYYY') AS payment_date FROM oltp.payments WHERE order_id=%s ORDER BY payment_id", (oid,))
            payments = cur.fetchall()
    return jsonify({"order": order, "items": items, "payments": payments})

@app.route("/api/admin/orders/<int:oid>/status", methods=["POST"])
@admin_required
def api_admin_order_status(oid):
    st = request.get_json(force=True).get("order_status")
    if st not in ("Completed", "Cancelled", "Returned"):
        return jsonify({"error": "Trạng thái không hợp lệ"}), 400
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE oltp.orders SET order_status=%s WHERE order_id=%s", (st, oid))
            cur.execute("UPDATE dw.fact_sales SET order_status=%s WHERE order_id=%s", (st, oid))
        conn.commit()
    return jsonify({"status": "ok"})

@app.route("/api/admin/customers")
@admin_required
def api_admin_customers():
    q = (request.args.get("q") or "").strip()
    seg = request.args.get("segment", "ALL")
    clauses, params = ["1=1"], []
    if q:
        clauses.append("(c.customer_code ILIKE %s OR c.city ILIKE %s)")
        params.extend([f"%{q}%", f"%{q}%"])
    if seg != "ALL":
        clauses.append("c.segment = %s")
        params.append(seg)
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(f"""
                SELECT c.customer_id, c.customer_code, c.segment, c.city, c.region,
                       TO_CHAR(c.registered_date, 'DD/MM/YYYY') AS registered_date,
                       COUNT(DISTINCT CASE WHEN f.order_status='Completed' THEN f.order_id END) AS comp_orders,
                       COALESCE(SUM(CASE WHEN f.order_status='Completed' THEN f.gross_revenue ELSE 0 END), 0) AS ltv
                FROM oltp.customers c
                LEFT JOIN dw.fact_sales f ON c.customer_id = f.customer_key
                WHERE {' AND '.join(clauses)}
                GROUP BY c.customer_id, c.customer_code, c.segment, c.city, c.region, c.registered_date
                ORDER BY ltv DESC
                LIMIT 100
            """, params)
            return jsonify(cur.fetchall())

@app.route("/api/admin/products", methods=["POST"])
@admin_required
def api_admin_create_product():
    d = request.get_json(force=True)
    sku = (d.get("sku") or "").strip().upper()
    name = (d.get("product_name") or "").strip()
    cat_id, brand_id = int(d["category_id"]), int(d["brand_id"])
    lp, sc = round(float(d["list_price"]), 2), round(float(d["standard_cost"]), 2)
    init_qty = int(d.get("qty_on_hand") or 10)
    if not sku or not name or lp <= 0:
        return jsonify({"error": "Thiếu thông tin sản phẩm"}), 400
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COALESCE(MAX(product_id), 0) + 1 FROM oltp.products")
            pid = cur.fetchone()[0]
            cur.execute("SELECT category_code, category_name FROM oltp.categories WHERE category_id=%s", (cat_id,))
            cc, cn = cur.fetchone()
            cur.execute("SELECT brand_name FROM oltp.brands WHERE brand_id=%s", (brand_id,))
            bn = cur.fetchone()[0]
            cur.execute("INSERT INTO oltp.products VALUES (%s,%s,%s,%s,%s,%s,%s)", (pid, sku, name, cat_id, brand_id, lp, sc))
            cur.execute("INSERT INTO dw.dim_product VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", (pid, pid, sku, name, cc, cn, bn, lp, sc))
            cur.execute("INSERT INTO app.inventory_stock (product_id, qty_on_hand, min_stock) VALUES (%s,%s,5)", (pid, init_qty))
        conn.commit()
    return jsonify({"status": "ok", "product_id": pid})

@app.route("/api/admin/products/<int:pid>", methods=["POST"])
@admin_required
def api_admin_update_product(pid):
    d = request.get_json(force=True)
    lp, sc = round(float(d["list_price"]), 2), round(float(d["standard_cost"]), 2)
    if lp <= 0 or sc < 0:
        return jsonify({"error": "Giá không hợp lệ"}), 400
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE oltp.products SET list_price=%s, standard_cost=%s WHERE product_id=%s", (lp, sc, pid))
            cur.execute("UPDATE dw.dim_product SET list_price=%s, standard_cost=%s WHERE product_id=%s", (lp, sc, pid))
        conn.commit()
    return jsonify({"status": "ok"})

@app.route("/api/admin/powerbi-url", methods=["GET", "POST"])
@admin_required
def api_powerbi_url():
    with get_db() as conn:
        with conn.cursor() as cur:
            if request.method == "POST":
                url_val = (request.get_json(force=True).get("url") or "").strip()
                cur.execute("INSERT INTO app.settings VALUES ('powerbi_embed_url', %s) ON CONFLICT (setting_key) DO UPDATE SET setting_value=EXCLUDED.setting_value", (url_val,))
                conn.commit()
                return jsonify({"status": "ok", "url": url_val})
            cur.execute("SELECT setting_value FROM app.settings WHERE setting_key='powerbi_embed_url'")
            row = cur.fetchone()
            return jsonify({"url": row[0] if row else ""})

@app.route("/api/admin/users", methods=["GET", "POST"])
@admin_required
def api_admin_users():
    if request.method == "POST":
        d = request.get_json(force=True)
        uname, pw, fname, role, sid = (d.get("username") or "").strip(), d.get("password") or "", (d.get("full_name") or "").strip(), d.get("role") or "staff", d.get("store_id") or None
        if not uname or len(pw) < 3 or role not in ("admin", "staff"):
            return jsonify({"error": "Thông tin không hợp lệ"}), 400
        try:
            with get_db() as conn:
                with conn.cursor() as cur:
                    cur.execute("INSERT INTO app.users (username, password_hash, full_name, role, store_id) VALUES (%s,%s,%s,%s,%s)",
                                (uname, generate_password_hash(pw), fname or uname, role, int(sid) if sid else None))
                conn.commit()
        except psycopg2.errors.UniqueViolation:
            return jsonify({"error": "Tên đăng nhập đã tồn tại"}), 400
        return jsonify({"status": "ok"})

    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT u.user_id, u.username, u.full_name, u.role, u.is_active,
                       COALESCE(s.store_name, 'Toàn hệ thống') AS store_name,
                       TO_CHAR(u.created_at, 'DD/MM/YYYY') AS created_at
                FROM app.users u LEFT JOIN oltp.stores s ON u.store_id = s.store_id ORDER BY u.user_id
            """)
            return jsonify(cur.fetchall())

@app.route("/api/admin/users/<int:uid>/toggle", methods=["POST"])
@admin_required
def api_toggle_user(uid):
    if uid == session["user"]["user_id"]:
        return jsonify({"error": "Không thể khóa tài khoản đang dùng"}), 400
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE app.users SET is_active = NOT is_active WHERE user_id = %s", (uid,))
        conn.commit()
    return jsonify({"status": "ok"})

@app.route("/api/profile", methods=["POST"])
@login_required
def api_update_profile():
    d = request.get_json(force=True)
    full_name = (d.get("full_name") or "").strip()
    cur_pw = d.get("current_password") or ""
    new_pw = d.get("new_password") or ""
    if not full_name:
        return jsonify({"error": "Họ và tên không được để trống"}), 400
    uid = session["user"]["user_id"]
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT password_hash FROM app.users WHERE user_id = %s", (uid,))
            u = cur.fetchone()
            if not u:
                return jsonify({"error": "Không tìm thấy tài khoản"}), 404
            if new_pw:
                if len(new_pw) < 3:
                    return jsonify({"error": "Mật khẩu mới tối thiểu 3 ký tự"}), 400
                if not check_password_hash(u["password_hash"], cur_pw):
                    return jsonify({"error": "Mật khẩu hiện tại không đúng"}), 400
                cur.execute(
                    "UPDATE app.users SET full_name = %s, password_hash = %s WHERE user_id = %s",
                    (full_name, generate_password_hash(new_pw), uid),
                )
            else:
                cur.execute("UPDATE app.users SET full_name = %s WHERE user_id = %s", (full_name, uid))
        conn.commit()
    session["user"]["full_name"] = full_name
    session.modified = True
    return jsonify({"status": "ok", "full_name": full_name})

@app.route("/api/admin/users/<int:uid>", methods=["POST"])
@admin_required
def api_admin_update_user(uid):
    d = request.get_json(force=True)
    full_name = (d.get("full_name") or "").strip()
    role = d.get("role") or "staff"
    store_id = d.get("store_id") or None
    new_pw = d.get("password") or ""
    if not full_name or role not in ("admin", "staff"):
        return jsonify({"error": "Thông tin không hợp lệ"}), 400
    if new_pw and len(new_pw) < 3:
        return jsonify({"error": "Mật khẩu mới tối thiểu 3 ký tự"}), 400
    with get_db() as conn:
        with conn.cursor() as cur:
            if new_pw:
                cur.execute(
                    "UPDATE app.users SET full_name=%s, role=%s, store_id=%s, password_hash=%s WHERE user_id=%s",
                    (full_name, role, int(store_id) if store_id else None, generate_password_hash(new_pw), uid),
                )
            else:
                cur.execute(
                    "UPDATE app.users SET full_name=%s, role=%s, store_id=%s WHERE user_id=%s",
                    (full_name, role, int(store_id) if store_id else None, uid),
                )
        conn.commit()
    if uid == session["user"]["user_id"]:
        session["user"]["full_name"] = full_name
        session["user"]["role"] = role
        session["user"]["store_id"] = int(store_id) if store_id else None
        session.modified = True
    return jsonify({"status": "ok"})

@app.route("/api/admin/reconcile-etl", methods=["GET", "POST"])
@admin_required
def api_admin_reconcile_etl():
    t0 = time.perf_counter()
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if request.method == "POST":
                sql_path = os.path.join(
                    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "sql",
                    "03_etl_load_and_reconcile.sql",
                )
                if os.path.exists(sql_path):
                    with open(sql_path, encoding="utf-8") as f:
                        cur.execute(f.read())
                conn.commit()
            cur.execute("""
                SELECT 'OLTP (3NF)' AS nguon,
                       COUNT(DISTINCT o.order_id) AS all_orders,
                       COUNT(oi.order_item_id) AS all_items,
                       COUNT(DISTINCT CASE WHEN o.order_status='Completed' THEN o.order_id END) AS comp_orders,
                       COALESCE(SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue ELSE 0 END), 0) AS rev,
                       COALESCE(SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue - oi.line_cost ELSE 0 END), 0) AS prof
                FROM oltp.orders o JOIN oltp.order_items oi ON o.order_id = oi.order_id
                UNION ALL
                SELECT 'Star Schema (DW)',
                       COUNT(DISTINCT order_id),
                       COUNT(order_item_id),
                       COUNT(DISTINCT CASE WHEN order_status='Completed' THEN order_id END),
                       COALESCE(SUM(CASE WHEN order_status='Completed' THEN gross_revenue ELSE 0 END), 0),
                       COALESCE(SUM(CASE WHEN order_status='Completed' THEN gross_profit ELSE 0 END), 0)
                FROM dw.fact_sales
                UNION ALL
                SELECT 'OLTP JOIN payments (1-N)',
                       COUNT(DISTINCT o.order_id),
                       COUNT(*),
                       COUNT(DISTINCT CASE WHEN o.order_status='Completed' THEN o.order_id END),
                       COALESCE(SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue ELSE 0 END), 0),
                       COALESCE(SUM(CASE WHEN o.order_status='Completed' THEN oi.line_revenue - oi.line_cost ELSE 0 END), 0)
                FROM oltp.orders o
                JOIN oltp.order_items oi ON o.order_id = oi.order_id
                JOIN oltp.payments p ON o.order_id = p.order_id
            """)
            rows = cur.fetchall()
            cur.execute("SELECT COUNT(*) AS rejects FROM stg.dq_rejects")
            dq_rejects = cur.fetchone()["rejects"]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return jsonify({"rows": rows, "dq_rejects": dq_rejects, "elapsed_ms": elapsed_ms})

@app.route("/api/admin/run-benchmark", methods=["POST"])
@admin_required
def api_admin_run_benchmark():
    runs = 10
    queries = [
        (
            "Q1",
            "Doanh thu & LN gộp theo Tháng",
            """SELECT TO_CHAR(o.order_date, 'YYYY-MM') AS m, COUNT(DISTINCT o.order_id), SUM(oi.line_revenue), SUM(oi.line_revenue - oi.line_cost)
               FROM oltp.orders o JOIN oltp.order_items oi ON o.order_id = oi.order_id
               WHERE o.order_status = 'Completed' GROUP BY m ORDER BY m""",
            """SELECT d.month_label AS m, COUNT(DISTINCT f.order_id), SUM(f.gross_revenue), SUM(f.gross_profit)
               FROM dw.fact_sales f JOIN dw.dim_date d ON f.date_key = d.date_key
               WHERE f.order_status = 'Completed' GROUP BY d.month_label ORDER BY m""",
        ),
        (
            "Q2",
            "Cơ cấu Doanh thu theo Danh mục",
            """SELECT c.category_name, SUM(oi.quantity), SUM(oi.line_revenue), SUM(oi.line_revenue - oi.line_cost)
               FROM oltp.orders o JOIN oltp.order_items oi ON o.order_id = oi.order_id
               JOIN oltp.products p ON oi.product_id = p.product_id
               JOIN oltp.categories c ON p.category_id = c.category_id
               WHERE o.order_status = 'Completed' GROUP BY c.category_name ORDER BY 3 DESC""",
            """SELECT dp.category_name, SUM(f.quantity), SUM(f.gross_revenue), SUM(f.gross_profit)
               FROM dw.fact_sales f JOIN dw.dim_product dp ON f.product_key = dp.product_key
               WHERE f.order_status = 'Completed' GROUP BY dp.category_name ORDER BY 3 DESC""",
        ),
        (
            "Q3",
            "Top 10 Thương hiệu / Khu vực",
            """SELECT b.brand_name, COUNT(DISTINCT o.order_id), SUM(oi.line_revenue)
               FROM oltp.orders o JOIN oltp.order_items oi ON o.order_id = oi.order_id
               JOIN oltp.products p ON oi.product_id = p.product_id
               JOIN oltp.brands b ON p.brand_id = b.brand_id
               WHERE o.order_status = 'Completed'
               GROUP BY b.brand_name ORDER BY 3 DESC LIMIT 10""",
            """SELECT dp.brand_name, COUNT(DISTINCT f.order_id), SUM(f.gross_revenue)
               FROM dw.fact_sales f JOIN dw.dim_product dp ON f.product_key = dp.product_key
               JOIN dw.dim_date d ON f.date_key = d.date_key
               WHERE f.order_status = 'Completed'
               GROUP BY dp.brand_name ORDER BY 3 DESC LIMIT 10""",
        ),
        (
            "Q4",
            "Hiệu quả Cửa hàng & Phân khúc KH",
            """SELECT s.store_name, cu.segment, COUNT(DISTINCT o.order_id), SUM(oi.line_revenue)
               FROM oltp.orders o JOIN oltp.order_items oi ON o.order_id = oi.order_id
               JOIN oltp.stores s ON o.store_id = s.store_id
               JOIN oltp.customers cu ON o.customer_id = cu.customer_id
               WHERE o.order_status = 'Completed' GROUP BY s.store_name, cu.segment ORDER BY 1, 4 DESC""",
            """SELECT ds.store_name, dc.segment, COUNT(DISTINCT f.order_id), SUM(f.gross_revenue)
               FROM dw.fact_sales f JOIN dw.dim_store ds ON f.store_key = ds.store_key
               JOIN dw.dim_customer dc ON f.customer_key = dc.customer_key
               WHERE f.order_status = 'Completed' GROUP BY ds.store_name, dc.segment ORDER BY 1, 4 DESC""",
        ),
        (
            "Q5",
            "Drill-down Quý x Danh mục x Kênh",
            """SELECT EXTRACT(YEAR FROM o.order_date)::INT, EXTRACT(QUARTER FROM o.order_date)::INT,
                      c.category_code, s.channel_type, SUM(oi.line_revenue), SUM(oi.line_revenue - oi.line_cost)
               FROM oltp.orders o JOIN oltp.order_items oi ON o.order_id = oi.order_id
               JOIN oltp.products p ON oi.product_id = p.product_id
               JOIN oltp.categories c ON p.category_id = c.category_id
               JOIN oltp.stores s ON o.store_id = s.store_id
               WHERE o.order_status = 'Completed' GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""",
            """SELECT d.year, d.quarter, dp.category_code, ds.channel_type, SUM(f.gross_revenue), SUM(f.gross_profit)
               FROM dw.fact_sales f JOIN dw.dim_date d ON f.date_key = d.date_key
               JOIN dw.dim_product dp ON f.product_key = dp.product_key
               JOIN dw.dim_store ds ON f.store_key = ds.store_key
               WHERE f.order_status = 'Completed' GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""",
        ),
    ]
    results = []
    with get_db() as conn:
        with conn.cursor() as cur:
            for code, desc, q_oltp, q_star in queries:
                cur.execute(q_oltp)
                r_oltp = cur.fetchall()
                cur.execute(q_star)
                r_star = cur.fetchall()

                t_oltp, t_star = [], []
                for _ in range(runs):
                    t0 = time.perf_counter()
                    cur.execute(q_oltp)
                    cur.fetchall()
                    t_oltp.append((time.perf_counter() - t0) * 1000.0)

                    t0 = time.perf_counter()
                    cur.execute(q_star)
                    cur.fetchall()
                    t_star.append((time.perf_counter() - t0) * 1000.0)

                med_o = round(statistics.median(t_oltp), 3)
                med_s = round(statistics.median(t_star), 3)
                speedup = round(med_o / med_s, 2) if med_s > 0 else 0
                results.append({
                    "code": code,
                    "desc": desc,
                    "oltp_ms": med_o,
                    "star_ms": med_s,
                    "speedup": speedup,
                    "rows_count": len(r_star),
                    "exact_match": (r_oltp == r_star),
                })
    return jsonify({"runs": runs, "results": results})

@app.route("/api/admin/run-dq-experiments", methods=["POST"])
@admin_required
def api_admin_run_dq_experiments():
    sql_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "sql",
        "05_dq_experiments.sql",
    )
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if os.path.exists(sql_path):
                with open(sql_path, encoding="utf-8") as f:
                    cur.execute(f.read())
                conn.commit()
            cur.execute("""
                WITH base AS (
                    SELECT SUM(gross_revenue)::NUMERIC AS rev,
                           ROUND(SUM(gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS aov,
                           ROUND(100.0 * SUM(gross_profit) / NULLIF(SUM(gross_revenue), 0), 2) AS gm
                    FROM dw.fact_sales WHERE order_status = 'Completed'
                ),
                scenarios AS (
                    SELECT 'Baseline (Clean)' AS scenario, 1 AS ord,
                           SUM(gross_revenue)::NUMERIC AS rev,
                           ROUND(SUM(gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS aov,
                           ROUND(100.0 * SUM(gross_profit) / NULLIF(SUM(gross_revenue), 0), 2) AS gm
                    FROM dw.fact_sales WHERE order_status = 'Completed'
                    UNION ALL
                    SELECT 'E1: Trùng lặp 3%', 2,
                           SUM(gross_revenue)::NUMERIC,
                           ROUND(SUM(gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT order_id), 0), 2),
                           ROUND(100.0 * SUM(gross_profit) / NULLIF(SUM(gross_revenue), 0), 2)
                    FROM dq_exp.fact_e1_dup WHERE order_status = 'Completed'
                    UNION ALL
                    SELECT 'E2: Thiếu NULL 2.5%', 3,
                           SUM(gross_revenue)::NUMERIC,
                           ROUND(SUM(gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT order_id), 0), 2),
                           ROUND(100.0 * SUM(gross_profit) / NULLIF(SUM(gross_revenue), 0), 2)
                    FROM dq_exp.fact_e2_null WHERE order_status = 'Completed'
                    UNION ALL
                    SELECT 'E3: Khóa ngoại mồ côi 2%', 4,
                           SUM(f.gross_revenue)::NUMERIC,
                           ROUND(SUM(f.gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT f.order_id), 0), 2),
                           ROUND(100.0 * SUM(f.gross_profit) / NULLIF(SUM(f.gross_revenue), 0), 2)
                    FROM dq_exp.fact_e3_orphan f
                    JOIN dw.dim_product dp ON f.product_key = dp.product_key
                    WHERE f.order_status = 'Completed'
                    UNION ALL
                    SELECT 'E4: Sai miền 1%', 5,
                           SUM(gross_revenue)::NUMERIC,
                           ROUND(SUM(gross_revenue)::NUMERIC / NULLIF(COUNT(DISTINCT order_id), 0), 2),
                           ROUND(100.0 * SUM(gross_profit) / NULLIF(SUM(gross_revenue), 0), 2)
                    FROM dq_exp.fact_e4_domain WHERE order_status = 'Completed'
                )
                SELECT s.scenario,
                       ROUND(COALESCE(s.rev, 0), 2) AS revenue_brl,
                       ROUND(100.0 * (s.rev - b.rev) / NULLIF(b.rev, 0), 2) AS rev_diff_pct,
                       ROUND(100.0 * (s.aov - b.aov) / NULLIF(b.aov, 0), 2) AS aov_diff_pct,
                       COALESCE(s.gm, 0) AS gross_margin_pct,
                       ROUND(s.gm - b.gm, 2) AS margin_diff_pp
                FROM scenarios s CROSS JOIN base b
                ORDER BY s.ord
            """)
            rows = cur.fetchall()
    return jsonify({"rows": rows})

if __name__ == "__main__":
    init_app_schema()
    print("Server dang chay tai: http://127.0.0.1:8000")
    app.run(host="127.0.0.1", port=8000, debug=False)
