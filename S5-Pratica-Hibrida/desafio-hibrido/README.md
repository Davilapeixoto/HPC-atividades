# Desafio: histograma de letras híbrido (MPI + OpenMP)

Formação HPC · CESAR · aula de programação híbrida (26/11/2026)

É o mesmo problema dos desafios de OpenMP e de MPI, agora com **processos e threads ao mesmo tempo**: MPI entre os processos, OpenMP dentro de cada um. O ponto central é **onde cada processo e cada thread rodam** (afinidade e binding). Tudo roda na sua máquina, sem cluster.

O ponto de partida é o mesmo programa **serial** `letters.c`, adaptado de Moreno Marzolla (Univ. de Bologna, GPLv3), e a sua versão de coletivas do desafio de MPI. As entradas são **as mesmas** dos desafios anteriores.

## Conteúdo

| Arquivo | O que é |
|---|---|
| `letters.c` | Versão serial (a mesma do desafio de MPI). O tempo de `make_hist()` sai na saída de erro. |
| `onde.c` | Cada thread de cada processo imprime **em que CPU está** e **em quais CPUs pode rodar**. É o programa da aula. |
| `gerar_texto.c` | Gera o texto de entrada (mesmo tamanho e semente, mesmo arquivo em qualquer máquina). |
| `Makefile` | Compila a serial, o `onde`, as suas versões (`mpicc -fopenmp`) e gera as entradas. |
| `entradas.sha256` | Hash esperado de cada entrada. |
| `COPYING` | Licença GPLv3, que vale para `letters.c` e as versões derivadas dele. |

## Primeiros passos

```bash
make             # compila letters (serial), gerar_texto e onde
make entradas    # gera entradas/pequena.txt, media.txt e grande.txt e confere o SHA-256
OMP_NUM_THREADS=2 mpirun -np 2 --report-bindings ./onde
```

Se você ainda tem as entradas dos desafios anteriores, são as mesmas: pode copiá-las.

Para compilar uma versão sua, crie `hib-letters.c` (ou `hib-letters-<nome>.c`) e rode `make hib-letters` (ou `make hib-letters-<nome>`).

## O que fazer

1. **`hib-letters.c`:** parta da sua `mpi-letters-coletivas.c` e:
   - troque `MPI_Init` por `MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &nivel)` e confira se `nivel` é pelo menos `MPI_THREAD_FUNNELED`;
   - paralelize o laço de contagem de `make_hist()` com OpenMP (a `reduction` da aula de OpenMP), sobre o pedaço de cada processo;
   - mantenha as chamadas MPI **fora** da região paralela. É a regra mais simples; o `FUNNELED` exige apenas que só a thread principal chame MPI.

2. **Conferir** contra a serial em várias divisões processos × threads, inclusive uma que não divide o texto nem os núcleos (por exemplo, 3 × 3):

   ```bash
   ./letters < entradas/media.txt > serial.out
   for cfg in "1 4" "2 2" "4 1" "3 3"; do set -- $cfg
       OMP_NUM_THREADS=$2 mpirun -np $1 --map-by slot:PE=$2 ./hib-letters < entradas/media.txt > hib.out \
           && diff -q serial.out hib.out && echo "$1 x $2: confere"
   done
   ```

   Se a sua máquina tiver menos núcleos físicos que p × t, o `mpirun` recusa: ajuste as divisões.

3. **Medir** na entrada grande todas as divisões p × t com p · t = número de **núcleos físicos** (por exemplo, com 8 núcleos: 1 × 8, 2 × 4, 4 × 2, 8 × 1), sempre com o binding certo: `OMP_NUM_THREADS=t OMP_PLACES=cores OMP_PROC_BIND=close mpirun -np p --map-by slot:PE=t ...`. Registre as variáveis que usou. Acrescente **uma medição com binding errado de propósito**: 2 processos com o binding padrão e t = metade dos núcleos físicos (`OMP_NUM_THREADS=t mpirun -np 2 ./hib-letters`). Repita cada uma pelo menos 5 vezes e use a mediana. Separe, como no desafio de MPI, **distribuir**, **contar** e **combinar** (cada fase no processo mais lento). As fases servem de diagnóstico e **não somam o total**: o máximo de cada fase pode vir de processos diferentes, e o combinar inclui a espera pelo processo mais lento.

4. **Afinidade:** rode o `onde` (com p = 2 e t = metade dos núcleos) de três formas e explique cada saída:
   - binding padrão: `OMP_NUM_THREADS=t mpirun -np 2 --report-bindings ./onde`
   - com núcleos para cada processo: `... mpirun -np 2 --map-by slot:PE=t --report-bindings ./onde`
   - sem binding: `... mpirun -np 2 --bind-to none --report-bindings ./onde`

   Depois, **1 processo** com todos os núcleos e só metade das threads (com t igual ao número de núcleos, close e spread dão o mesmo resultado). Defina `n` com o número de núcleos físicos (por exemplo, `n=8`) e compare `close` e `spread`:

   ```bash
   OMP_NUM_THREADS=$((n/2)) OMP_PLACES=cores OMP_PROC_BIND=close  mpirun -np 1 --map-by slot:PE=$n ./onde
   OMP_NUM_THREADS=$((n/2)) OMP_PLACES=cores OMP_PROC_BIND=spread mpirun -np 1 --map-by slot:PE=$n ./onde
   ```

5. **Um job Slurm no papel:** escreva (não precisa rodar) um `hib.sh` para **3 nós, cada um com 2 sockets de 32 núcleos, 1 processo por socket**, com cada linha comentada: `#SBATCH`, `module load`, as variáveis do OpenMP e o `mpirun` com o mapeamento. Diga quantos processos e threads o job tem no total e de onde sai cada número. Depois, diga o que muda para **1 nó só**.

6. **Contêiner:** a receita do desafio de MPI já serve (o GCC traz o OpenMP). Compile e meça dentro dele.

## Rodar: cuidados

- **Defina sempre `OMP_NUM_THREADS`.** Sem ela, o OpenMP do GCC abre uma thread por CPU da máscara do processo, e cada processo pode abrir um número diferente.
- **Binding padrão do Open MPI 4.1:** pela man page, com até 2 processos cada um fica preso a **um núcleo** (e as threads dele disputam esse núcleo); com mais, ao socket. O resultado sai certo e não há aviso; só o tempo e o `--report-bindings` mostram. O padrão pode mudar com a instalação e a máquina (num nó do Santos Dumont, 4 processos também ficaram presos a 1 núcleo cada): confira sempre.
- **`--map-by slot:PE=t`** dá t núcleos a cada processo. Com 2 sockets: `--map-by ppr:1:socket:PE=t` (1 processo por socket). Num laptop (1 socket), o `ppr:1:socket` só lança 1 processo; use `slot:PE=t`. Dentro do processo, sem `OMP_PLACES` nem `OMP_PROC_BIND` as threads ficam soltas entre esses núcleos; com `OMP_PLACES=cores OMP_PROC_BIND=close`, cada uma fica num núcleo (definir só `OMP_PLACES` já basta no GCC).
- **`--report-bindings`:** cada `[ ]` é um socket, cada `/` separa núcleos e cada caractere é uma thread de hardware: `B` = o processo pode rodar ali, `.` = não.
- **Cuidado com `OMP_PLACES`/`OMP_PROC_BIND` exportados** no `.bashrc`: com vários processos de 1 thread, todos podem acabar no mesmo núcleo. Acontece quando o programa tem a biblioteca do OpenMP (usa OpenMP; em alguns sistemas, basta compilar com `-fopenmp`).
- **Slots:** por padrão, o Open MPI aceita um processo por núcleo físico. Com `PE=t`, p × t precisa caber nos núcleos.
- **Processadores com núcleos de tipos diferentes** (P e E, por exemplo): o processo que cai nos núcleos mais rápidos termina antes. Registre a CPU na entrega.
- **"Authorization required..."** repetido numa sessão gráfica: `export HWLOC_COMPONENTS=-gl`.

## Ambiente em contêiner

Use a receita que você escreveu no desafio de MPI (`ubuntu:24.04`, `gcc`, `libc6-dev`, `make`, `openmpi-bin`, `libopenmpi-dev`). Nada novo precisa ser instalado.

```bash
apptainer exec mpi.sif make
apptainer exec mpi.sif make hib-letters
OMP_NUM_THREADS=2 apptainer exec mpi.sif mpirun -np 2 --map-by slot:PE=2 --report-bindings ./hib-letters < entradas/grande.txt
```

Com SingularityCE, troque `apptainer` por `singularity`. Com Docker ou Podman, passe `-i` (sem ele a entrada chega vazia e o programa conta 0 letras sem dar erro) e as variáveis com `-e`:

```bash
docker run --rm -i -e OMP_NUM_THREADS=2 -u "$(id -u):$(id -g)" -v "$PWD":/work -w /work mpi \
    mpirun -np 2 --map-by slot:PE=2 ./hib-letters < entradas/grande.txt
```

Com o Podman sem root, troque `-u "$(id -u):$(id -g)"` por `--userns=keep-id`. Lembre dos cuidados com root do desafio de MPI.

**Pergunta:** o `--report-bindings` mostra o mesmo dentro e fora do contêiner?

## Para investigar

Responda com base nas **suas** medições.

- Por que as divisões com binding certo empatam (ou não) na sua máquina? Em que situação 2 × t ganharia de 2t × 1?
- Quanto o binding errado custou? Por quê?
- O que muda se o seu processador tem núcleos de tipos diferentes?
- Sem `OMP_NUM_THREADS`, quantas threads cada processo abre? Por quê?
- Em `FUNNELED`, o que daria errado se uma thread chamasse `MPI_Send` dentro do `parallel for`?
- Com `OMP_PLACES=cores OMP_PROC_BIND=close` exportados, o que acontece com vários processos de 1 thread (`OMP_NUM_THREADS=1 mpirun -np 4 ./hib-letters`)? Use o `onde` para ver.
- No seu `hib.sh`, quantos processos e threads? Quem calcula cada número?

## Entrega

- `hib-letters.c`;
- a receita do contêiner;
- a tabela das divisões (distribuir, contar, combinar, total) com speedup e eficiência, incluindo a medição com binding errado, e um gráfico;
- as saídas do `onde` comentadas;
- o `hib.sh` comentado;
- a descrição do ambiente: CPU, núcleos físicos e lógicos, compilador, versão do MPI, nativo ou contêiner;
- uma análise curta, respondendo às perguntas acima.

## Observações

- **Windows:** use o WSL2 com o contêiner. **macOS:** fora de escopo (o clang da Apple não tem OpenMP e o macOS não tem a mesma API de afinidade); use o contêiner, sabendo que a afinidade dentro de uma VM pode não refletir a máquina real.
- **Letras:** o programa conta só as letras de `a` a `z`, sem acento (ASCII).
- **Créditos e licença:** `letters.c` © 2018–2026 Moreno Marzolla, GPLv3, adaptado de <https://github.com/mmarzolla/parallel-etudes> (as mudanças estão no comentário do início do arquivo). As suas versões, derivadas dele, também são GPLv3; o texto da licença está em `COPYING`.
