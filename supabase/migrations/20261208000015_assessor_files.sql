-- Maricopa Assessor bulk files: the sales affidavit roll and the mobile home roll.
-- A sale keeps the affidavit's financing method when the file has one (cash, new loan, assumption, seller carryback).
-- Home counts are assessed mobile homes whose land parcel or situs address is a park parcel: an occupancy proxy.

alter table transactions add column if not exists financing text;
alter table transactions add column if not exists grantor text;
alter table transactions add column if not exists grantee text;
alter table transactions add column if not exists recording_number text;

create table if not exists park_home_counts (
  park_id     uuid not null references parks(id) on delete cascade,
  source      text not null,
  homes       int not null,
  matched_by  text not null,   -- parcel | address
  as_of       date not null,
  primary key (park_id, source)
);

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'authenticated')
     and exists (select 1 from pg_namespace where nspname = 'auth') then
    alter table park_home_counts enable row level security;
    drop policy if exists "team can read" on park_home_counts;
    create policy "team can read" on park_home_counts for select to authenticated using (true);
    grant select on park_home_counts to authenticated;
  end if;
end $$;
