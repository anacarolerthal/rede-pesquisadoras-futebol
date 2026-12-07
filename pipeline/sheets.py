"""Leitura da planilha pelo Google Sheets API usando a conta de serviço."""

import json
import os

import gspread
import pandas as pd

from . import config

ESCOPOS = ["https://www.googleapis.com/auth/spreadsheets.readonly"]


def _cliente() -> gspread.Client:
    """Autentica com a chave da conta de serviço.

    No GitHub Actions a chave vem inteira na variável GOOGLE_SERVICE_ACCOUNT_JSON;
    localmente, vem de um arquivo apontado por GOOGLE_SERVICE_ACCOUNT_FILE.
    """
    conteudo = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if conteudo:
        return gspread.service_account_from_dict(json.loads(conteudo), scopes=ESCOPOS)
    caminho = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", ".secrets/service-account.json")
    return gspread.service_account(filename=caminho, scopes=ESCOPOS)


def _renomear_colunas(df: pd.DataFrame) -> pd.DataFrame:
    """Troca os cabeçalhos longos do formulário pelos nomes curtos de config.COLUNAS."""
    novos = {}
    for prefixo, nome, _ in config.COLUNAS:
        candidatos = [c for c in df.columns if c.strip().startswith(prefixo) and c not in novos]
        if not candidatos:
            raise KeyError(f"Coluna não encontrada na planilha: {prefixo!r}")
        novos[candidatos[0]] = nome
    return df.rename(columns=novos)[[nome for _, nome, _ in config.COLUNAS]]


def ler_respostas() -> pd.DataFrame:
    planilha = _cliente().open_by_key(config.SPREADSHEET_ID)
    valores = planilha.worksheet(config.ABA_RESPOSTAS).get_all_values()
    df = pd.DataFrame(valores[1:], columns=valores[0])
    return _renomear_colunas(df)


def ler_dicionario() -> pd.DataFrame:
    """Lê a aba de correções manuais, se existir (colunas: coluna, bruto, padronizado)."""
    planilha = _cliente().open_by_key(config.SPREADSHEET_ID)
    try:
        valores = planilha.worksheet(config.ABA_DICIONARIO).get_all_values()
    except gspread.WorksheetNotFound:
        return pd.DataFrame(columns=["coluna", "bruto", "padronizado"])
    return pd.DataFrame(valores[1:], columns=valores[0])
