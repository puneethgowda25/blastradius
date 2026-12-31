# antislop gate, phase 2 page (2026-12-30)
Design read: developer tool for engineers, technical ring-map style, ENERGY 2 / RHYTHM 2 / MOTION 2.
How checked: [run] = headless Chromium on a test project, [code] = reading the source.

## Clicked
- Trace impact: disabled before a choice; shows loading, then the result [run]
- Account list, typed question + Enter: result or "pick an account" message [run]
- Evidence row: opens; keyboard focus highlights its node [run]
- Theme button: switches to light [run]
- Project list change: reloads accounts [code]
- No accounts, no current use, permission denied, server down: messages [code; 403 also tested in tests/test_web.py]

## Hard gate
R-02 pass (no em dash in page files) [run]. R-03 pass, 0px overflow at 375px [run].
R-17, R-18, R-28, R-36, R-38 pass: all data comes from the project; no claims or FAQ [code].
R-23 pass: no logo or images; text name only. R-24 pass: no nav. R-26 pass: see Clicked.
R-25 pass: lowest text contrast 5.6:1 light, 6.3:1 dark [run]. R-27 pass: loading, empty, error [code].
R-32 pass: native controls, visible focus [code, focus run]. R-33 pass. R-34 pass, both themes screenshotted [run].
R-35 pass with the [code] items above not clicked. R-37 pass: direction "modern, fancy, techie" from the user.
R-39 pass: labels, lang, title, reduced motion, pulse stops under 5s; no nav or footer since there is nothing to put in them.
R-40 pass: no images or third-party scripts; no speed figure measured.

## Purpose
Ring map: distance shows how critical. Cyan accent: the account and the main action.
Red, amber, grey: criticality only. Monospace: resource names. Dark/light: follows the system.
No gradients, glass, glow, badges or icons.

## Liveliness and quality
Focal point: the headline and map. Motif: rings. Radius: 12px panels, 8px controls.
Palette: neutrals, one accent, three status colours. Button text names its action.

## Sign-in page redesign (2026-12-31), scoped
R-02, R-17, R-38 pass: no em dash, no invented figures or names; the map is unlabelled decoration.
R-03 pass: 0px overflow at 375px. R-25 pass: same colour pairs as the main page. R-26, R-32 pass:
one link, reached by Tab with visible focus. R-39 pass: svg hidden from screen readers, pulse ends
after 4.4s and stops under reduced motion. Screenshots run in dark, light and phone widths.
Purpose: rings repeat the result map; monospace marks the three things you can check.
