"""Regras de limpeza, uma função por coluna.

Cada função recebe o valor bruto (str) e devolve o valor tratado.
As regras serão definidas coluna a coluna; por enquanto todas só tiram espaços das pontas.
"""

import pandas as pd


def _texto(valor) -> str:
    return "" if valor is None else str(valor).strip()


def padrao(valor) -> str:
    return _texto(valor)


# TODO: regras específicas (LinkedIn, Lattes, cidades, instituições, áreas, palavras-chave...)
REGRAS = {
    # "linkedin": limpar_linkedin,
    # "lattes": limpar_lattes,
}


def limpar(df: pd.DataFrame, dicionario: pd.DataFrame | None = None) -> pd.DataFrame:
    tratado = df.copy()
    for coluna in tratado.columns:
        funcao = REGRAS.get(coluna, padrao)
        tratado[coluna] = tratado[coluna].map(funcao)
    if dicionario is not None and not dicionario.empty:
        for coluna, grupo in dicionario.groupby("coluna"):
            if coluna in tratado.columns:
                mapa = dict(zip(grupo["bruto"].str.strip(), grupo["padronizado"].str.strip()))
                tratado[coluna] = tratado[coluna].replace(mapa)
    return tratado
