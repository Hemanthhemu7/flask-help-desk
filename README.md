# Flask IT Help Desk (Full-Stack + REST API)

A full-stack IT Help Desk ticket management system built with **Python Flask, SQLite, Jinja2, and REST APIs**. Features hashed password authentication, server-enforced role-based access control, parameterized SQL queries, CSV export, automated `pytest` tests, and GitHub Actions CI.

[![CI](https://github.com/Hemanthhemu7/flask-help-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/Hemanthhemu7/flask-help-desk/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render-46E3B7?style=for-the-badge&logo=render&logoColor=black)](https://flask-help-desk.onrender.com)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](#tech-stack)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=for-the-badge&logo=flask&logoColor=white)](#tech-stack)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](#tech-stack)

**Live Demo:** [https://flask-help-desk.onrender.com](https://flask-help-desk.onrender.com) *(free tier may take ~30s to wake on first visit)*

## Demo Accounts

| Role | Username | Password | Permissions |
| :--- | :--- | :--- | :--- |
| Administrator | `admin` | `admin123` | View/update/delete all tickets, assign technicians, manage users |
| Employee | `employee` | `employee123` | Register, create & view own tickets, add comments |
| Technician | `technician` | `tech123` | View & update status of assigned tickets, add comments |

## Key Features

- **Server-side Auth & Password Hashing** — `werkzeug.security` hashed passwords with `HttpOnly`, `SameSite=Lax` sessions
- **Role-Based Access Control (RBAC)** — Enforced on every web route and JSON API endpoint
- **SQLite Persistence** — Normalized schema (`users`, `tickets`, `comments`) with foreign keys and parameterized queries
- **Responsive Web Dashboard** — KPI stats, ticket creation, search/status/priority filters, detail view with comments, admin user management, and CSV export
- **JSON REST API** — Full CRUD + stats endpoints for programmatic access
- **Automated Testing & CI** — `pytest` suite running automatically on GitHub Actions

## REST API Endpoints

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Public | Health check |
| `GET` | `/api/stats` | Authenticated | Ticket counts by status/priority & completion rate |
| `GET` | `/api/tickets` | Authenticated | List visible tickets (supports `?q=`, `?status=`, `?priority=`) |
| `POST` | `/api/tickets` | Authenticated | Create a new ticket |
| `GET` | `/api/tickets/<id>` | Owner / Assignee / Admin | Fetch single ticket |
| `PATCH` | `/api/tickets/<id>` | Assignee / Admin | Update ticket status (and assignee for Admin) |
| `DELETE` | `/api/tickets/<id>` | Admin | Delete ticket |

## Tech Stack

- **Backend:** Python 3, Flask 3, Werkzeug
- **Database:** SQLite 3
- **Frontend:** Jinja2 templates, HTML5, CSS3
- **Testing & CI:** pytest, GitHub Actions

## Project Structure

```text
flask-help-desk/
├── app/
│   ├── __init__.py          # Application factory
│   ├── db.py                # SQLite schema & seed helpers
│   ├── routes.py            # Web UI & JSON REST API routes
│   ├── static/style.css     # Responsive UI styling
│   └── templates/           # Jinja2 HTML templates
├── tests/
│   └── test_app.py          # pytest test suite
├── .github/workflows/ci.yml # GitHub Actions CI
├── Procfile                 # Production WSGI start command
├── render.yaml              # Render Blueprint config
├── requirements.txt
├── run.py
├── LICENSE
└── README.md
```

## Run Locally

```bash
git clone https://github.com/Hemanthhemu7/flask-help-desk.git
cd flask-help-desk
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000` in your browser.

Run tests:

```bash
python -m pytest -v
```

## Deploy to Render (Free Tier)

This repository includes a `render.yaml` Blueprint and `Procfile` preconfigured for Gunicorn:

1. Sign in to [Render](https://render.com) with your GitHub account.
2. Click **New → Blueprint** (or **New → Web Service**).
3. Select the **`Hemanthhemu7/flask-help-desk`** repository.
4. Render automatically detects `render.yaml`, generates a secure `SECRET_KEY`, runs `pip install -r requirements.txt`, and starts the app with `gunicorn run:app --bind 0.0.0.0:$PORT`.

> **Note:** On Render's free tier, the local SQLite database resets whenever the service restarts or redeploys, so the seeded demo accounts remain available for recruiters to test anytime. Set `DATABASE_PATH` to a mounted disk path for persistent storage.

## Author

**Hemanth M** — Final-year BCA Student, University of Mysore

- GitHub: [github.com/Hemanthhemu7](https://github.com/Hemanthhemu7)
- Portfolio: [hemanthhemu7.github.io](https://hemanthhemu7.github.io)

## License

This project is licensed under the [MIT License](LICENSE).
