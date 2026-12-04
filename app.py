
import os
import hmac
from io import BytesIO
from functools import wraps

import psycopg2
from flask import (
    Flask, request, session, redirect,
    url_for, render_template_string,
    jsonify, send_file
)

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]
UPLOAD_TOKEN = os.environ["UPLOAD_TOKEN"]

def connect_db():
    return psycopg2.connect(
        DATABASE_URL,
        sslmode="require",
        connect_timeout=10
    )

def init_db(conn):
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id SERIAL PRIMARY KEY,
                filename TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/")
def home():
    return "Message server is online!"

@app.route("/upload", methods=["POST"])
def upload():
    if not hmac.compare_digest(
        request.form.get("upload_token", ""),
        UPLOAD_TOKEN
    ):
        return jsonify({"error": "Unauthorized"}), 403

    if request.form.get("consent") != "yes":
        return jsonify({"error": "Consent required"}), 400

    file = request.files.get("file")

    if not file or file.filename != "cockies.txt":
        return jsonify({"error": "Invalid file"}), 400

    raw = file.read(100001)

    if len(raw) > 100000:
        return jsonify({"error": "File too large"}), 413

    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        return jsonify({"error": "Invalid text encoding"}), 400

    with connect_db() as conn:
        init_db(conn)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO messages (filename, content) VALUES (%s, %s) RETURNING id",
                (file.filename, content)
            )
            message_id = cur.fetchone()[0]

    return jsonify({
        "status": "success",
        "message_id": message_id
    })

@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        password = request.form.get("password", "")

        if hmac.compare_digest(password, ADMIN_PASSWORD):
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin"))

        error = "Incorrect password"

    return render_template_string("""
        <h2>Admin Login</h2>
        <form method="post">
            <input type="password" name="password"
                   placeholder="Admin password" required>
            <button type="submit">Login</button>
        </form>
        <p>{{ error }}</p>
    """, error=error)

@app.route("/admin")
@admin_required
def admin():
    with connect_db() as conn:
        init_db(conn)
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, filename, content, created_at
                FROM messages ORDER BY id DESC
            """)
            messages = cur.fetchall()

    return render_template_string("""
        <h2>Message Dashboard</h2>
        <p>Total messages: {{ messages|length }}</p>
        <a href="/logout">Logout</a>
        <hr>

        {% for m in messages %}
        <section style="border:1px solid #aaa;padding:12px;margin:12px 0">
            <h3>{{ m[1] }} - #{{ m[0] }}</h3>
            <small>{{ m[3] }}</small>
            <pre style="white-space:pre-wrap">{{ m[2] }}</pre>
            <a href="/download/{{ m[0] }}">Download TXT</a>
        </section>
        {% else %}
        <p>No messages received yet.</p>
        {% endfor %}
    """, messages=messages)

@app.route("/download/<int:message_id>")
@admin_required
def download(message_id):
    with connect_db() as conn:
        init_db(conn)
        with conn.cursor() as cur:
            cur.execute(
                "SELECT content FROM messages WHERE id = %s",
                (message_id,)
            )
            result = cur.fetchone()

    if not result:
        return "File not found", 404

    data = BytesIO(result[0].encode("utf-8"))

    return send_file(
        data,
        as_attachment=True,
        download_name=f"message_{message_id}.txt",
        mimetype="text/plain"
    )

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))
