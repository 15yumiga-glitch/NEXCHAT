# NEXCLOUD roadmap

NEXCLOUD is being built as a Korea-first infrastructure layer for NEXCHAT.
The initial constraint is **zero additional spending**. Do not activate a
billable resource while working through this roadmap.

## Phase 0 — Development foundation

- [x] Create the isolated control-plane starter.
- [x] Add process health and readiness endpoints.
- [x] Add Korea-only region metadata.
- [x] Add dependency configuration status without returning secrets.
- [x] Add a responsive status dashboard with automatic refresh.
- [x] Add an OpenAPI contract and automated tests.
- [x] Run the test suite in GitHub Actions.

## Phase 1 — Connect NEXCHAT to NEXCLOUD

- [ ] Decide which NEXCHAT requests should use the NEXCLOUD gateway.
- [ ] Add a configurable API base URL with a safe fallback.
- [ ] Test login, room creation, messaging, and reconnect behavior.
- [ ] Keep the existing NEXCHAT production path unchanged until tests pass.

## Phase 2 — NEX DATA

- [ ] Map existing NEXCHAT chat and room data before changing schemas.
- [ ] Use the existing Supabase project and free allowance where possible.
- [ ] Design row-level security around room membership and ownership.
- [ ] Verify persistence and access rules before moving live traffic.

## Phase 3 — NEX TURN

- [ ] Find a host that supports public inbound UDP and TCP.
- [ ] Confirm monthly traffic limits and overage behavior.
- [ ] Configure Coturn and short-lived credentials.
- [ ] Test calls between devices on different networks.
- [ ] Do not use an unknown public TURN relay for private conversations.

## Phase 4 — Korea network node

- [ ] Confirm a real host is located in South Korea.
- [ ] Verify public reachability, firewall rules, and bandwidth limits.
- [ ] Add monitoring and a safe restart procedure.
- [ ] Only call this a Korea region after the host is actually operating.

## Current reality

The current control plane is development code in the GitHub feature branch.
It is not deployed, and the kr-seoul value is a region label only. There is
no NEXCLOUD-owned Korean server, active TURN relay, or independent cloud storage
service yet.

Existing free services may be useful for development, but they do not
automatically provide a Korea-based UDP relay or a production edge network.
