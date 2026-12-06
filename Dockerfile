FROM ethereum/solc:0.8.24 AS solidity-compiler

FROM python:3.11-slim

COPY --from=solidity-compiler /usr/bin/solc /usr/bin/solc

ENV SOLC_BINARY=/usr/bin/solc

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .