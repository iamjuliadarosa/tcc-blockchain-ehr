
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, HTTPException
from backend.api.audit import router as audit_router
from backend.api.files import router as files_router
from backend.api.consents import router as consents_router
from backend.api.identities import router as identities_router
from backend.api import auth
from backend.services.blockchain_service import w3


app = FastAPI(
    title="API - Blockchain Consent-Based EHR",
    description=(
        "API para gerenciamento de consentimentos "
        "de pacientes em registros eletrônicos de saúde."
    ),
    version="1.0.0"
)

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static",
)


@app.get("/login", include_in_schema=False)
def pagina_login():
    return FileResponse(FRONTEND_DIR / "index.html")

@app.get("/painel-paciente", include_in_schema=False)
def pagina_paciente():
    return FileResponse(
        FRONTEND_DIR / "paciente.html",
        headers={"Cache-Control": "no-store"}
    )

@app.get("/painel-profissional", include_in_schema=False)
def painel_profissional():
    return FileResponse(
        FRONTEND_DIR / "profissional.html",
        headers={"Cache-Control": "no-store"},
    )

# Registra as rotas de consentimento
app.include_router(auth.router)
app.include_router(identities_router)
app.include_router(consents_router)
app.include_router(audit_router)
app.include_router(files_router)


@app.get("/")
def inicio():
    return {
        "message": "API Blockchain Consent-Based EHR",
        "status": "online"
    }


@app.get("/health")
def verificar_saude():
    if not w3.is_connected():
        raise HTTPException(
            status_code=503,
            detail="Blockchain indisponível"
        )

    return {
        "api": "online",
        "blockchain": "conectada",
        "network": "Ganache",
        "block_number": w3.eth.block_number
    }
