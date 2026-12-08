"""Aplica todas as regras de limpeza a cada resposta e monta um registro por pesquisadora.

Ordem:
1. Correções manuais (pipeline/referencias/correcoes.csv + aba "Dicionário" da planilha)
   substituem o valor bruto antes das regras. Coluna especial "_remover": e-mail de login de
   quem pediu para sair do mapa.
2. Respostas repetidas da mesma pessoa (mesmo e-mail de login ou mesmo nome): vale a mais recente.
3. Regras de cada coluna (módulos nomes, contato, locais, instituicoes, categorias).

Saída: lista de registros completos (inclusive campos privados) + lista de pendências.
Quem decide o que vai para o site é exportar.py.
"""

import csv
import hashlib
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from . import categorias, contato, instituicoes, locais, nomes
from .texto import chave, limpar_espacos

CORRECOES_REPO = Path(__file__).parent / "referencias" / "correcoes.csv"


# --------------------------------------------------------------------------------------
# Correções manuais
# --------------------------------------------------------------------------------------

def carregar_correcoes(dicionario: pd.DataFrame | None = None) -> dict[tuple[str, str, str], str]:
    """Chave: (coluna, valor bruto normalizado, pessoa). "pessoa" é o id público da pesquisadora
    (campo "id" do JSON) quando a correção vale só para ela; vazio vale para qualquer pessoa."""
    correcoes = {}
    with CORRECOES_REPO.open(encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            pessoa = (linha.get("pessoa") or "").strip()
            correcoes[(linha["coluna"].strip(), chave(linha["bruto"]), pessoa)] = linha["padronizado"]
    if dicionario is not None and not dicionario.empty:
        for _, linha in dicionario.iterrows():
            coluna = limpar_espacos(linha.get("coluna", ""))
            if coluna:
                pessoa = limpar_espacos(linha.get("pessoa", ""))
                correcoes[(coluna, chave(linha.get("bruto", "")), pessoa)] = limpar_espacos(linha.get("padronizado", ""))
    return correcoes


def aplicar_correcoes(df: pd.DataFrame, correcoes: dict) -> pd.DataFrame:
    df = df.copy()
    ids = [_id(r) for _, r in df.iterrows()]
    for coluna in df.columns:
        novos = []
        for pessoa, v in zip(ids, df[coluna]):
            k = chave(v)
            if (coluna, k, pessoa) in correcoes:
                v = correcoes[(coluna, k, pessoa)]
            elif (coluna, k, "") in correcoes:
                v = correcoes[(coluna, k, "")]
            novos.append(v)
        df[coluna] = novos
    remover = {bruto for (coluna, bruto, _) in correcoes if coluna == "_remover"}
    if remover:
        df = df[~df["email_formulario"].map(chave).isin(remover)]
    return df


# --------------------------------------------------------------------------------------
# Duplicatas
# --------------------------------------------------------------------------------------

def _quando(carimbo: str) -> datetime:
    for formato in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(carimbo.strip(), formato)
        except ValueError:
            pass
    return datetime.min


def remover_repetidas(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Mesma pessoa respondeu de novo (para atualizar dados): fica a resposta mais recente."""
    df = df.assign(_quando=df["carimbo"].map(_quando)).sort_values("_quando")
    antes = len(df)
    df = df[~df["email_formulario"].map(chave).duplicated(keep="last") | (df["email_formulario"].map(chave) == "")]
    df = df[~df["nome_completo"].map(chave).duplicated(keep="last") | (df["nome_completo"].map(chave) == "")]
    return df.drop(columns="_quando"), antes - len(df)


# --------------------------------------------------------------------------------------
# Uma pessoa
# --------------------------------------------------------------------------------------

def _id(r) -> str:
    base = chave(r["email_formulario"]) or chave(r["nome_completo"]) or r["carimbo"]
    return hashlib.sha256(base.encode()).hexdigest()[:10]


def _idade(nascimento: str) -> int | None:
    try:
        d = datetime.strptime(nascimento.strip(), "%d/%m/%Y").date()
    except ValueError:
        return None
    hoje = date.today()
    idade = hoje.year - d.year - ((hoje.month, hoje.day) < (d.month, d.day))
    return idade if 14 <= idade <= 100 else None


def limpar_pessoa(r) -> tuple[dict, list[tuple[str, str, str]]]:
    """Devolve (registro, [(coluna, valor_bruto, aviso)])."""
    pend: list[tuple[str, str, str]] = []

    def anota(coluna, avisos):
        for a in avisos:
            pend.append((coluna, r.get(coluna, ""), a))

    # Nome
    completo, a = nomes.limpar_nome(r["nome_completo"]); anota("nome_completo", a)
    social, a = nomes.limpar_nome_social(r["nome_social"]); anota("nome_social", a)
    nome, a = nomes.nome_de_exibicao(completo, social)
    anota("nome_social", a)

    # Contato
    email, a = contato.limpar_email(r["email"], r["email_formulario"]); anota("email", a)
    linkedin_bruto, lattes_bruto, a = contato.trocar_links_de_lugar(r["linkedin"], r["lattes"]); anota("linkedin", a)
    linkedin, a = contato.limpar_linkedin(linkedin_bruto); anota("linkedin", a)
    lattes, a = contato.limpar_lattes(lattes_bruto); anota("lattes", a)

    # Atuação
    uf_atuacao_marcada = locais.uf_de_estado(r["estado_atuacao"])
    uf_nasc_marcada = locais.uf_de_estado(r["estado_nascimento"])
    lugares, a = locais.interpretar_locais(r["cidade_atuacao"], [uf_atuacao_marcada])
    anota("cidade_atuacao", [x for x in a if "lugares na mesma" not in x])
    info, a, lugares = locais.estado_e_regiao(lugares, r["estado_atuacao"], r["regiao_atuacao"])
    anota("estado_atuacao", a)
    atuacao = {**info, "locais": lugares}

    # Nascimento (público: perfil e mapa)
    lugares_n, _ = locais.interpretar_locais(r["cidade_nascimento"], [uf_nasc_marcada])
    info_n, _, lugares_n = locais.estado_e_regiao(lugares_n, r["estado_nascimento"], r["regiao_nascimento"])
    nascimento = {**info_n, "locais": lugares_n}

    # Formação
    formacao = {}
    for nivel in ("graduacao", "mestrado", "doutorado"):
        insts, _ = instituicoes.interpretar_instituicoes(r[f"instituicao_{nivel}"])
        pistas = [i["local"] for i in insts if len(i["local"]) == 2] + [uf_atuacao_marcada, uf_nasc_marcada]
        lugares_f, a = locais.interpretar_locais(r[f"cidade_{nivel}"], pistas)
        anota(f"cidade_{nivel}", [x for x in a if "lugares na mesma" not in x and "nenhum lugar" not in x])
        uf_curso = lugares_f[0]["uf"] if lugares_f else ""
        cidade_curso = lugares_f[0]["cidade"] if lugares_f else ""
        insts, a = instituicoes.interpretar_instituicoes(r[f"instituicao_{nivel}"], uf_curso, cidade_curso)
        anota(f"instituicao_{nivel}", a)
        areas, a = categorias.interpretar_areas(r[f"area_{nivel}"])
        anota(f"area_{nivel}", a)
        if areas or insts or lugares_f:
            formacao[nivel] = {"areas": areas, "instituicoes": insts, "locais": lugares_f}
    lugares_pd, a = locais.interpretar_locais(r["cidade_posdoc"], [uf_atuacao_marcada])
    if lugares_pd:
        formacao["posdoc"] = {"locais": lugares_pd}

    # Pesquisa
    palavras, livres, a = categorias.interpretar_palavras_chave(r["palavras_chave"]); anota("palavras_chave", a)
    grupos_texto, _ = categorias.limpar_grupos(r["grupos_pesquisa"])
    grupos = categorias.interpretar_grupos(grupos_texto)

    # Perfil
    bio = "\n".join(limpar_espacos(p) for p in str(r["mini_bio"]).splitlines() if limpar_espacos(p))
    escolaridade = limpar_espacos(r["escolaridade"])
    if escolaridade.startswith("Graduação") and "mestrado" in formacao:
        pend.append(("escolaridade", escolaridade, "escolaridade 'graduação', mas informou mestrado"))
    if escolaridade.startswith("Mestrado") and "doutorado" in formacao and "andamento" not in escolaridade.lower():
        pend.append(("escolaridade", escolaridade, "escolaridade 'mestrado', mas informou doutorado"))

    idade = _idade(r["data_nascimento"])
    if r["data_nascimento"].strip() and idade is None:
        pend.append(("data_nascimento", r["data_nascimento"], "data de nascimento inválida"))

    registro = {
        "id": _id(r),
        "nome": nome,
        "nome_completo": completo,
        "email": email if contato.resposta_sim(r["email_publico"]) else "",
        "linkedin": linkedin,
        "lattes": lattes,
        "foto_url_drive": r["foto"].strip(),
        "bio": bio,
        "escolaridade": escolaridade,
        "bolsas": categorias.interpretar_bolsas(r["bolsista"]),
        "atuacao": atuacao,
        "nascimento": nascimento,
        "formacao": formacao,
        "palavras_chave": palavras,
        "palavras_chave_outras": livres,
        "grupos_pesquisa": grupos_texto,
        "grupos": grupos,
        # --- privados: nunca vão para o JSON por pessoa ---
        "_privado": {
            "etnia": limpar_espacos(r["identidade_etnico_racial"]),
            "pcd": limpar_espacos(r["pcd"]),
            "genero": limpar_espacos(r["identidade_genero"]),
            "idade": idade,
        },
    }
    return registro, pend


def limpar(df: pd.DataFrame, dicionario: pd.DataFrame | None = None) -> tuple[list[dict], list[dict], dict]:
    correcoes = carregar_correcoes(dicionario)
    total_bruto = len(df)
    df = aplicar_correcoes(df, correcoes)
    removidas_pedido = total_bruto - len(df)
    df, repetidas = remover_repetidas(df)
    registros, pendencias = [], []
    for _, r in df.iterrows():
        registro, pend = limpar_pessoa(r)
        if not registro["nome"]:
            pendencias.append({"id": registro["id"], "nome": "", "coluna": "nome", "valor": "", "aviso": "sem nome: fora do site"})
            continue
        registros.append(registro)
        for coluna, valor, aviso in pend:
            pendencias.append({"id": registro["id"], "nome": registro["nome"], "coluna": coluna, "valor": valor, "aviso": aviso})
    resumo = {"respostas": total_bruto, "removidas_a_pedido": removidas_pedido, "repetidas": repetidas,
              "publicadas": len(registros)}
    return registros, pendencias, resumo
