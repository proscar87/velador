"""La recaída de una cura se anota sea cual sea la señal que la pidió.

`heal_log` registra las curaciones de las tres señales (ratio, canario y
congelado), pero la recaída solo se anotaba cuando el entry volvía a caer por
ratio. Una cura pedida por un canario que a las 2 horas se vuelve a morir
—y la escalera lo recarga otra vez— quedaba como «sostenida». El resumen
`curaciones_registradas` contra `con_recaida_24h`, que es la evidencia que
v0.12 y v0.13 dejaron por leer, contaba en el denominador curas cuya recaída
nunca se podía contar en el numerador.

El reload se sustituye solo para la integración vigilada: lo que se mide es
lo que Velador anota, no si el reload cura.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.velador.const import DOMAIN


async def _avanzar(hass: HomeAssistant, freezer, minutos: int, cada_paso=None) -> None:
    """Deja correr el reloj en pasos de 5 min (el intervalo de escaneo)."""
    for _ in range(minutos // 5):
        freezer.tick(timedelta(minutes=5))
        if cada_paso:
            cada_paso()
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


def _canario(hass: HomeAssistant, ids: list[str]):
    """Señal canario: la primera entidad muere y vuelve; las demás, vivas."""
    opciones = {"canary_entities": [ids[0]], "canary_minutes": 5}

    def morir() -> None:
        hass.states.async_set(ids[0], "unavailable")

    def revivir() -> None:
        hass.states.async_set(ids[0], "on")

    def cada_paso() -> None:
        return None

    return opciones, morir, revivir, cada_paso


def _congelado(hass: HomeAssistant, ids: list[str]):
    """Señal stale: la primera entidad deja de reportar; sus hermanas no."""
    opciones = {"stale_entities": [ids[0]], "stale_minutes": 60}
    reporta = {"si": True}

    def morir() -> None:
        reporta["si"] = False

    def revivir() -> None:
        reporta["si"] = True

    def cada_paso() -> None:
        vivas = ids if reporta["si"] else ids[1:]
        for entity_id in vivas:
            hass.states.async_set(entity_id, "on", force_update=True)

    return opciones, morir, revivir, cada_paso


@pytest.mark.parametrize("senal", [_canario, _congelado], ids=["canario", "congelado"])
async def test_recaida_de_una_cura_por_canario_o_congelado(
    hass: HomeAssistant, integracion, monkeypatch, freezer, senal
) -> None:
    otro, ids = await integracion(n=10)
    opciones, morir, revivir, cada_paso = senal(hass, ids)
    real_reload = hass.config_entries.async_reload
    reloads: list[str] = []

    async def _reload(entry_id: str) -> bool:
        if entry_id == otro.entry_id:
            reloads.append(entry_id)
            return True
        return await real_reload(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_reload", _reload)
    velador = MockConfigEntry(
        domain=DOMAIN, title="Velador", options={"grace_minutes": 0, **opciones}
    )
    velador.add_to_hass(hass)
    assert await hass.config_entries.async_setup(velador.entry_id)
    await hass.async_block_till_done()
    coordinator = velador.runtime_data

    # Primera caída: la señal pide un reload y, al volver, esa es la cura.
    morir()
    await _avanzar(hass, freezer, 90, cada_paso)
    assert reloads, "la señal debió pedir un reload"
    revivir()
    await _avanzar(hass, freezer, 10, cada_paso)
    watch = coordinator._watch[otro.entry_id]
    assert len(watch.heal_log) == 1, watch.heal_log
    assert watch.heal_log[0]["senal"].split(":")[0] in ("canario", "stale")
    assert watch.heal_log[0]["recaida_min"] is None

    # Dos horas sanas y la misma señal vuelve a caer: eso es una recaída.
    await _avanzar(hass, freezer, 120, cada_paso)
    antes = len(reloads)
    morir()
    await _avanzar(hass, freezer, 90, cada_paso)
    assert len(reloads) > antes, "la escalera debió recargar otra vez"

    recaida = watch.heal_log[-1]["recaida_min"]
    assert recaida is not None, "la cura recayó y se contó como sostenida"
    assert 120 <= recaida <= 24 * 60
    assert coordinator.audit_snapshot()["curaciones"]["con_recaida_24h"] == 1

    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(velador.entry_id)
    await hass.async_block_till_done()
