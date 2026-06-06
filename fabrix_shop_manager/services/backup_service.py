import json
from datetime import datetime
from decimal import Decimal
from sqlalchemy import select, delete
from ..extensions import db
from ..models import Product, Invoice, InvoiceItem, DealerPurchase, User

def export_database_json():
    products = db.session.execute(select(Product)).scalars().all()
    invoices = db.session.execute(select(Invoice)).scalars().all()
    invoice_items = db.session.execute(select(InvoiceItem)).scalars().all()
    dealer_purchases = db.session.execute(select(DealerPurchase)).scalars().all()
    users = db.session.execute(select(User)).scalars().all()
    
    data = {
        "products": [p.to_dict() for p in products],
        "invoices": [
            {
                "id": inv.id,
                "invoice_number": inv.invoice_number,
                "date": inv.date.isoformat(),
                "customer_name": inv.customer_name,
                "customer_phone": inv.customer_phone,
                "payment_mode": inv.payment_mode,
                "subtotal": float(inv.subtotal),
                "discount_percent": float(inv.discount_percent),
                "discount_amount": float(inv.discount_amount),
                "discount_type": inv.discount_type or "percent",
                "discount_value": float(inv.discount_value) if inv.discount_value is not None else float(inv.discount_percent),
                "gst_percent": float(inv.gst_percent),
                "gst_amount": float(inv.gst_amount),
                "total_amount": float(inv.total_amount),
                "amount_paid": float(inv.amount_paid) if inv.amount_paid is not None else float(inv.total_amount),
                "amount_remaining": float(inv.amount_remaining) if inv.amount_remaining is not None else 0.0,
                "total_profit": float(inv.total_profit),
            }
            for inv in invoices
        ],
        "invoice_items": [
            {
                "id": item.id,
                "invoice_id": item.invoice_id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": item.quantity,
                "price": float(item.price),
                "purchase_price": float(item.purchase_price),
                "total": float(item.total),
                "profit": float(item.profit),
            }
            for item in invoice_items
        ],
        "dealer_purchases": [p.to_dict() for p in dealer_purchases],
        "users": [
            {
                "id": u.id,
                "username": u.username,
                "password_hash": u.password_hash,
                "role": u.role,
            }
            for u in users
        ]
    }
    return json.dumps(data, indent=2)

def import_database_json(json_content):
    data = json.loads(json_content)
    
    from ..utils.db import run_transaction
    
    def operation(session):
        # 1. Clear tables
        session.execute(delete(InvoiceItem))
        session.execute(delete(Invoice))
        session.execute(delete(Product))
        session.execute(delete(DealerPurchase))
        session.execute(delete(User))
        
        # 2. Insert Users
        for u in data.get("users", []):
            user = User(
                id=u["id"],
                username=u["username"],
                password_hash=u["password_hash"],
                role=u.get("role", "Staff")
            )
            session.add(user)
            
        # 3. Insert Products
        for p in data.get("products", []):
            product = Product(
                id=p["id"],
                name=p["name"],
                price=Decimal(str(p["price"])),
                purchase_price=Decimal(str(p["purchase_price"])),
                stock=p["stock"]
            )
            session.add(product)
            
        # 4. Insert Invoices
        for inv in data.get("invoices", []):
            invoice = Invoice(
                id=inv["id"],
                invoice_number=inv["invoice_number"],
                date=datetime.fromisoformat(inv["date"]),
                customer_name=inv["customer_name"],
                customer_phone=inv["customer_phone"],
                payment_mode=inv["payment_mode"],
                subtotal=Decimal(str(inv["subtotal"])),
                discount_percent=Decimal(str(inv["discount_percent"])),
                discount_amount=Decimal(str(inv["discount_amount"])),
                discount_type=inv.get("discount_type", "percent"),
                discount_value=Decimal(str(inv.get("discount_value", 0))),
                gst_percent=Decimal(str(inv["gst_percent"])),
                gst_amount=Decimal(str(inv["gst_amount"])),
                total_amount=Decimal(str(inv["total_amount"])),
                amount_paid=Decimal(str(inv.get("amount_paid", inv["total_amount"]))),
                amount_remaining=Decimal(str(inv.get("amount_remaining", 0))),
                total_profit=Decimal(str(inv["total_profit"]))
            )
            session.add(invoice)
            
        # 5. Insert Invoice Items
        for item in data.get("invoice_items", []):
            invoice_item = InvoiceItem(
                id=item["id"],
                invoice_id=item["invoice_id"],
                product_id=item["product_id"],
                product_name=item["product_name"],
                quantity=item["quantity"],
                price=Decimal(str(item["price"])),
                purchase_price=Decimal(str(item["purchase_price"])),
                total=Decimal(str(item["total"])),
                profit=Decimal(str(item["profit"]))
            )
            session.add(invoice_item)
            
        # 6. Insert Dealer Purchases
        for dp in data.get("dealer_purchases", []):
            purchase = DealerPurchase(
                id=dp["id"],
                dealer_name=dp["dealer_name"],
                product_name=dp["product_name"],
                quantity=dp["quantity"],
                purchase_price=Decimal(str(dp["purchase_price"])),
                total_amount=Decimal(str(dp["total_amount"])),
                amount_paid=Decimal(str(dp["amount_paid"])),
                amount_remaining=Decimal(str(dp["amount_remaining"])),
                payment_status=dp["payment_status"],
                delivery_status=dp["delivery_status"],
                purchase_date=datetime.fromisoformat(dp["purchase_date"]),
                delivery_date=datetime.fromisoformat(dp["delivery_date"]) if dp.get("delivery_date") else None,
                payment_date=datetime.fromisoformat(dp.get("payment_date")) if dp.get("payment_date") else None,
                notes=dp.get("notes")
            )
            session.add(purchase)
            
        session.flush()
        
    run_transaction(operation)
