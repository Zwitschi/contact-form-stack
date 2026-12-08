"""Blueprint registration for the server application."""
from __future__ import annotations

from flask import Flask

from . import admin, auth, contact, embed, monitoring, newsletter, static


def register_blueprints(app: Flask) -> None:
    """Register all HTTP blueprints with the Flask app."""
    app.register_blueprint(contact.bp)
    app.register_blueprint(newsletter.bp)
    app.register_blueprint(monitoring.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(embed.bp)
    app.register_blueprint(static.bp)
