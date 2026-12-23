# NEXCLOUD

Personal cloud dashboard and control-plane starter.

## Run locally

```bash
cd nexcloud
NEX_DATA_TOKEN="set-a-long-random-secret" npm start
``

Open http://localhost:3000.

## Render deployment

Create a Web Service from this GitHub repository:

- Repository: `15yumiga-glitch/NEXCHAT`
- Branch: `main`
- Root Directory: `nexcloud`
- Runtime: `Node`
- Build Command: `npm install`
- Start Command: `npm start`
- Health Check Path: `/api/health`

Set the following environment variables in Render:

- `NEX_DATA_TOKEN`: a long, unique secret generated privately; do not commit it or share it in chat.
- `NEX_DATA_DIR`: `/var/data/nex-data` when a persistent disk is mounted at `/var/data`.

**Important:** NEX DATA writes files to `NEX_DATA_DIR` (default: `nexcloud/data`). Render's ordinary service filesystem is ephemeral. To retain uploaded files across deploys/restarts, attach a persistent disk and set `NEX_DATA_DIR` to its mount path. Persistent disks may require a paid Render plan; do not assume the free plan provides durable disk storage.

## API

- `GET /api/health` — service health.
- `GET /api/control/overview` — configured service endpoints.
- `GET /api/data/files` — list files.
- `PUT /api/data/files?name=filename` — upload raw file bytes (maximum 25 MB).
- `GET /api/data/files/:id/download` — download a file.
- `DELETE /api/data/files/:id` — delete a file.

All NEX DATA routes require `Authorization: Bearer <NEX_DATA_TOKEN>`.

## Service endpoint configuration

Optional NEX CONTROL environment variable names: `NEX_DATA_URL`, `NEX_SERVER_URL`, `NEX_AI_URL`, `NEX_SIGNAL_URL`, and `NEX_TURN_URL`. A configured URL is not proof that a service is reachable.

## Current implementation

- Responsive dashboard and NEX CONTROL overview.
- Token-protected NEX DATA upload, list, download, and delete API.
- Local filesystem storage with configurable data directory.
- Browser token is held in page memory only and is not saved to local storage.

NEX SERVER, NEX AI, NEX SIGNAL, and NEX TURN still need their actual service implementations. NEX DATA has not yet been deployed or tested against a Render persistent disk.
