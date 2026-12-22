# NEXCLOUD — Korea-first cloud foundation

NEXCLOUD is the planned infrastructure layer for NEXCHAT, starting with South
Korea (region identifier: `kr-seoul`). This repository currently contains a
small development control plane, not a provisioned cloud region.

## Control plane

Located in `control-plane/`. It uses only Node.js built-in modules.

- `GET /` — service status dashboard.
- `GET /app.js` and `GET /styles.css` — allowlisted dashboard assets.
- `GET /health` — process liveness.
- `GET /ready` — control-plane process readiness only.
- `GET /v1/region` — region metadata.
- `GET /v1/status` — dependency configuration states, without secrets.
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

The implementation plan and current blockers are tracked in [ROADMAP.md](./ROADMAP.md).\n\n## Planned architecture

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
