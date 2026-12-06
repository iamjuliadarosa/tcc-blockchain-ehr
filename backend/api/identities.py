
from fastapi import APIRouter, HTTPException, Path, Depends
from web3 import Web3
from backend.schemas.identities import IdentityCreateRequest

from backend.services.identity_service import (
    cadastrar_identidade,
    consultar_identidade,
    desativar_identidade,
)

from backend.security.dependencies import(
    exigir_administrador,
    obter_usuario_autenticado
)

router = APIRouter(
    prefix="/identities",
    tags=["Identidades"]
)


# =====================================================
# CADASTRAR IDENTIDADE
# =====================================================

@router.post(
    "/",
    status_code=201,
    dependencies=[Depends(exigir_administrador)],
    summary="Cadastrar identidade",
    description=(
        "Gera automaticamente uma carteira Ethereum e registra "
        "uma nova identidade na blockchain. Pessoas podem ser "
        "pacientes, profissionais ou ambos. Instituições possuem "
        "identidade independente e não recebem papéis individuais."
    )
)
def registrar_identidade(dados: IdentityCreateRequest):

    try:

        resultado = cadastrar_identidade(
            entity_type=dados.entity_type,
            identifier=dados.identifier,
            roles=dados.roles,
        )

        return resultado

    except ValueError as erro:

        raise HTTPException(
            status_code=400,
            detail=str(erro)
        )

    except Exception as erro:

        raise HTTPException(
            status_code=502,
            detail=f"Erro ao registrar identidade: {str(erro)}"
        )


# =====================================================
# CONSULTAR IDENTIDADE
# =====================================================

@router.get(
    "/{account_address}",
    summary="Consultar identidade",
)
def obter_identidade(
    account_address: str = Path(
        description="Endereço Ethereum da identidade."
    ),
    usuario: dict = Depends(obter_usuario_autenticado),
):
    """
    Permite consultar somente a identidade
    vinculada à sessão autenticada.
    """

    if not Web3.is_address(account_address):
        raise HTTPException(
            status_code=400,
            detail="Endereço inválido.",
        )

    endereco_consultado = Web3.to_checksum_address(
        account_address
    )

    endereco_usuario = Web3.to_checksum_address(
        usuario["account_address"]
    )

    if endereco_consultado != endereco_usuario:
        raise HTTPException(
            status_code=403,
            detail="Operação não autorizada.",
        )

    try:
        identidade = consultar_identidade(
            endereco_consultado
        )

        return {
            "entity_type": identidade["entity_type"],
            "roles": identidade["roles"],
            "active": identidade["active"],
        }

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Não foi possível consultar a identidade.",
        )


# =====================================================
# DESATIVAR IDENTIDADE
# =====================================================

@router.post(
    "/{account_address}/deactivate",
    dependencies=[Depends(exigir_administrador)],
    summary="Desativar identidade",
    description=(
        "Desativa uma identidade na blockchain. "
        "Operação restrita à administração da aplicação."
    )
)
def desativar(
    account_address: str = Path(
        description="Endereço Ethereum da identidade."
    )
):

    try:

        resultado = desativar_identidade(
            account_address=account_address
        )

        return resultado

    except ValueError as erro:

        raise HTTPException(
            status_code=400,
            detail=str(erro)
        )

    except Exception as erro:

        raise HTTPException(
            status_code=502,
            detail=f"Erro ao desativar identidade: {str(erro)}"
        )