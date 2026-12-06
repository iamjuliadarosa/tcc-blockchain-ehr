
from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app
from backend.services.user_service import (
    buscar_usuario_por_username,
)


def executar_teste():
    paciente = buscar_usuario_por_username(
        "paciente_teste"
    )

    if paciente is None or not paciente["active"]:
        print("Paciente não encontrado ou inativo.")
        return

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
            print("Falha ao obter CSRF:", resposta_csrf.status_code)
            return

        csrf_token = resposta_csrf.json()["csrf_token"]

        # 3. Preparar documento fictício.
        conteudo = (
            b"DOCUMENTO FICTICIO PARA TESTE DO TCC\n"
            b"Categoria: RESULTADOS_LABORATORIAIS\n"
            b"Sem dados clinicos reais.\n"
        )

        # 4. Registrar documento.
        resposta = client.post(
            "/files/",
            data={
                "endereco_paciente": paciente["account_address"],
                "categoria": "RESULTADOS_LABORATORIAIS",
            },
            files={
                "arquivo": (
                    "resultado_teste.txt",
                    conteudo,
                    "text/plain",
                ),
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

        print("Arquivo registrado:", True)
        print("File ID:", resultado["file_id"])
        print("Categoria:", resultado["category"])
        print("Gas utilizado:", resultado["gas_used"])

        # 5. Consultar o responsável diretamente no contrato.
        from backend.services.blockchain_service import file_registry
        from web3 import Web3

        file_id_bytes = Web3.to_bytes(
            hexstr=resultado["file_id"]
        )

        responsavel = file_registry.functions.getFileRegistrar(
            file_id_bytes
        ).call()

        profissional = buscar_usuario_por_username(
            "profissional_teste"
        )

        print(
            "Responsável correto:",
            Web3.to_checksum_address(responsavel)
            == profissional["account_address"]
        )


if __name__ == "__main__":
    executar_teste()
