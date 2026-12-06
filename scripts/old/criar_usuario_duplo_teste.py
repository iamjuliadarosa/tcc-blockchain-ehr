
from getpass import getpass

from backend.services.identity_service import cadastrar_identidade
from backend.services.user_service import (
    cadastrar_usuario,
    buscar_usuario_por_username,
)


USERNAME = "profissional_paciente_teste"
IDENTIFIER = "TESTE_PESSOA_DUPLO_PERFIL_001"


def main():
    # Impedir cadastro duplicado.
    existente = buscar_usuario_por_username(USERNAME)

    if existente:
        print("Este nome de usuário já está cadastrado.")
        return

    print("=== Cadastro experimental de pessoa com dois papéis ===")

    senha = getpass("Informe a senha do novo usuário: ")
    confirmacao = getpass("Confirme a senha: ")

    if senha != confirmacao:
        print("As senhas não coincidem.")
        return

    if len(senha) < 12:
        print("A senha deve possuir pelo menos 12 caracteres.")
        return

    # 1. Criar carteira e identidade blockchain.
    print("\nRegistrando identidade...")

    identidade = cadastrar_identidade(
        entity_type="person",
        identifier=IDENTIFIER,
        roles=["patient", "professional"],
    )

    endereco = identidade["account"]

    print("Identidade registrada com sucesso.")
    print("Papéis:", identidade["roles"])

    # 2. Vincular identidade à conta da aplicação.
    print("\nCriando usuário da aplicação...")

    usuario = cadastrar_usuario(
        username=USERNAME,
        senha=senha,
        account_address=endereco,
    )

    print("\nCadastro concluído.")
    print("ID do usuário:", usuario["id"])
    print("Username:", usuario["username"])
    print("Perfis: patient, professional")
    print("Carteira gerenciada internamente pelo backend.")


if __name__ == "__main__":
    main()
