from pathlib import Path

from flask import Flask, jsonify, render_template, request

from .blueprints.api.routes import api_bp
from .blueprints.web.routes import web_bp
from .config import get_config
from .extensions import init_extensions, db
from .sockets.events import register_socket_handlers
from .utils.exceptions import AppError


def create_app(config_object=None):
    project_root = Path(__file__).resolve().parent.parent
    app = Flask(
        __name__,
        template_folder=str(project_root / "templates"),
        static_folder=str(project_root / "static"),
    )
    app.config.from_object(config_object or get_config())

    init_extensions(app)
    register_blueprints(app)
    register_error_handlers(app)
    register_socket_handlers()
    setup_database_schema(app)

    return app


def setup_database_schema(app):
    from sqlalchemy import inspect, text
    with app.app_context():
        db.create_all()
        try:
            inspector = inspect(db.engine)
            if "invoices" in inspector.get_table_names():
                columns = [c["name"] for c in inspector.get_columns("invoices")]
                alterations = []
                if "discount_type" not in columns:
                    alterations.append("ALTER TABLE invoices ADD COLUMN discount_type VARCHAR(20) NOT NULL DEFAULT 'percent'")
                if "discount_value" not in columns:
                    alterations.append("ALTER TABLE invoices ADD COLUMN discount_value NUMERIC(12, 2) NOT NULL DEFAULT 0.00")
                if "amount_paid" not in columns:
                    alterations.append("ALTER TABLE invoices ADD COLUMN amount_paid NUMERIC(12, 2) NOT NULL DEFAULT 0.00")
                if "amount_remaining" not in columns:
                    alterations.append("ALTER TABLE invoices ADD COLUMN amount_remaining NUMERIC(12, 2) NOT NULL DEFAULT 0.00")

                for sql in alterations:
                    try:
                        db.session.execute(text(sql))
                        db.session.commit()
                    except Exception as e:
                        db.session.rollback()
            
            # Seed default admin user if none exists
            from .models import User
            from sqlalchemy import select
            from werkzeug.security import generate_password_hash
            user_exists = db.session.execute(select(User).limit(1)).scalar_one_or_none()
            if not user_exists:
                default_user = User(
                    username="sagarsarajput7773@gmail.com",
                    password_hash=generate_password_hash("Effective1"),
                    role="Admin"
                )
                db.session.add(default_user)
                db.session.commit()
        except Exception as e:
            db.session.rollback()


def register_blueprints(app: Flask) -> None:
    app.register_blueprint(api_bp)
    app.register_blueprint(web_bp)


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        if error.as_json:
            response = jsonify(error.to_dict())
            response.status_code = error.status_code
            return response
        return error.message, error.status_code

    @app.errorhandler(404)
    def handle_not_found(_error):
        if _wants_json_error():
            return jsonify({"success": False, "message": "Resource not found"}), 404
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def handle_server_error(_error):
        if _wants_json_error():
            return jsonify({"success": False, "message": "Internal server error"}), 500
        return render_template("500.html"), 500


def _wants_json_error():
    accept_header = request.headers.get("Accept", "").lower()
    if request.path.startswith(("/bill", "/dashboard", "/stock", "/api/")):
        return True
    if request.path.startswith("/inventory"):
        return request.method != "GET" or "application/json" in accept_header
    return "application/json" in accept_header
