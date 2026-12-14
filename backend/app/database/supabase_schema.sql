-- TradeMind AI Supabase / PostgreSQL Schema with Row Level Security (RLS)
-- Apply this migration when using Supabase Authentication & PostgreSQL persistence.

create table if not exists public.users (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null,
  email text not null unique,
  role text not null default 'user' check (role in ('user', 'admin')),
  status text not null default 'active' check (status in ('active', 'suspended')),
  virtual_balance numeric(14,2) not null default 100000.00,
  realised_pnl numeric(14,2) not null default 0.00,
  preferences_json jsonb not null default '{"default_exchange":"NSE","default_horizon_days":5,"default_order_type":"MARKET","default_timeframe":"6mo","show_sma20":true,"show_ema20":true,"show_sma50":false}'::jsonb,
  last_login_at timestamptz,
  created_at timestamptz not null default now()
);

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

-- Helper to verify active admin role without exposing sensitive columns
create or replace function public.is_active_admin()
returns boolean
language sql
security definer
stable
as $$
  select exists (
    select 1 from public.users
    where id = auth.uid() and role = 'admin' and status = 'active'
  );
$$;

-- Enable Row Level Security (RLS) on all tables
alter table public.users enable row level security;
alter table public.holdings enable row level security;
alter table public.orders enable row level security;
alter table public.transactions enable row level security;
alter table public.watchlist enable row level security;
alter table public.market_cache enable row level security;
alter table public.ai_predictions enable row level security;

-- User-scoped RLS policies (strict per-user isolation)
create policy "Users view own profile or admin views all"
  on public.users for select
  using (auth.uid() = id or public.is_active_admin());

create policy "Users update own profile or admin manages access"
  on public.users for update
  using (auth.uid() = id or public.is_active_admin())
  with check (auth.uid() = id or public.is_active_admin());

create policy "Users insert own profile on signup"
  on public.users for insert
  with check (auth.uid() = id);

create policy "Users manage own holdings" on public.holdings
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "Users manage own orders" on public.orders
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "Users view own transactions" on public.transactions
  for select using (auth.uid() = user_id);

create policy "Users manage own watchlist" on public.watchlist
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "Read market cache" on public.market_cache
  for select using (true);

create policy "Users read own or public AI predictions" on public.ai_predictions
  for select using (user_id is null or auth.uid() = user_id);

create policy "Users insert own AI predictions" on public.ai_predictions
  for insert with check (auth.uid() = user_id);
