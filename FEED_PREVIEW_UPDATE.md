# Feed preview and profile popup
- My Profile grid opens the existing PostPopup for both videos and photos, including Saved tab. No Sips navigation from this grid.
- Feed previews are muted, non-looping, stop at half duration or 15 seconds (whichever is shorter). Completed previews show Watch Full Sip and cannot resume automatically. Existing outer button opens the selected Sip and transfers preview time.
- Popup videos use native full-length controls and request autoplay; browsers may require pressing Play.
- No backend or database changes. Based on CHAIWALA-Inline-Feed-Popup.zip.
- Validation: changed TSX syntax parsed; ZIP integrity checked. Full dependency build, live browser and MySQL tests not performed.
