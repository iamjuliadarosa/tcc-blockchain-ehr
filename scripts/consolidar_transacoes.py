
import csv
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"

ARQUIVO_JSON = RESULTS_DIR / "resultados_testes.json"
ARQUIVO_CSV = RESULTS_DIR / "transacoes_consolidadas.csv"

OPERACOES = ["file", "consent", "revoke", "audit"]


def extrair_transacoes():
    dados = json.loads(
        ARQUIVO_JSON.read_text(encoding="utf-8")
    )

    transacoes = []
    hashes_registrados = set()

    for teste in dados:
        classificacao = teste["classificacao"]
        metricas = teste["metricas"]

        for operacao in OPERACOES:
            prefixo = operacao + "_"

            hash_tx = metricas.get(
                prefixo + "transaction_hash"
            )

            if not hash_tx:
                continue

            hash_tx = str(hash_tx).lower()

            # Impedir duplicação da mesma transação.
            if hash_tx in hashes_registrados:
                raise ValueError(
                    f"Transação duplicada: {hash_tx}"
                )

            hashes_registrados.add(hash_tx)

            transacoes.append({
                "test_id": teste["test_id"],
                "cenario": classificacao["cenario"],
                "grupo": classificacao["grupo"],
                "operacao": operacao,
                "modalidade_consentimento": (
                    classificacao.get(
                        "modalidade_consentimento"
                    )
                    if operacao == "consent"
                    else None
                ),
                "transaction_hash": hash_tx,
                "block_number": metricas.get(
                    prefixo + "block_number"
                ),
                "gas_used": metricas.get(
                    prefixo + "gas_used"
                ),
                "estado_temporario_revertido": (
                    teste.get(
                        "estado_temporario_revertido",
                        False,
                    )
                    and operacao == "consent"
                ),
            })

    return transacoes


def exportar_csv(transacoes):
    campos = [
        "test_id",
        "cenario",
        "grupo",
        "operacao",
        "modalidade_consentimento",
        "transaction_hash",
        "block_number",
        "gas_used",
        "estado_temporario_revertido",
    ]

    with ARQUIVO_CSV.open(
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
        escritor.writerows(transacoes)


def main():
    transacoes = extrair_transacoes()
    exportar_csv(transacoes)

    print("=== CONSOLIDAÇÃO DE TRANSAÇÕES ===")
    print("Transações:", len(transacoes))

    for operacao in OPERACOES:
        quantidade = sum(
            t["operacao"] == operacao
            for t in transacoes
        )
        print(f"{operacao}: {quantidade}")

    print("Arquivo:", ARQUIVO_CSV)


if __name__ == "__main__":
    main()
