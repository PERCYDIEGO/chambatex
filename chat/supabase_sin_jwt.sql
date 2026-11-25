-- 25-11-2026 (Claude, aplicado en public y dev): el chat usa Supabase Broadcast con canal secreto y ya NO usa JWT.
-- Se quitan los permisos de lectura que dejaban las policies del modo JWT. RLS queda activo y sin permisos = nadie lee por la API.
revoke all on public.chat_mensaje, public.chat_participante, public.chat_conversacion, public.chat_bloqueo, public.chat_reporte from anon, authenticated;
revoke all on dev.chat_mensaje, dev.chat_participante, dev.chat_conversacion, dev.chat_bloqueo, dev.chat_reporte from anon, authenticated;
revoke usage on schema dev from authenticated;
do $$ begin alter publication supabase_realtime drop table public.chat_mensaje; exception when others then null; end $$;
do $$ begin alter publication supabase_realtime drop table dev.chat_mensaje; exception when others then null; end $$;
