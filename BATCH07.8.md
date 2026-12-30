# CHAIWALA — Batch 07.8: Detailed Maintenance Center
Apply to the existing CHAIWALA project after Batch 07.6/07.7. This is a **merge patch**, not a standalone project. Back up the project and database first. If you made local edits to any included files, merge rather than blindly overwrite.

## Files and installation
- `backend/maintenance.py`: persisted lifecycle, validation, scoped status, readiness checks, reauthentication and audit history.
- `backend/app.py`: Batch 07.7 Flask app including maintenance route installation and server-side 503 enforcement (other app routes unchanged).
- `backend/admin_security.py`: Batch 07.7 policy compatibility (registration controls and maintenance are not overwritten by each other).
- `src/Maintenance.tsx`, `src/maintenance.css`: approved animated visitor page and detailed card-based admin flow.
- `src/main.tsx`: global maintenance banner for signed-in administrator; visitor gate stays at the app root.
- `src/AdminSecurity.tsx`, `src/sessionScope.ts`: existing 07.7 routing and Settings integration, included in case the earlier patch was not completely applied.
- `tests/test_maintenance.py`: independent lifecycle tests, no database dependencies.

Copy the `backend`, `src` and `tests` files into their equivalent directories in the existing project. No new table or column is required. The Batch 07 migration must already have initialized `platform_policy`, `account_sessions` and the existing security schema. Existing maintenance settings are retained.

From the project root:
```powershell
cd backend
python -m flask --app app batch07-migrate
python -m flask --app app routes | Select-String "maintenance"
python -m flask --app app run --port 5000
```
In a second terminal, from the project root:
```powershell
npm run dev
```
If dependencies are missing, install using the existing requirements.txt and package.json first. Restart both Flask and Vite after merging; sign in again if necessary.

## Admin route and 404 diagnosis
Expected Flask routes:
- GET /api/maintenance/status
- GET, POST /api/admin/maintenance
- GET /api/admin/maintenance/checks

The existing `backend/session_scope.py` middleware rewrites browser requests from `/api/admin-session/admin/maintenance` to `/api/admin/maintenance` before Flask matches routes. This is intentional and keeps administrator cookies separate. Do not remove the admin-session prefix in the frontend. `install_maintenance(app, db, current, fail)` is included in the supplied app.py. If the routes are absent from the route list, the running app is not the patched app.py; verify the working directory and restart Flask. When logged out, a registered admin endpoint should reject with 403 rather than 404. Direct non-admin API access must remain forbidden. The exact cause in your running local instance cannot be established without its source and runtime.

## Operation
Settings → Maintenance → Overview. Start Maintenance or Schedule → select interface cards, reason preset, time, editable message → Preview → Review & Activate → confirm with administrator password.

During maintenance:
- Duration and elapsed timer are server-based estimates.
- Extend by 15/30/60 minutes, update announcement, or **End Maintenance Now**.
- End Now also appears in a global banner across the administrator workspace.
- End Now runs actual database, policy, user/business storage, audit and session access read checks before committing the end. If any check fails, maintenance stays active and the API returns 503. These are limited readiness checks, not full external service or background job health monitoring.
- If scheduled, Cancel Schedule stops it before the scheduled start.
- New sessions stay active after their estimated end until the admin explicitly ends them. This prevents an estimated deadline from reopening an unready system. Legacy Batch07.7 schedules keep their prior automatic expiry until explicitly changed/extended; no migration silently prolongs an existing schedule.
- Scheduled start is evaluated per request; no scheduler or push notification service is added.
- Visitor page: selected interface gets branded full-screen maintenance page (SVG kulhad, steam, blink, rotating gear, confetti, Golden Light Sweep). Real status is checked every 10 seconds and on button click; the welcome-back transition remounts the existing app at its current URL. Existing application route/session rules still apply.
- Admin history reads persisted audit logs; schedule activation is computed from time, not separately written by a background job. History records explicit admin actions, including early termination and actual elapsed seconds.

## Test results / limitations
Run lifecycle tests from the project root:
```powershell
python -m unittest discover -s tests -v
npm run build
```
In this workspace: all 18 lifecycle/readiness unit tests passed and Python source compilation passed. Flask, MySQL, Node project dependencies and the user's complete local project were not available; the package registry was inaccessible. The complete React build, actual HTTP routing, live MySQL and browser flows still need verification in the installed project.

### Local manual checklist
1. Open admin and Public/Business in separate browser profiles or private windows.
2. Confirm GET maintenance status and authenticated admin endpoint respond 200, not 404.
3. Run Readiness checks; verify real query results. Confirm wrong password cannot start maintenance.
4. Start Public only; Public API returns HTTP 503 and Public page shows maintenance. Signed-in Business and Admin still work. Anonymous shared APIs may be conservatively blocked.
5. Update live message; Public screen should reflect it within 10s. Extend time; elapsed timer must not reset.
6. End early from main workspace banner; after password and passing checks, Public reopens within the polling interval. History must show Ended Early.
7. Schedule future Business maintenance, confirm advance banner, cancel before start and verify no downtime.
8. Schedule a short test and allow it to start; verify estimate reaching zero does not automatically reopen a new session, then explicitly end.
9. Restart backend during maintenance and verify persisted state; ensure registration settings are unchanged.
10. Validate mobile, desktop, dark admin mode, keyboard navigation, and reduced motion.
