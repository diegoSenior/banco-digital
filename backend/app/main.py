"""Aplicación principal de FastAPI para la plataforma bancaria NopalPay."""

from contextlib import asynccontextmanager
from decimal import Decimal
import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import FRONTEND_DIR, FRONTEND_INDEX
from app.database import Base, SessionLocal, engine
from app.models import Movimiento, Usuario
from app.routers import auth, depositos, kyc, reportes, servicios, transferencias
from app.security import hash_password, verify_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nopalpay.main")


def _traducir_error_validacion(error: dict) -> dict[str, str]:
    """Convierte cada error individual de Pydantic a un mensaje claro en español."""
    ubicacion = [str(parte) for parte in error.get("loc", []) if parte != "body"]
    campo = ".".join(ubicacion) if ubicacion else "solicitud"
    tipo = error.get("type", "")
    mensaje_original = str(error.get("msg", "Valor inválido"))

    if tipo == "missing":
        mensaje = f"El campo '{campo}' es obligatorio."
    elif "email" in tipo or "email" in mensaje_original.lower():
        mensaje = "El formato del correo electrónico no es válido."
    elif tipo == "string_too_short":
        min_len = error.get("ctx", {}).get("min_length", "")
        mensaje = f"El campo '{campo}' debe tener al menos {min_len} caracteres."
    elif tipo == "string_too_long":
        max_len = error.get("ctx", {}).get("max_length", "")
        mensaje = f"El campo '{campo}' no debe exceder {max_len} caracteres."
    elif tipo == "json_invalid":
        mensaje = "El cuerpo JSON enviado está mal formado."
    elif mensaje_original.startswith("Value error, "):
        mensaje = mensaje_original.removeprefix("Value error, ")
    else:
        mensaje = mensaje_original

    return {"campo": campo, "mensaje": mensaje}


def _migrar_esquema_movimientos() -> None:
    """Migra columnas nuevas y asegura TIMESTAMPTZ en fechas si la base de datos ya existía previamente."""
    sentencias = [
        "ALTER TABLE movimientos ADD COLUMN IF NOT EXISTS tipo VARCHAR(30) NOT NULL DEFAULT 'TRANSFERENCIA_INTERNA';",
        "ALTER TABLE movimientos ADD COLUMN IF NOT EXISTS cuenta_destino_externa VARCHAR(20) NULL;",
        "ALTER TABLE movimientos ADD COLUMN IF NOT EXISTS beneficiario_nombre VARCHAR(120) NULL;",
        "ALTER TABLE movimientos ALTER COLUMN cuenta_origen_id DROP NOT NULL;",
        "ALTER TABLE movimientos ALTER COLUMN cuenta_destino_id DROP NOT NULL;",
    ]
    # Convierte columnas TIMESTAMP naive legadas (almacenadas en UTC) a TIMESTAMPTZ de forma idempotente
    migracion_tz = [
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'usuarios'
                  AND column_name = 'creado_en'
                  AND data_type = 'timestamp without time zone'
            ) THEN
                ALTER TABLE usuarios
                ALTER COLUMN creado_en TYPE TIMESTAMPTZ
                USING creado_en AT TIME ZONE 'UTC';
            END IF;
        END $$;
        """,
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'movimientos'
                  AND column_name = 'creado_en'
                  AND data_type = 'timestamp without time zone'
            ) THEN
                ALTER TABLE movimientos
                ALTER COLUMN creado_en TYPE TIMESTAMPTZ
                USING creado_en AT TIME ZONE 'UTC';
            END IF;
        END $$;
        """,
    ]
    with engine.begin() as conexion:
        for sql in sentencias:
            conexion.execute(text(sql))
        for sql_tz in migracion_tz:
            conexion.execute(text(sql_tz))


def _inicializar_datos_semilla() -> None:
    """Migra columnas faltantes y asegura las 3 cuentas semilla con hash bcrypt válido."""
    Base.metadata.create_all(bind=engine)
    _migrar_esquema_movimientos()

    db = SessionLocal()
    try:
        # Si existe el usuario legado cliente@nopalpay.mx de la Fase 1 en la cuenta 1000000002,
        # se actualiza a Melisa Zetina para mantener consistencia en el volumen persistente.
        melisa_existente = db.query(Usuario).filter(Usuario.email == "melisa@nopalpay.mx").first()
        legado_cliente = db.query(Usuario).filter(Usuario.email == "cliente@nopalpay.mx").first()
        if legado_cliente is not None and melisa_existente is None:
            legado_cliente.nombre_completo = "Melisa Zetina"
            legado_cliente.email = "melisa@nopalpay.mx"
            legado_cliente.saldo = Decimal("5000.00")
            legado_cliente.estado_kyc = "PENDIENTE"
            legado_cliente.password_hash = hash_password("Demo1234!")
            db.add(legado_cliente)
            db.flush()

        semillas = [
            {
                "nombre_completo": "Diego Rangel",
                "email": "diego@nopalpay.mx",
                "numero_cuenta": "1000000001",
                "clabe": "012180001000000001",
                "saldo": Decimal("15000.00"),
                "estado_kyc": "VERIFICADA",
            },
            {
                "nombre_completo": "Melisa Zetina",
                "email": "melisa@nopalpay.mx",
                "numero_cuenta": "1000000002",
                "clabe": "012180001000000002",
                "saldo": Decimal("5000.00"),
                "estado_kyc": "PENDIENTE",
            },
            {
                "nombre_completo": "Alma Suárez",
                "email": "alma@nopalpay.mx",
                "numero_cuenta": "1000000003",
                "clabe": "012180001000000003",
                "saldo": Decimal("8500.00"),
                "estado_kyc": "VERIFICADA",
            },
        ]

        usuarios_semilla: dict[str, Usuario] = {}
        for semilla in semillas:
            usuario = db.query(Usuario).filter(Usuario.email == semilla["email"]).first()
            if usuario is None:
                usuario = Usuario(
                    nombre_completo=semilla["nombre_completo"],
                    email=semilla["email"],
                    password_hash=hash_password("Demo1234!"),
                    numero_cuenta=semilla["numero_cuenta"],
                    clabe=semilla["clabe"],
                    saldo=semilla["saldo"],
                    estado_kyc=semilla["estado_kyc"],
                )
                db.add(usuario)
                db.flush()
            elif not verify_password("Demo1234!", usuario.password_hash):
                usuario.password_hash = hash_password("Demo1234!")
                db.add(usuario)
            usuarios_semilla[semilla["email"]] = usuario

        # Inserta 2 movimientos iniciales de ejemplo si la tabla está vacía
        if db.query(Movimiento).count() == 0:
            diego = usuarios_semilla.get("diego@nopalpay.mx")
            melisa = usuarios_semilla.get("melisa@nopalpay.mx")
            if diego and melisa:
                db.add_all(
                    [
                        Movimiento(
                            folio="NP-SEED0001",
                            tipo="TRANSFERENCIA_INTERNA",
                            cuenta_origen_id=diego.id,
                            cuenta_destino_id=melisa.id,
                            beneficiario_nombre=melisa.nombre_completo,
                            monto=Decimal("500.00"),
                            concepto="Depósito inicial de bienvenida NopalPay",
                        ),
                        Movimiento(
                            folio="NP-SEED0002",
                            tipo="TRANSFERENCIA_INTERNA",
                            cuenta_origen_id=melisa.id,
                            cuenta_destino_id=diego.id,
                            beneficiario_nombre=diego.nombre_completo,
                            monto=Decimal("250.00"),
                            concepto="Pago compartido de servicios",
                        ),
                    ]
                )

        db.commit()
        logger.info("Verificación de 3 cuentas semilla y esquema de movimientos completada.")
    except Exception as error:
        db.rollback()
        logger.error("Error durante la inicialización semilla: %s", error)
        raise
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ciclo de vida de arranque y cierre de la aplicación FastAPI."""
    _inicializar_datos_semilla()
    yield


app = FastAPI(
    title="NopalPay API",
    description="API bancaria digital de NopalPay - Transferencias universales, servicios, recargas, KYC y PDFs.",
    version="0.3.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def manejar_error_validacion(_request: Request, exc: RequestValidationError):
    """Traduce los errores 422 de Pydantic a JSON limpio en español."""
    errores_limpios = [_traducir_error_validacion(err) for err in exc.errors()]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Datos inválidos: revisa los campos enviados",
            "errores": errores_limpios,
        },
    )


@app.exception_handler(Exception)
async def manejar_error_inesperado(_request: Request, exc: Exception):
    """Evita exponer stack traces crudos ante errores no controlados."""
    logger.exception("Error inesperado no controlado: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Error interno del servidor. Por favor, intenta nuevamente."},
    )


# Registro de enrutadores de negocio
app.include_router(auth.router)
app.include_router(kyc.router)
app.include_router(transferencias.router)
app.include_router(servicios.router)
app.include_router(depositos.router)
app.include_router(reportes.router)


@app.get("/", include_in_schema=False)
def obtener_inicio():
    """Sirve la aplicación web de NopalPay."""
    if FRONTEND_INDEX.exists():
        return FileResponse(FRONTEND_INDEX, media_type="text/html")
    return {"mensaje": "NopalPay - Tu lana bien blindada | Sistema Activo"}


@app.get("/styles.css", include_in_schema=False)
def obtener_estilos():
    """Sirve la hoja de estilos personalizada del frontend sin interferir con /api/* ni /docs."""
    ruta_css = FRONTEND_DIR / "styles.css"
    if not ruta_css.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo de estilos no encontrado.")
    return FileResponse(ruta_css, media_type="text/css")


@app.get("/app.js", include_in_schema=False)
def obtener_script():
    """Sirve el script principal del frontend sin interferir con /api/* ni /docs."""
    ruta_js = FRONTEND_DIR / "app.js"
    if not ruta_js.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo JavaScript no encontrado.")
    return FileResponse(ruta_js, media_type="application/javascript")


@app.get("/api/health", tags=["Sistema"])
def verificar_salud():
    """Verifica que el servicio API y la conexión con PostgreSQL estén activos."""
    try:
        with engine.connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible establecer conexión con la base de datos PostgreSQL.",
        ) from error

    return {"status": "ok", "banco": "NopalPay"}
