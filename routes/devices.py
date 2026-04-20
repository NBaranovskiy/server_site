from flask import Blueprint, request, jsonify
from server.db import get_conn

devices_bp = Blueprint("devices", __name__, url_prefix="/api/devices")


@devices_bp.route("/", methods=["GET"])
def get_devices():
    conn = get_conn()
    c = conn.cursor()

    c.execute("SELECT id, name FROM devices")
    rows = c.fetchall()

    conn.close()
    return jsonify([{"id": r[0], "name": r[1]} for r in rows])


@devices_bp.route("/", methods=["POST"])
def create_device():
    data = request.json

    conn = get_conn()
    c = conn.cursor()

    c.execute(
        "INSERT INTO devices (name, period) VALUES (?, ?)",
        (data["name"], data["period"])
    )

    conn.commit()
    conn.close()

    return jsonify({"status": "ok"})