#!/usr/bin/env python3
"""Benchmark híbrido MPI + OpenMP. Execute na raiz da atividade."""
import argparse
import csv
import os
import re
import shlex
import shutil
import statistics as stats
import subprocess
from pathlib import Path

NUM = r'([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?\d+)?)'
TEMPO = re.compile(r'Execution time\s+' + NUM + r'\s*s', re.I)
FASES = re.compile(r'Phases\s+' + NUM + r'\s+' + NUM + r'\s+' + NUM + r'\s*s', re.I)


def cpus_disponiveis():
    permitidas = os.sched_getaffinity(0)
    nucleos = set()
    try:
        for cpu in permitidas:
            topo = Path(f'/sys/devices/system/cpu/cpu{cpu}/topology')
            socket = int((topo/'physical_package_id').read_text())
            core = int((topo/'core_id').read_text())
            if socket < 0 or core < 0:
                raise ValueError('topologia desconhecida')
            nucleos.add((socket, core))
    except (OSError, ValueError):
        nucleos.clear()
    return len(nucleos) or None, len(permitidas)


def csv_write(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def comando_entrada(cmd, arquivo):
    # Evita o encaminhamento de stdin pelo mpirun. Cada rank abre o arquivo
    # localmente; apenas o rank 0 efetivamente lê a entrada em hib-letters.c.
    if cmd[0] == 'mpirun':
        return [*cmd[:-1], 'bash', '-c', 'exec "$1" < "$2"',
                '_', cmd[-1], str(arquivo)]
    return cmd


def executar(cmd, arquivo, env, timeout):
    real = comando_entrada(cmd, arquivo)
    if cmd[0] == 'mpirun':
        r = subprocess.run(real, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, env=env, timeout=timeout)
    else:
        with arquivo.open('rb') as f:
            r = subprocess.run(real, stdin=f, stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE, env=env, timeout=timeout)
    stderr = r.stderr.decode(errors='replace')
    if r.returncode:
        raise RuntimeError(f'Falha ({r.returncode}): {shlex.join(real)}\n{stderr}')
    return stderr


def medir(stderr):
    total = TEMPO.search(stderr)
    fases = FASES.search(stderr)
    return (float(total[1]) if total else None,
            tuple(map(float, fases.groups())) if fases else (None, None, None))


def configuracao(v, p, t, binding, env, serial, hibrido):
    e = dict(env, OMP_NUM_THREADS=str(t))
    if v == 'serial':
        return [str(serial)], e
    cmd = ['mpirun', '-np', str(p), '--report-bindings', '--stdin', 'none']
    if binding == 'correto':
        e.update(OMP_PLACES='cores', OMP_PROC_BIND='close')
        cmd += ['--map-by', f'slot:PE={t}']
    return cmd + [str(hibrido)], e


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repeticoes', type=int, default=5)
    ap.add_argument('--fisicos', type=int, help='Substitui a detecção de núcleos físicos disponíveis')
    ap.add_argument('--entradas', nargs='+', choices=['pequena','media','grande'], default=['grande'])
    ap.add_argument('--timeout', type=int, default=300)
    ap.add_argument('--aquecimentos', type=int, default=0)
    ap.add_argument('--ambiente', choices=['nativo','container'])
    ap.add_argument('--output', type=Path, default=Path('resultados'))
    args = ap.parse_args()

    fisicos_detectados, logicos = cpus_disponiveis()
    fisicos = args.fisicos if args.fisicos is not None else fisicos_detectados
    if fisicos is None:
        ap.error('Não foi possível detectar núcleos físicos. Consulte lscpu e informe --fisicos N.')
    if not (2 <= fisicos <= logicos) or (fisicos_detectados is not None and fisicos > fisicos_detectados):
        ap.error('Informe pelo menos 2 núcleos físicos e não ultrapasse os núcleos disponíveis.')
    if args.repeticoes < 5 or args.aquecimentos < 0 or args.timeout < 1:
        ap.error('Repetições >= 5, aquecimentos >= 0 e timeout positivo.')
    if not shutil.which('mpirun'):
        ap.error('mpirun não encontrado neste ambiente.')

    root = Path.cwd()
    serial = root/'letters'
    hibrido = root/'hib-letters'
    for exe in (serial, hibrido):
        if not exe.is_file() or not os.access(exe, os.X_OK):
            ap.error(f'Executável não encontrado ou sem permissão: {exe}. Execute make.')
    entradas = list(dict.fromkeys(args.entradas))
    arquivos = {nome:root/'entradas'/f'{nome}.txt' for nome in entradas}
    for arquivo in arquivos.values():
        if not arquivo.is_file() or arquivo.stat().st_size == 0:
            ap.error(f'Entrada ausente ou vazia: {arquivo}. Execute make entradas.')

    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, LC_ALL='C', OMP_DYNAMIC='FALSE')
    for nome in ('OMP_PLACES','OMP_PROC_BIND','GOMP_CPU_AFFINITY','OMP_THREAD_LIMIT'):
        env.pop(nome, None)
    ambiente = args.ambiente or ('container' if Path('/.dockerenv').exists() or Path('/run/.containerenv').exists() or os.getenv('APPTAINER_CONTAINER') or os.getenv('SINGULARITY_CONTAINER') else 'nativo')

    configs = [('serial',1,1,'serial')]
    configs += [('hibrido',p,fisicos//p,'correto') for p in range(1,fisicos+1) if fisicos%p == 0]
    configs.append(('hibrido',2,fisicos//2,'padrao'))
    print(f'CPU: {fisicos} núcleos físicos, {logicos} CPUs lógicas acessíveis.', flush=True)
    if fisicos % 2:
        print('Número ímpar de núcleos: binding padrão usa 2 processos com n//2 threads.', flush=True)

    for nome in ('resumo.csv','tempos_brutos.csv'):
        (out/nome).unlink(missing_ok=True)
    with (out/'ambiente.txt').open('w', encoding='utf-8') as f:
        f.write(f'Ambiente: {ambiente}\nNúcleos físicos usados: {fisicos}\nCPUs lógicas acessíveis: {logicos}\nRepetições: {args.repeticoes}\nAquecimentos: {args.aquecimentos}\nExecutáveis pré-compilados; flags de compilação não verificadas.\n')
        for v,p,t,binding in configs:
            cmd,e = configuracao(v,p,t,binding,env,serial,hibrido)
            variaveis = ' '.join(f'{k}={e.get(k,"(não definido)")}' for k in ('OMP_NUM_THREADS','OMP_PLACES','OMP_PROC_BIND','OMP_DYNAMIC'))
            f.write(f'\n{v} {p}x{t} {binding}: {variaveis}\n')
            for arquivo in arquivos.values():
                real = comando_entrada(cmd, arquivo)
                redir = ' < ' + shlex.quote(str(arquivo)) if v == 'serial' else ' < /dev/null'
                f.write(f'$ {shlex.join(real)}{redir}\n')
        for cmd in [['lscpu'],['gcc','--version'],['mpicc','--showme'],['mpirun','--version']]:
            f.write('\n$ '+shlex.join(cmd)+'\n'); f.flush()
            try:
                subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env, timeout=args.timeout)
            except (OSError, subprocess.TimeoutExpired) as exc:
                f.write(f'Comando indisponível: {exc}\n')
        for nome in ('/sys/fs/cgroup/cpu.max','/sys/fs/cgroup/cpuset.cpus.effective'):
            path = Path(nome)
            if path.is_file():
                f.write(f'\n{nome}: {path.read_text().strip()}\n')

    dados = []
    for entrada in entradas:
        arquivo = arquivos[entrada]
        for v,p,t,binding in configs:
            cmd,e = configuracao(v,p,t,binding,env,serial,hibrido)
            for rep in range(1-args.aquecimentos,args.repeticoes+1):
                stderr = executar(cmd,arquivo,e,args.timeout)
                total,(d,c,b) = medir(stderr)
                if total is None or total <= 0 or (v=='hibrido' and d is None):
                    raise RuntimeError(f'Tempos ausentes ou inválidos: {entrada} {v} {p}x{t} {binding}\n{stderr}')
                if v=='serial':
                    c=total
                if rep==1 and v=='hibrido':
                    with (out/'ambiente.txt').open('a',encoding='utf-8') as f:
                        f.write(f'\nBinding observado: {entrada} {p}x{t} {binding}\n{stderr}\n')
                print(f'{entrada:7} {v:8} {p:2}x{t:<2} {binding:7} | {rep}/{args.repeticoes} | {total:.6f}s',flush=True)
                if rep>0:
                    dados.append(dict(entrada=entrada,bytes=arquivo.stat().st_size,versao=v,processos=p,threads=t,trabalhadores=p*t,binding=binding,repeticao=rep,distribuir_s=d,contar_s=c,combinar_s=b,total_s=total,omp_num_threads=t,omp_places=e.get('OMP_PLACES',''),omp_proc_bind=e.get('OMP_PROC_BIND',''),mpi_args=shlex.join(cmd[1:-1]) if v=='hibrido' else ''))
                    csv_write(out/'tempos_brutos.csv',dados)

    resumo=[]
    for entrada in entradas:
        ref=stats.median(x['total_s'] for x in dados if x['entrada']==entrada and x['versao']=='serial')
        for v,p,t,binding in configs:
            grupo=[x for x in dados if (x['entrada'],x['versao'],x['processos'],x['threads'],x['binding'])==(entrada,v,p,t,binding)]
            def med(chave):
                vals=[x[chave] for x in grupo if x[chave] is not None]
                return round(stats.median(vals),9) if vals else None
            total=stats.median(x['total_s'] for x in grupo)
            sp=ref/total
            resumo.append(dict(entrada=entrada,versao=v,processos=p,threads=t,trabalhadores=p*t,binding=binding,repeticoes=len(grupo),distribuir_mediana_s=med('distribuir_s'),contar_mediana_s=med('contar_s'),combinar_mediana_s=med('combinar_s'),total_mediana_s=round(total,9),total_desvio_padrao_s=round(stats.stdev(x['total_s'] for x in grupo),9),speedup=round(sp,6),eficiencia_pct=round(100*sp/(p*t),4)))
    csv_write(out/'resumo.csv',resumo)
    for row in resumo:
        print(f"{row['entrada']:7} {row['versao']:8} {row['processos']:2}x{row['threads']:<2} {row['binding']:7} T={row['total_mediana_s']:.6f}s S={row['speedup']:.3f} E={row['eficiencia_pct']:.2f}%")
    print(f'\nResultados: {out}')


if __name__=='__main__':
    main()
