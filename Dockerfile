# Imagem reprodutível do pipeline: mesma versão de Python e dependências em
# qualquer máquina (inclusive Windows sem toolchain C para compilar o pyreaddbc).
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# Dados ficam fora da imagem (volume)
ENV JB_DATA_DIR=/data
VOLUME ["/data"]

ENTRYPOINT ["jb"]
CMD ["--help"]
