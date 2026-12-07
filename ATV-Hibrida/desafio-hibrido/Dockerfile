FROM ubuntu:24.04

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    openmpi-bin \
    libopenmpi-dev \
    python3 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m hpc

WORKDIR /app

RUN chown hpc:hpc /app

COPY --chown=hpc:hpc . .

RUN make entradas && \
    make gerar_texto hib-letters letters onde

USER hpc

CMD ["/bin/bash"]
