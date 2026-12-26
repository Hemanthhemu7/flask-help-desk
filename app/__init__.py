"""Application factory for the Flask IT Help Desk."""

import os
from pathlib import Path

from flask import Flask

from . import db
from .routes import bp as main_bp


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-change-this-secret-key"),
        DATABASE=os.environ.get(
            "DATABASE_PATH", str(Path(app.instance_path) / "helpdesk.db")
        ),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    if test_config is not None:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    app.register_blueprint(main_bp)

    with app.app_context():
        db.init_db()

    return app
