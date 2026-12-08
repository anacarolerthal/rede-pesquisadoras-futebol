"""Grava os arquivos públicos do site e os arquivos locais de conferência.

Públicos (docs/data/):
- pesquisadoras.json: um registro por pessoa, SEM etnia, PcD, gênero e idade/data de nascimento.
- estatisticas.json: só contagens totais desses campos privados, sem nenhum identificador.
- metadados.json: data da execução (garante um commit por semana).

Locais (data/, fora do git):
- pendencias.csv: avisos para revisão humana, com nome e valor bruto.
- respostas_tratadas.json: todos os campos limpos, inclusive os privados.
"""

import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PASTA_PUBLICA = Path("docs/data")
PASTA_LOCAL = Path("data")

FAIXAS_ETARIAS = [(0, 29, "até 29"), (30, 39, "30–39"), (40, 49, "40–49"), (50, 59, "50–59"), (60, 200, "60 ou mais")]


def _gravar_json(caminho: Path, conteudo) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(conteudo, ensure_ascii=False, indent=2), encoding="utf-8")


def registro_publico(r: dict, fotos: dict[str, str]) -> dict:
    publico = {k: v for k, v in r.items() if not k.startswith("_") and k not in ("foto_url_drive", "nome_completo")}
    publico["foto"] = fotos.get(r["id"])
    for campo in ("email", "linkedin", "lattes", "bio", "grupos_pesquisa"):
        publico[campo] = publico[campo] or None
    return publico


def estatisticas(registros: list[dict]) -> dict:
    privados = [r["_privado"] for r in registros]

    def contar(campo):
        c = Counter(p[campo] for p in privados if p[campo])
        faltam = len(privados) - sum(c.values())
        return dict(c.most_common()) | ({"Não informado": faltam} if faltam else {})

    faixas = Counter()
    for p in privados:
        if p["idade"] is None:
            faixas["Não informado"] += 1
            continue
        faixas[next(rotulo for ini, fim, rotulo in FAIXAS_ETARIAS if ini <= p["idade"] <= fim)] += 1
    ordem = [f[2] for f in FAIXAS_ETARIAS] + ["Não informado"]
    return {
        "total": len(registros),
        "identidade_etnico_racial": contar("etnia"),
        "pessoa_com_deficiencia": contar("pcd"),
        "identidade_de_genero": contar("genero"),
        "faixa_etaria": {k: faixas[k] for k in ordem if faixas[k]},
        "regiao_de_nascimento": dict(Counter(r["nascimento"]["regiao"] or "Não informado" for r in registros).most_common()),
        "regiao_de_atuacao": dict(Counter(r["atuacao"]["regiao"] or "Não informado" for r in registros).most_common()),
        "escolaridade": dict(Counter(r["escolaridade"] or "Não informado" for r in registros).most_common()),
    }


def gravar(registros: list[dict], pendencias: list[dict], resumo: dict, fotos: dict[str, str]) -> None:
    publicos = sorted((registro_publico(r, fotos) for r in registros), key=lambda x: x["nome"].lower())
    _gravar_json(PASTA_PUBLICA / "pesquisadoras.json", publicos)
    _gravar_json(PASTA_PUBLICA / "estatisticas.json", estatisticas(registros))
    agora = datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(timespec="seconds")
    _gravar_json(PASTA_PUBLICA / "metadados.json", {"atualizado_em": agora, "total_pesquisadoras": len(publicos)})

    PASTA_LOCAL.mkdir(parents=True, exist_ok=True)
    _gravar_json(PASTA_LOCAL / "respostas_tratadas.json", registros)
    with (PASTA_LOCAL / "pendencias.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "nome", "coluna", "valor", "aviso"])
        w.writeheader()
        w.writerows(pendencias)


def resumo_para_log(resumo: dict, pendencias: list[dict], contagem_fotos: dict) -> str:
    """Resumo SEM dados pessoais (o log do Actions é público em repositório público)."""
    por_coluna = Counter(p["coluna"] for p in pendencias)
    linhas = [
        f"Respostas na planilha: {resumo['respostas']}",
        f"Removidas a pedido: {resumo['removidas_a_pedido']} | repetidas descartadas: {resumo['repetidas']}",
        f"Publicadas: {resumo['publicadas']}",
        f"Fotos: {contagem_fotos}",
        f"Pendências para revisão: {len(pendencias)}",
    ]
    linhas += [f"  {coluna}: {n}" for coluna, n in por_coluna.most_common()]
    return "\n".join(linhas)
