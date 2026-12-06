from eth_account import Account
from web3 import Web3

from backend.services.blockchain_service import (
    w3,
    consent_manager,
    identity_registry,
    file_registry,
)

from backend.services.wallet_service import (
    obter_chave_privada,
    consultar_carteira,
)


# =========================================================
# CONSTANTES DE IDENTIDADE
# =========================================================

ENTITY_PERSON = 1
ENTITY_INSTITUTION = 2

ROLE_PATIENT = 1
ROLE_PROFESSIONAL = 2

SALDO_MINIMO_GAS = Web3.to_wei(0.01, "ether")
VALOR_FINANCIAMENTO = Web3.to_wei(0.05, "ether")


# =========================================================
# CATEGORIAS E TIPOS DE CONSENTIMENTO
# =========================================================

CATEGORIAS_VALIDAS = {
    "RESULTADOS_LABORATORIAIS",
    "EXAMES_IMAGEM",
    "HISTORICO_MEDICO",
}

TIPOS_CONSENTIMENTO = {
    "HISTORICO_COMPLETO": 0,
    "ACESSO_COMPLETO": 0,
    "FULL_ACCESS": 0,
    "CATEGORIA": 1,
    "ACESSO_POR_CATEGORIA": 1,
    "CATEGORY_ACCESS": 1,
    "ARQUIVOS_ESPECIFICOS": 2,
    "ACESSO_A_ARQUIVOS_ESPECIFICOS": 2,
    "SPECIFIC_FILES": 2,
}


# =========================================================
# VALIDAÇÃO DE ENDEREÇOS
# =========================================================

def verificar_endereco(address):
    """Valida e converte um endereço Ethereum para checksum."""

    if not Web3.is_address(address):
        raise ValueError("Endereço Ethereum inválido.")

    return Web3.to_checksum_address(address)


# =========================================================
# VALIDAÇÃO DE IDENTIDADES
# =========================================================

def consultar_identidade_blockchain(address):
    """
    Consulta a identidade no IdentityRegistry.

    Retorno do contrato:
    entity_type, identifier, roles_code, active.
    """

    address = verificar_endereco(address)

    (
        entity_type,
        identifier,
        roles_code,
        active,
    ) = (
        identity_registry.functions
        .getIdentity(address)
        .call()
    )

    if not active:
        raise ValueError(
            "Identidade não cadastrada ou inativa."
        )

    if entity_type not in (
        ENTITY_PERSON,
        ENTITY_INSTITUTION,
    ):
        raise ValueError(
            "Tipo de identidade não reconhecido."
        )

    return {
        "account": address,
        "entity_type": entity_type,
        "roles_code": roles_code,
        "active": active,
    }


def verificar_identidade_ativa(
    address,
    entity_types_permitidos,
    role_required=None,
):
    """
    Verifica se uma identidade está ativa e se corresponde
    ao tipo de entidade e, quando aplicável, ao papel exigido.

    ENTITY_PERSON:
        Pode possuir os papéis patient e professional.

    ENTITY_INSTITUTION:
        Representa uma instituição, sem papéis individuais.
    """

    identidade = consultar_identidade_blockchain(address)

    entity_type = identidade["entity_type"]
    roles_code = identidade["roles_code"]

    if entity_type not in entity_types_permitidos:
        raise ValueError(
            "O tipo de entidade não possui autorização "
            "para realizar esta operação."
        )

    if role_required is not None:

        if entity_type != ENTITY_PERSON:
            raise ValueError(
                "O papel exigido somente pode ser atribuído a pessoas."
            )

        if (roles_code & role_required) == 0:
            raise ValueError(
                "A pessoa não possui o papel necessário."
            )

    return entity_type


def verificar_carteira_ativa(
    address,
    entity_type_esperado,
):
    """
    Verifica se existe uma carteira ativa no SQLite
    e se seu tipo corresponde à identidade da blockchain.
    """

    address = verificar_endereco(address)

    carteira = consultar_carteira(address)

    if carteira is None:
        raise ValueError(
            "Carteira não encontrada no banco de dados."
        )

    if carteira["status"] != "active":
        raise ValueError(
            "A carteira não está ativa."
        )

    if carteira["entity_type"] != entity_type_esperado:
        raise ValueError(
            "O tipo da carteira não corresponde à identidade "
            "registrada na blockchain."
        )

    return carteira


# =========================================================
# VALIDAÇÃO DA CARTEIRA DO PACIENTE
# =========================================================

def obter_carteira_paciente(patient_address):
    """
    Recupera e valida a carteira do paciente.

    Exige:
    - Identidade ativa na blockchain.
    - Entidade do tipo Person.
    - Papel Patient.
    - Carteira ativa no SQLite.
    - Chave privada correspondente ao endereço.
    """

    patient_address = verificar_endereco(
        patient_address
    )

    verificar_identidade_ativa(
        patient_address,
        [ENTITY_PERSON],
        role_required=ROLE_PATIENT,
    )

    verificar_carteira_ativa(
        patient_address,
        "person",
    )

    private_key = obter_chave_privada(
        patient_address
    )

    if not private_key:
        raise ValueError(
            "Chave privada do paciente não encontrada."
        )

    account = Account.from_key(private_key)

    if account.address != patient_address:
        raise ValueError(
            "A chave privada não corresponde à carteira."
        )

    return patient_address, private_key


# =========================================================
# VALIDAÇÃO DO DESTINATÁRIO
# =========================================================

def verificar_destinatario(recipient_address):
    """
    Verifica se o destinatário é:

    - Uma pessoa com papel Professional; ou
    - Uma instituição ativa.

    Também verifica a carteira correspondente no SQLite.
    """

    recipient_address = verificar_endereco(
        recipient_address
    )

    identidade = consultar_identidade_blockchain(
        recipient_address
    )

    entity_type = identidade["entity_type"]
    roles_code = identidade["roles_code"]

    if entity_type == ENTITY_PERSON:

        if (roles_code & ROLE_PROFESSIONAL) == 0:
            raise ValueError(
                "O destinatário não possui o papel de profissional."
            )

        entity_type_esperado = "person"

    elif entity_type == ENTITY_INSTITUTION:

        entity_type_esperado = "institution"

    else:

        raise ValueError(
            "O destinatário não é um profissional ou instituição."
        )

    verificar_carteira_ativa(
        recipient_address,
        entity_type_esperado,
    )

    return recipient_address


# =========================================================
# FINANCIAMENTO DE GAS
# =========================================================

def garantir_saldo_gas(account_address):
    """
    Financia a carteira utilizando a conta administradora
    do Ganache, exclusivamente para testes locais.
    """

    saldo = w3.eth.get_balance(
        account_address
    )

    if saldo >= SALDO_MINIMO_GAS:
        return

    admin = Web3.to_checksum_address(
        identity_registry.functions.admin().call()
    )

    contas_ganache = [
        Web3.to_checksum_address(account)
        for account in w3.eth.accounts
    ]

    if admin not in contas_ganache:
        raise RuntimeError(
            "Conta administradora não está disponível no Ganache."
        )

    saldo_admin = w3.eth.get_balance(admin)

    if saldo_admin < VALOR_FINANCIAMENTO:
        raise RuntimeError(
            "Saldo insuficiente na conta administradora do Ganache."
        )

    transaction_hash = w3.eth.send_transaction({
        "from": admin,
        "to": account_address,
        "value": VALOR_FINANCIAMENTO,
    })

    receipt = w3.eth.wait_for_transaction_receipt(
        transaction_hash
    )

    if receipt["status"] != 1:
        raise RuntimeError(
            "Falha ao financiar a carteira do paciente."
        )


# =========================================================
# ENVIO DE TRANSAÇÕES ASSINADAS
# =========================================================

def enviar_transacao_assinada(
    contract_function,
    account_address,
    private_key,
):
    """Constrói, assina e envia uma transação blockchain."""

    nonce = w3.eth.get_transaction_count(
        account_address,
        "pending"
    )

    gas_price = w3.eth.gas_price

    transaction_base = {
        "from": account_address,
        "nonce": nonce,
        "chainId": w3.eth.chain_id,
        "gasPrice": gas_price,
    }

    gas_estimado = contract_function.estimate_gas({
        "from": account_address
    })

    transaction_base["gas"] = gas_estimado * 120 // 100

    transaction = contract_function.build_transaction(
        transaction_base
    )

    signed_transaction = Account.sign_transaction(
        transaction,
        private_key
    )

    transaction_hash = w3.eth.send_raw_transaction(
        signed_transaction.raw_transaction
    )

    receipt = w3.eth.wait_for_transaction_receipt(
        transaction_hash
    )

    if receipt["status"] != 1:
        raise RuntimeError(
            "A transação foi revertida pela blockchain."
        )

    return transaction_hash, receipt


# =========================================================
# CONVERSÃO DE IDENTIFICADORES DE ARQUIVOS
# =========================================================

def converter_file_id(file_id):
    """Converte um identificador hexadecimal para bytes32."""

    try:
        file_id_bytes = Web3.to_bytes(
            hexstr=file_id
        )

    except (ValueError, TypeError):
        raise ValueError(
            "Identificador de arquivo inválido."
        )

    if len(file_id_bytes) != 32:
        raise ValueError(
            "O identificador do arquivo deve possuir 32 bytes."
        )

    return file_id_bytes


# =========================================================
# VALIDAÇÃO DE ARQUIVOS DO PACIENTE
# =========================================================

def validar_arquivos_paciente(
    file_ids,
    patient_address,
):
    """
    Verifica se os arquivos existem no FileRegistry
    e pertencem ao paciente informado.
    """

    if not isinstance(file_ids, list) or not file_ids:
        raise ValueError(
            "Informe pelo menos um arquivo para o consentimento."
        )

    if len(file_ids) > 50:
        raise ValueError(
            "O consentimento permite no máximo 50 arquivos por operação."
        )

    arquivos_bytes = []
    arquivos_unicos = set()

    for file_id in file_ids:

        file_id_bytes = converter_file_id(
            file_id
        )

        if file_id_bytes in arquivos_unicos:
            raise ValueError(
                "A lista contém identificadores de arquivos duplicados."
            )

        arquivos_unicos.add(file_id_bytes)

        (
            paciente_arquivo,
            hash_arquivo,
            categoria,
            data_registro,
            existe,
        ) = (
            file_registry.functions
            .getFileInfo(file_id_bytes)
            .call()
        )

        if not existe:
            raise ValueError(
                f"O arquivo {file_id} não está registrado na blockchain."
            )

        paciente_arquivo = Web3.to_checksum_address(
            paciente_arquivo
        )

        if paciente_arquivo != patient_address:
            raise ValueError(
                f"O arquivo {file_id} não pertence ao paciente informado."
            )

        arquivos_bytes.append(
            file_id_bytes
        )

    return arquivos_bytes


# =========================================================
# CONCESSÃO DE CONSENTIMENTO
# =========================================================

def conceder_consentimento(
    patient_address,
    recipient_address,
    consent_type,
    expiration,
    category=None,
    file_ids=None,
):
    """
    Registra um consentimento de acesso ao RES.

    Tipos aceitos:
    - HISTORICO_COMPLETO
    - CATEGORIA
    - ARQUIVOS_ESPECIFICOS
    """

    # 1. Validar paciente e destinatário

    patient_address, private_key = obter_carteira_paciente(
        patient_address
    )

    recipient_address = verificar_destinatario(
        recipient_address
    )

    # 2. Validar tipo de consentimento

    if not isinstance(consent_type, str):
        raise ValueError(
            "Tipo de consentimento inválido."
        )

    consent_type = consent_type.strip().upper()

    if consent_type not in TIPOS_CONSENTIMENTO:
        raise ValueError(
            "Tipo de consentimento não reconhecido."
        )

    tipo = TIPOS_CONSENTIMENTO[consent_type]

    # 3. Validar expiração

    if (
        not isinstance(expiration, int)
        or isinstance(expiration, bool)
    ):
        raise ValueError(
            "A expiração deve ser um timestamp inteiro."
        )

    blockchain_time = w3.eth.get_block(
        "latest"
    )["timestamp"]

    if expiration <= blockchain_time:
        raise ValueError(
            "A data de expiração deve estar no futuro."
        )

    # 4. Preparar função correspondente ao tipo

    if tipo == 0:

        contract_function = (
            consent_manager.functions
            .grantFullAccess(
                recipient_address,
                expiration,
            )
        )

        categoria_retorno = None
        arquivos_retorno = []

    elif tipo == 1:

        if not isinstance(category, str):
            raise ValueError(
                "Informe a categoria autorizada."
            )

        category = category.strip().upper()

        if category not in CATEGORIAS_VALIDAS:
            raise ValueError(
                "Categoria de documento inválida."
            )

        category_bytes = Web3.keccak(
            text=category
        )

        contract_function = (
            consent_manager.functions
            .grantCategoryAccess(
                recipient_address,
                category_bytes,
                expiration,
            )
        )

        categoria_retorno = category
        arquivos_retorno = []

    else:

        arquivos_bytes = validar_arquivos_paciente(
            file_ids,
            patient_address,
        )

        contract_function = (
            consent_manager.functions
            .grantSpecificFiles(
                recipient_address,
                arquivos_bytes,
                expiration,
            )
        )

        categoria_retorno = None

        arquivos_retorno = [
            Web3.to_hex(file_id)
            for file_id in arquivos_bytes
        ]

    # 5. Enviar transação

    garantir_saldo_gas(
        patient_address
    )

    transaction_hash, receipt = enviar_transacao_assinada(
        contract_function,
        patient_address,
        private_key,
    )

    # 6. Recuperar identificador pelo evento

    events = (
        consent_manager.events
        .ConsentGranted()
        .process_receipt(receipt)
    )

    if not events:
        raise RuntimeError(
            "Transação confirmada, mas o evento ConsentGranted "
            "não foi encontrado."
        )

    consent_id = events[0]["args"]["consentId"]

    return {
        "consent_id": consent_id,
        "patient": patient_address,
        "recipient": recipient_address,
        "consent_type": tipo,
        "category": categoria_retorno,
        "file_ids": arquivos_retorno,
        "expiration": expiration,
        "transaction_hash": transaction_hash.hex(),
        "block_number": receipt["blockNumber"],
        "gas_used": receipt["gasUsed"],
    }


# =========================================================
# REVOGAÇÃO DE CONSENTIMENTO
# =========================================================

def revogar_consentimento(
    consent_id,
    patient_address,
):
    """Revoga um consentimento utilizando a carteira do paciente."""

    if (
        not isinstance(consent_id, int)
        or isinstance(consent_id, bool)
        or consent_id < 1
    ):
        raise ValueError(
            "Identificador de consentimento inválido."
        )

    patient_address, private_key = obter_carteira_paciente(
        patient_address
    )

    consent = (
        consent_manager.functions
        .getConsentStatus(consent_id)
        .call()
    )

    consent_patient = Web3.to_checksum_address(
        consent[0]
    )

    active = consent[6]

    if consent_patient != patient_address:
        raise ValueError(
            "O consentimento não pertence ao paciente informado."
        )

    if not active:
        raise ValueError(
            "O consentimento já está inativo."
        )

    garantir_saldo_gas(
        patient_address
    )

    contract_function = (
        consent_manager.functions
        .revokeConsent(consent_id)
    )

    transaction_hash, receipt = enviar_transacao_assinada(
        contract_function,
        patient_address,
        private_key,
    )

    return {
        "consent_id": consent_id,
        "patient": patient_address,
        "revoked": True,
        "transaction_hash": transaction_hash.hex(),
        "block_number": receipt["blockNumber"],
        "gas_used": receipt["gasUsed"],
    }


# =========================================================
# AUTORIZAÇÃO DE ACESSO
# =========================================================

def autorizar_acesso(
    consent_id,
    recipient_address,
    file_id,
):
    """
    Verifica se o destinatário possui autorização para acessar
    determinado arquivo, considerando o consentimento registrado.

    Os dados do arquivo são obtidos diretamente do FileRegistry.
    """

    if (
        not isinstance(consent_id, int)
        or isinstance(consent_id, bool)
        or consent_id < 1
    ):
        raise ValueError(
            "Identificador de consentimento inválido."
        )

    # 1. Validar destinatário

    recipient_address = verificar_destinatario(
        recipient_address
    )

    # 2. Converter identificador

    file_id_bytes = converter_file_id(
        file_id
    )

    # 3. Consultar arquivo

    (
        patient_address,
        file_hash,
        category_bytes,
        registered_at,
        exists,
    ) = (
        file_registry.functions
        .getFileInfo(file_id_bytes)
        .call()
    )

    if not exists:
        raise FileNotFoundError(
            "Arquivo não encontrado na blockchain."
        )

    patient_address = Web3.to_checksum_address(
        patient_address
    )

    # 4. Consultar consentimento

    consent = (
        consent_manager.functions
        .getConsentStatus(consent_id)
        .call()
    )

    consent_patient = Web3.to_checksum_address(
        consent[0]
    )

    consent_recipient = Web3.to_checksum_address(
        consent[1]
    )

    if consent_patient != patient_address:
        raise PermissionError(
            "O consentimento não pertence ao paciente do arquivo."
        )

    if consent_recipient != recipient_address:
        raise PermissionError(
            "O consentimento pertence a outro destinatário."
        )

    if not consent[6] or not consent[7]:
        raise PermissionError(
            "Consentimento inativo ou expirado."
        )

    # 5. Consultar autorização no contrato

    autorizado = (
        consent_manager.functions
        .authorizeAccess(
            consent_id,
            file_id_bytes,
            category_bytes,
            patient_address,
        )
        .call({
            "from": recipient_address
        })
    )

    return {
        "consent_id": consent_id,
        "recipient": recipient_address,
        "patient": patient_address,
        "file_id": Web3.to_hex(file_id_bytes),
        "authorized": autorizado,
    }