default:
    @just --list

# Display project structure
tree:
    tree -I "__pycache__|*.pyc"

# Format and lint code
check:
    uv run ruff format .
    uv run ruff check . --fix

# Start PostgreSQL 18 only
db:
    docker compose up -d db

# Stop PostgreSQL 18 and wipe volume (-v)
down:
    docker compose down -v

# Run bot only
bot:
    uv run python -m app.main

# Run bot and api
run:
    uv run python -m app.main