# Batch 07.8.1 — Maintenance API fix (incremental patch)

Apply to existing Batch 07.8, not Batch 07.9. Back up the two target files.

## Reported issue
POST /api/admin-session/admin/maintenance returns HTTP 400:
{"error":"Invalid maintenance settings"}

The full project uploaded by the user contains the correct Batch 07.8 maintenance handler. Its source does not contain the quoted error message. The older 07.7 handler returned that message when an action-based payload was sent to its settings-only endpoint. The most likely cause is an old Flask process or wrong project folder; the live local process was not accessible for confirmation.

## Included files
- backend/maintenance.py — exact existing Batch 07.8 file, included for safe reapplication. No backend architecture, database, routes, or security rules changed.
- src/Maintenance.tsx — small API-only validation fix: reject incompatible old snapshot, check current state revision before POST, and show a useful message if the old error returns. User-facing page, UI, actions, scope, password confirmation, and all other functionality remain unchanged.

## Apply (existing project; Windows PowerShell)
1. Stop the running Flask and Vite terminals using Ctrl+C.
2. Copy the two files into their matching paths in the existing CHAIWALA folder. Do not delete or replace the project folder.
3. From that project's backend folder run:
   python -c "import maintenance; print(maintenance.__file__); print('Batch 07.8:', hasattr(maintenance,'transition'))"
   Expected: the path is the project's backend/maintenance.py and Batch 07.8: True.
4. Start the backend the same way as before:
   python app.py
5. From the same CHAIWALA project root in another terminal:
   npm run dev
6. Hard-refresh with Ctrl+F5, sign in as Super Admin, Settings → Maintenance and retry Start Maintenance / End Maintenance Now.

If Flask reports that port 5000 is already in use, the previous instance is still running. Stop it in its own terminal and start the correct project again. No new launcher, API path, database migration, or environment changes are needed. If failure persists, capture the exact maintenance Network GET response (do not share passwords or cookies); a valid 07.8 config must contain an integer revision and reason.

## Tests
- 18 existing maintenance lifecycle tests passed.
- 7 isolated frontend API compatibility checks passed, covering older GET shape, current GET shape, no POST against incompatible API, stale revision, valid action payload, exact old 400 response, and incorrect-password response.
- Full TypeScript baseline comparison produced no new errors. The two pre-existing Social.tsx nullability diagnostics remain deliberately untouched.
- Live Flask/MySQL/browser behavior on the user's machine remains unverified.

The actual runtime mismatch requires restarting the correct backend; frontend validation alone cannot replace an outdated running server.
