import sqlite3
import time
from flask import Blueprint, jsonify, request
from db import get_conn
from config import DEVICE_TIMEOUT

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _now_ts() -> int:
    return int(time.time())


def _to_int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _to_float(value, default):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@api_bp.route("/devices")
def devices():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        SELECT id, name, period, work_by_schedule, user_work_scheme, operator_can_schedule
        FROM devices
        ORDER BY id
    """)
    devs = c.fetchall()

    c.execute("SELECT DISTINCT device_id FROM data ORDER BY device_id")
    data_ids = [r[0] for r in c.fetchall()]

    conn.close()

    result = []
    for d in devs:
        result.append({
            "id": d[0],
            "name": d[1] or f"Device {d[0]}",
            "period": d[2] or 5,
            "work_by_schedule": bool(d[3]) if d[3] is not None else True,
            "user_work_scheme": bool(d[4]) if d[4] is not None else False,
            "operator_can_schedule": bool(d[5]) if d[5] is not None else True,
        })

    for did in data_ids:
        if not any(x["id"] == did for x in result):
            result.append({
                "id": did,
                "name": f"Device {did}",
                "period": 5,
                "work_by_schedule": True,
                "user_work_scheme": False,
                "operator_can_schedule": True,
            })

    return jsonify(result)


@api_bp.route("/device", methods=["POST"])
def create_device():
    d = request.json or {}
    name = (d.get("name") or "").strip() or None
    period_raw = d.get("period", 5)
    try:
        period = int(period_raw)
    except (TypeError, ValueError):
        period = 5
    script_version = (d.get("script_version") or "").strip()
    sort_order = _to_int(d.get("sort_order", 0), 0)
    work_by_schedule = 1 if d.get("work_by_schedule", True) else 0
    user_work_scheme = 1 if d.get("user_work_scheme", False) else 0
    use_formula = 1 if d.get("use_formula", False) else 0
    operator_can_schedule = 1 if d.get("operator_can_schedule", True) else 0
    status_strategy = (d.get("status_strategy") or "max").strip() or "max"
    schedule_mode = (d.get("schedule_mode") or "always").strip() or "always"

    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        INSERT INTO devices
        (name, period, script_version, sort_order, work_by_schedule,
         user_work_scheme, use_formula, operator_can_schedule, status_strategy, schedule_mode)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (name, period, script_version, sort_order, work_by_schedule,
          user_work_scheme, use_formula, operator_can_schedule, status_strategy, schedule_mode))

    device_id = c.lastrowid
    conn.commit()
    conn.close()

    return jsonify({"ok": True, "id": device_id})


@api_bp.route("/device/<int:device_id>", methods=["GET", "PUT", "DELETE"])
def device(device_id: int):
    conn = get_conn()
    c = conn.cursor()

    if request.method == "GET":
        c.execute("""
            SELECT id, name, period, script_version, sort_order, work_by_schedule,
                   user_work_scheme, use_formula, operator_can_schedule, status_strategy, schedule_mode
            FROM devices
            WHERE id=?
        """, (device_id,))
        r = c.fetchone()

        if not r:
            c.execute("SELECT 1 FROM data WHERE device_id=? LIMIT 1", (device_id,))
            seen_in_data = c.fetchone() is not None
            conn.close()
            if seen_in_data:
                return jsonify({
                    "id": device_id,
                    "name": f"Device {device_id}",
                    "period": 5,
                    "script_version": "",
                    "sort_order": 0,
                    "work_by_schedule": True,
                    "user_work_scheme": False,
                    "use_formula": False,
                    "operator_can_schedule": True,
                    "status_strategy": "max",
                    "schedule_mode": "always"
                })
            return jsonify({"error": "not_found"}), 404

        conn.close()
        return jsonify({
            "id": r[0],
            "name": r[1],
            "period": r[2],
            "script_version": r[3] or "",
            "sort_order": r[4] or 0,
            "work_by_schedule": bool(r[5]),
            "user_work_scheme": bool(r[6]),
            "use_formula": bool(r[7]),
            "operator_can_schedule": bool(r[8]),
            "status_strategy": r[9] or "max",
            "schedule_mode": r[10] or "always"
        })

    if request.method == "PUT":
        d = request.json or {}
        name = (d.get("name") or "").strip() or None
        period_raw = d.get("period", 5)
        try:
            period = int(period_raw)
        except (TypeError, ValueError):
            period = 5
        script_version = (d.get("script_version") or "").strip()
        sort_order = _to_int(d.get("sort_order", 0), 0)
        work_by_schedule = 1 if d.get("work_by_schedule", True) else 0
        user_work_scheme = 1 if d.get("user_work_scheme", False) else 0
        use_formula = 1 if d.get("use_formula", False) else 0
        operator_can_schedule = 1 if d.get("operator_can_schedule", True) else 0
        status_strategy = (d.get("status_strategy") or "max").strip() or "max"
        schedule_mode = (d.get("schedule_mode") or "always").strip() or "always"

        c.execute("SELECT 1 FROM devices WHERE id=? LIMIT 1", (device_id,))
        exists = c.fetchone() is not None

        if exists:
            c.execute("""
                UPDATE devices
                SET name=?, period=?, script_version=?, sort_order=?, work_by_schedule=?,
                    user_work_scheme=?, use_formula=?, operator_can_schedule=?, status_strategy=?, schedule_mode=?
                WHERE id=?
            """, (name, period, script_version, sort_order, work_by_schedule,
                  user_work_scheme, use_formula, operator_can_schedule, status_strategy, schedule_mode, device_id))
        else:
            c.execute("""
                INSERT INTO devices
                (id, name, period, script_version, sort_order, work_by_schedule,
                 user_work_scheme, use_formula, operator_can_schedule, status_strategy, schedule_mode)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (device_id, name, period, script_version, sort_order, work_by_schedule,
                  user_work_scheme, use_formula, operator_can_schedule, status_strategy, schedule_mode))

    if request.method == "DELETE":
        c.execute("DELETE FROM work_schedules WHERE device_id=?", (device_id,))
        c.execute("DELETE FROM channels WHERE device_id=?", (device_id,))
        c.execute("DELETE FROM status_log WHERE device_id=?", (device_id,))
        c.execute("DELETE FROM data WHERE device_id=?", (device_id,))
        c.execute("DELETE FROM devices WHERE id=?", (device_id,))

    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@api_bp.route("/device/<int:device_id>/schedule", methods=["GET", "PUT"])
def device_schedule(device_id: int):
    conn = get_conn()
    c = conn.cursor()

    if request.method == "GET":
        c.execute("""
            SELECT id, day_of_week, date, start_time, end_time, is_active
            FROM work_schedules
            WHERE device_id = ?
            ORDER BY day_of_week NULLS LAST, date
        """, (device_id,))
        rows = c.fetchall()
        conn.close()
        return jsonify([
            {
                "id": r[0],
                "day_of_week": r[1],
                "date": r[2],
                "start_time": r[3],
                "end_time": r[4],
                "is_active": bool(r[5])
            }
            for r in rows
        ])

    if request.method == "PUT":
        schedules = request.json or []
        c.execute("DELETE FROM work_schedules WHERE device_id = ?", (device_id,))
        for sch in schedules:
            c.execute("""
                INSERT INTO work_schedules (device_id, day_of_week, date, start_time, end_time, is_active)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                device_id,
                sch.get("day_of_week"),
                sch.get("date"),
                sch.get("start_time", "09:00"),
                sch.get("end_time", "18:00"),
                1 if sch.get("is_active", True) else 0
            ))
        conn.commit()
        conn.close()
        return jsonify({"ok": True})


@api_bp.route("/channels/<int:device_id>")
def get_channels(device_id: int):
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        SELECT id, name, unit, color, measure, multiplier, target_value, height
        FROM channels
        WHERE device_id=?
        ORDER BY id
    """, (device_id,))
    rows = c.fetchall()
    conn.close()
    return jsonify([
        {
            "id": r[0],
            "name": r[1] or "",
            "unit": r[2] or "",
            "color": r[3] or "",
            "measure": r[4] or "",
            "multiplier": r[5] if r[5] is not None else 1,
            "target_value": r[6] if r[6] is not None else 0,
            "height": r[7] if r[7] is not None else 150,
        }
        for r in rows
    ])


@api_bp.route("/channel", methods=["POST"])
def create_channel():
    d = request.json or {}
    try:
        device_id = int(d.get("device_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "invalid_device_id"}), 400

    name = (d.get("name") or "").strip() or "sensor"
    unit = (d.get("unit") or "").strip()
    color = (d.get("color") or "").strip() or "blue"
    measure = (d.get("measure") or "").strip()
    multiplier = _to_float(d.get("multiplier", 1), 1)
    target_value = _to_float(d.get("target_value", 0), 0)
    height = _to_float(d.get("height", 150), 150)

    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        INSERT INTO channels (device_id, name, unit, color, measure, multiplier, target_value, height)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (device_id, name, unit, color, measure, multiplier, target_value, height))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@api_bp.route("/channel/<int:channel_id>", methods=["PUT", "DELETE"])
def channel(channel_id: int):
    conn = get_conn()
    c = conn.cursor()

    if request.method == "PUT":
        d = request.json or {}
        name = (d.get("name") or "").strip()
        unit = (d.get("unit") or "").strip()
        color = (d.get("color") or "").strip()
        measure = (d.get("measure") or "").strip()
        multiplier = _to_float(d.get("multiplier", 1), 1)
        target_value = _to_float(d.get("target_value", 0), 0)
        height = _to_float(d.get("height", 150), 150)

        c.execute("""
            UPDATE channels
            SET name=?, unit=?, color=?, measure=?, multiplier=?, target_value=?, height=?
            WHERE id=?
        """, (name, unit, color, measure, multiplier, target_value, height, channel_id))

    if request.method == "DELETE":
        c.execute("DELETE FROM channel_formulas WHERE channel_id=?", (channel_id,))
        c.execute("DELETE FROM channels WHERE id=?", (channel_id,))

    conn.commit()
    conn.close()
    return jsonify({"ok": True})


# ==============================================================
# ВОТ ИСПРАВЛЕННАЯ ФУНКЦИЯ ПОЛУЧЕНИЯ ДАННЫХ ДЛЯ ГРАФИКОВ
# ==============================================================
@api_bp.route("/data/<int:device_id>/<int:sec>")
def data_api(device_id: int, sec: int):
    conn = get_conn()
    c = conn.cursor()
    start = _now_ts() - sec

    # Оптимизация: группируем данные для длинных периодов (Неделя / Месяц)
    time_expr = "d.time"
    val_expr = "d.value"
    group_by = ""

    if sec > 604800:  # Больше недели (Месяц) - группируем по дням (86400 сек)
        time_expr = "(d.time / 86400) * 86400"
        val_expr = "AVG(d.value)"
        group_by = "GROUP BY d.channel_id, ch.name, ch.measure, ch.color, ch.multiplier, ch.target_value, ch.height, (d.time / 86400)"
    elif sec > 86400:  # Больше дня (Неделя) - группируем по часам (3600 сек)
        time_expr = "(d.time / 3600) * 3600"
        val_expr = "AVG(d.value)"
        group_by = "GROUP BY d.channel_id, ch.name, ch.measure, ch.color, ch.multiplier, ch.target_value, ch.height, (d.time / 3600)"

    try:
        query = f"""
            SELECT {time_expr} as t, {val_expr} as v, d.channel_id, ch.name,
                   COALESCE(ch.measure, ch.unit, ''),
                   COALESCE(ch.color, '#3e95cd'),
                   COALESCE(ch.multiplier, 1),
                   COALESCE(ch.target_value, 0),
                   COALESCE(ch.height, 0)
            FROM data d
            LEFT JOIN channels ch ON ch.id = d.channel_id
            WHERE d.device_id=? AND d.time>=?
            {group_by}
            ORDER BY t
        """
        c.execute(query, (device_id, start))
    except sqlite3.OperationalError:
        query_fallback = f"""
            SELECT {time_expr} as t, {val_expr} as v, NULL, NULL, '', '#3e95cd', 1, 0, 0
            FROM data d
            WHERE d.device_id=? AND d.time>=?
            {group_by.replace("ch.name, ch.measure, ch.color, ch.multiplier, ch.target_value, ch.height, ", "")}
            ORDER BY t
        """
        c.execute(query_fallback, (device_id, start))

    rows = c.fetchall()
    conn.close()

    payload = []
    for row in rows:
        t, raw_value, channel_id, channel_name, measure, color, multiplier, target_value, height = row
        try:
            detections = float(raw_value) if raw_value is not None else 0.0
        except (TypeError, ValueError):
            detections = 0.0

        if detections < 0:
            detections = 0.0

        adjusted = detections * (multiplier or 1)

        payload.append({
            "time": int(t),
            "value": raw_value,
            "adjusted_value": adjusted,
            "detections": detections,
            "channel_id": channel_id,
            "channel_name": channel_name or "Value",
            "unit": measure or "",
            "color": color or "#3e95cd",
            "multiplier": multiplier or 1,
            "target_value": target_value or 0,
            "height": height or 150,
        })
    return jsonify(payload)


@api_bp.route("/status/<int:device_id>")
def status(device_id: int):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT time FROM data WHERE device_id=? ORDER BY time DESC LIMIT 1", (device_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return jsonify({"status": "offline"})
    if time.time() - row[0] < DEVICE_TIMEOUT:
        return jsonify({"status": "online"})
    return jsonify({"status": "offline"})


@api_bp.route("/report/<int:device_id>/<int:sec>")
def report(device_id: int, sec: int):
    conn = get_conn()
    c = conn.cursor()
    now = _now_ts()
    start = now - sec
    c.execute("""
        SELECT status_id, SUM(COALESCE(end_time, ?) - start_time) AS dur
        FROM status_log
        WHERE device_id=? AND start_time>=?
        GROUP BY status_id
    """, (now, device_id, start))
    rows = c.fetchall()
    conn.close()
    return jsonify(rows)


@api_bp.route("/report_timeline/<int:device_id>/<int:sec>")
def report_timeline(device_id: int, sec: int):
    conn = get_conn()
    c = conn.cursor()
    now = _now_ts()
    start = now - sec

    # Получаем точную историю переключений статусов
    c.execute("""
        SELECT status_id, start_time, COALESCE(end_time, ?) as end_time
        FROM status_log
        WHERE device_id=? AND (end_time >= ? OR end_time IS NULL)
        ORDER BY start_time ASC
    """, (now, device_id, start))

    rows = c.fetchall()
    conn.close()

    result = []
    for r in rows:
        result.append({
            "status_id": r[0],
            "start_time": max(r[1], start),  # Обрезаем время, чтобы не вылезало за выбранный период
            "end_time": min(r[2], now)
        })

    return jsonify(result)


@api_bp.route("/report_channels/<int:device_id>/<int:sec>")
def report_channels(device_id: int, sec: int):
    conn = get_conn()
    c = conn.cursor()
    start = _now_ts() - sec

    # 1. Получаем список каналов, которые ПОЛЬЗОВАТЕЛЬ создал в настройках
    c.execute("""
        SELECT id, name, unit, multiplier, target_value
        FROM channels
        WHERE device_id=?
        ORDER BY id
    """, (device_id,))
    configured_channels = c.fetchall()

    # 2. Получаем сырые суммы из данных (группируем по индексу массива: 1, 2, 3...)
    c.execute("""
        SELECT channel_id, SUM(value)
        FROM data
        WHERE device_id=? AND time>=?
        GROUP BY channel_id
    """, (device_id, start))
    raw_data = c.fetchall()
    conn.close()

    # Превращаем сырые данные в удобный словарь, где ключ - это индекс (1, 2, 3...)
    # Если channel_id = NULL, считаем его как 1
    sums_map = {(r[0] or 1): (r[1] or 0) for r in raw_data}

    result = []

    # 3. ЖЕСТКАЯ ПРИВЯЗКА (Как в дашборде)
    for idx, ch in enumerate(configured_channels):
        data_index = idx + 1  # Индекс с платы: 1, 2, 3...

        name = ch[1] or f"Канал {data_index}"
        unit = ch[2] or ""
        multiplier = ch[3] if ch[3] is not None else 1
        target = ch[4] or 0

        # Берем сумму именно для этого индекса (если данных нет, будет 0)
        raw_sum = sums_map.get(data_index, 0)

        # Умножаем на множитель из настроек
        total_val = round(raw_sum * multiplier, 2)

        result.append({
            "channel_id": data_index,
            "name": name,
            "unit": unit,
            "total": total_val,
            "target": target
        })

    return jsonify(result)