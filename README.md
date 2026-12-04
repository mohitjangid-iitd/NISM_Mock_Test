# NISM Mock Test

> **A subscription-based mock test platform for NISM certification exam preparation, built with FastAPI.**

🔗 **Live:** [nismmocktest.online](https://nismmocktest.online)

---

## Table of Contents
- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [Admin Setup](#admin-setup)
- [API Endpoints](#api-endpoints)
- [Database Schema](#database-schema)
- [Deployment](#deployment)
- [Security Notes](#security-notes)
- [License](#license)

---

## Overview

**NISM Mock Test** is a real practice-exam platform for aspirants preparing for NISM (National Institute of Securities Markets) certification exams. Users sign in with Google, subscribe to unlock full-length mock tests, attempt timed tests with negative marking, and review detailed results with explanations.

The platform is built entirely with FastAPI and raw SQLite (no ORM), with server-rendered HTML pages for the user/admin-facing UI and JSON APIs for test-taking logic. The database is periodically backed up to Cloudflare R2 so the app can run safely on ephemeral hosting (Render's free tier) without losing data on restarts.

## Features

- **Google OAuth login** — one-click sign-in, no separate password for users
- **JWT + refresh token auth** — short-lived (15 min) access tokens with role-aware refresh tokens (1 day for users, 30 days for admins), stored server-side so they can be revoked
- **Role-based access control** — clean separation between `user` and `admin` permissions on every route
- **Subscription-gated tests** — only paid users can attempt tests; subscriptions auto-expire via a daily background job
- **Razorpay payment gateway** — seamless online checkout integration with payment signature verification and webhook handling for instant subscription activation
- **Negative marking engine** — +1 for correct, −0.25 for wrong, 0 for skipped, matching real NISM exam scoring
- **Answer-leak protection** — question answers/explanations are never sent to the client while a test is in progress, only after submission
- **Admin panel** — manage users, subscriptions, view payment orders, and manage the question bank (question CRUD, bulk add/update/delete, per-test question management)
- **Automatic DB backups** — dirty-flag based background task uploads the SQLite file to Cloudflare R2 every 10 minutes when data has changed, with atomic (write-then-rename) uploads to avoid corrupt backups; the DB is restored from R2 automatically on every startup
- **Keep-alive & health check** — `/ping` endpoint designed for UptimeRobot / cron-job.org keep-alive pings on Render's free tier
- **Rate limiting** — login endpoints are rate-limited to slow down brute-force attempts
- **Public & Legal pages** — built-in landing page, Terms & Conditions, Privacy Policy, and Search Console verification

## Tech Stack

| Layer | Technology |
|---|---|
| Backend framework | FastAPI |
| Database | SQLite (raw `sqlite3`, no ORM) |
| Auth | Google OAuth 2.0 + JWT (`python-jose`) + opaque DB-backed refresh tokens |
| Payment Gateway | Razorpay API & Webhooks (`razorpay`) |
| Password hashing (admin) | `bcrypt` |
| Object storage / backups | Cloudflare R2 (S3-compatible, via `boto3`) |
| Templates | Jinja2 |
| Frontend | Vanilla HTML/CSS/JS (hand-written, no framework) |
| Hosting | Render (free tier) |
| Uptime | UptimeRobot / cron-job.org |

## Project Structure

```
nismmocktest/
├── .env                        # Environment variables (not committed)
├── .gitignore
├── auth.py                     # Google OAuth, JWT/refresh token logic, RBAC, admin login
├── database.py                 # All SQLite CRUD operations (questions, users, tests, tokens, payments)
├── db_state.py                 # Thread-safe "dirty" flag tracking for backup triggers
├── distribute_tests.py         # Script to distribute/assign questions across tests
├── learning_log.md             # Personal build log — concepts learned & bugs caught
├── main.py                     # FastAPI app entrypoint, all routes, lifespan/startup logic
├── NISM_Mock.db                # SQLite database file (auto-created on first run)
├── payment.py                  # Razorpay payment order creation & signature/webhook verification
├── Public_HTML/                # Search Console & public static assets
│   └── google67ff8e4e4bb9c2ef.html
├── r2_storage.py                # Cloudflare R2 backup/restore logic
├── rate_limiter.py             # Rate limiting setup (e.g. login attempts)
├── README.md
├── requirements.txt
├── setup_admin.py               # CLI script to create/manage admin accounts
├── static/
│   ├── css/
│   │   ├── admin_panel.css
│   │   ├── auth.css
│   │   ├── dashboard.css
│   │   ├── index.css
│   │   └── test_panel.css
│   └── js/
│       ├── admin_login.js
│       ├── admin_panel.js
│       ├── dashboard.js
│       ├── test_attempt.js
│       └── test_result.js
└── templates/
    ├── admin_login.html
    ├── admin_panel.html
    ├── dashboard.html
    ├── index.html
    ├── login.html
    ├── privacy.html
    ├── terms.html
    ├── test_attempt.html
    ├── test_entry.html
    └── test_result.html
```

## Prerequisites

- Python 3.9+ (developed/tested with 3.11)
- A Google Cloud project with OAuth 2.0 credentials (Client ID & Secret)
- A Cloudflare R2 bucket + API token (for DB backups)
- A Razorpay account with Key ID & Secret (for payment gateway integration)
- `pip` and a virtual environment tool

## Installation

```bash
git clone <repo-url> nismmocktext
cd nismmocktext

# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate      # Windows PowerShell
# source .venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root:

```dotenv
# Google OAuth
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret

# JWT
SECRET_KEY=your-jwt-secret

# Environment flag — controls secure cookies & whether DB backups run
IS_PROD=false

# Cloudflare R2 (for DB backup/restore)
R2_ACCESS_KEY_ID=your-r2-access-key
R2_SECRET_ACCESS_KEY=your-r2-secret-key
R2_BUCKET_NAME=your-bucket-name
R2_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com

# Razorpay Payment Gateway
RZP_API_KEY=your-razorpay-key-id
RZP_API_SECRET=your-razorpay-key-secret
RZP_WEBHOOK_SECRET=your-razorpay-webhook-secret
SUBSCRIPTION_AMOUNT_PAISE=29900
```

> **Tip:** Generate a strong `SECRET_KEY` with:
> `python -c "import secrets; print(secrets.token_urlsafe(32))"`

> **Note:** `IS_PROD` is compared as a literal string (`"true"`), not cast with `bool()` — this avoids the classic Python gotcha where `bool("false")` evaluates to `True`. Set it to exactly `true` (lowercase) in production.

## Running the Application

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The API and UI will be available at `http://localhost:8000`. On startup, the app:
1. Restores the SQLite DB from R2 (if a backup exists)
2. Creates any missing tables
3. Starts background threads for daily subscription expiry and refresh-token cleanup
4. Starts the periodic R2 backup loop (only when `IS_PROD=true`)

## Admin Setup

Admin accounts are created via a standalone CLI script (kept separate from the main app so admin creation never happens over HTTP):

```bash
python setup_admin.py
```

You'll be prompted for a name, username, and password (input hidden via `getpass`). Usernames are stored and matched case-insensitively.

## API Endpoints

### Public & General
| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Landing page |
| `GET` | `/terms` | Terms & Conditions legal page |
| `GET` | `/privacy` | Privacy Policy legal page |
| `GET` | `/ping` | Health check endpoint |
| `GET` | `/google67ff8e4e4bb9c2ef.html` | Google Search Console verification |

### Auth
| Method | Path | Description |
|---|---|---|
| `GET` | `/auth/google` | Redirects to Google's OAuth consent screen |
| `GET` | `/auth/google/callback` | Handles the OAuth callback, creates/updates the user, sets auth cookies |
| `POST` | `/admin/login` | Admin username/password login (rate-limited) |
| `DELETE` | `/auth/logout` | Revokes the refresh token and clears auth cookies |
| `POST` | `/auth/refresh` | Issues a new access token from a valid refresh token |

### Payments
| Method | Path | Description |
|---|---|---|
| `POST` | `/create-order` | Create a Razorpay payment order for user subscription |
| `POST` | `/verify-payment` | Verify payment signature and activate subscription |
| `POST` | `/payment/webhook` | Webhook endpoint for Razorpay asynchronous payment events |

### Questions (Admin only)
| Method | Path | Description |
|---|---|---|
| `GET` | `/get_question` | Fetch a single question by ID |
| `GET` | `/get_questions` | Fetch multiple questions (filterable by range/chapter/test) |
| `POST` | `/add_question` | Add a single question |
| `POST` | `/add_questions` | Bulk add questions |
| `PATCH` | `/update_question` | Partially update a question |
| `PATCH` | `/update_questions` | Bulk update questions |
| `DELETE` | `/delete_question` | Delete a question |
| `DELETE` | `/delete_questions` | Bulk delete questions |
| `DELETE` | `/delete_a_question_from_test` | Remove a question from a specific test |
| `DELETE` | `/delete_questions_from_test` | Bulk remove questions from a specific test |
| `PATCH` | `/update_test_detail` | Update a question's test assignment |

### Tests & Attempts
| Method | Path | Description |
|---|---|---|
| `GET` | `/test/{test_no}` | Test entry/instructions page |
| `GET` | `/test/{test_no}/attempt` | Test-taking page |
| `GET` | `/test/{test_no}/result` | Result page |
| `GET` | `/test/{test_no}/questions` | Fetch test questions (answers stripped for users) |
| `POST` | `/test/{test_no}/submit` | Submit answers, score with negative marking |
| `GET` | `/test/{test_no}/result-data` | Fetch questions + the user's submitted answers |
| `DELETE` | `/clear_test_response` | Clear a user's attempt for a test (retake) |

### Dashboard & User
| Method | Path | Description |
|---|---|---|
| `GET` | `/dashboard` | User dashboard page |
| `GET` | `/get_dashboard_data` | User info + per-test attempt status/scores |
| `GET` | `/login` | Login page |
| `GET` | `/user/{user_id}` | Fetch a user's own details |

### Admin Panel
| Method | Path | Description |
|---|---|---|
| `GET` | `/admin/login` | Admin login page |
| `GET` | `/admin` | Admin dashboard page |
| `GET` | `/get_all_users` | List all users |
| `DELETE` | `/delete_user` | Delete a user and their refresh tokens |
| `PATCH` | `/update_is_paid_info` | Grant/revoke a user's subscription |
| `GET` | `/get_user_attempts` | List a user's attempted test numbers |
| `GET` | `/get_all_payment_orders` | List all Razorpay payment orders |

All protected routes enforce access via `require_role()`, which also transparently refreshes an expired access token using the refresh-token cookie when available.

## Database Schema

SQLite database (`NISM_Mock.db`), auto-created on first run:

- **`questions`** — question text, options A–D, correct answer, explanation, chapter, and test assignment (`test_no`, `question_no_in_test`)
- **`user`** — Google-linked profile (`google_id`, name, email, profile picture), subscription status and dates
- **`admin`** — admin credentials (bcrypt-hashed passwords)
- **`test_attempts`** — one row per user/test attempt: score and the user's submitted answers (JSON)
- **`refresh_token`** — active refresh tokens for both users and admins, with role and expiry
- **`payment_orders`** — Razorpay subscription payment transactions (`user_id`, `order_id`, `payment_id`, `amount`, `status`, `created_at`)

## Deployment

The app is deployed on **Render's free tier**:

- Set `IS_PROD=true` in the Render dashboard environment variables (this enables secure cookies and the periodic R2 backup loop)
- Since the free tier's filesystem is ephemeral and the instance spins down when idle, the SQLite DB is restored from Cloudflare R2 on every startup and backed up every 10 minutes while dirty
- **UptimeRobot** / **cron-job.org** pings the app periodically to reduce cold starts

## Security Notes

- Auth cookies are `httponly`, `samesite=lax`, and `secure` in production
- Refresh tokens are opaque (random tokens, not JWTs) and stored server-side so they can be individually revoked on logout
- Question answers and explanations are **never** included in the payload while a test is in progress — only released via the result endpoint after submission
- Admin login is rate-limited to mitigate brute-force attempts
- `HTTPException`s are always re-raised before the generic `except Exception` handler so intended error responses aren't silently swallowed

## License

**All rights reserved.**

This project and its source code are proprietary. No part of this repository may be copied, modified, distributed, or used in any form without explicit written permission from the author.
