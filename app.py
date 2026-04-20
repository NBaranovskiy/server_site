from flask import Flask, session, redirect, url_for, request
from db import init_db
from routes.web import web_bp
from routes.api import api_bp
from routes.data import data_bp


def create_app():
    app = Flask(
        __name__,
        static_folder="static",
        template_folder="templates",
    )

    app.secret_key = "super-secret-key-orange-pi"

    init_db()

    app.register_blueprint(web_bp)
    app.register_blueprint(api_bp, url_prefix="/api")  # ← api_bp тоже лучше с префиксом
    app.register_blueprint(data_bp, url_prefix="/api")  # ← ВОТ ЭТО ГЛАВНОЕ ИСПРАВЛЕНИЕ

    # ГЛОБАЛЬНАЯ ЗАЩИТА: Срабатывает перед каждым запросом ко всему сайту
    @app.before_request
    def check_auth():
        # Разрешаем доступ к статике (CSS/JS) и API для получения данных с платы
        if request.path.startswith('/static') or request.path.startswith('/api/data'):
            return

        # Разрешаем доступ к самой странице логина
        if request.endpoint == 'web.login':
            return

        # Если пользователь не залогинен, и пытается открыть сайт (дашборд, устройства и тд)
        if request.endpoint and request.endpoint.startswith('web.'):
            if 'user' not in session:
                return redirect(url_for('web.login'))

        # Если Оператор пытается зайти в настройки устройства или расписания
        if session.get('role') != 'admin':
            if request.path.startswith('/devices/') or request.path.startswith('/schedules'):
                return redirect(url_for('web.index'))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)