# Smart Spend — Personal Expense Tracker

> A modular, security-hardened personal expense management web application built with **Python**, **Flask**, **SQLAlchemy**, **PostgreSQL**, **Alembic**, **Flask-Login**, and **Flask-WTF**.

---

## 1. Project Overview, Business Problem & Solution

### Business Problem
Individuals and students often track daily income and spending in unstructured spreadsheets, leading to:
- Poor visibility into monthly cash flow and category-level expenditure.
- Inaccurate floating-point calculations in manual scripts or ad-hoc trackers.
- Missing ownership boundaries and unsafe spreadsheet exports (formula injection).

### Solution
**Smart Spend** provides a focused, single-responsibility personal finance system with:
- Exact `Decimal` (`NUMERIC(12, 2)`) monetary storage and calculation across all summaries, forms, and exports.
- Multi-user authentication and strict per-user record isolation.
- Interactive filtering, pagination, Matplotlib cash-flow/category visualizations, and sanitized CSV exports.

---

## 2. Core Features

1. **Authentication & Account Management**:
   - User registration, sign-in, POST-only sign-out, profile name updates, and password changes.
   - Salted password hashing via `werkzeug.security`.
   - Protected routes enforced by `Flask-Login`.
2. **Transactions CRUD & Search**:
   - Add, edit, and delete income and expense transactions (`Food`, `Transport`, `Rent`, `Salary`, `Entertainment`, `Health`, `Other`).
   - Search by note/category, filter by type/category, sort by date/category/amount, and server-side pagination.
3. **Financial Dashboard & Analytics Reports**:
   - Monthly and custom date-range KPIs: Total Income, Total Expenses, and Net Savings.
   - Server-rendered Matplotlib charts (`Agg` backend): category expense pie chart and 6-month income vs. expense bar chart.
   - Category share percentages and savings rate in `/reports/`.
4. **Sanitized CSV Export**:
   - User-scoped CSV download with two-decimal formatting and formula-injection sanitization (`=`, `+`, `-`, `@`, `\t`, `\r`).
5. **Idempotent Demo Data Seeder**:
   - `demo_seed.py` populates a local demo account (`demo@test.com`) with 40 deterministic transactions spanning 4 months while blocking production and remote databases.

---

## 3. Technology Stack

| Layer | Technology |
|---|---|
| **Backend** | Python, Flask 3.x (Application Factory + Blueprints) |
| **ORM & Precision** | SQLAlchemy 2.x, Flask-SQLAlchemy, `decimal.Decimal` (`NUMERIC(12, 2)`) |
| **Database & Driver** | PostgreSQL (Dev, Test, Production), `psycopg2-binary` |
| **Migrations** | Flask-Migrate & Alembic |
| **Auth & Security** | Flask-Login, Flask-WTF (CSRF), WTForms, Werkzeug Security |
| **Visualization** | Matplotlib (`Agg` backend) |
| **Frontend** | Jinja2, Bootstrap 5, Bootstrap Icons, Vanilla JS |
| **Testing & WSGI** | Pytest (isolated PostgreSQL test DB), Gunicorn |

---

## 4. Architecture & Folder Structure

The application follows a **modular monolithic** architecture using the **Flask Application Factory** pattern (`create_app` in `app/__init__.py`) and four focused Blueprints (`auth`, `dashboard`, `transactions`, `reports`).

```text
Expense Tracker/
├── app/
│   ├── __init__.py              # Application factory (create_app) & static/template wiring
│   ├── config.py                # PostgreSQL-only Development, Testing, and Production configs
│   ├── extensions.py            # Single db, migrate, login_manager, and csrf instances
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── forms.py             # Signup, Login, Profile, and Password forms
│   │   └── routes.py            # /auth/* routes
│   ├── dashboard/
│   │   ├── __init__.py
│   │   └── routes.py            # / overview & period filtering
│   ├── transactions/
│   │   ├── __init__.py
│   │   ├── forms.py             # Decimal-validated TransactionForm
│   │   └── routes.py            # /transactions/* CRUD & CSV export
│   ├── reports/
│   │   ├── __init__.py
│   │   └── routes.py            # /reports/* monthly breakdown
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py              # User model
│   │   └── transaction.py       # Transaction model with CHECK & FK constraints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── charts.py            # Matplotlib base64 chart helpers
│   │   ├── errors.py            # Custom 400/403/404/500 handlers
│   │   └── security.py          # Safe redirect & CSV formula sanitization
│   ├── templates/               # Jinja2 templates
│   └── static/                  # Canonical CSS, JS, and vendor assets
├── migrations/                  # Alembic migration history & env.py
├── tests/                       # 15 Pytest tests using isolated PostgreSQL test DB
├── run.py                       # Single application entry point & shell context
├── demo_seed.py                 # Idempotent local demo data seeder
├── requirements.txt             # Pinned Python dependencies
├── render.yaml                  # Render Blueprint (PostgreSQL + Gunicorn)
├── pytest.ini                   # Pytest configuration
├── .env.example                 # Environment variable template (placeholders only)
└── .gitignore                   # Excludes .env, caches, and virtual environments
```

### Request Lifecycle
1. An HTTP request enters WSGI (`run:app` via Gunicorn or `python run.py`).
2. Flask routes it to the matching Blueprint (`auth`, `dashboard`, `transactions`, or `reports`).
3. `Flask-WTF` validates CSRF tokens on state-changing `POST` requests; `Flask-Login` enforces `@login_required` where needed.
4. Route handlers validate inputs (`WTForms`), query PostgreSQL through SQLAlchemy scoped by `current_user.id`, perform `Decimal` calculations, and render Jinja2 templates (or generate PNG/CSV responses).

---

## 5. PostgreSQL Database Schema

The database contains `users`, `transactions`, and `alembic_version`:

- **`users`**:
  - `id` (`INTEGER`, Primary Key)
  - `name` (`VARCHAR(100)`, `NOT NULL`)
  - `email` (`VARCHAR(120)`, `UNIQUE`, `NOT NULL`, indexed via `ix_users_email`)
  - `password_hash` (`VARCHAR(255)`, `NOT NULL`)
  - `created_at`, `updated_at` (`TIMESTAMP`, `NOT NULL`)
- **`transactions`**:
  - `id` (`INTEGER`, Primary Key)
  - `user_id` (`INTEGER`, `NOT NULL`, indexed via `ix_transactions_user_id`, Foreign Key `fk_transactions_user_id_users` -> `users.id` `ON DELETE CASCADE`)
  - `date` (`VARCHAR(10)`, `NOT NULL`, indexed via `ix_transactions_date`, `YYYY-MM-DD`)
  - `type` (`VARCHAR(10)`, `NOT NULL`, `CHECK (type IN ('income', 'expense'))` — `check_valid_type`)
  - `category` (`VARCHAR(50)`, `NOT NULL`)
  - `amount` (`NUMERIC(12, 2)`, `NOT NULL`, `CHECK (amount > 0)` — `check_positive_amount`)
  - `note` (`VARCHAR(255)`, nullable)
  - `created_at`, `updated_at` (`TIMESTAMP`, `NOT NULL`)

**Relationship:** One-to-many (`User` → `Transaction`) with mandatory ownership (`user_id NOT NULL`) and `ON DELETE CASCADE` so deleting a user automatically removes their transactions.

---

## 6. Local Setup, Migrations & Running (Windows PowerShell)

### Prerequisites
- Python 3.12+
- Local PostgreSQL server running on `localhost:5432` with two databases created: `expense_tracker` and `expense_tracker_test`.

### Installation & Configuration
1. **Activate the virtual environment**:
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configure environment variables**:
   Copy `.env.example` to `.env` and fill in your PostgreSQL credentials and a secure `SECRET_KEY`:
   ```powershell
   Copy-Item .env.example .env
   ```
   Required `.env` keys:
   - `FLASK_CONFIG=development`
   - `FLASK_APP=run.py`
   - `SECRET_KEY=<random-hex-secret>`
   - `DATABASE_URL=postgresql+psycopg2://<username>:<password>@localhost:5432/expense_tracker`
   - `TEST_DATABASE_URL=postgresql+psycopg2://<username>:<password>@localhost:5432/expense_tracker_test`
4. **Apply Alembic database migrations**:
   ```powershell
   python -m flask --app run.py db upgrade
   ```
5. **(Optional) Seed local demo data**:
   ```powershell
   python demo_seed.py
   ```
6. **Start the application**:
   ```powershell
   python run.py
   ```

---

## 7. Automated Testing

The Pytest suite requires an isolated local PostgreSQL test database via `TEST_DATABASE_URL` and fails safely if `TEST_DATABASE_URL` is missing, non-local, or matches `DATABASE_URL`:

```powershell
python -m pytest -v
```

All **15** tests cover factory/blueprint/static wiring, demo seeding, production config validation, authentication, user isolation (`403`/`404`/`405`), CSRF enforcement, `Decimal` precision, dashboard/reports/charts, CRUD, CSV export security, search/sort/pagination, and PostgreSQL constraints.

---

## 8. Render Deployment

[`render.yaml`](./render.yaml) configures:
- **Build Command:** `pip install -r requirements.txt && flask --app run.py db upgrade`
- **Start Command:** `gunicorn --bind 0.0.0.0:$PORT run:app`
- **Environment:** `FLASK_CONFIG=production`, `SESSION_COOKIE_SECURE=true`, auto-generated `SECRET_KEY`, and managed PostgreSQL `DATABASE_URL` (normalized automatically from `postgres://` or `postgresql://` to `postgresql+psycopg2://`).

---

## 9. Security & Known Limitations

### Security Protections
- Salted password hashes (`werkzeug.security`), `HttpOnly` & `SameSite=Lax` cookies (`Secure=True` in production), and fail-fast production `SECRET_KEY` / `DATABASE_URL` checks.
- Global `Flask-WTF` CSRF protection, `POST`-only logout and transaction deletion, `403` ownership enforcement on edit/delete, safe redirect validation (`is_safe_url`), and CSV formula injection escaping.
- Database-level `NOT NULL`, `FOREIGN KEY ... ON DELETE CASCADE`, `UNIQUE` email, and `CHECK` constraints (`amount > 0`, `type IN ('income', 'expense')`).

### Known Limitations
- **Login rate limiting is intentionally excluded** in the current project scope.
- **Historical migration downgrade caveat:** The initial migration (`b50bf3fe8abc`) contains an autogenerated `drop_constraint(None, ...)` in its `downgrade()`, so only migrations `39f880e43c78` and `a3b8a7b3f537` support clean `downgrade()`/`upgrade()` cycles.
