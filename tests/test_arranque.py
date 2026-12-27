"""Que Velador cargue y que lo que lee de Home Assistant exista de verdad."""

from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.velador.const import DOMAIN, EVENT_RESTART_DIFF


async def test_carga_y_expone_sus_entidades(hass: HomeAssistant, velador) -> None:
    """El humo básico: si esto falla, nada más de la suite significa algo."""
    # Los ids salen en inglés: el arnés de HA corre en `en`, la casa de origen
    # está en español. Los nombres visibles vienen de translations/.
    for entity_id in (
        "sensor.velador_zombies",
        "sensor.velador_stale",
        "sensor.velador_recurring_surges",
        "sensor.velador_healed_total",
        "binary_sensor.velador_problem",
    ):
        assert hass.states.get(entity_id) is not None, f"falta {entity_id}"


async def test_la_foto_guarda_la_version_real_de_ha(hass: HomeAssistant, velador) -> None:
    """El bug de v0.7, que vivió tres versiones y ningún stub pudo ver.

    Se leía de `hass.config.version` con fallback `or "?"`. Contra HA de
    verdad ese atributo no existe, así que la foto guardaba "?" y la
    comparación `"?" != "?"` no podía disparar nunca. Contra un doble que sí
    lo tenía, pasaba. Esta prueba es la que faltaba.
    """
    coordinator = velador.runtime_data
    # La foto solo se toma con HA un rato arriba: retratar un arranque a medias
    # produciría un diff falso en el siguiente reinicio.
    coordinator._started = dt_util.utcnow() - timedelta(hours=1)
    coordinator._tomar_snapshot({"un_entry": "Un Entry"})

    assert coordinator._snapshot, "no se tomó la foto"
    assert coordinator._snapshot["ha_version"] == HA_VERSION
    assert coordinator._snapshot["ha_version"] != "?"


async def test_hass_config_no_tiene_version(hass: HomeAssistant) -> None:
    """Guardia explícita contra el atributo que nunca existió.

    Si algún día HA lo agrega, esta prueba falla y avisa que el comentario
    del CHANGELOG de v0.9.2 dejó de ser cierto. Mientras tanto documenta por
    qué no se puede confiar en `getattr(..., None)` para leer de HA.
    """
    assert not hasattr(hass.config, "version")


async def test_el_servicio_de_auditoria_responde(hass: HomeAssistant, velador) -> None:
    """`velador.audit` es el contrato con quien automatiza; que no se rompa."""
    respuesta = await hass.services.async_call(
        DOMAIN, "audit", {}, blocking=True, return_response=True
    )
    assert isinstance(respuesta, dict)
    assert "watched" in respuesta


async def test_las_opciones_abren(hass: HomeAssistant, velador) -> None:
    """`OptionsFlow.config_entry` lo pone HA desde 2024.12.

    Antes de esa versión el flujo lee un atributo que no existe y revienta al
    abrir: con el piso declarado en 2024.8, la pantalla de opciones estaba rota
    en todo lo que corriera entre 2024.8 y 2024.11.
    """
    resultado = await hass.config_entries.options.async_init(velador.entry_id)
    assert resultado["type"] == "form"
    assert resultado["step_id"] == "init"


async def test_descargar_quita_los_servicios(hass: HomeAssistant, velador) -> None:
    """`async_loaded_entries` existe desde 2024.9; antes, descargar reventaba."""
    assert hass.services.has_service(DOMAIN, "heal")
    assert await hass.config_entries.async_unload(velador.entry_id)
    await hass.async_block_till_done()
    assert not hass.services.has_service(DOMAIN, "heal")
    assert not hass.services.has_service(DOMAIN, "audit")


async def test_curar_es_solo_para_administradores(
    hass: HomeAssistant, velador, hass_read_only_user, hass_admin_user
) -> None:
    """`velador.heal` recarga config entries; HA reserva eso a administradores.

    Registrado con `hass.services.async_register` a secas, cualquier usuario
    —o un token suyo— podía recargar cualquier entry por id, o todas las
    enfermas sin pasar `entry_id`, saltándose la restricción que HA pone a
    `homeassistant.reload_config_entry`. Lo señaló frenck en hacs/default#9763.
    `audit` solo lee, así que sigue abierto.
    """
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN, "heal", {}, blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )

    respuesta = await hass.services.async_call(
        DOMAIN, "heal", {}, blocking=True, return_response=True,
        context=Context(user_id=hass_admin_user.id),
    )
    assert respuesta == {"healed": []}

    # Una automatización o un script corre sin usuario: tiene que poder curar.
    sin_usuario = await hass.services.async_call(
        DOMAIN, "heal", {}, blocking=True, return_response=True,
    )
    assert sin_usuario == {"healed": []}

    auditoria = await hass.services.async_call(
        DOMAIN, "audit", {}, blocking=True, return_response=True,
        context=Context(user_id=hass_read_only_user.id),
    )
    assert "watched" in auditoria


@pytest.mark.parametrize("cambio", [{"exclude_domains": "hub_prueba"}, {"min_entities": 5}])
async def test_cambiar_opciones_no_es_reiniciar(
    hass: HomeAssistant, velador, integracion, freezer, cambio
) -> None:
    """La foto guardada antes de cambiar opciones pertenece al mismo arranque."""
    otro, _ = await integracion(n=4)
    anterior = velador.runtime_data
    freezer.tick(timedelta(hours=1))
    await anterior.async_refresh()
    assert otro.entry_id in anterior._snapshot["entries"]
    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    eventos = []
    hass.bus.async_listen(EVENT_RESTART_DIFF, lambda ev: eventos.append(ev.data))
    hass.config_entries.async_update_entry(velador, options={**velador.options, **cambio})
    await hass.async_block_till_done()
    assert velador.runtime_data is not anterior
    assert otro.entry_id in velador.runtime_data._snapshot["entries"]
    assert not eventos
    assert ir.async_get(hass).async_get_issue(DOMAIN, "restart_diff") is None


@pytest.mark.parametrize("opciones", [{"grace_minutes": 15}])
async def test_diff_se_cierra_al_volver(
    hass: HomeAssistant, velador, integracion, freezer
) -> None:
    """Si faltaba al arrancar, el aviso dura hasta que vuelve."""
    otro, ids = await integracion(n=5)
    coordinator = velador.runtime_data
    coordinator._snapshot = {"entries": {otro.entry_id: otro.title}}
    for entity_id in ids:
        hass.states.async_set(entity_id, "unavailable")
    freezer.tick(timedelta(minutes=16))
    await coordinator.async_refresh()
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, "restart_diff") is not None

    for entity_id in ids:
        hass.states.async_set(entity_id, "on")
    await coordinator.async_refresh()
    assert issues.async_get_issue(DOMAIN, "restart_diff") is None


@pytest.mark.parametrize("opciones", [{"grace_minutes": 15}])
@pytest.mark.parametrize("salida", ["borrar", "deshabilitar"])
async def test_diff_se_cierra_si_la_quitan_a_mano(
    hass: HomeAssistant, velador, integracion, freezer, salida
) -> None:
    """Faltaba al arrancar y en vez de arreglarla la quitan: el aviso se cierra.

    Borrarla o deshabilitarla es decir «ya no la quiero»; nunca va a volver
    sana, y el Repair se quedaba hasta el siguiente reinicio.
    """
    otro, ids = await integracion(n=5)
    coordinator = velador.runtime_data
    coordinator._snapshot = {"entries": {otro.entry_id: otro.title}}
    for entity_id in ids:
        hass.states.async_set(entity_id, "unavailable")
    freezer.tick(timedelta(minutes=16))
    await coordinator.async_refresh()
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, "restart_diff") is not None

    if salida == "borrar":
        await hass.config_entries.async_remove(otro.entry_id)
    else:
        # A mano y no con `async_set_disabled_by`: ese recarga la entry, y la
        # integración de prueba no tiene un setup de verdad que recargar.
        object.__setattr__(otro, "disabled_by", ConfigEntryDisabler.USER)
        otro.mock_state(hass, ConfigEntryState.NOT_LOADED)
    await hass.async_block_till_done()
    await coordinator.async_refresh()
    assert issues.async_get_issue(DOMAIN, "restart_diff") is None


@pytest.mark.parametrize("opciones", [{"grace_minutes": 15}])
async def test_diff_de_una_que_ya_no_existia_al_arrancar_sigue_abierto(
    hass: HomeAssistant, velador, freezer
) -> None:
    """Lo que no cambia: si ya no existía al arrancar, ese es el aviso.

    Podarla en el escaneo siguiente dejaría el Repair vivo cinco minutos.
    """
    coordinator = velador.runtime_data
    coordinator._snapshot = {"entries": {"desaparecida": "Hub viejo"}}
    freezer.tick(timedelta(minutes=16))
    await coordinator.async_refresh()
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, "restart_diff") is not None

    await coordinator.async_refresh()
    assert issues.async_get_issue(DOMAIN, "restart_diff") is not None


async def test_wan_usa_selector_de_entidad(hass: HomeAssistant, velador) -> None:
    resultado = await hass.config_entries.options.async_init(velador.entry_id)
    campos = resultado["data_schema"].schema
    assert isinstance(campos["wan_entity"], selector.EntitySelector)
