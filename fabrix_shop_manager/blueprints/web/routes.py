import io

from flask import Blueprint, Response, current_app, render_template, request, send_from_directory, session, redirect, url_for, flash
from openpyxl import Workbook

from ...services.billing_service import get_invoice_or_404
from ...services.dashboard_service import get_dashboard_stats
from ...services.reporting_service import get_report_payload
from ...services.user_service import authenticate_user
from ...services.backup_service import export_database_json, import_database_json


web_bp = Blueprint("web", __name__)


@web_bp.before_app_request
def require_login():
    # Allow login path and static assets without session authentication
    allowed_prefixes = ["/login", "/static", "/favicon.ico", "/service-worker.js", "/manifest.webmanifest"]
    if any(request.path.startswith(p) for p in allowed_prefixes):
        return
    if "user_id" not in session:
        return redirect(url_for("web.login"))


@web_bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("web.dashboard"))
        
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        user = authenticate_user(username, password)
        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("web.dashboard"))
        else:
            flash("Invalid username or password", "error")
            
    return render_template("login.html")


@web_bp.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("web.login"))


@web_bp.get("/")
def dashboard():
    return render_template("dashboard.html", stats=get_dashboard_stats())


@web_bp.get("/inventory/manage")
def inventory_page():
    return render_template("inventory.html")


@web_bp.get("/billing")
def billing():
    return render_template("billing.html")


@web_bp.get("/invoice/<int:invoice_id>")
def view_invoice(invoice_id):
    return render_template("invoice.html", invoice=get_invoice_or_404(invoice_id))


@web_bp.get("/reports")
def reports():
    return _render_report(period=request.args.get("period", "monthly"))


@web_bp.get("/reports/<period>")
def reports_by_period(period):
    return _render_report(period=period)


@web_bp.get("/dealer/manage")
def dealer_page():
    return render_template("dealer.html")


def _render_report(period):
    report = get_report_payload(period=period)
    return render_template(
        "reports.html",
        **report
    )


@web_bp.get("/download-demo")
def download_demo():
    output = io.BytesIO()
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Sheet1"
    sheet.append(["Product Name", "Qty", "Selling Price", "Price for us"])
    sheet.append(["Jeans", 200, 1000, 440])
    sheet.append(["Shirts", 300, 600, 380])
    workbook.save(output)
    output.seek(0)

    return Response(
        output.getvalue(),
        mimetype=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={"Content-Disposition": "attachment; filename=demo_inventory.xlsx"},
    )


@web_bp.get("/manifest.webmanifest")
def web_manifest():
    return send_from_directory(
        current_app.static_folder,
        "pwa/manifest.webmanifest",
        mimetype="application/manifest+json",
    )


@web_bp.get("/service-worker.js")
def service_worker():
    response = send_from_directory(
        current_app.static_folder,
        "js/service-worker.js",
        mimetype="application/javascript",
    )
    response.headers["Cache-Control"] = "no-cache"
    return response


@web_bp.get("/reports/export/sales")
def export_sales():
    period = request.args.get("period", "monthly")
    report = get_report_payload(period=period)
    
    output = io.BytesIO()
    workbook = Workbook()
    
    sheet = workbook.active
    sheet.title = "Sales Report"
    
    sheet.append([
        "Invoice Date", "Invoice Number", "Customer Name", "Customer Phone", 
        "Payment Mode", "Subtotal (Rs)", "Discount (Rs)", "Taxable Value (Rs)", 
        "GST (Rs)", "Total Amount (Rs)", "Amount Paid (Rs)", "Amount Remaining (Rs)", "Profit (Rs)"
    ])
    
    for inv in report["invoices"]:
        taxable = float(inv.subtotal - inv.discount_amount)
        sheet.append([
            inv.date.strftime("%Y-%m-%d %H:%M"),
            inv.invoice_number,
            inv.customer_name,
            inv.customer_phone or "",
            inv.payment_mode or "",
            float(inv.subtotal),
            float(inv.discount_amount),
            taxable,
            float(inv.gst_amount),
            float(inv.total_amount),
            float(inv.amount_paid) if inv.amount_paid is not None else float(inv.total_amount),
            float(inv.amount_remaining) if inv.amount_remaining is not None else 0.0,
            float(inv.total_profit)
        ])
    
    workbook.save(output)
    output.seek(0)
    
    return Response(
        output.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=sales_report_{period}.xlsx"},
    )


@web_bp.get("/reports/export/stock")
def export_stock():
    report = get_report_payload(period="monthly")
    
    output = io.BytesIO()
    workbook = Workbook()
    
    sheet = workbook.active
    sheet.title = "Stock Report"
    
    sheet.append([
        "Product Name", "Current Stock Level", "Purchase Price (Rs)", 
        "Selling Price (Rs)", "Total Cost Value (Rs)", "Total Sale Value (Rs)", "Potential Profit (Rs)"
    ])
    
    for product in report["products"]:
        cost_val = float(product.purchase_price * product.stock)
        sale_val = float(product.price * product.stock)
        potential_profit = sale_val - cost_val
        sheet.append([
            product.name,
            product.stock,
            float(product.purchase_price),
            float(product.price),
            cost_val,
            sale_val,
            potential_profit
        ])
        
    workbook.save(output)
    output.seek(0)
    
    return Response(
        output.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=stock_valuation_report.xlsx"},
    )


@web_bp.get("/users/manage")
def users_page():
    if session.get("role") != "Admin":
        return redirect(url_for("web.dashboard"))
    return render_template("users.html")


@web_bp.get("/database/backup")
def database_backup():
    if session.get("role") != "Admin":
        return "Unauthorized", 403
    backup_data = export_database_json()
    return Response(
        backup_data,
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=fabrix_backup.json"},
    )


@web_bp.post("/database/restore")
def database_restore():
    if session.get("role") != "Admin":
        return "Unauthorized", 403
    file = request.files.get("backup_file")
    if not file:
        flash("No file uploaded", "error")
        return redirect(url_for("web.reports"))
    try:
        content = file.read().decode("utf-8")
        import_database_json(content)
        flash("Database restored successfully!", "success")
    except Exception as e:
        flash(f"Restore failed: {e}", "error")
    return redirect(url_for("web.reports"))
