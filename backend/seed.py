"""Datos semilla: 3 rutas reales de Ciudad del Carmen y 9 unidades ficticias.

Las rutas (trazo y paradas) salen de `seed_data.json`, generado desde
`transit.geojson` con `python backend/tools/build_seed.py`: tramos de OSM y
paradas estimadas de los carteles compartidos. Son datos de referencia, no un
registro GPS. Las unidades y sus tokens son de demo; en producción/deploy real
deben rotarse.
"""
import json
import secrets
from pathlib import Path

from sqlalchemy.orm import Session

from .models import Route, Unit

RUTAS_ARCHIVO = Path(__file__).with_name("seed_data.json")
UNIDADES_POR_RUTA = 3


def rutas_semilla() -> list[dict]:
    """Rutas del archivo incluido en el paquete (trazo y paradas)."""
    return json.loads(RUTAS_ARCHIVO.read_text(encoding="utf-8"))["rutas"]


def seed_rutas_y_unidades(db: Session) -> None:
    """Deja las rutas del archivo y crea las unidades solo si no hay (idempotente).

    Las rutas se sincronizan siempre: una base vieja con los datos de ejemplo
    se reemplaza por las rutas reales al arrancar.
    """
    rutas = rutas_semilla()

    for datos in rutas:
        ruta = db.get(Route, datos["id"])
        if ruta is None:
            ruta = Route(id=datos["id"])
            db.add(ruta)
        ruta.nombre = datos["nombre"]
        ruta.trazo = datos["trazo"]
        ruta.paradas = datos["paradas"]
    db.commit()

    if db.query(Unit).count() == 0:
        for ruta in rutas:
            for n in range(1, UNIDADES_POR_RUTA + 1):
                db.add(Unit(
                    nombre=f"Unidad {((ruta['id'] - 1) * UNIDADES_POR_RUTA) + n}",
                    route_id=ruta["id"],
                    qr_token=secrets.token_hex(6).upper(),
                    driver_token=secrets.token_hex(16),
                ))
        db.commit()
