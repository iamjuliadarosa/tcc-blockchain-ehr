Setup do projeto:
 - construir os containers:
```
docker compose build
```
 - iniciar o Ganache:
```
docker compose up -d ganache
```
 - compilar os contratos:
```
docker compose run --rm app python scripts/compile.py
```
 - implantar os contratos:
```
docker compose run --rm app python scripts/deploy.py
```
 - executar as interações de teste básico:
```
docker compose run --rm app python scripts/interagir.py
```

Parar os containers em execução:
```
docker compose down
```
Reiniciar
```
docker compose up -d
```
Verificar se os containers estão funcionando
```
docker compose ps
```
Testes:
Consentimento:
```
docker compose run --rm app python scripts/test_consent.py
```

docker compose build app
docker compose run --rm app pip show fastapi uvicorn

identificar admin do contrato
```
docker compose run --rm app python -c "from backend.services.blockchain_service import identity_registry; print('Administrador:', identity_registry.functions.admin().call())"
```

consultar as contas disponíveis no Ganache
```
docker compose run --rm app python -c "from backend.services.blockchain_service import w3; print('\n'.join(w3.eth.accounts))"
```

para conferir os eventos disponíveis no contrato
```
docker compose run --rm app python -c "from backend.services.blockchain_service import access_audit; print('=== EVENTOS DO ACCESSAUDIT ==='); [(print('Evento:',item['name']),print('Campos:',[(campo['name'],campo['type'],campo.get('indexed',False)) for campo in item['inputs']])) for item in access_audit.abi if item['type']=='event']"
```
Consulta dos registros
```
docker compose -f docker-compose.pytest.yml -p tcc-ehr-pytest run --rm app python -c "from backend.services.blockchain_service import access_audit; evento=access_audit.events.AccessRegistered; logs=evento.get_logs(from_block=0,to_block='latest'); print('Total:',len(logs)); [print('Bloco:',log['blockNumber'],'Transação:',log['transactionHash'].hex(),'Dados:',dict(log['args'])) for log in logs]"
```



docker compose run --rm app python -c "from backend.services.wallet_service import obter_chave_privada, consultar_carteira; from eth_account import Account; from web3 import Web3; endereco=consultar_carteira('0xd9ab53Fce1E276b8a7F60E5FC044e4909507Acf9')['account_address']; chave=obter_chave_privada(endereco); print('Carteira recuperada corretamente:', Web3.to_checksum_address(Account.from_key(chave).address) == endereco)"


docker compose run --rm app python -c "from backend.services.wallet_service import consultar_carteira; print(consultar_carteira('0xd9ab53Fce1E276b8a7F60E5FC044e4909507Acf9'))"

docker compose run --rm app python -c "from backend.services.wallet_service import criar_carteira, consultar_carteira, excluir_carteira; endereco=criar_carteira('patient'); print('Antes:', consultar_carteira(endereco)); excluir_carteira(endereco); print('Carteira pendente excluída com sucesso')"

docker compose run --rm app python -c "from backend.services.wallet_service import criar_carteira, consultar_carteira, ativar_carteira; endereco=criar_carteira('patient'); print('Antes:', consultar_carteira(endereco)['status']); ativar_carteira(endereco); print('Depois:', consultar_carteira(endereco)['status'])"




```
docker compose down
```
```
docker compose up -d
```
```
docker compose ps
```
```
docker compose run --rm app python scripts/compile.py
```
```
docker compose run --rm app python scripts/deploy.py
```
```
docker compose run --rm --service-ports app uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Criar Medico POST /identities/
{
  "role": "professional",
  "identifier": "PROFISSIONAL-INTEGRACAO-001"
}
MEDICO: 0xa2084b1aaC156FdAF6D4C8764a4c23e1D3B641cD
CriarPaciente POST /identities/
{
  "role": "patient",
  "identifier": "PACIENTE-001"
}
PACIENTE: 0x5B73f7f2a00d227DdcF7f7e205209A8a2EC49506

Consentimento:
{
  "patient_address": "{PACIENTE}",
  "recipient_address": "{MEDICO}",
  "scope": "RESULTADOS_LABORATORIAIS",
  "expiration": 1794157159
}

POST /consents/{consent_id}/authorize
{
  "recipient_address": "{MEDICO}",
  "requested_scope": "RESULTADOS_LABORATORIAIS"
}




~/Documentos/tcc-blockchain-consent-based-EHR
❯ python3 -c '
  import json
  from pathlib import Path
  from statistics import mean

  dados = json.loads(
      Path("results/resultados_testes.json")
      .read_text(encoding="utf-8")
  )

  operacoes = ["file", "consent", "revoke", "audit"]

  print("=== ESTATISTICAS DE GAS POR OPERACAO ===")

  for operacao in operacoes:
      campo = operacao + "_gas_used"

      valores = [
          teste["metricas"][campo]
          for teste in dados
          if campo in teste["metricas"]
      ]

      if not valores:
          continue

      print()
      print("Operacao:", operacao)
      print("Registros:", len(valores))
      print("Minimo:", min(valores))
      print("Maximo:", max(valores))
      print("Media:", round(mean(valores), 2))
  '
=== ESTATISTICAS DE GAS POR OPERACAO ===

Operacao: file
Registros: 10
Minimo: 226900
Maximo: 226912
Media: 226907.2

Operacao: consent
Registros: 13
Minimo: 140490
Maximo: 186400
Media: 152791.54

Operacao: revoke
Registros: 1
Minimo: 25349
Maximo: 25349
Media: 25349

Operacao: audit
Registros: 7
Minimo: 169407
Maximo: 189362
Media: 180807.14

python3 -c '
  import json
  from collections import defaultdict
  from pathlib import Path

  dados = json.loads(
      Path("results/resultados_testes.json")
      .read_text(encoding="utf-8")
  )

  operacoes = ["file", "consent", "revoke", "audit"]

  for operacao in operacoes:
      hashes = defaultdict(list)

      for teste in dados:
          metricas = teste["metricas"]
          campo = operacao + "_transaction_hash"

          if campo in metricas:
              tx_hash = str(metricas[campo]).lower()
              hashes[tx_hash].append(teste["test_id"])

      total = sum(len(ids) for ids in hashes.values())

      repetidos = {
          tx: ids
          for tx, ids in hashes.items()
          if len(ids) > 1
      }

      print()
      print("OPERACAO:", operacao)
      print("Registros:", total)
      print("Hashes distintos:", len(hashes))
      print("Hashes repetidos:", len(repetidos))

      for tx, ids in repetidos.items():
          print("  Transacao:", tx)
          print("  Testes:", ", ".join(ids))
  '

OPERACAO: file
Registros: 10
Hashes distintos: 10
Hashes repetidos: 0

OPERACAO: consent
Registros: 13
Hashes distintos: 13
Hashes repetidos: 0

OPERACAO: revoke
Registros: 1
Hashes distintos: 1
Hashes repetidos: 0

OPERACAO: audit
Registros: 7
Hashes distintos: 7
Hashes repetidos: 0