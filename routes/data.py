from flask import Blueprint, request, jsonify
from db import get_conn

data_bp = Blueprint("data", __name__)


def detect_status(value):
    return 1 if value > 0 else 2


def update_status(device_id, value, t, c):
    status_id = detect_status(value)

    c.execute("SELECT status_id FROM status_log WHERE device_id=? AND end_time IS NULL", (device_id,))
    row = c.fetchone()

    if row and row[0] == status_id:
        return

    c.execute("UPDATE status_log SET end_time=? WHERE device_id=? AND end_time IS NULL", (t, device_id))
    c.execute("INSERT INTO status_log (device_id, status_id, start_time) VALUES (?, ?, ?)", (device_id, status_id, t))


@data_bp.route("/data", methods=["POST"])
def receive_data():
    data = request.json
    items = data if isinstance(data, list) else [data]

    conn = get_conn()
    c = conn.cursor()

    for item in items:
        if not item:
            continue

        device_id = item.get("device_id")
        t = item.get("time")

        if device_id is None or t is None:
            continue

        # Формат: {"channel": [10, 20, 30]}
        channel_values = item.get("channel")

        if channel_values is not None and isinstance(channel_values, list):
            for channel_index, value in enumerate(channel_values, start=1):
                if value is not None:
                    c.execute(
                        "INSERT INTO data (device_id, channel_id, value, time) VALUES (?, ?, ?, ?)",
                        (device_id, channel_index, value, t)
                    )
                    try:
                        update_status(int(device_id), float(value), int(t), c)
                    except Exception:
                        pass

        # Формат: {"channels": [10, 20, 30]}
        elif channel_values is not None and isinstance(channel_values, dict):
            for ch_id, val in channel_values.items():
                if val is not None:
                    try:
                        ch_id_int = int(ch_id)
                    except (ValueError, TypeError):
                        continue
                    c.execute(
                        "INSERT INTO data (device_id, channel_id, value, time) VALUES (?, ?, ?, ?)",
                        (device_id, ch_id_int, val, t)
                    )
                    try:
                        update_status(int(device_id), float(val), int(t), c)
                    except Exception:
                        pass

        # Формат: {"value": 100}
        elif "value" in item:
            raw_value = item.get("value")
            if isinstance(raw_value, list):
                for idx, val in enumerate(raw_value):
                    if val is not None:
                        c.execute(
                            "INSERT INTO data (device_id, channel_id, value, time) VALUES (?, ?, ?, ?)",
                            (device_id, idx + 1, val, t)
                        )
                        try:
                            update_status(int(device_id), float(val), int(t), c)
                        except Exception:
                            pass
            else:
                channel_id = item.get("channel_id")
                val = raw_value
                if channel_id is None:
                    c.execute("INSERT INTO data (device_id, value, time) VALUES (?, ?, ?)", (device_id, val, t))
                else:
                    c.execute(
                        "INSERT INTO data (device_id, channel_id, value, time) VALUES (?, ?, ?, ?)",
                        (device_id, channel_id, val, t)
                    )
                try:
                    update_status(int(device_id), float(val), int(t), c)
                except Exception:
                    pass

    conn.commit()
    conn.close()
    return jsonify({"ok": True})