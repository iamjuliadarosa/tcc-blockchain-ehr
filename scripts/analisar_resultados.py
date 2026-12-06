
"""
Análise descritiva das transações blockchain
registradas na avaliação experimental do TCC.
"""

import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, stdev


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"

ENTRADA = RESULTS_DIR / "transacoes_consolidadas.csv"
SAIDA = RESULTS_DIR / "estatisticas_operacoes.csv"


def carregar_transacoes():
    with ENTRADA.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        leitor = csv.DictReader(
            arquivo,
            delimiter=";",
        )

        transacoes = list(leitor)

    for tx in transacoes:
        tx["gas_used"] = int(tx["gas_used"])
        tx["block_number"] = int(tx["block_number"])

    # Verificar unicidade global.
    hashes = [
        tx["transaction_hash"].lower()
        for tx in transacoes
    ]

    if len(hashes) != len(set(hashes)):
        raise ValueError(
            "Existem hashes de transação duplicados."
        )

    return transacoes


def classificar_transacao(tx):
    operacao = tx["operacao"]

    if operacao == "consent":
        return (
            "Concessão",
            tx["modalidade_consentimento"],
        )

    if operacao == "audit":
        cenarios = {
            "T07": "Autorizado / recuperado",
            "T08": "Negado / não recuperado",
            "T09": "Autorizado / não recuperado",
            "T10": "Autorizado / recuperado",
            "T11": "Negado / não recuperado",
            "T12": "Autorizado / recuperado",
            "T13": "Negado / não recuperado",
        }

        return (
            "Auditoria",
            cenarios[tx["test_id"]],
        )

    if operacao == "file":
        return ("Registro de arquivo", "Geral")

    if operacao == "revoke":
        return ("Revogação", "Geral")

    raise ValueError(
        f"Operação desconhecida: {operacao}"
    )


def calcular_estatisticas(transacoes):
    grupos = defaultdict(list)

    for tx in transacoes:
        chave = classificar_transacao(tx)
        grupos[chave].append(tx["gas_used"])

    resultados = []

    for (operacao, modalidade), valores in sorted(
        grupos.items()
    ):
        n = len(valores)

        resultados.append({
            "operacao": operacao,
            "modalidade": modalidade,
            "observacoes": n,
            "gas_minimo": min(valores),
            "gas_maximo": max(valores),
            "gas_medio": round(mean(valores), 2),
            "gas_mediano": median(valores),
            "desvio_padrao_amostral": (
                round(stdev(valores), 2)
                if n > 1
                else None
            ),
        })

    return resultados


def exportar_estatisticas(resultados):
    campos = [
        "operacao",
        "modalidade",
        "observacoes",
        "gas_minimo",
        "gas_maximo",
        "gas_medio",
        "gas_mediano",
        "desvio_padrao_amostral",
    ]

    with SAIDA.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:
        escritor = csv.DictWriter(
            arquivo,
            fieldnames=campos,
            delimiter=";",
        )

        escritor.writeheader()
        escritor.writerows(resultados)


def main():
    transacoes = carregar_transacoes()
    estatisticas = calcular_estatisticas(transacoes)

    exportar_estatisticas(estatisticas)

    print("=== ANÁLISE EXPERIMENTAL ===")
    print("Transações:", len(transacoes))
    print("Grupos analisados:", len(estatisticas))

    for item in estatisticas:
        print()
        print("Operação:", item["operacao"])
        print("Modalidade:", item["modalidade"])
        print("Observações:", item["observacoes"])
        print("Gas mínimo:", item["gas_minimo"])
        print("Gas máximo:", item["gas_maximo"])
        print("Gas médio:", item["gas_medio"])
        print("Gas mediano:", item["gas_mediano"])
        print(
            "Desvio padrão amostral:",
            item["desvio_padrao_amostral"],
        )

    print()
    print("Arquivo gerado:", SAIDA)


if __name__ == "__main__":
    main()
