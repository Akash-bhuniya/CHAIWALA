# Phase 1 — installation and manual verification
Back up MySQL and the existing project first. Copy your existing local backend environment and secret configuration and uploads into the new project (not included in archive). Stop both servers. From backend run `py -m flask --app app phase1-migrate`, then `py app.py`. From project root run `npm ci` and `npm run dev`. Migration adds columns and a reaction table without dropping existing records; rerunnable. Old comments have no historical timestamp. Deleting a parent preserves replies as root comments.

Manual checks (two public accounts and one approved business):
- [ ] Create root comment and nested replies; expand/collapse, refresh, verify persistence.
- [ ] Edit/delete own comment; reject another user's edit/delete.
- [ ] Cheer/uncheer, repeat requests, verify count and notification.
- [ ] Post owner pin/unpin root; non-owner forbidden.
- [ ] Mention valid username in new comment; verify recipient notification, no self notification.
- [ ] Comment author and mention links, Cheers list avatars and profile links.
- [ ] Follow/unfollow, private requests and blocked user access.
- [ ] Reply/mention/comment Cheer notification; unread header count updates within 15 seconds; mark read.
- [ ] Existing Adda, Sips, Moments, Collection, Bento profile and business/admin flows unchanged.
- [ ] Mobile/desktop, dark mode, refresh, network error handling.

Limitations: no live MySQL/browser test in this environment. Notifications open the post, not the exact comment; mention autocomplete and notifications on edited mentions are not implemented. Comment list capped at 500; historical timestamps unknown. Phase 2 untouched. Python compilation and TS syntax checks only, not full build.
