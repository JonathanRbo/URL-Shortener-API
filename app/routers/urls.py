import io
import os
from datetime import datetime
from typing import List

import qrcode
import qrcode.constants
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app import models, schemas
from app.utils.shortener import generate_short_code, is_valid_custom_code

router = APIRouter(prefix="/urls", tags=["URLs"])

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")


def _count_clicks(db: Session, url_id: int) -> int:
    return (
        db.query(func.count(models.Visit.id))
        .filter(models.Visit.url_id == url_id)
        .scalar()
        or 0
    )


def _url_to_schema(db: Session, url: models.URL) -> schemas.URLOut:
    out = schemas.URLOut.model_validate(url)
    out.total_clicks = _count_clicks(db, url.id)
    return out


# ─── Create ──────────────────────────────────────────────────────────────────

@router.post(
    "/",
    response_model=schemas.URLOut,
    status_code=status.HTTP_201_CREATED,
    summary="Encurtar URL",
)
def create_url(
    url_data: schemas.URLCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Cria um link encurtado. Aceita:
    - `original_url` — URL de destino (obrigatório)
    - `title` — título amigável (opcional)
    - `custom_code` — slug personalizado, 3–20 chars alfanuméricos (opcional)
    - `expires_at` — data/hora de expiração ISO 8601 (opcional)
    """
    original_url = str(url_data.original_url)

    if url_data.custom_code:
        code = url_data.custom_code
        if not is_valid_custom_code(code):
            raise HTTPException(
                status_code=400,
                detail="Código inválido. Use 3–20 caracteres alfanuméricos ou hífens, sem palavras reservadas.",
            )
        if db.query(models.URL).filter(models.URL.short_code == code).first():
            raise HTTPException(status_code=409, detail="Esse código já está em uso")
        short_code = code
    else:
        # Attempt up to 5 times to find a unique code
        for _ in range(5):
            short_code = generate_short_code()
            if not db.query(models.URL).filter(models.URL.short_code == short_code).first():
                break
        else:
            raise HTTPException(status_code=500, detail="Não foi possível gerar código único")

    url = models.URL(
        original_url=original_url,
        short_code=short_code,
        title=url_data.title,
        user_id=current_user.id,
        expires_at=url_data.expires_at,
    )
    db.add(url)
    db.commit()
    db.refresh(url)
    return _url_to_schema(db, url)


# ─── List ────────────────────────────────────────────────────────────────────

@router.get("/", response_model=List[schemas.URLOut], summary="Listar meus links")
def list_urls(
    skip: int = Query(0, ge=0, description="Offset de paginação"),
    limit: int = Query(20, ge=1, le=100, description="Máximo de resultados"),
    active_only: bool = Query(False, description="Retornar apenas links ativos"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Lista todos os links do usuário autenticado, com suporte a paginação."""
    query = db.query(models.URL).filter(models.URL.user_id == current_user.id)

    if active_only:
        query = query.filter(models.URL.is_active.is_(True))

    urls = query.order_by(models.URL.created_at.desc()).offset(skip).limit(limit).all()
    return [_url_to_schema(db, url) for url in urls]


# ─── Get ─────────────────────────────────────────────────────────────────────

@router.get("/{url_id}", response_model=schemas.URLOut, summary="Detalhes de um link")
def get_url(
    url_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Retorna detalhes e total de cliques de um link específico."""
    url = (
        db.query(models.URL)
        .filter(models.URL.id == url_id, models.URL.user_id == current_user.id)
        .first()
    )
    if not url:
        raise HTTPException(status_code=404, detail="Link não encontrado")
    return _url_to_schema(db, url)


# ─── Update ──────────────────────────────────────────────────────────────────

@router.patch("/{url_id}", response_model=schemas.URLOut, summary="Atualizar link")
def update_url(
    url_id: int,
    update_data: schemas.URLUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Atualiza o título e/ou o status ativo de um link."""
    url = (
        db.query(models.URL)
        .filter(models.URL.id == url_id, models.URL.user_id == current_user.id)
        .first()
    )
    if not url:
        raise HTTPException(status_code=404, detail="Link não encontrado")

    if update_data.title is not None:
        url.title = update_data.title
    if update_data.is_active is not None:
        url.is_active = update_data.is_active

    db.commit()
    db.refresh(url)
    return _url_to_schema(db, url)


# ─── Delete ──────────────────────────────────────────────────────────────────

@router.delete(
    "/{url_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deletar link",
)
def delete_url(
    url_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Remove permanentemente um link e todos os seus dados de visitas."""
    url = (
        db.query(models.URL)
        .filter(models.URL.id == url_id, models.URL.user_id == current_user.id)
        .first()
    )
    if not url:
        raise HTTPException(status_code=404, detail="Link não encontrado")

    db.delete(url)
    db.commit()


# ─── QR Code ─────────────────────────────────────────────────────────────────

@router.get("/{url_id}/qr", summary="Gerar QR Code")
def get_qr_code(
    url_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Gera e retorna um QR Code PNG para o link encurtado.
    Pode ser exibido diretamente em browsers ou incorporado em `<img>`.
    """
    url = (
        db.query(models.URL)
        .filter(models.URL.id == url_id, models.URL.user_id == current_user.id)
        .first()
    )
    if not url:
        raise HTTPException(status_code=404, detail="Link não encontrado")

    short_url = f"{BASE_URL}/{url.short_code}"

    qr = qrcode.QRCode(
        version=1,
        box_size=10,
        border=4,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
    )
    qr.add_data(short_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1a1a2e", back_color="white")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="image/png",
        headers={
            "Content-Disposition": f'inline; filename="qr-{url.short_code}.png"',
            "Cache-Control": "max-age=3600",
        },
    )
