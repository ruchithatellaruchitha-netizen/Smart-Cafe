#!/bin/bash
set -euo pipefail

VOLUME="smart-cafe-mysql-trd"
NETWORK="smart-cafe-local"

echo "Stopping Smart Cafe containers..."

# Stop and remove containers
for container in smart-cafe-db smart-cafe-api smart-cafe-web; do
    if podman ps -a --format '{{.Names}}' | grep -Fxq "$container"; then
        podman stop "$container"
        podman rm "$container"
        echo "Stopped and removed container: $container"
    else
        echo "Container $container does not exist."
    fi
done

# Remove network if it exists
if podman network ls --format '{{.Name}}' | grep -Fxq "$NETWORK"; then
    podman network rm "$NETWORK"
    echo "Removed network: $NETWORK"
else
    echo "Network $NETWORK does not exist."
fi

# Note about volume preservation
echo "Volume $VOLUME preserved."
echo "To start fresh, run ./Start-Podman.sh"
echo "To remove the volume, run: podman volume rm $VOLUME"