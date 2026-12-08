# FitTrack – Gym Management System

A Flask + SQLite gym management project with admin/member accounts, member and trainer management, membership plans, attendance, payments, and workout assignments.

## Run locally (Windows PowerShell)

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY="replace-this-with-a-long-random-value"
$env:ADMIN_EMAIL="admin@example.com"
$env:ADMIN_PASSWORD="ChooseAStrongPassword"
$env:DATABASE_PATH="data/fittrack.db"
python app.py
```

Open http://127.0.0.1:5000

## Docker

Copy `.env.example` to `.env`, replace all example secrets, then run:

```bash
docker compose up -d --build
```

Open http://localhost

## Default admin

The app seeds an admin account from `ADMIN_EMAIL` and `ADMIN_PASSWORD` environment variables on startup. Set strong values before running. Public registration creates member accounts only.

## Tests

```bash
pytest -q
```

## Production notes

Use a long random `SECRET_KEY`, a strong unique admin password, HTTPS in front of Nginx, regular database backups, and restrict SSH access in the AWS security group. This starter is intended for a course project and should receive a security review before use with real gym members or payment data.
