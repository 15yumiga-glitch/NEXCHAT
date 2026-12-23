# NEX SERVER

NEX SERVER is the NEXCLOUD background job runner. It polls a durable Supabase
Postgres queue and processes only explicitly supported job kinds. It never
runs arbitrary shell commands or accepts executable code from clients.

## Job types
- `health_check`: verifies the worker loop and returns a timestamp.
- `ai_training_cycle`: runs one bounded NEX AI training cycle using only the
  approved dataset manifest under `nexcloud/ai-core/data/approved`. A cycle
  is limited to 1–100 steps. It requires the AI core's PyTorch dependency and
  an already prepared tokenizer plus approved, licensed corpus.

## Setup
1. Apply `../jobs/setup.sql` to the NEXCLOUD Supabase project.
2. Configure `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` as encrypted
   worker environment variables. Never expose the service-role key to browsers.
3. Deploy this directory as a Render Background Worker, not a web service.
4. The worker polls every 5 seconds by default and handles SIGTERM cleanly.

## Queue security
Only the server-side service role can enqueue, claim, complete, or fail jobs.
The queue table has RLS enabled and no grants to anon/authenticated. Claims use
Postgres `FOR UPDATE SKIP LOCKED`, so multiple workers do not claim the same job.
Failures are retried with bounded backoff and then marked failed.

## Honest deployment status
This repository contains the worker and queue schema. It is not online until
the SQL is applied, secrets are configured, and a worker host is deployed.
Render Background Workers require a paid instance plan; no service is created
or billed by these files alone.
