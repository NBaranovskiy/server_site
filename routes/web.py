from flask import Blueprint, render_template, request, session, redirect, url_for

web_bp = Blueprint("web", __name__)

USERS = {
    "admin": {"password": "123", "role": "admin"},
    "operator": {"password": "123", "role": "operator"}
}


@web_bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        user = USERS.get(username)

        if user and user["password"] == password:
            session['user'] = username
            session['role'] = user["role"]
            return redirect(url_for("web.index"))
        else:
            error = "Неверный логин или пароль"

    return render_template("login.html", error=error)


@web_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("web.login"))


@web_bp.route("/")
def index():
    return render_template("index.html")


@web_bp.route("/devices")
def devices_page():
    return render_template("devices.html")


@web_bp.route("/devices/<id>")
def edit_page(id):
    return render_template("device_edit.html")


@web_bp.route("/schedules")
def schedules_page():
    return render_template("schedules.html")


@web_bp.route("/report")
def report_page():
    return render_template("report.html")