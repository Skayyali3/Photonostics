import os
from flask import render_template, request, session, redirect, Blueprint, jsonify, send_from_directory, Response, current_app
from datetime import datetime

from utils import get_user_devices, MAXIMUM_POWER_MILLIWATTS, limiter
from db import get_cursor

web_bp = Blueprint("web", __name__)

@web_bp.route("/")
def homepage():
    if "user_id" in session:
        return redirect("/dashboard")
    return redirect("/login")

@web_bp.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/")
    devices = get_user_devices(session["user_id"])
    return render_template("dashboard.html", logged_in=True, devices=devices)

@web_bp.route("/devices", methods=["GET", "POST"])
def devices():
    if "user_id" not in session:
        return redirect("/")

    if request.method == "GET":
        return render_template(
            "devices.html",
            logged_in=True,
            devices=get_user_devices(session["user_id"])
        )

    deviceID = request.form.get("device_id", "").strip()
    nickname = request.form.get("nickname", "").strip()
    maxPower = request.form.get("max_power", "").strip()
    isAJAX = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    
    try:
        maxPowerInt = int(maxPower)
        if not (0 <= maxPowerInt <= MAXIMUM_POWER_MILLIWATTS):
            raise ValueError()
    except (ValueError, TypeError):
        msg = "Max Power must be a positive integer within valid operating constraints."
        if isAJAX:
            return jsonify(success=False, error=msg), 400
        return render_template("devices.html", logged_in=True, devices=get_user_devices(session["user_id"]), error=msg)

    if not deviceID or not nickname or not maxPower:
        msg = "All fields are required."
        if isAJAX:
            return jsonify(success=False, error=msg), 400
        return render_template("devices.html", logged_in=True, devices=get_user_devices(session["user_id"]), error=msg)

    with get_cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM devices WHERE device_id = %s AND user_id = %s",
            (deviceID, session["user_id"])
        )
        
        addedAlready = cursor.fetchone()

        if addedAlready:
            msg = "You already added this device."
            if isAJAX:
                return jsonify(success=False, error=msg), 409
            return render_template(
                "devices.html",
                logged_in=True,
                devices=get_user_devices(session["user_id"]),
                error=msg
            )

        cursor.execute(
            "SELECT 1 FROM devices WHERE device_id = %s AND user_id IS NOT NULL",
            (deviceID,)
        )
        
        ownedByOther = cursor.fetchone()

        if ownedByOther:
            msg = "A user already owns this device."

            if isAJAX:
                return jsonify(success=False, error=msg), 409

            return render_template(
                "devices.html",
                logged_in=True,
                devices=get_user_devices(session["user_id"]),
                error=msg
            )
            
        cursor.execute("""
           SELECT 1 FROM devices WHERE device_id = %s 
        """, (deviceID,))
        
        if not cursor.fetchone():
            msg = "Device ID not found. Ensure your physical hardware monitor is powered on and connected to Wi-Fi first."
            if isAJAX: return jsonify(success=False, error=msg), 404
            return render_template("devices.html", logged_in=True, devices=get_user_devices(session["user_id"]), error=msg)
            
        else:
            cursor.execute("""
                UPDATE devices SET user_id = %s, nickname = %s, max_power = %s
                WHERE device_id = %s
            """, (session["user_id"], nickname, maxPowerInt, deviceID))

    if isAJAX:
        return jsonify(success=True, device={
            "device_id": deviceID,
            "nickname": nickname,
            "max_power": maxPower
        })

    return redirect("/devices")

@web_bp.route("/devices/<device_id>", methods=["DELETE"])
def delete_device(device_id):
    if "user_id" not in session:
        return jsonify(success=False, error="Unauthorized"), 401
 
    with get_cursor() as cursor:
        cursor.execute(
            "UPDATE devices SET user_id = NULL, nickname = 'Unclaimed Device', max_power = 0, overheat_temp = NULL, overheat_efficiency = NULL, dust_light = NULL, dust_efficiency = NULL, shade_light_drop = NULL, shade_efficiency = NULL, min_light = NULL "
            "WHERE device_id = %s AND user_id = %s",
            (device_id, session["user_id"])
        )
        deleted = cursor.rowcount
 
    if deleted:
        return jsonify(success=True)
    return jsonify(success=False, error="Device not found"), 404

@web_bp.route("/devices/<device_id>/renew", methods=["POST"])
def renew_device_baseline(device_id):
    if "user_id" not in session:
        return jsonify(success=False), 401

    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE devices
            SET renew_baseline = TRUE
            WHERE device_id = %s AND user_id = %s
        """, (device_id, session["user_id"]))

    return jsonify(success=True)

@web_bp.route("/security")
def security():
    if "user_id" not in session:
        return redirect('/')
    with get_cursor() as cursor:
        cursor.execute("SELECT email, username FROM users WHERE id = %s", (session.get("user_id"),))
        row = cursor.fetchone()
        user_email = row['email'] if row else None
        user_username = row['username'] if row else None
    return render_template("security.html", logged_in=True, user_email=user_email, user_username=user_username)

@web_bp.route('/robots.txt')
def robots_txt():
    return send_from_directory(os.getcwd(), 'robots.txt')

@web_bp.route('/sitemap.xml')
def sitemap():
    urls = [{'loc': 'https://photonostics.onrender.com', 'lastmod': datetime.now().date().isoformat()}, {'loc': 'https://photonostics.onrender.com/login', 'lastmod': datetime.now().date().isoformat()}, {'loc': 'https://photonostics.onrender.com/signup', 'lastmod': datetime.now().date().isoformat()}]
    return Response(render_template('sitemap.xml', urls=urls), mimetype='application/xml')

@web_bp.route("/health")
@limiter.exempt
def health():
    return "OK", 200

@web_bp.route('/sw.js')
def service_worker():
    response = send_from_directory(os.path.join(current_app.root_path, 'static'),'sw.js', mimetype='application/javascript')
    response.headers['Service-Worker-Allowed'] = '/'
    response.headers['Cache-Control'] = 'no-cache'
    return response