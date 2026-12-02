default:
    @just --list

# Start PostgreSQL 18 only
db:
    docker compose up -d db

# Stop PostgreSQL 18 and wipe volume (-v)
down:
    docker compose down -v

# Run bot locally in foreground (Ctrl+C to stop)
run:
    uv run python -m app.main

# Watch live colored logs from background bot
logs:
    tail -f bot.log

# Format and lint code
check:
    uv run ruff format .
    uv run ruff check . --fix