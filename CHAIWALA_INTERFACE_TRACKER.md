# CHAIWALA interface tracker

[Original pinned reference](docs/business-reference.png)

All screens use existing root SPA with state-based navigation. UI and live functional verification blocked by missing dependencies. No screen marked Completed.

| ID | Reference | Interface | Component | API | Status | UI verification | Functional testing | Pending issues |
|---|---|---|---|---|---|---|---|---|
| CW-01 | Row 1, Column 1 | Welcome Screen | BusinessGate.tsx | onboarding | In Progress | Blocked | Blocked | Business welcome after authentication; pre-auth shared welcome retained |
| CW-02 | Row 1, Column 2 | Create Your Business | BusinessGate.tsx | onboarding | In Progress | Blocked | Blocked | Form and draft persistence after save; unsaved reload not retained |
| CW-03 | Row 1, Column 3 | Verify Business | BusinessGate.tsx | onboarding; images/cover | In Progress | Blocked | Blocked | Manual identity review; optional document and upload progress missing |
| CW-04 | Row 1, Column 4 | Verification In Review | BusinessGate.tsx | onboarding | In Progress | Blocked | Blocked | Polling and restrictions; verification notifications not separate |
| CW-05 | Row 1, Column 5 | Verified Welcome | BusinessGate.tsx | onboarding | In Progress | Blocked | Blocked | Persistent welcome; celebration missing |
| CW-06 | Row 1, Column 6 | Business Dashboard | BusinessApp.tsx | business/studio | In Progress | Blocked | Blocked | Rating and real view totals missing |
| CW-07 | Row 2, Column 1 | My Shop | MyShop.tsx; BusinessApp.tsx | business/data; images; shops | Implemented | Blocked | Blocked | Reference docs/CW-07-reference.webp; payment provider and browser tests pending |
| CW-08 | Row 2, Column 2 | Menu Management | BusinessApp.tsx | business/data/menu | In Progress | Blocked | Blocked | Image display and public sync incomplete |
| CW-09 | Row 2, Column 3 | Location & Hours | BusinessApp.tsx | business/data/shop | In Progress | Blocked | Blocked | Day-wise schedule/map preview missing |
| CW-10 | Row 2, Column 4 | Create a Sip | BusinessApp.tsx | social/posts | In Progress | Blocked | Blocked | Diary and tagging incomplete |
| CW-11 | Row 2, Column 5 | Manage Posts | BusinessApp.tsx | social/posts | In Progress | Blocked | Blocked | Edit and Diary missing |
| CW-12 | Row 2, Column 6 | Analytics | BusinessApp.tsx | business/extra | In Progress | Blocked | Blocked | Growth and all-period metrics missing |
| CW-13 | Row 3, Column 1 | Reviews | BusinessApp.tsx | operations/reviews | In Progress | Blocked | Blocked | Rating distribution and replies missing |
| CW-14 | Row 3, Column 2 | Comments | BusinessApp.tsx | social/posts | In Progress | Blocked | Blocked | Replies and timestamps missing |
| CW-15 | Row 3, Column 3 | Followers | BusinessApp.tsx | business/studio; social/follow | In Progress | Blocked | Blocked | Existing follow system; profile details limited |
| CW-16 | Row 3, Column 4 | Promotions | BusinessApp.tsx | business/requests | In Progress | Blocked | Blocked | Requests only; no paid placement |
| CW-17 | Row 3, Column 5 | Notifications | BusinessApp.tsx | operations/notifications | In Progress | Blocked | Blocked | Announcements only; event notifications missing |
| CW-18 | Row 3, Column 6 | Account Settings | BusinessApp.tsx | business/data/alerts; logout | In Progress | Blocked | Blocked | Privacy/language missing |

## Layout and synchronization increment
See SYNC_FIX_REPORT.md. CW-01–11 updated; visual and functional E2E verification still pending. No screen promoted to Completed.

### CW-06 layout revision
Desktop sidebar overflow, dashboard grid, compact header, avatar error fallback and availability label updated. Static QA 5/5; TSX parse checked. Browser and live API testing pending. Existing view metric remains unavailable.

## First Experience V2 (authentication)
- CW-AUTH-00: existing cinematic video, capped at 3 seconds, skipped on refresh within session and reduced motion.
- CW-AUTH-01: welcome, customer and business entry only.
- CW-AUTH-02A/B/C: three skippable onboarding steps; completion stored locally.
- CW-AUTH-03/04: customer email login and registration.
- CW-AUTH-08/09: business entry/login and registration at /business.
- CW-AUTH-10: separate admin login at /admin or /admin/login; no registration.
- CW-AUTH-05/06/07: password recovery, profile setup and personalized greeting deferred; no fake controls.
- Existing backend role checks and BusinessGate unchanged. Static checks only; live browser and database verification pending.

## Authentication V3
Approved cinematic reference: docs/auth-v3-reference.png. Unified dark canvas, responsive centered forms, business entry and existing session/role handling. Static QA only; browser and database verification pending.

## Brand identity update
Approved handwritten chaiwala. lockup and cup app icon applied to platform headers, auth, splash and offline page. Shop-specific logos unchanged. Splash now uses CSS reveal instead of old embedded-logo video.

### CW-AUTH-01 — Signature splash
Code-driven SVG/CSS, original brand-light asset, black background, cream-to-white lettering, steam, gold swoosh, glow and tagline. 4.8s; skip and existing reduced-motion bypass retained. No video. Handwriting mask is manually approximated.

### CW-AUTH-02–05 editorial update
Reference: `docs/CW-AUTH-02-05-reference.webp`. Welcome and three onboarding screens now use a warm cream single-column canvas, original dark logo variant, local chai artwork, terracotta pill actions, and swipe navigation with Back/Skip/Next/dots. Existing artwork reused; slides 1 and 3 share the adda illustration. Email sign-in and business entry remain functional; no placeholder social sign-in. CW-AUTH-01 and backend unchanged. Static verification only; browser acceptance pending.

### Reference correction — CW-AUTH-02–05
Separate welcome and onboarding screens; Get Started always opens Discover; four slides (Discover, Sips, Moments, Community), Skip/Finish opens registration. Email-only sign-in; unsupported Google/phone not shown. Splash untouched.

### CW-AUTH-02–05 responsive motion update
- Desktop full-width canvas; portrait artwork retained on mobile. Existing small artwork is blended into a wide background rather than stretched as a foreground image.
- Directional slide transitions, staggered text, animated pagination, decorative floating icons, subtle lighting and button sheen. Existing four-slide navigation retained. Reduced-motion support.
- CW-AUTH-01 and backend unchanged. Static QA and TSX parse passed; full build and live React browser verification pending (dependencies unavailable in offline npm cache).

### Original editorial redesign
CW-AUTH-02–05: replaced raster artwork with independent SVG scenes, responsive layout and CSS motion. Existing navigation and splash unchanged. Static checks only.

## Heritage welcome revision
CW-AUTH-02: approved third reference; separate live controls and cropped illustration asset. CW-AUTH-03–05: coordinated typography and palette; existing slide artwork and navigation retained. Splash and backend unchanged.

### CW-AUTH-02 — Cobalt Community revision
Approved community reference: docs/approved-community-reference.webp. Minimal branding, tagline, expandable business login, single artwork crop, existing public sign-in and onboarding actions. Browser/integration verification pending.

### CW-AUTH-02 — responsive polish
Replaced static feature row with rotating blur/fade spotlight; no dots or pause controls. Reduced-motion and keyboard focus stop rotation. Refined mobile sizing and spacing. Existing artwork and authentication routes retained. Browser/build verification pending.

- CW-AUTH-02: desktop header clearance, viewport-aware hero typography, outlined sign-in button; mobile composition retained.

### Shared authentication theme
Customer and business login/registration and restricted admin login now share the Cobalt Auth form, decorations, floating labels and interactive Kulhad mascot. Admin registration remains unavailable. Static QA and TSX syntax checked; browser and backend integration not verified.

### Direct business login update
CW-AUTH-08 intermediate entry retired; welcome business icon opens CW-AUTH-09 directly. Legacy /business resolves to login for signed-out users. Back returns to welcome; registration remains linked. Verification gate unchanged.

### Business verification update
CW-02: four profile fields; CW-03: persisted cover, private identity image, address, optional registration image; submit gated on server checks. Existing account authentication remains required. CW-04–06 existing review/approval gate retained. Existing pending applications without identity image require rejection/resubmission. Private documents reuse existing business_images slots; no schema migration. Browser/MySQL integration not tested. Identity document encryption at rest and retention policy must be configured before production.

CW-02–05: responsive cobalt onboarding shell, progress sidebar, document preview/previous, pending status and verified welcome styling. Existing API and database schema unchanged. Browser and live MySQL tests pending.

### CW-04 — Centered application tracking correction
Replaced the pending-state sidebar layout with ReviewTracking (centered responsive card, existing mascot, four-stage tracker, live status refresh, submitted-document receipt summary, support and logout). Existing approval and welcome routing retained. TSX transpilation checked; browser and live MySQL tests pending.
