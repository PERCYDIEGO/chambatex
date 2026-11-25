-- Supabase RLS/Realtime para chat ChambaTex (opción 1: JWT puente Django).
-- Ejecutar en SQL editor de Supabase (prod public / dev esquema dev; ajustar public.* si dev).
-- Requiere tablas chat_* creadas por Django.

alter table public.chat_conversacion enable row level security;
alter table public.chat_participante enable row level security;
alter table public.chat_mensaje enable row level security;
alter table public.chat_bloqueo enable row level security;
alter table public.chat_reporte enable row level security;

-- Django emite JWT con claim django_user_id (string). No depende de Supabase Auth.
create or replace function public.chat_uid() returns bigint
language sql stable as $$
  select nullif(current_setting('request.jwt.claims', true)::json->>'django_user_id','')::bigint;
$$;

drop policy if exists chat_participante_select on public.chat_participante;
create policy chat_participante_select on public.chat_participante
for select using (usuario_id = public.chat_uid());

drop policy if exists chat_conv_select on public.chat_conversacion;
create policy chat_conv_select on public.chat_conversacion
for select using (exists (
  select 1 from public.chat_participante p
  where p.conversacion_id = chat_conversacion.id and p.usuario_id = public.chat_uid()
));

drop policy if exists chat_msg_select on public.chat_mensaje;
create policy chat_msg_select on public.chat_mensaje
for select using (exists (
  select 1 from public.chat_participante p
  where p.conversacion_id = chat_mensaje.conversacion_id and p.usuario_id = public.chat_uid()
));

-- Realtime: añadir tabla a publicación (si no está).
do $$ begin
  alter publication supabase_realtime add table public.chat_mensaje;
exception when duplicate_object then null; end $$;

-- IMPORTANTE: las escrituras las hace Django con service_role/postgres; no se abren policies de insert/update al anon.
