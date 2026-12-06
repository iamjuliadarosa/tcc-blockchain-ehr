from web3 import Web3

from backend.services.blockchain_service import (
    w3,
    identity_registry
)

from backend.services.wallet_service import (
    criar_carteira,
    ativar_carteira,
    excluir_carteira,
)


ENTITY_TYPES = {
    "person": 1,
    "institution": 2,
}

ROLE_BITS = {
    "patient": 1,
    "professional": 2,
}

ENTITY_NAMES = {
    0: "none",
    1: "person",
    2: "institution",
}


def verificar_endereco(address: str) -> str:
    """
    Valida um endereço Ethereum e retorna sua versão checksum.
    """

    if not Web3.is_address(address):
        raise ValueError(
            "Endereço Ethereum inválido."
        )

    return Web3.to_checksum_address(address)


def verificar_conta_administradora() -> str:
    """
    Obtém o administrador do IdentityRegistry e verifica
    se sua conta está disponível no Ganache.
    """

    admin_address = (
        identity_registry.functions.admin().call()
    )

    admin_address = verificar_endereco(
        admin_address
    )

    contas_disponiveis = [
        Web3.to_checksum_address(account)
        for account in w3.eth.accounts
    ]

    if admin_address not in contas_disponiveis:
        raise ValueError(
            "A conta administradora não está disponível no Ganache."
        )

    return admin_address


def converter_papeis(roles: list[str]) -> int:
    """
    Converte os papéis em uma representação numérica
    compatível com o IdentityRegistry.
    """

    roles_code = 0

    for role in roles:

        if role not in ROLE_BITS:
            raise ValueError(
                f"Papel inválido: {role}"
            )

        roles_code |= ROLE_BITS[role]

    return roles_code


def consultar_identidade(account_address: str) -> dict:
    """
    Consulta uma identidade registrada na blockchain.
    """

    account_address = verificar_endereco(
        account_address
    )

    (
        entity_type,
        identifier,
        roles_code,
        active
    ) = (
        identity_registry.functions
        .getIdentity(account_address)
        .call()
    )

    roles = [
        role
        for role, bit in ROLE_BITS.items()
        if roles_code & bit
    ]

    identifier_hash = (
        "0x" + bytes(identifier).hex()
    )

    return {
        "account": account_address,
        "entity_type": ENTITY_NAMES.get(
            entity_type,
            "unknown"
        ),
        "entity_type_code": entity_type,
        "roles": roles,
        "roles_code": roles_code,
        "identifier_hash": identifier_hash,
        "active": active,
    }


def cadastrar_identidade(
    entity_type: str,
    identifier: str,
    roles: list[str]
) -> dict:
    """
    Gera uma carteira e registra uma identidade na blockchain.

    Pessoas podem possuir um ou dois papéis.
    Instituições não possuem papéis individuais.

    A chave privada é armazenada criptografada no SQLite.
    A transação de registro é assinada pelo administrador.
    """

    # 1. Validar tipo de entidade.

    entity_type = entity_type.strip().lower()

    if entity_type not in ENTITY_TYPES:
        raise ValueError(
            "Tipo de entidade inválido."
        )

    # 2. Validar identificador.

    if not identifier or not identifier.strip():
        raise ValueError(
            "O identificador não pode estar vazio."
        )

    identifier = identifier.strip()

    # 3. Validar papéis.

    if entity_type == "person":

        if not roles:
            raise ValueError(
                "Uma pessoa deve possuir pelo menos um papel."
            )

        if len(roles) != len(set(roles)):
            raise ValueError(
                "Não informe papéis duplicados."
            )

        roles_code = converter_papeis(roles)

        if roles_code == 0 or roles_code > 3:
            raise ValueError(
                "Combinação de papéis inválida."
            )

    else:

        if roles:
            raise ValueError(
                "Instituições não possuem papéis de pessoa."
            )

        roles_code = 0

    # 4. Obter administrador.

    admin_address = verificar_conta_administradora()

    # 5. Gerar carteira.

    account_address = criar_carteira(entity_type)

    # 6. Gerar hash do identificador.

    identifier_hash = Web3.keccak(
        text=identifier
    )

    # 7. Preparar e enviar transação.

    try:

        if entity_type == "person":

            transaction = (
                identity_registry.functions
                .registerPerson(
                    account_address,
                    identifier_hash,
                    roles_code
                )
                .transact({
                    "from": admin_address
                })
            )

        else:

            transaction = (
                identity_registry.functions
                .registerInstitution(
                    account_address,
                    identifier_hash
                )
                .transact({
                    "from": admin_address
                })
            )

    except Exception:

        try:
            excluir_carteira(account_address)

        except Exception as erro_limpeza:

            raise RuntimeError(
                "Falha ao registrar a identidade e também "
                "ao excluir a carteira pendente. "
                "Verifique o banco de dados."
            ) from erro_limpeza

        raise

    # 8. Aguardar confirmação.

    receipt = w3.eth.wait_for_transaction_receipt(
        transaction
    )

    # 9. Verificar resultado.

    if receipt["status"] != 1:

        excluir_carteira(account_address)

        raise RuntimeError(
            "A transação de cadastro falhou. "
            "A carteira pendente foi excluída."
        )

    # 10. Ativar carteira após confirmação.

    try:

        ativar_carteira(account_address)

    except Exception as erro:

        raise RuntimeError(
            "A identidade foi registrada na blockchain, "
            "mas não foi possível ativar a carteira no SQLite. "
            f"Endereço: {account_address}. "
            f"Transação: {receipt['transactionHash'].hex()}. "
            "A carteira foi preservada para reconciliação."
        ) from erro

    # 11. Retornar resultado.

    return {
        "message": "Identidade cadastrada com sucesso.",
        "account": account_address,
        "entity_type": entity_type,
        "roles": roles,
        "roles_code": roles_code,
        "identifier_hash": "0x" + identifier_hash.hex(),
        "wallet_status": "active",
        "transaction_hash": receipt["transactionHash"].hex(),
        "block_number": receipt["blockNumber"],
        "gas_used": receipt["gasUsed"],
    }


def desativar_identidade(account_address: str) -> dict:
    """
    Desativa uma identidade na blockchain.
    """

    # 1. Validar endereço.

    account_address = verificar_endereco(
        account_address
    )

    # 2. Obter administrador.

    admin_address = verificar_conta_administradora()

    # 3. Consultar identidade.

    identidade = consultar_identidade(
        account_address
    )

    if not identidade["active"]:
        raise ValueError(
            "A identidade não existe ou já está desativada."
        )

    # 4. Enviar transação.

    transaction = (
        identity_registry.functions
        .deactivateIdentity(account_address)
        .transact({
            "from": admin_address
        })
    )

    # 5. Aguardar confirmação.

    receipt = w3.eth.wait_for_transaction_receipt(
        transaction
    )

    if receipt["status"] != 1:
        raise RuntimeError(
            "A transação de desativação da identidade falhou."
        )

    return {
        "message": "Identidade desativada com sucesso.",
        "account": account_address,
        "transaction_hash": receipt["transactionHash"].hex(),
        "block_number": receipt["blockNumber"],
        "gas_used": receipt["gasUsed"],
    }
