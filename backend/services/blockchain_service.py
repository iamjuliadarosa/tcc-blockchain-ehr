
import json
import os

from pathlib import Path
from web3 import Web3


# Diretório raiz do projeto
BASE_DIR = Path(__file__).resolve().parents[2]


# Endereço do Ganache
GANACHE_URL = os.getenv(
    "GANACHE_URL",
    "http://localhost:8545"
)


# Inicializa conexão Web3
w3 = Web3(Web3.HTTPProvider(GANACHE_URL))


def verificar_conexao():
    """
    Verifica se o Ganache está acessível.
    """

    if not w3.is_connected():
        raise ConnectionError(
            f"Não foi possível conectar ao Ganache: {GANACHE_URL}"
        )

    return True


def carregar_contrato(nome_contrato):
    """
    Carrega ABI e endereço de um contrato implantado.
    """

    verificar_conexao()

    # Caminhos dos arquivos
    artifact_path = (
        BASE_DIR / "artifacts" / f"{nome_contrato}.json"
    )

    addresses_path = (
        BASE_DIR / "deployments" / "addresses.json"
    )

    # Verifica existência dos arquivos
    if not artifact_path.exists():
        raise FileNotFoundError(
            f"Artefato não encontrado: {artifact_path}"
        )

    if not addresses_path.exists():
        raise FileNotFoundError(
            f"Arquivo de endereços não encontrado: {addresses_path}"
        )

    # Carrega ABI
    with open(artifact_path, "r") as file:
        artifact = json.load(file)

    abi = artifact["abi"]

    # Carrega endereço
    with open(addresses_path, "r") as file:
        addresses = json.load(file)

    if nome_contrato not in addresses:
        raise KeyError(
            f"Endereço do contrato {nome_contrato} não encontrado."
        )

    address = Web3.to_checksum_address(
        addresses[nome_contrato]
    )

    # Cria instância do contrato
    contract = w3.eth.contract(
        address=address,
        abi=abi
    )

    return contract


# Instância do ConsentManager
consent_manager = carregar_contrato("ConsentManager")
identity_registry = carregar_contrato("IdentityRegistry")
file_registry = carregar_contrato("FileRegistry")
access_audit = carregar_contrato("AccessAudit")