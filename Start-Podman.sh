
#!/bin/bash
set -euo pipefail

PORT="${PORT:-8090}"
DB_PASSWORD="${DB_PASSWORD:-local-demo-password}"
ROOT_PASSWORD="${ROOT_PASSWORD:-local-demo-root-password}"
VOLUME="${VOLUME:-smart-cafe-mysql-trd}"

NETWORK="smart-cafe-local"
DB="smart-cafe-db"
API="smart-cafe-api"
WEB="smart-cafe-web"

echo "Checking Podman..."
podman info --format '{{.Host.OS}}' >/dev/null

EXISTING="$(podman ps -a --format '{{.Names}}')"

for container in "$DB" "$API" "$WEB"; do
    if printf '%s\n' "$EXISTING" | grep -Fxq "$container"; then
        echo "Smart Cafe containers already exist."
        echo "Run ./Stop-Podman.sh first."
        exit 1
    fi
done

if ! podman network ls --format '{{.Name}}' | grep -Fxq "$NETWORK"; then
    podman network create "$NETWORK"
fi

if ! podman volume ls --format '{{.Name}}' | grep -Fxq "$VOLUME"; then
    podman volume create "$VOLUME"
fi

echo "Building backend..."
podman build -t localhost/smart-cafe-backend:dev \
    -f backend/Containerfile backend

echo "Building frontend..."
podman build -t localhost/smart-cafe-frontend:dev \
    -f frontend/Containerfile frontend

echo "Starting MySQL..."

podman run -d --name "$DB" \
    --network "$NETWORK" --network-alias db \
    -v "${VOLUME}:/var/lib/mysql" \
    -e MYSQL_DATABASE=smart_cafeteria \
    -e MYSQL_USER=cafeteria \
    -e "MYSQL_PASSWORD=$DB_PASSWORD" \
    -e "MYSQL_ROOT_PASSWORD=$ROOT_PASSWORD" \
    docker.io/library/mysql:8.4

echo "Waiting for MySQL..."

READY=false

for i in {1..60}; do
    if podman exec -e "MYSQL_PWD=$ROOT_PASSWORD" \
        "$DB" mysqladmin ping --silent -h 127.0.0.1 -u root; then
        READY=true
        break
    fi
    sleep 2
done

if [ "$READY" != true ]; then
    echo "MySQL did not become ready."
    echo "Check: podman logs smart-cafe-db"
    exit 1
fi

DATABASE_URL="mysql+pymysql://cafeteria:${DB_PASSWORD}@db:3306/smart_cafeteria"

echo "Running database migrations..."

podman run --rm --network "$NETWORK" \
    -e "DATABASE_URL=$DATABASE_URL" \
    localhost/smart-cafe-backend:dev alembic upgrade head

echo "Adding demo data..."

podman run --rm --network "$NETWORK" \
    -e "DATABASE_URL=$DATABASE_URL" \
    localhost/smart-cafe-backend:dev \
    python -m app.seed_demo live

echo "Starting API..."

podman run -d --name "$API" \
    --network "$NETWORK" --network-alias backend \
    -e "DATABASE_URL=$DATABASE_URL" \
    -e DEMO_MODE=1 \
    localhost/smart-cafe-backend:dev

echo "Starting frontend..."

podman run -d --name "$WEB" \
    --network "$NETWORK" \
    -p "127.0.0.1:${PORT}:8080" \
    localhost/smart-cafe-frontend:dev

echo ""
echo "================================"
echo "Smart Cafe started successfully!"
echo "Open: http://localhost:$PORT"
echo "================================"
echo "Staff: staff / staff-demo-pass"
echo "Student: student / student-demo-pass"
echo "Stop with ./Stop-Podman.sh"
