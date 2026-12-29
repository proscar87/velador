# Changelog

## 0.13.1 — 2026-12-28

Arreglos, sin funciones nuevas. Cada uno trae una prueba que falla contra 0.13.0.

- **La recaída de una cura por canario o congelado ya se anota.** `heal_log` registraba
  las curas de las tres señales, pero la recaída sólo se anotaba cuando el entry volvía a
  caer por ratio: una cura por canario o congelado que recaía a las 2 horas contaba como
  sostenida, y el cociente `con_recaida_24h` / `curaciones_registradas` salía más
  optimista de lo real. Una señal que ya estaba caída al anotar la cura no cuenta como
  recaída. Lo ya escrito en el `heal_log` no se corrige hacia atrás: para leer la
  evidencia, usa sólo las curas posteriores a esta versión.
- **El modo tormenta ya no recarga de golpe la cola.** Un escaneo que caía durante la
  curación escalonada adelantaba todo lo que seguía en la cola (6 recargas en vez de 1).
- **Las recargas del propio Velador ya no cuentan como olas.** Los `unavailable` que Home
  Assistant escribe al descargar entidades (`restored=True`) levantaban el Repair de
  «esto es físico».
- **Un incurable por canario o congelado ya sale en los sensores** (`incurables`) y
  `velador.heal` sin `entry_id` ya no lo salta. El evento trae `dead`, `total` y
  `reload_attempts`.
- **Cambiar opciones ya no simula un reinicio.** El Repair «tras el arranque no
  volvieron» salía sin que Home Assistant hubiera reiniciado; ahora la comparación va
  atada al arranque y el Repair se cierra cuando las integraciones vuelven.
- **Una entidad WAN que no existe ya no congela la vigilancia de la nube.** Contaba como
  «sin internet» para siempre; ahora se avisa en el log. La opción usa un selector de
  entidades.
- **La cola de reinicios se detiene al descargar Velador**, y el aviso de reparación se
  cierra si se borra o deshabilita la integración afectada.

## 0.13.0 — 2026-12-02

Sale de la misma lectura de la casa de origen que 0.12.0: lo que quedó sin explicar.

- **Un entry que no está cargado ya no pierde la memoria.** El escaneo borraba el
  `WatchState` y el Repair de todo entry que no estuviera `LOADED` ni en
  `SETUP_ERROR`, como si ya no existiera. Y el camino más común a `SETUP_RETRY` es
  el propio reload de Velador cuando la nube sigue caída: cada reload volvía a ser
  el «intento 1», la escalera no llegaba nunca a incurable, y si el reintento de
  Home Assistant lo levantaba sano, esa curación no dejaba ni evento ni `heal_log`
  (que es justo lo que 0.12.0 puso para medir). Ahora la memoria se conserva
  mientras el entry exista; no se juzga ni se recarga en ese estado (eso sigue
  siendo del reintento nativo), y un zombie ya declarado sigue contando en los
  sensores, porque su Repair sigue en pie. Se sigue soltando lo que se borró, se
  excluyó o se deshabilitó a mano, y ahí se limpian también los Repairs de reauth
  y de flapping, que antes se quedaban.
- **Un incurable que deja de ser vigilable ya no se queda abierto para siempre.**
  En la casa de origen había un incurable con 108 intentos que no salía en ningún
  sensor: su memoria decía `incurable`, pero el escaneo ya no lo contaba entre lo
  vigilado. Es la firma de un entry que quedó con menos entidades que
  `min_entities` (se las quitaron o deshabilitaron; el registry de la casa no se
  pudo ver, así que es la explicación que cuadra, no una confirmada): el escaneo lo salta antes de
  juzgarlo, así que nada podía darlo por curado ni cerrarle el Repair, que además
  se recreaba en cada arranque. Ahora, tras 30 minutos seguidos sin poder
  juzgarlo, el incidente por ratio se cierra y el Repair se borra, sin
  `velador_healed` ni sumar a `healed_total`: nadie lo curó. No aplica a un
  incidente de canario o de congelado, que nunca dependieron del ratio, ni al
  instante en que un reload deja al entry sin entidades.
- **La WAN que parpadea ya no recarga a los incurables.** Al volver el internet se
  liberaban los cooldowns de todos, incurables incluidos, así que cada vuelta les
  daba un reload fuera de su probe de una vez al día. En la casa de origen, una
  integración ya incurable recibió el intento 4 y el 5 con dos horas y veinte de
  diferencia; el log no trae la línea de la WAN, pero en el código no hay otro
  camino a ese segundo reload. A cambio, un incurable ya no se reintenta al volver
  el internet: espera su probe. Un zombie a media escalera sí sigue recibiendo su reload inmediato
  al volver la WAN, que es para lo que existe esa liberación.
- Pruebas nuevas en `tests/test_escalera.py`; las cuatro que prueban los defectos
  fallan contra 0.12.0, y otras tres fijan lo que no debía cambiar (entry
  deshabilitado, incurable por canario en un entry chico, backoff liberado por la
  WAN): esas pasan contra 0.12.0 a propósito y fallan al quitar la línea que
  cuidan.

## 0.12.0 — 2026-11-16

Sale de leer tres meses de la casa de origen (diagnostics y Repairs de HA 2026.11.1
con 0.11.1), que era la «siguiente evidencia por leer» del ROADMAP.

- **El Repair de reauth ya no se queda pegado.** `needs_reauth` solo se limpiaba
  cuando Velador curaba con un reload. Si reautenticabas a mano y la integración
  volvía sola, el Repair seguía ahí y se recreaba en cada arranque: en la casa de
  origen seguía marcada una integración media hora después de reautenticarla. Ahora
  el escaneo lo limpia en cuanto el entry está cargado y ya no hay flow de reauth,
  también en integraciones con pocas entidades.
- **Los diagnósticos ya no confunden integraciones que comparten título.** Cuando
  varias entries usan el mismo título (el correo de la cuenta, en alexa_devices, tile
  y oura), la redacción de 0.11.1 les ponía a todas la etiqueta de una sola: una ola
  de oura salía como alexa_devices. Un título compartido queda como
  `[título compartido por N entries]`, y cada registro con `entry_id` lleva el
  `<dominio> <entry_id>` que le corresponde.
- **Ya se puede medir si las curaciones sirven.** Cada entry guarda sus últimas 20
  curaciones (`heal_log`: cuándo, minutos caída, intentos, señal) y si recayó en
  zombie dentro de las 24 h siguientes (`recaida_min`). El snapshot de diagnostics
  suma `curaciones_registradas` y `con_recaida_24h`. Tiene tope a propósito: no es la
  bitácora completa que el ROADMAP descartó. Antes, `heal_history` solo guardaba la
  ventana de flapping, y no había forma de saber cuántas de las 449 curaciones de la
  casa de origen se sostuvieron.
- Pruebas nuevas en `tests/test_curaciones.py` y `tests/test_diagnostics.py`; las
  cinco que prueban los defectos fallan contra 0.11.1.

## 0.11.1 — 2026-10-25

- **Los diagnósticos ya no llevan títulos de otras integraciones.** El snapshot y el
  estado de vigilancia guardan el título de cada config entry, y muchas integraciones
  usan el correo de la cuenta como título. Como los diagnósticos se pegan en issues
  públicos, cada título conocido se reemplaza por `<dominio> <entry_id>`, y un título
  con `@` de una entry que ya no existe queda como `**REDACTED**`. Sugerido por frenck
  al aprobar hacs/default#9763.
- Pruebas nuevas en `tests/test_diagnostics.py`; la principal falla contra 0.11.0.

## 0.11.0 — 2026-10-20

- **`velador.heal` es solo para administradores.** Estaba registrado con
  `hass.services.async_register` a secas, así que cualquier usuario —o un token
  suyo— podía recargar cualquier config entry por id, o todas las enfermas sin
  pasar `entry_id`, saltándose la restricción que Home Assistant pone a
  `homeassistant.reload_config_entry`. Ahora va por `async_register_admin_service`:
  un usuario que no es admin recibe `Unauthorized`. Las automatizaciones y scripts
  siguen pudiendo llamarlo (corren sin usuario). `velador.audit` solo lee y sigue
  abierto. Lo señaló frenck en la revisión de hacs/default#9763.
- **Piso de Home Assistant: 2025.6** (era 2024.12). `heal` devuelve respuesta, y el
  helper de admin acepta `supports_response` desde 2025.6. `scripts/check_version.py`
  lo vigila.
- Prueba nueva en `tests/test_arranque.py`, confirmada en rojo contra 0.10.5.

## 0.10.5 — 2026-09-30

- **Un incurable por canario o por congelado se daba por curado solo.** El escaneo por ratio
  llamaba a `_on_healed` para cualquier entry marcado incurable cuyo ratio global estuviera
  sano — y el de un canario muerto o un sensor congelado casi siempre lo está (9 de 10
  entidades vivas). Resultado: `velador_healed` falso, `healed_total` inflado, el Repair
  del incurable borrado y la escalera otra vez desde cero; a la tercera vuelta en 24 h,
  flapping con un Repair de "esto es físico" igual de falso. Ahora el `WatchState` recuerda
  qué señal empujó la escalera (`ratio`, `canario:<entidad>`, `stale:<entidad>`, persistida
  en Store) y solo esa señal la da por curada: el canario que vuelve a tener valor (un
  `unknown` no cuenta), el congelado que vuelve a reportar. Memoria de versiones anteriores,
  sin señal guardada, se sigue tratando como ratio. **Evento nuevo:** un canario o congelado
  que vuelve tras uno o dos reloads ahora dispara `velador_healed` (sube `healed_total` y
  cuenta para flapping); antes esa escalera se quedaba a medias, sin evento ni reinicio.
- **`cooldown_hours` no tenía ningún efecto.** El veredicto de incurable se revisaba antes
  que el backoff, así que tras el tercer reload el siguiente escaneo declaraba incurable sin
  esperar el último escalón: misma escalera con 1 h que con 48 h. Ahora el backoff va
  primero y `cooldown_hours` es lo que se espera tras el último reload antes del veredicto
  (30 min → 2 h → `cooldown_hours`). La etiqueta de la opción decía "horas entre intentos
  de recarga" y se corrigió. Con 24 h o más, el probe half-open (1×/24 h desde el último
  reload) cae en el escaneo siguiente al veredicto.
- **Piso de Home Assistant corregido a 2024.12** en `hacs.json` (declaraba 2024.8). Con
  2024.8.3 la pantalla de opciones no abría (`OptionsFlow.config_entry` lo pone HA desde
  2024.12) y descargar la entry reventaba (`async_loaded_entries` llegó en 2024.9). Las dos
  APIs entran a `APIS_DE_CORE` en `scripts/check_version.py`, que con 2024.8 ahora falla.
  De paso, al descargar la entry se excluye a sí misma: hasta 2025.2 sigue `LOADED` mientras
  se descarga y los servicios `velador.heal`/`velador.audit` se quedaban registrados.
- Pruebas nuevas (`tests/test_escalera.py` y dos en `tests/test_arranque.py`), confirmadas
  en rojo contra el código anterior antes de darlas por buenas.

## 0.10.4 — 2026-08-21

- **Un reload en curso podía borrar la memoria del entry.** El escaneo marcaba un entry
  como "visto" (`seen_entry_ids`) DESPUÉS del `continue` por pocas entidades — y durante
  el unload/setup de un reload, `hass.states.get` devuelve `None` para sus entidades un
  instante. Si un escaneo (el periódico o el disparado por eventos) caía justo ahí, el
  entry se trataba como "ya no existe" y la limpieza de fin de escaneo le borraba el
  `WatchState` completo: strikes, intentos, incurable y flapping, todos a cero. Ahora se
  marca visto antes de cualquier `continue` de esa sección. Encontrado leyendo el código,
  no en producción — por eso lleva prueba de regresión, no relato de un incidente real.
- **El dirty-check de `_save_state` no frenaba nada con `auto_stale` activo.** Incluía
  `cadence.last`, que cambia en casi cada escaneo para cualquier sensor `measurement` que
  siga reportando — así que la comparación "¿cambió algo?" casi nunca coincidía y se
  escribía a Store cada ~5 minutos indefinidamente, justo el desgaste de flash que el
  propio comentario del código decía evitar. `last` se sigue persistiendo en cada
  escritura real; solo se excluyó del hash que decide si hay que escribir.
- Dos pruebas de regresión nuevas (`tests/test_memoria.py`), confirmadas en rojo contra
  el código anterior antes de darlas por buenas.

## 0.10.3 — 2026-08-14

- **Los temporizadores no se cancelaban al descargar la entry.** Había tres `async_call_later`
  sueltos —el debounce de 60 s, el confirmador de olas de 10 min y el probe post-reload de
  90 s— y ninguno se soltaba al descargar. Como **un cambio de opciones recarga la entry**, el
  confirmador del coordinator viejo se disparaba diez minutos después y escribía su copia del
  historial de olas encima de la que ya llevaba el nuevo. Ahora todos pasan por un registro
  que se vacía al descargar.
- **Suite de pruebas en el repo, contra Home Assistant de verdad.** `pytest` +
  `pytest-homeassistant-custom-component`, con registry, issue registry y Store reales, y un
  job nuevo en CI. La fuga de temporizadores de arriba la encontró el arnés de HA quejándose
  al terminar una prueba — ningún doble podía verla, igual que con el bug de v0.9.2. Incluye
  una prueba explícita de que `hass.config.version` no existe, para que si algún día HA lo
  agrega, se entere alguien.

## 0.10.2 — 2026-08-13

- **Histéresis al salir de crónica.** El ritmo decae solo entre olas y salta con cada una, así
  que un entry rondando las 4 olas/día cruzaba el umbral en los dos sentidos varias veces por
  semana: el Repair aparecía y desaparecía del panel, y **cada bajada re-disparaba
  `velador_wave_recurrent`** con el log que dice "esto es físico (corriente, cable, el bridge
  muriéndose)" sobre una integración de nube — exactamente el falso diagnóstico que v0.10.0
  vino a eliminar. Ahora salir pide bajar claro (75% del umbral), no rozarlo. Simulado sobre
  llegadas Poisson de 4/día durante 10 días: los anuncios de crónica bajan de 3.6 a 1.0 y los
  falsos "esto es físico" de 4.0 a 1.2.
- **La marca de crónica se persiste.** Sin ella, cada reinicio volvía a anunciar lo mismo y
  quien tenga una automatización colgada de `velador_wave_chronic` recibía el aviso otra vez.
  Observado en el despliegue de v0.10.1: las cuatro crónicas de la casa se re-anunciaron al
  arrancar. `_waves_active` **no** se persiste a propósito — HA se lleva los Repairs en el
  reinicio, así que ese sí tiene que volver a levantarse.
- Una marca restaurada sin historial de olas detrás se descarta: `_scan_waves` no visita esos
  entries, así que la marca nunca se limpiaría sola.

## 0.10.1 — 2026-08-13

- **La marca de "crónica" se quedaba pegada.** Al calmarse una integración volvía a levantar
  Repair, correcto, pero el marcador interno nunca se soltaba: si después recaía, quedaba
  listada como crónica **y** con el Repair puesto, sin disparar el evento. Encontrado
  releyendo el propio cambio de v0.10.0, no en producción.

## 0.10.0 — 2026-08-13

- **La ola de nube no es la ola física.** Primera casa real con el detector de v0.9 puesto:
  levantó cuatro Repairs en 36 horas y los cuatro eran integraciones de nube — growatt hizo
  20 olas al día, emporia 11.6, starlink 10.5, tuya 6.9. Su API se cae y vuelve todo el día,
  y el Repair decía "revisa el aparato físico". El dueño silenció tres de los cuatro, que es
  el veredicto que importa. El conteo no separaba las dos cosas; el ritmo sí: lo físico hace
  una o dos olas en días sueltos. Una integración que sostiene **≥4 olas/día por más de un
  día** ahora se archiva como **crónica**: aparece en el atributo `cronicos` del sensor con su
  ritmo y dispara `velador_wave_chronic`, pero no levanta Repair. El que grita siempre deja de
  leerse.
- El ritmo se mide sobre **tiempo transcurrido**, no sobre días de calendario: una racha de
  22:00 a 03:00 cruza la medianoche y como "dos días" se habría archivado como crónica siendo
  una sola mala noche. Esa noche sigue levantando Repair.
- **El conteo del Repair se quedaba congelado.** Se creaba una vez y nunca se rehacía, así que
  el texto seguía diciendo "14 veces" con el sensor en 31. Ahora se rehace cuando el número
  sube; el log y el evento siguen disparando una sola vez, que es lo que no debe repetirse.
- El sensor `velador_olas_reincidentes` ya no cuenta las crónicas: si lo hiciera sería un
  número grande y permanente, justo lo que nadie vuelve a mirar.

## 0.9.2 — 2026-08-11

- **El diff post-arranque nunca pudo detectar un breaking change.** Leía la versión de Home
  Assistant de `hass.config.version`, un atributo que no existe, así que siempre caía al
  fallback `"?"`. Como la comparación era `"?" != "?"`, la bandera de *posible breaking change
  del update* —la mitad del valor de v0.7— no podía dispararse jamás. Ahora se lee de
  `homeassistant.const.__version__`. Encontrado en un despliegue real: la foto guardada decía
  `HA ?` en una casa corriendo 2026.8.1.
- Las fotos viejas (v0.7.0–v0.9.1) traen `"?"` guardado. Se tratan como **"no sé"**, no como
  un cambio de versión: sin ese guardia, el primer reinicio tras actualizar levantaría un
  falso "breaking change" en todas las instalaciones existentes.

## 0.9.1 — 2026-08-11

- **Piso de Home Assistant corregido a 2024.8** en `hacs.json` (declaraba 2024.6). El código
  usa `state.last_reported`, que existe desde 2024.8. No reventaba —hay fallback a
  `last_updated`— pero el fallback **cambia el significado de la detección**: `last_updated`
  solo se mueve cuando el valor cambia, así que un sensor sano repitiendo el mismo valor se
  veía congelado. Es justo el falso positivo que v0.2 se propuso evitar: en 2024.6/2024.7 la
  detección de congelados reportaba basura en silencio.
- Política de versionado escrita en `CONTRIBUTING.md`, y corregida en el ROADMAP la línea que
  seguía diciendo que el kit de arranque salió "en v1.0" (salió en v0.8.0).

## 0.9.0 — 2026-08-11

- **Olas reincidentes.** Un hub que rebota dos minutos tira 100+ entidades y se recupera solo:
  no cruza ningún umbral, ningún canario aguanta tanto, y Velador —con razón— se calla. Pero
  que eso pase **tres veces en una semana** ya no es un susto, es un aparato enfermo (fuente
  floja, bridge muriéndose), y hasta hoy eso solo se descubría haciendo arqueología de logs.
- Se cuenta, no se grita: ≥5 entidades del mismo entry (o la mitad, lo que sea mayor) cayendo
  en 90 s se marcan como ola **candidata**; a los 10 min se confirma solo si volvieron solas.
  Si no volvieron nunca fue una ola — es un zombie, y de eso ya se encarga la escalera de cura.
- Una ola que pega a **varias** integraciones a la vez se descarta: eso fue la casa (apagón,
  switch, wifi), no el aparato. Con la WAN caída tampoco se cuenta nada.
- Señal: un solo Repair al reincidir, evento `velador_wave` por cada ola confirmada (para quien
  quiera su propio contador), `velador_wave_recurrent` al cruzar el umbral, y
  `sensor.velador_olas_reincidentes`. **Sin auto-heal** — recargar no arregla una fuente floja.
- El historial se persiste: la reincidencia se mide en semanas y sin memoria cada reinicio
  perdonaría al aparato enfermo.
- Opción `wave_detect` (encendida por defecto).

## 0.8.0 — 2026-08-11

El kit de arranque: Velador pasa de "script útil para quien sabe" a integración que se instala
y cuida sola. Cierra las features que el roadmap listaba bajo "v1.0" — pero **la versión 1.0
se reserva** para cuando esté en la tienda default de HACS y con uso real de terceros, que es
lo que de verdad justifica ese número.

- **Blueprint de notificación** (`blueprints/automation/velador/notificacion.yaml`): Velador
  sigue sin mandar push por diseño, pero ahora hay un puente opcional donde **tú** eliges el
  servicio y qué eventos merecen interrumpirte. Recomendación incluida: empezar solo con
  *incurable* y *tormenta*, que son los que piden manos.
- **Dashboard copy-paste** (`lovelace/velador-dashboard.yaml`): tarjeta de estado que cambia
  según haya problema o no, vistazo de contadores, botones para `heal` y `audit`, e historial
  de 24 h. **Solo tarjetas nativas**, cero dependencias de HACS.
- **README reescrito**: la tabla "¿por qué no basta Watchman/Spook/el retry de core?" ahora es
  lo primero que se ve, porque ES el argumento del proyecto. Más badges, entidades, servicios
  y la sección de por qué existe — cada feature con la cicatriz que la originó.

## 0.7.0 — 2026-08-11

- **Diff post-arranque — "el restart te rompió X".** Velador guarda una foto de qué integraciones estaban sanas y, al volver de un reinicio, avisa cuáles no regresaron. Si además cambió la versión de Home Assistant, lo marca como **posible breaking change del update** y lo dice en el Repair. Era el hueco que quedaba: un entry que falla en silencio tras un reboot se ve igual que uno que nunca estuvo.
- La foto solo se toma cuando HA lleva ≥20 min arriba, para no retratar un arranque a medias y producir un diff falso.
- Evento nuevo: `velador_restart_diff` con la lista, ambas versiones de HA y la bandera de breaking change.

## 0.6.0 — 2026-08-11

- **Auto-stale por cadencia aprendida.** Detecta sensores congelados **sin lista manual**: aprende cada cuánto reporta normalmente cada sensor numérico (`state_class: measurement`) y avisa cuando se calla más de 5× su propio ritmo, con piso de 30 min. La cadencia aprendida se persiste, así que sobrevive reinicios.
- **Deliberadamente no cura**: es una heurística, y disparar reloads masivos desde una heurística haría más daño que el congelamiento. Reporta con Repair + evento `velador_auto_stale_detected`; la lista manual de stale sigue siendo la que cura.
- **Opt-in** (`auto_stale`, apagado por defecto): en casas con miles de entidades conviene mirar antes de encender.
- Las entidades que desaparecen se olvidan solas para que el almacenamiento no crezca sin control.

## 0.5.1 — 2026-08-07

- Fix hassfest: un issue no puede tener  y  a la vez — el botón "Revivir ahora" del incurable ahora usa solo strings de fix_flow (fix aportado desde la sesión hermana).

## 0.5.0 — 2026-08-06

Completa las olas v0.4 ("curar mejor, no más") y v0.5 ("señal más fina, superficie estándar") del ROADMAP.

**Curar mejor (v0.4):**
- **Modo tormenta:** ≥3 zombies nuevos en el mismo escaneo = apagón/caída de red, no N fallas — UN Repair agregado, evento `velador_storm_detected`, y reloads SECUENCIALES espaciados 30s (10 reloads simultáneos contra un router recién booteado producen el segundo strike falso).
- **Circuit breaker:** backoff exponencial con jitter entre reloads (30min → 2h → cooldown_hours como último escalón) e "incurable" deja de ser terminal: probe half-open 1×/24h — muchos incurables de nube sanan solos cuando el proveedor vuelve.
- **Flapping:** ≥3 revividas en 24h = inestable — el reload maquilla un problema físico (corriente/cable/RF/pila). Auto-heal suprimido + Repair + evento `velador_flapping`; se libera solo al estabilizarse.
- **SETUP_ERROR vigilado:** entries que no cargaron entran a la misma escalera (con conciencia de reauth). En SETUP_RETRY, templanza: el retry nativo ya corre.
- **Probe post-reload con MTTR:** a los 90s se recuenta el entry; si revivió, el incidente cierra YA y `velador_healed` trae `downtime_min` + `attempts_used`.

**Señal más fina (v0.5):**
- **Zombies a nivel device** (opcional, `device_zombie_hours` — 0 = apagado): devices con TODAS sus entidades muertas > N horas → Repair agregado con nombre y área + evento `velador_device_zombie`. El punto ciego matemático del ratio (3 de 40 = 7% = "sana").
- **Radio de daño:** cada zombie/stale enumera las `automations_ciegas` que dependen de sus entidades muertas (vía `automations_with_entity`, sin parsear YAML) — en evento y atributos.
- **Servicios `velador.heal` y `velador.audit`:** heal fuerza el ciclo (resetea strikes/cooldowns/incurable/flapping y recarga; sin entry_id cura todo lo enfermo — habilita "volvió la luz → cura todo"); audit regresa el dict completo con `supports_response`.
- **Repairs arreglables:** el incurable trae botón **"Revivir ahora"** (RepairsFlow) — arreglaste la causa física, un clic y listo.
- **`sensor.velador_reauth_pendientes`:** reauth como entidad con antigüedad (el Repair nativo se descarta con un clic y no vuelve).
- **Detección por eventos:** transición a `unavailable` → chequeo con debounce 60s. El peor caso baja de ~15 min a ~1-6 min; el scan de 5 min queda de red de seguridad.
- **`diagnostics.py`:** tabla de vigilancia completa descargable para issues de GitHub.

## 0.4.0 — 2026-08-06

- **Memoria persistente (Store):** strikes, intentos de reload, incurables, reauth pendiente, cooldowns y el contador de revividas sobreviven restarts de HA y recargas del entry (cambiar Opciones ya no borra lo aprendido). Un incurable conocido despierta como incurable — ya no re-quema 2 reloads + cooldowns para re-descubrir su diagnóstico. Motivación: el update a HA 2026.8 (5-ago) reseteó la memoria y los 2 incurables conocidos de la casa origen volvieron a "intento 1".
- **Repairs re-creados al arrancar:** los issues de incurable/reauth no sobreviven restarts en HA; ahora se re-emiten al restaurar la memoria para que la señal nunca quede muda.
- Guardado con dirty-check y delay (no muele la flash: solo escribe cuando algo cambió).
- Entries que ya no existen se descartan de la memoria al cargar.

## 0.3.0 — 2026-08-04

- **Canarios por entidad:** lista de entidades críticas que, al llevar N min `unavailable`, curan su config entry directo — caza la muerte PARCIAL que el ratio 90% nunca ve (1 CT muerto de 4).
- **Conciencia de reauth:** si el entry tiene un reauth flow abierto, no se queman reloads (no curan credenciales); Repair `reauth` + evento `velador_reauth_needed`.
- **Auto-heal de congelados:** un sensor stale ahora dispara la escalera de curación de su entry dueño — con VETO a dominios hub (mqtt, zha, zwave_js, matter…): no se recarga el bus de la casa por un sensor pasmado.
- **Canario WAN:** entidad de conectividad opcional; sin internet se congela el juicio de integraciones cloud (la falla es del entorno) y al volver la WAN se liberan cooldowns para curación inmediata.


## 0.2.0 — 2026-08-04

- **Sensores congelados (stale):** nueva vigilancia de entidades que dejan de reportar sin ponerse `unavailable` — el sensor mentiroso que se queda pegado con el último valor. Lista de entidades y umbral configurables en Opciones. Usa `last_reported` (un valor repetido sano NO es stale). Detección + Repair + eventos; sin auto-heal en esta versión (ver ROADMAP).
- Nuevo `sensor.velador_congelados` + los congelados cuentan en `binary_sensor.velador_problema`.
- Eventos nuevos: `velador_stale_detected`, `velador_stale_recovered`.
- CI: se ignora el check de brands (pendiente PR a home-assistant/brands).

## 0.1.0 — 2026-08-04

- Primera versión: detección de integraciones zombie (config entry `loaded` con ≥90% de entidades `unavailable` × 2 escaneos, gracia post-boot), auto-heal con cooldown, escalado a incurable + Repairs, entidades, eventos y opciones de sensibilidad. es/en.
