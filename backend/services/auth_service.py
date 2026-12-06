from backend.security.password import verificar_senha

from backend.services.user_service import (
    buscar_usuario_por_username,
)

from backend.services.wallet_service import (
    consultar_carteira,
)

from backend.services.identity_service import (
    consultar_identidade,
)


def autenticar_usuario(
    username: str,
    senha: str
) -> dict | None:
    """
    Autentica um usuário da aplicação.

    Retorna os dados necessários à criação
    de uma sessão, sem informações sensíveis.

    Retorna None quando a autenticação falha.
    """

    # 1. Buscar usuário.

    usuario = buscar_usuario_por_username(
        username
    )

    if usuario is None:
        return None

    # 2. Verificar senha.

    if not verificar_senha(
        senha,
        usuario["password_hash"]
    ):
        return None

    # 3. Verificar situação do usuário.

    if not usuario["active"]:
        return None

    # 4. Consultar carteira vinculada.

    try:
        carteira = consultar_carteira(
            usuario["account_address"]
        )

        if carteira["status"] != "active":
            return None

        # 5. Consultar identidade na blockchain.

        identidade = consultar_identidade(
            usuario["account_address"]
        )

        if not identidade["active"]:
            return None

        if (
            identidade["entity_type"]
            != carteira["entity_type"]
        ):
            return None

    except ValueError:
        return None

    # 6. Retornar identidade autenticada.

    return {
        "id": usuario["id"],
        "username": usuario["username"],
        "account_address": usuario["account_address"],
        "entity_type": identidade["entity_type"],
        "roles": identidade["roles"],
    }