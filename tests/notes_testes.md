docker compose -f docker-compose.pytest.yml -p tcc-ehr-pytest run --rm app python -m scripts.deploy



Execução com Relatório
```
docker compose -f docker-compose.pytest.yml -p tcc-ehr-pytest run --rm app sh -c 'mkdir -p /app/data/results && python -m pytest -v tests/ --junitxml=/app/data/results/pytest.xml'
```

docker compose -f docker-compose.pytest.yml -p tcc-ehr-pytest run --rm -v "$PWD/results:/export" app cp /app/data/results/pytest.xml /export/pytest.xml