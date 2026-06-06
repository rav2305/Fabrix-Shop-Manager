from sqlalchemy import select
from werkzeug.security import generate_password_hash, check_password_hash
from ..extensions import db
from ..models import User
from ..utils.db import run_transaction
from ..utils.exceptions import ValidationError, NotFoundError

def get_users_list():
    users = db.session.execute(select(User).order_by(User.username.asc())).scalars().all()
    return [u.to_dict() for u in users]

def create_new_user(payload):
    username = (payload.get("username") or "").strip().lower()
    password = payload.get("password", "")
    role = payload.get("role", "Staff").strip()

    if not username or not password:
        raise ValidationError("Username and Password are required")
        
    if role not in ["Admin", "Staff"]:
        role = "Staff"

    def operation(session):
        # Check if username exists
        existing = session.execute(
            select(User).where(User.username == username)
        ).scalar_one_or_none()
        if existing:
            raise ValidationError(f"User '{username}' already exists")

        new_user = User(
            username=username,
            password_hash=generate_password_hash(password),
            role=role
        )
        session.add(new_user)
        session.flush()
        return new_user.to_dict()

    return run_transaction(operation)

def delete_user_account(user_id):
    def operation(session):
        user = session.execute(
            select(User).where(User.id == user_id).with_for_update()
        ).scalar_one_or_none()
        if not user:
            raise NotFoundError("User not found")
            
        # Prevent deleting the last admin
        if user.role == "Admin":
            admin_count = session.query(User).filter_by(role="Admin").count()
            if admin_count <= 1:
                raise ValidationError("Cannot delete the last administrator user")

        session.delete(user)
        return {"id": user_id}

    return run_transaction(operation)

def authenticate_user(username, password):
    username = (username or "").strip().lower()
    user = db.session.execute(
        select(User).where(User.username == username)
    ).scalar_one_or_none()
    
    if user and check_password_hash(user.password_hash, password):
        return user.to_dict()
    return None
