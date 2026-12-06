import os

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    Cookie
)

from backend.schemas.auth import (
    LoginRequest,
    AuthenticatedUserResponse,
)

from backend.services.auth_service import autenticar_usuario

from backend.services.session_service import (
    criar_sessao,
    SESSION_DURATION,
    gerar_token_csrf,
    encerrar_sessao
)

from backend.security.dependencies import (
    obter_usuario_autenticado,
    exigir_csrf,
)

router = APIRouter(
    prefix="/auth",
    tags=["Autenticação"]
)


@router.post(
    "/login",
    summary="Autenticar usuário"
)
def login(
    dados: LoginRequest,
    response: Response
):
    usuario = autenticar_usuario(
        username=dados.username,
        senha=dados.password
    )

    if usuario is None:
        raise HTTPException(
            status_code=401,
            detail="Credenciais inválidas."
        )

    token = criar_sessao(usuario["id"])

    # False somente no ambiente local HTTP.
    # Em produção, utilizar HTTPS e True.
    cookie_secure = (
        os.getenv("SESSION_COOKIE_SECURE", "false")
        .lower() == "true"
    )

    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        secure=cookie_secure,
        samesite="strict",
        max_age=SESSION_DURATION,
        path="/",
    )

    return {
        "message": "Autenticação realizada com sucesso."
    }


@router.get(
    "/me",
    response_model=AuthenticatedUserResponse,
    summary="Consultar usuário autenticado"
)
def consultar_usuario_atual(
    usuario: dict = Depends(obter_usuario_autenticado)
):
    return {
        "id": usuario["id"],
        "username": usuario["username"],
        "entity_type": usuario["entity_type"],
        "roles": usuario["roles"],
    }


@router.post(
    "/logout",
    summary="Encerrar sessão"
)
def logout(
    response: Response,
    usuario: dict = Depends(exigir_csrf),
    session_token: str | None = Cookie(default=None),
):
    """
    Encerra a sessão autenticada após validar
    o token CSRF e remove o cookie.
    """

    if session_token:
        encerrar_sessao(session_token)

    response.delete_cookie(
        key="session_token",
        path="/",
        samesite="strict",
        secure=(
            os.getenv("SESSION_COOKIE_SECURE", "false")
            .lower() == "true"
        ),
        httponly=True,
    )

    return {
        "message": "Sessão encerrada com sucesso."
    }


@router.get(
    "/csrf",
    summary="Obter token CSRF"
)
def obter_csrf(
    usuario: dict = Depends(obter_usuario_autenticado),
    session_token: str | None = Cookie(default=None),
):
    """
    Gera um token CSRF associado à sessão autenticada.
    """

    if not session_token:
        raise HTTPException(
            status_code=401,
            detail="Sessão inválida."
        )

    try:
        token = gerar_token_csrf(session_token)

    except ValueError:
        raise HTTPException(
            status_code=401,
            detail="Sessão inválida ou expirada."
        )

    return {
        "csrf_token": token
    }