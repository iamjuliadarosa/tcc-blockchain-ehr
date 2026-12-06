import json
import subprocess
import os

CONTRACTS_DIR = "contracts"
ARTIFACTS_DIR = "artifacts"

os.makedirs(ARTIFACTS_DIR, exist_ok=True)

contracts = [
    "IdentityRegistry.sol",
    "ConsentManager.sol",
    "FileRegistry.sol",
    "AccessAudit.sol"
]

for contract_file in contracts:

    contract_path = os.path.join(
        CONTRACTS_DIR,
        contract_file
    )

    print(f"Compilando {contract_file}...")

    result = subprocess.run(
        [
            "solc",
            "--optimize",
            "--via-ir",
            "--combined-json",
            "abi,bin",
            contract_path
        ],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print("Erro na compilacao:")
        print(result.stderr)
        raise SystemExit(1)

    compiled = json.loads(result.stdout)

    for contract_name, contract_data in compiled["contracts"].items():

        name = contract_name.split(":")[-1]

        artifact = {
            "contractName": name,
            "abi": contract_data["abi"],
            "bytecode": contract_data["bin"]
        }

        output_path = os.path.join(
            ARTIFACTS_DIR,
            f"{name}.json"
        )

        with open(output_path, "w") as file:
            json.dump(artifact, file, indent=4)

        print(f"Artefato gerado: {output_path}")

print("Compilacao concluida!")