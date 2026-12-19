"""
Configuración de SQLAlchemy para PostgreSQL.

Usar siempre el ORM (sesiones, queries con parámetros) y NUNCA construir
SQL concatenando strings, para evitar inyección SQL.
"""
import logging

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,  # evita conexiones muertas tras inactividad
    future=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

Base = declarative_base()


def log_database_url_diagnostic(raw_url: str) -> None:
    """
    Diagnóstico TEMPORAL de arranque: registra cómo se está interpretando
    DATABASE_URL (usuario, host, base y forma de la contraseña, NUNCA su
    valor). Sirve para depurar "password authentication failed" cuando la app
    corre en un hosting (Render) y no se puede inspeccionar el entorno a mano.

    Devuelve la contraseña? No: solo longitudes y banderas booleanas.
    """
    logger = logging.getLogger("bfb.database")
    try:
        parsed = make_url(raw_url)
    except Exception as error:  # noqa: BLE001 - solo diagnóstico, no debe tumbar el arranque
        logger.error("DATABASE_URL no se pudo interpretar (%s)", type(error).__name__)
        return

    password = parsed.password or ""
    # Trozo "usuario:password" tal cual llega en la variable, sin decodificar %XX.
    raw_userinfo = ""
    if "://" in raw_url:
        despues_del_esquema = raw_url.split("://", 1)[1]
        if "@" in despues_del_esquema:
            raw_userinfo = despues_del_esquema.rsplit("@", 1)[0]
    raw_password = raw_userinfo.split(":", 1)[1] if ":" in raw_userinfo else ""

    logger.info(
        "DATABASE_URL diagnostico: driver=%s usuario=%r host=%r puerto=%r base=%r "
        "query=%s longitud_password=%d longitud_password_cruda=%d "
        "escape_porcentaje_en_cruda=%s password_cambia_al_decodificar=%s "
        "password_con_espacios=%s password_no_ascii=%s url_con_espacios_alrededor=%s "
        "url_con_comillas=%s",
        parsed.drivername,
        parsed.username,
        parsed.host,
        parsed.port,
        parsed.database,
        dict(parsed.query),
        len(password),
        len(raw_password),
        "%" in raw_password,
        raw_password != password,
        any(caracter.isspace() for caracter in password),
        any(ord(caracter) > 127 for caracter in password),
        raw_url != raw_url.strip(),
        raw_url.lstrip()[:1] in ('"', "'"),
    )


def get_db():
    """Dependencia de FastAPI: entrega una sesión de BD y garantiza su cierre."""
    database_session = SessionLocal()
    try:
        yield database_session
    finally:
        database_session.close()
