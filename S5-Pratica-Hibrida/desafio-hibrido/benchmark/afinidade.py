#!/usr/bin/env python3
"""Testes de afinidade MPI + OpenMP. Execute na raiz do projeto, FORA do Docker."""
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

# O mesmo código de detecção é executado nos dois ambientes.
TOPOLOGIA = '''
import os, json
from pathlib import Path
cpus = sorted(os.sched_getaffinity(0))
cores = set()
for cpu in cpus:
    topo = Path(f'/sys/devices/system/cpu/cpu{cpu}/topology')
    socket = int((topo/'physical_package_id').read_text())
    core = int((topo/'core_id').read_text())
    if socket < 0 or core < 0:
        raise RuntimeError('Topologia indisponível')
    cores.add((socket, core))
print(json.dumps({'fisicos': len(cores), 'logicos': len(cpus), 'cpus': cpus}))
'''

LIMPAR = ['env', '-u', 'OMP_NUM_THREADS', '-u', 'OMP_PLACES',
          '-u', 'OMP_PROC_BIND', '-u', 'GOMP_CPU_AFFINITY',
          '-u', 'OMP_DYNAMIC', '-u', 'OMP_THREAD_LIMIT',
          'LC_ALL=C', 'HWLOC_COMPONENTS=-gl']


def executar(cmd, timeout):
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors='replace',
                           timeout=timeout)
        return r.returncode, r.stdout
    except subprocess.TimeoutExpired as e:
        saida = e.stdout or ''
        if isinstance(saida, bytes):
            saida = saida.decode(errors='replace')
        return 124, saida + '\nTempo limite excedido.\n'
    except OSError as e:
        return 127, str(e) + '\n'


def salvar(pasta, nome, cmd, timeout):
    codigo, saida = executar(cmd, timeout)
    caminho = pasta / f'{nome}.txt'
    caminho.write_text(f'$ {shlex.join(cmd)}\n\n{saida}\nCódigo de saída: {codigo}\n',
                       encoding='utf-8')
    print(f'{pasta.name}/{nome}: {"OK" if codigo == 0 else "FALHA"}', flush=True)
    return codigo, saida


def mpi(p, t=None, flags=(), politica=None):
    cmd = LIMPAR.copy()
    if t is not None:
        cmd.append(f'OMP_NUM_THREADS={t}')
    if politica is not None:
        cmd += ['OMP_PLACES=cores', f'OMP_PROC_BIND={politica}']
    return cmd + ['mpirun', '-np', str(p), *flags, '--report-bindings', './onde']


def testes(n):
    t = n // 2
    return {
        'padrao': mpi(2, t),
        'correto': mpi(2, t, ['--map-by', f'slot:PE={t}']),
        'sem_binding': mpi(2, t, ['--bind-to', 'none']),
        'close': mpi(1, t, ['--map-by', f'slot:PE={n}'], 'close'),
        'spread': mpi(1, t, ['--map-by', f'slot:PE={n}'], 'spread'),
        'sem_omp_num_threads': mpi(2),
        'sem_omp_num_threads_direto': LIMPAR + ['./onde'],
        'quatro_processos': mpi(4, 1, politica='close'),
        'binding_benchmark': mpi(2, t, ['--map-by', f'slot:PE={t}'], 'close'),
    }


LINHA = re.compile(r'rank\s+(\d+)\s+thread\s+(\d+)/(\d+)\s+cpu\s+\d+\s+pode\s*\{([^}]*)\}')


def mascaras(saida):
    """Agrupa máscaras de CPUs permitidas por rank, sem depender da ordem das linhas."""
    ranks = {}
    for r, thread, total, cpus in LINHA.findall(saida):
        conjunto = tuple(sorted(int(x.strip()) for x in cpus.split(',') if x.strip()))
        rank = ranks.setdefault(int(r), {})
        rank[int(thread)] = (int(total), conjunto)
    # Rejeita saídas incompletas antes de comparar.
    for threads in ranks.values():
        totais = {total for total, _ in threads.values()}
        if len(totais) != 1 or set(threads) != set(range(next(iter(totais)))):
            return {}
    return ranks


def descrever(ranks):
    linhas = []
    for r, threads in sorted(ranks.items()):
        grupos = {}
        for t, (_, cpus) in sorted(threads.items()):
            grupos.setdefault(cpus, []).append(t)
        linhas.append(f'  Rank {r}: {len(threads)} thread(s)')
        for cpus, ts in grupos.items():
            linhas.append(f'    Threads {",".join(map(str, ts))}: CPUs {{{",".join(map(str, cpus))}}}')
    return '\n'.join(linhas) or '  Nenhuma saída completa do onde.'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--imagem', default='hpc-hibrido', help='Nome da imagem Docker já construída')
    ap.add_argument('--build', action='store_true', help='Reconstrói a imagem com o Dockerfile antes dos testes')
    ap.add_argument('--output', type=Path, default=Path('resultados/afinidade'))
    ap.add_argument('--timeout', type=int, default=120)
    args = ap.parse_args()
    if args.timeout < 1:
        ap.error('Timeout deve ser positivo.')
    if Path('/.dockerenv').exists():
        ap.error('Execute este script fora do Docker, no terminal do Linux nativo.')
    if not Path('onde.c').is_file() or not Path('Makefile').is_file():
        ap.error('Execute na raiz da atividade, onde estão onde.c e Makefile.')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    pastas = {a: out/a for a in ('nativo', 'docker')}
    for pasta in pastas.values():
        pasta.mkdir(exist_ok=True)
    prefixos = {'nativo': [], 'docker': ['docker', 'run', '--rm', '-w', '/app', args.imagem]}
    disponiveis = {}
    falhas = []
    resultados = {}

    for ambiente, prefixo in prefixos.items():
        pasta = pastas[ambiente]
        if ambiente == 'nativo':
            codigo, _ = salvar(pasta, 'compilacao', ['make', '-B', 'onde'], args.timeout)
        elif args.build:
            codigo, _ = salvar(pasta, 'build', ['docker', 'build', '-t', args.imagem, '.'], max(900, args.timeout))
        else:
            codigo, _ = salvar(pasta, 'imagem', ['docker', 'image', 'inspect', '--format', '{{.Id}}', args.imagem], args.timeout)
        if codigo:
            falhas.append(f'{ambiente}: preparação falhou')
            continue
        if ambiente == 'docker':
            codigo, _ = salvar(pasta, 'executavel', prefixo + ['test', '-x', './onde'], args.timeout)
            if codigo:
                falhas.append('docker: onde não encontrado; reconstrua a imagem com make onde no Dockerfile')
                continue
        codigo, saida = salvar(pasta, 'topologia', prefixo + ['python3', '-c', TOPOLOGIA], args.timeout)
        if codigo:
            falhas.append(f'{ambiente}: detecção de CPUs falhou')
            continue
        try:
            topo = json.loads(saida.strip().splitlines()[-1])
            n = int(topo['fisicos'])
            if n < 2:
                raise ValueError('São necessários pelo menos 2 núcleos físicos')
        except (ValueError, KeyError, IndexError) as e:
            falhas.append(f'{ambiente}: topologia inválida ({e})')
            continue
        disponiveis[ambiente] = topo
        print(f'{ambiente}: {n} núcleos físicos, {topo["logicos"]} CPUs lógicas', flush=True)
        for nome, cmd in [('lscpu', ['lscpu']), ('mpi_versao', ['mpirun', '--version']),
                          ('gcc_versao', ['gcc', '--version'])]:
            salvar(pasta, nome, prefixo + cmd, args.timeout)
        for nome, cmd in testes(n).items():
            if nome == 'quatro_processos' and n < 4:
                falhas.append(f'{ambiente}/{nome}: menos de 4 núcleos físicos; teste não executado')
                continue
            codigo, saida = salvar(pasta, nome, prefixo + cmd, args.timeout)
            if codigo:
                falhas.append(f'{ambiente}/{nome}: código {codigo}')
            else:
                dados = mascaras(saida)
                if not dados:
                    falhas.append(f'{ambiente}/{nome}: saída do onde não reconhecida ou incompleta')
                else:
                    resultados[ambiente, nome] = dados

    # Para a comparação direta, use a mesma configuração nos dois ambientes.
    nome = 'correto'
    if len(disponiveis) == 2:
        ns = [x['fisicos'] for x in disponiveis.values()]
        if ns[0] != ns[1]:
            nome = 'comparacao_comum'
            t = min(ns) // 2
            for ambiente, prefixo in prefixos.items():
                codigo, saida = salvar(pastas[ambiente], nome, prefixo + mpi(2, t, ['--map-by', f'slot:PE={t}']), args.timeout)
                dados = mascaras(saida) if codigo == 0 else {}
                if dados:
                    resultados[ambiente, nome] = dados
                else:
                    falhas.append(f'{ambiente}/{nome}: comparação comum falhou')

    linhas = ['Comparação nativo x Docker — máscaras efetivas do onde',
              'CPUs indicam IDs lógicos; a CPU instantânea e a ordem das linhas não são comparadas.',
              'Os relatórios completos do MPI estão nas saídas individuais.']
    for ambiente, topo in disponiveis.items():
        linhas.append(f'{ambiente}: {topo["fisicos"]} físicos, {topo["logicos"]} lógicos; CPUs {topo["cpus"]}')
    for teste in list(testes(2)) + ([nome] if nome != 'correto' else []):
        a = resultados.get(('nativo', teste))
        b = resultados.get(('docker', teste))
        linhas += [f'\n=== {teste} ===', 'Nativo:', descrever(a or {}), 'Docker:', descrever(b or {})]
        if not a or not b:
            status = 'INCONCLUSIVO: falta saída válida de um ambiente'
        elif disponiveis['nativo']['fisicos'] != disponiveis['docker']['fisicos'] and teste != nome:
            status = 'Configurações podem usar números diferentes de threads; confira comparação comum.'
        else:
            status = 'Máscaras por rank/thread iguais' if a == b else 'Máscaras por rank/thread diferentes'
        linhas.append(status)
    linhas += ['\nFalhas/limitações:'] + (falhas or ['Nenhuma falha de execução detectada.'])
    (out/'comparacao.txt').write_text('\n'.join(linhas)+'\n', encoding='utf-8')
    print(f'\nResultados: {out}\nComparação: {out / "comparacao.txt"}')
    if falhas:
        print('\n' + '\n'.join(falhas), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
