docker compose run --rm app python -c '
from backend.services.identity_service import consultar_identidade
from backend.services.wallet_service import consultar_carteira

participantes = {
    "Paciente": "0x251914ac9661D4b351f8057C06B2a654C0DdF33D",
    "Profissional": "0xC4eFe624229E647995adf38D848bD7385c576438"
}

for nome, endereco in participantes.items():
    print(f"\n--- {nome} ---")
    print("Identidade blockchain:", consultar_identidade(endereco))
    print("Carteira SQLite:", consultar_carteira(endereco))
'


docker compose run --rm app python -c 'from backend.services.blockchain_service import w3; print("Expiração:", w3.eth.get_block("latest")["timestamp"] + 86400)'

Expiração: 1794157159