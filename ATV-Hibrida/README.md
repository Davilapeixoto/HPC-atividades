# Desafio Híbrido — MPI + OpenMP

## Ambiente de execução

| Característica | Nativo | Docker |
|---|---|---|
| Sistema operacional | CachyOS | Ubuntu 24.04 |
| Processador | AMD Ryzen 7 7735HS | AMD Ryzen 7 7735HS |
| Núcleos físicos | 8 | 8 |
| CPUs lógicas | 16 | 16 |
| GCC | 16.2.1 | 13.3.0 |
| Open MPI | 5.0.11 | 4.1.6 |

Os testes foram realizados com a entrada de 256 MiB, utilizando cinco repetições por configuração e a mediana dos tempos.

Para o binding correto, foram utilizadas as configurações `OMP_PLACES=cores`, `OMP_PROC_BIND=close` e `--map-by slot:PE=t`.

## Resultados

### Nativo

| Processos × Threads (ms) | Distribuir (ms) | Contar (ms) | Combinar (ms) | Total (ms) | Speedup (ms) | Eficiência (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Serial | — | 741,366 | — | 741,366 | 1,00 | 100% |
| 1 × 8 | 34,836 | 140,087 | 0,012 | 176,416 | 4,20 | 52,53% |
| 2 × 4 | 41,209 | 139,705 | 0,026 | 180,996 | 4,10 | 51,20% |
| 4 × 2 | 46,574 | 139,700 | 25,564 | 186,147 | 3,98 | 49,78% |
| 8 × 1 | 49,262 | 139,430 | 38,479 | 188,151 | 3,94 | 49,25% |
| 2 × 4 (binding errado) | 41,348 | 316,827 | 0,071 | 357,919 | 2,07 | 25,89% |

#### Gráficos

![Tempo de execução](desafio-hibrido/resultados/nativo/graficos/01_tempo_grande.png)

![Speedup](desafio-hibrido/resultados/nativo/graficos/02_speedup_grande.png)

![Eficiência](desafio-hibrido/resultados/nativo/graficos/03_eficiencia_grande.png)

![Tempos por fase](desafio-hibrido/resultados/nativo/graficos/04_fases_grande.png)

![Impacto do binding](desafio-hibrido/resultados/nativo/graficos/05_binding_grande.png)

### Docker

| Processos × Threads (ms) | Distribuir (ms) | Contar (ms) | Combinar (ms) | Total (ms) | Speedup (ms) | Eficiência (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Serial | — | 729,303 | — | 729,303 | 1,00 | 100% |
| 1 × 8 | 36,565 | 98,476 | 0,006 | 134,963 | 5,40 | 67,55% |
| 2 × 4 | 40,054 | 99,934 | 0,016 | 140,393 | 5,19 | 64,93% |
| 4 × 2 | 44,030 | 97,913 | 23,330 | 141,588 | 5,15 | 64,39% |
| 8 × 1 | 46,545 | 98,418 | 35,616 | 144,420 | 5,05 | 63,12% |
| 2 × 4 (binding errado) | 40,681 | 238,807 | 0,032 | 279,302 | 2,61 | 32,64% |

#### Gráficos

![Tempo de execução](desafio-hibrido/resultados/docker/graficos/01_tempo_grande.png)

![Speedup](desafio-hibrido/resultados/docker/graficos/02_speedup_grande.png)

![Eficiência](desafio-hibrido/resultados/docker/graficos/03_eficiencia_grande.png)

![Tempos por fase](desafio-hibrido/resultados/docker/graficos/04_fases_grande.png)

![Impacto do binding](desafio-hibrido/resultados/docker/graficos/05_binding_grande.png)

### Comparação

| Configuração | Nativo (ms) | Docker (ms) |
|---|---:|---:|
| Serial | 741,366 | 729,303 |
| 1 × 8 | 176,416 | 134,963 |
| 2 × 4 | 180,996 | 140,393 |
| 4 × 2 | 186,147 | 141,588 |
| 8 × 1 | 188,151 | 144,420 |
| 2 × 4 (binding errado) | 357,919 | 279,302 |

## Documentação

- [Enunciado original](desafio-hibrido/README.md)
- [Saídas do onde comentadas](ONDE.md)
- [Respostas às perguntas](RESPOSTA.md)
- [Script Slurm comentado](desafio-hibrido/hib.sh)
- [Resultados completos](desafio-hibrido/resultados/)