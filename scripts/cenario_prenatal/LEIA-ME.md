Constroi container.
```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml up -d --build
```
Verifica container.
```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml ps
```

```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml logs -f app
```

```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml build
```
Inicia blockchain:
```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml up -d ganache
```
Executa deploy:
```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml run --rm app python -m scripts.deploy
```

```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml up -d app
```

Se não existir os usuarios.
```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml exec -it app python -m scripts.cenario_prenatal.criar_perfis_prenatal
```

Encerrar o ambiente preservando os dados
```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml down
```
Executar novamente um ambiente já configurado
```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml up -d
```

Consulta dos registros de auditoria:
```
docker compose -p tcc-ehr-prenatal -f docker-compose.demo.yml run --rm app python -c "from backend.services.blockchain_service import access_audit; evento=access_audit.events.AccessRegistered; logs=evento.get_logs(from_block=0,to_block='latest'); print('Total:',len(logs)); [print('Bloco:',log['blockNumber'],'\n Transação:',log['transactionHash'].hex(),'\n Dados:',dict(log['args'])) for log in logs]"
```

CENÁRIO FICTÍCIO DE PRÉ-NATAL — TCC

PERFIS:
  mariana_oliveira  — Paciente (Mariana Oliveira)
  ana_costa         — Profissional (Dra. Ana Costa)
  lucas_ferreira    — Profissional (Dr. Lucas Ferreira)

INSTALAÇÃO DO SCRIPT:
  Copie criar_perfis_prenatal.py para scripts/ na raiz do projeto.
  Execute: docker compose exec -it app python -m scripts.criar_perfis_prenatal
  Informe e confirme uma senha (mínimo 12 caracteres) para cada novo usuário.
  NÃO execute novamente só para trocar senhas: perfis existentes são preservados.

DOCUMENTOS / USO NO PROTÓTIPO:
  Como ana_costa, registrar para mariana_oliveira:
    01_laudo_acompanhamento_prenatal.pdf -> HISTORICO_MEDICO
    02_ultrassonografia_obstetrica.pdf   -> EXAMES_IMAGEM

  Como lucas_ferreira, registrar para mariana_oliveira:
    03_hemograma_completo.pdf           -> RESULTADOS_LABORATORIAIS
    04_glicemia_jejum.pdf               -> RESULTADOS_LABORATORIAIS

FLUXO SUGERIDO PARA DEMONSTRAÇÃO:
  1. Mariana concede a Ana acesso por categoria EXAMES_IMAGEM.
  2. Ana recupera o ultrassom e tenta acessar hemograma com o mesmo consentimento.
  3. Mariana concede a Lucas acesso por arquivos específicos: somente hemograma.
  4. Lucas recupera o hemograma e tenta acessar a glicemia com o mesmo consentimento.
  5. Mariana revoga um consentimento; após a revogação, nova recuperação é negada.
  6. Conferir os registros on-chain no AccessAudit.

OBSERVAÇÕES:
  - Todos os nomes, resultados e documentos são fictícios e não têm valor clínico.
  - O script cadastra identidades/usuários, mas NÃO registra os documentos automaticamente.
  - Não há vínculo institucional nem acesso emergencial nesta demonstração.
  - O cadastro realiza operações reais no ambiente configurado (SQLite e Ganache).
  - O script usa as assinaturas dos serviços de cadastro observadas no projeto;
    caso esses serviços tenham mudado, revise antes de executar.
