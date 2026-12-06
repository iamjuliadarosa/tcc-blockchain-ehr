from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app


CONSENT_ID = 1


def executar_teste():
    senha = getpass("Senha do paciente_teste: ")

    with TestClient(app) as client:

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

        csrf_response = client.get("/auth/csrf")

        if csrf_response.status_code != 200:
            print("Falha ao obter CSRF.")
            return

        csrf_token = csrf_response.json()["csrf_token"]

        # Consultar estado antes de revogar.
        consulta = client.get(
            f"/consents/{CONSENT_ID}"
        )

        if consulta.status_code != 200:
            print("Falha na consulta:", consulta.status_code)
            return

        consentimento = consulta.json()

        print("Ativo antes:", consentimento["active"])
        print("Válido antes:", consentimento["valid"])

        if not consentimento["active"]:
            print("Consentimento já está inativo.")
            return

        # Revogar consentimento.
        resposta = client.post(
            f"/consents/{CONSENT_ID}/revoke",
            headers={
                "X-CSRF-Token": csrf_token,
                "Origin": "http://localhost:8000",
            },
        )

        print("Status da revogação:", resposta.status_code)

        if resposta.status_code != 200:
            print("Erro:", resposta.json())
            return

        resultado = resposta.json()

        print("Revogação confirmada:", resultado["revoked"])
        print("Transação:", resultado["transaction_hash"])
        print("Gas utilizado:", resultado["gas_used"])

        # Consultar estado após revogação.
        consulta = client.get(
            f"/consents/{CONSENT_ID}"
        )

        if consulta.status_code != 200:
            print("Falha na consulta final:", consulta.status_code)
            return

        consentimento = consulta.json()

        print("Ativo depois:", consentimento["active"])
        print("Válido depois:", consentimento["valid"])


if __name__ == "__main__":
    executar_teste()