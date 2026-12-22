# NEXCLOUD private file storage (NEX DATA foundation)

This is the first NEX DATA storage adapter, using the existing NEXCHAT Supabase
project's Storage service. It is **not yet an independent NEXCLOUD storage
network** and does not create a Korean storage region.

## Security model

- Private bucket: `nexcloud-files`.
- Maximum object size: 25 MiB.
- Every object path begins with the authenticated user's UUID:
  `<auth-user-uuid>/<timestamp>-<safe-file-name>`.
- RLS allows an authenticated user to list, download, upload, and delete only
  objects inside their own UUID folder.
- The browser uses the project's publishable key and the current user's JWT.
- No service-role or secret key is sent to the browser.
- The dashboard uses the same-origin NEXCHAT sessionStorage session. Open
  `/nexcloud/` in the same browser tab after signing into NEXCHAT.
- The dashboard Content Security Policy explicitly permits only the pinned
  Supabase SDK CDN and this project's HTTPS/WebSocket endpoints.
- The drive reacts to NEXCHAT sign-out and locks its controls immediately.

## Setup

The SQL in `setup.sql` creates the private bucket and idempotent object policies.
It has **not** been applied to the live Supabase project. Review it and check
the project's Storage quota before applying. Do not enable paid resources or
disable usage safeguards.

## Current feature behavior

The dashboard can upload, list (100 items per page with load-more), download
via short-lived signed URLs, and delete the signed-in user's own files after the
bucket exists. Object names include a unique upload ID to avoid accidental
same-name collisions. Failed upload/delete attempts retain their error message
instead of being overwritten by a later list refresh. It refuses to use the
bucket if the user is not authenticated. The UI reports a setup-needed state if
the bucket is not yet provisioned.

Supabase is the underlying storage provider in this phase. Free-plan quotas and
provider availability still apply; this does not guarantee unlimited or
permanently free storage. A later phase can add a provider-neutral object
storage adapter and a real Korea-hosted storage node.
