# NEXCHAT ↔ NEXCLOUD integration

This bridge is intentionally optional. NEXCHAT authentication, Supabase data,
Realtime, and WebRTC signaling continue to use their existing paths.

## Configure

Set the following environment variable on the NEXCHAT Node.js host only after
the NEXCLOUD control plane has actually been deployed:

`NEXCLOUD_CONTROL_PLANE_URL=https://your-real-nexcloud-host.example`

The value must be a public HTTPS origin (no path, query, fragment, username,
or password). Plain HTTP is accepted only for localhost development.

If the variable is absent, the bridge reports "not configured" and performs
no outbound request. No secret is needed for the read-only status endpoints.

## Endpoint

- `GET /api/nexcloud/status` — NEXCHAT's same-origin, read-only status view.
- The bridge requests only `/health`, `/v1/status`, and `/v1/region`.
- Requests use GET, reject redirects, and have a short timeout.
- Upstream error details and credentials are never returned to browsers.
- The response distinguishes "not configured", "configured but unreachable",
  and "connected". Connected means the control-plane API answered; it does
  not prove a TURN relay, storage service, or physical Korea server is online.

## Test

Run `npm test` in the repository root. The bridge tests use mocked responses
and do not require a deployed NEXCLOUD host or paid service.
