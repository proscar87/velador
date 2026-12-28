"""Que no queden temporizadores vivos al descargar la entry.

Esto no es higiene: un cambio de opciones recarga la entry, y el temporizador
de confirmación de olas dura 10 minutos. Si sobrevive, al dispararse el
coordinator viejo escribe su copia del historial encima de la que ya lleva el
nuevo. El arnés de HA falla la prueba si algo queda agendado, así que la
guardia real es el arnés; los asserts solo dicen qué se rompió.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.velador import coordinator as modulo
from custom_components.velador.const import DOMAIN


async def test_descargar_cancela_los_temporizadores(
    hass: HomeAssistant, opciones: dict, integracion
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Velador", options=opciones)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data

    # Una ola candidata agenda el confirmador de 10 minutos...
    _, ids = await integracion(n=100)
    for entity_id in ids[:60]:
        hass.states.async_set(entity_id, "unavailable")
    await hass.async_block_till_done()
    assert coordinator._timers, "la ola candidata no agendó nada que probar"

    # ...y descargar tiene que soltarlo.
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert not coordinator._timers


async def test_recargar_no_deja_al_coordinator_viejo_escribiendo(
    hass: HomeAssistant, opciones: dict, integracion
) -> None:
    """Un cambio de opciones recarga: el de antes no debe seguir agendado."""
    entry = MockConfigEntry(domain=DOMAIN, title="Velador", options=opciones)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    viejo = entry.runtime_data

    _, ids = await integracion(n=100)
    for entity_id in ids[:60]:
        hass.states.async_set(entity_id, "unavailable")
    await hass.async_block_till_done()
    assert viejo._timers

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert not viejo._timers
    assert entry.runtime_data is not viejo, "el reload no creó un coordinator nuevo"

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_escaneo_respeta_la_cola_de_tormenta(
    hass: HomeAssistant, velador, integracion, monkeypatch
) -> None:
    """Un refresco durante la primera espera no debe adelantar los demás reloads."""
    coordinator = velador.runtime_data
    esperando = asyncio.Event()
    continuar = asyncio.Event()

    async def esperar(segundos):
        esperando.set()
        await continuar.wait()

    monkeypatch.setattr(modulo, "asyncio", SimpleNamespace(sleep=esperar))
    reloads = AsyncMock(return_value=True)
    monkeypatch.setattr(hass.config_entries, "async_reload", reloads)
    for i in range(6):
        _, ids = await integracion(dominio=f"hub_{i}", n=5)
        for entity_id in ids:
            hass.states.async_set(entity_id, "unavailable")

    await coordinator.async_refresh()
    await coordinator.async_refresh()
    try:
        await asyncio.wait_for(esperando.wait(), timeout=2)
        assert reloads.call_count == 1
        await coordinator.async_refresh()
        assert reloads.call_count == 1
    finally:
        continuar.set()
        await hass.async_block_till_done()
    assert reloads.await_count == 6


async def test_descargar_corta_la_cola_de_tormenta(
    hass: HomeAssistant, opciones: dict, integracion, monkeypatch
) -> None:
    """La cola de tormenta muere con su coordinator.

    Los reloads van espaciados 30 s: con seis entries la cola vive minutos. Si
    sobrevive a la descarga (un cambio de opciones recarga la entry), el
    coordinator viejo sigue recargando integraciones con su copia de la
    escalera mientras el nuevo lleva la suya.
    """
    entry = MockConfigEntry(domain=DOMAIN, title="Velador", options=opciones)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    esperando = asyncio.Event()
    continuar = asyncio.Event()

    async def esperar(segundos):
        esperando.set()
        await continuar.wait()

    monkeypatch.setattr(modulo, "asyncio", SimpleNamespace(sleep=esperar))
    real_reload = hass.config_entries.async_reload
    reloads: list[str] = []

    async def _reload(entry_id: str) -> bool:
        if entry_id == entry.entry_id:
            return await real_reload(entry_id)
        reloads.append(entry_id)
        return True

    monkeypatch.setattr(hass.config_entries, "async_reload", _reload)
    for i in range(6):
        _, ids = await integracion(dominio=f"hub_{i}", n=5)
        for entity_id in ids:
            hass.states.async_set(entity_id, "unavailable")

    await coordinator.async_refresh()
    await coordinator.async_refresh()
    await asyncio.wait_for(esperando.wait(), timeout=2)
    assert len(reloads) == 1

    assert await hass.config_entries.async_unload(entry.entry_id)
    continuar.set()
    await hass.async_block_till_done()
    assert len(reloads) == 1, "la cola siguió recargando tras descargar la entry"
