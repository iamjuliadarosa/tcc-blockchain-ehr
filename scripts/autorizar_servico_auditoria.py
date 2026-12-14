import json
from pathlib import Path
from web3 import Web3

w3 = Web3(Web3.HTTPProvider("http://ganache:8545"))

if not w3.is_connected():
    raise Exception("Nao foi possivel conectar ao Ganache.")

base = Path(__file__).resolve().parents[1]

with open(base / "deployments" / "addresses.json") as f:
    addresses = json.load(f)

with open(base / "artifacts" / "AccessAudit.json") as f:
    artifact = json.load(f)

administrador = w3.eth.accounts[0]

contrato = w3.eth.contract(
    address=Web3.to_checksum_address(addresses["AccessAudit"]),
    abi=artifact["abi"]
)

administrador_contrato = contrato.functions.administrator().call()

if administrador.lower() != administrador_contrato.lower():
    raise Exception(
        "A conta do Ganache nao corresponde ao administrador do contrato."
    )

ja_autorizado = contrato.functions.authorizedServices(
    administrador
).call()

if ja_autorizado:
    print("O servico ja esta autorizado.")
else:
    tx = contrato.functions.setAuthorizedService(
        administrador,
        True
    ).transact({"from": administrador})

    recibo = w3.eth.wait_for_transaction_receipt(tx)

    if recibo.status != 1:
        raise Exception("Falha ao autorizar o servico.")

    print("Servico autorizado com sucesso!")
    print("Transacao:", Web3.to_hex(tx))

print(
    "Autorizado:",
    contrato.functions.authorizedServices(administrador).call()
)
