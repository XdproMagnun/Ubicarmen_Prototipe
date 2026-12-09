"""Regenera backend/seed_data.json desde backend/data/transit.geojson.

Uso (desde la raíz del repo):

    python backend/tools/build_seed.py
    python backend/tools/build_seed.py otra/entrada.geojson -o backend/seed_data.json

Toma de `transit.geojson` los tramos (`kind == "route"`) y las paradas
(`kind == "stop"`) de las 3 rutas. Une los tramos en un solo trazo por ruta y
redondea las coordenadas a 5 decimales (~1 m). Solo usa la librería estándar.
"""
import argparse
import json
import math
from pathlib import Path

RAIZ_BACKEND = Path(__file__).resolve().parents[1]
ENTRADA_POR_DEFECTO = RAIZ_BACKEND / "data" / "transit.geojson"
SALIDA_POR_DEFECTO = RAIZ_BACKEND / "seed_data.json"

# Orden de las rutas en la base de datos (id 1, 2, 3) y nombre que se publica.
RUTAS = [
    ("campus-3", "Campus III"),
    ("costera", "Costera"),
    ("laguna-terminos", "Laguna de Términos"),
]

FUENTE = "transit.geojson (tramos OSM y paradas estimadas de los carteles compartidos)"
NOTA = (
    "Trazos y paradas de referencia, no un registro GPS. Tres saltos del trazo de "
    "Campus III son aproximados (hasta ~1.5 km)."
)


def _metros(a: list[float], b: list[float]) -> float:
    """Distancia aproximada en metros entre dos pares [lon, lat]."""
    return math.hypot(
        (a[0] - b[0]) * 111320 * math.cos(math.radians(a[1])),
        (a[1] - b[1]) * 110574,
    )


def _encadenar(tramos: list[list[list[float]]]) -> list[list[float]]:
    """Une los tramos en un solo trazo: siempre pega el extremo más cercano.

    Prueba cada tramo como inicio (en los dos sentidos) y se queda con el orden
    que deja menos saltos largos.
    """
    if len(tramos) == 1:
        return tramos[0]

    def cadena(inicio: int, invertir: bool) -> list[list[list[float]]]:
        usados = [False] * len(tramos)
        primero = list(reversed(tramos[inicio])) if invertir else list(tramos[inicio])
        usados[inicio] = True
        partes = [primero]
        while len(partes) < len(tramos):
            cola = partes[-1][-1]
            mejor, mejor_dist, al_reves = None, float("inf"), False
            for i, tramo in enumerate(tramos):
                if usados[i]:
                    continue
                d_inicio = _metros(cola, tramo[0])
                d_fin = _metros(cola, tramo[-1])
                if d_inicio < mejor_dist:
                    mejor, mejor_dist, al_reves = i, d_inicio, False
                if d_fin < mejor_dist:
                    mejor, mejor_dist, al_reves = i, d_fin, True
            tramo = tramos[mejor]
            usados[mejor] = True
            partes.append(list(reversed(tramo)) if al_reves else list(tramo))
        return partes

    def costo(partes: list[list[list[float]]]) -> tuple[int, float, float]:
        saltos = [_metros(a[-1], b[0]) for a, b in zip(partes, partes[1:])]
        return (sum(1 for h in saltos if h > 50), round(max(saltos), 1), round(sum(saltos), 1))

    mejor = None
    for inicio in range(len(tramos)):
        for invertir in (False, True):
            partes = cadena(inicio, invertir)
            clave = costo(partes)
            if mejor is None or clave < mejor[0]:
                mejor = (clave, partes)
    return [punto for parte in mejor[1] for punto in parte]


def construir(entrada: Path) -> dict:
    if not entrada.is_file():
        raise SystemExit(f"No existe el archivo de entrada: {entrada}")

    features = json.loads(entrada.read_text(encoding="utf-8"))["features"]
    tramos = [f for f in features if (f.get("geometry") or {}).get("type") == "LineString"]
    puntos = [f for f in features if (f.get("geometry") or {}).get("type") == "Point"]

    rutas = []
    for ruta_id, (clave, nombre_ruta) in enumerate(RUTAS, start=1):
        tramos_ruta = [
            f["geometry"]["coordinates"] for f in tramos
            if f["properties"].get("routeId") == clave
        ]
        trazo = _encadenar(tramos_ruta) if tramos_ruta else []

        paradas = sorted(
            (
                f for f in puntos
                if f["properties"].get("kind") == "stop"
                and f["properties"].get("routeId") == clave
            ),
            key=lambda f: f["properties"]["number"],
        )
        rutas.append({
            "id": ruta_id,
            "nombre": nombre_ruta,
            "trazo": [{"lat": round(lat, 5), "lon": round(lon, 5)} for lon, lat in trazo],
            "paradas": [
                {
                    "nombre": f"Parada {f['properties']['number']}",
                    "lat": round(f["geometry"]["coordinates"][1], 5),
                    "lon": round(f["geometry"]["coordinates"][0], 5),
                }
                for f in paradas
            ],
        })

    return {"fuente": FUENTE, "nota": NOTA, "rutas": rutas}


def main() -> None:
    parser = argparse.ArgumentParser(description="Regenera backend/seed_data.json.")
    parser.add_argument("entrada", nargs="?", type=Path, default=ENTRADA_POR_DEFECTO,
                        help="transit.geojson de origen")
    parser.add_argument("-o", "--salida", type=Path, default=SALIDA_POR_DEFECTO,
                        help="archivo JSON de salida")
    args = parser.parse_args()

    datos = construir(args.entrada)
    args.salida.write_text(
        json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

    for ruta in datos["rutas"]:
        print(f"{ruta['id']} {ruta['nombre']}: trazo {len(ruta['trazo'])}, "
              f"paradas {len(ruta['paradas'])}")
    print(f"Paradas totales: {sum(len(r['paradas']) for r in datos['rutas'])}")
    print(f"Escrito: {args.salida}")


if __name__ == "__main__":
    main()
