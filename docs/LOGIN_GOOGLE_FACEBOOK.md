# Entrar con Google y Facebook: cómo activarlo

Los botones «Continuar con Google / Facebook» de `/cuenta/entrar/` **solo aparecen cuando su proveedor tiene
credenciales**. Sin credenciales la web funciona igual que antes (solo celular + código).

Necesitas dos datos por proveedor: un **ID de cliente** y un **secreto**. Se crean una sola vez con tu cuenta.

## Direcciones de regreso (las vas a copiar)

| | Producción | En la PC |
|---|---|---|
| Google | `https://chambatex.vercel.app/cuenta/google/login/callback/` | `http://127.0.0.1:8100/cuenta/google/login/callback/` |
| Facebook | `https://chambatex.vercel.app/cuenta/facebook/login/callback/` | (Facebook solo acepta https: probar en producción) |

Si un día usas un dominio propio, agrega también sus direcciones.

## 1. Google (unos 10 minutos)

1. Entra a https://console.cloud.google.com/ con la cuenta de Google del negocio.
2. Arriba: **Seleccionar proyecto → Proyecto nuevo** → nombre «ChambaTex» → Crear.
3. Menú → **APIs y servicios → Pantalla de consentimiento de OAuth** (o «Google Auth Platform»):
   - Tipo de usuario: **Externo**.
   - Nombre de la app: ChambaTex · correo de asistencia: el tuyo.
   - Dominio autorizado: `vercel.app` (o tu dominio) · enlaces a `https://chambatex.vercel.app/privacidad/` y `/terminos/`.
   - Permisos: solo `email`, `profile`, `openid` (no pidas más: así no hace falta revisión de Google).
   - **Publicar la app** (pasar de «Prueba» a «En producción»); si no, solo entran los correos de prueba.
4. **Credenciales → Crear credenciales → ID de cliente de OAuth** → tipo **Aplicación web**:
   - Orígenes autorizados: `https://chambatex.vercel.app` y `http://127.0.0.1:8100`.
   - URI de redirección: las dos direcciones de Google de la tabla.
5. Copia el **ID de cliente** y el **secreto**.

## 2. Facebook / Meta (unos 15 minutos)

1. Entra a https://developers.facebook.com/ → **Mis apps → Crear app**.
2. Caso de uso: **«Autenticar y solicitar datos a los usuarios con el inicio de sesión con Facebook»**.
3. En **Inicio de sesión con Facebook → Configuración**:
   - URI de redireccionamiento de OAuth válidos: la dirección de Facebook de la tabla.
   - «Inicio de sesión con OAuth web» y «Forzar HTTPS»: activados.
4. **Configuración de la app → Básica**: URL de la política de privacidad (`/privacidad/`), de los términos
   (`/terminos/`), y la de **eliminación de datos** → `https://chambatex.vercel.app/datos/`. Categoría y ícono.
5. Permisos: solo `public_profile` y `email` (vienen aprobados; no hace falta revisión).
6. Cambia la app a **Activa / En vivo** (arriba). Si queda «En desarrollo», solo entran tú y los probadores.
7. Copia el **Identificador de la app** y la **Clave secreta**.

## 3. Ponerlas en ChambaTex

**Nunca** las pegues en el chat ni en el código. Van en variables de entorno:

```
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
FACEBOOK_CLIENT_ID=...
FACEBOOK_CLIENT_SECRET=...
```

- **En la PC**: en el archivo `.env` de `D:\proyectos\chambatex` y reiniciar el servidor :8100.
- **En producción**: Vercel → proyecto chambatex → Settings → Environment Variables (Production) → agregar las
  cuatro → volver a desplegar.

Antes del primer despliegue con esto hay que aplicar las migraciones nuevas en Supabase (prod y dev):
`cuentas 0005`, `account`, `socialaccount` y `sites`. Ver la bitácora.

## Cómo funciona (para quien mantenga el código)

- Primera vez: Google/Facebook identifica a la persona → pantalla «Falta un paso» (nombre, celular, qué es,
  aceptar política) → se crea la cuenta y su ficha, igual que con el código. El celular queda **sin verificar**.
- Después: un toque y entra.
- Un correo igual **nunca** abre una cuenta que ya existe (no se unen cuentas por correo).
- Quien ya tiene cuenta con celular y pulsa Google: el formulario le dice que ese celular ya tiene cuenta y
  que entre con su celular (todavía no se puede vincular Google a una cuenta existente).
- Las cuentas del equipo (staff) no entran por Google/Facebook: usan el panel con contraseña.
- No se publican las páginas de clave de allauth (`/cuenta/login/`, `/cuenta/password/…`): ver
  `cuentas/urls_social.py`.
