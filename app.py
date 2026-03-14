"""
Inventory Management System - Flask Application
"""

import os
from decimal import Decimal

import mysql.connector
from mysql.connector import Error
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, jsonify
)

# Load .env if python-dotenv is available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "inventory-dev-secret-change-in-prod")

# ---------------------------------------------------------------------------
# Database configuration
# ---------------------------------------------------------------------------
DB_CONFIG = {
    "host":     os.environ.get("DB_HOST",     "localhost"),
    "port":     int(os.environ.get("DB_PORT", "3306")),
    "user":     os.environ.get("DB_USER",     "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME",     "inventory_system"),
    "autocommit": False,
    "charset": "utf8mb4",
    "use_unicode": True,
}


def get_db():
    """Return a new MySQL connection, or None on failure."""
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except Error as exc:
        app.logger.error("DB connection failed: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Jinja2 custom filters
# ---------------------------------------------------------------------------
@app.template_filter("currency")
def currency_filter(value):
    if value is None:
        return "$0.00"
    return f"${float(value):,.2f}"


@app.template_filter("stock_status")
def stock_status_filter(row):
    """Return 'out', 'low', or 'ok' badge class."""
    qty = row.get("stock_quantity", 0)
    min_lvl = row.get("min_stock_level", 0)
    if qty == 0:
        return "out"
    if qty <= min_lvl:
        return "low"
    return "ok"


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.route("/")
def dashboard():
    conn = get_db()
    if not conn:
        flash("Database connection failed. Check your MySQL configuration.", "error")
        return render_template("dashboard.html", stats={}, low_stock=[], recent_movements=[])

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT COUNT(*) AS total FROM products")
        total_products = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM low_stock_products")
        low_stock_count = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT COALESCE(SUM(stock_quantity * price), 0) AS value FROM products"
        )
        total_value = cursor.fetchone()["value"] or Decimal("0")

        cursor.execute(
            "SELECT COUNT(*) AS total FROM stock_movements "
            "WHERE DATE(created_at) = CURDATE()"
        )
        today_movements = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT * FROM low_stock_products ORDER BY stock_quantity ASC LIMIT 8"
        )
        low_stock = cursor.fetchall()

        cursor.execute("""
            SELECT sm.id, sm.movement_type, sm.quantity, sm.reason, sm.created_at,
                   p.name AS product_name, p.sku
            FROM   stock_movements sm
            JOIN   products p ON p.id = sm.product_id
            ORDER  BY sm.created_at DESC
            LIMIT  10
        """)
        recent_movements = cursor.fetchall()

        stats = {
            "total_products":  total_products,
            "low_stock_count": low_stock_count,
            "total_value":     total_value,
            "today_movements": today_movements,
        }
        return render_template(
            "dashboard.html",
            stats=stats,
            low_stock=low_stock,
            recent_movements=recent_movements,
        )
    except Error as exc:
        flash(f"Database error: {exc}", "error")
        return render_template("dashboard.html", stats={}, low_stock=[], recent_movements=[])
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Products – list
# ---------------------------------------------------------------------------
@app.route("/products")
def products():
    conn = get_db()
    if not conn:
        flash("Database connection failed.", "error")
        return render_template("products.html", products=[], categories=[])

    cursor = conn.cursor(dictionary=True)
    try:
        search          = request.args.get("search",   "").strip()
        category_filter = request.args.get("category", "").strip()
        stock_filter    = request.args.get("stock",    "").strip()

        query = """
            SELECT p.id, p.name, p.sku, p.price,
                   p.stock_quantity, p.min_stock_level, p.created_at,
                   c.name AS category_name, c.id AS category_id
            FROM   products p
            LEFT   JOIN categories c ON c.id = p.category_id
            WHERE  1 = 1
        """
        params = []

        if search:
            query += " AND (p.name LIKE %s OR p.sku LIKE %s)"
            params += [f"%{search}%", f"%{search}%"]

        if category_filter:
            query += " AND p.category_id = %s"
            params.append(category_filter)

        if stock_filter == "low":
            query += " AND p.stock_quantity > 0 AND p.stock_quantity <= p.min_stock_level"
        elif stock_filter == "out":
            query += " AND p.stock_quantity = 0"
        elif stock_filter == "ok":
            query += " AND p.stock_quantity > p.min_stock_level"

        query += " ORDER BY p.name ASC"
        cursor.execute(query, params)
        products_list = cursor.fetchall()

        cursor.execute("SELECT * FROM categories ORDER BY name")
        categories = cursor.fetchall()

        return render_template(
            "products.html",
            products=products_list,
            categories=categories,
            search=search,
            category_filter=category_filter,
            stock_filter=stock_filter,
        )
    except Error as exc:
        flash(f"Database error: {exc}", "error")
        return render_template("products.html", products=[], categories=[])
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Products – add
# ---------------------------------------------------------------------------
@app.route("/products/add", methods=["POST"])
def add_product():
    conn = get_db()
    if not conn:
        flash("Database connection failed.", "error")
        return redirect(url_for("products"))

    cursor = conn.cursor()
    try:
        name            = request.form["name"].strip()
        sku             = request.form["sku"].strip().upper()
        category_id     = request.form.get("category_id") or None
        price           = float(request.form["price"])
        stock_quantity  = int(request.form["stock_quantity"])
        min_stock_level = int(request.form["min_stock_level"])

        # Validate
        errors = []
        if not name:
            errors.append("Product name is required.")
        if not sku:
            errors.append("SKU is required.")
        if price < 0:
            errors.append("Price cannot be negative.")
        if stock_quantity < 0:
            errors.append("Stock quantity cannot be negative.")
        if min_stock_level < 0:
            errors.append("Minimum stock level cannot be negative.")
        if errors:
            for e in errors:
                flash(e, "error")
            return redirect(url_for("products"))

        cursor.execute("""
            INSERT INTO products (name, sku, category_id, price, stock_quantity, min_stock_level)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (name, sku, category_id, price, stock_quantity, min_stock_level))
        product_id = cursor.lastrowid

        # Log initial stock as a movement (suppress trigger to avoid double-entry)
        if stock_quantity > 0:
            cursor.execute("SET @disable_trigger = 1")
            cursor.execute("""
                INSERT INTO stock_movements (product_id, movement_type, quantity, reason)
                VALUES (%s, 'IN', %s, 'Initial stock on product creation')
            """, (product_id, stock_quantity))
            cursor.execute("SET @disable_trigger = 0")

        conn.commit()
        flash(f'Product "{name}" added successfully.', "success")

    except mysql.connector.IntegrityError:
        conn.rollback()
        flash(f'SKU "{sku}" already exists. Please choose a unique SKU.', "error")
    except ValueError as exc:
        conn.rollback()
        flash(f"Invalid input value: {exc}", "error")
    except Error as exc:
        conn.rollback()
        flash(f"Database error: {exc}", "error")
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("products"))


# ---------------------------------------------------------------------------
# Products – edit
# ---------------------------------------------------------------------------
@app.route("/products/edit/<int:product_id>", methods=["POST"])
def edit_product(product_id):
    conn = get_db()
    if not conn:
        flash("Database connection failed.", "error")
        return redirect(url_for("products"))

    cursor = conn.cursor()
    try:
        name            = request.form["name"].strip()
        sku             = request.form["sku"].strip().upper()
        category_id     = request.form.get("category_id") or None
        price           = float(request.form["price"])
        min_stock_level = int(request.form["min_stock_level"])

        if not name or not sku:
            flash("Name and SKU are required.", "error")
            return redirect(url_for("products"))
        if price < 0 or min_stock_level < 0:
            flash("Price and minimum stock level cannot be negative.", "error")
            return redirect(url_for("products"))

        cursor.execute("""
            UPDATE products
            SET    name = %s, sku = %s, category_id = %s,
                   price = %s, min_stock_level = %s
            WHERE  id = %s
        """, (name, sku, category_id, price, min_stock_level, product_id))
        conn.commit()
        flash(f'Product "{name}" updated successfully.', "success")

    except mysql.connector.IntegrityError:
        conn.rollback()
        flash("SKU already exists. Please choose a unique SKU.", "error")
    except ValueError as exc:
        conn.rollback()
        flash(f"Invalid input: {exc}", "error")
    except Error as exc:
        conn.rollback()
        flash(f"Database error: {exc}", "error")
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("products"))


# ---------------------------------------------------------------------------
# Products – delete
# ---------------------------------------------------------------------------
@app.route("/products/delete/<int:product_id>", methods=["POST"])
def delete_product(product_id):
    conn = get_db()
    if not conn:
        flash("Database connection failed.", "error")
        return redirect(url_for("products"))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT name FROM products WHERE id = %s", (product_id,))
        product = cursor.fetchone()
        if not product:
            flash("Product not found.", "error")
            return redirect(url_for("products"))

        # FK CASCADE handles stock_movements deletion
        cursor.execute("DELETE FROM products WHERE id = %s", (product_id,))
        conn.commit()
        flash(f'Product "{product["name"]}" deleted.', "success")

    except Error as exc:
        conn.rollback()
        flash(f"Database error: {exc}", "error")
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("products"))


# ---------------------------------------------------------------------------
# Stock Movements – list
# ---------------------------------------------------------------------------
@app.route("/stock-movements")
def stock_movements():
    conn = get_db()
    if not conn:
        flash("Database connection failed.", "error")
        return render_template("stock_movements.html", movements=[], products=[])

    cursor = conn.cursor(dictionary=True)
    try:
        product_filter = request.args.get("product", "").strip()
        type_filter    = request.args.get("type",    "").strip().upper()
        limit          = min(int(request.args.get("limit", 50)), 500)

        query = """
            SELECT sm.id, sm.movement_type, sm.quantity, sm.reason, sm.created_at,
                   p.name AS product_name, p.sku, p.stock_quantity AS current_stock
            FROM   stock_movements sm
            JOIN   products p ON p.id = sm.product_id
            WHERE  1 = 1
        """
        params = []

        if product_filter:
            query += " AND sm.product_id = %s"
            params.append(product_filter)

        if type_filter in ("IN", "OUT"):
            query += " AND sm.movement_type = %s"
            params.append(type_filter)

        query += " ORDER BY sm.created_at DESC LIMIT %s"
        params.append(limit)

        cursor.execute(query, params)
        movements = cursor.fetchall()

        cursor.execute("SELECT id, name, sku, stock_quantity FROM products ORDER BY name")
        products_list = cursor.fetchall()

        return render_template(
            "stock_movements.html",
            movements=movements,
            products=products_list,
            product_filter=product_filter,
            type_filter=type_filter,
            limit=limit,
        )
    except Error as exc:
        flash(f"Database error: {exc}", "error")
        return render_template("stock_movements.html", movements=[], products=[])
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Stock Movements – add
# ---------------------------------------------------------------------------
@app.route("/stock-movements/add", methods=["POST"])
def add_stock_movement():
    conn = get_db()
    if not conn:
        flash("Database connection failed.", "error")
        return redirect(url_for("stock_movements"))

    cursor = conn.cursor(dictionary=True)
    try:
        product_id    = int(request.form["product_id"])
        movement_type = request.form["movement_type"].strip().upper()
        quantity      = int(request.form["quantity"])
        reason        = request.form.get("reason", "").strip() or None

        if movement_type not in ("IN", "OUT"):
            flash("Movement type must be IN or OUT.", "error")
            return redirect(url_for("stock_movements"))
        if quantity <= 0:
            flash("Quantity must be a positive integer.", "error")
            return redirect(url_for("stock_movements"))

        cursor.execute(
            "SELECT id, name, stock_quantity FROM products WHERE id = %s",
            (product_id,)
        )
        product = cursor.fetchone()
        if not product:
            flash("Product not found.", "error")
            return redirect(url_for("stock_movements"))

        if movement_type == "OUT" and product["stock_quantity"] < quantity:
            flash(
                f'Insufficient stock for "{product["name"]}". '
                f'Available: {product["stock_quantity"]}, requested: {quantity}.',
                "error",
            )
            return redirect(url_for("stock_movements"))

        # Suppress trigger — we manage the movement record ourselves
        cursor.execute("SET @disable_trigger = 1")

        cursor.execute("""
            INSERT INTO stock_movements (product_id, movement_type, quantity, reason)
            VALUES (%s, %s, %s, %s)
        """, (product_id, movement_type, quantity, reason))

        if movement_type == "IN":
            cursor.execute(
                "UPDATE products SET stock_quantity = stock_quantity + %s WHERE id = %s",
                (quantity, product_id),
            )
        else:
            cursor.execute(
                "UPDATE products SET stock_quantity = stock_quantity - %s WHERE id = %s",
                (quantity, product_id),
            )

        cursor.execute("SET @disable_trigger = 0")
        conn.commit()

        flash(
            f'Recorded {movement_type} of {quantity} unit(s) for "{product["name"]}".',
            "success",
        )

    except ValueError:
        conn.rollback()
        flash("Invalid input. Please check quantity and product selection.", "error")
    except Error as exc:
        conn.rollback()
        flash(f"Database error: {exc}", "error")
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("stock_movements"))


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
@app.route("/reports")
def reports():
    conn = get_db()
    if not conn:
        flash("Database connection failed.", "error")
        return render_template(
            "reports.html", stock_report=[], movement_stats=[], top_products=[]
        )

    cursor = conn.cursor(dictionary=True)
    try:
        # Stored procedure
        cursor.callproc("get_stock_report")
        stock_report = []
        for result in cursor.stored_results():
            stock_report = result.fetchall()

        # Movement stats – last 30 days
        cursor.execute("""
            SELECT DATE(created_at)                                                AS date,
                   SUM(CASE WHEN movement_type = 'IN'  THEN quantity ELSE 0 END)  AS total_in,
                   SUM(CASE WHEN movement_type = 'OUT' THEN quantity ELSE 0 END)  AS total_out,
                   COUNT(*)                                                        AS num_movements
            FROM   stock_movements
            WHERE  created_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
            GROUP  BY DATE(created_at)
            ORDER  BY date DESC
        """)
        movement_stats = cursor.fetchall()

        # Top-moving products (by total units moved)
        cursor.execute("""
            SELECT p.name, p.sku, c.name AS category,
                   SUM(CASE WHEN sm.movement_type = 'IN'  THEN sm.quantity ELSE 0 END) AS total_in,
                   SUM(CASE WHEN sm.movement_type = 'OUT' THEN sm.quantity ELSE 0 END) AS total_out,
                   COUNT(sm.id)                                                          AS num_movements
            FROM   products p
            LEFT   JOIN categories c       ON c.id = p.category_id
            LEFT   JOIN stock_movements sm ON sm.product_id = p.id
            GROUP  BY p.id, p.name, p.sku, c.name
            HAVING num_movements > 0
            ORDER  BY (total_in + total_out) DESC
            LIMIT  10
        """)
        top_products = cursor.fetchall()

        return render_template(
            "reports.html",
            stock_report=stock_report,
            movement_stats=movement_stats,
            top_products=top_products,
        )

    except Error as exc:
        flash(f"Database error: {exc}", "error")
        return render_template(
            "reports.html", stock_report=[], movement_stats=[], top_products=[]
        )
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# JSON API – product search (for potential AJAX use)
# ---------------------------------------------------------------------------
@app.route("/api/products")
def api_products():
    conn = get_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500

    cursor = conn.cursor(dictionary=True)
    try:
        q = request.args.get("q", "").strip()
        cursor.execute("""
            SELECT id, name, sku, stock_quantity, price
            FROM   products
            WHERE  name LIKE %s OR sku LIKE %s
            ORDER  BY name
            LIMIT  20
        """, (f"%{q}%", f"%{q}%"))
        rows = cursor.fetchall()
        # Convert Decimal → float for JSON serialisation
        for row in rows:
            row["price"] = float(row["price"])
        return jsonify(rows)

    except Error as exc:
        return jsonify({"error": str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
