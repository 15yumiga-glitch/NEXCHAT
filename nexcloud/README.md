# NEXCLOUD — Korea-first cloud foundation

NEXCLOUD is the planned infrastructure layer for NEXCHAT, starting with South
Korea (region identifier: `kr-seoul`).

## Initial architecture

- **Control plane**: health checks, region metadata, and later service discovery.
- **NEX TURN**: self-hosted Coturn relay for WebRTC media.
- **NEX DATA**: durable chat/file storage (to be implemented separately).
- **NEX SECURITY**: authentication and short-lived service credentials.

## What exists now

The control-plane starter is in `control-plane/`:

- `GET /health` — process health.
- `GET /v1/region` — reports the configured region and provisioning status.

Run locally:

```sh
cd nexcloud/control-plane
npm start
```

The default port is 8787. Set `PORT` and `NEXCLOUD_REGION` as environment
variables when hosting.

## Honest deployment status

This repository code is not itself a cloud region. A real Korea region requires
a server with a Korean network location, a public address, firewall rules,
monitoring, and an operator responsible for availability and bandwidth costs.
The region identifier is metadata only until such a host is provisioned.

The existing `/turn-server` directory contains the Coturn deployment
configuration. It still requires a suitable public host with inbound UDP/TCP.
A normal HTTP-only app host cannot replace that network requirement.

## Cost and safety rules

- Keep the project in development until hosting costs and bandwidth limits are
  known and explicitly approved by the account owner/guardian.
- Never commit API keys, TURN shared secrets, passwords, or private keys.
- Do not expose database administration or Docker control endpoints publicly.
- Start with one Korea-based test node; add redundancy only after measuring
  real usage and cost.
