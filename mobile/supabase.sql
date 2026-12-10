-- JARVIS on your phone: the meeting point between the phone app (Vercel) and your PC.
-- Paste it in a new Supabase project (SQL editor) once. Tables are closed to everyone; the only door is
-- jarvis(secret, action, args), which checks one of two secrets: the app's server or your PC.
-- Then add the SHA-256 of each secret:  insert into jarvis_keys values ('server', '<sha256>'), ('pc', '<sha256>');

create extension if not exists pgcrypto with schema extensions;

create table if not exists jarvis_keys (role text primary key check (role in ('server', 'pc')), hash text not null);

create table if not exists conversations (
  id uuid primary key default gen_random_uuid(),
  title text,
  main boolean not null default false,          -- the one your orb shares on the PC
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists messages (
  id bigint generated always as identity primary key,
  conversation_id uuid not null references conversations(id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null,
  brain text,                                   -- 'pc' (your real agent) or 'cloud' (the pocket brain)
  created_at timestamptz not null default now()
);
create index if not exists messages_conv on messages (conversation_id, id);

create table if not exists jobs (                -- what the phone asks your PC
  id bigint generated always as identity primary key,
  conversation_id uuid references conversations(id) on delete cascade,   -- none for a button
  text text not null,
  voice boolean not null default false,
  kind text not null default 'chat',            -- 'chat' (your agent) or 'action' (a button: done by the bridge itself)
  params jsonb,
  status text not null default 'pending' check (status in ('pending', 'taken', 'done', 'error', 'expired')),
  reply text,
  created_at timestamptz not null default now(),
  taken_at timestamptz,
  done_at timestamptz
);
create index if not exists jobs_pending on jobs (status, id);

create table if not exists pc_status (id int primary key default 1 check (id = 1), last_seen timestamptz, info jsonb);

create table if not exists inbox (               -- what waits for the PC however long it's off: reminders, quick notes
  id bigint generated always as identity primary key,
  kind text not null,
  payload jsonb not null,
  created_at timestamptz not null default now(),
  done_at timestamptz
);

create table if not exists notes (path text primary key, content text not null, updated_at timestamptz not null default now());

create table if not exists login_fails (         -- wrong app passwords: too many and the app door stays shut for a while
  id bigint generated always as identity primary key,
  ip text not null,
  at timestamptz not null default now()
);
create index if not exists login_fails_ip on login_fails (ip, at);

alter table jarvis_keys enable row level security;
alter table conversations enable row level security;
alter table messages enable row level security;
alter table jobs enable row level security;
alter table pc_status enable row level security;
alter table notes enable row level security;
alter table inbox enable row level security;
alter table login_fails enable row level security;
revoke all on jarvis_keys, conversations, messages, jobs, pc_status, notes, inbox, login_fails from anon, authenticated;

insert into conversations (title, main)
select 'Main', true where not exists (select 1 from conversations where main);

create or replace function jarvis(secret text, action text, args jsonb default '{}'::jsonb)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  who text;
  conv uuid := nullif(args->>'conversation', '')::uuid;
  j jobs;
  out jsonb;
  busy boolean := coalesce((args->>'busy')::boolean, false);
begin
  select role into who from jarvis_keys where hash = encode(digest(coalesce(secret, ''), 'sha256'), 'hex');
  if who is null then
    raise exception 'unauthorized' using errcode = '28000';
  end if;

  -- old jobs nobody took: the PC is gone
  update jobs set status = 'expired', done_at = now()
   where status = 'pending' and created_at < now() - interval '20 seconds';
  update jobs set status = 'expired', done_at = now()
   where status = 'taken' and taken_at < now() - interval '10 minutes';

  if who = 'server' then
    if action = 'status' then
      select jsonb_build_object('pc_online', coalesce(last_seen > now() - interval '25 seconds', false),
                                'pc_seen', last_seen, 'pc', info) into out from pc_status where id = 1;
      return coalesce(out, '{"pc_online": false}'::jsonb);

    elsif action = 'conversations' then
      return coalesce((select jsonb_agg(c order by c.main desc, c.updated_at desc) from (
        select id, title, main, updated_at,
               (select left(content, 120) from messages m where m.conversation_id = conversations.id order by m.id desc limit 1) as last
          from conversations order by main desc, updated_at desc limit 60) c), '[]'::jsonb);

    elsif action = 'messages' then
      return coalesce((select jsonb_agg(m order by m.id) from (
        select id, role, content, brain, created_at from messages where conversation_id = conv
         order by id desc limit coalesce((args->>'limit')::int, 100)) m), '[]'::jsonb);

    elsif action = 'new_conversation' then
      insert into conversations (title) values (nullif(args->>'title', '')) returning id into conv;
      return jsonb_build_object('id', conv);

    elsif action = 'rename' then
      update conversations set title = left(args->>'title', 80) where id = conv;
      return '{}'::jsonb;

    elsif action = 'delete' then
      delete from conversations where id = conv and not main;
      return '{}'::jsonb;

    elsif action = 'say' then
      insert into messages (conversation_id, role, content, brain)
      values (conv, args->>'role', args->>'content', nullif(args->>'brain', ''));
      update conversations set updated_at = now(),
             title = coalesce(title, case when args->>'role' = 'user' then left(args->>'content', 60) end)
       where id = conv;
      return '{}'::jsonb;

    elsif action = 'enqueue' then
      insert into jobs (conversation_id, text, voice, kind, params)
      values (conv, coalesce(args->>'text', ''), coalesce((args->>'voice')::boolean, false), coalesce(args->>'kind', 'chat'), args->'args')
      returning * into j;
      return jsonb_build_object('id', j.id);

    elsif action = 'job' then
      select * into j from jobs where id = (args->>'id')::bigint;
      return jsonb_build_object('status', j.status, 'reply', j.reply,
                                'age', extract(epoch from now() - j.created_at));

    elsif action = 'notes' then
      return coalesce((select jsonb_agg(jsonb_build_object('path', path, 'content', content, 'updated_at', updated_at) order by path) from notes), '[]'::jsonb);

    elsif action = 'inbox_add' then
      insert into inbox (kind, payload) values (args->>'kind', args->'payload');
      if args->>'kind' = 'note' then              -- the pocket brain sees it at once, the PC files it later
        insert into notes (path, content) values (args->'payload'->>'path', args->'payload'->>'content')
        on conflict (path) do update set content = excluded.content, updated_at = now();
      end if;
      return '{}'::jsonb;

    elsif action = 'inbox' then
      return coalesce((select jsonb_agg(jsonb_build_object('id', id, 'kind', kind, 'payload', payload, 'created_at', created_at) order by id)
                         from inbox where done_at is null), '[]'::jsonb);

    elsif action = 'inbox_cancel' then
      delete from inbox where id = (args->>'id')::bigint and done_at is null;
      return '{}'::jsonb;

    -- the app's password (mobile/api/jarvis.js): 10 wrong ones from one address in 15 minutes shut the door for that
    -- address; 100 from anywhere shut it for everyone (someone trying from many addresses). It opens again by itself.
    elsif action = 'login_fail' then
      insert into login_fails (ip) values (left(coalesce(args->>'ip', '?'), 64));
      delete from login_fails where at < now() - interval '1 day';
      action := 'login_gate';
    elsif action = 'login_ok' then
      delete from login_fails where ip = left(coalesce(args->>'ip', '?'), 64);
      return '{}'::jsonb;
    end if;

    if action = 'login_gate' then
      return jsonb_build_object('locked',
        (select count(*) from login_fails where ip = left(coalesce(args->>'ip', '?'), 64) and at > now() - interval '15 minutes') >= 10
        or (select count(*) from login_fails where at > now() - interval '15 minutes') >= 100);
    end if;

  elsif who = 'pc' then
    if action = 'poll' then
      insert into pc_status (id, last_seen, info) values (1, now(), args->'info')
      on conflict (id) do update set last_seen = now(), info = coalesce(excluded.info, pc_status.info);
      -- busy with an answer: buttons still go through, chat waits its turn
      update jobs set status = 'taken', taken_at = now()
       where id = (select id from jobs where status = 'pending'
                     and (kind <> 'chat' or not busy)
                   order by id limit 1 for update skip locked)
      returning * into j;
      out := jsonb_build_object('inbox', coalesce((select jsonb_agg(jsonb_build_object('id', id, 'kind', kind, 'payload', payload) order by id)
                                                    from inbox where done_at is null), '[]'::jsonb));
      if j.id is null then
        return out;
      end if;
      return out || jsonb_build_object('job', jsonb_build_object(
        'id', j.id, 'text', j.text, 'voice', j.voice, 'conversation', j.conversation_id, 'kind', j.kind, 'args', j.params,
        'main', (select main from conversations where id = j.conversation_id),
        -- what was said in this conversation since your PC last answered in it (e.g. while it was off)
        'context', coalesce((select jsonb_agg(jsonb_build_object('role', role, 'content', content, 'brain', brain) order by id) from (
            select id, role, content, brain from messages
             where conversation_id = j.conversation_id
               and id > coalesce((select max(id) from messages where conversation_id = j.conversation_id and brain = 'pc'), 0)
             order by id desc limit 13) x), '[]'::jsonb),
        -- the last of it anyway: one `claude` (light house) carries all your phone conversations
        'recent', coalesce((select jsonb_agg(jsonb_build_object('role', role, 'content', left(content, 1500), 'brain', brain) order by id) from (
            select id, role, content, brain from messages where conversation_id = j.conversation_id order by id desc limit 11) y), '[]'::jsonb),
        'pc_before', exists (select 1 from messages where conversation_id = j.conversation_id and brain = 'pc')));

    elsif action = 'done' then
      select * into j from jobs where id = (args->>'id')::bigint and status = 'taken';
      if j.id is null then
        return jsonb_build_object('late', true);
      end if;
      update jobs set status = case when coalesce((args->>'ok')::boolean, false) then 'done' else 'error' end,
             reply = args->>'reply', done_at = now() where id = j.id;
      if j.kind = 'chat' and coalesce((args->>'ok')::boolean, false) and coalesce(args->>'reply', '') <> '' then
        insert into messages (conversation_id, role, content, brain) values (j.conversation_id, 'assistant', args->>'reply', 'pc');
        update conversations set updated_at = now() where id = j.conversation_id;
      end if;
      return '{}'::jsonb;

    elsif action = 'inbox_done' then
      update inbox set done_at = now() where id in (select (x)::bigint from jsonb_array_elements_text(args->'ids') x);
      return '{}'::jsonb;

    elsif action = 'notes' then
      insert into notes (path, content, updated_at)
      select n->>'path', n->>'content', now() from jsonb_array_elements(args->'notes') n
      on conflict (path) do update set content = excluded.content, updated_at = now()
       where notes.content is distinct from excluded.content;
      if coalesce((args->>'full')::boolean, false) then
        delete from notes where path not in (select n->>'path' from jsonb_array_elements(args->'notes') n);
      end if;
      return jsonb_build_object('count', (select count(*) from notes));
    end if;
  end if;
  raise exception 'unknown action %', action;
end $$;

revoke all on function jarvis(text, text, jsonb) from public;
grant execute on function jarvis(text, text, jsonb) to anon, authenticated;

-- a button's answer (a screenshot, the PC's voice) is read once: don't keep megabytes of them
create extension if not exists pg_cron;
select cron.schedule('jarvis-clean-buttons', '*/10 * * * *',
  $$delete from public.jobs where kind = 'action' and done_at < now() - interval '10 minutes'$$);
