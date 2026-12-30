/* onde.c: cada thread de cada rank diz em que CPU está e em quais pode rodar (Formação HPC, CESAR).
   Compilar: mpicc -fopenmp onde.c -o onde */
#define _GNU_SOURCE
#include <mpi.h>
#include <omp.h>
#include <sched.h>
#include <stdio.h>
#include <unistd.h>

/* escreve a máscara como lista: "0,1,2" */
static void lista_cpus(const cpu_set_t *m, char *s, size_t n)
{
    size_t k = 0; s[0] = '\0';
    for (int c = 0; c < CPU_SETSIZE && k + 6 < n; c++)
        if (CPU_ISSET(c, m)) k += snprintf(s + k, n - k, k ? ",%d" : "%d", c);
}

int main(int argc, char *argv[])
{
    int nivel, rank;
    MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &nivel);
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    char maq[64]; gethostname(maq, sizeof maq);

#pragma omp parallel
{
    cpu_set_t m;
    sched_getaffinity(0, sizeof m, &m);   /* onde esta thread PODE rodar */
    int cpu = sched_getcpu();             /* onde ela está AGORA */
    char pode[1024];
    lista_cpus(&m, pode, sizeof pode);
    #pragma omp critical
    printf("%s rank %d thread %d/%d  cpu %2d  pode {%s}\n", maq, rank,
           omp_get_thread_num(), omp_get_num_threads(), cpu, pode);
}
    MPI_Finalize();
    return 0;
}
