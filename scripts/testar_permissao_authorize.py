from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app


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

        resposta = client.post(
    "/consents/1/authorize",
        json={
            "file_id": "0x" + "00" * 32
        },
    )

        print(
            "Paciente impedido de solicitar acesso:",
            resposta.status_code == 403,
        )

        print(
            "Status HTTP:",
            resposta.status_code,
        )


if __name__ == "__main__":
    executar_teste()