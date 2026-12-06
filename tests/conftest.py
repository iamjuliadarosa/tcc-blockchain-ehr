
import pytest
import os
from uuid import uuid4

from backend.services.identity_service import cadastrar_identidade
from backend.services.file_service import registrar_arquivo
from backend.services.consent_service import conceder_consentimento

from backend.services.blockchain_service import (
    w3,
    consent_manager,
    identity_registry,
    file_registry,
    access_audit,
)


@pytest.fixture(scope="session")
def blockchain():
    """Disponibiliza a conexão Web3 aos testes."""

    if not w3.is_connected():
        pytest.fail("Não foi possível conectar ao Ganache.")

    return w3


@pytest.fixture(scope="session")
def contratos(blockchain):
    """Disponibiliza os contratos implantados na rede."""

    instancias = {
        "ConsentManager": consent_manager,
        "IdentityRegistry": identity_registry,
        "FileRegistry": file_registry,
        "AccessAudit": access_audit,
    }

    for nome, contrato in instancias.items():
        codigo = blockchain.eth.get_code(contrato.address)

        if not codigo:
            pytest.fail(
                f"{nome} não possui código no endereço configurado."
            )

    return instancias


# ==========================================
# CONTROLE DO AMBIENTE DE TESTES
# ==========================================

@pytest.fixture
def permitir_escrita():
    if os.getenv("EHR_PYTEST_WRITE") != "1":
        pytest.skip(
            "Testes com transações exigem ambiente "
            "Ganache isolado e liberação explícita."
        )


# ==========================================
# IDENTIDADES DE TESTE
# ==========================================

@pytest.fixture
def paciente_teste(permitir_escrita):
    resultado = cadastrar_identidade(
        entity_type="person",
        identifier=f"TESTE-PACIENTE-{uuid4().hex}",
        roles=["patient"],
    )

    return resultado["account"]


@pytest.fixture
def instituicao_autorizada(permitir_escrita):
    resultado = cadastrar_identidade(
        entity_type="institution",
        identifier=f"TESTE-INSTITUICAO-A-{uuid4().hex}",
        roles=[],
    )

    return resultado["account"]


@pytest.fixture
def outra_instituicao(permitir_escrita):
    resultado = cadastrar_identidade(
        entity_type="institution",
        identifier=f"TESTE-INSTITUICAO-B-{uuid4().hex}",
        roles=[],
    )

    return resultado["account"]


# ==========================================
# DOCUMENTO DE TESTE
# ==========================================

@pytest.fixture
def arquivo_laboratorial(
    paciente_teste,
    instituicao_autorizada,
):
    return registrar_arquivo(
        endereco_paciente=paciente_teste,
        endereco_responsavel=instituicao_autorizada,
        nome_arquivo=f"laboratorio-{uuid4().hex}.txt",
        conteudo=b"Resultado laboratorial ficticio de teste.",
        categoria="RESULTADOS_LABORATORIAIS",
    )

# ==========================================
# CONSENTIMENTO DE TESTE
# ==========================================

@pytest.fixture
def consentimento_integral(
    blockchain,
    paciente_teste,
    instituicao_autorizada,
    arquivo_laboratorial,
):
    timestamp = blockchain.eth.get_block("latest")["timestamp"]

    return conceder_consentimento(
        patient_address=paciente_teste,
        recipient_address=instituicao_autorizada,
        consent_type="HISTORICO_COMPLETO",
        expiration=timestamp + 3600,
    )


@pytest.fixture
def outro_paciente(permitir_escrita):
    """
    Cria outro paciente, independente do
    proprietário do consentimento.
    """

    resultado = cadastrar_identidade(
        entity_type="person",
        identifier=f"TESTE-OUTRO-PACIENTE-{uuid4().hex}",
        roles=["patient"],
    )

    return resultado["account"]


# ==========================================
# IDENTIDADES PARA O T04
# ==========================================

@pytest.fixture
def profissional_exclusivo(permitir_escrita):
    resultado = cadastrar_identidade(
        entity_type="person",
        identifier=f"TESTE-PROFISSIONAL-{uuid4().hex}",
        roles=["professional"],
    )

    return resultado["account"]


@pytest.fixture
def pessoa_duplo_papel(permitir_escrita):
    resultado = cadastrar_identidade(
        entity_type="person",
        identifier=f"TESTE-DUPLO-PAPEL-{uuid4().hex}",
        roles=["patient", "professional"],
    )

    return resultado["account"]


# ==========================================
# SERVIÇO DE AUDITORIA
# ==========================================

@pytest.fixture
def auditoria_habilitada(
    permitir_escrita,
    blockchain,
    contratos,
):
    """
    Garante que a conta de serviço utilizada
    pelo backend está autorizada no AccessAudit.
    """

    access_audit = contratos["AccessAudit"]

    conta_servico = blockchain.eth.accounts[0]

    administrador = (
        access_audit.functions.administrator().call()
    )

    # O ambiente pytest utiliza a conta administradora
    # do Ganache para configurar o serviço de auditoria.
    assert conta_servico == administrador

    autorizado = (
        access_audit.functions
        .authorizedServices(conta_servico)
        .call()
    )

    if not autorizado:
        tx_hash = (
            access_audit.functions
            .setAuthorizedService(conta_servico, True)
            .transact({"from": administrador})
        )

        recibo = blockchain.eth.wait_for_transaction_receipt(
            tx_hash
        )

        assert recibo.status == 1

    # Confirma a autorização na blockchain.
    assert (
        access_audit.functions
        .authorizedServices(conta_servico)
        .call()
    ) is True

    return conta_servico


# ==========================================
# SEGUNDO DOCUMENTO LABORATORIAL
# ==========================================

@pytest.fixture
def outro_arquivo_laboratorial(
    paciente_teste,
    instituicao_autorizada,
):
    """
    Cria um segundo documento laboratorial,
    pertencente ao mesmo paciente.
    """

    return registrar_arquivo(
        endereco_paciente=paciente_teste,
        endereco_responsavel=instituicao_autorizada,
        nome_arquivo=f"laboratorio-extra-{uuid4().hex}.txt",
        conteudo=(
            b"Segundo resultado laboratorial "
            b"ficticio para teste de escopo."
        ),
        categoria="RESULTADOS_LABORATORIAIS",
    )
    
# ==========================================
# COLETA DE MÉTRICAS BLOCKCHAIN
# ==========================================

@pytest.fixture
def registrar_metricas(record_property):
    """
    Registra métricas de transações no relatório
    JUnit XML do pytest.

    Operações suportadas:
    - file
    - consent
    - audit
    """

    campos = {
        "file": {
            "transaction_hash": "transaction_hash",
            "block_number": "block_number",
            "gas_used": "gas_used",
        },
        "consent": {
            "transaction_hash": "transaction_hash",
            "block_number": "block_number",
            "gas_used": "gas_used",
        },
        "revoke": {
            "transaction_hash": "transaction_hash",
            "block_number": "block_number",
            "gas_used": "gas_used",
        },
        "audit": {
            "audit_transaction_hash": "transaction_hash",
            "audit_block_number": "block_number",
            "audit_gas_used": "gas_used",
            "audit_id": "id",
        },
    }

    def registrar(operacao, resultado):
        if operacao not in campos:
            raise ValueError(
                f"Operação de métricas desconhecida: {operacao}"
            )

        for campo_origem, campo_destino in campos[operacao].items():
            valor = resultado.get(campo_origem)

            if valor is None:
                continue

            # Padronizar hashes com prefixo 0x.
            if campo_destino == "transaction_hash":
                if isinstance(valor, bytes):
                    valor = "0x" + valor.hex()
                else:
                    valor = str(valor)

                    if not valor.startswith("0x"):
                        valor = "0x" + valor

            nome_propriedade = (
                f"{operacao}_{campo_destino}"
            )

            # Manter audit_id como identificador próprio.
            if operacao == "audit" and campo_destino == "id":
                nome_propriedade = "audit_id"

            record_property(nome_propriedade, valor)

    return registrar


# ==========================================
# IDENTIFICAÇÃO AUTOMÁTICA DOS TESTES
# ==========================================

@pytest.fixture(autouse=True)
def identificar_cenario(request, record_property):
    """
    Identifica automaticamente o cenário
    para vincular o resultado à matriz de avaliação.
    """

    import re

    nome_teste = request.node.name

    identificador = re.match(
        r"test_(T\d{2}[A-Z]?)_",
        nome_teste,
    )

    if identificador:
        test_id = identificador.group(1)
    elif nome_teste == "test_contratos_disponiveis":
        test_id = "INFRA"
    else:
        return

    record_property("test_id", test_id)


# ==========================================
# EVIDÊNCIAS DE AUDITORIA POR EVENTO
# ==========================================

@pytest.fixture
def evidencia_auditoria(
    blockchain,
    contratos,
    registrar_metricas,
):
    """
    Localiza o evento AccessRegistered correspondente
    a uma auditoria e registra suas métricas no XML.
    """

    access_audit = contratos["AccessAudit"]

    def coletar(audit_id, bloco_inicial):
        # 1. Localizar o evento da auditoria.
        eventos = (
            access_audit.events.AccessRegistered()
            .get_logs(
                from_block=bloco_inicial + 1,
                to_block=blockchain.eth.block_number,
                argument_filters={
                    "accessId": audit_id,
                },
            )
        )

        assert len(eventos) == 1, (
            f"Esperado um evento para a auditoria "
            f"{audit_id}; encontrados: {len(eventos)}"
        )

        evento = eventos[0]
        dados_evento = evento["args"]

        assert dados_evento["accessId"] == audit_id

        # 2. Recuperar o recibo da transação.
        recibo = blockchain.eth.get_transaction_receipt(
            evento["transactionHash"]
        )

        assert recibo["status"] == 1

        # 3. Preparar as métricas.
        metricas = {
            "audit_id": audit_id,
            "audit_transaction_hash": blockchain.to_hex(
                evento["transactionHash"]
            ),
            "audit_block_number": recibo["blockNumber"],
            "audit_gas_used": recibo["gasUsed"],
        }

        # 4. Registrar no XML do pytest.
        registrar_metricas("audit", metricas)

        return dados_evento

    return coletar
