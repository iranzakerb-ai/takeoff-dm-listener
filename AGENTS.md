# TakeOff DM Listener — Agent Rules

Before changing worker behavior, ingestion, media extraction, HTTP clients, integrations, secrets or deployment configuration, read the canonical Engine governance:

- `https://github.com/iranzakerb-ai/takeoff-virality-engine/blob/main/AGENT_LOCKS.md`
- `https://github.com/iranzakerb-ai/takeoff-virality-engine/blob/main/docs/APIFY_PROHIBITION.md`

**Absolute rule:** Apify is completely prohibited across all TAKEOFF repositories. Never install, import, call, configure, authenticate to, or use Apify as a primary source, fallback, optional provider, test fixture, Actor or data service. Never add Apify credentials, Actor IDs or secrets to code, CI/CD, environment files or server configuration.

If a feature appears to require Apify, remove or disable that dependency and report the limitation. Do not silently substitute another paid scraper. Preserve only independently approved sources and existing API contracts. Any active Apify dependency is a P0 policy violation and release blocker.
