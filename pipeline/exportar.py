"""Seleciona os campos públicos e grava o JSON consumido pelo site."""

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import config


def para_json(df: pd.DataFrame, caminho: str = config.SAIDA_JSON) -> int:
    publico = df[config.CAMPOS_PUBLICOS].copy()
    # E-mail só aparece para quem autorizou contato público
    autorizou = df["email_publico"].str.strip().str.lower().eq("sim")
    publico["email"] = df["email"].where(autorizou, "")

    registros = publico.to_dict(orient="records")
    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(registros, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(registros)


def metadados(total: int, caminho: str = config.SAIDA_METADADOS) -> None:
    """Grava a data da execução. Como ela muda toda vez, garante um commit a cada rodada,
    o que impede o GitHub de desativar o agendamento após 60 dias sem atividade."""
    agora = datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(timespec="seconds")
    conteudo = {"atualizado_em": agora, "total_pesquisadoras": total}
    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(conteudo, ensure_ascii=False, indent=2), encoding="utf-8")
