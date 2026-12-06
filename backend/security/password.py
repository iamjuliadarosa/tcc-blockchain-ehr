from argon2 import PasswordHasher
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)


password_hasher = PasswordHasher()


def gerar_hash_senha(senha: str) -> str:
    """
    Gera um hash Argon2id para armazenamento seguro.
    """

    if not isinstance(senha, str) or not senha:
        raise ValueError("A senha não pode estar vazia.")

    return password_hasher.hash(senha)


def verificar_senha(
    senha: str,
    senha_hash: str
) -> bool:
    """
    Verifica se a senha corresponde ao hash armazenado.
    """

    if not isinstance(senha, str) or not senha:
        return False

    try:
        return password_hasher.verify(
            senha_hash,
            senha
        )

    except (
        VerifyMismatchError,
        VerificationError,
        InvalidHashError,
    ):
        return False