from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app


CONSENT_ID = 1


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

        # 2. Consultar o consentimento recebido.
        resposta = client.get(
            f"/consents/{CONSENT_ID}"
        )

        print("Status HTTP:", resposta.status_code)

        if resposta.status_code != 200:
            print("Resposta:", resposta.json())
            return

        consentimento = resposta.json()

        print(
            "Consulta realizada:",
            True
        )

        print(
            "Consent ID:",
            consentimento["consent_id"]
        )

        print(
            "Modalidade:",
            consentimento["consent_type"]
        )

        print(
            "Ativo:",
            consentimento["active"]
        )

        print(
            "Válido:",
            consentimento["valid"]
        )

        print(
            "Expiração:",
            consentimento["expires_at_iso"]
        )


if __name__ == "__main__":
    executar_teste()