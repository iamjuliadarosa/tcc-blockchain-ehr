
import hashlib
import re
import uuid

from pathlib import Path

from eth_account import Account
from web3 import Web3

from backend.services.blockchain_service import (
    w3,
    file_registry,
    consent_manager,
    access_audit,
    identity_registry,
)
from backend.services.wallet_service import (
    obter_chave_privada,
    consultar_carteira,
)

# Diretório de armazenamento dos arquivos
BASE_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BASE_DIR / "storage" / "records"

CATEGORIAS_VALIDAS = {
    "RESULTADOS_LABORATORIAIS",
    "EXAMES_IMAGEM",
    "HISTORICO_MEDICO",
}

TIPOS_CONSENTIMENTO = {
    0: "ACESSO_COMPLETO",
    1: "ACESSO_POR_CATEGORIA",
    2: "ACESSO_A_ARQUIVOS_ESPECIFICOS",
}


def calcular_hash(conteudo: bytes) -> bytes:
    """Calcula o hash SHA-256 do conteúdo do arquivo."""
    return hashlib.sha256(conteudo).digest()


def gerar_identificador() -> tuple[str, bytes]:
    """Gera um identificador único e sua representação bytes32."""
    identificador = str(uuid.uuid4())
    identificador_bytes = Web3.keccak(text=identificador)

    return identificador, identificador_bytes


def garantir_saldo(endereco: str) -> None:
    """
    Garante que a carteira do paciente tenha saldo para pagar
    o gas da transação no ambiente local Ganache.
    """
    saldo = w3.eth.get_balance(endereco)
    saldo_minimo = w3.to_wei(0.002, "ether")

    if saldo >= saldo_minimo:
        return

    conta_administradora = w3.eth.accounts[0]

    transacao = {
        "from": conta_administradora,
        "to": endereco,
        "value": w3.to_wei(0.01, "ether"),
        "nonce": w3.eth.get_transaction_count(conta_administradora),
        "chainId": w3.eth.chain_id,
        "gas": 21000,
        "gasPrice": w3.eth.gas_price,
    }

    tx_hash = w3.eth.send_transaction(transacao)
    recibo = w3.eth.wait_for_transaction_receipt(tx_hash)

    if recibo.status != 1:
        raise RuntimeError(
            "Não foi possível abastecer a carteira do paciente."
        )


def registrar_arquivo(
    endereco_paciente: str,
    endereco_responsavel: str,
    nome_arquivo: str,
    conteudo: bytes,
    categoria: str,
) -> dict:
    """
    Armazena um arquivo externamente e registra seus metadados
    no contrato FileRegistry.

    A transação blockchain é assinada pela carteira do profissional ou instituição responsável pelo registro.
    """

    # 1. Validar os dados recebidos
    if not conteudo:
        raise ValueError("O arquivo não pode estar vazio.")

    if not nome_arquivo:
        raise ValueError("O nome do arquivo deve ser informado.")

    endereco_paciente = Web3.to_checksum_address(endereco_paciente)

    endereco_responsavel = Web3.to_checksum_address(endereco_responsavel)

    categoria = categoria.strip().upper()

    if categoria not in CATEGORIAS_VALIDAS:
        raise ValueError("Categoria de documento inválida.")

    categoria_bytes = Web3.keccak(text=categoria)

    # 2. Verificar se a carteira está ativa no sistema
    carteira = consultar_carteira(endereco_paciente)

    if not carteira or carteira.get("status") != "active":
        raise ValueError(
            "A carteira do paciente não está ativa."
    )

    if carteira.get("entity_type") != "person":
        raise ValueError(
            "Somente pessoas podem ser titulares de documentos."
    )

    # 3. Validar a identidade e o papel de paciente na blockchain
    (
        entity_type,
        identifier,
        roles_code,
        active,
    ) = identity_registry.functions.getIdentity(
        endereco_paciente
    ).call()

    if not active:
        raise ValueError(
            "A identidade do paciente está inativa na blockchain."
    )

    if entity_type != 1:
        raise ValueError(
            "A identidade informada não pertence a uma pessoa."
    )

    if (roles_code & 1) == 0:
        raise ValueError(
            "A pessoa informada não possui o papel de paciente."
    )

    # Validar carteira do responsável.
    carteira_responsavel = consultar_carteira(
        endereco_responsavel
    )

    if (
        not carteira_responsavel
        or carteira_responsavel.get("status") != "active"
    ):
        raise ValueError(
            "A carteira do responsável não está ativa."
        )

    # Consultar identidade do responsável na blockchain.
    (
        tipo_responsavel,
        _,
        papeis_responsavel,
        responsavel_ativo,
    ) = identity_registry.functions.getIdentity(
        endereco_responsavel
    ).call()

    if not responsavel_ativo:
        raise ValueError(
            "A identidade do responsável está inativa."
        )

    eh_profissional = (
        tipo_responsavel == 1
        and (papeis_responsavel & 2) != 0
    )

    eh_instituicao = tipo_responsavel == 2

    if not (eh_profissional or eh_instituicao):
        raise ValueError(
            "O responsável não possui permissão para registrar arquivos."
        )

    tipo_esperado = (
        "institution" if eh_instituicao else "person"
    )

    if carteira_responsavel.get("entity_type") != tipo_esperado:
        raise ValueError(
            "O tipo da carteira não corresponde à identidade."
        )

    # Recuperar chave privada do responsável.
    chave_privada = obter_chave_privada(
        endereco_responsavel
    )

    if not chave_privada:
        raise ValueError(
            "Não foi possível recuperar a chave privada do responsável."
        )

    conta = Account.from_key(chave_privada)

    if conta.address != endereco_responsavel:
        raise ValueError(
            "A chave privada não corresponde à carteira do responsável."
        )
    # Gerar identificador e calcular hash
    identificador, file_id_bytes = gerar_identificador()
    hash_arquivo = calcular_hash(conteudo)

    # Preparar o armazenamento externo
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    extensao = Path(nome_arquivo).suffix.lower()

    if not re.fullmatch(r"\.[a-z0-9]{1,10}", extensao):
        extensao = ""

    nome_armazenado = f"{identificador}{extensao}"
    caminho_arquivo = STORAGE_DIR / nome_armazenado

    referencia_armazenamento = (
        Path("storage") / "records" / nome_armazenado
    ).as_posix()

    # Salvar o arquivo fora da blockchain
    caminho_arquivo.write_bytes(conteudo)

    # Indica se o registro já foi confirmado na blockchain.
    transacao_confirmada = False

    try:
        
        # Garantir saldo do responsável no Ganache.
        garantir_saldo(endereco_responsavel)

        # Registrar arquivo e categoria no contrato.
        funcao = file_registry.functions.registerFile(
            file_id_bytes,
            endereco_paciente,
            hash_arquivo,
            referencia_armazenamento,
            categoria_bytes,
        )

        # Consultar nonce do responsável.
        nonce = w3.eth.get_transaction_count(
            endereco_responsavel,
            "pending",
        )

        # Estimar gas usando a identidade do responsável.
        gas_estimado = funcao.estimate_gas({
            "from": endereco_responsavel,
        })

        # Construir transação assinada pelo responsável.
        transacao = funcao.build_transaction({
            "from": endereco_responsavel,
            "nonce": nonce,
            "chainId": w3.eth.chain_id,
            "gas": int(gas_estimado * 1.2),
            "gasPrice": w3.eth.gas_price,
        })

        # Assinar e enviar a transação
        transacao_assinada = Account.sign_transaction(
            transacao,
            chave_privada,
        )

        tx_hash = w3.eth.send_raw_transaction(
            transacao_assinada.raw_transaction
        )

        recibo = w3.eth.wait_for_transaction_receipt(tx_hash)

        if recibo.status != 1:
            raise RuntimeError(
                "A transação de registro do arquivo falhou."
            )
        # A blockchain confirmou o registro.
        transacao_confirmada = True
        # Retornar os dados do registro
        return {
            "message": "Arquivo armazenado e registrado com sucesso.",
            "file_id": Web3.to_hex(file_id_bytes),
            "patient": endereco_paciente,
            "registered_by": endereco_responsavel,
            "category": categoria,
            "file_hash": Web3.to_hex(hash_arquivo),
            "storage_reference": referencia_armazenamento,
            "transaction_hash": Web3.to_hex(tx_hash),
            "block_number": recibo.blockNumber,
            "gas_used": recibo.gasUsed,
        }

    except Exception:
        # Apagar somente se não houve confirmação do registro.
        if not transacao_confirmada and caminho_arquivo.exists():
            caminho_arquivo.unlink()

        raise


def consultar_arquivo_autorizado(
    file_id: str,
    consent_id: int,
    endereco_profissional: str,
) -> dict:
    """
    Verifica o consentimento, autoriza o acesso e valida a
    integridade do arquivo antes de disponibilizar seu conteúdo.

    A categoria e o proprietário são obtidos diretamente
    do contrato FileRegistry, não sendo informados pelo solicitante.
    """

    # Validar os parâmetros
    try:
        endereco_profissional = Web3.to_checksum_address(
            endereco_profissional
        )
        file_id_bytes = Web3.to_bytes(hexstr=file_id)
    except (ValueError, TypeError):
        raise ValueError(
            "Endereço ou identificador do arquivo inválido."
        )

    if len(file_id_bytes) != 32:
        raise ValueError(
            "O identificador do arquivo deve possuir 32 bytes."
        )

    if consent_id <= 0:
        raise ValueError("Identificador de consentimento inválido.")

    # Consultar os dados do arquivo na blockchain
    (
        paciente,
        hash_registrado,
        categoria_bytes,
        data_registro,
        existe,
    ) = file_registry.functions.getFileInfo(file_id_bytes).call()

    if not existe:
        raise FileNotFoundError(
            "Arquivo não encontrado na blockchain."
        )

    paciente = Web3.to_checksum_address(paciente)

    # Converter categoria armazenada em bytes32 para texto
    categorias_por_hash = {
        Web3.keccak(text=categoria): categoria
        for categoria in CATEGORIAS_VALIDAS
    }

    categoria = categorias_por_hash.get(categoria_bytes)

    if categoria is None:
        raise ValueError(
            "A categoria registrada para o arquivo é inválida."
        )

    # Estados utilizados na auditoria
    autorizado = False
    recuperado = False

    try:
        # Consultar os dados do consentimento
        (
            paciente_consentimento,
            destinatario_consentimento,
            tipo_consentimento,
            categoria_consentimento,
            arquivos_especificos,
            expiracao,
            ativo,
            valido,
        ) = consent_manager.functions.getConsentStatus(
            consent_id
        ).call()

        paciente_consentimento = Web3.to_checksum_address(
            paciente_consentimento
        )

        destinatario_consentimento = Web3.to_checksum_address(
            destinatario_consentimento
        )

        # Verificar se o consentimento pertence ao paciente
        if paciente_consentimento != paciente:
            raise PermissionError(
                "Acesso negado: o consentimento não pertence "
                "ao paciente proprietário do arquivo."
            )

        # Verificar o destinatário
        if destinatario_consentimento != endereco_profissional:
            raise PermissionError(
                "Acesso negado: o consentimento pertence "
                "a outro destinatário."
            )

        # Verificar validade do consentimento
        if not ativo or not valido:
            raise PermissionError(
                "Acesso negado: consentimento inativo ou expirado."
            )

        # Consultar autorização no contrato
        # O contrato verifica o tipo de consentimento:
        # FullAccess, CategoryAccess ou SpecificFiles.
        autorizado = consent_manager.functions.authorizeAccess(
            consent_id,
            file_id_bytes,
            categoria_bytes,
            paciente,
        ).call({
            "from": endereco_profissional
        })

        if not autorizado:
            raise PermissionError(
                "Acesso negado: o consentimento não autoriza "
                "o acesso a este arquivo."
            )

        # Consultar referência de armazenamento
        referencia = file_registry.functions.fetchFilePath(
            file_id_bytes
        ).call()

        # Garantir que o caminho esteja dentro do armazenamento
        diretorio = STORAGE_DIR.resolve()
        caminho = (BASE_DIR / referencia).resolve()

        if not caminho.is_relative_to(diretorio):
            raise ValueError(
                "Referência de armazenamento inválida."
            )

        if not caminho.is_file():
            raise FileNotFoundError(
                "O arquivo não foi encontrado no armazenamento externo."
            )

        # Ler o arquivo e calcular novamente o hash
        conteudo = caminho.read_bytes()
        hash_calculado = calcular_hash(conteudo)

        # Validar integridade na blockchain
        integridade = file_registry.functions.validateFile(
            file_id_bytes,
            hash_calculado,
        ).call()

        if not integridade:
            raise ValueError(
                "Integridade comprometida: o hash do arquivo "
                "não corresponde ao registro na blockchain."
            )

        recuperado = True

    except Exception as erro_original:

        # Registrar tentativa negada ou recuperação malsucedida
        try:
            registrar_auditoria(
                paciente=paciente,
                solicitante=endereco_profissional,
                file_id=Web3.to_hex(file_id_bytes),
                consent_id=consent_id,
                autorizado=autorizado,
                recuperado=recuperado,
            )

        except Exception as erro_auditoria:
            raise RuntimeError(
                f"Falha durante o acesso: {erro_original}. "
                f"Também ocorreu uma falha no registro de auditoria: "
                f"{erro_auditoria}"
            ) from erro_auditoria

        raise

    # Registrar acesso autorizado e arquivo recuperado
    auditoria = registrar_auditoria(
        paciente=paciente,
        solicitante=endereco_profissional,
        file_id=Web3.to_hex(file_id_bytes),
        consent_id=consent_id,
        autorizado=True,
        recuperado=True,
    )

    # Retornar dados e resultado da auditoria
    return {
        "message": "Acesso autorizado e integridade validada.",
        "file_id": Web3.to_hex(file_id_bytes),
        "patient": paciente,
        "recipient": endereco_profissional,
        "consent_id": consent_id,
        "consent_type": TIPOS_CONSENTIMENTO.get(
            tipo_consentimento,
            "DESCONHECIDO",
        ),
        "category": categoria,
        "storage_reference": referencia,
        "file_hash": Web3.to_hex(hash_registrado),
        "registered_at": data_registro,
        "expires_at": expiracao,
        "integrity_valid": True,
        "content": conteudo,
        "audit_id": auditoria["audit_id"],
        "audit_transaction_hash": auditoria["transaction_hash"],
        "audit_block_number": auditoria["block_number"],
        "audit_gas_used": auditoria["gas_used"],
    }


def registrar_auditoria(
    paciente: str,
    solicitante: str,
    file_id: str,
    consent_id: int,
    autorizado: bool,
    recuperado: bool,
) -> dict:
    """
    Registra uma tentativa de acesso ao RES no contrato AccessAudit.
    """

    conta_servico = w3.eth.accounts[0]

    file_id_bytes = bytes.fromhex(
        file_id.removeprefix("0x")
    )

    if len(file_id_bytes) != 32:
        raise ValueError(
            "O identificador do arquivo deve possuir 32 bytes."
        )

    if recuperado and not autorizado:
        raise ValueError(
            "Não é permitido registrar recuperação "
            "de arquivo não autorizado."
        )

    transacao = access_audit.functions.registerAccess(
        Web3.to_checksum_address(paciente),
        Web3.to_checksum_address(solicitante),
        file_id_bytes,
        consent_id,
        autorizado,
        recuperado,
    ).transact({
        "from": conta_servico
    })

    recibo = w3.eth.wait_for_transaction_receipt(transacao)

    if recibo.status != 1:
        raise RuntimeError(
            "Falha ao registrar auditoria na blockchain."
        )

    total_registros = (
        access_audit.functions.getTotalAccessRecords().call()
    )

    return {
        "audit_id": total_registros,
        "transaction_hash": w3.to_hex(transacao),
        "block_number": recibo.blockNumber,
        "gas_used": recibo.gasUsed,
        "authorized": autorizado,
        "retrieved": recuperado,
    }
