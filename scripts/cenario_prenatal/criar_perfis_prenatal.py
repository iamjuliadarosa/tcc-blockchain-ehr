"""Cria três usuários fictícios para a demonstração de pré-natal do TCC.

Execute na raiz do projeto, com o backend configurado:
    docker compose exec -it app python -m scripts.criar_perfis_prenatal

A criação é individual. Se ocorrer erro no meio da execução, os usuários já
criados permanecem cadastrados; reexecute para ignorar os existentes.
Não imprime nem armazena senhas em código-fonte.
"""

from getpass import getpass

from backend.services.identity_service import cadastrar_identidade
from backend.services.user_service import (
    buscar_usuario_por_username,
    cadastrar_usuario,
)


PERFIS = (
    {
        "nome": "Mariana Oliveira (paciente fictícia)",
        "username": "mariana_oliveira",
        "identifier": "TCC_PRENATAL_MARIANA_001",
        "roles": ["patient"],
    },
    {
        "nome": "Dra. Ana Costa (profissional fictícia)",
        "username": "ana_costa",
        "identifier": "TCC_PRENATAL_ANA_001",
        "roles": ["professional"],
    },
    {
        "nome": "Dr. Lucas Ferreira (profissional fictício)",
        "username": "lucas_ferreira",
        "identifier": "TCC_PRENATAL_LUCAS_001",
        "roles": ["professional"],
    },
)


def obter_senha(nome):
    while True:
        senha = getpass(f"Senha para {nome} (mínimo 12 caracteres): ")
        confirmacao = getpass("Confirme a senha: ")
        if senha != confirmacao:
            print("As senhas não coincidem. Tente novamente.\n")
        elif len(senha) < 12:
            print("A senha precisa ter pelo menos 12 caracteres.\n")
        else:
            return senha


def executar():
    print("=== CENÁRIO FICTÍCIO DE PRÉ-NATAL ===")
    print("Não utiliza CPF, CRM ou dados de pacientes reais.\n")

    for perfil in PERFIS:
        usuario = buscar_usuario_por_username(perfil["username"])
        if usuario:
            print(f"[EXISTENTE] {perfil['nome']}: {perfil['username']} (não alterado)")
            continue

        print(f"\nCadastro: {perfil['nome']}")
        senha = obter_senha(perfil["nome"])
        # Assinaturas confirmadas no cadastro experimental de perfil duplo.
        identidade = cadastrar_identidade(
            entity_type="person",
            identifier=perfil["identifier"],
            roles=perfil["roles"],
        )
        endereco = identidade["account"]
        try:
            novo_usuario = cadastrar_usuario(
                username=perfil["username"],
                senha=senha,
                account_address=endereco,
            )
        except Exception:
            print(
                "ATENÇÃO: a identidade blockchain pode ter sido criada, mas "
                "o cadastro do usuário falhou. Verifique o estado antes de reexecutar."
            )
            raise
        print(
            f"[CRIADO] {novo_usuario['username']} | "
            f"papéis: {', '.join(perfil['roles'])} | "
            f"ID interno: {novo_usuario['id']}"
        )

    print("\nPerfis concluídos. As carteiras são gerenciadas pelo backend.")
    print("Próxima etapa: registrar os PDFs fictícios pelo painel dos profissionais.")


if __name__ == "__main__":
    executar()
