"""Web UI and JSON REST API routes for the IT Help Desk."""

import csv
import io
from functools import wraps

from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

bp = Blueprint("main", __name__)

CATEGORIES = ("Hardware", "Software", "Network", "Account Access", "Other")
PRIORITIES = ("Critical", "High", "Medium", "Low")
STATUSES = ("Open", "In Progress", "Resolved", "Closed")
ROLES = ("admin", "employee", "technician")


# ---------- Auth helpers ----------

@bp.before_app_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        g.user = get_db().execute(
            "SELECT id, username, role, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("main.login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("main.login"))
        if g.user["role"] != "admin":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Administrator access required."}), 403
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def can_view_ticket(ticket, user):
    if user["role"] == "admin":
        return True
    if user["role"] == "employee":
        return ticket["created_by"] == user["id"]
    if user["role"] == "technician":
        return ticket["assigned_to"] == user["id"]
    return False


def can_update_status(ticket, user):
    return user["role"] == "admin" or (
        user["role"] == "technician" and ticket["assigned_to"] == user["id"]
    )


def fetch_visible_tickets(user, search="", status="", priority=""):
    clauses = []
    params = []

    if user["role"] == "employee":
        clauses.append("t.created_by = ?")
        params.append(user["id"])
    elif user["role"] == "technician":
        clauses.append("t.assigned_to = ?")
        params.append(user["id"])

    if status in STATUSES:
        clauses.append("t.status = ?")
        params.append(status)

    if priority in PRIORITIES:
        clauses.append("t.priority = ?")
        params.append(priority)

    if search:
        like = f"%{search}%"
        clauses.append("(t.title LIKE ? OR t.description LIKE ? OR t.category LIKE ?)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT
            t.id, t.title, t.description, t.category, t.priority, t.status,
            t.created_by, t.assigned_to, t.created_at, t.updated_at,
            cu.username AS creator_name,
            au.username AS assignee_name
        FROM tickets t
        JOIN users cu ON cu.id = t.created_by
        LEFT JOIN users au ON au.id = t.assigned_to
        {where_sql}
        ORDER BY t.id DESC
    """
    return get_db().execute(query, params).fetchall()


def compute_stats(tickets):
    total = len(tickets)
    counts = {s: sum(1 for t in tickets if t["status"] == s) for s in STATUSES}
    priorities = {p: sum(1 for t in tickets if t["priority"] == p) for p in PRIORITIES}
    completed = counts["Resolved"] + counts["Closed"]
    completion_rate = round((completed / total) * 100) if total else 0
    return {
        "total": total,
        "by_status": counts,
        "by_priority": priorities,
        "completed": completed,
        "completion_rate": completion_rate,
    }


def ticket_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "category": row["category"],
        "priority": row["priority"],
        "status": row["status"],
        "created_by": row["created_by"],
        "creator_name": row["creator_name"],
        "assigned_to": row["assigned_to"],
        "assignee_name": row["assignee_name"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


# ---------- Auth pages ----------

@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.user is not None:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("main.dashboard"))

    return render_template("login.html")


@bp.route("/register", methods=("GET", "POST"))
def register():
    if g.user is not None:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or len(username) > 40:
            flash("Enter a username between 1 and 40 characters.", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
        else:
            conn = get_db()
            existing = conn.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if existing is not None:
                flash("That username is already taken.", "error")
            else:
                conn.execute(
                    "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                    (username, generate_password_hash(password), "employee"),
                )
                conn.commit()
                flash("Account created! You can now sign in.", "success")
                return redirect(url_for("main.login"))

    return render_template("register.html")


@bp.route("/logout", methods=("POST",))
def logout():
    session.clear()
    return redirect(url_for("main.login"))


# ---------- Web UI ----------

@bp.route("/")
@login_required
def dashboard():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    priority = request.args.get("priority", "").strip()

    all_visible = fetch_visible_tickets(g.user)
    filtered = fetch_visible_tickets(g.user, search=search, status=status, priority=priority)
    stats = compute_stats(all_visible)
    technicians = get_db().execute(
        "SELECT id, username FROM users WHERE role = 'technician' ORDER BY username"
    ).fetchall()

    return render_template(
        "dashboard.html",
        tickets=filtered,
        stats=stats,
        technicians=technicians,
        categories=CATEGORIES,
        priorities=PRIORITIES,
        statuses=STATUSES,
        filters={"q": search, "status": status, "priority": priority},
    )


@bp.route("/tickets/new", methods=("POST",))
@login_required
def create_ticket():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "")
    priority = request.form.get("priority", "")

    if not title or not description or category not in CATEGORIES or priority not in PRIORITIES:
        flash("Please complete all required ticket fields.", "error")
        return redirect(url_for("main.dashboard"))

    assigned_to = None
    if g.user["role"] == "admin":
        raw_assignee = request.form.get("assigned_to", "").strip()
        if raw_assignee.isdigit():
            tech = get_db().execute(
                "SELECT id FROM users WHERE id = ? AND role = 'technician'",
                (int(raw_assignee),),
            ).fetchone()
            if tech:
                assigned_to = tech["id"]

    conn = get_db()
    conn.execute(
        """
        INSERT INTO tickets (title, description, category, priority, created_by, assigned_to)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (title, description, category, priority, g.user["id"], assigned_to),
    )
    conn.commit()
    flash("Ticket created successfully.", "success")
    return redirect(url_for("main.dashboard"))


@bp.route("/tickets/<int:ticket_id>")
@login_required
def ticket_detail(ticket_id):
    conn = get_db()
    ticket = conn.execute(
        """
        SELECT
            t.id, t.title, t.description, t.category, t.priority, t.status,
            t.created_by, t.assigned_to, t.created_at, t.updated_at,
            cu.username AS creator_name,
            au.username AS assignee_name
        FROM tickets t
        JOIN users cu ON cu.id = t.created_by
        LEFT JOIN users au ON au.id = t.assigned_to
        WHERE t.id = ?
        """,
        (ticket_id,),
    ).fetchone()

    if ticket is None:
        abort(404)
    if not can_view_ticket(ticket, g.user):
        abort(403)

    comments = conn.execute(
        """
        SELECT c.id, c.body, c.created_at, u.username, u.role
        FROM comments c
        JOIN users u ON u.id = c.user_id
        WHERE c.ticket_id = ?
        ORDER BY c.id ASC
        """,
        (ticket_id,),
    ).fetchall()

    technicians = conn.execute(
        "SELECT id, username FROM users WHERE role = 'technician' ORDER BY username"
    ).fetchall()

    return render_template(
        "ticket_detail.html",
        ticket=ticket,
        comments=comments,
        technicians=technicians,
        statuses=STATUSES,
        can_update_status=can_update_status(ticket, g.user),
    )


@bp.route("/tickets/<int:ticket_id>/update", methods=("POST",))
@login_required
def update_ticket(ticket_id):
    conn = get_db()
    ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if ticket is None:
        abort(404)
    if not can_update_status(ticket, g.user):
        abort(403)

    new_status = request.form.get("status", ticket["status"])
    if new_status not in STATUSES:
        flash("Invalid ticket status.", "error")
        return redirect(url_for("main.ticket_detail", ticket_id=ticket_id))

    assigned_to = ticket["assigned_to"]
    if g.user["role"] == "admin" and "assigned_to" in request.form:
        raw_assignee = request.form.get("assigned_to", "").strip()
        if not raw_assignee:
            assigned_to = None
        elif raw_assignee.isdigit():
            tech = conn.execute(
                "SELECT id FROM users WHERE id = ? AND role = 'technician'",
                (int(raw_assignee),),
            ).fetchone()
            assigned_to = tech["id"] if tech else None

    conn.execute(
        """
        UPDATE tickets
        SET status = ?, assigned_to = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (new_status, assigned_to, ticket_id),
    )
    conn.commit()
    flash("Ticket updated.", "success")
    return redirect(url_for("main.ticket_detail", ticket_id=ticket_id))


@bp.route("/tickets/<int:ticket_id>/comment", methods=("POST",))
@login_required
def add_comment(ticket_id):
    conn = get_db()
    ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if ticket is None:
        abort(404)
    if not can_view_ticket(ticket, g.user):
        abort(403)

    body = request.form.get("body", "").strip()
    if not body:
        flash("Comment cannot be empty.", "error")
        return redirect(url_for("main.ticket_detail", ticket_id=ticket_id))

    conn.execute(
        "INSERT INTO comments (ticket_id, user_id, body) VALUES (?, ?, ?)",
        (ticket_id, g.user["id"], body),
    )
    conn.execute(
        "UPDATE tickets SET updated_at = datetime('now') WHERE id = ?", (ticket_id,)
    )
    conn.commit()
    flash("Comment posted.", "success")
    return redirect(url_for("main.ticket_detail", ticket_id=ticket_id))


@bp.route("/tickets/<int:ticket_id>/delete", methods=("POST",))
@admin_required
def delete_ticket(ticket_id):
    conn = get_db()
    conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
    conn.commit()
    flash("Ticket deleted.", "success")
    return redirect(url_for("main.dashboard"))


@bp.route("/tickets/export")
@login_required
def export_tickets_csv():
    tickets = fetch_visible_tickets(g.user)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["ID", "Title", "Description", "Category", "Priority", "Status", "Created By", "Assigned To", "Created At"]
    )
    for t in tickets:
        writer.writerow([
            t["id"], t["title"], t["description"], t["category"],
            t["priority"], t["status"], t["creator_name"],
            t["assignee_name"] or "Unassigned", t["created_at"],
        ])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=helpdesk-tickets.csv"},
    )


@bp.route("/users", methods=("GET", "POST"))
@admin_required
def manage_users():
    conn = get_db()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "employee")
        if not username or len(password) < 6 or role not in ROLES:
            flash("Provide a username, valid role, and password (6+ chars).", "error")
        else:
            existing = conn.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if existing:
                flash("Username already exists.", "error")
            else:
                conn.execute(
                    "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                    (username, generate_password_hash(password), role),
                )
                conn.commit()
                flash(f"Created {role} account '{username}'.", "success")

    users = conn.execute(
        "SELECT id, username, role, created_at FROM users ORDER BY id ASC"
    ).fetchall()
    return render_template("users.html", users=users, roles=ROLES)


# ---------- JSON REST API ----------

@bp.route("/api/health")
def api_health():
    return jsonify({"status": "ok"})


@bp.route("/api/stats")
@login_required
def api_stats():
    tickets = fetch_visible_tickets(g.user)
    return jsonify(compute_stats(tickets))


@bp.route("/api/tickets", methods=("GET", "POST"))
@login_required
def api_tickets():
    if request.method == "GET":
        tickets = fetch_visible_tickets(
            g.user,
            search=request.args.get("q", "").strip(),
            status=request.args.get("status", "").strip(),
            priority=request.args.get("priority", "").strip(),
        )
        return jsonify([ticket_to_dict(t) for t in tickets])

    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    description = str(data.get("description", "")).strip()
    category = str(data.get("category", "")).strip()
    priority = str(data.get("priority", "")).strip()

    if not title or not description:
        return jsonify({"error": "Title and description are required."}), 400
    if category not in CATEGORIES:
        return jsonify({"error": f"Category must be one of {list(CATEGORIES)}."}), 400
    if priority not in PRIORITIES:
        return jsonify({"error": f"Priority must be one of {list(PRIORITIES)}."}), 400

    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO tickets (title, description, category, priority, created_by)
        VALUES (?, ?, ?, ?, ?)
        """,
        (title, description, category, priority, g.user["id"]),
    )
    conn.commit()
    created = conn.execute(
        """
        SELECT t.*, cu.username AS creator_name, au.username AS assignee_name
        FROM tickets t
        JOIN users cu ON cu.id = t.created_by
        LEFT JOIN users au ON au.id = t.assigned_to
        WHERE t.id = ?
        """,
        (cursor.lastrowid,),
    ).fetchone()
    return jsonify(ticket_to_dict(created)), 201


@bp.route("/api/tickets/<int:ticket_id>", methods=("GET", "PATCH", "DELETE"))
@login_required
def api_ticket_item(ticket_id):
    conn = get_db()
    ticket = conn.execute(
        """
        SELECT t.*, cu.username AS creator_name, au.username AS assignee_name
        FROM tickets t
        JOIN users cu ON cu.id = t.created_by
        LEFT JOIN users au ON au.id = t.assigned_to
        WHERE t.id = ?
        """,
        (ticket_id,),
    ).fetchone()

    if ticket is None:
        return jsonify({"error": "Ticket not found."}), 404
    if not can_view_ticket(ticket, g.user):
        return jsonify({"error": "Forbidden."}), 403

    if request.method == "GET":
        return jsonify(ticket_to_dict(ticket))

    if request.method == "DELETE":
        if g.user["role"] != "admin":
            return jsonify({"error": "Administrator access required."}), 403
        conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
        conn.commit()
        return jsonify({"deleted": True, "id": ticket_id})

    # PATCH
    if not can_update_status(ticket, g.user):
        return jsonify({"error": "You cannot update this ticket."}), 403

    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", ticket["status"])).strip()
    if new_status not in STATUSES:
        return jsonify({"error": f"Status must be one of {list(STATUSES)}."}), 400

    assigned_to = ticket["assigned_to"]
    if g.user["role"] == "admin" and "assigned_to" in data:
        raw = data["assigned_to"]
        if raw is None:
            assigned_to = None
        else:
            tech = conn.execute(
                "SELECT id FROM users WHERE id = ? AND role = 'technician'",
                (raw,),
            ).fetchone()
            if tech is None:
                return jsonify({"error": "Invalid technician ID."}), 400
            assigned_to = tech["id"]

    conn.execute(
        """
        UPDATE tickets
        SET status = ?, assigned_to = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (new_status, assigned_to, ticket_id),
    )
    conn.commit()
    updated = conn.execute(
        """
        SELECT t.*, cu.username AS creator_name, au.username AS assignee_name
        FROM tickets t
        JOIN users cu ON cu.id = t.created_by
        LEFT JOIN users au ON au.id = t.assigned_to
        WHERE t.id = ?
        """,
        (ticket_id,),
    ).fetchone()
    return jsonify(ticket_to_dict(updated))
