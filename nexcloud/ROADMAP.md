# NEXCLOUD roadmap

NEXCLOUD is being built as a Korea-first infrastructure layer for NEXCHAT.
The initial constraint is **zero additional spending**. Do not activate a
billable resource while working through this roadmap.

## Phase 0 — Development foundation

- [x] Create the isolated control-plane starter.
- [x] Add process health and readiness endpoints.
- [x] Add Korea-only region metadata.
- [x] Add dependency configuration status without returning secrets.
- [x] Build a responsive console with system summary, service cards, region information, and automatic refresh.
- [x] Add an OpenAPI contract and automated tests.
- [x] Add GitHub Actions validation workflow.

## Phase 1 — Connect NEXCHAT to NEXCLOUD

- [x] Mount the NEXCLOUD control plane inside the existing NEXCHAT Node.js service.
- [x] Add a same-origin, read-only NEXCHAT status endpoint and settings panel.
- [x] Add a local loopback bridge with strict URL validation, short timeouts, and redirect rejection.
- [x] Keep authentication, Supabase data, Realtime, and WebRTC paths unchanged.
- [ ] Deploy the reviewed feature branch and verify the panel on the live NEXCHAT site.
- [ ] Test login, room creation, messaging, and reconnect behavior after deployment.

## Phase 2 — NEX DATA

- [x] Design a private NEX DATA object bucket with user-folder RLS isolation.
- [x] Build the dashboard file manager for upload, listing, short-lived download links, and deletion.
- [x] Allow the pinned Supabase SDK and project API/WebSocket endpoints through a strict dashboard CSP.
- [x] Synchronize drive access with NEXCHAT sign-in/sign-out events.
- [x] Preserve operation errors and show actionable upload, permission, and network feedback.
- [x] Add paginated file listing (100 items per page) and collision-resistant object names.
- [x] Apply and verify the private Storage bucket and per-user RLS policies.
- [x] Add independent NEXCLOUD email/password login, account creation, and sign-out.
- [x] Isolate NEXCLOUD browser sessions from NEXCHAT sessionStorage.
- [ ] Add the final standalone website URL to Supabase Auth Redirect URLs after Render assigns it.
- [ ] Verify the file manager using two separate test accounts to confirm cross-account isolation.
- [ ] Map existing NEXCHAT chat and room data before changing schemas.
- [ ] Use the existing Supabase project and free allowance where possible.
- [ ] Design row-level security around room membership and ownership.
- [ ] Verify persistence and access rules before moving live traffic.

## Phase 3 — NEX TURN

- [x] Restrict Edge Function browser origins with an explicit CORS allow-list.
- [x] Limit credential requests to small JSON payloads and validate TURN URLs.
- [x] Add automated Deno tests for origin policy, payload limits, and relay URL validation.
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

The current control plane, standalone login, and private-drive client are development code in the GitHub feature branch. The private Storage bucket and RLS policies are applied to the existing Supabase project. The standalone website is not deployed, and the kr-seoul value is a region label only. There is
no NEXCLOUD-owned Korean server, active TURN relay, or independent cloud storage
service yet.

Existing free services may be useful for development, but they do not
automatically provide a Korea-based UDP relay or a production edge network.
