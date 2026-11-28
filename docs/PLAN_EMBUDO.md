# Plan del embudo: de visitante a cuenta y de cuenta a plan pagado

> Decidido por Percy el 24-11-2026. Reemplaza el punto «catálogo público sin interstitial» del diseño de OpenCode
> (16:28): ahora «ver más» pide cuenta. El resto de aquel diseño sigue valiendo.
> **El plan pagado es el gancho del negocio.** Nunca se cobra por ver, contactar, postular ni reseñar.

## Los 3 escalones

| | Sin cuenta | Cuenta gratis | Plan pagado |
|---|---|---|---|
| Ver listas | Solo la 1ª página de cada lista | Todo (página 2 en adelante) | Todo |
| Ver fichas y avisos sueltos | Sí (llegan desde Google) | Sí | Sí |
| Contactar / postular | → crear cuenta | Sí, gratis (límite 40/día) | Sí |
| Publicar avisos | → crear cuenta | 1 aviso a la vez, 15 días | Más avisos, 30 días por aviso |
| Salir primero | — | Orden normal | **Destacado**: arriba en su lista, con sello |
| Estadísticas de su ficha | — | Solo el total de visitas | **Detalle**: toques a WhatsApp, por día y por zona |
| «Busco personal» | — | El aviso se publica | Alerta a maquinistas: **pendiente (fase 4)** |

### Planes (precios iguales a hoy, editables en Admin → Planes)
| Plan | Precio | Avisos | Días por aviso | Destacado | Estadísticas | Alerta a maquinistas (fase 4) |
|---|---|---|---|---|---|---|
| Gratis | S/ 0.00 | 1 a la vez | 15 | No | Total | No |
| 20 avisos | S/ 10.00 pago único (180 días) | 20 | 30 | 7 días | Detalle mientras dure | No |
| Ilimitado | S/ 30.00 al mes | Sin límite | 30 | Todo el mes | Detalle | Pendiente |

> Ajustado al código vigente (`avisos/migrations/0007_planes_embudo.py`): el paquete de 20 avisos da 30 días por aviso y la ficha sale primero 7 días. La tabla anterior decía 15 días y 1 día.

Los días de aviso y de destacado ya son campos del Plan. Las estadísticas van como casilla nueva del Plan
(`con_estadisticas`). La alerta a maquinistas está prevista en fase 4 y aún no envía mensajes.

## Prueba gratis de 7 días (Percy 24-11: «rentabilizar y darles algo gratis para que vean que es beneficioso»)
- **Qué incluye:** todo Ilimitado disponible hoy (destacado, estadísticas con detalle, avisos sin límite). La alerta a maquinistas queda pendiente de fase 4.
- **Cuándo empieza:** sola, cuando la ficha queda completa (foto o descripción). Sin Yape.
- **Durante:** en Mi ficha «Te quedan N días de prueba · te vieron X personas y Y tocaron WhatsApp».
- **Al terminar:** resumen con sus números («te vieron 52, te escribieron 9») + Ilimitado S/ 30 y 20 avisos S/ 10.
  Si no paga vuelve a Gratis sin perder nada (sus avisos siguen hasta su fecha).
- **Antiabuso** (sin SMS no hay celular verificado): una sola prueba por ficha y por celular; requiere ficha completa.
- Días editables en Admin → Configuración (`dias_prueba`, 7 por defecto). Métrica: % de pruebas que terminan en pago.

## Excepción: pedidos de clientes captados (25-11-2026, Percy «corrige todo» + council)
Los pedidos que trae el buscador desde grupos de Facebook **no son fichas ni avisos de ChambaTex**: son leads que
entrega la plataforma. Es lo único con cupo. Contactar fichas y avisos sigue gratis.
| | Clientes nuevos cada 7 días corridos |
|---|---|
| Sin plan | 1 |
| 20 avisos (S/ 10), prueba gratis o Yape en revisión (24 h) | 3 |
| Ilimitado (S/ 30 al mes) | Todos |
- Solo con **ficha propia completa de taller o servicio** (el rol solo no basta). Maquinistas → «talleres que buscan personal».
- El cupo se cuenta por cuenta **y por navegador** (cookie firmada; freno parcial mientras no haya SMS).
- Ver la publicación original toma cupo igual que el WhatsApp (si no, se saltaba el máximo de 5 talleres).
- Pedido **sin ningún taller en 48 h**: se libera gratis y no gasta cupo (el cliente siempre recibe respuesta).
- El cliente que publica su pedido **en ChambaTex** recibe mensajes sin tope: empuja a que el contenido nazca en la web.
- Constantes en `avisos/servicios.py` (`PEDIDOS_GRATIS_SEMANA`, `PEDIDOS_SEMANA_PAQUETE`, `HORAS_SIN_RESPUESTA`).
- **Modo lanzamiento (Percy 27-11-2026):** hasta `LANZAMIENTO_HASTA` (27-12-2026) la cuenta sin plan tiene `PEDIDOS_GRATIS_LANZAMIENTO` = 3 por semana y el texto lo presenta como regalo con fecha de fin. Para apagarlo antes: `LANZAMIENTO_HASTA = None`.

## Dónde se pide la cuenta (registro en el momento justo)
- Página 2 en adelante de cualquier lista (talleres, maquinistas, servicios, tiendas, avisos, buscador): en lugar de
  la página se muestra «Crea tu cuenta gratis para ver los N resultados» con el formulario y `next` a esa página.
  La 1ª página y las fichas siguen abiertas. Las páginas 2+ llevan `noindex`; Google sigue entrando a todas las
  fichas por `sitemap.xml`. **No se detecta a Google por user-agent** (eso es cloaking y castiga el SEO).
- Contactar, postular, publicar, reclamar: ya piden cuenta. Tras registrarse vuelve directo a lo que quería
  (WhatsApp abierto, formulario de aviso); el «¿Quién eres?» se salta si solo quería contactar o postular.
- Encima del formulario, tarjeta corta: «Gratis: ver todo, escribir a talleres y maquinistas, 1 aviso».

## Dónde se ofrece el plan (nunca un cartel que tape la página)
1. **Al publicar el aviso gratis**: «Ya está publicado. ¿Quieres que salga primero? Destácalo por S/ 10».
2. **Al chocar con el cupo**: «Ya tienes tu aviso gratis activo. Para publicar otro, elige un plan» (ya existe).
3. **En Mi ficha**: «Esta semana 23 personas vieron tu ficha y 4 tocaron WhatsApp». El detalle por día y por zona
   se ve borroso con «Míralo con un plan».
4. **Cuando vence el aviso**: «Venció. Publícalo gratis de nuevo el día X, o hoy con un plan».
5. **En «busco personal»**: «Con Ilimitado avisamos a los maquinistas de tu zona».
6. **En las listas**: los destacados arriba con su sello (prueba social para los demás).

## Fases de trabajo
1. **Textos** (hecho 24-11, commit 2b41871, sin desplegar).
2. **Registro en el momento justo**: corte en página 2+, vuelta directa con `next`, tarjeta de valor, saltar
   «¿Quién eres?» al contactar/postular. Pruebas: anónimo ve pág. 1 y fichas; pág. 2 pide cuenta; logueado ve todo;
   sitemap intacto.
3. **El gancho**: destacado ordena primero (hoy solo pone el sello: `directorio/busqueda.py` no lo usa al ordenar);
   casillas nuevas del Plan; panel de estadísticas en Mi ficha con `Contacto` (ya guarda cada toque) y `vistas`;
   los mensajes 1, 3, 4 y 5; **prueba gratis de 7 días** (inicio automático, contador, resumen final, antiabuso).
4. **Alerta a maquinistas**: primero dentro de la web («3 talleres de tu zona buscan personal» al entrar);
   por WhatsApp cuando haya proveedor de mensajes.

Cada fase: pruebas nuevas, navegador 1440/390/oscuro, council, y **el «sí» de Percy antes de desplegar**.

## Requisito antes de vender
- Cargar en Admin → Configuración el número/QR de Yape o Plin, el titular y el «WhatsApp de atención». Sin número/QR
  la página de pago no envía comprobantes.
- Crear un usuario de equipo en la nube que apruebe los Yape/Plin desde Admin → Pagos (hoy no hay). Cada pago pendiente
  avisa por Telegram con enlace directo al panel; cada cuenta nueva también avisa. Sin aprobador, nadie activa el plan.

## Cómo medimos
- Registros por día y % de quienes llegan al corte de página 2 y crean cuenta.
- % de cuentas con ficha que ven el mensaje de estadísticas y abren Planes.
- Pagos por semana por plan. Revisar a las 2 semanas y ajustar precios en el Admin.
