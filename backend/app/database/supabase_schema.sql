-- TradeMind AI Safe & Idempotent Supabase / PostgreSQL Migration (Username-Only Auth + Profiles)
-- Safe to run on fresh or existing Supabase projects (never drops tables or deletes data).

create table if not exists public.users (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null,
  email text not null unique,
  username text,
  role text not null default 'user' check (role in ('user', 'admin')),
  status text not null default 'active' check (status in ('active', 'suspended')),
  virtual_balance numeric(14,2) not null default 100000.00,
  realised_pnl numeric(14,2) not null default 0.00,
  preferences_json jsonb not null default '{"default_exchange":"NSE","default_horizon_days":5,"default_order_type":"MARKET","default_timeframe":"6mo","show_sma20":true,"show_ema20":true,"show_sma50":false}'::jsonb,
  last_login_at timestamptz,
  created_at timestamptz not null default now()
);

alter table public.users add column if not exists username text;
alter table public.users add column if not exists role text not null default 'user';
alter table public.users add column if not exists status text not null default 'active';
alter table public.users add column if not exists preferences_json jsonb not null default '{"default_exchange":"NSE","default_horizon_days":5,"default_order_type":"MARKET","default_timeframe":"6mo","show_sma20":true,"show_ema20":true,"show_sma50":false}'::jsonb;
alter table public.users add column if not exists last_login_at timestamptz;

-- Dedicated profiles table storing usernames, full names, internal auth mapping, and hashed recovery code
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  username text not null,
  full_name text not null,
  auth_email text not null unique,
  recovery_code_hash text,
  updated_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create unique index if not exists idx_profiles_username_lower on public.profiles (lower(username));

-- Safe backfill for any existing users rows created before profiles table existed
insert into public.profiles (id, username, full_name, auth_email, created_at)
select
  u.id,
  coalesce(
    nullif(lower(trim(u.username)), ''),
    lower(regexp_replace(split_part(u.email, '@', 1), '[^a-zA-Z0-9_.-]', '', 'g')) || '_' || substr(u.id::text, 1, 6)
  ),
  u.full_name,
  u.email,
  u.created_at
from public.users u
where not exists (select 1 from public.profiles p where p.id = u.id)
on conflict (id) do nothing;

update public.users u
set username = p.username
from public.profiles p
where u.id = p.id and (u.username is null or u.username = '');

create table if not exists public.holdings (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.users(id) on delete cascade,
  symbol text not null,
  quantity integer not null check (quantity > 0),
  average_price numeric(12,4) not null,
  stop_loss_price numeric(12,2),
  take_profit_price numeric(12,2),
  updated_at timestamptz not null default now(),
  unique (user_id, symbol)
);

alter table public.holdings add column if not exists stop_loss_price numeric(12,2);
alter table public.holdings add column if not exists take_profit_price numeric(12,2);

create table if not exists public.orders (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.users(id) on delete cascade,
  symbol text not null,
  side text not null check (side in ('BUY', 'SELL')),
  order_type text not null check (order_type in ('MARKET', 'LIMIT', 'STOP_LOSS', 'TAKE_PROFIT')),
  quantity integer not null check (quantity > 0),
  limit_price numeric(12,2),
  stop_loss_price numeric(12,2),
  take_profit_price numeric(12,2),
  executed_price numeric(12,2),
  status text not null check (status in ('PENDING', 'FILLED', 'CANCELLED', 'REJECTED')),
  rejection_reason text,
  data_source text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  filled_at timestamptz
);

create table if not exists public.transactions (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.users(id) on delete cascade,
  order_id bigint references public.orders(id) on delete set null,
  symbol text not null,
  side text not null check (side in ('BUY', 'SELL')),
  quantity integer not null,
  price numeric(12,2) not null,
  total_value numeric(14,2) not null,
  realised_pnl numeric(14,2) not null default 0.00,
  data_source text not null,
  executed_at timestamptz not null default now()
);

alter table public.transactions add column if not exists order_id bigint references public.orders(id) on delete set null;

create table if not exists public.watchlist (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.users(id) on delete cascade,
  symbol text not null,
  added_at timestamptz not null default now(),
  unique (user_id, symbol)
);

create table if not exists public.market_cache (
  symbol text primary key,
  payload_json jsonb not null,
  meta_json jsonb not null,
  fetched_at timestamptz not null
);

create table if not exists public.ai_predictions (
  id bigint generated always as identity primary key,
  user_id uuid references public.users(id) on delete cascade,
  symbol text not null,
  signal text not null check (signal in ('BUY', 'SELL', 'HOLD')),
  predicted_direction text not null,
  confidence numeric(5,2) not null,
  prob_up numeric(5,2) not null,
  prob_down numeric(5,2) not null,
  horizon_days integer not null,
  latest_close numeric(12,2) not null,
  as_of_date text not null,
  reasons_json jsonb not null,
  indicators_json jsonb not null,
  data_source text not null,
  freshness_status text not null,
  created_at timestamptz not null default now()
);

alter table public.ai_predictions add column if not exists user_id uuid references public.users(id) on delete cascade;

create table if not exists public.revoked_tokens (
  token_hash text primary key,
  expires_at timestamptz not null,
  revoked_at timestamptz not null default now()
);

-- Indexes
create index if not exists idx_orders_user_status on public.orders(user_id, status);
create index if not exists idx_transactions_user_id on public.transactions(user_id, id desc);
create index if not exists idx_ai_predictions_symbol_id on public.ai_predictions(symbol, id desc);
create index if not exists idx_ai_predictions_user_id on public.ai_predictions(user_id, id desc);
create index if not exists idx_revoked_tokens_expires on public.revoked_tokens(expires_at);

-- Helper to verify active admin role without exposing sensitive columns
create or replace function public.is_active_admin()
returns boolean
language sql
security definer
stable
set search_path = public
as $$
  select exists (
    select 1 from public.users
    where id = auth.uid() and role = 'admin' and status = 'active'
  );
$$;

-- Provision users + profiles + starter watchlist on auth.users signup
create or replace function public.handle_new_auth_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
declare
  derived_name text;
  derived_username text;
begin
  derived_name := coalesce(
    nullif(trim(new.raw_user_meta_data->>'full_name'), ''),
    'Trader'
  );
  derived_username := coalesce(
    nullif(lower(trim(new.raw_user_meta_data->>'username')), ''),
    'trader_' || substr(new.id::text, 1, 8)
  );

  insert into public.users (id, full_name, email, username, role, status, virtual_balance, realised_pnl)
  values (new.id, derived_name, lower(new.email), derived_username, 'user', 'active', 100000.00, 0.00)
  on conflict (id) do nothing;

  insert into public.profiles (id, username, full_name, auth_email)
  values (new.id, derived_username, derived_name, lower(new.email))
  on conflict (id) do nothing;

  insert into public.watchlist (user_id, symbol)
  values
    (new.id, 'RELIANCE.NS'),
    (new.id, 'TCS.NS'),
    (new.id, 'INFY.NS'),
    (new.id, 'HDFCBANK.NS')
  on conflict (user_id, symbol) do nothing;

  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_auth_user();

-- Prevent non-admin client JWTs from self-modifying role, status, or virtual_balance via PostgREST
create or replace function public.protect_user_sensitive_columns()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if auth.uid() is not null and not public.is_active_admin() then
    new.role := old.role;
    new.status := old.status;
    new.virtual_balance := old.virtual_balance;
    new.realised_pnl := old.realised_pnl;
  end if;
  return new;
end;
$$;

drop trigger if exists trg_protect_user_sensitive_columns on public.users;
create trigger trg_protect_user_sensitive_columns
  before update on public.users
  for each row execute function public.protect_user_sensitive_columns();

-- Enable Row Level Security (RLS) on all tables
alter table public.users enable row level security;
alter table public.profiles enable row level security;
alter table public.holdings enable row level security;
alter table public.orders enable row level security;
alter table public.transactions enable row level security;
alter table public.watchlist enable row level security;
alter table public.market_cache enable row level security;
alter table public.ai_predictions enable row level security;
alter table public.revoked_tokens enable row level security;

-- Idempotent RLS Policies
drop policy if exists "Users view own profile or admin views all" on public.users;
create policy "Users view own profile or admin views all"
  on public.users for select
  using (auth.uid() = id or public.is_active_admin());

drop policy if exists "Users update own profile or admin manages access" on public.users;
create policy "Users update own profile or admin manages access"
  on public.users for update
  using (auth.uid() = id or public.is_active_admin())
  with check (auth.uid() = id or public.is_active_admin());

drop policy if exists "Users insert own profile on signup" on public.users;
create policy "Users insert own profile on signup"
  on public.users for insert
  with check (auth.uid() = id);

drop policy if exists "Users view own profiles row or admin views all" on public.profiles;
create policy "Users view own profiles row or admin views all"
  on public.profiles for select
  using (auth.uid() = id or public.is_active_admin());

drop policy if exists "Users update own profiles row" on public.profiles;
create policy "Users update own profiles row"
  on public.profiles for update
  using (auth.uid() = id)
  with check (auth.uid() = id);

drop policy if exists "Users insert own profiles row" on public.profiles;
create policy "Users insert own profiles row"
  on public.profiles for insert
  with check (auth.uid() = id);

drop policy if exists "Users manage own holdings" on public.holdings;
create policy "Users manage own holdings" on public.holdings
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "Users manage own orders" on public.orders;
create policy "Users manage own orders" on public.orders
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "Users view own transactions" on public.transactions;
create policy "Users view own transactions" on public.transactions
  for select using (auth.uid() = user_id);

drop policy if exists "Users manage own watchlist" on public.watchlist;
create policy "Users manage own watchlist" on public.watchlist
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "Read market cache" on public.market_cache;
create policy "Read market cache" on public.market_cache
  for select using (true);

drop policy if exists "Users read own or public AI predictions" on public.ai_predictions;
create policy "Users read own or public AI predictions" on public.ai_predictions
  for select using (user_id is null or auth.uid() = user_id);

drop policy if exists "Users insert own AI predictions" on public.ai_predictions;
create policy "Users insert own AI predictions" on public.ai_predictions
  for insert with check (auth.uid() = user_id);
