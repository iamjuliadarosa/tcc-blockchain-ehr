
import pytest

from backend.services.consent_service import autorizar_acesso
from backend.services.blockchain_service import consent_manager
from backend.services.consent_service import (
    autorizar_acesso,
    conceder_consentimento,
    revogar_consentimento,
)


# ==========================================
# T01 - DESTINATÁRIO DIFERENTE
# ==========================================
def test_T01_destinatario_diferente(
    consentimento_integral,
    arquivo_laboratorial,
    outra_instituicao,
    registrar_metricas,
):
    """
    Verifica se uma instituição diferente da
    destinatária do consentimento tem o acesso negado.
    """

    consent_id = consentimento_integral["consent_id"]
    file_id = arquivo_laboratorial["file_id"]

    with pytest.raises(
        PermissionError,
        match="outro destinatário",
    ):
        autorizar_acesso(
            consent_id=consent_id,
            recipient_address=outra_instituicao,
            file_id=file_id,
        )

    # ======================================
    # EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Transação de registro do documento.
    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    # Transação de concessão do consentimento.
    registrar_metricas(
        "consent",
        consentimento_integral,
    )


# ==========================================
# T02 - CONSENTIMENTO EXPIRADO
# ==========================================

def test_T02_consentimento_expirado(
    blockchain,
    paciente_teste,
    instituicao_autorizada,
    arquivo_laboratorial,
    registrar_metricas,
):
    # Preserva o estado da blockchain após a preparação.
    snapshot = blockchain.provider.make_request(
        "evm_snapshot", []
    )
    assert "result" in snapshot, snapshot
    snapshot_id = snapshot["result"]

    try:
        # 1. Criar consentimento com validade de 120 segundos.
        timestamp = blockchain.eth.get_block(
            "latest"
        )["timestamp"]

        expiracao = timestamp + 120

        resultado = conceder_consentimento(
            patient_address=paciente_teste,
            recipient_address=instituicao_autorizada,
            consent_type="HISTORICO_COMPLETO",
            expiration=expiracao,
        )

        consent_id = resultado["consent_id"]

        # 2. Confirmar que o consentimento começa válido.
        status = consent_manager.functions.getConsentStatus(
            consent_id
        ).call()

        assert status[6] is True   # Ativo
        assert status[7] is True   # Válido

        # 3. Avançar o relógio da blockchain.
        timestamp_atual = blockchain.eth.get_block(
            "latest"
        )["timestamp"]

        segundos = max(1, expiracao - timestamp_atual + 2)

        resposta = blockchain.provider.make_request(
            "evm_increaseTime", [segundos]
        )
        assert "error" not in resposta, resposta

        resposta = blockchain.provider.make_request(
            "evm_mine", []
        )
        assert "error" not in resposta, resposta

        # 4. Confirmar que o tempo avançou além da validade.
        novo_timestamp = blockchain.eth.get_block(
            "latest"
        )["timestamp"]

        assert novo_timestamp > expiracao

        # 5. Verificar o estado do consentimento expirado.
        status = consent_manager.functions.getConsentStatus(
            consent_id
        ).call()

        assert status[6] is True    # Continua ativo
        assert status[7] is False   # Mas não é mais válido

        # 6. Verificar a rejeição da tentativa de acesso.
        with pytest.raises(
            PermissionError,
            match="inativo ou expirado",
        ):
            autorizar_acesso(
                consent_id=consent_id,
                recipient_address=instituicao_autorizada,
                file_id=arquivo_laboratorial["file_id"],
            )

        # 7. Registrar métricas antes de restaurar o snapshot.
        registrar_metricas(
            "file",
            arquivo_laboratorial,
        )

        registrar_metricas(
            "consent",
            resultado,
        )

        # Registrar que a concessão será revertida.
        # O resultado permanece no XML como evidência
        # experimental, mas não no estado final do Ganache.

    finally:
        # Restaura o estado anterior ao consentimento de teste.
        resposta = blockchain.provider.make_request(
            "evm_revert", [snapshot_id]
        )
        assert resposta.get("result") is True, resposta

# ==========================================
# T03 - OUTRO PACIENTE TENTA REVOGAR
# ==========================================

def test_T03_outro_paciente_revoga(
    blockchain,
    contratos,
    consentimento_integral,
    outro_paciente,
    registrar_metricas,
):
    """
    Verifica se um paciente não consegue
    revogar consentimento pertencente a outro.
    """

    consent_manager = contratos["ConsentManager"]

    consent_id = consentimento_integral["consent_id"]

    # 1. Consultar o estado original.
    estado_antes = (
        consent_manager.functions
        .getConsentStatus(consent_id)
        .call()
    )

    assert estado_antes[0] != outro_paciente
    assert estado_antes[6] is True
    assert estado_antes[7] is True

    bloco_antes = blockchain.eth.block_number

    # 2. Tentar revogar como outro paciente.
    with pytest.raises(
        ValueError,
        match="não pertence ao paciente informado",
    ):
        revogar_consentimento(
            consent_id=consent_id,
            patient_address=outro_paciente,
        )

    # 3. Consultar o estado após a tentativa.
    estado_depois = (
        consent_manager.functions
        .getConsentStatus(consent_id)
        .call()
    )

    # 4. Confirmar que nada foi alterado.
    assert estado_depois == estado_antes

    # 5. Confirmar que nenhuma transação foi minerada.
    bloco_depois = blockchain.eth.block_number

    assert bloco_depois == bloco_antes

    # ======================================
    # 6. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Registrar a transação de concessão original.
    registrar_metricas(
        "consent",
        consentimento_integral,
    )


# ==========================================
# T04-A - PROFISSIONAL SEM PAPEL DE PACIENTE
# ==========================================

def test_T04A_profissional_sem_papel_paciente(
    blockchain,
    contratos,
    profissional_exclusivo,
    instituicao_autorizada,
    record_property,
):
    identity_registry = contratos["IdentityRegistry"]

    identidade = identity_registry.functions.getIdentity(
        profissional_exclusivo
    ).call()

    roles_code = identidade[2]

    # Possui papel Professional, mas não Patient.
    assert (roles_code & 2) != 0
    assert (roles_code & 1) == 0

    timestamp = blockchain.eth.get_block(
        "latest"
    )["timestamp"]

    bloco_antes = blockchain.eth.block_number

    # O backend deve rejeitar a concessão.
    with pytest.raises(ValueError):
        conceder_consentimento(
            patient_address=profissional_exclusivo,
            recipient_address=instituicao_autorizada,
            consent_type="HISTORICO_COMPLETO",
            expiration=timestamp + 3600,
        )

    # A rejeição deve ocorrer sem minerar transação.
    assert blockchain.eth.block_number == bloco_antes

    # ======================================
    # EVIDÊNCIAS DO T04A
    # ======================================

    record_property("operation", "grant_consent")
    record_property("operation_result", "rejected")
    record_property("transaction_created", False)
    record_property("rejection_reason", "missing_patient_role")



# ==========================================
# T04-B - PESSOA COM DOIS PAPÉIS
# ==========================================

def test_T04B_profissional_tambem_paciente(
    blockchain,
    contratos,
    pessoa_duplo_papel,
    instituicao_autorizada,
    registrar_metricas,
):
    identity_registry = contratos["IdentityRegistry"]
    consent_manager = contratos["ConsentManager"]

    identidade = identity_registry.functions.getIdentity(
        pessoa_duplo_papel
    ).call()

    roles_code = identidade[2]

    # Possui os papéis Patient e Professional.
    assert (roles_code & 1) != 0
    assert (roles_code & 2) != 0

    timestamp = blockchain.eth.get_block(
        "latest"
    )["timestamp"]

    # Concede consentimento em nome próprio.
    resultado = conceder_consentimento(
        patient_address=pessoa_duplo_papel,
        recipient_address=instituicao_autorizada,
        consent_type="HISTORICO_COMPLETO",
        expiration=timestamp + 3600,
    )

    consent_id = resultado["consent_id"]

    # Consulta o consentimento na blockchain.
    status = consent_manager.functions.getConsentStatus(
        consent_id
    ).call()

    assert status[0] == pessoa_duplo_papel
    assert status[1] == instituicao_autorizada
    assert status[6] is True
    assert status[7] is True

    # ======================================
    # EVIDÊNCIAS E MÉTRICAS DO T04B
    # ======================================

    registrar_metricas(
        "consent",
        resultado,
    )



# ==========================================
# T05 - REVOGAÇÃO DUPLICADA
# ==========================================

def test_T05_revogacao_duplicada(
    blockchain,
    contratos,
    consentimento_integral,
    registrar_metricas,
):
    """
    Verifica se um consentimento já revogado
    não pode ser revogado novamente.
    """

    consent_manager = contratos["ConsentManager"]

    consent_id = consentimento_integral["consent_id"]
    paciente = consentimento_integral["patient"]

    # 1. Confirmar estado inicial.
    estado_inicial = (
        consent_manager.functions
        .getConsentStatus(consent_id)
        .call()
    )

    assert estado_inicial[6] is True
    assert estado_inicial[7] is True

    # 2. Realizar a primeira revogação.
    resultado = revogar_consentimento(
        consent_id=consent_id,
        patient_address=paciente,
    )

    assert resultado["revoked"] is True
    assert resultado["consent_id"] == consent_id

    # 3. Confirmar que o consentimento foi revogado.
    estado_revogado = (
        consent_manager.functions
        .getConsentStatus(consent_id)
        .call()
    )

    assert estado_revogado[6] is False
    assert estado_revogado[7] is False

    bloco_antes = blockchain.eth.block_number

    # 4. Tentar revogar novamente.
    with pytest.raises(
        ValueError,
        match="já está inativo",
    ):
        revogar_consentimento(
            consent_id=consent_id,
            patient_address=paciente,
        )

    # 5. Confirmar que o estado permanece inalterado.
    estado_final = (
        consent_manager.functions
        .getConsentStatus(consent_id)
        .call()
    )

    assert estado_final == estado_revogado

    # 6. Confirmar ausência de novo bloco na segunda tentativa.
    assert blockchain.eth.block_number == bloco_antes

    # ======================================
    # 7. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Transação de concessão original.
    registrar_metricas(
        "consent",
        consentimento_integral,
    )

    # Transação da primeira revogação.
    registrar_metricas(
        "revoke",
        resultado,
    )



# ==========================================
# T06 - ACESSO COM ESCOPO DIFERENTE
# ==========================================

def test_T06_escopo_diferente(
     blockchain,
    contratos,
    paciente_teste,
    instituicao_autorizada,
    arquivo_laboratorial,
    registrar_metricas,
):
    """
    Verifica se um consentimento de categoria
    EXAMES_IMAGEM não autoriza acessar um
    documento de RESULTADOS_LABORATORIAIS.
    """

    consent_manager = contratos["ConsentManager"]

    # 1. Confirmar a categoria do arquivo.
    assert (
        arquivo_laboratorial["category"]
        == "RESULTADOS_LABORATORIAIS"
    )

    # 2. Obter o timestamp da blockchain.
    timestamp = blockchain.eth.get_block(
        "latest"
    )["timestamp"]

    # 3. Criar consentimento para outra categoria.
    resultado = conceder_consentimento(
        patient_address=paciente_teste,
        recipient_address=instituicao_autorizada,
        consent_type="CATEGORIA",
        category="EXAMES_IMAGEM",
        expiration=timestamp + 3600,
    )

    consent_id = resultado["consent_id"]

    # 4. Confirmar que o consentimento é válido.
    status = (
        consent_manager.functions
        .getConsentStatus(consent_id)
        .call()
    )

    assert status[2] == 1     # CategoryAccess
    assert status[6] is True  # Ativo
    assert status[7] is True  # Válido

    # 5. Solicitar acesso ao arquivo laboratorial.
    autorizacao = autorizar_acesso(
        consent_id=consent_id,
        recipient_address=instituicao_autorizada,
        file_id=arquivo_laboratorial["file_id"],
    )

    # 6. Verificar que o escopo não permite acesso.
    assert autorizacao["authorized"] is False

    # ======================================
    # 7. EVIDÊNCIAS E MÉTRICAS BLOCKCHAIN
    # ======================================

    # Transação de registro do documento laboratorial.
    registrar_metricas(
        "file",
        arquivo_laboratorial,
    )

    # Transação de concessão do consentimento por categoria.
    registrar_metricas(
        "consent",
        resultado,
    )

