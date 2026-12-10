# Desafio — Stacks de Software HPC

## Dependências

| Dependência | Utilização |
|---|---|
| Compilador C | Compilação dos programas em C99 |
| Biblioteca MPI | `MPI_Bcast`, `MPI_Scatterv`, `MPI_Reduce`, sincronização e temporização |
| Runtime OpenMP | Paralelismo de memória compartilhada e redução do histograma |
| Biblioteca padrão C | Entrada/saída, alocação, manipulação de caracteres e tempo |
| BLAS/LAPACK e FFT | Não utilizadas pelo programa |

O Makefile permite trocar `CC`, `MPICC`, `CFLAGS` e `OMPFLAGS` sem modificar os códigos-fonte.

## Stacks utilizadas

| Stack | Compilador | MPI | OpenMP | Arquiteturas |
|---|---|---|---|---|
| GCC | GCC 13.3.0 | Open MPI 4.1.6 | libgomp | x86-64 e ARM64 |
| LLVM | Clang 18.1.3 | MPICH 4.2.0 | libomp | x86-64 e ARM64 |
| Intel oneAPI | ICX 2026.2.1 | Intel MPI 2021.19.2 | libiomp5 | x86-64 |
| NVIDIA HPC SDK | NVC 26.11 | HPC-X 2.50 / Open MPI 5.0.10rc2 | libnvomp | x86-64 e ARM64 |

As stacks foram executadas em contêineres Ubuntu 24.04 com Apptainer 1.6.0. As bibliotecas foram conferidas com `ldd`.

## Flags de compilação

| Stack | O2 | O3 | native | fast | OpenMP |
|---|---|---|---|---|---|
| GCC / LLVM | `-O2` | `-O3` | `-O3 -march=native` (x86) ou `-O3 -mcpu=native` (ARM) | native + `-ffast-math` | `-fopenmp` |
| Intel | `-O2 -fp-model=precise` | `-O3 -fp-model=precise` | `-O3 -xHost -fp-model=precise` | `-O3 -xHost -fp-model=fast` | `-qopenmp` |
| NVIDIA | `-O2` | `-O3` | `-O3 -tp=native` | `-fast -tp=native` | `-mp` |

`-O2` é a base de comparação; `-O3` habilita otimizações adicionais; native permite especialização para o processador utilizado; fast avalia otimizações mais agressivas. Na NVIDIA, `-fast` agrupa otimizações e não é uma comparação isolada de matemática rápida. Os relatórios foram gerados separadamente com `-fopt-info-vec-all`, `-Rpass=loop-vectorize -Rpass-missed=loop-vectorize -Rpass-analysis=loop-vectorize`, `-qopt-report=3` e `-Minfo=vect`, respectivamente.

## Metodologia

| Ambiente AWS | CPU | Núcleos selecionados | Configurações |
|---|---|---:|---|
| x86-64 | Intel Xeon Platinum 8488C | 1 (2 CPUs lógicas disponíveis) | Serial, 1×1 |
| ARM64 | Arm Neoverse-N1 | 2 | Serial, 1×1, 1×2, 2×1 |

A entrada `grande` foi gerada com `gerar_texto 256M` e validada por SHA-256. Foram realizadas dez repetições por configuração válida, usando o tempo informado pelo programa e a mediana como medida principal. A afinidade foi controlada com `taskset`, `OMP_PLACES` e `OMP_PROC_BIND`. O tempo serial da mesma stack e flag é a referência para speedup (`S = T_serial / T_paralelo`) e eficiência (`E = 100 × S / trabalhadores`). Para a comparação com GCC O2, os CSVs consolidados usam a mediana das dez medições auxiliares da campanha completa de cada arquitetura.

Foi utilizada uma campanha completa por arquitetura, com o MPICH corrigido. Foram consolidadas 780 medições de 78 configurações válidas e registradas duas configurações inválidas. As 20 medições auxiliares de referência são mantidas separadamente. As tentativas anteriores com processos concorrentes não foram utilizadas. A dispersão das repetições ainda varia: o maior coeficiente de variação (desvio padrão dividido pela média) foi 9,13% no x86-64 (NVIDIA native serial) e 6,89% no ARM64 (GCC O3 1×2). Diferenças pequenas de medianas não demonstram superioridade estatística.

## Matriz de desempenho

Medianas em segundos. `1×2` e `2×1` representam processos MPI × threads OpenMP. As combinações inválidas não recebem tempo.

### x86_64

| Stack (MPI / OpenMP) | Flag | Serial | 1×1 |
|---|---|---:|---:|
| GCC (Open MPI / libgomp) | O2 | 0.845155 | 0.989799 |
| GCC (Open MPI / libgomp) | O3 | 0.815265 | 0.985076 |
| GCC (Open MPI / libgomp) | native | 0.815102 | 0.933233 |
| GCC (Open MPI / libgomp) | fast | 0.872289 | 0.978039 |
| LLVM (MPICH / libomp) | O2 | 0.843507 | 0.991902 |
| LLVM (MPICH / libomp) | O3 | 0.848370 | 0.989157 |
| LLVM (MPICH / libomp) | native | 0.801884 | 0.948776 |
| LLVM (MPICH / libomp) | fast | 0.846148 | 0.988350 |
| Intel (Intel MPI / libiomp5) | O2 | 0.826724 | 0.985871 |
| Intel (Intel MPI / libiomp5) | O3 | 0.844095 | 1.011729 |
| Intel (Intel MPI / libiomp5) | native | 1.209544 | Inválido |
| Intel (Intel MPI / libiomp5) | fast | 1.208086 | Inválido |
| NVIDIA (HPC-X/Open MPI / libnvomp) | O2 | 1.416329 | 1.539586 |
| NVIDIA (HPC-X/Open MPI / libnvomp) | O3 | 1.424013 | 1.544913 |
| NVIDIA (HPC-X/Open MPI / libnvomp) | native | 1.429265 | 1.541994 |
| NVIDIA (HPC-X/Open MPI / libnvomp) | fast | 1.419356 | 1.540765 |

### aarch64

| Stack (MPI / OpenMP) | Flag | Serial | 1×1 | 1×2 | 2×1 |
|---|---|---:|---:|---:|---:|
| GCC (Open MPI / libgomp) | O2 | 1.457143 | 1.615123 | 0.864204 | 0.866889 |
| GCC (Open MPI / libgomp) | O3 | 1.499052 | 1.614520 | 0.863628 | 0.867050 |
| GCC (Open MPI / libgomp) | native | 1.500204 | 1.615099 | 0.862969 | 0.865656 |
| GCC (Open MPI / libgomp) | fast | 1.505307 | 1.614937 | 0.862469 | 0.868192 |
| LLVM (MPICH / libomp) | O2 | 1.491512 | 1.598563 | 0.859056 | 0.863996 |
| LLVM (MPICH / libomp) | O3 | 1.506451 | 1.597979 | 0.860279 | 0.866271 |
| LLVM (MPICH / libomp) | native | 1.371549 | 1.644488 | 0.883347 | 0.888852 |
| LLVM (MPICH / libomp) | fast | 1.381686 | 1.654145 | 0.888030 | 0.890274 |
| NVIDIA (HPC-X/Open MPI / libnvomp) | O2 | 2.794537 | 2.859052 | 1.486360 | 1.441406 |
| NVIDIA (HPC-X/Open MPI / libnvomp) | O3 | 2.764193 | 2.860684 | 1.486273 | 1.438975 |
| NVIDIA (HPC-X/Open MPI / libnvomp) | native | 2.761702 | 2.858893 | 1.488169 | 1.441145 |
| NVIDIA (HPC-X/Open MPI / libnvomp) | fast | 2.765136 | 2.858110 | 1.486471 | 1.441117 |

A matriz completa está em [`matriz_desempenho.csv`](resultados/consolidado/matriz_desempenho.csv). Os gráficos de tempo estão disponíveis para [x86-64](resultados/consolidado/graficos/x86_64_grande_mediana_s.png) e [ARM64](resultados/consolidado/graficos/aarch64_grande_mediana_s.png).

## Escalabilidade

Melhores tempos paralelos no ARM64, com speedup calculado contra a versão serial de mesma stack e flag:

| Stack | Flag | Processos × threads | Mediana (s) | Speedup | Eficiência |
|---|---|---|---:|---:|---:|
| GCC | fast | 1×2 | 0.862469 | 1.745× | 87.27% |
| LLVM | O2 | 1×2 | 0.859056 | 1.736× | 86.81% |
| NVIDIA | O3 | 2×1 | 1.438975 | 1.921× | 96.05% |

A NVIDIA apresentou o maior speedup entre essas configurações, mas seu tempo absoluto foi superior ao de GCC e LLVM. No x86-64, apenas um núcleo físico foi utilizado, o que limita a avaliação de escalabilidade. Em ambas as arquiteturas, a configuração 1×1 foi mais lenta que a versão serial da mesma stack e flag. Não foi possível testar uma configuração com múltiplos processos e múltiplas threads simultaneamente devido ao número de núcleos disponíveis.

[Gráfico de speedup ARM64](resultados/consolidado/graficos/aarch64_grande_speedup.png) · [Gráfico de eficiência ARM64](resultados/consolidado/graficos/aarch64_grande_eficiencia_pct.png)

## Diferenças numéricas

Todos os 780 histogramas válidos coincidiram com a referência GCC O2, incluindo as contagens por letra e os percentuais impressos. Em 160 execuções paralelas da NVIDIA, a saída textual apresentou avisos do UCX, sem alteração numérica.

Na Intel, native e fast falharam em 1×1: o programa contou 228.680.073 letras, mas o histograma somou 210.568.949, uma diferença de 18.111.124 (7,92%). O diagnóstico mostrou que O3, AVX2 e a desativação da vetorização produziram saídas idênticas à referência, enquanto native e AVX-512 apresentaram divergência. As duas configurações inválidas foram excluídas do ranking. Os resultados seriais Intel native e fast permaneceram válidos.

## Dificuldades de compilação e linkagem

- No ARM64, o MPICH distribuído pelo Ubuntu apresentou dois processos identificados como rank 0. O MPICH 4.2.0 foi recompilado com Hydra/PMI2 e CH4/UCX. A nova imagem foi utilizada nas duas arquiteturas, e as execuções LLVM concluíram sem falhas.
- A validação da biblioteca no benchmark precisou aceitar `/opt/mpich/lib/libmpi.so`, além de `libmpich.so`, pois a compilação a partir do código-fonte utiliza outro nome de biblioteca.
- A Intel apresentou divergência associada à vetorização com AVX-512. A falha foi reproduzida na nova campanha com a mesma soma incorreta. Foi preservada e documentada. Os relatórios de otimização e o diagnóstico não estabelecem, isoladamente, a causa exata do problema.

A análise dos relatórios está em [VETORIZACAO.md](VETORIZACAO.md).

## Recomendação e reprodução

A stack **LLVM + MPICH + libomp** é recomendada por apresentar o menor tempo serial no x86-64 (0,801884 s) e ARM64 (1,371549 s), além do menor tempo mediano paralelo no ARM64 (0,859056 s).

O definition file da stack recomendada é [`llvm.def`](llvm.def). Para reproduzir os experimentos:

```bash
sudo apptainer build llvm.sif llvm.def
sudo apptainer build gcc.sif gcc.def
python3 benchmark/benchmark.py --stacks llvm --output resultados/nova-campanha
```

A imagem GCC é utilizada como referência numérica pelo benchmark.