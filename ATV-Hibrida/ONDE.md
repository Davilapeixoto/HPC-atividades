### Binding padrão

```text
=== padrao ===
Nativo:
  Rank 0: 4 thread(s)
    Threads 0,1,2,3: CPUs {0,1}
  Rank 1: 4 thread(s)
    Threads 0,1,2,3: CPUs {2,3}
Docker:
  Rank 0: 4 thread(s)
    Threads 0,1,2,3: CPUs {0,1}
  Rank 1: 4 thread(s)
    Threads 0,1,2,3: CPUs {2,3}
```

Cada processo ficou restrito a um núcleo físico, fazendo suas quatro threads disputarem os recursos desse núcleo.

### Binding correto

```text
=== correto ===
Nativo:
  Rank 0: 4 thread(s)
    Threads 0,1,2,3: CPUs {0,1,2,3,4,5,6,7}
  Rank 1: 4 thread(s)
    Threads 0,1,2,3: CPUs {8,9,10,11,12,13,14,15}
Docker:
  Rank 0: 4 thread(s)
    Threads 0,1,2,3: CPUs {0,1,2,3,4,5,6,7}
  Rank 1: 4 thread(s)
    Threads 0,1,2,3: CPUs {8,9,10,11,12,13,14,15}
```

Cada processo recebeu quatro núcleos físicos distintos. As threads podem circular entre os núcleos atribuídos ao seu processo.

### Sem binding

```text
=== sem_binding ===
Nativo:
  Rank 0: 4 thread(s)
    Threads 0,1,2,3: CPUs {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}
  Rank 1: 4 thread(s)
    Threads 0,1,2,3: CPUs {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}
Docker:
  Rank 0: 4 thread(s)
    Threads 0,1,2,3: CPUs {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}
  Rank 1: 4 thread(s)
    Threads 0,1,2,3: CPUs {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}
```

Os processos podem utilizar todas as CPUs lógicas, deixando a distribuição das threads a cargo do sistema operacional.

### Close

```text
=== close ===
Nativo:
  Rank 0: 4 thread(s)
    Threads 0: CPUs {0,1}
    Threads 1: CPUs {2,3}
    Threads 2: CPUs {4,5}
    Threads 3: CPUs {6,7}
Docker:
  Rank 0: 4 thread(s)
    Threads 0: CPUs {0,1}
    Threads 1: CPUs {2,3}
    Threads 2: CPUs {4,5}
    Threads 3: CPUs {6,7}
```

As quatro threads ficaram vinculadas a quatro núcleos consecutivos.

### Spread

```text
=== spread ===
Nativo:
  Rank 0: 4 thread(s)
    Threads 0: CPUs {0,1}
    Threads 1: CPUs {4,5}
    Threads 2: CPUs {8,9}
    Threads 3: CPUs {12,13}
Docker:
  Rank 0: 4 thread(s)
    Threads 0: CPUs {0,1}
    Threads 1: CPUs {4,5}
    Threads 2: CPUs {8,9}
    Threads 3: CPUs {12,13}
```

As quatro threads ficaram distribuídas entre os oito núcleos físicos disponíveis.

### Sem OMP_NUM_THREADS

```text
=== sem_omp_num_threads ===
Nativo:
  Rank 0: 2 thread(s)
    Threads 0,1: CPUs {0,1}
  Rank 1: 2 thread(s)
    Threads 0,1: CPUs {2,3}
Docker:
  Rank 0: 2 thread(s)
    Threads 0,1: CPUs {0,1}
  Rank 1: 2 thread(s)
    Threads 0,1: CPUs {2,3}
```

Cada processo criou duas threads, correspondentes às duas CPUs lógicas disponíveis em sua máscara de afinidade.

### Sem OMP_NUM_THREADS — execução direta

```text
=== sem_omp_num_threads_direto ===
Nativo:
  Rank 0: 16 thread(s)
    Threads 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15: CPUs {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}
Docker:
  Rank 0: 16 thread(s)
    Threads 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15: CPUs {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}
```

Na execução direta, o processo teve acesso às 16 CPUs lógicas e criou 16 threads.

### Quatro processos de uma thread

```text
=== quatro_processos ===
Nativo:
  Rank 0: 1 thread(s)
    Threads 0: CPUs {0,1}
  Rank 1: 1 thread(s)
    Threads 0: CPUs {2,3}
  Rank 2: 1 thread(s)
    Threads 0: CPUs {4,5}
  Rank 3: 1 thread(s)
    Threads 0: CPUs {6,7}
Docker:
  Rank 0: 1 thread(s)
    Threads 0: CPUs {0,1}
  Rank 1: 1 thread(s)
    Threads 0: CPUs {0,1}
  Rank 2: 1 thread(s)
    Threads 0: CPUs {0,1}
  Rank 3: 1 thread(s)
    Threads 0: CPUs {0,1}
Máscaras por rank/thread diferentes
```

No ambiente nativo, cada processo recebeu um núcleo diferente. No Docker, todos os processos ficaram vinculados ao mesmo núcleo físico.

### Binding utilizado no benchmark

```text
=== binding_benchmark ===
Nativo:
  Rank 0: 4 thread(s)
    Threads 0: CPUs {0,1}
    Threads 1: CPUs {2,3}
    Threads 2: CPUs {4,5}
    Threads 3: CPUs {6,7}
  Rank 1: 4 thread(s)
    Threads 0: CPUs {8,9}
    Threads 1: CPUs {10,11}
    Threads 2: CPUs {12,13}
    Threads 3: CPUs {14,15}
Docker:
  Rank 0: 4 thread(s)
    Threads 0: CPUs {0,1}
    Threads 1: CPUs {2,3}
    Threads 2: CPUs {4,5}
    Threads 3: CPUs {6,7}
  Rank 1: 4 thread(s)
    Threads 0: CPUs {8,9}
    Threads 1: CPUs {10,11}
    Threads 2: CPUs {12,13}
    Threads 3: CPUs {14,15}
```

Cada thread ficou vinculada a um núcleo físico diferente, utilizando corretamente os oito núcleos disponíveis.
