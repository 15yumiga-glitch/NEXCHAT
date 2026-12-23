-- NEX SERVER durable job queue. Apply once to the existing Supabase project.
create table if not exists public.nexcloud_jobs (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('health_check', 'ai_training_cycle')),
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'queued' check (status in ('queued','processing','succeeded','failed')),
  attempts integer not null default 0 check (attempts >= 0),
  max_attempts integer not null default 3 check (max_attempts between 1 and 5),
  available_at timestamptz not null default now(),
  worker_id text,
  locked_at timestamptz,
  result jsonb,
  last_error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists nexcloud_jobs_claim_idx
  on public.nexcloud_jobs (available_at, created_at)
  where status = 'queued';

alter table public.nexcloud_jobs enable row level security;
revoke all on public.nexcloud_jobs from anon, authenticated;
grant all on public.nexcloud_jobs to service_role;

create or replace function public.nexcloud_enqueue_job(p_kind text, p_payload jsonb default '{}'::jsonb)
returns uuid
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare new_id uuid;
begin
  if p_kind not in ('health_check', 'ai_training_cycle') then
    raise exception 'unsupported job kind';
  end if;
  if pg_column_size(coalesce(p_payload, '{}'::jsonb)) > 4096 then
    raise exception 'job payload too large';
  end if;
  insert into public.nexcloud_jobs(kind, payload)
  values (p_kind, coalesce(p_payload, '{}'::jsonb))
  returning id into new_id;
  return new_id;
end;
$$;

create or replace function public.nexcloud_claim_job(p_worker_id text)
returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare claimed public.nexcloud_jobs;
begin
  update public.nexcloud_jobs
    set status=case when attempts >= max_attempts then 'failed' else 'queued' end,
        worker_id=null, locked_at=null, available_at=now(), updated_at=now(),
        last_error=coalesce(last_error, 'Worker lease expired; job returned to queue.')
    where status='processing' and locked_at < now() - interval '45 minutes';
  if p_worker_id is null or length(p_worker_id) < 3 or length(p_worker_id) > 100 then
    raise exception 'invalid worker id';
  end if;
  select * into claimed
  from public.nexcloud_jobs
  where status = 'queued' and available_at <= now() and attempts < max_attempts
  order by available_at, created_at
  for update skip locked
  limit 1;
  if not found then return null; end if;
  update public.nexcloud_jobs
    set status='processing', attempts=attempts+1, worker_id=p_worker_id,
        locked_at=now(), updated_at=now()
    where id=claimed.id
    returning * into claimed;
  return to_jsonb(claimed);
end;
$$;

create or replace function public.nexcloud_complete_job(p_job_id uuid, p_worker_id text, p_result jsonb)
returns boolean
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare changed integer;
begin
  update public.nexcloud_jobs
  set status='succeeded', result=coalesce(p_result, '{}'::jsonb),
      worker_id=null, locked_at=null, updated_at=now(), last_error=null
  where id=p_job_id and status='processing' and worker_id=p_worker_id;
  get diagnostics changed = row_count;
  return changed = 1;
end;
$$;

create or replace function public.nexcloud_fail_job(p_job_id uuid, p_worker_id text, p_error text)
returns boolean
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare changed integer;
begin
  update public.nexcloud_jobs
  set status=case when attempts >= max_attempts then 'failed' else 'queued' end,
      available_at=now() + make_interval(secs => least(300, 5 * power(2, greatest(attempts-1,0))::integer)),
      worker_id=null, locked_at=null, updated_at=now(),
      last_error=left(coalesce(p_error, 'unknown error'), 3000)
  where id=p_job_id and status='processing' and worker_id=p_worker_id;
  get diagnostics changed = row_count;
  return changed = 1;
end;
$$;

revoke all on function public.nexcloud_enqueue_job(text,jsonb) from public, anon, authenticated;
revoke all on function public.nexcloud_claim_job(text) from public, anon, authenticated;
revoke all on function public.nexcloud_complete_job(uuid,text,jsonb) from public, anon, authenticated;
revoke all on function public.nexcloud_fail_job(uuid,text,text) from public, anon, authenticated;
grant execute on function public.nexcloud_enqueue_job(text,jsonb) to service_role;
grant execute on function public.nexcloud_claim_job(text) to service_role;
grant execute on function public.nexcloud_complete_job(uuid,text,jsonb) to service_role;
grant execute on function public.nexcloud_fail_job(uuid,text,text) to service_role;
