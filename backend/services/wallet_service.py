
import os
import sqlite3

from pathlib import Path

from cryptography.fernet import Fernet
from eth_account import Account
from web3 import Web3


BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_PATH = BASE_DIR / "data" / "wallets.db"


def obter_fernet():
    encryption_key = os.getenv("WALLET_ENCRYPTION_KEY")

    if not encryption_key:
        raise RuntimeError(
            "WALLET_ENCRYPTION_KEY não configurada."
        )

    try:
        return Fernet(encryption_key.encode())

    except Exception as erro:
        raise RuntimeError(
            "Chave de criptografia inválida."
        ) from erro


def obter_conexao():
    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    return sqlite3.connect(DATABASE_PATH)


def inicializar_banco():

    with obter_conexao() as conexao:

        conexao.execute("""
            CREATE TABLE IF NOT EXISTS wallets (
                account_address TEXT PRIMARY KEY,
                role TEXT NOT NULL,
                encrypted_private_key TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        colunas = {
            coluna[1]
            for coluna in conexao.execute(
                "PRAGMA table_info(wallets)"
            ).fetchall()
        }

        if "status" not in colunas:

            conexao.execute("""
                ALTER TABLE wallets
                ADD COLUMN status TEXT NOT NULL DEFAULT 'pending'
            """)

        conexao.commit()


def criar_carteira(entity_type: str) -> str:

    entity_type = entity_type.strip().lower()

    tipos_validos = [
        "person",
        "institution"
    ]

    if entity_type not in tipos_validos:
        raise ValueError(
            "Tipo de entidade inválido."
        )

    account = Account.create()

    account_address = Web3.to_checksum_address(
        account.address
    )

    private_key = bytes(account.key)

    fernet = obter_fernet()

    encrypted_private_key = (
        fernet.encrypt(private_key).decode()
    )

    with obter_conexao() as conexao:

        conexao.execute(
            """
            INSERT INTO wallets (
                account_address,
                role,
                encrypted_private_key,
                status
            )
            VALUES (?, ?, ?, 'pending')
            """,
            (
                account_address,
                entity_type,
                encrypted_private_key
            )
        )

        conexao.commit()

    return account_address


def ativar_carteira(account_address: str):

    if not Web3.is_address(account_address):
        raise ValueError(
            "Endereço Ethereum inválido."
        )

    account_address = Web3.to_checksum_address(
        account_address
    )

    with obter_conexao() as conexao:

        resultado = conexao.execute(
            """
            UPDATE wallets
            SET status = 'active'
            WHERE account_address = ?
            """,
            (account_address,)
        )

        conexao.commit()

        if resultado.rowcount == 0:
            raise ValueError(
                "Carteira não encontrada no banco de dados."
            )


def excluir_carteira(account_address: str):

    if not Web3.is_address(account_address):
        raise ValueError(
            "Endereço Ethereum inválido."
        )

    account_address = Web3.to_checksum_address(
        account_address
    )

    with obter_conexao() as conexao:

        resultado = conexao.execute(
            """
            DELETE FROM wallets
            WHERE account_address = ?
              AND status = 'pending'
            """,
            (account_address,)
        )

        conexao.commit()

        if resultado.rowcount == 0:
            raise ValueError(
                "Carteira pendente não encontrada. "
                "Carteiras ativas não podem ser excluídas "
                "por esta operação."
            )


def obter_chave_privada(account_address: str) -> bytes:

    if not Web3.is_address(account_address):
        raise ValueError(
            "Endereço Ethereum inválido."
        )

    account_address = Web3.to_checksum_address(
        account_address
    )

    with obter_conexao() as conexao:

        resultado = conexao.execute(
            """
            SELECT encrypted_private_key
            FROM wallets
            WHERE account_address = ?
            """,
            (account_address,)
        ).fetchone()

    if resultado is None:
        raise ValueError(
            "Carteira não encontrada no banco de dados."
        )

    encrypted_private_key = resultado[0]

    fernet = obter_fernet()

    try:
        private_key = fernet.decrypt(
            encrypted_private_key.encode()
        )

    except Exception as erro:
        raise RuntimeError(
            "Não foi possível descriptografar a carteira."
        ) from erro

    return private_key


def consultar_carteira(account_address: str) -> dict:

    if not Web3.is_address(account_address):
        raise ValueError(
            "Endereço Ethereum inválido."
        )

    account_address = Web3.to_checksum_address(
        account_address
    )

    with obter_conexao() as conexao:

        resultado = conexao.execute(
            """
            SELECT account_address, role, status, created_at
            FROM wallets
            WHERE account_address = ?
            """,
            (account_address,)
        ).fetchone()

    if resultado is None:
        raise ValueError(
            "Carteira não encontrada."
        )

    return {
        "account_address": resultado[0],
        "entity_type": resultado[1],
        "status": resultado[2],
        "created_at": resultado[3]
    }


inicializar_banco()
