"""Las mismas pruebas de navegador de e2e_navegador.py, pero contra producción (https://chambatex.vercel.app).
Los 2 usuarios de prueba (y lo que crean) se borran al final de la base de Supabase.
    python tests\\e2e_produccion.py
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_navegador as e2e  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
e2e.B = "https://chambatex.vercel.app"
e2e.CEL_TALLER, e2e.CEL_CLIENTE = "955000151", "955000152"


def _env_nube():
    datos = {}
    for linea in (RAIZ / ".env.nube").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.strip().startswith("#"):
            k, v = linea.split("=", 1)
            datos[k.strip()] = v.strip()
    url = (f"postgresql://postgres.{datos['PROD_REF']}:{datos['PROD_DB_PASSWORD']}"
           f"@{datos['PROD_POOLER']}:5432/postgres")
    return {**os.environ, "DATABASE_URL": url}


SQL_FICHAS = """
from django.db import connection
with connection.cursor() as c:
    c.execute("select p.id from directorio_perfil p left join cuentas_usuario u on u.id=p.dueno_id "
              "where p.nombre like 'Taller Prueba %%' and p.origen='registro' and (u.id is null or u.celular in (%s,%s))", [{a!r},{b!r}])
    ids = [f[0] for f in c.fetchall()]
    if ids:
        c.execute("select tc.table_name, kcu.column_name from information_schema.table_constraints tc "
                  "join information_schema.key_column_usage kcu on tc.constraint_name=kcu.constraint_name "
                  "join information_schema.constraint_column_usage ccu on tc.constraint_name=ccu.constraint_name "
                  "where tc.constraint_type='FOREIGN KEY' and ccu.table_name='directorio_perfil'")
        for tabla, col in set(c.fetchall()):
            if tabla == "avisos_aviso":
                c.execute(f'update "{{tabla}}" set "{{col}}"=null where "{{col}}" = any(%s)', [ids])
            else:
                c.execute(f'delete from "{{tabla}}" where "{{col}}" = any(%s)', [ids])
        c.execute("delete from directorio_perfil where id = any(%s)", [ids])
"""
SQL_RESUMEN = """
from django.db import connection
with connection.cursor() as c:
    c.execute("update directorio_perfil p set num_resenas=0, promedio=0, promedios_dim='[]'::jsonb, puntaje_orden=0 "
              "where num_resenas>0 and not exists (select 1 from resenas_resena r where r.perfil_id=p.id)")
"""


def _shell(codigo):
    return subprocess.run([str(RAIZ / ".venv/Scripts/python.exe"), "manage.py", "shell", "-c", codigo],
                          cwd=RAIZ, capture_output=True, text=True, env=_env_nube())


def limpiar():
    """SQL directo para las fichas (la nube puede ir una versión atrás de la PC y el ORM fallaría)."""
    _shell(SQL_FICHAS.format(a=e2e.CEL_TALLER, b=e2e.CEL_CLIENTE))
    codigo = ("from cuentas.models import Usuario;"
              f"print(Usuario.objects.filter(celular__in=['{e2e.CEL_TALLER}','{e2e.CEL_CLIENTE}']).delete())")
    r = _shell(codigo)
    _shell(SQL_RESUMEN)  # la reseña de prueba se fue con su autor: el resumen de la ficha vuelve a 0
    salida = (r.stdout or "").strip().splitlines()
    return salida[-1] if salida else (r.stderr or "")[-300:]


e2e.limpiar = limpiar

if __name__ == "__main__":
    sys.exit(e2e.main())
