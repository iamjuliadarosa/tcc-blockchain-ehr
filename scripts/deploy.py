import json
import os

from web3 import Web3

GANACHE_URL = os.getenv(
    "GANACHE_URL",
    "http://localhost:8545"
)

w3 = Web3(Web3.HTTPProvider(GANACHE_URL))

if not w3.is_connected():
    raise Exception("Nao foi possivel conectar ao Ganache.")

print("Conectado ao Ganache!")

accounts = w3.eth.accounts

if not accounts:
    raise Exception("Nenhuma conta encontrada no Ganache.")

deployer = accounts[0]

print("Conta utilizada:", deployer)


def deploy_contract(contract_name, *constructor_args):

    artifact_path = f"artifacts/{contract_name}.json"

    with open(artifact_path, "r") as file:
        artifact = json.load(file)

    contract = w3.eth.contract(
        abi=artifact["abi"],
        bytecode=artifact["bytecode"]
    )

    transaction_hash = contract.constructor(
        *constructor_args
    ).transact({
        "from": deployer
    })

    receipt = w3.eth.wait_for_transaction_receipt(
        transaction_hash
    )

    if receipt["status"] != 1:
        raise RuntimeError(
            f"Falha no deploy de {contract_name}."
        )

    if not receipt.contractAddress:
        raise RuntimeError(
            f"Endereço não retornado para {contract_name}."
        )

    if len(w3.eth.get_code(receipt.contractAddress)) == 0:
        raise RuntimeError(
            f"Contrato {contract_name} sem bytecode."
        )

    print(f"{contract_name} implantado!")
    print("Endereco:", receipt.contractAddress)

    return receipt.contractAddress


os.makedirs("deployments", exist_ok=True)

addresses = {}

addresses["IdentityRegistry"] = deploy_contract(
    "IdentityRegistry"
)

addresses["ConsentManager"] = deploy_contract(
    "ConsentManager"
)

addresses["FileRegistry"] = deploy_contract(
    "FileRegistry",
    addresses["IdentityRegistry"]
)

addresses["AccessAudit"] = deploy_contract(
    "AccessAudit"
)

# Autoriza a carteira do backend a registrar auditorias
with open("artifacts/AccessAudit.json", "r") as file:
    audit_artifact = json.load(file)

access_audit = w3.eth.contract(
    address=addresses["AccessAudit"],
    abi=audit_artifact["abi"]
)

tx = access_audit.functions.setAuthorizedService(
    deployer,
    True
).transact({
    "from": deployer
})

receipt = w3.eth.wait_for_transaction_receipt(tx)

if receipt.status != 1:
    raise RuntimeError(
        "Falha ao autorizar o servico de auditoria."
    )

print("Servico de auditoria autorizado:", deployer)

with open("deployments/addresses.json", "w") as file:
    json.dump(addresses, file, indent=4)

print("\nTodos os contratos foram implantados!")