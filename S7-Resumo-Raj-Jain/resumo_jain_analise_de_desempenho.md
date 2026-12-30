# The Art of Computer Systems Performance Analysis — Resumo de estudo

**Autor:** Raj Jain (1991)  
**Foco:** avaliação de desempenho de sistemas computacionais e fundamentos para HPC.  
**Escopo:** capítulos 1 a 4, conforme as anotações de leitura.

> Resumo organizado a partir de `notas.txt`, com ajustes conceituais consultados no livro. As observações pessoais e o calendário de eventos de 2027 estão identificados separadamente.

## Capítulo 1 — Introdução

### 1.2. A arte da avaliação de desempenho

Normalmente, os problemas de desempenho são apresentados pelos usuários de maneira abstrata. Uma parte importante do trabalho do analista é transformar essas percepções em problemas bem definidos, com objetivos, métricas e métodos de avaliação adequados.

Analistas diferentes podem escolher métricas, cargas de trabalho (*workloads*) e técnicas distintas para estudar o mesmo problema. Mesmo utilizando os mesmos dados, podem chegar a conclusões diferentes, dependendo da forma como os interpretam.

O exemplo de Jain compara dois sistemas com throughputs de 20 e 10 transações/s em duas cargas para o sistema A, e 10 e 20 para o sistema B. A média simples é igual (15 transações/s), mas calcular a média das razões tomando A ou B como referência pode favorecer um sistema ou o outro. Esse é um exemplo de *ratio game*.

**Ideia central:** a metodologia e a interpretação dos resultados são tão importantes quanto a medição.

### 1.3. Organizações e eventos de avaliação de desempenho

#### Calendário de interesse — 2027

> Anotação complementar de leitura, não retirada do livro de 1991. Datas, locais e situação dos eventos foram preservados das notas originais e não foram verificados; confirmar nos sites oficiais antes de utilizá-los.

| Organização / evento | Data anotada | Local anotado | Área de interesse |
|---|---|---|---|
| ACM SIGMETRICS | 7–10/06 | Atlanta, EUA | Avaliação de desempenho de sistemas computacionais |
| IEEE ISPASS | 9–11/05 | Nova York, EUA | Benchmarking e análise de hardware e software |
| ACM SIGSIM (PADS) | 9–11/06 | — | Simulação e sistemas distribuídos |
| IFIP WG 7.3 / Performance | 4–6/10 | Madri, Espanha | Modelagem e avaliação de desempenho |
| SCS (ANNSIM) | 17–21/05 | Wrocław, Polônia | Modelagem e simulação computacional |
| SIAM (ACDA27) | 22–24/02 | Pittsburgh, EUA | Algoritmos e computação científica |
| INFORMS (sucessora da ORSA e TIMS) | 24–27/10 | Seattle, EUA | Pesquisa operacional e otimização |
| CMG | Sem evento confirmado nas notas | — | Medição e gestão de desempenho |

**Observação pessoal — HPC:** os eventos de maior interesse identificados nas notas são ACM SIGMETRICS, IEEE ISPASS e IFIP Performance.

## Capítulo 2 — Erros comuns e como evitá-los

### 2.1. Erros comuns na avaliação de desempenho

1. **Ausência de objetivos:** antes de iniciar uma análise, é necessário definir o que se deseja descobrir. Sem objetivos claros, os testes podem não contribuir para resolver o problema.
2. **Objetivos tendenciosos:** a avaliação deve comparar alternativas de maneira imparcial, em vez de tentar provar previamente a superioridade de uma delas.
3. **Abordagem não sistemática:** selecionar métricas, parâmetros, fatores e workloads arbitrariamente pode levar a conclusões incorretas.
4. **Não compreender o problema:** entender e delimitar o problema é essencial antes de criar modelos ou executar experimentos.
5. **Métricas incorretas:** escolher métricas relevantes para os serviços avaliados, não apenas aquelas que são fáceis de medir. Por exemplo, MIPS pode ser inadequado para comparar arquiteturas com conjuntos de instruções diferentes.
6. **Workload não representativo:** a carga de trabalho deve representar o uso real que se pretende estudar. Uma escolha inadequada compromete as conclusões.
7. **Técnica inadequada:** selecionar entre medição, simulação e modelagem analítica conforme o problema, evitando aplicar sempre a técnica com a qual se tem mais familiaridade.

#### Checklist para evitar erros

Adaptado do quadro 2.1 de Jain. O objetivo é responder afirmativamente às perguntas ou justificar as limitações identificadas.

- [ ] O sistema está corretamente definido e os objetivos estão claros?
- [ ] Os objetivos foram definidos de maneira imparcial?
- [ ] Todas as etapas da análise foram seguidas sistematicamente?
- [ ] O problema foi compreendido antes da análise?
- [ ] As métricas são relevantes para o problema?
- [ ] O workload é adequado?
- [ ] A técnica de avaliação é apropriada?
- [ ] A lista de parâmetros que afetam o desempenho é suficientemente completa?
- [ ] Os parâmetros relevantes foram considerados na seleção dos fatores a variar?
- [ ] O planejamento experimental é eficiente em termos de tempo e resultados?
- [ ] O nível de detalhe é adequado?
- [ ] Os dados medidos foram apresentados com análise e interpretação?
- [ ] A análise está estatisticamente correta?
- [ ] Foi realizada uma análise de sensibilidade?
- [ ] Pequenos erros nos dados de entrada provocariam mudanças insignificantes nos resultados?
- [ ] Os valores atípicos (*outliers*) das entradas e saídas foram tratados adequadamente?
- [ ] Mudanças futuras no sistema e no workload foram consideradas na modelagem?
- [ ] A variabilidade das entradas foi levada em consideração?
- [ ] A variabilidade dos resultados foi analisada?
- [ ] A análise é fácil de explicar?
- [ ] A apresentação é adequada ao público?
- [ ] Os resultados foram apresentados graficamente sempre que apropriado?
- [ ] As hipóteses e limitações da análise estão documentadas?

### 2.2. Abordagem sistemática para avaliação de desempenho

1. **Definir objetivos e delimitar o sistema.** Identificar o que será estudado, quais componentes fazem parte do sistema e quais estão fora de suas fronteiras. Um sistema não é necessariamente um software: pode ser uma CPU, caso o objetivo seja comparar suas unidades lógico-aritméticas (ALUs).
2. **Listar serviços e resultados possíveis.** Identificar o que o sistema oferece e os possíveis resultados de cada solicitação: execução correta, incorreta ou não execução.
3. **Selecionar métricas.** Escolher critérios para avaliar velocidade, exatidão e disponibilidade dos serviços.
4. **Listar parâmetros.** Identificar características do sistema (hardware e software) e do workload que influenciam o desempenho. A lista pode crescer conforme novos parâmetros sejam descobertos.
5. **Selecionar fatores.** Escolher os parâmetros que serão variados e os valores que assumirão (*levels*). É preferível começar com poucos fatores e níveis, priorizando os mais influentes.
6. **Selecionar a técnica de avaliação.** Escolher medição, simulação ou modelagem analítica conforme as condições do estudo.
7. **Selecionar o workload.** Definir as solicitações e operações que representarão a carga estudada.
8. **Planejar os experimentos.** Definir as combinações de fatores e níveis que serão investigadas.
9. **Analisar os dados.** Interpretar os resultados com técnicas apropriadas.
10. **Apresentar os resultados.** Comunicar as conclusões de maneira compreensível, com gráficos quando úteis.

As etapas podem ser revisitadas conforme novas informações aparecem. A lista de parâmetros deve ser abrangente, mas nem todos precisam ser variados no mesmo experimento: parâmetros mantidos fixos delimitam a validade das conclusões.

#### Estudo de caso — pipes remotos versus RPC

O livro apresenta um planejamento de comparação entre *remote pipes* e *remote procedure calls* (RPC). O sistema é composto pelos serviços de comunicação de dois computadores conectados por uma rede, cliente e servidor. O estudo se concentra em transferências pequenas e grandes, considerando operações corretas.

**Métricas:** critérios utilizados para quantificar o desempenho.

- Tempo de parede por chamada.
- Taxa máxima de chamadas por unidade de tempo (ou tempo de um bloco de chamadas consecutivas).
- Tempo de CPU do cliente por chamada.
- Tempo de CPU do servidor por chamada.
- Bytes transmitidos pela rede por chamada.

**Parâmetros:** características que podem afetar o desempenho.

| Parâmetros do sistema | Parâmetros do workload |
|---|---|
| Velocidade das CPUs local e remota | Intervalo entre chamadas |
| Velocidade e confiabilidade da rede | Número e tamanho dos argumentos e resultados |
| Overhead do sistema operacional na comunicação | Tipo de canal de comunicação |
| — | Outras cargas nas CPUs e na rede |

**Fatores:** subconjunto dos parâmetros que será variado nos experimentos.

| Fator | Níveis |
|---|---|
| Tipo de canal | Pipe remoto ou RPC |
| Velocidade da rede (representada pela localização dos hosts) | Curta ou longa distância |
| Tamanho dos dados enviados | Pequeno ou grande |
| Número de chamadas consecutivas | 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 e 1024 |

- **Técnica de avaliação:** medição dos protótipos existentes e modelagem analítica para verificar a consistência dos resultados.
- **Workload:** programa sintético que gera chamadas, monitora os recursos e registra os resultados. Chamadas vazias permitem estimar o custo do próprio monitoramento e registro.
- **Planejamento experimental:** planejamento fatorial completo com `2 × 2 × 2 × 11 = 88` combinações iniciais.
- **Análise dos dados:** análise de variância (ANOVA) para estimar os efeitos dos três primeiros fatores e regressão para avaliar o efeito do número de chamadas consecutivas.
- **Apresentação:** gráficos dos resultados em função do tamanho do bloco de chamadas.

**Distinção importante:** métricas são o que se mede; parâmetros são características que podem influenciar o resultado; fatores são os parâmetros escolhidos para variar; níveis são os valores de cada fator.

## Capítulo 3 — Seleção de técnicas e métricas

### 3.1. Seleção de uma técnica de avaliação

Existem três técnicas principais: modelagem analítica, simulação e medição.

Se o sistema ainda é apenas um conceito, sem um protótipo ou sistema semelhante disponível, é possível recorrer à modelagem analítica ou à simulação. Quando há um sistema implementado, a medição também se torna uma opção.

#### Tabela 3.1 — Critérios para selecionar uma técnica de avaliação

| Critério | Modelagem analítica | Simulação | Medição |
|---|---|---|---|
| Etapa do sistema | Qualquer | Qualquer | Após o protótipo |
| Tempo necessário | Pequeno | Médio | Variável |
| Ferramentas | Analistas e técnicas matemáticas | Linguagens computacionais | Instrumentação |
| Exatidão | Baixa | Moderada | Variável |
| Avaliação de compromissos (*trade-offs*) | Fácil | Moderada | Difícil |
| Custo | Pequeno | Médio | Alto |
| Capacidade de convencer terceiros | Baixa | Média | Alta |

Esses critérios são tendências gerais apresentadas por Jain, e não garantias universais. Quando o prazo é curto, a modelagem analítica pode ser mais adequada por exigir, em geral, menos tempo.

**Exatidão não é sinônimo de correção das conclusões.** Mesmo resultados numericamente exatos podem ser interpretados de maneira incorreta. A medição também pode ser enganosa se as condições do experimento não representarem o sistema real.

#### Três regras de validação

- Validar resultados de simulação por meio de modelagem analítica ou medição.
- Validar resultados de modelagem analítica por meio de simulação ou medição.
- Validar resultados de medição por meio de simulação ou modelagem analítica.

A ideia é combinar técnicas independentes para aumentar a confiança nos resultados.

### 3.2. Seleção de métricas de desempenho

Primeiro, identificar os serviços do sistema e os resultados possíveis para cada solicitação.

| Resultado do serviço | O que avaliar | Exemplos de métricas |
|---|---|---|
| Executado corretamente | Velocidade e consumo de recursos | Tempo de resposta, throughput e utilização |
| Executado incorretamente | Confiabilidade | Probabilidade ou frequência de erros |
| Não executado | Disponibilidade | Tempo indisponível e probabilidade de falha |

Em sistemas compartilhados, as métricas podem ser:

- **Individuais:** representam a experiência de cada usuário, como seu tempo de resposta ou throughput.
- **Globais:** representam o desempenho do sistema como um todo, como a utilização dos recursos e o throughput agregado.

Em redes de computadores, por exemplo, é importante avaliar ambos os tipos. Maximizar o desempenho global não garante que o desempenho de cada usuário melhore.

Também é importante considerar a variabilidade dos resultados, além de seus valores médios.

### 3.3. Métricas comumente utilizadas

| Métrica | Definição |
|---|---|
| Tempo de resposta | Intervalo entre a solicitação e a resposta. É necessário especificar se o final da medição corresponde ao início ou ao término da resposta. |
| Throughput (vazão) | Quantidade de operações ou solicitações atendidas por unidade de tempo, como transações/s ou operações de ponto flutuante/s. |
| Eficiência | Relação entre o desempenho obtido e uma referência de capacidade. A definição depende do contexto. |
| Utilização | Fração do tempo em que um recurso permanece ocupado, ou fração média usada de um recurso como a memória. |
| Confiabilidade | Relacionada à frequência ou probabilidade de erros e ao tempo médio entre erros. |
| Disponibilidade | Fração do tempo em que o sistema está disponível para atender solicitações. |
| Razão custo/desempenho | Custo para obter determinada capacidade de desempenho sob condições definidas. |

Para recursos que alternam entre ocupado e ocioso, como uma CPU, a utilização pode ser expressa por `U = tempo ocupado / tempo total observado`.

**Observação pessoal — HPC:** a utilização é uma métrica interessante para investigar junto com o tempo de execução. Uma utilização elevada, isoladamente, não comprova eficiência nem indica necessariamente um bom desempenho.

### 3.4. Classificação de métricas conforme sua utilidade

| Classe | Significado | Exemplo |
|---|---|---|
| HB — *Higher is Better* | Quanto maior o valor, melhor. | Throughput |
| LB — *Lower is Better* | Quanto menor o valor, melhor. | Tempo de resposta |
| NB — *Nominal is Best* | Existe um valor ou faixa desejável; extremos são indesejáveis. | Utilização em sistemas compartilhados, quando se busca equilibrar ociosidade e tempo de resposta |

A classificação depende do contexto e dos objetivos da análise. A utilização, por exemplo, não possui um valor ótimo universal.

### 3.5. Definição de requisitos de desempenho

Requisitos inadequados costumam apresentar um ou mais problemas:

1. **Não específicos:** empregam expressões vagas, como "rápido", "baixo" ou "raro", sem valores definidos.
2. **Não mensuráveis:** não permitem verificar objetivamente se o sistema atende ao requisito.
3. **Não aceitáveis:** estabelecem metas insuficientes para atender às necessidades dos usuários.
4. **Não realizáveis:** estabelecem metas que não podem ser atingidas nas condições disponíveis.
5. **Não abrangentes:** deixam de considerar possíveis resultados ou modos de falha.

Jain propõe o modelo **SMART**, com o significado específico utilizado no livro:

| Letra | Termo | Significado |
|---|---|---|
| S | *Specific* | Específico |
| M | *Measurable* | Mensurável |
| A | *Acceptable* | Aceitável |
| R | *Realizable* | Realizável |
| T | *Thorough* | Abrangente |

Os requisitos também devem explicitar os limites de configuração, workload e ambiente em que serão avaliados.

## Capítulo 4 — Tipos de workloads

Uma carga de trabalho representa o conjunto de operações ou solicitações submetidas ao sistema para avaliar seu desempenho. A escolha depende dos serviços e recursos que se deseja investigar.

### 4.2. Misturas de instruções (*instruction mixes*)

Uma mistura de instruções descreve classes de instruções e suas respectivas frequências de utilização. Com esses pesos, é possível calcular um tempo médio ponderado de execução e comparar processadores semelhantes.

Um exemplo histórico é o *Gibson mix*, desenvolvido em 1959, com 13 classes de instruções.

Já no contexto do livro (1991), a técnica apresentava limitações relevantes:

- O tempo de uma instrução depende de fatores como cache, pipeline, modos de endereçamento e valores dos operandos.
- As frequências podem não representar a carga real de interesse.
- O desempenho do processador não representa necessariamente o desempenho do sistema completo, principalmente se o gargalo estiver em outro recurso.

### 4.3. Kernels

Kernels, neste contexto, são pequenos programas ou trechos computacionais que executam operações específicas, como ordenação, busca em árvores, inversão de matrizes e funções recursivas. São uma generalização das misturas de instruções, não o núcleo de um sistema operacional.

Alguns exemplos citados por Jain: *Sieve*, *Puzzle*, busca em árvores, função de Ackermann, inversão de matrizes e ordenação.

São úteis para comparar determinados aspectos de processadores e linguagens. No entanto, muitos kernels não foram derivados de medições de cargas reais e normalmente não exercitam dispositivos de entrada e saída (E/S), não refletindo o desempenho do sistema completo.

### 4.4. Programas sintéticos (*synthetic programs*)

Programas desenvolvidos para gerar cargas controladas, como operações de leitura, escrita, computação, criação de processos e alocação de memória.

**Vantagens:** facilidade de desenvolvimento, portabilidade, automação das medições e repetição dos testes, sem necessidade de dados reais potencialmente confidenciais.

**Limitações:** podem não representar adequadamente acessos à memória e ao disco, a sobreposição entre CPU e E/S ou o comportamento de múltiplos usuários.

### 4.5. Benchmarks de aplicações (*application benchmarks*)

Utilizam um subconjunto de tarefas representativas de uma aplicação real, como sistemas bancários ou de reservas.

Podem exercitar diversos recursos do sistema, incluindo CPU, memória, dispositivos de E/S, redes e bancos de dados. Sua utilidade depende de quão representativas são as tarefas escolhidas para a aplicação em estudo.

### 4.6. Benchmarks populares

*Benchmarking* é a comparação de desempenho de sistemas por meio de medições. Os workloads utilizados nessas medições são chamados de benchmarks.

| Seção | Benchmark | O que avalia | Características e limitações |
|---|---|---|---|
| 4.6.1 | Sieve | Execução do Crivo de Eratóstenes para encontrar números primos | Usado para comparar processadores e linguagens. |
| 4.6.2 | Função de Ackermann | Eficiência de chamadas de procedimentos recursivos | Considera tempo, instruções executadas e espaço de pilha por chamada. |
| 4.6.3 | Whetstone | Operações científicas, principalmente de ponto flutuante | Também contém aritmética inteira, acesso a arrays e chamadas de funções; pode ser influenciado pelo compilador. Resultados em KWIPS. |
| 4.6.4 | LINPACK | Solução de sistemas densos de equações lineares | Intensivo em operações de ponto flutuante, com uso de BLAS. No livro, os resultados são expressos em MFLOPS. |
| 4.6.5 | Dhrystone | Operações inteiras, strings e chamadas de procedimentos | Representa programação de sistemas; não exercita ponto flutuante nem E/S. |
| 4.6.6 | Lawrence Livermore Loops | 24 testes derivados de cálculos científicos | Muitos são vetorizáveis, mas outros não; apresenta diferentes medidas de desempenho em MFLOPS. |
| 4.6.7 | Debit-Credit | Processamento de transações bancárias | Compara custo/desempenho com throughput em TPS e restrições de tempo de resposta. |
| 4.6.8 | SPEC Benchmark Suite | Conjunto de programas de engenharia e ciência | Na versão histórica descrita no livro, concentra-se em CPU, unidade de ponto flutuante e, em parte, memória. |

**Atenção:** os benchmarks descritos são os da edição de 1991. O resultado de um benchmark só caracteriza os serviços e recursos efetivamente exercitados por sua carga; não representa automaticamente todo o desempenho de um sistema.

---

## Referência e notas da revisão

JAIN, Raj. *The Art of Computer Systems Performance Analysis: Techniques for Experimental Design, Measurement, Simulation, and Modeling*. John Wiley & Sons, 1991.

Fonte principal: anotações pessoais (`notas.txt`). Consulta ao PDF fornecido (numeração de páginas do arquivo): capítulo 1, pp. 16–19; capítulo 2, pp. 21–26; capítulo 3, pp. 27–39; capítulo 4, pp. 41–51. A tabela 3.1 está na p. 27 e o checklist 2.1 na p. 23.

Ajustes de revisão: interpretação do *ratio game*, separação do estudo de RPC da metodologia geral, complemento das dez etapas com base no estudo de caso da seção 2.2, definição de níveis, detalhes das métricas, significado de SMART conforme Jain e contextualização histórica dos benchmarks. O checklist foi adaptado para não confundir parâmetros identificados com fatores efetivamente variados. O calendário de 2027 permanece como anotação externa não verificada. As seções não abordadas nas notas, como 4.1, não foram desenvolvidas.
