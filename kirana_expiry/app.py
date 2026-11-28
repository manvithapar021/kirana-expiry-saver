"""Kirana Expiry Saver: Flask app, no login needed for the demo."""
import io
import os
from datetime import date

import pandas as pd
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from .logic import (
    compute_metrics,
    discount_pct,
    expiry_status,
    fefo_groups,
    is_clearance_item,
    suggested_price,
)
from .models import CATEGORIES, Item, SavedLog, db
from .seed import seed_data


def create_app(test_config=None):
    app = Flask(__name__, template_folder="../templates")
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-kirana-expiry-saver")
    db_path = os.path.join(app.instance_path, "kirana.db")
    if test_config and test_config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = test_config["SQLALCHEMY_DATABASE_URI"]
    else:
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + db_path
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    os.makedirs(app.instance_path, exist_ok=True)

    with app.app_context():
        db.create_all()
        if not test_config:
            seed_data()

    def item_view(item):
        return {
            "item": item,
            "status": expiry_status(item.expiry_date),
            "discount": discount_pct(item.expiry_date),
            "suggested": suggested_price(item.selling_price, item.expiry_date),
            "cost_value": round(item.quantity * item.cost_price, 2),
        }

    def waste_totals():
        logs = SavedLog.query.all()
        return {
            "total_value_saved": round(sum(l.value_saved for l in logs), 2),
            "total_items_saved": sum(l.quantity for l in logs),
            "total_kg_saved": round(sum(l.weight_saved for l in logs), 2),
            "total_donated_kg": round(
                sum(l.weight_saved for l in logs if l.action == "donated"), 2
            ),
            "log_count": len(logs),
        }

    @app.route("/")
    def dashboard():
        q = request.args.get("q", "").strip()
        category = request.args.get("category", "")
        status_filter = request.args.get("status", "")
        query = Item.query
        if q:
            query = query.filter(Item.name.ilike(f"%{q}%"))
        if category:
            query = query.filter(Item.category == category)
        items = query.order_by(Item.expiry_date.asc()).all()
        views = [item_view(i) for i in items]
        if status_filter:
            views = [v for v in views if v["status"] == status_filter]
        all_items = Item.query.all()
        metrics = compute_metrics(all_items)
        groups = fefo_groups(all_items)
        sell_first_ids = {g["sell_first_id"] for g in groups if g["multi_batch"]}
        return render_template(
            "index.html",
            views=views,
            metrics=metrics,
            waste=waste_totals(),
            groups=[g for g in groups if g["multi_batch"]],
            sell_first_ids=sell_first_ids,
            categories=CATEGORIES,
            q=q,
            category=category,
            status_filter=status_filter,
            clearance_count=sum(
                1 for i in all_items if is_clearance_item(i.expiry_date)
            ),
        )

    @app.route("/clearance")
    def clearance():
        items = Item.query.order_by(Item.expiry_date.asc()).all()
        views = [
            item_view(i) for i in items if is_clearance_item(i.expiry_date)
        ]
        return render_template("clearance.html", views=views)

    @app.route("/donations")
    def donations():
        logs = SavedLog.query.order_by(SavedLog.id.desc()).all()
        return render_template(
            "donations.html", logs=logs, waste=waste_totals()
        )

    @app.route("/item/<int:item_id>")
    def item_detail(item_id):
        item = Item.query.get_or_404(item_id)
        same_name = (
            Item.query.filter(Item.name.ilike(item.name))
            .order_by(Item.expiry_date.asc())
            .all()
        )
        groups = fefo_groups(same_name)
        sell_first_id = (
            groups[0]["sell_first_id"] if groups and groups[0]["multi_batch"] else None
        )
        return render_template(
            "item.html",
            view=item_view(item),
            batches=[item_view(i) for i in same_name],
            sell_first_id=sell_first_id,
        )

    @app.route("/add", methods=["GET", "POST"])
    def add_item():
        if request.method == "POST":
            item = Item(
                name=request.form["name"].strip(),
                category=request.form["category"],
                batch=request.form.get("batch", "").strip(),
                quantity=int(request.form["quantity"]),
                weight_kg=float(request.form.get("weight_kg") or 1.0),
                cost_price=float(request.form["cost_price"]),
                selling_price=float(request.form["selling_price"]),
                expiry_date=date.fromisoformat(request.form["expiry_date"]),
                supplier=request.form.get("supplier", "").strip(),
            )
            db.session.add(item)
            db.session.commit()
            flash("Item added.")
            return redirect(url_for("dashboard"))
        return render_template("form.html", item=None, categories=CATEGORIES)

    @app.route("/edit/<int:item_id>", methods=["GET", "POST"])
    def edit_item(item_id):
        item = Item.query.get_or_404(item_id)
        if request.method == "POST":
            item.name = request.form["name"].strip()
            item.category = request.form["category"]
            item.batch = request.form.get("batch", "").strip()
            item.quantity = int(request.form["quantity"])
            item.weight_kg = float(request.form.get("weight_kg") or 1.0)
            item.cost_price = float(request.form["cost_price"])
            item.selling_price = float(request.form["selling_price"])
            item.expiry_date = date.fromisoformat(request.form["expiry_date"])
            item.supplier = request.form.get("supplier", "").strip()
            db.session.commit()
            flash("Item updated.")
            return redirect(url_for("dashboard"))
        return render_template("form.html", item=item, categories=CATEGORIES)

    @app.route("/delete/<int:item_id>", methods=["POST"])
    def delete_item(item_id):
        item = Item.query.get_or_404(item_id)
        db.session.delete(item)
        db.session.commit()
        flash("Item deleted.")
        return redirect(url_for("dashboard"))

    @app.route("/item/<int:item_id>/action", methods=["POST"])
    def item_action(item_id):
        item = Item.query.get_or_404(item_id)
        action = request.form.get("action", "")
        if action not in ("sold", "cleared", "donated"):
            abort(400, "Unknown action")
        try:
            qty = int(request.form.get("quantity") or 0)
        except ValueError:
            abort(400, "Quantity must be a number")
        if qty <= 0 or qty > item.quantity:
            abort(400, "Quantity must be between 1 and the stock on hand")
        recipient = request.form.get("recipient", "").strip()
        if action == "donated" and not recipient:
            recipient = "Local food bank"
        db.session.add(
            SavedLog(
                item_name=item.name,
                action=action,
                quantity=qty,
                value_saved=round(qty * item.cost_price, 2),
                weight_saved=round(qty * item.weight_kg, 2),
                recipient=recipient if action == "donated" else "",
                date=date.today(),
            )
        )
        item.quantity -= qty
        if item.quantity == 0:
            db.session.delete(item)
        db.session.commit()
        flash(f"Logged {qty} x {item.name} as {action}.")
        return redirect(url_for("dashboard"))

    @app.route("/report.xlsx")
    def report():
        items = Item.query.order_by(Item.expiry_date.asc()).all()
        rows = []
        for item in items:
            view = item_view(item)
            rows.append(
                {
                    "Name": item.name,
                    "Category": item.category,
                    "Batch": item.batch,
                    "Quantity": item.quantity,
                    "Weight kg (each)": item.weight_kg,
                    "Cost price (Rs)": item.cost_price,
                    "Selling price (Rs)": item.selling_price,
                    "Expiry date": item.expiry_date.isoformat(),
                    "Status": view["status"],
                    "Discount %": view["discount"],
                    "Suggested price (Rs)": view["suggested"],
                    "Cost value (Rs)": view["cost_value"],
                    "Supplier": item.supplier,
                }
            )
        metrics = compute_metrics(items)
        waste = waste_totals()
        summary = pd.DataFrame(
            [
                ["Total items", metrics["total_items"]],
                ["Total quantity", metrics["total_quantity"]],
                ["Total cost value (Rs)", metrics["total_cost_value"]],
                ["Total selling value (Rs)", metrics["total_selling_value"]],
                ["Value at risk, expiring in 30 days (Rs)", metrics["value_at_risk"]],
                ["Expired items", metrics["buckets"]["Expired"]],
                ["Urgent, 7 days", metrics["buckets"]["Urgent (7 days)"]],
                ["Expires in 14 days", metrics["buckets"]["Expires in 14 days"]],
                ["Expires in 30 days", metrics["buckets"]["Expires in 30 days"]],
                ["OK", metrics["buckets"]["OK"]],
                ["Value saved from expiry (Rs)", waste["total_value_saved"]],
                ["Items saved", waste["total_items_saved"]],
                ["Food saved (kg)", waste["total_kg_saved"]],
            ],
            columns=["Metric", "Value"],
        )
        full = pd.DataFrame(rows)
        expiring = full[full["Status"] != "OK"] if not full.empty else full
        expired = full[full["Status"] == "Expired"] if not full.empty else full
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            summary.to_excel(writer, sheet_name="Summary", index=False)
            expiring.to_excel(writer, sheet_name="Expiring Soon", index=False)
            expired.to_excel(writer, sheet_name="Expired", index=False)
            full.to_excel(writer, sheet_name="Full Inventory", index=False)
        output.seek(0)
        return send_file(
            output,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="kirana-expiry-report.xlsx",
        )

    return app


app = create_app()
