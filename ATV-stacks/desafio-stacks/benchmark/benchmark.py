#!/usr/bin/env python3
"""Benchmark de stacks HPC com Apptainer ou Singularity diretamente.
Execute na raiz de ATV-Stacks, onde o runtime estiver instalado.
Somente a biblioteca padrão do Python é necessária.
Cada campanha substitui os CSVs e relatórios anteriores do diretório de saída.
"""
import argparse
import csv
import json
import math
import os
import platform
import re
import shlex
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

REPETICOES = 10
FONTES = ('Makefile', 'letters.c', 'hib-letters.c', 'onde.c', 'gerar_texto.c', 'entradas.sha256')
STACKS = {
    'gcc': dict(cc='gcc', mpi='mpicc', omp='-fopenmp', runtime='libgomp',
                biblioteca='Open MPI', wrapper='mpicc --showme', launcher='mpirun',
                setup='', report='-fopt-info-vec-all'),
    'llvm': dict(cc='clang', mpi='mpicc', omp='-fopenmp', runtime='libomp',
                 biblioteca='MPICH', wrapper='mpicc -show', launcher='mpiexec',
                 setup='export MPICH_CC=clang;',
                 report='-Rpass=loop-vectorize -Rpass-missed=loop-vectorize -Rpass-analysis=loop-vectorize'),
    'intel': dict(cc='icx', mpi='mpiicx', omp='-qopenmp', runtime='libiomp5',
                  biblioteca='Intel MPI', wrapper='mpiicx -show', launcher='mpiexec',
                  setup='. /opt/intel/oneapi/setvars.sh >/dev/null || exit $?;',
                  report='-qopt-report=3'),
    'nvidia': dict(cc='nvc', mpi='mpicc', omp='-mp', runtime='libnvomp',
                   biblioteca='NVIDIA MPI (Open MPI/HPC-X)', wrapper='mpicc --showme', launcher='mpirun',
                   setup='export OMPI_CC=nvc;', report='-Minfo=vect'),
}
NUM = r'(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)'
TEMPO = re.compile(r'Execution time\s+' + NUM + r'\s*s')
FASES = re.compile(r'Phases\s+' + NUM + r'\s+' + NUM + r'\s+' + NUM + r'\s*s')
HIST = re.compile(r'^([a-z])\s*:\s*(\d+)\s*\(\s*([\d.]+)%\s*\)', re.M)
TOTAL = re.compile(r'^\s*(\d+)\s+total\s*$', re.M)
ONDE = re.compile(r'rank\s+(\d+)\s+thread\s+(\d+)/(\d+)\s+cpu\s+(\d+)\s+pode\s+\{([^}]*)\}')
RAW = ['arquitetura','stack','compilador','mpi','runtime','otimizacao','flags','entrada',
       'modo','processos','threads','trabalhadores','repeticao','total_s','distribuir_s',
       'contar_s','combinar_s','histograma_igual','diferenca_max_pp','saida_igual','stdout','stderr']
SUMMARY = RAW[:12] + ['repeticoes','media_s','mediana_s','desvio_padrao_s','min_s','max_s',
                     'distribuir_mediana_s','contar_mediana_s','combinar_mediana_s',
                     'speedup','eficiencia_pct','speedup_ref_gcc_o2','diferenca_max_pp','saidas_iguais']


def run(cmd, timeout=None, check=True):
    try:
        r = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout, errors='replace')
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f'Timeout: {shlex.join(cmd)}') from e
    if check and r.returncode:
        raise RuntimeError(f'Código {r.returncode}: {shlex.join(cmd)}\n{r.stdout}\n{r.stderr}')
    return r


def cpus_fisicas():
    grupos = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        topo = Path(f'/sys/devices/system/cpu/cpu{cpu}/topology')
        try:
            pacote = int((topo / 'physical_package_id').read_text())
            core = int((topo / 'core_id').read_text())
            if pacote < 0 or core < 0:
                raise ValueError('topologia desconhecida')
        except (OSError, ValueError) as e:
            raise RuntimeError('Não foi possível identificar os núcleos físicos via sysfs.') from e
        grupos.setdefault((pacote, core), cpu)
    return list(grupos.values())


def configuracoes(n):
    # Escalabilidade forte: mesma entrada; MPI puro, OpenMP e híbrido.
    tamanhos = {1, n} | {2**i for i in range(n.bit_length()) if 2**i <= n}
    configs = []
    for k in sorted(tamanhos):
        configs.append((1, k))
        if k > 1:
            configs.append((k, 1))
        divisores = [p for p in range(2, math.isqrt(k)+1) if k % p == 0]
        if divisores:
            p = max(divisores)
            configs.append((p, k//p))
    return configs


def flags_stack(stack, arm):
    if stack == 'intel':
        return {'O2':'-O2 -fp-model=precise','O3':'-O3 -fp-model=precise',
                'native':'-O3 -xHost -fp-model=precise','fast':'-O3 -xHost -fp-model=fast'}
    if stack == 'nvidia':
        # -fast é um pacote de otimizações; NVC já seleciona a CPU local por padrão.
        return {'O2':'-O2','O3':'-O3','native':'-O3 -tp=native','fast':'-fast -tp=native'}
    native = '-mcpu=native' if arm else '-march=native'
    return {'O2':'-O2','O3':'-O3','native':f'-O3 {native}', 'fast':f'-O3 {native} -ffast-math'}


def histograma(stdout):
    linhas = HIST.findall(stdout)
    totais = TOTAL.findall(stdout)
    if len(linhas) != 26 or [l[0] for l in linhas] != list('abcdefghijklmnopqrstuvwxyz') or len(totais) != 1:
        raise RuntimeError('Histograma incompleto/duplicado; possível falha de inicialização MPI.\n' + stdout)
    contagens = tuple(int(l[1]) for l in linhas)
    percentuais = tuple(float(l[2]) for l in linhas)
    total = int(totais[0])
    if sum(contagens) != total:
        raise RuntimeError('Total diferente da soma do histograma.')
    return contagens, percentuais, total


def tempos(stderr, paralelo):
    t, f = TEMPO.findall(stderr), FASES.findall(stderr)
    if len(t) != 1 or (paralelo and len(f) != 1):
        raise RuntimeError('Tempos ausentes ou duplicados.\n' + stderr)
    total = float(t[0])
    fases = tuple(map(float, f[0])) if paralelo else (None, total, None)
    if not math.isfinite(total) or total <= 0 or any(x is not None and (not math.isfinite(x) or x < 0) for x in fases):
        raise RuntimeError('Tempos inválidos: ' + stderr)
    return total, fases


# Cada rank recebe uma lista exclusiva de CPUs; cada thread fica em uma CPU.
# Cada rank abre a entrada localmente; somente rank 0 a lê no código C.
RANK = r'''
rank=${OMPI_COMM_WORLD_RANK:-${PMI_RANK:-${PMIX_RANK:-}}}
[[ "$rank" =~ ^[0-9]+$ ]] || { echo "Rank MPI não identificado" >&2; exit 90; }
IFS=';' read -r -a masks <<< "$1"
mask=${masks[$rank]}
[[ -n "$mask" ]] || exit 91
IFS=',' read -r -a cpus <<< "$mask"
places=""
for cpu in "${cpus[@]}"; do places+="${places:+,}{$cpu}"; done
export OMP_PLACES="$places" OMP_PROC_BIND=close OMP_DYNAMIC=FALSE
export OMP_NUM_THREADS="${#cpus[@]}"
exec taskset -c "$mask" "$2" < "$3"
'''


def verificar_afinidade(stdout, cpus, p, t):
    encontrados = {}
    for rank, thread, nt, cpu, mascara in ONDE.findall(stdout):
        r, th, nt, c = map(int, (rank, thread, nt, cpu))
        permitidas = set(map(int, mascara.split(','))) if mascara else set()
        esperadas = set(cpus[r*t:(r+1)*t])
        if r >= p or th >= t or nt != t or permitidas != {c} or c not in esperadas or (r,th) in encontrados:
            raise RuntimeError('Afinidade ou identificação dos ranks incorreta.\n' + stdout)
        encontrados[r, th] = c
    if len(encontrados) != p*t or len(set(encontrados.values())) != p*t:
        raise RuntimeError('Ranks/threads ausentes, duplicados ou sobrepostos.\n' + stdout)


class Benchmark:
    def __init__(self, args, root, cpus, out):
        self.args, self.root, self.cpus, self.out = args, root, cpus, out
        self.work = None
        self.arm = platform.machine() in ('aarch64','arm64')
        self.arquitetura = platform.machine()
        self.referencias = {}
        self.baselines = {}
        self.falhou = False

    def log(self, nome, msg):
        with (self.out / nome).open('a', encoding='utf-8') as f:
            f.write(msg.rstrip() + '\n\n')

    def erro(self, msg):
        self.falhou = True
        print('FALHA:', msg.splitlines()[0], file=sys.stderr, flush=True)
        self.log('falhas.txt', msg)

    def iniciar(self):
        # Cópia temporária e gravável: não sobrescreve os binários do projeto.
        for fonte in FONTES:
            shutil.copy2(self.root / fonte, self.work / fonte)
        self.log('ambiente.txt', f'Arquitetura: {self.arquitetura}\nCPUs selecionadas: {self.cpus}\n'
                 + run(['lscpu']).stdout + '\n' + run([self.args.runtime,'--version']).stdout)
        for nome in ('/sys/fs/cgroup/cpu.max', '/sys/fs/cgroup/cpuset.cpus.effective'):
            path = Path(nome)
            if path.is_file():
                self.log('ambiente.txt', f'{nome}: {path.read_text().strip()}')
        self.log('ambiente.txt', run(['df','-h','/dev/shm'],check=False).stdout)

    def imagem(self, stack):
        sif = self.root / f'{stack}.sif'
        if not sif.is_file():
            print(f'Construindo {stack}.sif...', flush=True)
            definicao = self.root / f'{stack}.def'
            if not definicao.is_file():
                raise RuntimeError(f'Definição ausente: {definicao.name}')
            # Imagem final só é publicada após um build bem-sucedido.
            with tempfile.TemporaryDirectory(prefix='.build-sif-', dir=self.root) as tmp:
                parcial = Path(tmp) / sif.name
                cmd = [self.args.runtime, 'build']
                if os.geteuid() != 0:
                    cmd.append('--fakeroot')
                cmd += [str(parcial), str(definicao)]
                r = run(cmd, timeout=7200, check=False)
                self.log('ambiente.txt', f'Build {stack}: $ {shlex.join(cmd)}\n{r.stdout}\n{r.stderr}')
                if r.returncode:
                    raise RuntimeError(f'Build {stack}.sif falhou (ver ambiente.txt).')
                parcial.replace(sif)
        self.log('ambiente.txt', f'Imagem {stack}: {sif.name}, {sif.stat().st_size} bytes')

    def exec(self, stack, comando, timeout=None, check=True):
        s = STACKS[stack]
        prefixo = ('export LC_ALL=C OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1 '
                   'I_MPI_PIN=0 OMP_DYNAMIC=FALSE; '
                   'unset KMP_AFFINITY GOMP_CPU_AFFINITY OMP_PLACES OMP_PROC_BIND; ')
        return run([self.args.runtime,'exec','--cleanenv','--bind',f'{self.work}:{self.work}',
                    '--pwd',str(self.work),str(self.root / f'{stack}.sif'),'bash','-c',
                    prefixo + s['setup'] + comando], timeout=timeout or self.args.timeout, check=check)

    def compilar(self, stack, flags, alvo='letters hib-letters onde', report=False):
        s = STACKS[stack]
        # NVC aceita a opção de dialeto C99 da família PGI; não usamos avisos específicos do GCC.
        cflags = ('-c99' if stack == 'nvidia' else '-std=c99') + ' ' + flags
        if report:
            cflags += ' ' + s['report']
        args = ['make','-B',*alvo.split(),f'CC={s["cc"]}',f'MPICC={s["mpi"]}',
                f'OMPFLAGS={s["omp"]}',f'CFLAGS={cflags}']
        cmd = shlex.join(args)
        r = self.exec(stack, cmd, check=False)
        self.log('relatorios.txt' if report else 'ambiente.txt',
                 f'[{stack}] $ {cmd}\n{r.stdout}\n{r.stderr}')
        if r.returncode:
            raise RuntimeError(f'Compilação {stack} {flags} falhou. Consulte os relatórios.')
        if report and stack == 'intel':
            # ICX também pode escrever arquivos .optrpt em vez de stderr.
            q = self.exec(stack, 'for f in *.optrpt; do [ ! -f "$f" ] || { echo "=== $f ==="; cat "$f"; rm -f "$f"; }; done', check=False)
            self.log('relatorios.txt', q.stdout + q.stderr)
        return cflags

    def checar_stack(self, stack):
        s = STACKS[stack]
        comando = f'{s["cc"]} --version; {s["launcher"]} --version; command -v taskset; {s["wrapper"]}'
        r = self.exec(stack, comando)
        self.log('ambiente.txt', f'[{stack}] versões e wrapper\n{r.stdout}\n{r.stderr}')
        w = self.exec(stack, s['wrapper']).stdout.strip()
        tokens = shlex.split(w)
        if not tokens or Path(tokens[0]).name != s['cc']:
            raise RuntimeError(f'Wrapper incorreto: esperado {s["cc"]}; obtido {w}')
        self.exec(stack, 'command -v taskset')

    def checar_link(self, stack, flags):
        s = STACKS[stack]
        r = self.exec(stack, 'ldd ./hib-letters; ldd ./onde; ldd ./letters')
        self.log('ambiente.txt', f'[{stack} {flags}] ldd\n{r.stdout}\n{r.stderr}')
        # Examinar o híbrido isoladamente, sem confundir a saída de outros binários.
        link = self.exec(stack, 'ldd ./hib-letters').stdout
        nomes = set(re.findall(r'\b(lib(?:gomp|omp|iomp5|nvomp)\.so)(?:\.\d+)*', link))
        if 'not found' in r.stdout or nomes != {s['runtime']+'.so'}:
            raise RuntimeError(f'Runtime OpenMP incorreto ou biblioteca ausente: {link}')
        if not re.search(r'\blib(?:mpi|mpich)\.so', link):
            raise RuntimeError('Biblioteca MPI não identificada:\n' + link)
        if stack == 'llvm' and 'libmpich.so' not in link and '/opt/mpich/lib/libmpi.so' not in link:
            raise RuntimeError('MPICH esperado, mas não identificado em ldd.\n' + link)

    def preparar_entradas(self):
        self.imagem('gcc')
        self.compilar('gcc','-O2','letters gerar_texto')
        r = self.exec('gcc','make entradas')
        self.log('ambiente.txt','Entradas: SHA-256\n'+r.stdout+r.stderr)
        for entrada in self.args.entradas:
            r = self.serial('gcc', entrada)
            self.referencias[entrada] = (histograma(r.stdout), r.stdout)
            # Referência comum para speedup entre stacks, 10 repetições independentes.
            ts = []
            for i in range(1, REPETICOES+1):
                r = self.serial('gcc',entrada)
                h = histograma(r.stdout)
                ref = self.referencias[entrada][0]
                if (h[0],h[2]) != (ref[0],ref[2]):
                    raise RuntimeError('Referência GCC -O2 inconsistente.')
                total,_ = tempos(r.stderr,False)
                ts.append(total)
                self.gravar_raw('gcc','referencia','-std=c99 -O2',entrada,0,1,i,r)
            self.baselines[entrada] = statistics.median(ts)

    def serial(self, stack, entrada):
        return self.exec(stack, f'timeout {self.args.timeout}s taskset -c {self.cpus[0]} ./letters < entradas/{entrada}.txt',
                         timeout=self.args.timeout+20)

    def mpi(self, stack, p, t, exe, entrada=None):
        masks = ';'.join(','.join(map(str,self.cpus[i*t:(i+1)*t])) for i in range(p))
        s = STACKS[stack]
        launcher = [s['launcher'],'-np',str(p),'--bind-to','none','--stdin','none'] if stack in ('gcc','nvidia') else [s['launcher'],'-n',str(p)]
        if stack == 'llvm':
            launcher += ['-launcher','fork','-bind-to','none']
        # No Intel a pinagem do MPI foi desabilitada via I_MPI_PIN=0.
        args = ['timeout',f'{self.args.timeout}s',*launcher,'bash','-c',RANK,'_',masks,exe,
                f'entradas/{entrada}.txt' if entrada else '/dev/null']
        return self.exec(stack, shlex.join(args), timeout=self.args.timeout+20)

    def gravar_raw(self, stack, opt, flags, entrada, p, t, rep, r):
        h = histograma(r.stdout)
        ref, refout = self.referencias[entrada]
        total, fases = tempos(r.stderr,p>0)
        igual = (h[0],h[2]) == (ref[0],ref[2])
        delta = max(abs(a-b) for a,b in zip(h[1],ref[1]))
        s = STACKS[stack]
        row = dict(arquitetura=self.arquitetura,stack=stack,compilador=s['cc'],
                   mpi=s['biblioteca'] if p else '',runtime=s['runtime'] if p else '',
                   otimizacao=opt,flags=flags,entrada=entrada,modo='serial' if not p else ('mpi' if t == 1 and p > 1 else 'openmp' if p == 1 else 'hibrido'),
                   processos=p,threads=t,trabalhadores=max(1,p*t),repeticao=rep,total_s=total,
                   distribuir_s=fases[0],contar_s=fases[1],combinar_s=fases[2],
                   histograma_igual=igual,diferenca_max_pp=round(delta,6),saida_igual=r.stdout==refout,
                   stdout=r.stdout,stderr=r.stderr)
        self.raw_writer.writerow(row)
        self.raw_file.flush()
        if not igual:
            raise RuntimeError(f'Histograma divergente: {stack} {opt} {entrada} {p}x{t} rep {rep}')
        return row

    def resumo(self, rows, serial_base):
        if len(rows) != REPETICOES:
            raise RuntimeError('Número incorreto de repetições.')
        ts = [r['total_s'] for r in rows]
        med = statistics.median(ts)
        d = {k:rows[0][k] for k in RAW[:12]}
        def mediana(chave):
            v = [r[chave] for r in rows if r[chave] is not None]
            return statistics.median(v) if v else ''
        d.update(repeticoes=len(rows),media_s=statistics.mean(ts),mediana_s=med,
                 desvio_padrao_s=statistics.stdev(ts),min_s=min(ts),max_s=max(ts),
                 distribuir_mediana_s=mediana('distribuir_s'),contar_mediana_s=mediana('contar_s'),
                 combinar_mediana_s=mediana('combinar_s'),speedup=serial_base/med,
                 eficiencia_pct=100*serial_base/(med*d['trabalhadores']),
                 speedup_ref_gcc_o2=self.baselines[d['entrada']]/med,
                 diferenca_max_pp=max(r['diferenca_max_pp'] for r in rows),
                 saidas_iguais=all(r['saida_igual'] for r in rows))
        self.summary_writer.writerow(d)
        self.summary_file.flush()
        print(f"{d['stack']:7s} {d['otimizacao']:6s} {d['entrada']:7s} {d['processos']:2d}x{d['threads']:<2d} "
              f"mediana={med:.6f}s speedup={d['speedup']:.2f} ({REPETICOES} rep.)",flush=True)

    def medir_stack(self, stack):
        self.imagem(stack)
        self.checar_stack(stack)
        configs = configuracoes(len(self.cpus))
        # Verificar afinidade para todos os pontos uma vez por stack, com o mesmo launcher e runtime.
        self.compilar(stack, flags_stack(stack,self.arm)['O2'])
        self.checar_link(stack,'preflight')
        for p,t in configs:
            r = self.mpi(stack,p,t,'./onde')
            verificar_afinidade(r.stdout,self.cpus,p,t)
            self.log('ambiente.txt',f'[{stack} {p}x{t}] afinidade\n{r.stdout}')
        for opt,flags in flags_stack(stack,self.arm).items():
            try:
                # Relatórios separados das compilações medidas.
                try:
                    self.compilar(stack,flags,'hib-letters',report=True)
                except RuntimeError as e:
                    self.erro(f'Relatório {stack} {opt}: {e}')
                cflags = self.compilar(stack,flags)
                self.checar_link(stack,flags)
            except RuntimeError as e:
                self.erro(f'{stack} {opt}: {e}')
                continue
            for entrada in self.args.entradas:
                try:
                    self.serial(stack,entrada)  # aquecimento não medido
                    rows = [self.gravar_raw(stack,opt,cflags,entrada,0,1,i,self.serial(stack,entrada))
                            for i in range(1,REPETICOES+1)]
                    base = statistics.median(r['total_s'] for r in rows)
                    self.resumo(rows,base)
                except RuntimeError as e:
                    self.erro(f'{stack} {opt} {entrada} serial: {e}')
                    continue
                for p,t in configs:
                    try:
                        self.mpi(stack,p,t,'./hib-letters',entrada)  # aquecimento não medido
                        rows = [self.gravar_raw(stack,opt,cflags,entrada,p,t,i,
                                               self.mpi(stack,p,t,'./hib-letters',entrada))
                                for i in range(1,REPETICOES+1)]
                        self.resumo(rows,base)
                    except RuntimeError as e:
                        self.erro(f'{stack} {opt} {entrada} {p}x{t}: {e}')

    def executar(self, stacks):
        with tempfile.TemporaryDirectory(prefix='hpc-bench-') as tmp:
            self.work = Path(tmp).resolve()
            self.iniciar()
            with (self.out/'tempos_brutos.csv').open('w',newline='',encoding='utf-8') as raw, \
                 (self.out/'resumo.csv').open('w',newline='',encoding='utf-8') as summary:
                self.raw_file,self.summary_file = raw,summary
                self.raw_writer = csv.DictWriter(raw,fieldnames=RAW)
                self.summary_writer = csv.DictWriter(summary,fieldnames=SUMMARY)
                self.raw_writer.writeheader(); self.summary_writer.writeheader()
                try:
                    self.preparar_entradas()
                except (RuntimeError, OSError, subprocess.SubprocessError) as e:
                    self.erro(f'Referência GCC: {e}')
                    return 1
                self.log('ambiente.txt','Referências seriais GCC -O2 (mediana s): '+json.dumps(self.baselines))
                for stack in stacks:
                    try:
                        self.medir_stack(stack)
                    except RuntimeError as e:
                        self.erro(f'Stack {stack}: {e}')
        return int(self.falhou)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--stacks', nargs='+', choices=STACKS, help='Padrão: todas as compatíveis com a arquitetura')
    ap.add_argument('--entradas', nargs='+', choices=['pequena','media','grande'],default=['grande'])
    ap.add_argument('--nucleos',type=int,help='Limitar núcleos físicos (padrão: todos disponíveis)')
    ap.add_argument('--runtime',choices=['apptainer','singularity'],help='Padrão: detectar Apptainer ou Singularity no PATH')
    ap.add_argument('--output',type=Path,default=Path('resultados'))
    ap.add_argument('--timeout',type=int,default=300,help='Timeout em segundos por comando/teste')
    args = ap.parse_args()
    root = Path.cwd().resolve()
    if not all((root/f).is_file() for f in FONTES):
        ap.error('Execute na raiz de ATV-Stacks, onde estão Makefile e fontes.')
    arm = platform.machine() in ('aarch64','arm64')
    if platform.machine() not in ('x86_64','amd64','aarch64','arm64'):
        ap.error('Arquitetura não prevista: '+platform.machine())
    stacks = list(dict.fromkeys(args.stacks or (['gcc','llvm','nvidia'] if arm else list(STACKS))))
    if arm and 'intel' in stacks:
        ap.error('Intel oneAPI não está previsto para ARM64.')
    args.entradas = list(dict.fromkeys(args.entradas))
    if args.timeout < 1:
        ap.error('Timeout deve ser positivo.')
    try:
        cpus = cpus_fisicas()
        if args.nucleos is not None:
            if not 1 <= args.nucleos <= len(cpus):
                ap.error(f'Escolha entre 1 e {len(cpus)} núcleos.')
            cpus = cpus[:args.nucleos]
        if not cpus:
            ap.error('Nenhuma CPU disponível.')
        # Verificação antes de sobrescrever a campanha anterior.
        args.runtime = shutil.which(args.runtime) if args.runtime else (shutil.which('apptainer') or shutil.which('singularity'))
        if not args.runtime:
            ap.error('Apptainer ou Singularity não encontrado no PATH. Execute onde estiver instalado.')
        run([args.runtime,'--version'],timeout=30)
        out = args.output.resolve()
        out.mkdir(parents=True,exist_ok=True)
        for nome in ('tempos_brutos.csv','resumo.csv','ambiente.txt','relatorios.txt','falhas.txt'):
            (out/nome).write_text('',encoding='utf-8')
        print(f'{platform.machine()} | CPUs físicas {cpus} | stacks {stacks} | {REPETICOES} repetições',flush=True)
        print(f'{len(configuracoes(len(cpus)))} configurações paralelas por flag; saída: {out}',flush=True)
        b = Benchmark(args,root,cpus,out)
        rc = b.executar(stacks)
        print('Resultados:',out, '\nHá falhas; consulte falhas.txt.' if rc else '\nCampanha concluída.',flush=True)
        return rc
    except (RuntimeError,OSError,subprocess.SubprocessError) as e:
        print(f'ERRO: {e}',file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
