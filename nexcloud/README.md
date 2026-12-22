# NEXCLOUD — Korea-first cloud foundation

NEXCLOUD is the planned infrastructure layer for NEXCHAT, starting with South
Korea (region identifier: `kr-seoul`). This repository currently contains a
development control plane and responsive web console, not a provisioned cloud
region.

## Console

The console includes:
- System summary and last-checked time.
- Control-plane response status.
- Configuration status for TURN and storage dependencies.
- Korea target-region metadata.
- Automatic status refresh every 30 seconds while the page is visible.
- Responsive desktop and mobile layouts.

Open the dashboard at `/`. Its API is read-only and does not expose secret
values. A configured dependency is never described as verified connectivity.

## Open the dashboard as its own website

The control plane is a standalone Node.js web app in `control-plane/`.
It can be deployed as a separate Render Web Service using the repository-root
`render.yaml` Blueprint:

1. In Render, create a new Blueprint and select this GitHub repository.
2. Select the `feature/nexcloud-korea-foundation` branch while reviewing this
   draft, or use the branch after it is merged.
3. Review the proposed service name `nexcloud-console`, free plan, and Singapore
   hosting region before creating it.
4. Render will provide a separate `https://nexcloud-console.onrender.com`
   address after the service is created and deployed.

The Blueprint is configured with `autoDeploy: false`; future Git pushes do not
silently trigger deployment. A free Render web service may sleep when idle and
wake on a later request. Singapore is the nearest configured hosting option in
this Blueprint, **not South Korea**. `kr-seoul` remains a target-region label,
not a claim about physical server location.

This creates a separate website for the NEXCLOUD dashboard only. It does not
provision a TURN relay, database, or Korean cloud region. No service is created
until a user explicitly creates the Blueprint in Render.

## NEX DATA private drive

The standalone console now includes its own email/password sign-in, account creation, and sign-out flow using the existing Supabase Auth user pool. Its browser session is scoped to the NEXCLOUD website origin; it does not read or depend on NEXCHAT's sessionStorage. After login, the private file drive supports listing, uploading (up to 25 MiB per file), short-lived signed downloads, and deleting files in the signed-in user's own UUID folder. The browser uses only the publishable key and the user's JWT; it never uses a service-role key.

The private bucket and per-user RLS policies from `storage/setup.sql` have been applied to the live Supabase project and verified. Once the final Render URL exists, add that exact HTTPS URL to Supabase Authentication → URL Configuration → Redirect URLs so email-confirmation links return to NEXCLOUD. Supabase remains the underlying provider in this phase, with its own quotas and usage limits; this is not independent NEXCLOUD object storage or a Korean storage region.

## Control plane

Located in `control-plane/`. It uses only Node.js built-in modules. When
running inside NEXCHAT, the same process mounts it at `/nexcloud/`.

- Standalone: `/`, `/app.js`, `/styles.css`, `/health`, `/ready`, `/v1/region`, `/v1/status`.
- Embedded in NEXCHAT: `/nexcloud/`, `/nexcloud/health`, `/nexcloud/ready`, `/nexcloud/v1/region`, `/nexcloud/v1/status`.
- NEXCHAT also exposes `/api/nexcloud/status` for the in-app status panel.
- Dashboard assets use relative paths and are served from a fixed allowlist.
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

## Planned architecture

- **Control plane**: health checks, region metadata, and later service discovery.
- **NEX TURN**: Coturn relay for WebRTC media.
- **NEX DATA**: durable chat/file storage.
- **NEX SECURITY**: authentication and short-lived service credentials.

## Honest deployment status

The dashboard code is in a GitHub feature branch and is not deployed as a
separate website yet. A region label is metadata, not proof of a Korean server.
A real Korea region requires a server physically/network-located in Korea,
public reachability, firewall rules, monitoring, and an operator responsible
for availability and bandwidth costs.

The existing repository `/turn-server` folder contains Coturn configuration.
It still needs a suitable public host with inbound UDP/TCP. An HTTP-only app
host cannot replace that network requirement.

## Cost and safety rules

- Keep development on existing free resources.
- Do not activate billable resources or enter payment details as part of development.
- Any future billable infrastructure requires explicit approval and guardian
  involvement.
- Never commit API keys, TURN shared secrets, passwords, or private keys.
- Do not expose database administration or Docker control endpoints publicly.
