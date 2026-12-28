"""Que el pin de habluetooth no se quede atrás cuando sube el arnés.

`requirements_test.txt` fija habluetooth a mano porque nadie en la cadena lo
fija y la 10.0.0 rompió el fixture de bluetooth del arnés. Ese pin tiene que
ser el que exige la versión de HA que trae el arnés: si se sube
`pytest-homeassistant-custom-component` y el pin se queda, las pruebas corren
contra un habluetooth que ninguna casa con esa versión de HA tiene. Lo que
manda HA está en su `package_constraints.txt`.
"""

from __future__ import annotations

import importlib.metadata
import re
from pathlib import Path

import homeassistant

RAIZ = Path(__file__).resolve().parent.parent


def _pin(texto: str, paquete: str) -> str | None:
    encontrado = re.search(
        rf"^{re.escape(paquete)}==([^\s#;]+)", texto, flags=re.MULTILINE | re.IGNORECASE
    )
    return encontrado.group(1) if encontrado else None


def test_habluetooth_es_el_que_pide_home_assistant() -> None:
    restricciones = Path(homeassistant.__file__).parent / "package_constraints.txt"
    de_ha = _pin(restricciones.read_text(encoding="utf-8"), "habluetooth")
    assert de_ha, "HA dejó de fijar habluetooth: revisa si el pin a mano sigue haciendo falta"

    del_repo = _pin((RAIZ / "requirements_test.txt").read_text(encoding="utf-8"), "habluetooth")
    assert del_repo == de_ha, (
        f"requirements_test.txt fija habluetooth {del_repo} y HA pide {de_ha}"
    )
    assert importlib.metadata.version("habluetooth") == de_ha
