# NEXCLOUD

Personal cloud dashboard and control-plane starter.

## Run locally

```bash
cd nexcloud
npm start
``

Open http://localhost:3000.

## Render deployment

Create a **Web Service** from this GitHub repository with:

- Repository: `15yumiga-glitch/NEXCHAT`
- Branch: `main`
- Root Directory: `nexcloud`
- Runtime: `Node`
- Build Command: `npm install`
- Start Command: `npm start`
- Health Check Path: `/api/health`
- Plan: Free (if available in your workspace)

The service root directory must be `nexcloud`; do not deploy the repository root as NEXCLOUD.

## API

- `GET /api/health` — NEXCLOUD process health and version.
- `GET /api/control/overview` — NEX CONTROL overview of configured service endpoints.

## Service endpoint configuration

NEX CONTROL reads these optional environment variable names. Set a value only when the corresponding service has a real reachable endpoint:

| Environment variable | Service |
| --- | --- |
| `NEX_DATA_URL` | NEX DATA |
| `NEX_SERVER_URL` | NEX SERVER |
| `NEX_AI_URL` | NEX AI |
| `NEX_SIGNAL_URL` | NEX SIGNAL |
| `NEX_TURN_URL` | NEX TURN |

The overview reports whether an endpoint is configured. It does **not** claim that the remote service is healthy or connected just because a URL is present.

## Current implementation

- Responsive NEXCLOUD dashboard.
- Node.js HTTP server and health endpoint.
- NEX CONTROL read-only service configuration overview.
- Safe static-file path handling and method checks.

NEX DATA, NEX SERVER, NEX AI, NEX SIGNAL, and NEX TURN still need their actual service implementations and integration tests. No file storage, job execution, AI inference, signaling, or TURN relay is claimed to be operational yet.
