import json
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, send_from_directory
from flask_login import current_user
from sqlalchemy import inspect as sa_inspect
from werkzeug.exceptions import HTTPException

from .api_v1 import api_v1
from .config import BASE_DIR, Config
from .extensions import csrf, db, limiter, login_manager
from .models import User
from .seeders import seed_all
from .web_api import web_api


def create_app(config_object=None) -> Flask:
    load_dotenv(BASE_DIR / ".env")
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=None,
    )
    app.config.from_object(config_object or Config)
    app.config["_RESOLVE"] = Config.resolve
    app.json.sort_keys = False

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    login_manager.login_view = None

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/web-api"):
            return jsonify({"message": "Unauthenticated."}), 401
        return jsonify({"message": "Unauthenticated."}), 401

    csrf.exempt(api_v1)

    app.register_blueprint(api_v1)
    app.register_blueprint(web_api)

    @app.cli.command("init-db")
    def init_db_command():
        db.create_all()
        print("Schema created.")

    @app.cli.command("seed")
    def seed_command():
        db.create_all()
        for message in seed_all():
            print(message)

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        if request.path.startswith(("/api/", "/web-api")):
            response = error.get_response()
            response.data = json.dumps({"message": error.description})
            response.content_type = "application/json"
            return response
        if error.code in (404, 500, 503):
            return render_template("index.html", app_name="MyVentory", assets=_assets()), error.code
        return error

    @app.errorhandler(Exception)
    def handle_exception(error):
        app.logger.exception(error)
        if request.path.startswith(("/api/", "/web-api")):
            return jsonify({"message": "Server Error"}), 500
        return render_template("index.html", app_name="MyVentory", assets=_assets()), 500

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.context_processor
    def inject_globals():
        return {"auth_user": current_user if current_user.is_authenticated else None}

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def spa(path):
        if not path:
            return redirect("/dashboard" if current_user.is_authenticated else "/login")
        if path.startswith(("api/", "web-api/")):
            return jsonify({"message": "Not Found"}), 404
        if path.startswith("static/dist/"):
            return send_from_directory(BASE_DIR / "static" / "dist", path[len("static/dist/") :])
        for folder in (BASE_DIR / "public", BASE_DIR / "static" / "dist"):
            candidate = folder / path
            if path and candidate.is_file():
                return send_from_directory(folder, path)
        return render_template("index.html", app_name="MyVentory", assets=_assets())

    bootstrap(app)
    return app


def _assets() -> dict:
    manifest_path = BASE_DIR / "static" / "dist" / ".vite" / "manifest.json"
    if not manifest_path.is_file():
        return {"dev": True, "js": ["/static/dist/js/app.js"], "css": ["/static/dist/css/app.css"]}
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"dev": False, "js": [], "css": []}
    entry = manifest.get("resources/js/app.js") or next(iter(manifest.values()), {})
    imports = entry.get("imports") or []
    css = list(entry.get("css") or [])
    js = [entry.get("file")] if entry.get("file") else []
    for key in imports:
        chunk = manifest.get(key, {})
        css.extend(chunk.get("css") or [])
    return {
        "dev": False,
        "js": [f"/static/dist/{name}" for name in dict.fromkeys(js) if name],
        "css": [f"/static/dist/{name}" for name in dict.fromkeys(css) if name],
    }


def bootstrap(app: Flask) -> None:
    with app.app_context():
        try:
            inspector = sa_inspect(db.engine)
            if "users" not in inspector.get_table_names():
                db.create_all()
        except Exception:
            app.logger.exception("Database bootstrap skipped; database not reachable yet.")
