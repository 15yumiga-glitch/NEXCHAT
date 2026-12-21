# NEXCHAT TURN server (coturn)

This folder contains the self-hosted TURN relay configuration for NEXCHAT.
It is not a web service and must run on a machine with a publicly reachable
network address and inbound UDP support. Render web services and Supabase Edge
Functions are not TURN hosts.

## Requirements

- A Linux host or VM that can run Docker Compose.
- A public IPv4 address (or a correctly configured public network path).
- Inbound UDP and TCP port 3478.
- Inbound UDP ports 49160-49200 for relayed media.
- A long random shared secret. Never commit `.env` or share the secret in chat.

The included compose file uses host networking, which is intended for a Linux
host. The firewall/router must allow only the required ports above. Do not
disable the firewall or expose the Docker API.

## Configure and start

1. Copy `.env.example` to `.env`.
2. Replace `TURN_SHARED_SECRET` with a long random secret generated locally.
3. Set `TURN_REALM` to a domain or stable identifier for this TURN server.
4. Open UDP and TCP 3478, plus UDP 49160-49200, on the host firewall.
5. Start it from this directory:

   ```bash
   docker compose up -d
   docker compose logs -f coturn
   ```

If the host is behind NAT, configure coturn's `--external-ip=PUBLIC_IP/PRIVATE_IP`
option and forward the same ports to the host. A public cloud VM with a directly
assigned public IP is usually simpler. Do not publish a home IP address without
a trusted adult's help and an understanding of the router/ISP restrictions.

## Connect Supabase

Set these server-side secrets for the existing `webrtc-ice` Edge Function:

- `TURN_SHARED_SECRET`: exactly the same value as in this server's `.env`.
- `TURN_URLS`: comma-separated URLs, for example:
  `turn:YOUR_PUBLIC_IP:3478?transport=udp,turn:YOUR_PUBLIC_IP:3478?transport=tcp`
- `TURN_CREDENTIAL_TTL`: optional; defaults to 3600 seconds.

Do not put the shared secret in frontend code, GitHub, or a public environment
variable. The Edge Function generates short-lived TURN credentials.

## Important status

Committing these files does not start a TURN server. A host, firewall rules,
Supabase secrets, and real-device tests on different networks are still
required. TURN relays traffic and can consume significant bandwidth; free
software does not make hosting or bandwidth automatically free.
