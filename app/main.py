"""
URL Shortener API — entry point
Run: uvicorn app.main:app --reload
Docs: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine
from app import models  # noqa: F401 — registers ORM models with Base.metadata
from app.routers import auth, urls, analytics


# ─── Lifespan ────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create DB tables on startup."""
    Base.metadata.create_all(bind=engine)
    print("✅  Database ready")
    yield
    print("👋  Shutdown complete")


# ─── Rate Limiter ─────────────────────────────────────────────────────────────

limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])


# ─── App ─────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="🔗 URL Shortener",
    description="""
API para encurtar URLs com analytics em tempo real.

## Fluxo básico
1. **POST /auth/register** — crie uma conta
2. **POST /auth/login** — obtenha seu JWT
3. **POST /urls/** — encurte um link
4. Acesse `/{short_code}` — redireciona e registra a visita
5. **GET /analytics/{url_id}** — veja os dados de acesso

## Funcionalidades
- ✅ JWT Auth (register / login / me)
- ✅ Código automático (7 chars) ou slug personalizado
- ✅ Data de expiração para links temporários
- ✅ Analytics: cliques totais, IPs únicos, cliques por dia, top referers
- ✅ QR Code PNG gerado on-the-fly
- ✅ Rate limiting (60 req/min no redirect, 200 req/min geral)
- ✅ CORS configurado
    """,
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ─────────────────────────────────────────────────────────────────

app.include_router(auth.router)
app.include_router(urls.router)
app.include_router(analytics.router)


# ─── Root ────────────────────────────────────────────────────────────────────

@app.get("/", tags=["Root"], summary="Health check")
def root():
    return {
        "status": "ok",
        "service": "URL Shortener API",
        "version": "1.0.0",
        "docs": "/docs",
    }


# ─── Redirect (catch-all) ────────────────────────────────────────────────────

@app.get("/{short_code}", include_in_schema=False)
@limiter.limit("60/minute")
def redirect(short_code: str, request: Request):
    """
    Resolve a short code → original URL, record the visit, and redirect.
    Returns 404 if not found, 410 if inactive or expired.
    """
    db: Session = SessionLocal()
    try:
        url = (
            db.query(models.URL)
            .filter(models.URL.short_code == short_code)
            .first()
        )

        if not url:
            raise HTTPException(
                status_code=404, detail=f"Link '{short_code}' não encontrado"
            )

        if not url.is_active:
            raise HTTPException(status_code=410, detail="Este link foi desativado")

        if url.expires_at and url.expires_at < datetime.utcnow():
            raise HTTPException(status_code=410, detail="Este link expirou")

        # Record visit
        visit = models.Visit(
            url_id=url.id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            referer=request.headers.get("referer"),
        )
        db.add(visit)
        db.commit()

        return RedirectResponse(url=url.original_url, status_code=302)

    finally:
        db.close()
