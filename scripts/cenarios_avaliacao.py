
"""
Classificação dos cenários de avaliação do protótipo.

As informações aqui definidas complementam os resultados
produzidos pelo pytest.

Não representam, por si só, resultados de execução.
"""

CENARIOS = {
    "INFRA": {
        "cenario": "Disponibilidade dos contratos",
        "grupo": "infraestrutura",
        "operacao_avaliada": "verificacao_contratos",
        "modalidade_consentimento": None,
        "resultado_esperado": "contratos_disponiveis",
    },

    "T01": {
        "cenario": "Destinatário diferente do autorizado",
        "grupo": "consentimento",
        "operacao_avaliada": "validacao_destinatario",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "acesso_negado",
    },

    "T02": {
        "cenario": "Consentimento expirado",
        "grupo": "consentimento",
        "operacao_avaliada": "validacao_expiracao",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "acesso_negado",
        "estado_temporario_revertido": True,
    },

    "T03": {
        "cenario": "Revogação solicitada por outro paciente",
        "grupo": "consentimento",
        "operacao_avaliada": "validacao_titularidade",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "revogacao_negada",
    },

    "T04A": {
        "cenario": "Profissional sem papel de paciente",
        "grupo": "identidade",
        "operacao_avaliada": "validacao_papel_paciente",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "concessao_negada",
    },

    "T04B": {
        "cenario": "Pessoa com papéis de paciente e profissional",
        "grupo": "identidade",
        "operacao_avaliada": "validacao_multiplos_papeis",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "concessao_autorizada",
    },

    "T05": {
        "cenario": "Revogação duplicada",
        "grupo": "consentimento",
        "operacao_avaliada": "revogacao_consentimento",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "segunda_revogacao_negada",
    },

    "T06": {
        "cenario": "Solicitação com escopo de categoria diferente",
        "grupo": "controle_acesso",
        "operacao_avaliada": "validacao_escopo",
        "modalidade_consentimento": "CATEGORIA",
        "resultado_esperado": "acesso_negado",
    },

    "T07": {
        "cenario": "Acesso autorizado com auditoria",
        "grupo": "auditoria",
        "operacao_avaliada": "recuperacao_autorizada",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "acesso_autorizado",
        "auditoria_esperada": {
            "authorized": True,
            "retrieved": True,
        },
    },

    "T08": {
        "cenario": "Acesso negado com auditoria",
        "grupo": "auditoria",
        "operacao_avaliada": "recuperacao_negada",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "acesso_negado",
        "auditoria_esperada": {
            "authorized": False,
            "retrieved": False,
        },
    },

    "T09": {
        "cenario": "Arquivo adulterado com auditoria",
        "grupo": "integridade",
        "operacao_avaliada": "validacao_integridade",
        "modalidade_consentimento": "HISTORICO_COMPLETO",
        "resultado_esperado": "integridade_comprometida",
        "auditoria_esperada": {
            "authorized": True,
            "retrieved": False,
        },
    },

    "T10": {
        "cenario": "Categoria autorizada",
        "grupo": "controle_acesso",
        "operacao_avaliada": "recuperacao_por_categoria",
        "modalidade_consentimento": "CATEGORIA",
        "resultado_esperado": "acesso_autorizado",
        "auditoria_esperada": {
            "authorized": True,
            "retrieved": True,
        },
    },

    "T11": {
        "cenario": "Categoria não autorizada",
        "grupo": "controle_acesso",
        "operacao_avaliada": "validacao_categoria",
        "modalidade_consentimento": "CATEGORIA",
        "resultado_esperado": "acesso_negado",
        "auditoria_esperada": {
            "authorized": False,
            "retrieved": False,
        },
    },

    "T12": {
        "cenario": "Arquivo específico autorizado",
        "grupo": "controle_acesso",
        "operacao_avaliada": "recuperacao_arquivo_especifico",
        "modalidade_consentimento": "ARQUIVOS_ESPECIFICOS",
        "quantidade_arquivos_autorizados": 1,
        "resultado_esperado": "acesso_autorizado",
        "auditoria_esperada": {
            "authorized": True,
            "retrieved": True,
        },
    },

    "T13": {
        "cenario": "Arquivo específico não autorizado",
        "grupo": "controle_acesso",
        "operacao_avaliada": "validacao_arquivo_especifico",
        "modalidade_consentimento": "ARQUIVOS_ESPECIFICOS",
        "quantidade_arquivos_autorizados": 1,
        "resultado_esperado": "acesso_negado",
        "auditoria_esperada": {
            "authorized": False,
            "retrieved": False,
        },
    },
}


def obter_cenario(test_id):
    """
    Recupera a configuração de um cenário de avaliação.

    Lança ValueError caso o identificador seja desconhecido,
    evitando classificações silenciosamente incorretas.
    """
    if test_id not in CENARIOS:
        raise ValueError(
            f"Cenário de avaliação desconhecido: {test_id}"
        )

    return CENARIOS[test_id]

