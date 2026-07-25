from flask import Blueprint, request, jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_cursor
from utils import limiter

security_bp = Blueprint("security", __name__)

@security_bp.route("/delete_account", methods=["POST"])
@limiter.limit("5 per hour")
def delete_account():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    current_password = request.form.get("current_password")
    if not current_password:
        return jsonify({"error": "Current password is required"}), 400
    
    with get_cursor() as cursor:
        cursor.execute("SELECT password_hashed FROM users WHERE id = %s", (session["user_id"],))
        user = cursor.fetchone()
        if not user:
            return jsonify({"error": "User not found"}), 404

    if check_password_hash(user["password_hashed"], current_password) is False:
        return jsonify({"error": "Incorrect password"}), 403

    user_id = session["user_id"]

    with get_cursor() as cursor:
        cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))

    session.clear()
    return jsonify(success= True, message= "Account deleted successfully"), 200

@security_bp.route("/change_password", methods=["POST"])
@limiter.limit("5 per hour")
def change_password():
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    user_id = session["user_id"]

    current_password = request.form.get("current_password")
    new_password = request.form.get("new_password")

    if not current_password:
        return jsonify({"error": "Current password is required"}), 400

    if not new_password or len(new_password) < 8:
            return jsonify({"error": "New password is required and must be at least 8 characters long"}), 400
    
    with get_cursor() as cursor:
        cursor.execute("SELECT password_hashed FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        if not user or not check_password_hash(user["password_hashed"], current_password):
            return jsonify({"error": "Incorrect current password"}), 403

    with get_cursor() as cursor:
        cursor.execute("UPDATE users SET password_hashed = %s WHERE id = %s", (generate_password_hash(new_password), user_id))

    return jsonify(success=True, message= "Password changed successfully"), 200