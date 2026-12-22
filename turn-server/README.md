# NEXCHAT TURN relay (Coturn)

This directory contains the self-hosted TURN relay configuration. TURN is a
media relay for WebRTC; it is not the signaling service and it is not an HTTP
web app. Render web services and Supabase Edge Functions cannot host Coturn's
public UDP relay sockets.

## Current implementation boundary

- Coturn configuration is prepared in Docker Compose.
- The Supabase `webrtc-ice` Edge Function source is kept in
  `supabase/functions/webrtc-ice/index.ts`; it authenticates the caller,
  checks room membership, and issues short-lived Coturn REST credentials.
- No TURN host is provisioned or running yet. The service is not considered
  online until a real host is configured and tested from separate networks.

## Host requirements

- Linux host or VM with Docker Engine and Docker Compose.
- Publicly reachable address and inbound UDP support.
- Inbound UDP and TCP 3478 for TURN allocation.
- Inbound UDP 49160-49200 for relayed media.
- Network/provider policy that permits this traffic.
- A long random shared secret stored only in local `.env` and Supabase
  Edge Function secrets.

The Compose service uses host networking. Do not disable the host firewall,
open unrelated ports, or expose the Docker API. The container drops Linux
capabilities, uses a read-only root filesystem, and has no-new-privileges
enabled.

## Local preparation (does not create a server)

1. Copy `.env.example` to `.env`.
2. Generate a long random secret locally and set `TURN_SHARED_SECRET`.
3. Set `TURN_REALM` to a stable domain or identifier.
4. Review the firewall requirements with a trusted adult and the host provider.
5. Only on a suitable Linux host, start with `docker compose up -d`.

Never put `.env`, credentials, or private keys in GitHub or chat. Do not expose
a home network's public address without adult help and an understanding of ISP
and router restrictions.

## Supabase Edge Function configuration

Set these as server-side secrets for `webrtc-ice`:

- `TURN_SHARED_SECRET`: exactly the same secret as Coturn's `.env`.
- `TURN_URLS`: comma-separated public URLs, e.g.
  `turn:turn.example.net:3478?transport=udp,turn:turn.example.net:3478?transport=tcp`.
- `TURN_CREDENTIAL_TTL`: optional lifetime in seconds; defaults to 3600.

The Edge Function validates TURN URLs, verifies the Supabase user, checks
membership in the requested room, and returns only temporary credentials.
The shared secret must never be sent to the browser.

## Verification

From the repository root, run:

```sh
npm test
```

This checks the repository's TURN configuration contract and NEXCLOUD bridge
tests. It does not prove that a public relay is reachable. A real verification
still requires a provisioned host and two devices on different networks.

## Cost and deployment status

Coturn software is open source, but hosting, public IPs, and media bandwidth
may cost money. No paid host is provisioned by this repository change. A
successful GitHub test is not a live TURN deployment.
