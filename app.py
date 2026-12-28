from flask import Flask, render_template, request, redirect, url_for, flash
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = "FoodExpress2026"

# DATABASE CONNECTION
def get_db():
    return psycopg2.connect(
        host="localhost",
        database="FoodDeliveryDB",
        user="postgres",
        password="Hasnain123",
        port=5432
    )

# DATABASE TABLE CONFIGURATION
TABLES = {
    "customers": {
        "table": "customers",
        "title": "Customers",
        "id": "customer_id",
        "fields": ["full_name", "email", "phone", "address"],
        "labels": ["Full Name", "Email", "Phone", "Address"]
    },
    "restaurants": {
        "table": "restaurants",
        "title": "Restaurants",
        "id": "restaurant_id",
        "fields": ["restaurant_name", "address", "phone"],
        "labels": ["Restaurant Name", "Address", "Phone"]
    },
    "food": {
        "table": "food_items",
        "title": "Food Items",
        "id": "food_id",
        "fields": ["restaurant_id", "food_name", "price", "category"],
        "labels": ["Restaurant ID", "Food Name", "Price", "Category"]
    },
    "orders": {
        "table": "orders",
        "title": "Orders",
        "id": "order_id",
        "fields": ["customer_id", "order_date", "total_amount",
                   "order_status", "delivery_address"],
        "labels": ["Customer ID", "Order Date", "Total Amount",
                   "Order Status", "Delivery Address"]
    },
    "order_details": {
        "table": "order_details",
        "title": "Order Details",
        "id": "detail_id",
        "fields": ["order_id", "food_id", "quantity",
                   "unit_price", "subtotal"],
        "labels": ["Order ID", "Food ID", "Quantity",
                   "Unit Price", "Subtotal"]
    },
    "delivery": {
        "table": "delivery",
        "title": "Delivery",
        "id": "delivery_id",
        "fields": ["order_id", "delivery_person",
                   "delivery_status", "delivery_time"],
        "labels": ["Order ID", "Delivery Person",
                   "Delivery Status", "Delivery Time"]
    },
    "payments": {
        "table": "payments",
        "title": "Payments",
        "id": "payment_id",
        "fields": ["order_id", "payment_method",
                   "payment_status", "payment_amount", "payment_date"],
        "labels": ["Order ID", "Payment Method",
                   "Payment Status", "Payment Amount", "Payment Date"]
    }
}

# DATABASE DEFAULT DATE FIELDS
DEFAULT_FIELDS = ["order_date", "delivery_time", "payment_date"]

# DASHBOARD
@app.route("/")
def dashboard():
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    try:
        stats = {}

        for key, table in [
            ("customers", "customers"),
            ("restaurants", "restaurants"),
            ("food", "food_items"),
            ("orders", "orders"),
            ("delivery", "delivery"),
            ("payments", "payments")
        ]:
            cur.execute(f"SELECT COUNT(*) AS total FROM {table}")
            stats[key] = cur.fetchone()["total"]

        cur.execute("""
            SELECT COALESCE(SUM(payment_amount), 0) AS total
            FROM payments
            WHERE LOWER(payment_status) = 'paid'
        """)
        stats["revenue"] = cur.fetchone()["total"]

        cur.execute("""
            SELECT o.order_id, c.full_name, o.total_amount,
                   o.order_status
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.customer_id
            ORDER BY o.order_id DESC
            LIMIT 10
        """)
        recent_orders = cur.fetchall()

        return render_template(
            "index.html",
            section="dashboard",
            tables=TABLES,
            stats=stats,
            recent_orders=recent_orders
        )

    finally:
        cur.close()
        conn.close()


# ADD / EDIT / DELETE MANAGEMENT
@app.route("/manage/<section>", methods=["GET", "POST"])
def manage(section):
    if section not in TABLES:
        return redirect(url_for("dashboard"))

    config = TABLES[section]
    table = config["table"]
    id_column = config["id"]
    fields = config["fields"]

    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    try:
        if request.method == "POST":
            action = request.form.get("action")
            record_id = request.form.get("record_id")

            if action in ["add", "edit"]:
                values = {
                    field: request.form.get(field, "").strip()
                    for field in fields
                }

                # Empty date fields use database defaults on add
                active_fields = [
                    f for f in fields
                    if not (f in DEFAULT_FIELDS and not values[f])
                ]

                if action == "add":
                    if any(not values[f] for f in active_fields):
                        flash("Please fill all required fields.", "error")
                    else:
                        columns = ", ".join(active_fields)
                        placeholders = ", ".join(["%s"] * len(active_fields))

                        cur.execute(
                            f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
                            [values[f] for f in active_fields]
                        )
                        conn.commit()
                        flash("Record added successfully!", "success")

                elif action == "edit" and record_id:
                    if any(not values[f] for f in active_fields):
                        flash("Please fill all required fields.", "error")
                    else:
                        updates = ", ".join(
                            [f"{f} = %s" for f in active_fields]
                        )

                        cur.execute(
                            f"UPDATE {table} SET {updates} WHERE {id_column} = %s",
                            [values[f] for f in active_fields] + [record_id]
                        )
                        conn.commit()
                        flash("Record updated successfully!", "success")

            elif action == "delete" and record_id:
                cur.execute(
                    f"DELETE FROM {table} WHERE {id_column} = %s",
                    [record_id]
                )
                conn.commit()
                flash("Record deleted successfully!", "success")

            return redirect(url_for("manage", section=section))

        # FETCH RECORDS
        cur.execute(f"SELECT * FROM {table} ORDER BY {id_column} DESC")
        records = cur.fetchall()

        # FETCH EDIT RECORD
        edit_id = request.args.get("edit")
        edit_record = None

        if edit_id:
            cur.execute(
                f"SELECT * FROM {table} WHERE {id_column} = %s",
                [edit_id]
            )
            edit_record = cur.fetchone()

        return render_template(
            "index.html",
            section=section,
            config=config,
            tables=TABLES,
            records=records,
            edit_record=edit_record,
            id_column=id_column
        )

    except psycopg2.Error as e:
        conn.rollback()
        flash("Database Error: " + str(e), "error")
        return redirect(url_for("manage", section=section))

    finally:
        cur.close()
        conn.close()


# ERROR HANDLING
@app.errorhandler(404)
def page_not_found(error):
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True)