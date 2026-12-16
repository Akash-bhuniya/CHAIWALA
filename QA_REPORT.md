# Phase 8 QA — 0.9.1
Based on Phase 7 archive. No database records deleted or seeded.

## Fixes
- Write guard covers PUT and only permits multipart uploads on the intended route.
- Follow API rejects non-boolean values instead of silently unfollowing.
- Report resolution returns 404 for missing records before logging an action.
- Post deletion does not falsely report failure after committed deletion if filesystem cleanup fails; logs cleanup failure.
- Media responses restrict cross-origin resource embedding.
- Database teardown removes request-local connection reference before closing.
- Admin CLI validates email length.
- Fixed upload input remount on file selection.

## Executed checks
Five offline unittest checks passed (Python parsing, manifest/icon dimensions, no bundled secrets, required assets, no schema seed inserts). Python compileall and service worker node syntax check passed. Six TSX files parsed with zero syntax diagnostics. npm offline install failed ENOTCACHED; full type check/build unavailable. Flask not installed; no live MySQL or browser tests executed.

## Run locally
`py tests/static_qa.py`, `npm install`, `npm run build`. Start backend and frontend per README, then `py tests/smoke.py http://localhost:5173` and `py tests/security_smoke.py http://localhost:5173`. Use an isolated staging database for account and upload tests; do not seed production. Test each role, cross-account access, approval, suspension, media range requests, invalid uploads, report resolution, rate limits, logout, refresh persistence and PWA offline/install behavior.

## Release blockers
No production sign-off. Session revocation/MFA, email verification/reset, privacy/blocking enforcement, robust video validation and malware scanning, cloud media, real-time notifications, dynamic settings, complete role/ownership tests, load tests, dependency audit and backup restore remain outstanding. Feed has bounded but N+1 comment queries; pagination and load optimization needed. Local storage is not multi-host media storage. Schedule rate-window pruning and orphan media reconciliation. Existing test records must be reviewed manually. Public launch requires safety/moderation and privacy review.
