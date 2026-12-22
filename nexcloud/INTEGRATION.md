# NEXCHAT ↔ NEXCLOUD integration

NEXCLOUD's read-only control plane is mounted inside the existing NEXCHAT
Node.js service at `/nexcloud`. This reuses the current web host and does not
create another paid service or require a separate deployment.

## Endpoints

- `GET /nexcloud/` — NEXCLOUD status dashboard.
- `GET /nexcloud/health` — control-plane liveness.
- `GET /nexcloud/ready` — control-plane readiness.
- `GET /nexcloud/v1/region` — Korea target-region metadata.
- `GET /nexcloud/v1/status` — dependency configuration states.
- `GET /api/nexcloud/status` — NEXCHAT's same-origin status panel API.

The NEXCHAT server calls the mounted control plane through loopback by default.
To point it at a separately deployed public control plane later, set
`NEXCLOUD_CONTROL_PLANE_URL` to a public HTTPS origin or the `/nexcloud`
base path. Do not include credentials, query strings, or fragments.

The bridge requests only the three read-only GET endpoints, rejects redirects,
and uses short timeouts. Upstream errors and credentials are never returned to
browsers.

## Important limits

Mounting the control plane in NEXCHAT is a zero-additional-host development
integration. It does **not** mean the existing web host is physically in
South Korea. The `kr-seoul` value is a target-region label, not proof of a
Korean server. TURN relay, durable cloud storage, and a real Korea network node
remain separate work.

## Test

Run `npm test` in the repository root. The tests use mock responses and a
local in-process control-plane server; no paid service is needed.
