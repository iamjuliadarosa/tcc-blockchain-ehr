
from getpass import getpass

from fastapi import Depends
from fastapi.testclient import TestClient

from backend.main import app
from backend.security.dependencies import exigir_csrf


# Rota temporária utilizada somente neste teste.
@app.post("/testes/csrf")
def testar_protecao_csrf(
    usuario: dict = Depends(exigir_csrf)
):
    return {
        "authorized": True,
        "username": usuario["username"],
    }


def executar_teste():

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

        csrf_token = (
            resposta_csrf.json().get("csrf_token")
            if resposta_csrf.status_code == 200
            else None
        )

        print(
            "Token CSRF obtido:",
            bool(csrf_token)
        )

        if not csrf_token:
            return

        # 3. Requisição sem token.
        resposta = client.post("/testes/csrf")

        print(
            "Sem CSRF retorna 403:",
            resposta.status_code == 403
        )

        # 4. Requisição com token incorreto.
        resposta = client.post(
            "/testes/csrf",
            headers={
                "X-CSRF-Token": "token_incorreto"
            },
        )

        print(
            "CSRF incorreto retorna 403:",
            resposta.status_code == 403
        )

        # 5. Requisição com token correto.
        resposta = client.post(
            "/testes/csrf",
            headers={
                "X-CSRF-Token": csrf_token
            },
        )

        print(
            "CSRF correto retorna 200:",
            resposta.status_code == 200
        )

        if resposta.status_code == 200:
            print(
                "Usuário identificado corretamente:",
                resposta.json()["username"] == "paciente_teste"
            )
        # Verificar bloqueio de origem não autorizada.
        resposta = client.post(
            "/testes/csrf",
            headers={
                "X-CSRF-Token": csrf_token,
                "Origin": "https://origem-nao-autorizada.example",
            },
        )

        print(
            "Origem não autorizada bloqueada:",
            resposta.status_code == 403
        )

        # Verificar origem local permitida.
        resposta = client.post(
            "/testes/csrf",
            headers={
                "X-CSRF-Token": csrf_token,
                "Origin": "http://localhost:8000",
            },
        )

        print(
            "Origem permitida aceita:",
            resposta.status_code == 200
        )
        # 6. Concessão sem CSRF.
        resposta = client.post(
            "/consents/",
            json={},
        )

        print(
            "Concessão sem CSRF bloqueada:",
            resposta.status_code == 403
        )

        # 7. Concessão com CSRF incorreto.
        resposta = client.post(
            "/consents/",
            json={},
            headers={
                "X-CSRF-Token": "token_incorreto"
            },
        )

        print(
            "Token CSRF incorreto rejeitado:",
            resposta.status_code == 403
        )

        # 8. Token correto com corpo inválido.
        resposta = client.post(
            "/consents/",
            json={},
            headers={
                "X-CSRF-Token": csrf_token
            },
        )

        print(
            "Corpo inválido retorna 422:",
            resposta.status_code == 422
        )


if __name__ == "__main__":
    executar_teste()
