# CHAIWALA Phase 6 — Flask + MySQL

Requires Python, Node.js and MySQL 8. Create a database and dedicated user in MySQL Workbench as a database administrator:

```sql
CREATE DATABASE chaiwala CHARACTER SET utf8mb4;
CREATE USER 'chaiwala'@'localhost' IDENTIFIED BY 'choose-your-own-strong-password';
GRANT ALL PRIVILEGES ON chaiwala.* TO 'chaiwala'@'localhost';
```

In PowerShell from the project root:
```
cd backend
Copy-Item .env.example .env
```
Edit `.env` with your actual MySQL credentials. Then:
```
py -m pip install -r requirements.txt
py -m flask --app app init-db
py -m flask --app app create-admin
py app.py
```
In a second terminal from the project root:
```
npm install
npm run dev
```
Open the Vite URL. Register a Chaiwala, edit shop/menu, log out, log in as admin, approve the Chaiwala, then register a public account and open Explore to see the shop. Account suspension prevents subsequent authenticated API requests.

MySQL stores accounts, verification, business records (JSON per section), login attempts and account action audit events. Existing SQLite data is NOT migrated. Public social interactions and non-account admin panels remain local prototypes; media upload, normalized social tables, audit viewer, full validation, concurrency handling, and production deployment remain pending. Business saves are debounced; do not close the tab immediately after editing. Do not use this prototype with real customer data. No live MySQL or frontend build verification performed.

## Phase 6B — Social
Run `py -m flask --app app init-db` again from backend to create additive social tables. Existing MySQL accounts are preserved. Start Flask and Vite as before. Public Create and Business Content accept JPEG/PNG or MP4 (25 MiB per Moment, 250 MiB per Sip, 300 MiB total request limit). New posts are Pending until an administrator marks them Visible in the live Moderation panel. Live Reports supports resolution. Uploads are stored in backend/uploads; back up this directory together with MySQL. Do not expose it directly through a static server. Existing local demo panels in business/admin remain separate. No cloud storage, transcoding, malware scanning, private-account enforcement, comment replies, or real-time notifications yet. Not production ready. Test with separate browser profiles for each account.

## Phase 6D — No demo records
Removed seeded public/admin records, legacy local-storage record readers, static featured posts/tags, fake analytics bars and default shop name. Admin summary and audit history now query MySQL. Unwired sections show an explicit unavailable state. Existing database records are not deleted; review old test records manually after backup. Old browser demo keys are ignored. Branding assets and configuration defaults remain. Python syntax and TypeScript parser checked; full build and live MySQL/browser tests remain pending.

## Phase 6E
Run `py -m flask --app app init-db` in backend to add operations table. Reviews, announcements, featured text and support now use server APIs. Existing legacy JSON support tickets are not migrated. Settings, real-time notifications and full integration testing remain pending. No seed data added.

## Phase 7
See deploy/README.md for staging setup, PWA behavior and release blockers.

## Phase 8 QA
See QA_REPORT.md for fixes, executed checks and release blockers. Run `py tests/static_qa.py` and `py tests/security_smoke.py http://localhost:5173` (the latter requires a running local stack).

### Reference welcome and authentication update
Replaces the old split-screen entry with responsive welcome, four onboarding pages and separate public/business/admin email forms. Admin entry is `/admin/login`. Existing Flask authentication is unchanged. Google and phone OTP are not configured and are not presented as working sign-in methods. Artwork is cropped from the supplied reference. No database migration is needed. Static checks only; verify browser rendering and live authentication locally.
