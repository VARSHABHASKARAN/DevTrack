import sqlite3
from pathlib import Path

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "tasks.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

VALID_PRIORITIES = {"Low", "Medium", "High"}
VALID_STATUSES = {"Open", "In Progress", "Closed"}


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db_connection() as conn:
        with SCHEMA_PATH.open("r", encoding="utf-8") as schema_file:
            conn.executescript(schema_file.read())


@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/tasks")
def list_tasks():
    status = request.args.get("status")
    search = request.args.get("search", "").strip()

    query = "SELECT * FROM tasks"
    conditions = []
    values = []

    if status:
        if status not in VALID_STATUSES:
            return jsonify({"error": "Invalid status"}), 400
        conditions.append("status = ?")
        values.append(status)

    if search:
        conditions.append("(title LIKE ? OR description LIKE ?)")
        values.extend([f"%{search}%", f"%{search}%"])

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY id DESC"

    with get_db_connection() as conn:
        rows = conn.execute(query, values).fetchall()

    return jsonify([dict(row) for row in rows])


@app.post("/api/tasks")
def create_task():
    data = request.get_json(silent=True) or {}

    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    priority = data.get("priority", "Medium")

    if not title:
        return jsonify({"error": "Title is required"}), 400

    if priority not in VALID_PRIORITIES:
        return jsonify({"error": "Invalid priority"}), 400

    with get_db_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks (title, description, priority)
            VALUES (?, ?, ?)
            """,
            (title, description, priority),
        )
        task_id = cursor.lastrowid
        created = conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()

    return jsonify(dict(created)), 201


@app.patch("/api/tasks/<int:task_id>")
def update_task(task_id):
    data = request.get_json(silent=True) or {}

    # Only these columns can be updated through this endpoint.
    allowed_fields = {
        "title": "title",
        "description": "description",
        "priority": "priority",
        "status": "status",
    }

    fields = []
    values = []

    for request_field, database_field in allowed_fields.items():
        if request_field not in data:
            continue

        value = data[request_field]

        if request_field == "title":
            value = (value or "").strip()
            if not value:
                return jsonify({"error": "Title is required"}), 400

        elif request_field == "description":
            value = (value or "").strip()

        elif request_field == "priority" and value not in VALID_PRIORITIES:
            return jsonify({"error": "Invalid priority"}), 400

        elif request_field == "status" and value not in VALID_STATUSES:
            return jsonify({"error": "Invalid status"}), 400

        fields.append(f"{database_field} = ?")
        values.append(value)

    if not fields:
        return jsonify({"error": "No valid fields provided"}), 400

    values.append(task_id)

    with get_db_connection() as conn:
        result = conn.execute(
            f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?",
            values,
        )

        if result.rowcount == 0:
            return jsonify({"error": "Task not found"}), 404

        updated = conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()

    return jsonify(dict(updated))


@app.delete("/api/tasks/<int:task_id>")
def delete_task(task_id):
    with get_db_connection() as conn:
        result = conn.execute(
            "DELETE FROM tasks WHERE id = ?", (task_id,)
        )

        if result.rowcount == 0:
            return jsonify({"error": "Task not found"}), 404

    return jsonify({"deleted": True, "id": task_id})


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
