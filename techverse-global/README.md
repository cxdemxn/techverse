# techverse-global

This product has its own application entry point, styles, and scoped PWA shell. Shared UI primitives live in `../shared/web/`, and all persistent operations go through `../shared/api/`.

From the parent `techverse` directory, run `python3 -m shared.api.seed`, then `npm run dev`. Open http://localhost:8000/techverse-global/.

See the root README for individual demo accounts, permissions, tests, and deployment requirements. Do not serve this directory with a static-only server: its API-backed workflows require the shared server.
