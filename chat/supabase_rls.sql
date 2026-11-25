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

-- Bloqueo en cualquier sentido. security definer: con RLS el usuario no ve las filas del otro participante.
create or replace function public.chat_hay_bloqueo(conv bigint, uid bigint) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from chat_bloqueo b join chat_participante o on o.conversacion_id = conv and o.usuario_id <> uid
                 where (b.bloqueador_id = uid and b.bloqueado_id = o.usuario_id) or (b.bloqueado_id = uid and b.bloqueador_id = o.usuario_id));
$$;
revoke execute on function public.chat_hay_bloqueo(bigint, bigint) from public, anon;
grant execute on function public.chat_hay_bloqueo(bigint, bigint) to authenticated;

drop policy if exists chat_msg_select on public.chat_mensaje;
-- Solo mensajes visibles, de conversaciones activas, sin bloqueo y SOLO de la conversación del token (claim chat_conv_id).
create policy chat_msg_select on public.chat_mensaje
for select using (
  not chat_mensaje.oculto
  and chat_mensaje.conversacion_id = nullif(current_setting('request.jwt.claims', true)::json->>'chat_conv_id','')::bigint
  and exists (
    select 1 from public.chat_participante p join public.chat_conversacion c on c.id = p.conversacion_id
    where p.conversacion_id = chat_mensaje.conversacion_id and p.usuario_id = public.chat_uid() and c.activa
  )
  and not public.chat_hay_bloqueo(chat_mensaje.conversacion_id, public.chat_uid())
);

-- Realtime: añadir tabla a publicación (si no está).
do $$ begin
  alter publication supabase_realtime add table public.chat_mensaje;
exception when duplicate_object then null; end $$;

-- IMPORTANTE: las escrituras las hace Django con service_role/postgres; no se abren policies de insert/update al anon.
