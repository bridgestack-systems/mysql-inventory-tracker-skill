# Inventory Management System

A complete inventory management web application built with **Flask** and **MySQL**, featuring full CRUD operations, stock movement tracking, automatic trigger-based logging, a stored procedure for reports, and a responsive single-page-style UI.

---

## Features

| Area | Capabilities |
|---|---|
| **Dashboard** | Total products, low-stock / out-of-stock alerts, inventory value, today's movements |
| **Products** | Add / edit / delete with search, category filter, stock-status filter |
| **Stock Movements** | Record IN (restock) and OUT (dispatch) with reason codes; full history |
| **Reports** | Category stock summary via stored procedure, 30-day movement stats, top-moving products |
| **Database** | View for low-stock detection · Trigger for auto-logging direct updates · Stored procedure for reporting |
| **Safety** | Prepared statements, input validation, CSRF-resistant POST forms, FK constraints |

---

## Screenshots (description)

### Dashboard
Four stat cards (Total Products · Low/Out Alerts · Inventory Value · Today's Movements) sit at the top. Below, two side-by-side tables show the products currently below minimum stock level (with shortage count) and the 10 most recent inventory movements.

### Products
A three-field filter bar (search text, category dropdown, stock-status dropdown) sits above a table showing every product's SKU, category, price, a mini stock-level bar, and a colour-coded status badge (green = In Stock, amber = Low, red = Out of Stock). **Edit** opens a pre-filled modal; **Delete** requires confirmation.

### Stock Movements
A form card (left) lets you select a product, choose IN or OUT (highlighted radio buttons), enter quantity and an optional reason, then submit. The right column shows the paginated movement history, filterable by product and type.

### Reports
Three sections: (1) **Category Stock Report** — totals, inventory value, avg price, low-stock and out-of-stock counts per category, plus a health progress bar; (2) **Daily Movements** — 30-day activity with IN/OUT/net per day; (3) **Top Moving Products** — ranked by total units moved.

---

## Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.8 + |
| MySQL | 5.7 + (or MariaDB 10.3 +) |
| pip | any recent |

---

## Quick Start

### 1 — Clone / navigate to project

```bash
cd mysql-inventory-tracker-skill
```

### 2 — Create a virtual environment (recommended)

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3 — Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4 — Configure database credentials

```bash
cp .env.example .env
# Then edit .env with your MySQL host / user / password
```

Or export environment variables directly:

```bash
export DB_HOST=localhost
export DB_USER=root
export DB_PASSWORD=your_password
export DB_NAME=inventory_system
```

### 5 — Create the database schema

```bash
mysql -u root -p < schema.sql
```

### 6 — (Optional) Load sample data

```bash
mysql -u root -p < sample_data.sql
```

This inserts 4 categories, 18 products (several deliberately below minimum stock), and ~40 historical movements spread over the past 30 days.

### 7 — Run the application

```bash
python app.py
```

Visit **http://localhost:5000** in your browser.

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DB_HOST` | `localhost` | MySQL server hostname |
| `DB_PORT` | `3306` | MySQL port |
| `DB_USER` | `root` | MySQL username |
| `DB_PASSWORD` | *(empty)* | MySQL password |
| `DB_NAME` | `inventory_system` | Database name |
| `SECRET_KEY` | dev key | Flask session secret — **change in production** |
| `FLASK_DEBUG` | `true` | Set to `false` in production |
| `PORT` | `5000` | HTTP port |

---

## Database Design

### Tables

```
categories        id · name
products          id · name · sku · category_id(FK) · price
                  · stock_quantity · min_stock_level · created_at · updated_at
stock_movements   id · product_id(FK) · movement_type(ENUM IN/OUT)
                  · quantity · reason · created_at
```

### View — `low_stock_products`

Automatically surfaces every product whose `stock_quantity ≤ min_stock_level`, including a computed `shortage` column.

### Trigger — `after_product_stock_update`

Fires `AFTER UPDATE` on `products`. If `stock_quantity` changes **and** the session variable `@disable_trigger` is not `1`, an entry is inserted into `stock_movements` automatically.

> The application sets `@disable_trigger = 1` before its own explicit movement inserts, then resets it to `0`, preventing double-logging.

### Stored Procedure — `get_stock_report()`

Returns one row per category with:
- `total_products`, `total_stock`, `total_value`, `avg_price`
- `low_stock_count`, `out_of_stock`

Called from the Reports page via `cursor.callproc('get_stock_report')`.

---

## Project Structure

```
mysql-inventory-tracker-skill/
├── app.py                  # Flask application (routes, DB helpers)
├── schema.sql              # DDL: tables, view, trigger, stored procedure
├── sample_data.sql         # DML: sample categories, products, movements
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── .gitignore
├── README.md
├── static/
│   └── style.css           # Responsive CSS (no external dependencies)
└── templates/
    ├── base.html           # Sidebar nav, flash messages
    ├── dashboard.html      # Stats + low-stock + recent movements
    ├── products.html       # CRUD table + add/edit modals
    ├── stock_movements.html# Movement form + history table
    └── reports.html        # Category report, daily stats, top products
```

---

## API Endpoint

`GET /api/products?q=<term>` — returns up to 20 matching products as JSON (id, name, sku, stock_quantity, price).

---

## Development Notes

- All database queries use **prepared statements** (`%s` placeholders with `mysql-connector-python`).
- Transactions are committed explicitly; errors trigger `conn.rollback()`.
- The `currency` Jinja2 filter formats `Decimal` values as `$1,234.56`.
- Run with `FLASK_DEBUG=false` and a strong `SECRET_KEY` for any production deployment.
