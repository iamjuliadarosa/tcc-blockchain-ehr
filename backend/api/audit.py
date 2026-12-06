from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel

from backend.services.blockchain_service import access_audit
from backend.security.dependencies import exigir_administrador


router = APIRouter(
    prefix="/audit",
    tags=["Auditoria"],
    dependencies=[Depends(exigir_administrador)]
)


class AccessAuditResponse(BaseModel):
    access_id: int
    patient: str
    requester: str
    file_id: str
    consent_id: int
    authorized: bool
    retrieved: bool
    timestamp: int
    timestamp_iso: str


def obter_registro(access_id: int) -> AccessAuditResponse:
    """
    Consulta um registro de auditoria na blockchain.
    """

    total = access_audit.functions.getTotalAccessRecords().call()

    if access_id > total:
        raise HTTPException(
            status_code=404,
            detail="Registro de auditoria não encontrado."
        )

    registro = access_audit.functions.getAccessRecord(
        access_id
    ).call()

    (
        patient,
        requester,
        file_id,
        consent_id,
        authorized,
        retrieved,
        timestamp
    ) = registro

    return AccessAuditResponse(
        access_id=access_id,
        patient=patient,
        requester=requester,
        file_id="0x" + bytes(file_id).hex(),
        consent_id=consent_id,
        authorized=authorized,
        retrieved=retrieved,
        timestamp=timestamp,
        timestamp_iso=datetime.fromtimestamp(
            timestamp,
            tz=timezone.utc
        ).isoformat()
    )


@router.get(
    "/",
    summary="Consultar histórico de auditoria",
    description=(
        "Retorna todos os registros de tentativas de acesso "
        "armazenados no contrato AccessAudit."
    )
)
def listar_auditorias():

    try:
        total = access_audit.functions.getTotalAccessRecords().call()

        registros = [
            obter_registro(access_id)
            for access_id in range(1, total + 1)
        ]

        return {
            "total": total,
            "records": registros
        }

    except HTTPException:
        raise

    except Exception as erro:
        raise HTTPException(
            status_code=502,
            detail="Não foi possível consultar os registros de auditoria."
        )


@router.get(
    "/{access_id}",
    response_model=AccessAuditResponse,
    summary="Consultar registro de auditoria",
    description=(
        "Consulta um registro específico pelo seu identificador "
        "na blockchain."
    )
)
def consultar_auditoria(
    access_id: int = Path(ge=1)
):

    try:
        return obter_registro(access_id)

    except HTTPException:
        raise

    except Exception as erro:
        raise HTTPException(
            status_code=502,
            detail=f"Erro ao consultar registro: {str(erro)}"
        )
