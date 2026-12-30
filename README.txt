Replace backend/business_extra.py in your Phase 3 project. Stop and restart Flask. Check the running module with: py -c "import business_extra; print(business_extra.__file__); print(business_extra.valid_image_slot('highlight-1798001556143'))"
Expected True. No migration. The Phase 3 archive already accepted this slot, so an older running backend is a likely cause.
