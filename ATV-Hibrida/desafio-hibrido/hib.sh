#!/bin/bash

#SBATCH --job-name=hib-letters
#SBATCH --nodes=3
#SBATCH --ntasks=6
#SBATCH --ntasks-per-node=2
#SBATCH --cpus-per-task=32
#SBATCH --hint=nomultithread

module load gcc
module load openmpi

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export OMP_PLACES=cores
export OMP_PROC_BIND=close

mpirun -np "$SLURM_NTASKS" \
    --map-by ppr:1:socket:PE="$OMP_NUM_THREADS" \
    --bind-to core \
    --report-bindings \
    ./hib-letters < entradas/grande.txt