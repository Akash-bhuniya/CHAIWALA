# Layout and synchronization increment
- CW-01–05: gate uses centered flex layout rather than dashboard two-column grid.
- CW-06–09: wider desktop content; shared logo endpoint falls back to uploaded shop front; dashboard, header, shop cover and menu thumbnails use actual images.
- CW-10–11: upload returns Pending; business creation returns to Manage Posts with All selected. Admin moderation remains mandatory; private public accounts remain private. Feed, Sips and Explore refresh every 15 seconds; Explore includes Moments in default trending. Shop list reloads on navigation.
- Public feed uses business shop name and avatar; Explore uses shared shop photo and cover. No demo records or schema changes.
- Static QA and TSX syntax checks only. Full build, live database, browser and multi-account E2E not run. Existing feed cap 100, Local Sips, privacy settings and other tracker gaps remain. Existing uploads directory and database must be preserved. Existing approved businesses without any photo must upload one.
