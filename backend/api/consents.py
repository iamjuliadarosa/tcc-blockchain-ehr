from datetime import datetime, timezone
from pydantic import BaseModel
from web3 import Web3
from fastapi import APIRouter, HTTPException, Path, Depends

from backend.security.dependencies import (
    obter_usuario_autenticado,
    exigir_paciente,
    exigir_paciente_com_csrf,
    exigir_csrf,
)

from backend.schemas.consents import (
    ConsentGrantRequest,
    ConsentAuthorizeRequest,
    ConsentListItem,
    ConsentRecipientItem,
    ConsentReceivedItem
)

from backend.services.blockchain_service import consent_manager

from backend.services.consent_service import (
    conceder_consentimento,
    revogar_consentimento,
    autorizar_acesso,
)

from backend.services.user_service import (
    listar_destinatarios_elegiveis,
    consultar_destinatario_elegivel,
    buscar_usuario_por_endereco
)

router = APIRouter(
    prefix="/consents",
    tags=["Consentimentos"],
    dependencies=[Depends(obter_usuario_autenticado)],
)


TIPOS_CONSENTIMENTO = {
    0: "HISTORICO_COMPLETO",
    1: "CATEGORIA",
    2: "ARQUIVOS_ESPECIFICOS",
}

CATEGORIAS_VALIDAS = {
    Web3.keccak(text="RESULTADOS_LABORATORIAIS"):
        "RESULTADOS_LABORATORIAIS",
    Web3.keccak(text="EXAMES_IMAGEM"):
        "EXAMES_IMAGEM",
    Web3.keccak(text="HISTORICO_MEDICO"):
        "HISTORICO_MEDICO",
}


class ConsentResponse(BaseModel):
    consent_id: int
    patient: str
    recipient: str
    consent_type: str
    category: str | None
    file_ids: list[str]
    expires_at: int
    expires_at_iso: str
    active: bool
    valid: bool

# =========================================================
# LISTAR CONSENTIMENTOS DO PACIENTE
# =========================================================

@router.get("/mine", response_model=list[ConsentListItem])
def listar_meus_consentimentos(
    usuario: dict = Depends(exigir_paciente),
):
    """
    Lista os consentimentos concedidos pelo paciente
    autenticado, incluindo revogados e expirados.
    """

    paciente = Web3.to_checksum_address(
        usuario["account_address"]
    )

    try:
        # Buscar eventos de concessão desse paciente.
        eventos = (
            consent_manager.events
            .ConsentGranted()
            .get_logs(
                from_block=0,
                to_block="latest",
                argument_filters={
                    "patient": paciente
                },
            )
        )

        consentimentos = []

        for evento in eventos:
            consent_id = int(
                evento["args"]["consentId"]
            )

            (
                titular,
                destinatario,
                tipo,
                categoria_bytes,
                arquivos,
                expiracao,
                ativo,
                valido,
            ) = consent_manager.functions.getConsentStatus(
                consent_id
            ).call()

            # Verificação adicional de titularidade.
            if Web3.to_checksum_address(titular) != paciente:
                continue

            consentimentos.append(
                ConsentListItem(
                    consent_id=consent_id,
                    consent_type=TIPOS_CONSENTIMENTO.get(
                        tipo,
                        "DESCONHECIDO",
                    ),
                    category=CATEGORIAS_VALIDAS.get(
                        categoria_bytes
                    ),
                    file_count=len(arquivos),
                    expires_at_iso=datetime.fromtimestamp(
                        expiracao,
                        tz=timezone.utc,
                    ).isoformat(),
                    active=ativo,
                    valid=valido,
                )
            )

        # Consentimentos mais recentes primeiro.
        consentimentos.sort(
            key=lambda item: item.consent_id,
            reverse=True,
        )

        return consentimentos

    except Exception:
        raise HTTPException(
            status_code=502,
            detail=(
                "Não foi possível consultar os "
                "consentimentos na blockchain."
            ),
        )

# =========================================================
# LISTAR DESTINATARIOS ELEGIVEIS
# =========================================================

@router.get(
    "/recipients",
    response_model=list[ConsentRecipientItem]
)
def listar_destinatarios(
    usuario: dict = Depends(exigir_paciente),
):
    """
    Lista profissionais e instituições disponíveis
    para concessão de consentimentos.
    """

    try:
        return listar_destinatarios_elegiveis()

    except Exception:
        raise HTTPException(
            status_code=502,
            detail=(
                "Não foi possível consultar "
                "os destinatários disponíveis."
            ),
        )
        

# =========================================================
# LISTAR CONSENTIMENTOS RECEBIDOS
# =========================================================

@router.get(
    "/received",
    response_model=list[ConsentReceivedItem]
)
def listar_consentimentos_recebidos(
    usuario: dict = Depends(obter_usuario_autenticado),
):
    """
    Lista os consentimentos destinados ao profissional
    ou instituição autenticada.

    Inclui autorizações ativas, expiradas e revogadas.
    """

    eh_profissional = (
        usuario["entity_type"] == "person"
        and "professional" in usuario["roles"]
    )

    eh_instituicao = (
        usuario["entity_type"] == "institution"
    )

    if not (eh_profissional or eh_instituicao):
        raise HTTPException(
            status_code=403,
            detail=(
                "Operação permitida somente para "
                "profissionais ou instituições de saúde."
            ),
        )

    destinatario = Web3.to_checksum_address(
        usuario["account_address"]
    )

    try:
        eventos = (
            consent_manager.events
            .ConsentGranted()
            .get_logs(
                from_block=0,
                to_block="latest",
                argument_filters={
                    "recipient": destinatario
                },
            )
        )

        consentimentos = []

        for evento in eventos:
            consent_id = int(
                evento["args"]["consentId"]
            )

            (
                paciente,
                recipient,
                tipo,
                categoria_bytes,
                arquivos,
                expiracao,
                ativo,
                valido,
            ) = consent_manager.functions.getConsentStatus(
                consent_id
            ).call()

            # Confirmar que a autorização pertence
            # ao destinatário autenticado.
            if Web3.to_checksum_address(recipient) != destinatario:
                continue

            usuario_paciente = buscar_usuario_por_endereco(
                paciente
            )

            nome_paciente = (
                usuario_paciente["username"]
                if usuario_paciente
                else "Paciente não identificado"
            )

            consentimentos.append(
                ConsentReceivedItem(
                    consent_id=consent_id,
                    patient_username=nome_paciente,
                    consent_type=TIPOS_CONSENTIMENTO.get(
                        tipo,
                        "DESCONHECIDO",
                    ),
                    category=CATEGORIAS_VALIDAS.get(
                        categoria_bytes
                    ),
                    file_count=len(arquivos),
                    expires_at_iso=datetime.fromtimestamp(
                        expiracao,
                        tz=timezone.utc
                    ).isoformat(),
                    active=ativo,
                    valid=valido,
                )
            )

        consentimentos.sort(
            key=lambda item: item.consent_id,
            reverse=True,
        )

        return consentimentos

    except Exception:
        raise HTTPException(
            status_code=502,
            detail=(
                "Não foi possível consultar "
                "os consentimentos recebidos."
            ),
        )

# =========================================================
# CONSULTAR CONSENTIMENTO
# =========================================================

@router.get("/{consent_id}", response_model=ConsentResponse)
def consultar_consentimento(
    consent_id: int = Path(ge=1),
    usuario: dict = Depends(obter_usuario_autenticado),
):
    """
    Consulta um consentimento se o usuário autenticado
    for o paciente titular ou o destinatário.
    """

    try:
        resultado = (
            consent_manager.functions
            .getConsentStatus(consent_id)
            .call()
        )

        (
            patient,
            recipient,
            consent_type,
            category_bytes,
            file_ids_bytes,
            expires_at,
            active,
            valid,
        ) = resultado

        account_address = Web3.to_checksum_address(
            usuario["account_address"]
        )

        patient = Web3.to_checksum_address(patient)
        recipient = Web3.to_checksum_address(recipient)

        # Verificar vínculo com o consentimento.
        if account_address not in (patient, recipient):
            raise HTTPException(
                status_code=403,
                detail="Usuário sem permissão para consultar este consentimento.",
            )

        category = CATEGORIAS_VALIDAS.get(category_bytes)

        return ConsentResponse(
            consent_id=consent_id,
            patient=patient,
            recipient=recipient,
            consent_type=TIPOS_CONSENTIMENTO.get(
                consent_type,
                "DESCONHECIDO",
            ),
            category=category,
            file_ids=[
                Web3.to_hex(file_id)
                for file_id in file_ids_bytes
            ],
            expires_at=expires_at,
            expires_at_iso=datetime.fromtimestamp(
                expires_at,
                tz=timezone.utc,
            ).isoformat(),
            active=active,
            valid=valid,
        )

    except HTTPException:
        raise

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Dados inválidos na consulta do consentimento.",
        )

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Falha ao consultar o consentimento na blockchain.",
        )

# =========================================================
# CONCEDER CONSENTIMENTO
# =========================================================

@router.post("/", status_code=201)
def criar_consentimento(
    request: ConsentGrantRequest,
    usuario: dict = Depends(exigir_paciente_com_csrf),
):
    """
    Concede consentimento utilizando a identidade
    do paciente autenticado e o ID do destinatário.
    """

    patient_address = usuario["account_address"]

    try:
        destinatario = consultar_destinatario_elegivel(
            request.recipient_id
        )

        if destinatario is None:
            raise HTTPException(
                status_code=400,
                detail="Destinatário inexistente ou não habilitado.",
            )

        resultado = conceder_consentimento(
            patient_address=patient_address,
            recipient_address=destinatario["account_address"],
            consent_type=request.consent_type,
            expiration=request.expiration,
            category=request.category,
            file_ids=request.file_ids,
        )

        return {
            "message": "Consentimento concedido com sucesso.",
            "consent_id": resultado["consent_id"],
            "recipient_id": destinatario["id"],
            "consent_type": request.consent_type,
            "expiration": resultado["expiration"],
        }

    except HTTPException:
        raise

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Dados inválidos para concessão do consentimento.",
        )

    except RuntimeError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível processar o consentimento.",
        )

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Falha na comunicação com o serviço de consentimentos.",
        )

# =========================================================
# REVOGAR CONSENTIMENTO
# =========================================================

@router.post("/{consent_id}/revoke")
def cancelar_consentimento(
    consent_id: int = Path(ge=1),
    usuario: dict = Depends(exigir_paciente_com_csrf),
):
    """
    Revoga um consentimento pertencente
    ao paciente autenticado.
    """

    patient_address = usuario["account_address"]

    try:
        consentimento = (
            consent_manager.functions
            .getConsentStatus(consent_id)
            .call()
        )

        titular = Web3.to_checksum_address(
            consentimento[0]
        )

        if titular != Web3.to_checksum_address(patient_address):
            raise HTTPException(
                status_code=403,
                detail=(
                    "O consentimento não pertence "
                    "ao paciente autenticado."
                ),
            )

        resultado = revogar_consentimento(
            consent_id=consent_id,
            patient_address=patient_address,
        )

        return {
            "message": "Consentimento revogado com sucesso.",
            **resultado,
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except RuntimeError:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível revogar o consentimento.",
        )

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Falha na comunicação com o serviço de consentimentos.",
        )

# =========================================================
# VERIFICAR AUTORIZAÇÃO
# =========================================================

@router.post("/{consent_id}/authorize")
def verificar_autorizacao(
    request: ConsentAuthorizeRequest,
    consent_id: int = Path(ge=1),
    usuario: dict = Depends(exigir_csrf),
):
    """
    Verifica a autorização de acesso utilizando
    a identidade do usuário autenticado.
    """

    # Apenas profissionais e instituições podem
    # solicitar acesso como destinatários.
    if (
        usuario["entity_type"] != "institution"
        and "professional" not in usuario["roles"]
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Operação permitida somente para "
                "profissionais ou instituições de saúde."
            ),
        )

    recipient_address = usuario["account_address"]

    try:
        resultado = autorizar_acesso(
            consent_id=consent_id,
            recipient_address=recipient_address,
            file_id=request.file_id,
        )

        return {
            "message": (
                "Acesso autorizado."
                if resultado["authorized"]
                else "Acesso não autorizado."
            ),
            **resultado,
        }

    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Falha ao verificar autorização de acesso.",
        )