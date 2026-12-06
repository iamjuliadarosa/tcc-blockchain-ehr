import pytest
import hashlib

from web3 import Web3

from backend.services.file_service import (
    consultar_arquivo_autorizado,
)

from backend.services.file_service import (
    BASE_DIR,
    STORAGE_DIR,
    consultar_arquivo_autorizado,
)

# ==========================================
# T07 - ACESSO AUTORIZADO COM AUDITORIA
# ==========================================

def test_T07_acesso_autorizado_com_auditoria(
    blockchain,
    contratos,
    auditoria_habilitada,
    consentimento_integral,
    arquivo_laboratorial,
    instituicao_autorizada,
    registrar_metricas,
):
    """
    Verifica:
    - Autorização de acesso;
    - Recuperação do documento;
    - Integridade do conteúdo;
    - Registro da operação no AccessAudit.
    """

    access_audit = contratos["AccessAudit"]

    consent_id = consentimento_integral["consent_id"]
    paciente = consentimento_integral["patient"]
    instituicao = instituicao_autorizada
    file_id = arquivo_laboratorial["file_id"]

    # ======================================
    # 1. ESTADO INICIAL DA AUDITORIA
    # ======================================

    total_antes = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    # ======================================
    # 2. EXECUTAR RECUPERAÇÃO DO DOCUMENTO
    # ======================================

    resultado = consultar_arquivo_autorizado(
        file_id=file_id,
        consent_id=consent_id,
        endereco_profissional=instituicao,
    )
    
    # ======================================
    # REGISTRO CENTRALIZADO DE MÉTRICAS
    # ======================================

    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    registrar_metricas(
        "consent",
        consentimento_integral,
    )

    registrar_metricas(
        "audit",
        resultado,
    )


    # ======================================
    # 3. VERIFICAR O ACESSO
    # ======================================

    assert resultado["file_id"] == file_id
    assert resultado["patient"] == paciente
    assert resultado["recipient"] == instituicao
    assert resultado["consent_id"] == consent_id

    assert resultado["category"] == "RESULTADOS_LABORATORIAIS"
    assert resultado["integrity_valid"] is True

    # ======================================
    # 4. VERIFICAR A INTEGRIDADE
    # ======================================

    conteudo = resultado["content"]

    assert isinstance(conteudo, bytes)
    assert len(conteudo) > 0

    hash_calculado = (
        "0x" + hashlib.sha256(conteudo).hexdigest()
    )

    assert (
        hash_calculado.lower()
        == resultado["file_hash"].lower()
    )

    assert (
        resultado["file_hash"].lower()
        == arquivo_laboratorial["file_hash"].lower()
    )

    # ======================================
    # 5. VERIFICAR CRIAÇÃO DA AUDITORIA
    # ======================================

    total_depois = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    assert total_depois == total_antes + 1

    audit_id = resultado["audit_id"]

    assert audit_id == total_depois

    # ======================================
    # 6. CONSULTAR AUDITORIA NA BLOCKCHAIN
    # ======================================

    registro = (
        access_audit.functions
        .getAccessRecord(audit_id)
        .call()
    )

    assert Web3.to_checksum_address(registro[0]) == paciente

    assert Web3.to_checksum_address(registro[1]) == instituicao

    assert registro[2] == Web3.to_bytes(hexstr=file_id)

    assert registro[3] == consent_id

    assert registro[4] is True
    assert registro[5] is True

    assert registro[6] > 0

    # ======================================
    # 7. VERIFICAR TRANSAÇÃO DE AUDITORIA
    # ======================================

    recibo = blockchain.eth.get_transaction_receipt(
        resultado["audit_transaction_hash"]
    )

    assert recibo.status == 1

    assert (
        recibo.blockNumber
        == resultado["audit_block_number"]
    )

    assert (
        recibo.gasUsed
        == resultado["audit_gas_used"]
    )

    bloco = blockchain.eth.get_block(
        recibo.blockNumber
    )

    assert registro[6] == bloco["timestamp"]


# ==========================================
# T08 - ACESSO NEGADO COM AUDITORIA
# ==========================================

def test_T08_acesso_negado_com_auditoria(
    contratos,
    auditoria_habilitada,
    consentimento_integral,
    arquivo_laboratorial,
    outra_instituicao,
    blockchain,
    registrar_metricas,
    evidencia_auditoria
):
    """
    Verifica se uma instituição diferente da
    destinatária tem o acesso negado e se a
    tentativa é registrada no AccessAudit.
    """

    access_audit = contratos["AccessAudit"]

    consent_id = consentimento_integral["consent_id"]
    paciente = consentimento_integral["patient"]
    destinatario = consentimento_integral["recipient"]
    file_id = arquivo_laboratorial["file_id"]

    # 1. Confirmar que as instituições são diferentes.
    assert outra_instituicao != destinatario

    
    # 2. Consultar a quantidade inicial de auditorias.
    total_antes = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    # Registrar o bloco anterior à tentativa.
    bloco_antes = blockchain.eth.block_number

    # 3. Tentar recuperar o arquivo sem autorização.
    with pytest.raises(
        PermissionError,
        match="outro destinatário",
    ):
        consultar_arquivo_autorizado(
            file_id=file_id,
            consent_id=consent_id,
            endereco_profissional=outra_instituicao,
        )

    # 4. Confirmar que houve um novo registro.
    total_depois = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )

    assert total_depois == total_antes + 1

    # 5. Consultar a auditoria registrada.
    registro = (
        access_audit.functions
        .getAccessRecord(total_depois)
        .call()
    )

    # 6. Verificar os dados da tentativa.
    assert Web3.to_checksum_address(registro[0]) == paciente
    assert Web3.to_checksum_address(registro[1]) == outra_instituicao

    assert registro[2] == Web3.to_bytes(hexstr=file_id)
    assert registro[3] == consent_id

    # 7. Confirmar a decisão registrada.
    assert registro[4] is False
    assert registro[5] is False
    assert registro[6] > 0

    # ======================================
    # 8. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Registrar as transações de preparação.
    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    registrar_metricas(
        "consent",
        consentimento_integral,
    )

    # Localizar o evento de auditoria da tentativa negada.
    evento = evidencia_auditoria(
        audit_id=total_depois,
        bloco_inicial=bloco_antes,
    )

    # Confirmar os dados emitidos pelo evento.
    assert evento["patient"] == paciente
    assert evento["requester"] == outra_instituicao

    assert evento["fileId"] == Web3.to_bytes(
        hexstr=file_id
    )

    assert evento["consentId"] == consent_id
    assert evento["authorized"] is False
    assert evento["retrieved"] is False



# ==========================================
# T09 - ARQUIVO ADULTERADO COM AUDITORIA
# ==========================================

def test_T09_arquivo_adulterado_com_auditoria(
    blockchain,
    contratos,
    auditoria_habilitada,
    consentimento_integral,
    arquivo_laboratorial,
    instituicao_autorizada,
    registrar_metricas,
    evidencia_auditoria,
):
    """
    Verifica se uma alteração no arquivo externo:
    - É detectada pela validação de integridade;
    - Impede a recuperação bem-sucedida;
    - Gera auditoria True/False;
    - Não altera o hash registrado na blockchain.
    """

    access_audit = contratos["AccessAudit"]
    file_registry = contratos["FileRegistry"]

    consent_id = consentimento_integral["consent_id"]
    paciente = consentimento_integral["patient"]
    instituicao = instituicao_autorizada
    file_id = arquivo_laboratorial["file_id"]

    file_id_bytes = Web3.to_bytes(hexstr=file_id)

    # 1. Localizar o arquivo fictício criado pela fixture.
    referencia = arquivo_laboratorial["storage_reference"]

    caminho = (BASE_DIR / referencia).resolve()

    assert caminho.is_relative_to(STORAGE_DIR.resolve())
    assert caminho.is_file()

    # 2. Preservar o conteúdo original.
    conteudo_original = caminho.read_bytes()

    hash_original = hashlib.sha256(
        conteudo_original
    ).digest()

    # 3. Confirmar que o arquivo começa íntegro.
    assert file_registry.functions.validateFile(
        file_id_bytes,
        hash_original,
    ).call() is True

    total_antes = (
        access_audit.functions
        .getTotalAccessRecords()
        .call()
    )
    bloco_antes = blockchain.eth.block_number
    try:
        # 4. Adulterar temporariamente o arquivo.
        conteudo_adulterado = (
            conteudo_original
            + b"\nALTERACAO_TEMPORARIA_TESTE_T09"
        )

        caminho.write_bytes(conteudo_adulterado)

        assert caminho.read_bytes() != conteudo_original

        # 5. Confirmar que a integridade foi comprometida.
        hash_adulterado = hashlib.sha256(
            conteudo_adulterado
        ).digest()

        assert file_registry.functions.validateFile(
            file_id_bytes,
            hash_adulterado,
        ).call() is False

        # 6. Tentar recuperar o arquivo com consentimento válido.
        with pytest.raises(
            ValueError,
            match="Integridade comprometida",
        ):
            consultar_arquivo_autorizado(
                file_id=file_id,
                consent_id=consent_id,
                endereco_profissional=instituicao,
            )

        # 7. Confirmar que uma auditoria foi registrada.
        total_depois = (
            access_audit.functions
            .getTotalAccessRecords()
            .call()
        )

        assert total_depois == total_antes + 1

        # 8. Consultar a auditoria diretamente na blockchain.
        registro = (
            access_audit.functions
            .getAccessRecord(total_depois)
            .call()
        )

        assert Web3.to_checksum_address(
            registro[0]
        ) == paciente

        assert Web3.to_checksum_address(
            registro[1]
        ) == instituicao

        assert registro[2] == file_id_bytes
        assert registro[3] == consent_id

        # Acesso autorizado, recuperação malsucedida.
        assert registro[4] is True
        assert registro[5] is False

        assert registro[6] > 0

    finally:
        # 9. Restaurar o arquivo mesmo se o teste falhar.
        caminho.write_bytes(conteudo_original)

    # 10. Confirmar a restauração da integridade.
    assert caminho.read_bytes() == conteudo_original

    assert file_registry.functions.validateFile(
        file_id_bytes,
        hash_original,
    ).call() is True
    
    # ======================================
    # 11. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Transação de registro do arquivo.
    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    # Transação de concessão do consentimento.
    registrar_metricas(
        "consent",
        consentimento_integral,
    )

    # Transação de auditoria da falha de integridade.
    evento = evidencia_auditoria(
        audit_id=total_depois,
        bloco_inicial=bloco_antes,
    )

    # Confirmar os dados emitidos pelo evento.
    assert Web3.to_checksum_address(
        evento["patient"]
    ) == paciente

    assert Web3.to_checksum_address(
        evento["requester"]
    ) == instituicao

    assert evento["fileId"] == file_id_bytes
    assert evento["consentId"] == consent_id

    # Autorizado, mas não recuperado.
    assert evento["authorized"] is True
    assert evento["retrieved"] is False
