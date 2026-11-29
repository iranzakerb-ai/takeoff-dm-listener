# TakeOff DM Listener — Agent Rules

Before changing worker behavior, ingestion, media extraction, HTTP clients, integrations, secrets or deployment configuration, read the canonical Engine governance:

- `https://github.com/iranzakerb-ai/takeoff-virality-engine/blob/main/AGENT_LOCKS.md`
- `https://github.com/iranzakerb-ai/takeoff-virality-engine/blob/main/docs/APIFY_PROHIBITION.md`

**Absolute rule:** Apify is completely prohibited across all TAKEOFF repositories. Never install, import, call, configure, authenticate to, or use Apify as a primary source, fallback, optional provider, test fixture, Actor or data service. Never add Apify credentials, Actor IDs or secrets to code, CI/CD, environment files or server configuration.

If a feature appears to require Apify, remove or disable that dependency and report the limitation. Do not silently substitute another paid scraper. Preserve only independently approved sources and existing API contracts. Any active Apify dependency is a P0 policy violation and release blocker.

## Phone OTP only / no guest authentication — OWNER-LOCKED

Follow the canonical Engine `AGENT_LOCKS.md` Section 8 and `docs/PHONE_OTP_AUTH_ONLY.md`. No TAKEOFF human user may receive a guest/anonymous account or session. Any user-facing login or session must originate from server-verified mobile-number OTP; do not add guest mode, anonymous sign-in, guest tokens or guest fallback. Internal machine-to-machine worker authentication is a separate service identity and must never impersonate a human user or create a guest session. Any user-facing auth exception is a P0 policy violation.
