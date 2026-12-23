# Local Podman stack

The repository has separate backend and frontend OCI builds. The frontend serves
the React build with Nginx and forwards `/api/` to the backend. MySQL data lives
in the named `smart-cafe-mysql-trd` volume. The frontend binds to localhost by
default.

On Windows PowerShell, run `./Start-Podman.ps1` from the repository root, then
open `http://localhost:8090`. Run `./Stop-Podman.ps1` to stop the containers.
The script builds both images, starts MySQL, applies Alembic migrations, seeds
the `live` demo scenario, and starts the API and web containers. It uses fixed
local demo passwords and binds the site to localhost. `.env.example` includes the optional
`SESSION_TTL_HOURS` and `COOKIE_SECURE`; change them for a real deployment.

## Demo accounts

These accounts exist only in the local demo data:

| Role | Username | Password |
|---|---|---|
| Cafeteria staff | `staff` | `staff-demo-pass` |
| Student | `student` | `student-demo-pass` |

Students sign in to view the read-only status board. Staff sign in to manage
today's menu draft, publish it, update seating and closure, and record timing
observations with the three buttons **Joined Queue**, **Order Accepted**, and
**Food Received**.

## Demo scenarios

Switch acceptance-case data with `./Set-DemoScenario.ps1 live`, replacing
`live` with `seating-open`, `mixed`, `stale`, `closed`, or `empty`. Each command
replaces the operational demo records in the local database and refreshes the
demo accounts. Refresh the page afterward.

- `live` shows short order and longer pickup ranges, available, low, and
  sold-out menu items, and a busy seating check.
- `seating-open` shows the off seating flag.
- `mixed` keeps order wait current while pickup wait and seating are stale; one
  menu item is expired.
- `stale` shows insufficient or expired observations.
- `closed` shows a manual closure.
- `empty` shows the no-data state with no draft or published menu.

These records are synthetic and expire naturally. Yesterday's published menu is
also seeded so staff can test the copy-forward workflow after removing today's
draft items.

## Services, migrations, and stopping

The backend image contains `alembic.ini`, `migrations/`, and the app. To apply
migrations against a running local database:

```powershell
podman exec smart-cafe-api alembic upgrade head
```

`Stop-Podman.ps1` stops the three containers and keeps the MySQL volume. The
volume uses a new name for the TRD schema, so the earlier demo volume is not
modified. To start from an empty database, remove the container first with
`./Stop-Podman.ps1`, then remove the `smart-cafe-mysql-trd` volume before
running `./Start-Podman.ps1` again.

Alternatively, copy `.env.example` to `.env`, replace both passwords, and run
`podman compose up --build -d` if a Compose provider is installed. The Compose
`db-init` service runs migrations and seeds the `live` demo scenario.

## Current limits before a pilot

- Sign-in uses local session accounts for this local build. Replace it with
  campus OIDC or the chosen managed identity provider before production.
- Service hours are stored in `CounterConfig.weekly_service_hours` and evaluated
  by the status API, but there is no staff screen to edit the schedule yet. The
  local demo leaves the schedule unset, so only manual closure closes the counter.
- Rate limiting, alerting, and production logging/retention still need the
  pilot operations work.
- Do not expose this local stack to a public network.
