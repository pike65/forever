<h1 align="center">4ever</h1>

<p align="center">Telegram bot for tracking gym progress. Type your workout session description as a plain text and
app will parse it and save it properly using AI. You can see your workout history, statistics, and progress of each exercise in Mini-App. Also you can download CSV/PDF of your workout history.</p>



# Preview

<h3 align="center">Telegram Bot</h3>

<div align="center">
<table>
  <tr>
    <td align="center"><b>Welcome &amp; Menu</b><br><br><img src="assets/bot-welcome.png" alt="Bot Welcome" width="350"></td>
    <td align="center"><b>Plain-Text Logging</b><br><br><img src="assets/workout-log.png" alt="Workout Logging" width="350"></td>
  </tr>
</table>
</div>

<h3 align="center">Mini App Dashboard</h3>

<div align="center">
<table>
  <tr>
    <td align="center"><b>Workout History</b><br><br><img src="assets/workout-sessions-logs.png" alt="Workout History" width="200"></td>
    <td align="center"><b>General Stats</b><br><br><img src="assets/general-stats.png" alt="General Stats" width="200"></td>
    <td align="center"><b>Bench Press (Max Weight)</b><br><br><img src="assets/bench-press-stats.png" alt="Bench Press Progress" width="200"></td>
    <td align="center"><b>Pull Ups (Best Reps)</b><br><br><img src="assets/pull-ups-stats.png" alt="Pull Ups Progress" width="200"></td>
  </tr>
</table>
</div>



# Architecture

A single Python service runs both the **FastAPI** backend (serving the REST API and static Mini App frontend) and **aiogram** Telegram bot polling inside FastAPI's `lifespan` manager, backed by **PostgreSQL**.

```text
app/
├── api/          # REST endpoints, schemas, auth dependencies
├── core/         # Pydantic settings (.env loading)
├── database/     # Async SQLAlchemy engine, session factory, models
├── middlewares/  # DB session injection for bot updates
├── modules/      # Bot routers, services, and AI workout parser
├── shared/       # Shared keyboards and helpers
└── main.py       # FastAPI app, exception handlers, bot lifespan
frontend/
├── index.html    # Zero-build Mini App shell
├── styles.css    # Dark minimalist theme
└── app.js        # API client, Chart.js progress view, modal editor
```



# Tech Stack

- **Backend:** Python, FastAPI, aiogram, Uvicorn
- **Database:** PostgreSQL, SQLAlchemy (async), asyncpg
- **AI:** Google Gemini (structured JSON parsing)
- **Frontend:** Vanilla HTML/CSS/JS, Chart.js, Inter
- **Tooling:** uv, Just, Cloudflare Tunnel (`cloudflared`)



# Setup Guide

### Prerequisites

Make sure you have the following installed:

- [Python 3.11+](https://www.python.org/)
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- [just](https://github.com/casey/just) (command runner)
- [Docker](https://www.docker.com/) (for running PostgreSQL locally)
- [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/install-and-setup/installation/) (for exposing your local Mini App over HTTPS inside Telegram)

---

### 1. Clone the repository & install dependencies

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
uv sync
```

### 2. Get your API keys

1. **Telegram Bot Token**
   - Open Telegram and message [@BotFather](https://t.me/BotFather).
   - Send `/newbot`, choose a display name and username, and copy the generated token.
2. **Gemini API Key**
   - Go to [Google AI Studio](https://aistudio.google.com/apikey).
   - Create an API key and copy it.

### 3. Configure `.env`

Copy the example file and fill in your own credentials:

```bash
cp .env.example .env
```

Edit `.env`:

- Set `BOT_TOKEN` to your token from `@BotFather`.
- Set `GEMINI_API_KEY` to your key from Google AI Studio.
- Set `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, and `DB_NAME` to match your PostgreSQL configuration (default port is `5433` to avoid colliding with an existing local Postgres instance).
- Leave `MINI_APP_URL` as-is for a moment — you will fill it in Step 5.

> **Never commit `.env` to Git.** It is already ignored via `.gitignore`.

### 4. Start PostgreSQL

In **Terminal 1**:

```bash
just db
```

### 5. Start a Cloudflare Quick Tunnel (HTTPS for Telegram Mini App)

Telegram requires **HTTPS** to open a Mini App inside its WebView. In **Terminal 2**:

```bash
cloudflared tunnel --url http://localhost:8000
```

Wait a few seconds until you see a box printing a public URL like:

```text
https://random-words-here.trycloudflare.com
```

Copy that exact URL (no quotes, no trailing slash) and paste it into your `.env`:

```env
MINI_APP_URL=https://random-words-here.trycloudflare.com
```

> Keep this terminal open while using the Mini App. Closing it stops the tunnel (resulting in Cloudflare Error 1033), and restarting it generates a new random URL.

### 6. Start the backend and Telegram bot

In **Terminal 3**:

```bash
just run
```

On startup, the app connects to PostgreSQL, starts bot polling, and automatically registers your `MINI_APP_URL` as the bot's persistent **Dashboard** menu button.

### 7. Open the app in Telegram

1. Open your chat with your bot in Telegram (on mobile or desktop).
2. Send `/start`.
3. Send a workout in plain text (for example: `Bench press 80kg 3x8, Incline dumbbell press 26kg 3x10`).
4. Tap the **App** / **Dashboard** button next to the message input bar to open the Mini App.

---

## Local Browser Mode (Optional, No Tunnel Required)

If you only want to inspect or develop the Mini App UI in a normal browser without Telegram or Cloudflare Tunnel:

1. Set `DEBUG=true` in `.env`.
2. Start the database and app (`just db`, then `just run`).
3. Open `http://127.0.0.1:8000/?dev_user_id=<your_telegram_user_id>`.

Set `DEBUG=false` whenever exposing the app publicly.

## Troubleshooting

- **Cloudflare Error 1033:** The `cloudflared` terminal was closed or disconnected. Restart `cloudflared tunnel --url http://localhost:8000`, update `MINI_APP_URL` in `.env` with the new URL, and restart `just run`.
- **"Something went wrong" in Telegram:** Telegram cached the previous tunnel URL. Tap **•••** in the top-right corner of the Mini App → **Reload Page** (or force-close and reopen Telegram).
- **`401 Unauthorized` in a browser tab:** Expected behavior when opening the tunnel URL outside Telegram without `DEBUG=true` and `?dev_user_id=...`.