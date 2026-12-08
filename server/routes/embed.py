"""Embeddable forms routes."""
from __future__ import annotations

from flask import Blueprint, render_template

bp = Blueprint("embed", __name__)


@bp.route("/embed/contact", methods=["GET"])
def contact_form():
    """Serve the embeddable contact form."""
    return render_template("embed_contact.html")


@bp.route("/embed/newsletter", methods=["GET"])
def newsletter_form():
    """Serve the embeddable newsletter subscription form."""
    return render_template("embed_newsletter.html")
