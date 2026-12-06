
from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app


FILE_ID = (
    "0x09986b8648a449f280a31435e7005eac7ce310e7767751d5fdf4f49994b0fa4d"
)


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

        print("Paciente autenticado:", True)

        resposta = client.get(f"/files/{FILE_ID}")

        print("Status HTTP:", resposta.status_code)

        if resposta.status_code != 200:
            print("Resposta:", resposta.json())
            return

        arquivo = resposta.json()

        print("Consulta realizada:", True)
        print("File ID:", arquivo["file_id"])
        print("Categoria:", arquivo["category"])
        print("Responsável:", arquivo["registered_by"])

        print(
            "Referência interna não exposta:",
            "storage_reference" not in arquivo
        )


if __name__ == "__main__":
    executar_teste()
