default:
    @just --list

# Run bot in foreground (Ctrl+C to stop)
run:
    uv run python -m app.main

# Start bot in background
start:
    @if [ -f .bot.pid ] && kill -0 $(cat .bot.pid) 2>/dev/null; then \
        echo "Bot is already running (PID $(cat .bot.pid))"; \
    else \
        nohup uv run python -m app.main > bot.log 2>&1 & echo $! > .bot.pid; \
        echo "Bot started in background (PID $(cat .bot.pid))"; \
    fi

# Stop background bot
stop:
    @if [ -f .bot.pid ]; then \
        PID=$(cat .bot.pid); \
        kill -TERM $PID 2>/dev/null && echo "Stopped bot (PID $PID)" || echo "Process not running"; \
        rm -f .bot.pid; \
    else \
        pkill -f "python -m app.main" && echo "Stopped bot process" || echo "No running bot found"; \
    fi

# Restart background bot
restart: stop start

# Watch live colored logs from background bot
logs:
    tail -f bot.log

# Format and lint code
check:
    uv run ruff format .
    uv run ruff check . --fix