from datetime import datetime
from decimal import Decimal

from sqlalchemy import Numeric

from ..extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )


class Product(TimestampMixin, db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    price = db.Column(Numeric(10, 2), nullable=False)
    purchase_price = db.Column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    stock = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "price": float(self.price),
            "purchase_price": float(self.purchase_price),
            "stock": self.stock,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class Invoice(TimestampMixin, db.Model):
    __tablename__ = "invoices"

    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(64), unique=True, nullable=False, index=True)
    date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    customer_name = db.Column(db.String(120), nullable=False)
    customer_phone = db.Column(db.String(32), nullable=True)
    payment_mode = db.Column(db.String(50), nullable=True)
    subtotal = db.Column(Numeric(12, 2), nullable=False)
    discount_percent = db.Column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    discount_amount = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    discount_type = db.Column(db.String(20), nullable=False, default="percent")
    discount_value = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    gst_percent = db.Column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    gst_amount = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    total_amount = db.Column(Numeric(12, 2), nullable=False)
    amount_paid = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    amount_remaining = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    total_profit = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))

    items = db.relationship(
        "InvoiceItem",
        backref="invoice",
        lazy="selectin",
        cascade="all, delete-orphan",
        order_by="InvoiceItem.id",
    )


class InvoiceItem(TimestampMixin, db.Model):
    __tablename__ = "invoice_items"

    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(
        db.Integer, db.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    product_name = db.Column(db.String(120), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(Numeric(10, 2), nullable=False)
    purchase_price = db.Column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    total = db.Column(Numeric(12, 2), nullable=False)
    profit = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))


class DealerPurchase(TimestampMixin, db.Model):
    __tablename__ = "dealer_purchases"

    id = db.Column(db.Integer, primary_key=True)
    dealer_name = db.Column(db.String(120), nullable=False)
    product_name = db.Column(db.String(120), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    purchase_price = db.Column(Numeric(10, 2), nullable=False)
    total_amount = db.Column(Numeric(12, 2), nullable=False)
    amount_paid = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    amount_remaining = db.Column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    payment_status = db.Column(db.String(50), nullable=False, default="Pending") # "Pending", "Partial", "Paid"
    delivery_status = db.Column(db.String(50), nullable=False, default="Ordered") # "Ordered", "Delivered", "Cancelled"
    purchase_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    delivery_date = db.Column(db.DateTime, nullable=True)
    payment_date = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "dealer_name": self.dealer_name,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "purchase_price": float(self.purchase_price),
            "total_amount": float(self.total_amount),
            "amount_paid": float(self.amount_paid),
            "amount_remaining": float(self.amount_remaining),
            "payment_status": self.payment_status,
            "delivery_status": self.delivery_status,
            "purchase_date": self.purchase_date.isoformat(),
            "delivery_date": self.delivery_date.isoformat() if self.delivery_date else None,
            "payment_date": self.payment_date.isoformat() if self.payment_date else None,
            "notes": self.notes,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(50), nullable=False, default="Staff") # "Admin", "Staff"

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


__all__ = ["db", "Product", "Invoice", "InvoiceItem", "DealerPurchase", "User"]
