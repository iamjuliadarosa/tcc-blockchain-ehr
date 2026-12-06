from getpass import getpass

from fastapi.testclient import TestClient

from backend.main import app


def executar_teste():
    senha = getpass("Senha do paciente_teste: ")

    with TestClient(app) as client:

        # 1. Requisição sem autenticação.
        resposta = client.get("/auth/me")

        print(
            "Sem autenticação retorna 401:",
            resposta.status_code == 401
        )

        # 2. Realizar login.
        resposta = client.post(
            "/auth/login",
            json={
                "username": "paciente_teste",
                "password": senha
            }
        )

        print(
            "Login retorna 200:",
            resposta.status_code == 200
        )

        print(
            "Cookie recebido:",
            "session_token" in client.cookies
        )

        # 3. Consultar usuário autenticado.
        resposta = client.get("/auth/me")

        print(
            "Consulta autenticada retorna 200:",
            resposta.status_code == 200
        )

        if resposta.status_code == 200:
            usuario = resposta.json()

            print(
                "Username correto:",
                usuario["username"] == "paciente_teste"
            )

            print(
                "Papel paciente:",
                "patient" in usuario["roles"]
            )
        
        token_anterior = client.cookies.get("session_token")            
        
        # 4. Obter o token CSRF.
        resposta_csrf = client.get("/auth/csrf")

        assert resposta_csrf.status_code == 200, (
            "Não foi possível obter o token CSRF."
        )

        csrf_token = resposta_csrf.json()["csrf_token"]

        # 5. Encerrar a sessão.
        resposta = client.post(
            "/auth/logout",
            headers={
                "X-CSRF-Token": csrf_token
            }
        )

        print(
            "Logout retorna 200:",
            resposta.status_code == 200
        )

        # 5. Verificar se o cookie foi removido.
        print(
            "Cookie removido:",
            "session_token" not in client.cookies
        )

        # 6. Verificar se a sessão foi invalidada.
        resposta = client.get("/auth/me")

        print(
            "Acesso após logout retorna 401:",
            resposta.status_code == 401
        )

        resposta = client.get(
            "/auth/me",
            cookies={"session_token": token_anterior}
        )

        print(
            "Token antigo rejeitado:",
            resposta.status_code == 401
        )        


if __name__ == "__main__":
    executar_teste()