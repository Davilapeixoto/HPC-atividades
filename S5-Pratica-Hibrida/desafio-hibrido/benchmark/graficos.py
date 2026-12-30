#!/usr/bin/env python3
"""Gera os gráficos do benchmark híbrido a partir de resultados/resumo.csv."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

FASES = [('distribuir_mediana_s', 'Distribuir'),
         ('contar_mediana_s', 'Contar'),
         ('combinar_mediana_s', 'Combinar')]


def numero(row, chave):
    return float(row[chave]) if row.get(chave) not in ('', None) else None


def rotulo(row):
    nome = f"{row['processos']}x{row['threads']}"
    if row['binding'] == 'padrao':
        nome += '\n(padrão)'
    return nome


def salvar(fig, destino):
    fig.tight_layout()
    fig.savefig(destino, dpi=180, bbox_inches='tight')
    plt.close(fig)
    print(destino)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--resultados', type=Path, default=Path('resultados'))
    args = ap.parse_args()
    fonte = args.resultados/'resumo.csv'
    if not fonte.is_file():
        ap.error(f'Arquivo não encontrado: {fonte}. Execute o benchmark antes.')
    with fonte.open(encoding='utf-8', newline='') as f:
        dados = list(csv.DictReader(f))
    if not dados:
        ap.error('resumo.csv vazio.')
    saida = args.resultados/'graficos'
    saida.mkdir(parents=True, exist_ok=True)

    for entrada in dict.fromkeys(r['entrada'] for r in dados):
        rows = [r for r in dados if r['entrada'] == entrada]
        serial = next((r for r in rows if r['versao'] == 'serial'), None)
        hibrido = sorted((r for r in rows if r['versao'] == 'hibrido'),
                         key=lambda r: (r['binding'] != 'correto', int(r['processos'])))
        if serial is None or not hibrido:
            ap.error(f'Faltam resultados serial ou híbrido para {entrada}.')
        if any(numero(r, k) is None for r in hibrido for k, _ in FASES):
            ap.error(f'Fases ausentes para {entrada}.')
        xs = list(range(len(hibrido)))
        labels = [rotulo(r) for r in hibrido]
        largura_fig = max(9, len(xs)*1.05)

        for chave, nome, ylabel, arquivo, fator in [
            ('total_mediana_s', 'Tempo de execução', 'Mediana (ms)', '01_tempo', 1000),
            ('speedup', 'Speedup', 'Speedup (T serial / T híbrido)', '02_speedup', 1),
            ('eficiencia_pct', 'Eficiência', 'Eficiência (%)', '03_eficiencia', 1),
        ]:
            fig, ax = plt.subplots(figsize=(largura_fig, 5.2))
            valores = [numero(r, chave)*fator for r in hibrido]
            barras = ax.bar(xs, valores, label='Híbrido')
            for barra, row in zip(barras, hibrido):
                if row['binding'] == 'padrao':
                    barra.set_hatch('//')
            ax.bar_label(barras, fmt='%.2f', padding=3, fontsize=8)
            if chave == 'total_mediana_s':
                ax.axhline(numero(serial, chave)*fator, linestyle='--', label='Serial')
            elif chave == 'speedup':
                ax.plot(xs, [int(r['trabalhadores']) for r in hibrido],
                        linestyle='--', label='Ideal')
                ax.axhline(1, linestyle=':', label='Serial (1x)')
            else:
                ax.axhline(100, linestyle='--', label='Ideal (100%)')
            ax.set(title=f'{nome} — entrada {entrada}',
                   xlabel='Processos MPI x threads OpenMP', ylabel=ylabel,
                   xticks=xs, xticklabels=labels)
            ax.set_ylim(bottom=0)
            ax.margins(y=.15)
            ax.grid(axis='y', alpha=.25)
            ax.legend()
            salvar(fig, saida/f'{arquivo}_{entrada}.png')

        # Os máximos por fase são independentes: não empilhar nem somar.
        fig, ax = plt.subplots(figsize=(largura_fig, 5.5))
        largura = .25
        for j, (chave, nome) in enumerate(FASES):
            barras = ax.bar([x+(j-1)*largura for x in xs],
                            [numero(r, chave)*1000 for r in hibrido],
                            width=largura, label=nome)
            for barra, row in zip(barras, hibrido):
                if row['binding'] == 'padrao':
                    barra.set_hatch('//')
        ax.set(title=f'Tempos por fase — entrada {entrada}\nMáximos independentes por rank; não somar como total',
               ylabel='Mediana (ms)', xlabel='Processos MPI x threads OpenMP',
               xticks=xs, xticklabels=labels)
        ax.set_ylim(bottom=0)
        ax.grid(axis='y', alpha=.25)
        ax.legend()
        salvar(fig, saida/f'04_fases_{entrada}.png')

        # Compara o binding padrão apenas com a mesma divisão p x t.
        pares = []
        for row in hibrido:
            if row['binding'] != 'padrao':
                continue
            correto = next((r for r in hibrido if r['binding'] == 'correto'
                            and r['processos'] == row['processos']
                            and r['threads'] == row['threads']), None)
            if correto is not None:
                pares.append((correto, row))
        if pares:
            fig, ax = plt.subplots(figsize=(7, 5))
            x = list(range(len(pares)))
            for j, (indice, nome) in enumerate([(0, 'Correto'), (1, 'Padrão')]):
                barras = ax.bar([i+(j-.5)*.35 for i in x],
                                [numero(par[indice], 'total_mediana_s')*1000 for par in pares],
                                width=.35, label=nome)
                ax.bar_label(barras, fmt='%.2f', padding=3)
            ax.set(title=f'Impacto do binding — entrada {entrada}',
                   ylabel='Tempo mediano (ms)', xlabel='Processos MPI x threads OpenMP',
                   xticks=x, xticklabels=[rotulo(a) for a, _ in pares])
            ax.set_ylim(bottom=0)
            ax.margins(y=.15)
            ax.grid(axis='y', alpha=.25)
            ax.legend()
            salvar(fig, saida/f'05_binding_{entrada}.png')
        else:
            print(f'{entrada}: sem divisão correta correspondente ao binding padrão.')


if __name__ == '__main__':
    main()
