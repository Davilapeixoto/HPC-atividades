### 1. Por que as divisões com binding correto empatam ou não? Quando 2 × t ganharia de 2t × 1?

As configurações utilizam a mesma quantidade de núcleos, mas possuem custos diferentes de comunicação e sincronização. A configuração com menos processos pode ser mais rápida por reduzir a comunicação MPI. Nos testes, 1 × 8 apresentou o melhor desempenho.

### 2. Quanto o binding errado custou? Por quê?

Aumentou o tempo em 97,75% no ambiente nativo e 98,94% no Docker. Isso ocorreu porque várias threads disputaram os recursos do mesmo núcleo físico.

### 3. O que muda com núcleos de tipos diferentes?

Os processos vinculados aos núcleos mais lentos podem atrasar os demais, causando desequilíbrio de carga.

### 4. Sem OMP_NUM_THREADS, quantas threads cada processo abre?

Nos testes com binding padrão, cada processo abriu duas threads, correspondentes às duas CPUs lógicas disponíveis em sua máscara. Na execução direta, foram abertas 16 threads.

### 5. O que aconteceria se uma thread chamasse MPI_Send dentro do parallel for utilizando FUNNELED?

Caso uma thread diferente da principal realizasse a chamada, violaria o nível de suporte solicitado ao MPI, podendo causar comportamento indefinido, erros ou travamentos.

### 6. O que acontece com quatro processos de uma thread utilizando OMP_PLACES e OMP_PROC_BIND?

No ambiente nativo, cada processo recebeu um núcleo diferente. No Docker, os quatro processos ficaram vinculados ao mesmo núcleo físico, devido ao comportamento de afinidade observado nessa instalação.

### 7. Quantos processos e threads existem no hib.sh?

São seis processos MPI, definidos pelo Slurm, com 32 threads OpenMP por processo, totalizando 192 threads. Para apenas um nó, seriam dois processos e 64 threads.
