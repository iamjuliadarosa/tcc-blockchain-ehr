import sqlite3

from pathlib import Path
from backend.security.password import gerar_hash_senha
from backend.services.wallet_service import consultar_carteira
from backend.services.identity_service import consultar_identidade


BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_PATH = BASE_DIR / "data" / "users.db"


def obter_conexao():
    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    conexao = sqlite3.connect(DATABASE_PATH)
    conexao.row_factory = sqlite3.Row

    return conexao


def inicializar_banco():
    with obter_conexao() as conexao:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                account_address TEXT NOT NULL UNIQUE,
                active INTEGER NOT NULL DEFAULT 1
                    CHECK (active IN (0, 1)),
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conexao.commit()
        
def cadastrar_usuario(
    username: str,
    senha: str,
    account_address: str
) -> dict:
    """
    Cadastra um usuário e vincula uma identidade
    Ethereum já registrada e ativa.

    Uso interno: não expor diretamente como
    endpoint público.
    """

    if not isinstance(username, str) or not username.strip():
        raise ValueError("O nome de usuário é obrigatório.")

    username = username.strip().lower()

    if not isinstance(senha, str) or len(senha) < 12:
        raise ValueError(
            "A senha deve possuir pelo menos 12 caracteres."
        )

    # Verificar carteira e identidade existentes.
    carteira = consultar_carteira(account_address)

    if carteira["status"] != "active":
        raise ValueError("A carteira não está ativa.")

    account_address = carteira["account_address"]

    identidade = consultar_identidade(account_address)

    if not identidade["active"]:
        raise ValueError("A identidade não está ativa.")

    if identidade["entity_type"] != carteira["entity_type"]:
        raise ValueError(
            "Inconsistência entre carteira e identidade."
        )

    senha_hash = gerar_hash_senha(senha)

    try:
        with obter_conexao() as conexao:
            cursor = conexao.execute(
                """
                INSERT INTO users (
                    username,
                    password_hash,
                    account_address
                )
                VALUES (?, ?, ?)
                """,
                (username, senha_hash, account_address)
            )

            user_id = cursor.lastrowid

    except sqlite3.IntegrityError as erro:
        raise ValueError(
            "Nome de usuário ou carteira já cadastrados."
        ) from erro

    return {
        "id": user_id,
        "username": username,
        "account_address": account_address,
        "active": True
    }


def consultar_usuario(user_id: int) -> dict | None:
    """
    Consulta um usuário pelo identificador interno.
    Não retorna o hash da senha.
    """

    with obter_conexao() as conexao:
        resultado = conexao.execute(
            """
            SELECT id, username, account_address,
                   active, created_at
            FROM users
            WHERE id = ?
            """,
            (user_id,)
        ).fetchone()

    return dict(resultado) if resultado else None


def buscar_usuario_por_username(
    username: str
) -> dict | None:
    """
    Consulta interna utilizada na autenticação.
    Inclui password_hash; não expor pela API.
    """

    if not isinstance(username, str):
        return None

    username = username.strip().lower()

    with obter_conexao() as conexao:
        resultado = conexao.execute(
            """
            SELECT id, username, password_hash,
                   account_address, active, created_at
            FROM users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

    return dict(resultado) if resultado else None

def listar_destinatarios_elegiveis() -> list[dict]:
    """
    Lista usuários ativos com identidade blockchain
    habilitada como profissional ou instituição.

    Não retorna senhas, hashes ou endereços Ethereum.
    """

    with obter_conexao() as conexao:
        usuarios = conexao.execute(
            """
            SELECT id, username, account_address
            FROM users
            WHERE active = 1
            ORDER BY username
            """
        ).fetchall()

    destinatarios = []

    for usuario in usuarios:
        endereco = usuario["account_address"]

        carteira = consultar_carteira(endereco)

        if not carteira or carteira["status"] != "active":
            continue

        identidade = consultar_identidade(endereco)

        if not identidade or not identidade["active"]:
            continue

        tipo = identidade["entity_type"]
        papeis = identidade.get("roles", [])

        eh_profissional = (
            tipo == "person"
            and "professional" in papeis
        )

        eh_instituicao = tipo == "institution"

        if not (eh_profissional or eh_instituicao):
            continue

        if carteira["entity_type"] != tipo:
            continue

        destinatarios.append({
            "id": usuario["id"],
            "username": usuario["username"],
            "entity_type": tipo,
        })

    return destinatarios

def consultar_destinatario_elegivel(user_id: int) -> dict | None:
    """
    Consulta um destinatário e confirma sua elegibilidade
    na aplicação e no IdentityRegistry.
    """

    usuario = consultar_usuario(user_id)

    if not usuario or not usuario["active"]:
        return None

    endereco = usuario["account_address"]

    carteira = consultar_carteira(endereco)

    if not carteira or carteira["status"] != "active":
        return None

    identidade = consultar_identidade(endereco)

    if not identidade or not identidade["active"]:
        return None

    tipo = identidade["entity_type"]
    papeis = identidade.get("roles", [])

    eh_profissional = (
        tipo == "person"
        and "professional" in papeis
    )

    eh_instituicao = tipo == "institution"

    if not (eh_profissional or eh_instituicao):
        return None

    if carteira["entity_type"] != tipo:
        return None

    return {
        "id": usuario["id"],
        "username": usuario["username"],
        "account_address": endereco,
        "entity_type": tipo,
    }


def buscar_usuario_por_endereco(
    account_address: str
) -> dict | None:
    """
    Consulta os dados públicos de um usuário
    a partir de sua carteira vinculada.

    Uso interno do backend.
    """

    with obter_conexao() as conexao:
        resultado = conexao.execute(
            """
            SELECT id, username, active
            FROM users
            WHERE LOWER(account_address) = LOWER(?)
            """,
            (account_address,)
        ).fetchone()

    return dict(resultado) if resultado else None


def consultar_paciente_por_username(
    username: str
) -> dict | None:
    """
    Resolve um paciente pelo username e valida
    seu cadastro, carteira e identidade blockchain.

    Uso interno: não expor a carteira na API.
    """

    usuario = buscar_usuario_por_username(username)

    if not usuario or not usuario["active"]:
        return None

    endereco = usuario["account_address"]

    carteira = consultar_carteira(endereco)

    if not carteira or carteira["status"] != "active":
        return None

    identidade = consultar_identidade(endereco)

    if not identidade or not identidade["active"]:
        return None

    if identidade["entity_type"] != "person":
        return None

    if carteira["entity_type"] != "person":
        return None

    if "patient" not in identidade.get("roles", []):
        return None

    return {
        "id": usuario["id"],
        "username": usuario["username"],
        "account_address": endereco,
    }


inicializar_banco()