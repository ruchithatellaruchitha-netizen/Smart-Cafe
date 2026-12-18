# Local Podman stack

The repository has separate backend and frontend OCI builds. The frontend serves
the React build with Nginx and forwards `/api/` to the backend. MySQL data lives
in the named `mysql_data` volume. The frontend binds to localhost by default.

On Windows PowerShell, run `./Start-Podman.ps1` from the repository root, then
open `http://localhost:8080`. Run `./Stop-Podman.ps1` to stop the containers.
The script builds both images, starts MySQL, creates tables, seeds the `live`
demo scenario, and starts the API and web containers. It uses fixed local demo passwords and binds the site to
localhost. Its MySQL volume persists after stopping; use the same passwords on
subsequent starts.

Switch acceptance-case data with `./Set-DemoScenario.ps1 live`, replacing
`live` with `seating-open`, `mixed`, `stale`, `closed`, or `empty`. Each command
replaces all demo records in the local database. Refresh the page afterward.
`live` shows short order and longer pickup ranges plus available, low, and
sold-out items. `mixed` keeps order current while pickup and seating are stale;
one menu item is expired. `stale` shows insufficient or expired observations.
`closed` shows a manual closure; `seating-open` shows the off flag. `empty`
shows the no-data state. These records are synthetic and expire naturally.

Alternatively, copy `.env.example` to `.env`, replace both passwords, and run
`podman compose up --build -d` if a Compose provider is installed.

The `db-init` job creates empty tables for this local demo. This repository does
not yet contain versioned Alembic migrations or a seed step. Authentication,
write endpoints, service-hour
evaluation, and integration checks also remain pending before a pilot rollout.
Do not expose this local stack to a public network.
