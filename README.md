# Habit Tracker API

A REST API for tracking habits, built with FastAPI, PostgreSQL, and Redis. Supports email-verified sign-up, JWT auth with refresh tokens, habit and category management, and aggregated statistics with Redis caching.

## Tech Stack

- **FastAPI** - web framework
- **PostgreSQL** - primary database
- **Redis** - refresh token store, verification codes, stats cache, rate limit storage
- **SQLAlchemy** - ORM
- **Alembic** - database migrations
- **pytest** - tests (with `testcontainers` for Postgres and `fakeredis` for Redis)
- **Docker / Docker Compose** - local environment

## Features

- **Auth** - email verification via 6-digit code, sign-up, login, refresh tokens, logout
- **Profile** - update name/timezone, change password, forgot/reset password, change email (with code + password confirmation)
- **Habits** - CRUD, archive/restore, complete/uncomplete, streak calculation, best/worst weekdays
- **Categories** - CRUD, list habits per category
- **Statistics** - overview, weekdays, heatmap, by-category (cached in Redis, 2 min TTL)
- **Rate limiting** - per-IP and per-user via `slowapi`

## Getting Started

### Prerequisites

- Python 3.12+
- PostgreSQL 15+
- Redis 7+
- Docker (optional, for containerized setup and tests)

### Installation

1. Clone the repo:

   ```bash
   git clone https://github.com/ferpevnt/Habit-Tracker-Web-App.git
   cd Habit-Tracker-Web-App
   ```

2. Create `.env` from the example and fill in the values:

   ```bash
   cp .env.example .env
   ```

3. Run with Docker:

   ```bash
   docker-compose up -d
   ```

   Or locally:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r app/backend/requirements.txt
   pip install -r app/backend/requirements_dev.txt
   (if testing is needed)
   alembic upgrade head
   uvicorn app.backend.main:app --reload
   ```

4. The API is available at `http://localhost:8000`. Interactive docs at `/docs`.

## Environment Variables

| Variable                       | Description                | Example                                        |
| ------------------------------ | -------------------------- | ---------------------------------------------- |
| `DATABASE_URL`                 | Postgres connection string | `postgresql://user:pass@localhost:5432/habits` |
| `REDIS_HOST`                   | Redis host                 | `localhost`                                    |
| `REDIS_PORT`                   | Redis port                 | `6379`                                         |
| `SECRET_KEY`                   | JWT signing secret         | `your-secret-key`                              |
| `ALGORITHM`                    | JWT algorithm              | `HS256`                                        |
| `ACCESS_TOKEN_EXPIRE_MINUTES`  | Access token TTL           | `60`                                           |
| `REFRESH_TOKEN_EXPIRE_MINUTES` | Refresh token TTL          | `10080`                                        |
| `MAIL_USERNAME`                | SMTP username              | `...`                                          |
| `MAIL_PASSWORD`                | SMTP password              | `...`                                          |
| `MAIL_FROM`                    | Sender address             | `noreply@example.com`                          |
| `MAIL_FROM_NAME`               | Sender name                | `Habit Tracker`                                |
| `MAIL_PORT`                    | SMTP port                  | `2525`                                         |
| `MAIL_SERVER`                  | SMTP server                | `sandbox.smtp.mailtrap.io`                     |
| `MAIL_STARTTLS`                | Use STARTTLS               | `true`                                         |
| `MAIL_SSL_TLS`                 | Use SSL/TLS                | `false`                                        |
| `USE_CREDENTIALS`              | Use SMTP credentials       | `true`                                         |
| `VALIDATE_CERTS`               | Validate SMTP certs        | `true`                                         |

## API Overview

### Auth (`/auth`)

| Method | Path                  | Description                                          |
| ------ | --------------------- | ---------------------------------------------------- |
| `POST` | `/auth/email`         | Send verification code to an email                   |
| `POST` | `/auth/email/confirm` | Confirm code, receive `check_token` cookie           |
| `POST` | `/auth/signup`        | Create user (requires `check_token` cookie)          |
| `POST` | `/auth/login`         | Login, sets `access_token` + `refresh_token` cookies |
| `POST` | `/auth/refresh`       | Refresh access token using refresh cookie            |
| `POST` | `/auth/logout`        | Delete auth cookies                                  |

### Profile (`/profile`)

| Method | Path                       | Description                                    |
| ------ | -------------------------- | ---------------------------------------------- |
| `GET`  | `/profile/me`              | Get current user                               |
| `PUT`  | `/profile/me`              | Update name and/or timezone                    |
| `PUT`  | `/profile/password`        | Change password (requires current password)    |
| `POST` | `/profile/forgot_password` | Send password reset code                       |
| `POST` | `/profile/reset_password`  | Reset password with code                       |
| `POST` | `/profile/email`           | Send confirmation code to a new email          |
| `PUT`  | `/profile/email`           | Confirm email change (code + current password) |

### Habits (`/habits`)

| Method   | Path                    | Description                                                      |
| -------- | ----------------------- | ---------------------------------------------------------------- |
| `GET`    | `/habits/`              | List habits (filters: `category_id`, `include_archived`, `sort`) |
| `GET`    | `/habits/{id}`          | Habit details with streaks and best/worst weekdays               |
| `POST`   | `/habits/`              | Create habit                                                     |
| `PUT`    | `/habits/{id}`          | Update habit                                                     |
| `DELETE` | `/habits/{id}`          | Archive habit                                                    |
| `POST`   | `/habits/{id}/restore`  | Restore archived habit                                           |
| `POST`   | `/habits/{id}/complete` | Mark completion for a date                                       |
| `DELETE` | `/habits/{id}/complete` | Remove completion for a date                                     |

### Categories (`/categories`)

| Method   | Path                      | Description                  |
| -------- | ------------------------- | ---------------------------- |
| `GET`    | `/categories/`            | List categories              |
| `GET`    | `/categories/{id}`        | Get category                 |
| `GET`    | `/categories/{id}/habits` | Get category with its habits |
| `POST`   | `/categories/`            | Create category              |
| `PUT`    | `/categories/{id}`        | Update category              |
| `DELETE` | `/categories/{id}`        | Delete category              |

### Statistics (`/stats`)

| Method | Path                                       | Description                                                   |
| ------ | ------------------------------------------ | ------------------------------------------------------------- |
| `GET`  | `/stats/overview?period=week\|month\|year` | Aggregated stats: habits, completions, rate, best/worst habit |
| `GET`  | `/stats/weekdays?period=...`               | Completions grouped by weekday                                |
| `GET`  | `/stats/heatmap?year=...&habit_id=...`     | GitHub-style calendar                                         |
| `GET`  | `/stats/by-category?period=...`            | Completions and habit counts per category                     |

## Auth Flow

```
1. POST /auth/email          { email }
   → 6-digit code sent to email
   → Redis: email_code:{email} = code (TTL 10 min)

2. POST /auth/email/confirm  { email, code }
   → Redis: email_check:{check_token} = email (TTL 10 min)
   → Set-Cookie: check_token (HttpOnly, SameSite=Lax)

3. POST /auth/signup         { name, password, confirm_password } + cookie
   → creates user
   → deletes check_token from Redis and cookie

4. POST /auth/login          { email, password }
   → Set-Cookie: access_token (60 min)
   → Set-Cookie: refresh_token (7 days)
   → Redis: refresh_token:{user_id}:{jti} = 1

5. POST /auth/refresh        (refresh_token cookie)
   → rotates refresh token, issues new access token
```

## Database Migrations

The project uses **Alembic** for migrations.

```bash
# Apply all migrations
alembic upgrade head

# Create a new migration after changing models
alembic revision --autogenerate -m "description"

# Roll back the last migration
alembic downgrade -1
```

## Running Tests

```bash
# Activate venv
source .venv/bin/activate

# Install dev dependencies
pip install -r app/backend/requirements-dev.txt

# Run all tests
python -m pytest app/backend/testing/ -v

# Run a specific file
python -m pytest app/backend/testing/test_auth.py -v

# With coverage
python -m pytest app/backend/testing/ --cov=app/backend
```

Tests use `testcontainers` for Postgres (requires a running Docker daemon) and `fakeredis` for Redis. Rate limiting is disabled during tests via `limiter.enabled = False`.

## Project Structure

```
Habit-Tracker-Web-App/
├── app/
│   ├── backend/
│   │   ├── database/       # SQLAlchemy models, schemas, connection
│   │   ├── routers/        # auth, profile, habits, categories, statistics
│   │   ├── security/       # JWT, password hashing, Redis, limiter, email
│   │   ├── testing/        # pytest fixtures + tests
│   │   ├── main.py         # FastAPI app
│   │   └── requirements*.txt
│   └── config/             # settings, env
├── alembic/                # migrations
├── docker-compose.yml
├── .env.example
└── README.md
```

## Known Limitations

- **No per-email rate limit** — only per-IP/per-user via `slowapi`.
- **No attempt counter** on 6-digit codes (password reset, email change, email confirmation).
- **`secure=False` on cookies** — must be `True` in production.

## License

MIT
