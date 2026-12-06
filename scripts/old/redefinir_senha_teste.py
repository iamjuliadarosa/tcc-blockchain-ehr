import sqlite3
from getpass import getpass

from backend.services.user_service import (
    buscar_usuario_por_username,
)
from backend.security.password import gerar_hash_senha


def executar():
    username = "profissional_teste"

    usuario = buscar_usuario_por_username(username)

    if not usuario:
        print("Usuário não encontrado.")
        return

    nova_senha = getpass("Nova senha: ")
    confirmacao = getpass("Confirme a nova senha: ")

    if nova_senha != confirmacao:
        print("As senhas não coincidem.")
        return

    if len(nova_senha) < 12:
        print("Utilize pelo menos 12 caracteres.")
        return

    novo_hash = gerar_hash_senha(nova_senha)

    with sqlite3.connect("data/users.db") as conexao:
        conexao.execute(
            """
            UPDATE users
            SET password_hash = ?
            WHERE id = ?
            """,
            (novo_hash, usuario["id"]),
        )

        # Invalidar sessões anteriores do usuário.
        conexao.execute(
            "DELETE FROM sessions WHERE user_id = ?",
            (usuario["id"],),
        )

        conexao.commit()

    print("Senha redefinida e sessões anteriores encerradas.")


if __name__ == "__main__":
    executar()