"""Teste de ponta a ponta com uma resposta inventada."""

import json

import pandas as pd

from pipeline import config, exportar, limpeza

RESPOSTA = {
    "carimbo": "01/12/2026 10:00:00", "email_formulario": "fulana@gmail.com",
    "nome_completo": "FULANA DE TAL", "nome_social": "Fulana", "email": "Fulana@gmail.com",
    "email_publico": "SIM", "linkedin": "linkedin.com/in/fulana?x=1", "lattes": "ID Lattes: 1234567890123456",
    "identidade_etnico_racial": "Parda", "pcd": "Não", "data_nascimento": "05/03/1990",
    "identidade_genero": "Mulher cisgênera", "escolaridade": "Mestrado completo",
    "bolsista": "Sim, Mestrado, PIBID", "area_graduacao": "Jornalismo", "area_mestrado": "História",
    "area_doutorado": "Não se Aplica", "regiao_nascimento": "Nordeste", "estado_nascimento": "Bahia",
    "cidade_nascimento": "Salvador", "cidade_graduacao": "Juiz de Fora - MG", "cidade_mestrado": "Niterói",
    "cidade_doutorado": "Não se aplica", "cidade_posdoc": "Não se aplica",
    "instituicao_graduacao": "UFJF", "instituicao_mestrado": "UFF", "instituicao_doutorado": "Não se aplica",
    "regiao_atuacao": "Sudeste", "estado_atuacao": "Rio de Janeiro", "cidade_atuacao": "Rio de Janeiro",
    "palavras_chave": "Futebol de Mulheres, Gênero, SAFs", "grupos_pesquisa": "Sim. LEME/UERJ",
    "foto": "https://drive.google.com/open?id=" + "A" * 33, "mini_bio": "Pesquisadora  de futebol.",
}


def test_ponta_a_ponta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    df = pd.DataFrame([RESPOSTA, {**RESPOSTA, "carimbo": "02/12/2026 10:00:00", "mini_bio": "Bio nova."}])
    assert list(df.columns) == [nome for _, nome, _ in config.COLUNAS]
    registros, pendencias, resumo = limpeza.limpar(df)
    assert resumo["repetidas"] == 1 and len(registros) == 1
    exportar.gravar(registros, pendencias, resumo, {registros[0]["id"]: "data/fotos/x.jpg"})

    (p,) = json.loads((tmp_path / "docs/data/pesquisadoras.json").read_text())
    assert p["nome"] == "Fulana" and p["bio"] == "Bio nova."
    assert p["email"] == "fulana@gmail.com"
    assert p["lattes"] == "http://lattes.cnpq.br/1234567890123456"
    assert p["atuacao"]["locais"][0]["cidade"] == "Rio de Janeiro"
    assert p["formacao"]["graduacao"]["instituicoes"][0]["sigla"] == "UFJF"
    assert p["bolsas"] == ["Mestrado", "PIBID"]
    assert [g["sigla"] for g in p["grupos"]] == ["LEME"]
    assert p["nascimento"]["locais"][0]["cidade"] == "Salvador" and p["nascimento"]["regiao"] == "Nordeste"
    texto = (tmp_path / "docs/data/pesquisadoras.json").read_text()
    for sensivel in ("Parda", "cisgênera", "1990", "05/03", "\"etnia\"", "\"idade\"", "FULANA DE TAL"):
        assert sensivel not in texto

    est = json.loads((tmp_path / "docs/data/estatisticas.json").read_text())
    assert est["identidade_etnico_racial"] == {"Parda": 1}
    assert "fulana" not in json.dumps(est).lower()


def test_email_nao_publico_e_remocao(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    df = pd.DataFrame([{**RESPOSTA, "email_publico": "Não"}])
    (r,), _, _ = limpeza.limpar(df)
    assert r["email"] == ""
    dic = pd.DataFrame([{"coluna": "_remover", "bruto": "fulana@gmail.com", "padronizado": "", "pessoa": ""}])
    registros, _, resumo = limpeza.limpar(df, dic)
    assert registros == [] and resumo["removidas_a_pedido"] == 1
