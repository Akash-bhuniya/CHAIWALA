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
