import os
import secrets
import hashlib
import threading
import logging
from datetime import datetime, timedelta, UTC

from flask import Blueprint, request, jsonify, render_template, session
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_cursor
from utils import limiter, send_security_action_email

logger = logging.getLogger(__name__)

APP_BASE_URL = os.getenv("APP_BASE_URL", "http://127.0.0.1:5000/")

security_bp = Blueprint("security", __name__)


def _get_user(user_id):
    with get_cursor() as cursor:
        cursor.execute("SELECT password_hashed, email FROM users WHERE id = %s", (user_id,))
        return cursor.fetchone()


def _create_action_token(user_id, action_type, payload=None, hours_valid=24):
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires_at = datetime.now(UTC) + timedelta(hours=hours_valid)

    with get_cursor() as cursor:
        cursor.execute("""
            INSERT INTO account_action_tokens (user_id, action_type, token_hash, payload, expires_at)
            VALUES (%s, %s, %s, %s, %s)
        """, (user_id, action_type, token_hash, payload, expires_at))

    return token


def _notify_action(email, action_label, token):
    undo_link = f"{APP_BASE_URL.rstrip('/')}/security/undo/{token}"
    try:
        send_security_action_email(email, action_label, undo_link)
    except Exception as exc:
        logger.error("Failed to send security action email: %s", exc)


@security_bp.route("/delete_account", methods=["POST"])
@limiter.limit("1 per hour")
def delete_account():
    if "user_id" not in session:
        return jsonify(success=False, error="Unauthorized"), 401

    current_password = request.form.get("current_password")
    if not current_password:
        return jsonify(success=False, error="Current password is required"), 400

    user_id = session["user_id"]
    user = _get_user(user_id)

    if not user or not check_password_hash(user["password_hashed"], current_password):
        return jsonify(success=False, error="Incorrect password"), 403

    with get_cursor() as cursor:
        cursor.execute("UPDATE users SET pending_deletion_at = NOW() WHERE id = %s", (user_id,))

    token = _create_action_token(user_id, "account_deletion")
    threading.Thread(target=_notify_action, args=(user["email"], "account deletion", token)).start()

    session.clear()
    return jsonify(success=True, message="Account scheduled for deletion. Check your email if this wasn't you.")


@security_bp.route("/change_password", methods=["POST"])
@limiter.limit("1 per hour")
def change_password():
    if "user_id" not in session:
        return jsonify(success=False, error="Unauthorized"), 401

    current_password = request.form.get("current_password")
    new_password = request.form.get("new_password")

    if not current_password:
        return jsonify(success=False, error="Current password is required"), 400

    if not new_password or len(new_password) < 8:
        return jsonify(success=False, error="New password is required and must be at least 8 characters long"), 400

    user_id = session["user_id"]
    user = _get_user(user_id)

    if not user or not check_password_hash(user["password_hashed"], current_password):
        return jsonify(success=False, error="Incorrect current password"), 403

    old_hash = user["password_hashed"]
    new_hash = generate_password_hash(new_password)

    with get_cursor() as cursor:
        cursor.execute("UPDATE users SET password_hashed = %s WHERE id = %s", (new_hash, user_id))

    token = _create_action_token(user_id, "password_change", payload=old_hash)
    threading.Thread(target=_notify_action, args=(user["email"], "password change", token)).start()

    return jsonify(success=True, message="Password changed. We've emailed you — use the link there if this wasn't you.")


@security_bp.route("/security/undo/<token>")
@limiter.limit("3 per hour")
def undo_action(token):
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with get_cursor() as cursor:
        cursor.execute("""
            SELECT id, user_id, action_type, payload
            FROM account_action_tokens
            WHERE token_hash = %s AND used = FALSE AND expires_at > NOW()
        """, (token_hash,))
        row = cursor.fetchone()

        if not row:
            return render_template("undo.html", valid=False)

        if row["action_type"] == "password_change":
            cursor.execute(
                "UPDATE users SET password_hashed = %s WHERE id = %s",
                (row["payload"], row["user_id"])
            )
        elif row["action_type"] == "account_deletion":
            cursor.execute(
                "UPDATE users SET pending_deletion_at = NULL WHERE id = %s",
                (row["user_id"],)
            )

        cursor.execute("UPDATE account_action_tokens SET used = TRUE WHERE id = %s", (row["id"],))

    return render_template("undo.html", valid=True, action_type=row["action_type"])