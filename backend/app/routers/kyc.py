"""Rutas para carga segura y consulta de documentos de verificación KYC."""

from pathlib import Path
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import UPLOADS_DIR
from app.database import get_db
from app.models import Usuario
from app.schemas import KycUploadResponse
from app.security import get_current_user
from app.services.email_service import enviar_correo_kyc_verificado
from app.utils.time_utils import ahora_cdmx

router = APIRouter(tags=["Verificación KYC"])

MAX_KYC_BYTES = 5 * 1024 * 1024  # Límite estricto de 5 MB
EXTENSIONES_PERMITIDAS = {".jpg", ".jpeg", ".png", ".pdf"}
TIPOS_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
}


def _validar_magic_bytes(extension: str, contenido: bytes) -> bool:
    """Comprueba que la firma binaria real coincida con la extensión declarada."""
    if extension in (".jpg", ".jpeg"):
        return contenido.startswith(b"\xff\xd8\xff")
    if extension == ".png":
        return contenido.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == ".pdf":
        return contenido.startswith(b"%PDF-")
    return False


@router.post("/api/kyc/upload", response_model=KycUploadResponse)
async def subir_documento_kyc(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    usuario_actual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Valida extensión, tamaño (máx. 5 MB) y magic bytes; guarda el documento y verifica el KYC."""
    nombre_original = (file.filename or "").strip()
    extension = Path(nombre_original).suffix.lower()

    if extension not in EXTENSIONES_PERMITIDAS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato no permitido: solo se aceptan archivos .jpg, .jpeg, .png o .pdf",
        )

    # Lee un byte adicional sobre el límite para detectar archivos > 5 MB sin agotar memoria
    contenido = await file.read(MAX_KYC_BYTES + 1)
    await file.close()

    if not contenido:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo enviado está vacío",
        )
    if len(contenido) > MAX_KYC_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="El archivo excede el tamaño máximo permitido de 5 MB",
        )
    if not _validar_magic_bytes(extension, contenido):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El contenido real del archivo no corresponde a una imagen JPG/PNG ni a un PDF válido",
        )

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    nombre_seguro = f"kyc_{usuario_actual.id}_{uuid.uuid4().hex}{extension}"
    ruta_destino = (UPLOADS_DIR / nombre_seguro).resolve()

    ruta_destino.write_bytes(contenido)

    usuario_actual.estado_kyc = "VERIFICADA"
    usuario_actual.documento_ruta = nombre_seguro
    db.add(usuario_actual)
    db.commit()
    db.refresh(usuario_actual)

    # Notificación de confirmación de cuenta VERIFICADA en segundo plano
    background_tasks.add_task(
        enviar_correo_kyc_verificado,
        destinatario_email=usuario_actual.email,
        nombre_titular=usuario_actual.nombre_completo,
        numero_cuenta=usuario_actual.numero_cuenta,
        fecha=ahora_cdmx(),
    )

    return KycUploadResponse(
        mensaje="Identificación verificada correctamente",
        estado_kyc=usuario_actual.estado_kyc,
        documento_ruta=nombre_seguro,
    )


@router.get("/api/kyc/document")
def obtener_documento_kyc(usuario_actual: Usuario = Depends(get_current_user)):
    """Devuelve el archivo de identificación KYC del propio usuario autenticado."""
    if not usuario_actual.documento_ruta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aún no has subido un documento de verificación KYC",
        )

    nombre_archivo = Path(usuario_actual.documento_ruta).name
    ruta_base = UPLOADS_DIR.resolve()
    ruta_archivo = (ruta_base / nombre_archivo).resolve()

    # Evita path traversal asegurando que el archivo esté dentro de UPLOADS_DIR
    if not ruta_archivo.is_relative_to(ruta_base) or not ruta_archivo.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El archivo KYC registrado no se encuentra disponible en el servidor",
        )

    media_type = TIPOS_MIME.get(ruta_archivo.suffix.lower(), "application/octet-stream")
    return FileResponse(path=ruta_archivo, media_type=media_type, filename=nombre_archivo)
