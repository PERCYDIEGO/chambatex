-- PENDIENTE DE APROBACIÓN DE PERCY. NO aplicado.
-- Por qué: Django crea sus tablas como postgres en el esquema expuesto por la API de Supabase (PostgREST).
-- Supabase da por defecto permisos a los roles anon y authenticated, así que cualquiera con la clave
-- pública podría leer por /rest/v1/ las tablas SIN RLS (usuarios con celular y hash, sesiones, códigos…).
-- Django NO usa esos roles (se conecta como postgres), así que quitarles permisos no rompe la web.
-- Antes de aplicar: respaldo, y comprobar con la consulta de abajo qué tablas tienen permisos hoy.

-- 1) Diagnóstico (solo lectura):
-- select table_schema, table_name, string_agg(privilege_type, ',') from information_schema.role_table_grants
--  where grantee in ('anon','authenticated') and table_schema in ('public','dev') group by 1,2 order by 1,2;

-- 2) Cerrar todo a anon/authenticated (repetir con dev en vez de public):
revoke all on all tables in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
revoke execute on all functions in schema public from anon, authenticated;
alter default privileges for role postgres in schema public revoke all on tables from anon, authenticated;
alter default privileges for role postgres in schema public revoke all on sequences from anon, authenticated;
alter default privileges for role postgres in schema public revoke execute on functions from anon, authenticated;

-- 3) Abrir solo lo que necesita Realtime del chat (lectura, filtrada por las policies RLS de chat_*):
grant usage on schema public to authenticated;
grant select on public.chat_mensaje, public.chat_participante, public.chat_conversacion, public.chat_bloqueo to authenticated;
grant execute on function public.chat_uid() to authenticated;
grant execute on function public.chat_hay_bloqueo(bigint, bigint) to authenticated;  -- definida en supabase_rls.sql
