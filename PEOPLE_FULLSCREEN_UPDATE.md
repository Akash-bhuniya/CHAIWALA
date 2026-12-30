Discover People fullscreen update
Base: CHAIWALA-Discover-People-Redesign.zip.
Changes: src/PublicApp.tsx adds a People-specific layout scope; src/People.tsx reuses the original login KulhadMascot component; src/people.css hides surrounding navigation, adds a sticky local back header, responsive spacing and mascot positioning. Existing discovery and follow APIs are retained. No migration.
Checks: TSX transpilation syntax and Python AST parsing passed. Full dependency build, browser and live MySQL integration were not run. Existing API returns at most 50 people per query; existing profile detail remains a summary. Admin session 404 is outside this update.
