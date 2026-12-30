#!/usr/bin/env python3
"""Consolida resultados AWS e gera gráficos, sem executar os benchmarks."""
import argparse
import csv
import math
import re
import statistics as st
from collections import defaultdict
from pathlib import Path

STACKS = {'gcc': ('GCC', 'Open MPI', 'libgomp'),
          'llvm': ('LLVM', 'MPICH', 'libomp'),
          'intel': ('Intel', 'Intel MPI', 'libiomp5'),
          'nvidia': ('NVIDIA', 'HPC-X/Open MPI', 'libnvomp')}
FLAGS = ['O2', 'O3', 'native', 'fast']
ARCHS = {'aws-x86': ('x86_64', [(0,1),(1,1)]),
         'aws-arm': ('aarch64', [(0,1),(1,1),(1,2),(2,1)])}
KEY = ('arquitetura','stack','otimizacao','entrada','processos','threads')
HIST = re.compile(r'^([a-z])\s*:\s*(\d+)\s*\(\s*([\d.]+)%\s*\)', re.M)
TOTAL = re.compile(r'^\s*(\d+)\s+total\s*$', re.M)


def read(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def write(path, rows):
    if not rows:
        raise ValueError(f'Sem dados: {path}')
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def histogram(text):
    h = HIST.findall(text)
    total = TOTAL.findall(text)
    if [x[0] for x in h] != list('abcdefghijklmnopqrstuvwxyz') or len(total) != 1:
        raise ValueError('Histograma incompleto')
    counts = tuple(int(x[1]) for x in h)
    if sum(counts) != int(total[0]):
        raise ValueError('Soma do histograma divergente')
    return counts, int(total[0]), tuple(float(x[2]) for x in h)


def groupkey(row):
    return tuple(row[k] for k in KEY)


def median(rows, field):
    values = [float(r[field]) for r in rows if r[field] != '']
    return st.median(values) if values else ''


def consolidate(root, out):
    raw, summaries, refs, matrix = [], [], [], []
    for folder, (arch, configs) in ARCHS.items():
        grouped = defaultdict(list)
        baseline = {}
        reference = {}
        path = root / folder
        rows = read(path / 'tempos_brutos.csv')
        original_summary = {groupkey(r): r for r in read(path / 'resumo.csv')}
        # Valida a referência antes de comparar as execuções.
        for r in rows:
            if r['arquitetura'] != arch:
                raise ValueError(f'Arquitetura inesperada em {path}')
            if r['otimizacao'] != 'referencia':
                continue
            h = histogram(r['stdout'])
            if r['stack'] != 'gcc' or r['histograma_igual'] != 'True' or float(r['diferenca_max_pp']) != 0:
                raise ValueError('Referência inválida')
            if reference.setdefault(r['entrada'], h) != h:
                raise ValueError('Referências divergentes')
            refs.append({'arquitetura': arch, 'entrada': r['entrada'],
                         'repeticao': r['repeticao'], 'total_s': r['total_s']})
        for r in rows:
            if not math.isfinite(float(r['total_s'])) or float(r['total_s']) <= 0:
                raise ValueError(f'Tempo inválido: {groupkey(r)}')
            if r['otimizacao'] == 'referencia':
                continue
            if r['histograma_igual'] != 'True' or histogram(r['stdout']) != reference[r['entrada']] or float(r['diferenca_max_pp']) != 0:
                raise ValueError(f'Histograma inválido: {groupkey(r)}')
            r = {k: v for k, v in r.items() if k not in ('stdout', 'stderr')}
            grouped[groupkey(r)].append(r)
        if set(grouped) != set(original_summary):
            raise ValueError(f'Configurações do resumo não conferem: {path}')
        for k, rr in grouped.items():
            if sorted(int(r['repeticao']) for r in rr) != list(range(1, 11)):
                raise ValueError(f'Configuração duplicada ou incompleta: {k}')
            if not math.isclose(median(rr, 'total_s'), float(original_summary[k]['mediana_s']), rel_tol=1e-10):
                raise ValueError(f'Resumo não confere: {k}')
        for entry in reference:
            rr = [r for r in refs if r['arquitetura'] == arch and r['entrada'] == entry]
            if sorted(int(r['repeticao']) for r in rr) != list(range(1, 11)):
                raise ValueError(f'Referência incompleta: {arch} {entry}')
            baseline[entry] = median(rr, 'total_s')
        for k, rr in grouped.items():
            a, stack, opt, entry, p, t = k
            base = median(grouped[(a,stack,opt,entry,'0','1')], 'total_s')
            times = [float(r['total_s']) for r in rr]
            med = st.median(times)
            workers = int(rr[0]['trabalhadores'])
            row = {k:rr[0][k] for k in ('arquitetura','stack','compilador','mpi','runtime','otimizacao','flags','entrada','modo','processos','threads','trabalhadores')}
            row.update(repeticoes=len(rr), media_s=st.mean(times), mediana_s=med,
                       desvio_padrao_s=st.stdev(times), min_s=min(times), max_s=max(times),
                       distribuir_mediana_s=median(rr,'distribuir_s'), contar_mediana_s=median(rr,'contar_s'), combinar_mediana_s=median(rr,'combinar_s'),
                       speedup=base/med, eficiencia_pct=100*base/(med*workers),
                       speedup_ref_gcc_o2=baseline[entry]/med, referencia_gcc_o2_s=baseline[entry],
                       diferenca_max_pp=max(float(r['diferenca_max_pp']) for r in rr), saidas_iguais=all(r['saida_igual']=='True' for r in rr))
            summaries.append(row)
            raw.extend(rr)
        for entry in reference:
            for stack, (name, mpi, runtime) in STACKS.items():
                if arch=='aarch64' and stack=='intel':
                    continue
                for opt in FLAGS:
                    for p,t in configs:
                        rr = grouped.get((arch,stack,opt,entry,str(p),str(t)))
                        status = 'valido' if rr else 'ausente'
                        if not rr and arch=='x86_64' and stack=='intel' and opt in ('native','fast') and p==1 and t==1:
                            log = (path/'falhas.txt').read_text(encoding='utf-8')
                            if f'intel {opt} {entry} 1x1:' in log and 'histograma soma 210568949' in log:
                                status = 'invalido: histograma divergente'
                        if status=='ausente':
                            raise ValueError(f'Configuração esperada ausente: {arch} {stack} {opt} {p}x{t}')
                        matrix.append(dict(arquitetura=arch,stack=stack,biblioteca_mpi=mpi,runtime_openmp=runtime,
                                           otimizacao=opt,entrada=entry,processos=p,threads=t,status=status,
                                           flags=rr[0]['flags'] if rr else ('-std=c99 -O3 -xHost -fp-model='+('precise' if opt=='native' else 'fast')),
                                           repeticoes=len(rr) if rr else 0, mediana_s=median(rr,'total_s') if rr else ''))
    out.mkdir(parents=True, exist_ok=True)
    write(out/'tempos_brutos_consolidados.csv',raw)
    write(out/'resumo_consolidado.csv',summaries)
    write(out/'referencias_gcc_o2.csv',refs)
    write(out/'matriz_desempenho.csv',matrix)
    print(f'{len(raw)} medições; {len(summaries)} configurações válidas; {len(matrix)-len(summaries)} inválidas; {len(refs)} referências auxiliares.')
    return summaries


def plot(rows, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    out.mkdir(parents=True,exist_ok=True)
    for arch in ('x86_64','aarch64'):
        for entry in sorted({r['entrada'] for r in rows if r['arquitetura']==arch}):
            data = [r for r in rows if r['arquitetura']==arch and r['entrada']==entry]
            configs = ARCHS['aws-x86' if arch=='x86_64' else 'aws-arm'][1]
            stacks = [s for s in STACKS if any(r['stack']==s for r in data)]
            lookup = {(r['stack'],r['otimizacao'],int(r['processos']),int(r['threads'])):r for r in data}
            for metric, ylabel, title in [('mediana_s','Mediana (s)','Tempo de execução'),('speedup','Speedup (×)','Speedup por flag'),('eficiencia_pct','Eficiência (%)','Eficiência por flag')]:
                if metric!='mediana_s' and arch=='x86_64':
                    continue
                fig, axes = plt.subplots(1,len(configs),figsize=(4.0*len(configs),4.8),sharey=True,squeeze=False)
                width = .8/len(stacks)
                for ax,(p,t) in zip(axes[0],configs):
                    for i,stack in enumerate(stacks):
                        vals = [lookup.get((stack,opt,p,t),{}).get(metric,float('nan')) for opt in FLAGS]
                        ax.bar(np.arange(len(FLAGS))+(i-(len(stacks)-1)/2)*width,vals,width,label=STACKS[stack][0])
                        if metric=='mediana_s':
                            for j,v in enumerate(vals):
                                if not math.isfinite(v):
                                    ax.text(j+(i-(len(stacks)-1)/2)*width,.025,'×',ha='center',va='bottom',transform=ax.get_xaxis_transform())
                    ax.set_xticks(range(len(FLAGS)),FLAGS,rotation=25)
                    ax.set_title('Serial' if not p else f'{p} processo(s) × {t} thread(s)')
                    ax.grid(axis='y',alpha=.25)
                    ax.set_axisbelow(True)
                    ax.set_ylim(0, max(max(r[metric] for r in data), 100 if metric=='eficiencia_pct' else 2 if metric=='speedup' else 0)*1.10)
                    if metric=='speedup': ax.axhline(max(1,p*t),linestyle='--',linewidth=.8,color='gray')
                    if metric=='eficiencia_pct': ax.axhline(100,linestyle='--',linewidth=.8,color='gray')
                axes[0][0].set_ylabel(ylabel)
                handles, labels = axes[0][0].get_legend_handles_labels()
                fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,.92),ncol=len(stacks),frameon=False)
                fig.suptitle(f'{title} — AWS {arch} ({entry})',y=.99)
                if arch=='x86_64' and metric=='mediana_s': fig.text(.5,.025,'× = configuração inválida (histograma divergente)',ha='center',fontsize=9)
                fig.tight_layout(rect=(0,.06,1,.83))
                fig.savefig(out/f'{arch}_{entry}_{metric}.png',dpi=160,bbox_inches='tight')
                plt.close(fig)
    print(f'Gráficos em {out}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resultados',type=Path,default=Path(__file__).resolve().parent.parent/'resultados')
    args=parser.parse_args()
    out=args.resultados/'consolidado'
    rows=consolidate(args.resultados,out)
    plot(rows,out/'graficos')


if __name__=='__main__':
    main()
