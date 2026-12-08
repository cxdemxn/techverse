# TechVerse brand theme

All three products inherit the palette from `shared/web/tokens.css`.

| Role | Light (default) | Dark |
| --- | --- | --- |
| Background | #FAFAF7 | #111318 |
| Cards/surface | #FFFFFF | #1C2026 |
| Primary text | #171717 | #F7F5F0 |
| Accent | #A65D0B | #F0AD50 |

`theme.js` applies the saved preference before styles paint. The bottom-right theme switch persists across products and synchronizes between tabs. New visitors start in light mode. `theme.css` adapts component surfaces, buttons, charts, forms, and status badges. The original company artwork is preserved on its black ground so its highlights remain visible in both themes.

Styles use versioned URLs and network-first service-worker fetching to prevent stale branding. Offline caching never includes private API data. Increment the asset version when changing the theme for existing installations.
