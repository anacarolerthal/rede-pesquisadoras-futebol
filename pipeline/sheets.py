"""Acesso ao Google (planilha e fotos no Drive) com a conta de serviço."""

import json
import os
from functools import lru_cache

import gspread
import pandas as pd
from google.oauth2.service_account import Credentials

from . import config

ESCOPOS = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly",  # para baixar as fotos do formulário
]


@lru_cache(maxsize=1)
def credenciais() -> Credentials:
    """Chave da conta de serviço.

    No GitHub Actions a chave vem inteira na variável GOOGLE_SERVICE_ACCOUNT_JSON;
    localmente, vem de um arquivo apontado por GOOGLE_SERVICE_ACCOUNT_FILE.
    """
    conteudo = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if conteudo:
        return Credentials.from_service_account_info(json.loads(conteudo), scopes=ESCOPOS)
    caminho = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", ".secrets/service-account.json")
    return Credentials.from_service_account_file(caminho, scopes=ESCOPOS)


@lru_cache(maxsize=1)
def _planilha():
    return gspread.authorize(credenciais()).open_by_key(config.SPREADSHEET_ID)


def _renomear_colunas(df: pd.DataFrame) -> pd.DataFrame:
    """Troca os cabeçalhos longos do formulário pelos nomes curtos de config.COLUNAS.

    Se o formulário mudar e uma coluna sumir, o pipeline para com erro (e o GitHub avisa por
    e-mail), em vez de publicar dados incompletos.
    """
    novos = {}
    for prefixo, nome, _ in config.COLUNAS:
        candidatos = [c for c in df.columns if c.strip().startswith(prefixo) and c not in novos]
        if not candidatos:
            raise KeyError(f"Coluna não encontrada na planilha: {prefixo!r}")
        novos[candidatos[0]] = nome
    return df.rename(columns=novos)[[nome for _, nome, _ in config.COLUNAS]]


def ler_respostas() -> pd.DataFrame:
    valores = _planilha().worksheet(config.ABA_RESPOSTAS).get_all_values()
    df = pd.DataFrame(valores[1:], columns=valores[0])
    return _renomear_colunas(df)


def ler_dicionario() -> pd.DataFrame:
    """Aba opcional de correções manuais na planilha (colunas: coluna, bruto, padronizado).

    Serve para correções que envolvem dados pessoais e não devem ir para o repositório público.
    """
    try:
        valores = _planilha().worksheet(config.ABA_DICIONARIO).get_all_values()
    except gspread.WorksheetNotFound:
        return pd.DataFrame(columns=["coluna", "bruto", "padronizado"])
    if not valores:
        return pd.DataFrame(columns=["coluna", "bruto", "padronizado"])
    return pd.DataFrame(valores[1:], columns=valores[0])
