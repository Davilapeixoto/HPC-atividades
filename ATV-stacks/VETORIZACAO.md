# Análise dos relatórios de vetorização

## GCC — `-fopt-info-vec-all`

Nas duas arquiteturas, a linha 98 (redução OpenMP) apresenta `optimized: loop vectorized using 8 byte vectors` com O2. Com O3, aparecem vetores de 8 e 16 bytes. Com native e fast, os relatórios indicam vetores de 32 bytes no x86-64 e de 8 e 16 bytes no ARM64.

No entanto, o laço de contagem apresenta, em todas as flags, `missed: couldn't vectorize loop` e `not vectorized: control flow in loop` na linha 100. Logo, a vetorização reportada na redução OpenMP não significa que o corpo inteiro do histograma foi vetorizado. Os acessos indexados ao histograma e o controle de fluxo dificultam a transformação. Todas as configurações medidas da GCC foram numericamente corretas.

## LLVM — `-Rpass`, `-Rpass-missed` e `-Rpass-analysis`

Nas quatro flags e nas duas arquiteturas, o Clang registrou `loop not vectorized` na linha 98 e `cannot identify array bounds` na linha 104, que contém `aux_hist[idx]++`. Também reportou dificuldade para identificar um valor como redução. Esses registros mostram que a vetorização automática não foi aplicada ao laço principal. Apesar disso, a LLVM apresentou os menores tempos seriais e o menor tempo paralelo no ARM64.

## Intel — `-qopt-report=3`

Nos relatórios O2 e O3, o compilador indica que a vetorização do laço da linha 98 seria possível, mas considerada ineficiente (`remark #15335`). Com native e fast, o relatório muda: `LOOP WAS VECTORIZED`, `vector length 4`, operações gather nas linhas 101, 102 e 104 e masked scatter store na linha 104. Isso indica que o compilador utilizou operações vetoriais para acessar e atualizar posições indexadas do histograma nessas duas configurações.

A nova campanha reproduziu a mesma divergência em native e fast na versão híbrida (1×1). O diagnóstico adicional apresentou:

| Configuração | Total do histograma | Resultado |
|---|---:|---|
| Referência GCC O2 | 228.680.073 | Referência |
| Intel O3 (`-O3 -fp-model=precise`) | 228.680.073 | Idêntico à referência |
| Intel native (`-O3 -xHost -fp-model=precise`) | 210.568.949 | Divergente |
| Intel AVX2 (`-O3 -xCORE-AVX2 -fp-model=precise`) | 228.680.073 | Idêntico à referência |
| Intel AVX-512 (`-O3 -xCORE-AVX512 -fp-model=precise`) | 210.568.949 | Divergente |
| Intel sem vetorização (`-O3 -xHost -fp-model=precise -no-vec`) | 228.680.073 | Idêntico à referência |

A soma do histograma na configuração inválida é 18.111.124 inferior à contagem de letras do programa (7,92%). Os resultados indicam associação entre a divergência e a vetorização habilitada com AVX-512. Uma hipótese é que atualizações de posições repetidas de `aux_hist[idx]` em operações vetoriais provoquem perda de incrementos. A hipótese não foi demonstrada por inspeção do código de máquina; não se pode afirmar que se trata de um bug confirmado do compilador. Como native com matemática precisa também falhou, a matemática rápida não é uma condição necessária para a divergência.

## NVIDIA — `-Minfo=vect`

Nas quatro flags e nas duas arquiteturas, os relatórios indicam `Loop not vectorized: recurrence` na linha 85 e `Loop not vectorized/parallelized: contains call` e `not countable` na região das linhas 99–106. Esses registros são obstáculos à vetorização automática e não significam que o paralelismo explícito via OpenMP esteja desativado. Os histogramas válidos coincidiram com a referência, apesar dos avisos UCX na saída textual das execuções paralelas.

## Comparação

| Stack | Resultado no laço principal | Corretude |
|---|---|---|
| GCC | Corpo da contagem não vetorizado; vetorização em redução auxiliar | Válida |
| LLVM | Não vetorizado | Válida |
| Intel | Vetorizado em native/fast; gather/scatter | Divergência em 1×1 nessas flags |
| NVIDIA | Relata impedimentos à vetorização | Válida |

A vetorização de um laço, por si só, não garante menor tempo nem corretude. Para este programa, os resultados favorecem a LLVM e a GCC em tempo absoluto, e a matemática rápida não foi necessária para obter a menor mediana de execução em nenhuma das duas arquiteturas.

## Evidências

- `resultados/aws-x86/relatorios.txt`: GCC, LLVM, Intel e NVIDIA.
- `resultados/aws-arm/relatorios.txt`: GCC, LLVM e NVIDIA.
- `resultados/aws-x86/falhas.txt`: falhas Intel native e fast reproduzidas na nova campanha.
- `resultados/aws-x86/diagnostico-intel/*.txt`: diagnóstico adicional da primeira investigação, preservado para explicar a divergência reproduzida.
