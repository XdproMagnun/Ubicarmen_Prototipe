"""Base de datos SQLAlchemy (SQLite) para RutaSegura Carmen.

Rol: 1. Simple y con state en app.state para poder correr tests aislados.
"""
import logging
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DEFAULT_DB_URL = "sqlite:///./data/rutasegura.db"


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str = DEFAULT_DB_URL):
    if database_url.startswith("sqlite"):
        # SQLite no crea el directorio padre; lo garantizamos (data/db, /data, etc.)
        # La ruta absoluta se respeta tal cual: quitarle la "/" inicial la volvería
        # relativa y el contenedor escribiría en /app/data en vez de /data.
        ruta_archivo = database_url.split("sqlite:///", 1)[-1]
        padre = Path(ruta_archivo).parent
        if str(padre) not in ("", ".", "/"):
            try:
                padre.mkdir(parents=True, exist_ok=True)
            except OSError as exc:  # montaje de solo lectura: falla al conectar, no aquí
                logging.getLogger(__name__).warning(
                    "No se pudo crear el directorio %s: %s", padre, exc
                )
        # check_same_thread=False: FastAPI corre endpoints sync en un threadpool.
        return create_engine(database_url, connect_args={"check_same_thread": False})
    return create_engine(database_url)


def make_session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def ensure_position_index(engine) -> None:
    """Garantiza la regla `unit_id + timestamp` en bases de datos ya creadas.

    `Base.metadata.create_all` solo crea la restricción en bases nuevas. Si la
    base vieja (dev o /data) no la tiene, se borran las filas repetidas (queda el
    id más bajo) y se crea el índice único. Si ya existe, no se toca nada: el
    arranque no recorre la tabla.
    """
    inspector = inspect(engine)
    if "positions" not in inspector.get_table_names():
        return

    claves_unicas = {
        tuple(ix["column_names"])
        for ix in inspector.get_indexes("positions")
        if ix.get("unique")
    }
    claves_unicas.update(
        tuple(uc["column_names"]) for uc in inspector.get_unique_constraints("positions")
    )
    if ("unit_id", "timestamp") in claves_unicas:
        return

    with engine.begin() as conn:
        borradas = conn.execute(text(
            "DELETE FROM positions WHERE id NOT IN "
            "(SELECT MIN(id) FROM positions GROUP BY unit_id, timestamp)"
        )).rowcount
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_positions_unit_timestamp "
            "ON positions (unit_id, timestamp)"
        ))
    if borradas:
        logging.getLogger(__name__).info(
            "positions: %s fila(s) repetida(s) borrada(s) al crear el índice único",
            borradas,
        )
