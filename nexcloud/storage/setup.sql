-- NEXCLOUD private object storage foundation.
-- Review and apply manually only after confirming the project's storage quota.
-- Files are private and each authenticated user is restricted to their own UUID folder.

insert into storage.buckets (id, name, public, file_size_limit)
values ('nexcloud-files', 'nexcloud-files', false, 26214400)
on conflict (id) do update
set public = false,
    file_size_limit = 26214400;

do $$
begin
  if not exists (
    select 1 from pg_policies
    where schemaname = 'storage'
      and tablename = 'objects'
      and policyname = 'NEXCLOUD users can list and download their own files'
  ) then
    create policy "NEXCLOUD users can list and download their own files"
    on storage.objects
    for select
    to authenticated
    using (
      bucket_id = 'nexcloud-files'
      and (storage.foldername(name))[1] = (select auth.uid())::text
    );
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'storage'
      and tablename = 'objects'
      and policyname = 'NEXCLOUD users can upload into their own folder'
  ) then
    create policy "NEXCLOUD users can upload into their own folder"
    on storage.objects
    for insert
    to authenticated
    with check (
      bucket_id = 'nexcloud-files'
      and (storage.foldername(name))[1] = (select auth.uid())::text
    );
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'storage'
      and tablename = 'objects'
      and policyname = 'NEXCLOUD users can delete their own files'
  ) then
    create policy "NEXCLOUD users can delete their own files"
    on storage.objects
    for delete
    to authenticated
    using (
      bucket_id = 'nexcloud-files'
      and (storage.foldername(name))[1] = (select auth.uid())::text
    );
  end if;
end
$$;
