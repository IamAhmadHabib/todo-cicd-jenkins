"""Flask Todo web application backed by a PostgreSQL database server."""
import os
import time

import psycopg2
from flask import Flask, jsonify, redirect, render_template, request, url_for

app = Flask(__name__)

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "5432")),
    "dbname": os.environ.get("DB_NAME", "tododb"),
    "user": os.environ.get("DB_USER", "todo"),
    "password": os.environ.get("DB_PASSWORD", "todo"),
}


def get_connection():
    """Open a new connection to the PostgreSQL server."""
    return psycopg2.connect(**DB_CONFIG)


def init_db(retries=30, delay=2):
    """Create the tasks table, retrying until the database is reachable."""
    for attempt in range(1, retries + 1):
        try:
            with get_connection() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        id SERIAL PRIMARY KEY,
                        title VARCHAR(200) NOT NULL,
                        done BOOLEAN NOT NULL DEFAULT FALSE,
                        created_at TIMESTAMP NOT NULL DEFAULT NOW()
                    )
                    """
                )
            app.logger.info("Database ready after %d attempt(s)", attempt)
            return
        except psycopg2.OperationalError as exc:
            app.logger.warning("Database not ready (%s), retrying...", exc)
            time.sleep(delay)
    raise RuntimeError("Could not connect to the database server")


@app.route("/")
def index():
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, title, done FROM tasks ORDER BY id")
        rows = cur.fetchall()
    tasks = [{"id": r[0], "title": r[1], "done": r[2]} for r in rows]
    return render_template("index.html", tasks=tasks)


@app.route("/add", methods=["POST"])
def add_task():
    title = request.form.get("title", "").strip()
    if title:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO tasks (title) VALUES (%s)", (title,))
    return redirect(url_for("index"))


@app.route("/toggle/<int:task_id>", methods=["POST"])
def toggle_task(task_id):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE tasks SET done = NOT done WHERE id = %s", (task_id,))
    return redirect(url_for("index"))


@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
    return redirect(url_for("index"))


@app.route("/health")
def health():
    """Report application and database status."""
    try:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT version()")
            version = cur.fetchone()[0]
        return jsonify(status="ok", database="connected", db_version=version)
    except psycopg2.Error as exc:
        return jsonify(status="error", database=str(exc)), 503


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
