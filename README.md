# chromatic-lead-safari

**Lead Safari** — a vertical-first lead finder you can play, built for the
ZoomInfo GTM.AI Build Contest.

Pick a business vertical, then a location. Every house in town is a real
company pulled from ZoomInfo. Knock on doors, ask the neighbors what's new,
and keep the leads you want to follow. The Field Guide has the full dossiers.

- **Play in the browser:** https://lead-safari.space.fast/
- **Field Guide (all 180 dossiers):** https://lead-safari.space.fast/guide/
- **Play it on a ModRetro Chromatic:** https://lead-safari.space.fast/chromatic/

## The ROM

`lead-safari.gbc` — 1 MiB, plays in any Game Boy Color emulator and on the
ModRetro Chromatic (via a flash cart such as EverDrive GB X-series or
EZ-Flash Junior: copy the file to the cart's microSD and launch it).

- All 30 packs baked in: 6 verticals x 5 locations, 180 real companies
- Original art, music, and code — no third-party IP
- SHA-256: `6709f065701e0548f075385ef43c13d1eb523886ad3a93132f5f0dbea53d7aff`

The cartridge opens on a moonlit street with **Two Knocks**, an eight-bar
chiptune: one pulse channel knocks and the other answers. Press **Start**,
then use the D-pad and **A** to pick a vertical and a location. Walk up to a
door and press **A** to talk. Choose **THANKS!** when you're ready for the
lead card; **SAVE LEAD** shows the QR code and adds the lead to your tally.

### Rebuild the cartridge polish

The original release was distributed as a ROM, not as a game project.
[`polish/`](polish/) contains the two editable indexed PNGs, the tracker
score, and the dialogue edits. To build from a checkout with the original
commit in its history (Python 3 with Pillow installed):

```sh
git show 14e1445:lead-safari.gbc > original.gbc
python3 polish/build.py original.gbc rebuilt.gbc
sha256sum rebuilt.gbc
```

The builder checks the input fingerprint and updates the cartridge checksum.
For art edits, keep each 8×8 tile within one four-color palette; the porch
shares its palette with other scenes, so keep its swatches unchanged.

Built by Mike "Demo" Demopoulos. Lead data from ZoomInfo (December 2026).
