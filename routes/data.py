import time
from flask import Blueprint, request, jsonify

from server.db import get_conn

data_bp = Blueprint("data", __name__)


def update_status_logic(device_id, measurements, t, cursor):
    """Универсальная логика статуса: если хоть в одном канале > 0, то 'Работа' (1)"""
    has_activity = False
    for m in measurements:
        try:
            if float(m.get("val", 0)) > 0:
                has_activity = True
                break
        except:
            continue

    new_status = 1 if has_activity else 2
    cursor.execute("SELECT status_id FROM status_log WHERE device_id=? AND end_time IS NULL", (device_id,))
    row = cursor.fetchone()
    if row:
        if row[0] == new_status: return
        cursor.execute("UPDATE status_log SET end_time=? WHERE device_id=? AND end_time IS NULL", (t, device_id))
    cursor.execute("INSERT INTO status_log (device_id, status_id, start_time) VALUES (?, ?, ?)",
                   (device_id, new_status, t))


@data_bp.route("/data", methods=["POST"])
def receive_data():
    payload = request.json
    if not payload:
        return jsonify({"ok": False, "error": "no_payload"}), 400

    items = payload if isinstance(payload, list) else [payload]
    conn = get_conn()
    c = conn.cursor()

    try:
        for item in items:
            device_id = item.get("device_id")
            if device_id is None: continue


            ts = int(time.time())
            measurements = []  # Сюда будем собирать данные в едином формате [{'ch': 1, 'val': 10}, ...]

            # --- 1. НОВЫЙ ФОРМАТ: {"data": [{"ch": 1, "val": 10}, ...]} ---
            if "data" in item and isinstance(item["data"], list):
                measurements = item["data"]

            # --- 2. СТАРЫЙ ФОРМАТ: {"value": [10, 20]} или {"channel": [10, 20]} ---
            elif "value" in item or "channel" in item:
                raw_vals = item.get("value") or item.get("channel")
                if isinstance(raw_vals, list):
                    measurements = [{"ch": idx + 1, "val": v} for idx, v in enumerate(raw_vals) if v is not None]
                else:
                    measurements = [{"ch": 1, "val": raw_vals}]

            # --- 3. СТАРЫЙ ФОРМАТ: {"channels": {"1": 10, "2": 20}} ---
            elif "channels" in item and isinstance(item["channels"], dict):
                for ch_id, val in item["channels"].items():
                    try:
                        measurements.append({"ch": int(ch_id), "val": val})
                    except:
                        continue

            # --- СОХРАНЕНИЕ В БАЗУ ---
            for m in measurements:
                ch_id = m.get("ch")
                val = m.get("val")
                if ch_id is not None and val is not None:
                    c.execute(
                        "INSERT INTO data (device_id, channel_id, value, time) VALUES (?, ?, ?, ?)",
                        (device_id, ch_id, val, ts)
                    )

            # Обновление статуса (Работа/Простой)
            if measurements:
                update_status_logic(device_id, measurements, ts, c)

            # Сохранение метаданных (только для нового формата)
            meta = item.get("metadata")
            if meta:
                c.execute("""
                    INSERT INTO system_logs (device_id, uptime, cpu_temp, v_ram, version, time)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (device_id, meta.get("uptime"), meta.get("cpu_temp"),
                      meta.get("v_ram"), meta.get("version"), ts))

        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"DATA ERROR: {e}")
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        conn.close()

    return jsonify({"ok": True, "server_time": int(time.time())})