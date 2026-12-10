"""Rutas de autenticación, registro y consulta de perfil bancario."""

from decimal import Decimal
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Usuario
from app.schemas import AuthResponse, LoginRequest, MeResponse, RegisterRequest, UsuarioResponse
from app.security import create_access_token, get_current_user, hash_password, verify_password
from app.services.email_service import enviar_correo_bienvenida
from app.services.movimientos_service import obtener_historial_usuario

router = APIRouter(tags=["Autenticación y Perfil"])


def _generar_cuenta_y_clabe_unicas(db: Session) -> tuple[str, str]:
    """Genera un número de cuenta único de 10 dígitos y su CLABE de 18 dígitos."""
    for _ in range(25):
        numero_cuenta = "10" + f"{secrets.randbelow(10**8):08d}"
        clabe = f"01218000{numero_cuenta}"
        existe = (
            db.query(Usuario.id)
            .filter((Usuario.numero_cuenta == numero_cuenta) | (Usuario.clabe == clabe))
            .first()
        )
        if not existe:
            return numero_cuenta, clabe
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="No fue posible asignar un número de cuenta único. Intenta de nuevo.",
    )


@router.post("/api/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def registrar_usuario(
    datos: RegisterRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Registra un nuevo usuario con bono de bienvenida de $1,000.00 MXN y KYC pendiente."""
    existente = db.query(Usuario).filter(Usuario.email == datos.email).first()
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo electrónico ya se encuentra registrado",
        )

    numero_cuenta, clabe = _generar_cuenta_y_clabe_unicas(db)
    nuevo_usuario = Usuario(
        nombre_completo=datos.nombre_completo,
        email=datos.email,
        password_hash=hash_password(datos.password),
        numero_cuenta=numero_cuenta,
        clabe=clabe,
        saldo=Decimal("1000.00"),
        estado_kyc="PENDIENTE",
    )
    db.add(nuevo_usuario)
    db.commit()
    db.refresh(nuevo_usuario)

    # Correo de bienvenida no bloqueante con cuenta, CLABE y aviso de límite KYC inicial
    background_tasks.add_task(
        enviar_correo_bienvenida,
        destinatario_email=nuevo_usuario.email,
        nombre_titular=nuevo_usuario.nombre_completo,
        numero_cuenta=nuevo_usuario.numero_cuenta,
        clabe=nuevo_usuario.clabe,
        saldo_inicial=nuevo_usuario.saldo,
        fecha=nuevo_usuario.creado_en,
    )

    token = create_access_token({"sub": str(nuevo_usuario.id), "email": nuevo_usuario.email})
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        usuario=UsuarioResponse.model_validate(nuevo_usuario),
    )


@router.post("/api/auth/login", response_model=AuthResponse)
def iniciar_sesion(datos: LoginRequest, db: Session = Depends(get_db)):
    """Valida credenciales del usuario y entrega un token JWT Bearer."""
    usuario = db.query(Usuario).filter(Usuario.email == datos.email).first()
    if not usuario or not verify_password(datos.password, usuario.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales inválidas: correo o contraseña incorrectos",
        )

    token = create_access_token({"sub": str(usuario.id), "email": usuario.email})
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        usuario=UsuarioResponse.model_validate(usuario),
    )


@router.get("/api/me", response_model=MeResponse)
def obtener_perfil(
    usuario_actual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Devuelve los datos del usuario autenticado y su historial reciente de movimientos."""
    movimientos = obtener_historial_usuario(db, usuario_actual.id, limite=50)
    return MeResponse(
        id=usuario_actual.id,
        nombre_completo=usuario_actual.nombre_completo,
        email=usuario_actual.email,
        numero_cuenta=usuario_actual.numero_cuenta,
        clabe=usuario_actual.clabe,
        saldo=usuario_actual.saldo,
        estado_kyc=usuario_actual.estado_kyc,
        documento_ruta=usuario_actual.documento_ruta,
        creado_en=usuario_actual.creado_en,
        movimientos=movimientos,
    )
