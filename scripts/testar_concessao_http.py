from datetime import datetime, timedelta, timezone
from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app
from backend.services.user_service import (
    buscar_usuario_por_username,
)


def executar_teste():

    # Buscar o destinatário cadastrado na aplicação.
    profissional = buscar_usuario_por_username(
        "profissional_teste"
    )

    if profissional is None or not profissional["active"]:
        print("Profissional não encontrado ou inativo.")
        return

    senha = getpass("Senha do paciente_teste: ")

    with TestClient(app) as client:

        # 1. Autenticar paciente.
        login = client.post(
            "/auth/login",
            json={
                "username": "paciente_teste",
                "password": senha,
            },
        )

        if login.status_code != 200:
            print("Falha no login:", login.status_code)
            return

        print("Login realizado:", True)

        # 2. Obter token CSRF.
        resposta_csrf = client.get("/auth/csrf")

        if resposta_csrf.status_code != 200:
            print(
                "Falha ao obter CSRF:",
                resposta_csrf.status_code
            )
            return

        csrf_token = resposta_csrf.json()["csrf_token"]

        # 3. Definir validade de 24 horas.
        expiration = int(
            (
                datetime.now(timezone.utc)
                + timedelta(hours=24)
            ).timestamp()
        )

        # 4. Conceder consentimento.
        resposta = client.post(
            "/consents/",
            json={
                "recipient_address": profissional["account_address"],
                "consent_type": "ARQUIVOS_ESPECIFICOS",
                "file_ids": [
                    "0x09986b8648a449f280a31435e7005eac7ce310e7767751d5fdf4f49994b0fa4d"
                ],
                "expiration": expiration,
            },
            headers={
                "X-CSRF-Token": csrf_token,
                "Origin": "http://localhost:8000",
            },
        )

        print("Status HTTP:", resposta.status_code)

        if resposta.status_code != 201:
            print("Resposta:", resposta.json())
            return

        resultado = resposta.json()

        print("Concessão realizada:", True)
        print("Consent ID:", resultado["consent_id"])
        print("Transação:", resultado["transaction_hash"])
        print("Bloco:", resultado["block_number"])
        print("Gas utilizado:", resultado["gas_used"])


if __name__ == "__main__":
    executar_teste()