import json
import os
from pathlib import Path

from web3 import Web3


BASE_DIR = Path(__file__).resolve().parents[1]

GANACHE_URL = os.getenv(
    "GANACHE_URL",
    "http://localhost:8545"
)

w3 = Web3(Web3.HTTPProvider(GANACHE_URL))

if not w3.is_connected():
    raise RuntimeError("Não foi possível conectar ao Ganache.")


def executar_deploy():

    addresses_path = BASE_DIR / "deployments" / "addresses.json"
    artifact_path = BASE_DIR / "artifacts" / "FileRegistry.json"

    with addresses_path.open("r") as arquivo:
        addresses = json.load(arquivo)

    with artifact_path.open("r") as arquivo:
        artifact = json.load(arquivo)

    identity_address = Web3.to_checksum_address(
        addresses["IdentityRegistry"]
    )

    if len(w3.eth.get_code(identity_address)) == 0:
        raise RuntimeError(
            "IdentityRegistry não encontrado na blockchain."
        )

    conta_deploy = w3.eth.accounts[0]

    contrato = w3.eth.contract(
        abi=artifact["abi"],
        bytecode=artifact["bytecode"],
    )

    print("IdentityRegistry:", identity_address)
    print("FileRegistry anterior:", addresses["FileRegistry"])

    tx_hash = contrato.constructor(
        identity_address
    ).transact({
        "from": conta_deploy
    })

    recibo = w3.eth.wait_for_transaction_receipt(tx_hash)

    if recibo.status != 1:
        raise RuntimeError("Falha no deploy do FileRegistry.")

    novo_endereco = recibo.contractAddress

    if not novo_endereco:
        raise RuntimeError(
            "Deploy concluído sem endereço de contrato."
        )

    if len(w3.eth.get_code(novo_endereco)) == 0:
        raise RuntimeError(
            "O novo contrato não possui bytecode."
        )

    novo_contrato = w3.eth.contract(
        address=novo_endereco,
        abi=artifact["abi"],
    )

    endereco_vinculado = (
        novo_contrato.functions.identityRegistry().call()
    )

    if endereco_vinculado != identity_address:
        raise RuntimeError(
            "O FileRegistry não está vinculado ao IdentityRegistry esperado."
        )

    # Atualizar somente o endereço do FileRegistry.
    addresses["FileRegistry"] = novo_endereco

    with addresses_path.open("w") as arquivo:
        json.dump(addresses, arquivo, indent=4)

    print("\nDeploy realizado com sucesso!")
    print("Novo FileRegistry:", novo_endereco)
    print("IdentityRegistry vinculado:", endereco_vinculado)
    print("Bloco:", recibo.blockNumber)
    print("Gas utilizado:", recibo.gasUsed)
    print("Transação:", w3.to_hex(tx_hash))


if __name__ == "__main__":
    executar_deploy()