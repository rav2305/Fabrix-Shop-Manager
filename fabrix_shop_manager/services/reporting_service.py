from datetime import datetime, timedelta
from sqlalchemy import select
from ..extensions import db
from ..models import Invoice, Product

REPORT_PERIODS = {
    "monthly": 30,
    "3months": 90,
    "6months": 180,
    "yearly": 365,
}

def get_report_payload(period):
    days = REPORT_PERIODS.get(period, 30)
    start_date = datetime.utcnow() - timedelta(days=days)
    invoices = db.session.execute(
        select(Invoice).where(Invoice.date >= start_date).order_by(Invoice.date.desc())
    ).scalars().all()

    # Calculations for Sales
    total_sales = sum(float(invoice.total_amount) for invoice in invoices)
    total_profit = sum(float(invoice.total_profit) for invoice in invoices)
    total_subtotal = sum(float(invoice.subtotal) for invoice in invoices)
    total_discount = sum(float(invoice.discount_amount) for invoice in invoices)
    total_gst = sum(float(invoice.gst_amount) for invoice in invoices)
    taxable_value = total_subtotal - total_discount

    # Calculations for Stock
    products = db.session.execute(select(Product).order_by(Product.name.asc())).scalars().all()
    total_stock_qty = sum(product.stock for product in products)
    total_stock_value_cost = sum(float(product.purchase_price * product.stock) for product in products)
    total_stock_value_sale = sum(float(product.price * product.stock) for product in products)

    return {
        "period": period if period in REPORT_PERIODS else "monthly",
        "invoices": invoices,
        "total_sales": total_sales,
        "total_profit": total_profit,
        "total_subtotal": total_subtotal,
        "total_discount": total_discount,
        "total_gst": total_gst,
        "taxable_value": taxable_value,
        "total_invoices": len(invoices),
        
        # Stock reports
        "products": products,
        "total_stock_qty": total_stock_qty,
        "total_stock_value_cost": total_stock_value_cost,
        "total_stock_value_sale": total_stock_value_sale,
    }
