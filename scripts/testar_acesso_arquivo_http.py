
import base64
from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app


FILE_ID = (
    "0x09986b8648a449f280a31435e7005eac7ce310e7767751d5fdf4f49994b0fa4d"
)

CONSENT_ID = 2


def executar_teste():
    senha = getpass("Senha do profissional_teste: ")

    with TestClient(app) as client:

        # 1. Autenticar profissional.
        login = client.post(
            "/auth/login",
            json={
                "username": "profissional_teste",
                "password": senha,
            },
        )

        if login.status_code != 200:
            print("Falha no login:", login.status_code)
            return

        print("Profissional autenticado:", True)

        # 2. Obter token CSRF.
        resposta_csrf = client.get("/auth/csrf")

        if resposta_csrf.status_code != 200:
            print(
                "Falha ao obter CSRF:",
                resposta_csrf.status_code
            )
            return

        csrf_token = resposta_csrf.json()["csrf_token"]

        # 3. Solicitar acesso ao documento.
        resposta = client.post(
            f"/files/{FILE_ID}/access",
            json={
                "consent_id": CONSENT_ID,
            },
            headers={
                "X-CSRF-Token": csrf_token,
                "Origin": "http://localhost:8000",
            },
        )

        print("Status HTTP:", resposta.status_code)

        if resposta.status_code != 200:
            print("Resposta:", resposta.json())
            return

        resultado = resposta.json()

        # 4. Verificar o conteúdo recuperado.
        conteudo = base64.b64decode(
            resultado["content_base64"],
            validate=True,
        )

        print("Acesso autorizado:", True)
        print("File ID:", resultado["file_id"])
        print("Consent ID:", resultado["consent_id"])
        print("Categoria:", resultado["category"])
        print("Integridade válida:", resultado["integrity_valid"])

        print(
            "Conteúdo fictício recuperado corretamente:",
            b"DOCUMENTO FICTICIO PARA TESTE DO TCC" in conteudo
        )

        # 5. Verificar informações da auditoria.
        auditoria = resultado["audit"]

        print("Audit ID:", auditoria["audit_id"])
        print("Bloco da auditoria:", auditoria["block_number"])
        print("Gas da auditoria:", auditoria["gas_used"])
        print(
            "Transação de auditoria:",
            auditoria["transaction_hash"]
        )


if __name__ == "__main__":
    executar_teste()
