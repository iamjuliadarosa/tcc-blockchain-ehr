import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from cenarios_avaliacao import obter_cenario


BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "results"

ARQUIVO_XML = RESULTS_DIR / "pytest_final_metricas.xml"
ARQUIVO_CSV = RESULTS_DIR / "resultados_testes.csv"
ARQUIVO_JSON = RESULTS_DIR / "resultados_testes.json"


def identificar_status(caso):
    if caso.find("failure") is not None:
        return "FALHOU"
    if caso.find("error") is not None:
        return "ERRO"
    if caso.find("skipped") is not None:
        return "IGNORADO"
    return "APROVADO"


def converter_valor(nome, valor):
    if nome.endswith(("gas_used", "block_number")):
        return int(valor)

    if nome == "audit_id":
        return int(valor)

    if nome == "transaction_created":
        return valor.lower() == "true"

    return valor


def extrair_resultados():
    raiz = ET.parse(ARQUIVO_XML).getroot()
    resultados = []

    for caso in raiz.findall(".//testcase"):
        propriedades = {}

        for propriedade in caso.findall("./properties/property"):
            nome = propriedade.get("name")
            valor = propriedade.get("value", "")

            if nome in propriedades:
                raise ValueError(
                    f"Propriedade duplicada: {nome}"
                )

            propriedades[nome] = converter_valor(
                nome, valor
            )

        identificador = propriedades.get("test_id")

        if not identificador:
            raise ValueError(
                f"Teste sem identificador: {caso.get('name')}"
            )

        classificacao = obter_cenario(identificador)
        
        resultados.append({
            "test_id": identificador,
            "nome": caso.get("name"),
            "arquivo": caso.get("classname"),
            "status": identificar_status(caso),
            "duracao_segundos": float(
                caso.get("time", "0")
            ),
            "estado_temporario_revertido": (
                classificacao.get(
                    "estado_temporario_revertido",
                    False,
                )
            ),
            "classificacao": classificacao,
            "metricas": propriedades,
        })

    return resultados


def exportar_json(resultados):
    with ARQUIVO_JSON.open("w", encoding="utf-8") as arquivo:
        json.dump(
            resultados,
            arquivo,
            ensure_ascii=False,
            indent=2,
        )



def exportar_csv(resultados):
    # Identificar todas as métricas existentes.
    # O test_id já faz parte das colunas principais.
    campos_metricas = sorted({
        nome
        for resultado in resultados
        for nome in resultado["metricas"]
        if nome != "test_id"
    })

    campos_base = [
        "test_id",
        "nome",
        "arquivo",
        "status",
        "duracao_segundos",
        "estado_temporario_revertido",
    ]

    campos_classificacao = [
        "cenario",
        "grupo",
        "operacao_avaliada",
        "modalidade_consentimento",
        "resultado_esperado",
        "quantidade_arquivos_autorizados",
        "auditoria_authorized",
        "auditoria_retrieved",
    ]

    colunas = (
        campos_base
        + campos_classificacao
        + campos_metricas
    )

    with ARQUIVO_CSV.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as arquivo:

        escritor = csv.DictWriter(
            arquivo,
            fieldnames=colunas,
            delimiter=";",
        )

        escritor.writeheader()

        for resultado in resultados:
            linha = {
                campo: resultado[campo]
                for campo in campos_base
            }

            classificacao = resultado["classificacao"]

            for campo in campos_classificacao:
                if campo.startswith("auditoria_"):
                    continue

                linha[campo] = classificacao.get(campo)

            auditoria = classificacao.get(
                "auditoria_esperada",
                {}
            )

            linha["auditoria_authorized"] = (
                auditoria.get("authorized")
            )

            linha["auditoria_retrieved"] = (
                auditoria.get("retrieved")
            )

            linha.update({
                chave: valor
                for chave, valor
                in resultado["metricas"].items()
                if chave != "test_id"
            })

            escritor.writerow(linha)


def main():
    if not ARQUIVO_XML.is_file():
        raise FileNotFoundError(ARQUIVO_XML)

    resultados = extrair_resultados()

    exportar_json(resultados)
    exportar_csv(resultados)

    aprovados = sum(
        r["status"] == "APROVADO"
        for r in resultados
    )

    print("=== EXPORTAÇÃO DE RESULTADOS ===")
    print("Testes:", len(resultados))
    print("Aprovados:", aprovados)
    print("CSV:", ARQUIVO_CSV)
    print("JSON:", ARQUIVO_JSON)


if __name__ == "__main__":
    main()
