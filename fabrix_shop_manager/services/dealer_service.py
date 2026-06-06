from datetime import datetime
from decimal import Decimal
from sqlalchemy import select
from ..extensions import db
from ..models import DealerPurchase, Product
from ..utils.db import run_transaction
from ..utils.decimal_utils import parse_decimal, parse_int, quantize_money
from ..utils.exceptions import ValidationError, NotFoundError

def create_purchase(payload):
    dealer_name = (payload.get("dealer_name") or "").strip()
    product_name = (payload.get("product_name") or "").strip()
    if not dealer_name or not product_name:
        raise ValidationError("Dealer name and Product name are required")

    quantity = parse_int(payload.get("quantity"), "quantity")
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero")

    purchase_price = parse_decimal(payload.get("purchase_price"), "purchase_price")
    if purchase_price <= 0:
        raise ValidationError("Purchase price must be greater than zero")

    total_amount = quantize_money(purchase_price * quantity)
    amount_paid = parse_decimal(payload.get("amount_paid", 0), "amount_paid")
    if amount_paid > total_amount:
        amount_paid = total_amount
    amount_remaining = quantize_money(total_amount - amount_paid)

    # Determine payment status
    if amount_paid >= total_amount:
        payment_status = "Paid"
    elif amount_paid > 0:
        payment_status = "Partial"
    else:
        payment_status = "Pending"

    delivery_status = payload.get("delivery_status", "Ordered")
    notes = payload.get("notes")

    # Optional auto-stock increment if delivered immediately
    auto_add_stock = payload.get("auto_add_stock", False)

    def operation(session):
        purchase = DealerPurchase(
            dealer_name=dealer_name,
            product_name=product_name,
            quantity=quantity,
            purchase_price=purchase_price,
            total_amount=total_amount,
            amount_paid=amount_paid,
            amount_remaining=amount_remaining,
            payment_status=payment_status,
            delivery_status=delivery_status,
            notes=notes,
            purchase_date=datetime.utcnow()
        )
        if delivery_status == "Delivered":
            purchase.delivery_date = datetime.utcnow()
            
        if payment_status == "Paid":
            purchase.payment_date = datetime.utcnow()

        session.add(purchase)
        
        # If auto-increment stock is requested, find or create the product and add stock
        if auto_add_stock and delivery_status == "Delivered":
            # Try to find a matching product by name
            product = session.execute(
                select(Product).where(Product.name == product_name).with_for_update()
            ).scalar_one_or_none()
            if product:
                product.stock += quantity
                # update purchase price if it's new
                product.purchase_price = purchase_price
            else:
                new_product = Product(
                    name=product_name,
                    price=quantize_money(purchase_price * Decimal("1.30")), # 30% markup default
                    purchase_price=purchase_price,
                    stock=quantity
                )
                session.add(new_product)
                
        session.flush()
        return purchase.to_dict()

    return run_transaction(operation)

def get_purchases():
    purchases = db.session.execute(
        select(DealerPurchase).order_by(DealerPurchase.purchase_date.desc())
    ).scalars().all()
    return [p.to_dict() for p in purchases]

def update_purchase(purchase_id, payload):
    def operation(session):
        purchase = session.execute(
            select(DealerPurchase).where(DealerPurchase.id == purchase_id).with_for_update()
        ).scalar_one_or_none()
        if not purchase:
            raise NotFoundError("Dealer purchase entry not found")

        # Update editable fields
        if "dealer_name" in payload:
            purchase.dealer_name = payload["dealer_name"].strip()
        if "product_name" in payload:
            purchase.product_name = payload["product_name"].strip()
        if "quantity" in payload:
            purchase.quantity = parse_int(payload["quantity"], "quantity")
        if "purchase_price" in payload:
            purchase.purchase_price = parse_decimal(payload["purchase_price"], "purchase_price")
        
        # Recalculate totals
        purchase.total_amount = quantize_money(purchase.purchase_price * purchase.quantity)
        
        if "amount_paid" in payload:
            purchase.amount_paid = parse_decimal(payload["amount_paid"], "amount_paid")
            if purchase.amount_paid > purchase.total_amount:
                purchase.amount_paid = purchase.total_amount
            purchase.amount_remaining = quantize_money(purchase.total_amount - purchase.amount_paid)

        # Update payment status
        if purchase.amount_paid >= purchase.total_amount:
            purchase.payment_status = "Paid"
            if not purchase.payment_date:
                purchase.payment_date = datetime.utcnow()
        elif purchase.amount_paid > 0:
            purchase.payment_status = "Partial"
            purchase.payment_date = None
        else:
            purchase.payment_status = "Pending"
            purchase.payment_date = None

        if "delivery_status" in payload:
            old_delivery = purchase.delivery_status
            new_delivery = payload["delivery_status"]
            purchase.delivery_status = new_delivery
            
            if new_delivery == "Delivered" and old_delivery != "Delivered":
                purchase.delivery_date = datetime.utcnow()
                # If they select delivered, auto-increment stock if requested
                if payload.get("auto_add_stock", False):
                    product = session.execute(
                        select(Product).where(Product.name == purchase.product_name).with_for_update()
                    ).scalar_one_or_none()
                    if product:
                        product.stock += purchase.quantity
                        product.purchase_price = purchase.purchase_price
                    else:
                        new_p = Product(
                            name=purchase.product_name,
                            price=quantize_money(purchase.purchase_price * Decimal("1.30")),
                            purchase_price=purchase.purchase_price,
                            stock=purchase.quantity
                        )
                        session.add(new_p)
            elif new_delivery != "Delivered":
                purchase.delivery_date = None
                
        if "notes" in payload:
            purchase.notes = payload["notes"]

        session.flush()
        return purchase.to_dict()

    return run_transaction(operation)

def delete_purchase(purchase_id):
    def operation(session):
        purchase = session.execute(
            select(DealerPurchase).where(DealerPurchase.id == purchase_id).with_for_update()
        ).scalar_one_or_none()
        if not purchase:
            raise NotFoundError("Dealer purchase entry not found")
        session.delete(purchase)
        return {"id": purchase_id}
    return run_transaction(operation)
