# NISM Mock Text

> **A lightweight FastAPI based authentication service with Google OAuth and admin management**

## Table of Contents
- [Overview](#overview)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [Admin Setup](#admin-setup)
- [API Endpoints](#api-endpoints)
- [Database](#database)
- [Contributing](#contributing)
- [License](#license)

## Overview
`nismmocktext` is a simple FastAPI project that provides:
- Google OAuth2 authentication
- JWT based access tokens and refresh tokens stored in the database
- Admin user creation via a CLI helper script

The code lives in the **desktop folder** `c:/Users/MOHIT/Desktop/nismmocktext`.

## Features
- Secure Google OAuth flow (`/auth/google` and `/auth/google/callback`)
- Automatic user creation on first login
- Short‑lived access tokens (15 min) and longer‑lived refresh tokens (1 day)
- Logout and token revocation
- Refresh endpoint (`/auth/refresh`) to obtain a fresh access token
- Admin management script (`setup_admin.py`) that seeds an admin user

## Prerequisites
- Python 3.9+ (the project was tested with 3.11)
- A virtual environment (recommended) – the repo already contains `.venv`
- Google OAuth credentials (client ID & secret)
- PostgreSQL or SQLite (the current code uses a simple SQLite DB via `database.py`)

## Installation
```bash
# Clone the repository (if you haven't already)
git clone <repo‑url> "c:/Users/MOHIT/Desktop/nismmocktext"
cd "c:/Users/MOHIT/Desktop/nismmocktext"

# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate   # on Windows PowerShell

# Install dependencies
pip install -r requirements.txt
```

## Configuration
Create a `.env` file in the project root and add the following variables:
```dotenv
GOOGLE_CLIENT_ID=your‑google‑client‑id
GOOGLE_CLIENT_SECRET=your‑google‑client‑secret
SECRET_KEY=your‑jwt‑secret
DOMAIN_BASE=http://localhost:8000   # Adjust if running elsewhere
```
> **Tip:** Use a strong random string for `SECRET_KEY` (e.g., `python -c "import secrets; print(secrets.token_urlsafe(32))"`).

## Running the Application
```bash
# Make sure the virtual environment is active
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
The API will be available at `http://localhost:8000`.

## Admin Setup
A helper script `setup_admin.py` creates an admin user in the database.
```powershell
& c:/Users/MOHIT/Desktop/nismmocktext/.venv/Scripts/python.exe c:/Users/MOHIT/Desktop/nismmocktext/setup_admin.py
```
Follow the prompts to set the admin name, username, and password. The output you posted shows a successful creation of admin `og_vishwakarma`.

## API Endpoints
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/auth/google` | Redirects to Google for OAuth consent |
| `GET` | `/auth/google/callback` | Handles Google callback, creates JWT & refresh token |
| `GET` | `/auth/logout` | Revokes the refresh token and clears cookies |
| `POST` | `/auth/refresh` | Returns a new access token when a valid refresh token cookie is present |

Additional routes are defined in other modules (e.g., `main.py`). See the source code for details.

## Database
The project uses a tiny SQLite file (`app.db`) created automatically by `database.py`. The schema includes:
- `users` – stores Google‑linked user information
- `refresh_tokens` – stores refresh token values, expiration, and user linkage

If you wish to switch to PostgreSQL, update the connection string in `database.py` accordingly.

## Contributing
1. Fork the repository.
2. Create a feature branch (`git checkout -b feature/awesome‑feature`).
3. Install the development dependencies (`pip install -r requirements.txt`).
4. Add tests and ensure they pass (`pytest`).
5. Open a Pull Request.

Please adhere to the existing code style and write clear commit messages.

## License
This project is licensed under the MIT License. See the `LICENSE` file for details.
