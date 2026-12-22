# NEXCLOUD — Korea-first cloud foundation

NEXCLOUD is the planned infrastructure layer for NEXCHAT, starting with South
Korea (region identifier: `kr-seoul`). This repository currently contains a
small development control plane, not a provisioned cloud region.

## Control plane

Located in `control-plane/`. It uses only Node.js built-in modules. When running
inside NEXCHAT, the same process mounts it at `/nexcloud/`, so no second web
service is needed for the development console.

- Standalone: `/`, `/app.js`, `/styles.css`, `/health`, `/ready`, `/v1/region`, `/v1/status`.
- Embedded in NEXCHAT: `/nexcloud/`, `/nexcloud/health`, `/nexcloud/ready`, `/nexcloud/v1/region`, `/nexcloud/v1/status`.
- NEXCHAT also exposes `/api/nexcloud/status` for the in-app status panel.
- Dashboard assets use relative paths and are served from a fixed allowlist.
- Unknown routes return JSON 404; non-GET methods return JSON 405.
- Dashboard assets are served from a fixed allowlist with a restrictive CSP.
- API contract: `control-plane/openapi.yaml`.

Run locally:

```sh
cd nexcloud/control-plane
npm test
npm start
```

Default port: 8787. Hosting can set `PORT` and `NEXCLOUD_REGION`.
The built-in test runner requires Node.js 20 or newer and no third-party
packages.

## Service status meanings

- `available`: only the control-plane process itself is responding.
- `not-configured`: required settings are absent.
- `configured-not-verified`: settings are present, but real connectivity and
  service health have not been tested.

The status endpoint never returns secret values. A configured dependency is
not automatically considered online.

The implementation plan and current blockers are tracked in [ROADMAP.md](./ROADMAP.md).

## Planned architecture

- **Control plane**: health checks, region metadata, and later service discovery.
- **NEX TURN**: Coturn relay for WebRTC media.
- **NEX DATA**: durable chat/file storage.
- **NEX SECURITY**: authentication and short-lived service credentials.

## Honest deployment status

A region label is metadata, not proof of a Korean server. A real Korea region
requires a server physically/network-located in Korea, public reachability,
firewall rules, monitoring, and an operator responsible for availability and
bandwidth costs.

The existing repository `/turn-server` folder contains Coturn configuration.
It still needs a suitable public host with inbound UDP/TCP. An HTTP-only app
host cannot replace that network requirement.

## Cost and safety rules

- Keep development on existing free resources.
- Do not enable paid services or enter payment details as part of development.
- Any future billable infrastructure requires explicit approval and guardian
  involvement.
- Never commit API keys, TURN shared secrets, passwords, or private keys.
- Do not expose database administration or Docker control endpoints publicly.
