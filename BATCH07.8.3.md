# Batch 07.8.3 — Platform Settings & Maintenance Layout

Apply to the approved existing Batch 07.8.2 project. This is an incremental patch, not a new project and not the discarded Batch 07.9 full rewrite.

## What changed

- Existing Settings navigation, theme and four categories preserved (General, Appearance, Registration, Maintenance).
- General: original brand/name/tagline and real package version (read-only), role-specific maintenance availability, current registration statuses; editable official support email, phone and hours; editable plain-text Privacy Policy, Terms & Conditions and Community Guidelines; recent settings activity from existing audit logs.
- Registration: independent Public and Business toggles, separate custom closure notice with text preview, save/discard, administrator password confirmation, actual persisted audit history; backend denies new registrations when disabled and returns the configured notice. The login route, existing sessions and business approval flow are unchanged.
- Public and Chaiwala Business: show official contact details in existing Help & Support, and configured legal documents in About Chaiwala. No invented contacts or policies; blank fields remain unpublished. On the existing registration route, a closed registration shows the configured notice instead of the account form. Already registered users can sign in.
- Appearance: existing module and reset option untouched.
- Maintenance: viewport-fixed modal moved out of the animated Settings workspace into the admin shell; preview is wider on desktop, stacked on small screens. Cards, actions, tabs and inputs wrap within the Settings workspace. Original Batch 07.8.2 public layout/animation, Welcome Back state, API and lifecycle logic are unchanged.

## Storage and protection

Reuses the existing platform_policy JSON row and audit_logs table; no new tables or migration. Registration and General writes lock the same policy row as maintenance and preserve existing keys. Saves require an authenticated Admin, existing request-header safeguards and password re-authentication; stale expected settings are rejected with HTTP 409. Audit logs record field names and toggle transitions, not document bodies or passwords. The public read endpoint returns only published contact/legal data and the requested role's registration status. No new dependencies.

## Apply (Windows PowerShell)

1. Stop both running Flask and Vite terminals with Ctrl+C.
2. Back up matching existing project files, then merge the included backend/, src/ and optional tests/ folders into the CHAIWALA project root. Replace only matching included files; do not delete the other files or replace the whole folder. Keep the Batch 07.8.2 backend/maintenance.py, src/SignatureSplash.tsx, src/signature-splash.css and logo assets unchanged.
3. Start Flask from the existing project's backend folder using the same command as before:
   python app.py
4. Start the frontend from the project root:
   npm run dev
5. Hard-refresh with Ctrl+F5, sign in to Super Admin, then open Settings.

Both processes must use the same updated project. If you see "Settings API not found", make sure the old Flask process is stopped and the newly copied backend/app.py imports platform_settings.py.

## Verify on your local MySQL setup

- General: set actual contact information and approved legal documents, save with administrator password, then reload; check the Public and Business Help & Support / About views. Do not publish placeholder legal text or personal contact information by accident.
- Registration: disable Public only, set a notice and save. Public register should show the notice, but Public login and Business registration should continue to work. Re-enable it and repeat the business-only case. Check the saved history and existing Audit Logs.
- Confirm that a rejected password or a conflicting edit leaves settings unchanged.
- Maintenance: open the Center, test preview at desktop and narrow/mobile widths, switch maintenance/welcome preview, close the modal, start and end maintenance from the existing Admin controls. Verify the original visitor page and welcome animation.
- Appearance should work as before.

## Validation in this environment

- 10 isolated settings tests (real handler logic with stubbed request/auth/database; including validation, independent registration, closed-account response, stale edits, publishing, history and preservation).
- 18 existing maintenance lifecycle tests passed.
- 9 isolated React rendering / source-preservation checks passed, covering both registration roles, login, settings fields, existing sections, and unchanged maintenance public/gate/API code.
- Full TypeScript check has only the two previously existing Social.tsx nullability diagnostics; no new errors.
- Live Flask/MySQL and desktop/mobile browser rendering were not run here: Flask/MySQL dependencies and a working local Chromium binary were unavailable. The local verification steps above remain necessary.
