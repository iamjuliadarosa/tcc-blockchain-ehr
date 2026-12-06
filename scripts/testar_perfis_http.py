from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app


FILE_ID_TESTE = "0x" + "00" * 32


def executar_teste():

    senha_paciente = getpass(
        "Senha do paciente_teste: "
    )

    senha_profissional = getpass(
        "Senha do profissional_teste: "
    )

    # 1. Testar paciente.
    with TestClient(app) as client:

        login = client.post(
            "/auth/login",
            json={
                "username": "paciente_teste",
                "password": senha_paciente,
            },
        )

        if login.status_code != 200:
            print("Falha no login do paciente.")
            return

        resposta_csrf = client.get("/auth/csrf")

        assert resposta_csrf.status_code == 200

        csrf_token = resposta_csrf.json()["csrf_token"]

        resposta = client.post(
            "/consents/1/authorize",
            json={"file_id": FILE_ID_TESTE},
            headers={
                "X-CSRF-Token": csrf_token
        }
)

        print(
            "Paciente bloqueado em /authorize:",
            resposta.status_code == 403,
        )

    # 2. Testar profissional.
    with TestClient(app) as client:

        login = client.post(
            "/auth/login",
            json={
                "username": "profissional_teste",
                "password": senha_profissional,
            },
        )

        if login.status_code != 200:
            print("Falha no login do profissional.")
            return

        resposta_csrf = client.get("/auth/csrf")

        assert resposta_csrf.status_code == 200

        csrf_token = resposta_csrf.json()["csrf_token"]
        # Consultar usuário autenticado.
        resposta = client.get("/auth/me")

        print(
            "Profissional autenticado:",
            resposta.status_code == 200
            and "professional" in resposta.json()["roles"],
        )

        # Testar concessão: profissional não é paciente.
        resposta = client.post(
            "/consents/",
            json={},
            headers={
                "X-CSRF-Token": csrf_token
            }
        )

        print(
            "Profissional bloqueado na concessão:",
            resposta.status_code == 403,
        )


if __name__ == "__main__":
    executar_teste()