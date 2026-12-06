import os

from urllib.parse import urlparse

from fastapi import Cookie, Depends, Header, HTTPException, status, Request

from backend.services.user_service import consultar_usuario
from backend.services.session_service import (
    consultar_sessao,
    validar_token_csrf,
)
from backend.services.wallet_service import consultar_carteira
from backend.services.identity_service import consultar_identidade

def verificar_origem(request: Request):
    """
    Verifica se a origem da requisição HTTP
    pertence à lista de origens permitidas.
    """

    origem = request.headers.get("origin")

    if not origem:
        return

    origens_permitidas = {
        origem.strip()
        for origem in os.getenv(
            "ALLOWED_ORIGINS",
            "http://localhost:8000",
        ).split(",")
        if origem.strip()
    }

    if origem not in origens_permitidas:
        raise HTTPException(
            status_code=403,
            detail="Origem da requisição não autorizada.",
        )

def obter_usuario_autenticado(
    session_token: str | None = Cookie(default=None)
) -> dict:
    """
    Verifica a sessão e a identidade vinculada.
    """

    erro_auth = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sessão inválida ou expirada."
    )

    if not session_token:
        raise erro_auth

    user_id = consultar_sessao(session_token)

    if user_id is None:
        raise erro_auth

    try:
        usuario = consultar_usuario(user_id)

        if not usuario or not usuario["active"]:
            raise erro_auth

        carteira = consultar_carteira(
            usuario["account_address"]
        )

        if carteira["status"] != "active":
            raise erro_auth

        identidade = consultar_identidade(
            carteira["account_address"]
        )

        if not identidade["active"]:
            raise erro_auth

        if identidade["entity_type"] != carteira["entity_type"]:
            raise erro_auth

    except ValueError:
        raise erro_auth

    return {
        "id": usuario["id"],
        "username": usuario["username"],
        "account_address": usuario["account_address"],
        "entity_type": identidade["entity_type"],
        "roles": identidade["roles"],
    }


def exigir_paciente(
    usuario: dict = Depends(obter_usuario_autenticado)
) -> dict:
    """
    Permite acesso somente a usuários com papel de paciente.
    """

    if "patient" not in usuario["roles"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operação permitida somente para pacientes."
        )

    return usuario

def exigir_csrf(
    request: Request,
    usuario: dict = Depends(obter_usuario_autenticado),
    session_token: str | None = Cookie(default=None),
    csrf_token: str | None = Header(
        default=None,
        alias="X-CSRF-Token"
    ),
) -> dict:
    """
    Exige sessão autenticada, origem permitida
    e token CSRF válido.
    """

    verificar_origem(request)

    if not session_token or not csrf_token:
        raise HTTPException(
            status_code=403,
            detail="Token CSRF ausente."
        )

    if not validar_token_csrf(
        session_token,
        csrf_token
    ):
        raise HTTPException(
            status_code=403,
            detail="Token CSRF inválido."
        )

    return usuario

def exigir_paciente_com_csrf(
    usuario: dict = Depends(exigir_csrf)
) -> dict:
    """
    Exige sessão válida, token CSRF
    e papel de paciente.
    """

    if "patient" not in usuario["roles"]:
        raise HTTPException(
            status_code=403,
            detail="Operação permitida somente para pacientes."
        )

    return usuario

def exigir_profissional_ou_instituicao_com_csrf(
    usuario: dict = Depends(exigir_csrf)
) -> dict:
    """
    Exige sessão, CSRF e identidade habilitada
    como profissional ou instituição de saúde.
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

    return usuario


def exigir_administrador(
    usuario: dict = Depends(exigir_csrf),
) -> dict:
    """
    Proteção temporária das operações administrativas.

    A aplicação ainda não possui um mecanismo de
    atribuição e validação do perfil administrador.

    Por segurança, nenhuma sessão recebe esse
    privilégio até a implementação do controle.
    """

    raise HTTPException(
        status_code=403,
        detail="Operação restrita à administração da aplicação.",
    )
