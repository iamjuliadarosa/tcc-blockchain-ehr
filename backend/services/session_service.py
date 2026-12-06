import hashlib
import secrets
import time

from backend.services.user_service import obter_conexao


SESSION_DURATION = 60 * 60  # 1 hora


def inicializar_sessoes():
    with obter_conexao() as conexao:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL,
                csrf_token_hash TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        colunas = {
            coluna[1]
            for coluna in conexao.execute(
                "PRAGMA table_info(sessions)"
            ).fetchall()
        }

        if "csrf_token_hash" not in colunas:
            conexao.execute("""
                ALTER TABLE sessions
                ADD COLUMN csrf_token_hash TEXT
            """)


def calcular_hash_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def criar_sessao(user_id: int) -> str:
    """
    Cria uma sessão e retorna o token aleatório.
    Somente o hash é armazenado no SQLite.

    Deve ser chamada após autenticação válida.
    """

    token = secrets.token_urlsafe(32)
    token_hash = calcular_hash_token(token)

    agora = int(time.time())

    with obter_conexao() as conexao:
        conexao.execute(
            """
            INSERT INTO sessions (
                token_hash,
                user_id,
                expires_at,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                token_hash,
                user_id,
                agora + SESSION_DURATION,
                agora,
            )
        )

    return token


def consultar_sessao(token: str) -> int | None:
    """
    Retorna o ID do usuário se a sessão
    existir e não estiver expirada.
    """

    if not isinstance(token, str) or not token:
        return None

    token_hash = calcular_hash_token(token)

    with obter_conexao() as conexao:
        resultado = conexao.execute(
            """
            SELECT user_id
            FROM sessions
            WHERE token_hash = ?
              AND expires_at > ?
            """,
            (token_hash, int(time.time()))
        ).fetchone()

    return resultado["user_id"] if resultado else None


def encerrar_sessao(token: str) -> None:
    """
    Revoga a sessão removendo seu registro.
    """

    if not isinstance(token, str) or not token:
        return

    with obter_conexao() as conexao:
        conexao.execute(
            """
            DELETE FROM sessions
            WHERE token_hash = ?
            """,
            (calcular_hash_token(token),)
        )

def gerar_token_csrf(session_token: str) -> str:
    """
    Gera um token CSRF associado a uma sessão válida.

    Somente o hash do token é armazenado.
    """

    user_id = consultar_sessao(session_token)

    if user_id is None:
        raise ValueError("Sessão inválida ou expirada.")

    csrf_token = secrets.token_urlsafe(32)
    csrf_hash = calcular_hash_token(csrf_token)

    session_hash = calcular_hash_token(session_token)

    with obter_conexao() as conexao:
        resultado = conexao.execute(
            """
            UPDATE sessions
            SET csrf_token_hash = ?
            WHERE token_hash = ?
              AND expires_at > ?
            """,
            (
                csrf_hash,
                session_hash,
                int(time.time()),
            )
        )

        if resultado.rowcount != 1:
            raise ValueError("Sessão inválida ou expirada.")

    return csrf_token


def validar_token_csrf(
    session_token: str,
    csrf_token: str
) -> bool:
    """
    Verifica se o token CSRF corresponde
    à sessão autenticada.
    """

    if (
        not isinstance(session_token, str)
        or not session_token
        or not isinstance(csrf_token, str)
        or not csrf_token
    ):
        return False

    session_hash = calcular_hash_token(session_token)
    csrf_hash = calcular_hash_token(csrf_token)

    with obter_conexao() as conexao:
        resultado = conexao.execute(
            """
            SELECT csrf_token_hash
            FROM sessions
            WHERE token_hash = ?
              AND expires_at > ?
            """,
            (
                session_hash,
                int(time.time()),
            )
        ).fetchone()

    if resultado is None:
        return False

    csrf_armazenado = resultado["csrf_token_hash"]

    if not csrf_armazenado:
        return False

    return secrets.compare_digest(
        csrf_armazenado,
        csrf_hash
    )
    
inicializar_sessoes()