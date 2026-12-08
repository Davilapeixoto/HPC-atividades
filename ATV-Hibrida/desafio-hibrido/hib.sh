#!/bin/bash

# nome do job
#SBATCH --job-name=hib-letters

# Solicitação de 3 maquinas
#SBATCH --nodes=3

# Definição de 6 processos MPI
#SBATCH --ntasks=6

# Definição de 2 processos MPI por nó
#SBATCH --ntasks-per-node=2

# Reserva 32 CPUs para cada processo MPI
#SBATCH --cpus-per-task=32

# Utiliza uma CPU logica por nucleo fisico
#SBATCH --hint=nomultithread

# Carrega o compilador GCC
module load gcc

# Carrega o Open MPI
module load openmpi

# Define 32 threads OpenMP por processo MPI
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

# Define os núcleos físicos como unidades de afinidade
export OMP_PLACES=cores

# Vincula as threads a núcleos próximos
export OMP_PROC_BIND=close

# -np: define a quantidade total de processos MPI
# --map-by: distribui um processo por socket, com 32 núcleos
# --bind-to: vincula os processos aos núcleos atribuídos
# --report-bindings: exibe a afinidade dos processos
# Executa o programa utilizando a entrada grande
mpirun -np "$SLURM_NTASKS" \
    --map-by ppr:1:socket:PE="$OMP_NUM_THREADS" \
    --bind-to core \
    --report-bindings \
    ./hib-letters < entradas/grande.txt

# Total de processos MPI: 6
# Total de threads OpenMP: 192

# Para executar em apenas um nó:
# Apenas alterar --nodes para 1 e --ntasks para 2.
# Total: 2 processos MPI e 64 threads OpenMP.