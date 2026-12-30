# Batch 07.8.2 — Public Maintenance Experience & Welcome Back

Incremental patch for Batch 07.8.1. Keep the existing CHAIWALA project, database and backend. Do not use Batch 07.9.

## Changes
- Approved midnight maintenance layout, original Chaiwala logo asset and original handwriting animation, gold underline and continuous glow/sweep. The original logo colors, cup/steam and tagline are preserved.
- Live server message, maintenance reason, estimated time and status checks remain connected to the existing API. Exceeded estimates and manually ended maintenance remain clearly labelled.
- After the API confirms maintenance is no longer active, show the customized Welcome Back screen: animated green checkmark, golden/green particles, role-specific copy, and Continue to Chaiwala. Automatically return to the existing route after 3.6 seconds (1.4 seconds with reduced motion). Reactivation during the welcome state cancels return. Avoid repeating the normal opening intro immediately after restoration.
- In the existing Maintenance Center preview, switch between Maintenance preview and Welcome back preview. Preview actions never change the server.

## Install
1. Back up the three matching files in your existing CHAIWALA project.
2. Extract this ZIP and replace only these files in the project:
   - src/Maintenance.tsx
   - src/SignatureSplash.tsx
   - src/maintenance.css
3. Keep the existing public/brand-light.png and src/signature-splash.css files unchanged.
4. Restart the frontend with npm run dev from your project root. If Flask is already running correctly with Batch 07.8.1, it does not need a backend update.
5. Hard-refresh the browser (Ctrl+F5).
6. In Super Admin → Settings → Maintenance, open the existing preview and try both views. To see the live behavior, test in a separate public/business tab while starting and ending maintenance from the Admin console.

No database migration, new package, API route, backend file or unrelated functionality change.

## Validation
- Seven isolated rendering and source-preservation checks passed.
- Maintenance gate state-transition check passed: confirmed restoration, timer, interruption by reactivation, manual return and original app resume.
- 18 existing backend maintenance tests passed.
- Full TypeScript comparison against Batch 07.8.1 produced no new diagnostics. The two existing Social.tsx nullability errors are intentionally unchanged.
- Live browser rendering and integration with the user's running Flask/MySQL instance still need local verification.
