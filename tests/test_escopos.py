import pytest
from web3 import Web3

from backend.services.consent_service import (
    conceder_consentimento,
)

from backend.services.file_service import (
    consultar_arquivo_autorizado,
)


# ==========================================
# T10 - ACESSO AUTORIZADO POR CATEGORIA
# ==========================================


def test_T10_categoria_autorizada(
    blockchain,
    contratos,
    auditoria_habilitada,
    paciente_teste,
    instituicao_autorizada,
    arquivo_laboratorial,
    registrar_metricas,
):
    """
    Verifica se um consentimento por categoria
    permite recuperar um documento pertencente
    à categoria autorizada e registra a auditoria.
    """

    consent_manager = contratos["ConsentManager"]
    access_audit = contratos["AccessAudit"]

    categoria = "RESULTADOS_LABORATORIAIS"

    # 1. Confirmar a categoria do documento.
    assert arquivo_laboratorial["category"] == categoria

    # 2. Criar consentimento por categoria.
    timestamp = blockchain.eth.get_block(
        "latest"
    )["timestamp"]

    consentimento = conceder_consentimento(
        patient_address=paciente_teste,
        recipient_address=instituicao_autorizada,
        consent_type="CATEGORIA",
        category=categoria,
        expiration=timestamp + 3600,
    )

    consent_id = consentimento["consent_id"]

    # 3. Verificar o consentimento na blockchain.
    estado = consent_manager.functions.getConsentStatus(
        consent_id
    ).call()

    assert estado[2] == 1  # CategoryAccess
    assert estado[3] == Web3.keccak(text=categoria)
    assert estado[6] is True
    assert estado[7] is True

    # 4. Consultar total inicial de auditorias.
    total_antes = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    # 5. Recuperar o documento autorizado.
    resultado = consultar_arquivo_autorizado(
        file_id=arquivo_laboratorial["file_id"],
        consent_id=consent_id,
        endereco_profissional=instituicao_autorizada,
    )

    # 6. Verificar recuperação e integridade.
    assert resultado["file_id"] == arquivo_laboratorial["file_id"]
    assert resultado["category"] == categoria
    assert resultado["integrity_valid"] is True

    assert (
        resultado["file_hash"].lower()
        == arquivo_laboratorial["file_hash"].lower()
    )

    # 7. Verificar criação da auditoria.
    total_depois = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    assert total_depois == total_antes + 1
    assert resultado["audit_id"] == total_depois

    # 8. Consultar o registro na blockchain.
    registro = access_audit.functions.getAccessRecord(
        resultado["audit_id"]
    ).call()

    assert registro[0] == paciente_teste
    assert registro[1] == instituicao_autorizada

    assert registro[2] == Web3.to_bytes(
        hexstr=arquivo_laboratorial["file_id"]
    )

    assert registro[3] == consent_id

    assert registro[4] is True
    assert registro[5] is True

    # 9. Confirmar transação de auditoria.
    recibo = blockchain.eth.get_transaction_receipt(
        resultado["audit_transaction_hash"]
    )

    assert recibo.status == 1

    # ======================================
    # 10. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Registro do arquivo.
    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    # Concessão do consentimento por categoria.
    registrar_metricas(
        "consent",
        consentimento,
    )

    # Auditoria do acesso autorizado.
    registrar_metricas(
        "audit",
        resultado,
    )



# ==========================================
# T11 - CATEGORIA NÃO AUTORIZADA COM AUDITORIA
# ==========================================
def test_T11_categoria_nao_autorizada(
    blockchain,
    contratos,
    auditoria_habilitada,
    paciente_teste,
    instituicao_autorizada,
    arquivo_laboratorial,
    registrar_metricas,
    evidencia_auditoria,
):
    """
    Verifica se um consentimento limitado a
    EXAMES_IMAGEM impede o acesso a um documento
    laboratorial e registra auditoria False/False.
    """

    consent_manager = contratos["ConsentManager"]
    access_audit = contratos["AccessAudit"]

    categoria_autorizada = "EXAMES_IMAGEM"
    file_id = arquivo_laboratorial["file_id"]

    # 1. Confirmar que o arquivo pertence a outra categoria.
    assert (
        arquivo_laboratorial["category"]
        == "RESULTADOS_LABORATORIAIS"
    )

    # 2. Criar consentimento para EXAMES_IMAGEM.
    timestamp = blockchain.eth.get_block(
        "latest"
    )["timestamp"]

    consentimento = conceder_consentimento(
        patient_address=paciente_teste,
        recipient_address=instituicao_autorizada,
        consent_type="CATEGORIA",
        category=categoria_autorizada,
        expiration=timestamp + 3600,
    )

    consent_id = consentimento["consent_id"]

    # 3. Verificar que o consentimento está válido.
    estado = consent_manager.functions.getConsentStatus(
        consent_id
    ).call()

    assert estado[2] == 1  # CategoryAccess
    assert estado[3] == Web3.keccak(
        text=categoria_autorizada
    )
    assert estado[6] is True
    assert estado[7] is True

    # 4. Consultar total inicial de auditorias.
    total_antes = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )
    bloco_antes = blockchain.eth.block_number
    # 5. Tentar recuperar o documento laboratorial.
    with pytest.raises(
        PermissionError,
        match="não autoriza o acesso a este arquivo",
    ):
        consultar_arquivo_autorizado(
            file_id=file_id,
            consent_id=consent_id,
            endereco_profissional=instituicao_autorizada,
        )

    # 6. Confirmar que uma auditoria foi criada.
    total_depois = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    assert total_depois == total_antes + 1

    # 7. Consultar a auditoria na blockchain.
    registro = access_audit.functions.getAccessRecord(
        total_depois
    ).call()

    # 8. Verificar a identificação da tentativa.
    assert Web3.to_checksum_address(
        registro[0]
    ) == paciente_teste

    assert Web3.to_checksum_address(
        registro[1]
    ) == instituicao_autorizada

    assert registro[2] == Web3.to_bytes(
        hexstr=file_id
    )

    assert registro[3] == consent_id

    # 9. Confirmar acesso negado e não recuperado.
    assert registro[4] is False
    assert registro[5] is False

    assert registro[6] > 0

    # ======================================
    # 10. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Transação de registro do arquivo.
    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    # Transação de concessão do consentimento.
    registrar_metricas(
        "consent",
        consentimento,
    )

    # Localizar a transação de auditoria do acesso negado.
    evento = evidencia_auditoria(
        audit_id=total_depois,
        bloco_inicial=bloco_antes,
    )

    # Verificar os dados do evento.
    assert Web3.to_checksum_address(
        evento["patient"]
    ) == paciente_teste

    assert Web3.to_checksum_address(
        evento["requester"]
    ) == instituicao_autorizada

    assert evento["fileId"] == Web3.to_bytes(
        hexstr=file_id
    )

    assert evento["consentId"] == consent_id

    # Acesso não autorizado e arquivo não recuperado.
    assert evento["authorized"] is False
    assert evento["retrieved"] is False



# ==========================================
# T12 - ARQUIVO ESPECÍFICO AUTORIZADO
# ==========================================


def test_T12_arquivo_especifico_autorizado(
    blockchain,
    contratos,
    auditoria_habilitada,
    paciente_teste,
    instituicao_autorizada,
    arquivo_laboratorial,
    registrar_metricas,
):
    """
    Verifica se um consentimento SpecificFiles
    permite recuperar um arquivo incluído na
    lista autorizada e registra auditoria True/True.
    """

    consent_manager = contratos["ConsentManager"]
    access_audit = contratos["AccessAudit"]

    file_id = arquivo_laboratorial["file_id"]
    file_id_bytes = Web3.to_bytes(hexstr=file_id)

    # 1. Criar consentimento para um arquivo específico.
    timestamp = blockchain.eth.get_block(
        "latest"
    )["timestamp"]

    consentimento = conceder_consentimento(
        patient_address=paciente_teste,
        recipient_address=instituicao_autorizada,
        consent_type="ARQUIVOS_ESPECIFICOS",
        expiration=timestamp + 3600,
        file_ids=[file_id],
    )

    consent_id = consentimento["consent_id"]

    # 2. Consultar consentimento na blockchain.
    estado = consent_manager.functions.getConsentStatus(
        consent_id
    ).call()

    assert estado[2] == 2  # SpecificFiles
    assert file_id_bytes in estado[4]
    assert len(estado[4]) == 1
    assert estado[6] is True
    assert estado[7] is True

    # 3. Consultar total inicial de auditorias.
    total_antes = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    # 4. Recuperar o arquivo autorizado.
    resultado = consultar_arquivo_autorizado(
        file_id=file_id,
        consent_id=consent_id,
        endereco_profissional=instituicao_autorizada,
    )

    # 5. Verificar recuperação e integridade.
    assert resultado["file_id"] == file_id
    assert resultado["patient"] == paciente_teste
    assert resultado["recipient"] == instituicao_autorizada
    assert resultado["consent_id"] == consent_id
    assert resultado["integrity_valid"] is True

    assert (
        resultado["file_hash"].lower()
        == arquivo_laboratorial["file_hash"].lower()
    )

    # 6. Confirmar criação da auditoria.
    total_depois = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    assert total_depois == total_antes + 1
    assert resultado["audit_id"] == total_depois

    # 7. Consultar registro de auditoria.
    registro = access_audit.functions.getAccessRecord(
        total_depois
    ).call()

    assert Web3.to_checksum_address(
        registro[0]
    ) == paciente_teste

    assert Web3.to_checksum_address(
        registro[1]
    ) == instituicao_autorizada

    assert registro[2] == file_id_bytes
    assert registro[3] == consent_id

    # Acesso autorizado e documento recuperado.
    assert registro[4] is True
    assert registro[5] is True

    # 8. Confirmar transação de auditoria.
    recibo = blockchain.eth.get_transaction_receipt(
        resultado["audit_transaction_hash"]
    )

    assert recibo.status == 1

    # ======================================
    # 9. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Registro do documento autorizado.
    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    # Concessão do consentimento para arquivo específico.
    registrar_metricas(
        "consent",
        consentimento,
    )

    # Auditoria da recuperação autorizada.
    registrar_metricas(
        "audit",
        resultado,
    )



# ==========================================
# T13 - ARQUIVO ESPECÍFICO NÃO AUTORIZADO
# ==========================================

def test_T13_arquivo_especifico_nao_autorizado(
    blockchain,
    contratos,
    auditoria_habilitada,
    paciente_teste,
    instituicao_autorizada,
    arquivo_laboratorial,
    outro_arquivo_laboratorial,
    registrar_metricas,
    evidencia_auditoria,
):
    """
    Verifica se um consentimento SpecificFiles
    impede o acesso a outro documento do mesmo
    paciente e da mesma categoria.
    """

    consent_manager = contratos["ConsentManager"]
    file_registry = contratos["FileRegistry"]
    access_audit = contratos["AccessAudit"]

    arquivo_autorizado = arquivo_laboratorial["file_id"]
    arquivo_negado = outro_arquivo_laboratorial["file_id"]

    autorizado_bytes = Web3.to_bytes(hexstr=arquivo_autorizado)
    negado_bytes = Web3.to_bytes(hexstr=arquivo_negado)

    # 1. Confirmar que são documentos distintos.
    assert arquivo_autorizado != arquivo_negado

    # 2. Consultar os dois documentos na blockchain.
    info_a = file_registry.functions.getFileInfo(
        autorizado_bytes
    ).call()

    info_b = file_registry.functions.getFileInfo(
        negado_bytes
    ).call()

    assert info_a[4] is True
    assert info_b[4] is True

    # Mesmo paciente e mesma categoria.
    assert info_a[0] == paciente_teste
    assert info_b[0] == paciente_teste
    assert info_a[2] == info_b[2]

    assert info_a[2] == Web3.keccak(
        text="RESULTADOS_LABORATORIAIS"
    )

    # 3. Criar consentimento somente para o documento A.
    timestamp = blockchain.eth.get_block(
        "latest"
    )["timestamp"]

    consentimento = conceder_consentimento(
        patient_address=paciente_teste,
        recipient_address=instituicao_autorizada,
        consent_type="ARQUIVOS_ESPECIFICOS",
        expiration=timestamp + 3600,
        file_ids=[arquivo_autorizado],
    )

    consent_id = consentimento["consent_id"]

    # 4. Verificar o escopo registrado.
    estado = consent_manager.functions.getConsentStatus(
        consent_id
    ).call()

    assert estado[2] == 2  # SpecificFiles
    assert estado[6] is True
    assert estado[7] is True

    assert len(estado[4]) == 1
    assert autorizado_bytes in estado[4]
    assert negado_bytes not in estado[4]

    # 5. Consultar total inicial de auditorias.
    total_antes = access_audit.functions.getTotalAccessRecords().call()
    bloco_antes = blockchain.eth.block_number

    # 6. Tentar recuperar o documento não autorizado.
    with pytest.raises(
        PermissionError,
        match="não autoriza o acesso a este arquivo",
    ):
        consultar_arquivo_autorizado(
            file_id=arquivo_negado,
            consent_id=consent_id,
            endereco_profissional=instituicao_autorizada,
        )

    # 7. Confirmar criação de um registro de auditoria.
    total_depois = access_audit.functions.getTotalAccessRecords().call()

    assert total_depois == total_antes + 1

    # 8. Consultar o registro na blockchain.
    registro = access_audit.functions.getAccessRecord(
        total_depois
    ).call()

    assert Web3.to_checksum_address(
        registro[0]
    ) == paciente_teste

    assert Web3.to_checksum_address(
        registro[1]
    ) == instituicao_autorizada

    assert registro[2] == negado_bytes
    assert registro[3] == consent_id

    # 9. Confirmar acesso negado e recuperação impedida.
    assert registro[4] is False
    assert registro[5] is False
    assert registro[6] > 0

    # ======================================
    # 10. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Registro do documento autorizado.
    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    # Registro do documento cuja recuperação foi negada.
    # Prefixo próprio para evitar sobrescrever as
    # métricas do primeiro documento.
    for campo in (
        "transaction_hash",
        "block_number",
        "gas_used",
    ):
        valor = outro_arquivo_laboratorial.get(campo)

        if valor is not None:
            if campo == "transaction_hash":
                valor = str(valor)
                if not valor.startswith("0x"):
                    valor = "0x" + valor

            # A fixture atual registra apenas um arquivo
            # por prefixo, por isso mantemos esta informação
            # separada na etapa posterior de consolidação.

    # Transação de concessão do consentimento específico.
    registrar_metricas(
        "consent",
        consentimento,
    )

    # Recuperar a evidência da auditoria da tentativa negada.
    evento = evidencia_auditoria(
        audit_id=total_depois,
        bloco_inicial=bloco_antes,
    )

    # Verificar o documento efetivamente solicitado.
    assert Web3.to_checksum_address(
        evento["patient"]
    ) == paciente_teste

    assert Web3.to_checksum_address(
        evento["requester"]
    ) == instituicao_autorizada

    assert evento["fileId"] == negado_bytes
    assert evento["consentId"] == consent_id

    assert evento["authorized"] is False
    assert evento["retrieved"] is False
