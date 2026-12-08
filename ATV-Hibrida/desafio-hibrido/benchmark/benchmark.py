#!/usr/bin/env python3
"""Benchmark híbrido MPI + OpenMP, nativo e Docker. Execute na raiz da atividade, fora do Docker."""
import argparse
import csv
import os
import re
import shlex
import shutil
import statistics as stats
import subprocess
import sys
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
    ap.add_argument('--imagem', default='desafio-hibrido:latest', help='Imagem Docker do desafio')
    ap.add_argument('--build', action='store_true', help='Reconstrói a imagem Docker antes de medir')
    ap.add_argument('--modo', choices=['ambos','nativo','docker'], default='ambos')
    ap.add_argument('--output', type=Path, default=Path('resultados'))
    # Opções internas usadas para executar o mesmo código de medição nos dois ambientes.
    ap.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('--ambiente', choices=['nativo','container'], help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.repeticoes < 5 or args.aquecimentos < 0 or args.timeout < 1:
        ap.error('Repetições >= 5, aquecimentos >= 0 e timeout positivo.')
    if not args.worker:
        if Path('/.dockerenv').exists() or Path('/run/.containerenv').exists():
            ap.error('Execute fora do Docker para medir os dois ambientes.')
        return coordenar(args, ap)
    return medir_ambiente(args, ap)


def medir_ambiente(args, ap):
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
    env = dict(os.environ, LC_ALL='C', OMP_DYNAMIC='FALSE', HWLOC_COMPONENTS='-gl')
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
        f.write(f'Ambiente: {ambiente}\nNúcleos físicos usados: {fisicos}\nCPUs lógicas acessíveis: {logicos}\nRepetições: {args.repeticoes}\nAquecimentos: {args.aquecimentos}\nExecutáveis recompilados pelo coordenador; comandos em compilacao.txt.\n')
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


def argumentos_worker(args, ambiente, output):
    cmd = ['--worker', '--ambiente', ambiente, '--output', str(output),
           '--repeticoes', str(args.repeticoes), '--timeout', str(args.timeout),
           '--aquecimentos', str(args.aquecimentos), '--entradas', *args.entradas]
    if args.fisicos is not None:
        cmd += ['--fisicos', str(args.fisicos)]
    return cmd


def rodar(cmd, log=None, **kwargs):
    print('$ ' + shlex.join(map(str, cmd)), flush=True)
    if log is None:
        subprocess.run(cmd, check=True, **kwargs)
    else:
        with log.open('w', encoding='utf-8') as f:
            f.write('$ ' + shlex.join(map(str, cmd)) + '\n'); f.flush()
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, check=True, **kwargs)


def benchmark_docker(args, root, destino, script):
    # Usa a imagem existente como ambiente de compilação. Os fontes e entradas
    # são os mesmos do host, montados somente para leitura. Os executáveis
    # nativos nunca são reaproveitados dentro do Docker.
    if args.build:
        rodar(['docker', 'build', '-t', args.imagem, str(root)])
    rodar(['docker', 'image', 'inspect', '--format', '{{.Id}}', args.imagem],
          destino/'imagem.txt')
    work = '/tmp/hpc-benchmark'
    cmd = ['docker', 'create', '--mount', f'type=bind,source={root},target=/fonte,readonly',
           '--mount', f'type=bind,source={script},target=/tmp/benchmark-worker.py,readonly',
           '--workdir', '/tmp', args.imagem, 'bash', '-c',
           'set -eu; mkdir -p /tmp/hpc-benchmark/resultados; '
           'cd /tmp/hpc-benchmark; '
           'cp /fonte/Makefile /fonte/*.c /fonte/entradas.sha256 .; '
           'ln -s /fonte/entradas entradas; '
           'make -B letters hib-letters > resultados/compilacao.txt 2>&1 '
           '|| { cat resultados/compilacao.txt >&2; exit 1; }; '
           'python3 -u /tmp/benchmark-worker.py "$@"', '_',
           *argumentos_worker(args, 'container', work+'/resultados')]
    cid = subprocess.check_output(cmd, text=True).strip()
    try:
        try:
            rodar(['docker', 'start', '-a', cid])
        finally:
            # Recupera também logs parciais caso uma medição falhe.
            rodar(['docker', 'cp', cid+':'+work+'/resultados/.', str(destino)])
    finally:
        subprocess.run(['docker', 'rm', '-f', cid], check=False, stdout=subprocess.DEVNULL)


def comparar(out):
    def ler(p):
        with p.open(newline='', encoding='utf-8') as f:
            return {(r['entrada'],r['versao'],r['processos'],r['threads'],r['binding']):r
                    for r in csv.DictReader(f)}
    nativo = ler(out/'nativo'/'resumo.csv')
    docker = ler(out/'docker'/'resumo.csv')
    linhas = []
    for chave, n in nativo.items():
        d = docker.get(chave)
        if d is None:
            continue
        tn, td = float(n['total_mediana_s']), float(d['total_mediana_s'])
        linhas.append(dict(zip(('entrada','versao','processos','threads','binding'), chave),
                           nativo_s=tn, docker_s=td, docker_div_nativo=round(td/tn,6),
                           variacao_docker_pct=round(100*(td/tn-1),4),
                           speedup_nativo=n['speedup'], speedup_docker=d['speedup'],
                           eficiencia_nativo_pct=n['eficiencia_pct'], eficiencia_docker_pct=d['eficiencia_pct']))
    if linhas:
        csv_write(out/'comparacao.csv', linhas)
    if set(nativo) != set(docker):
        print('ATENÇÃO: configurações diferentes; comparacao.csv contém apenas as linhas em comum.',
              file=sys.stderr, flush=True)


def coordenar(args, ap):
    root = Path.cwd().resolve()
    script = Path(__file__).resolve()
    if not all((root/p).is_file() for p in ('Makefile','letters.c','hib-letters.c','entradas.sha256')):
        ap.error('Execute na raiz do desafio-hibrido.')
    if args.modo in ('ambos','docker') and not shutil.which('docker'):
        ap.error('Docker não encontrado.')
    if args.modo in ('ambos','nativo') and not shutil.which('mpirun'):
        ap.error('mpirun nativo não encontrado.')
    out = args.output.resolve()
    ambientes = ['nativo','docker'] if args.modo == 'ambos' else [args.modo]
    out.mkdir(parents=True, exist_ok=True)
    print(f'Resultados desta execução: {out}', flush=True)
    if not all((root/'entradas'/f'{n}.txt').is_file() for n in ('pequena','media','grande')):
        rodar(['make','entradas'], out/'entradas_geracao.txt')
    rodar(['sha256sum','-c','entradas.sha256'], out/'entradas_sha256.txt')
    # Invalida comparações anteriores para não misturar medições de execuções diferentes.
    for nome in ('comparacao.csv', 'comparacao.txt'):
        (out/nome).unlink(missing_ok=True)
    falhas = []
    for ambiente in ambientes:
        destino = out/ambiente
        destino.mkdir(parents=True, exist_ok=True)
        # Sobrescreve apenas os arquivos gerados pelo benchmark.
        for nome in ('compilacao.txt', 'ambiente.txt', 'resumo.csv', 'tempos_brutos.csv', 'imagem.txt', 'falha.txt'):
            (destino/nome).unlink(missing_ok=True)
        print(f'\n=== Benchmark {ambiente} ===', flush=True)
        try:
            if ambiente == 'nativo':
                rodar(['make','-B','letters','hib-letters'], destino/'compilacao.txt')
                rodar([sys.executable, '-u', str(script), *argumentos_worker(args,'nativo',destino)])
            else:
                benchmark_docker(args,root,destino,script)
        except (OSError, subprocess.SubprocessError) as exc:
            falhas.append(f'{ambiente}: {exc}')
            (destino/'falha.txt').write_text(str(exc)+'\n',encoding='utf-8')
            print(f'FALHA: {falhas[-1]}',file=sys.stderr,flush=True)
    if args.modo == 'ambos' and not falhas:
        comparar(out)
    print(f'\nResultados: {out}', flush=True)
    if falhas:
        print('Ambientes com falha: '+'; '.join(falhas),file=sys.stderr)
        return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
