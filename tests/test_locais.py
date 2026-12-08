"""Testes do reconhecimento de lugares. Rodar com: python -m pytest tests/"""

import pytest

from pipeline.locais import interpretar_locais, uf_de_estado


def lugares(texto, pista=None):
    locais, _ = interpretar_locais(texto, pista)
    return [(l["cidade"], l["uf"] or l["pais"]) for l in locais]


@pytest.mark.parametrize("texto, esperado", [
    # Formatos de UF
    ("Juiz de Fora (MG)", [("Juiz de Fora", "MG")]),
    ("Juiz de Fora/MG", [("Juiz de Fora", "MG")]),
    ("Juiz de Fora - MG", [("Juiz de Fora", "MG")]),
    ("Lavras-MG", [("Lavras", "MG")]),
    ("Bauru SP", [("Bauru", "SP")]),
    ("Piracicaba, SP", [("Piracicaba", "SP")]),
    ("Vitória - Espírito Santo", [("Vitória", "ES")]),
    ("Picos, Piauí", [("Picos", "PI")]),
    ("Niterói, Rio de Janeiro", [("Niterói", "RJ")]),
    ("rio de janeiro - rj", [("Rio de Janeiro", "RJ")]),
    ("SÃO PAULO/SP", [("São Paulo", "SP")]),
    # Caixa, acento, apelidos e erros de digitação
    ("Sao Paulo", [("São Paulo", "SP")]),
    ("IRETAMA ", [("Iretama", "PR")]),
    ("Ribeirao Preto", [("Ribeirão Preto", "SP")]),
    ("SÃO JOÃO DEL REI", [("São João del Rei", "MG")]),
    ("São João del-Rei", [("São João del Rei", "MG")]),
    ("Assu-RN", [("Açu", "RN")]),
    ("BH", [("Belo Horizonte", "MG")]),
    ("Floripa", [("Florianópolis", "SC")]),
    ("Campins SP", [("Campinas", "SP")]),
    ("Maracanau", [("Maracanaú", "CE")]),
    # Nomes com hífen ou com " e "
    ("Embu-Guaçu", [("Embu-Guaçu", "SP")]),
    ("Abreu e Lima", [("Abreu e Lima", "PE")]),
    ("Pontes e Lacerda - MT", [("Pontes e Lacerda", "MT")]),
    # Vários lugares
    ("Pelotas e Lages", [("Pelotas", "RS"), ("Lages", "SC")]),
    ("São Leopoldo/Novo Hamburgo", [("São Leopoldo", "RS"), ("Novo Hamburgo", "RS")]),
    ("Montes Claros, MG; Paris, França; Belo Horizonte, MG",
     [("Montes Claros", "MG"), ("Paris", "França"), ("Belo Horizonte", "MG")]),
    ("Campinas (Linguística) e São Paulo (Jornalismo)", [("Campinas", "SP"), ("São Paulo", "SP")]),
    # Exterior
    ("Lisboa, Portugal", [("Lisboa", "Portugal")]),
    ("Porto - Portugal", [("Porto", "Portugal")]),
    ("PORTO - PORTUGAL - UNIVERSIDADE DO PORTO", [("Porto", "Portugal")]),
    ("Porto Alegre", [("Porto Alegre", "RS")]),
    ("Toulouse (França)", [("Toulouse", "França")]),
    ("Franca/SP", [("Franca", "SP")]),
    ("Franca", [("Franca", "SP")]),
    ("Kent, Ohio (Estados Unidos)", [("Kent (Ohio)", "Estados Unidos")]),
    ("Detroit, Michigan, EUA", [("Detroit", "Estados Unidos")]),
    ("Berkeley / NYC / Paris / Toulouse",
     [("Berkeley", "Estados Unidos"), ("Nova York", "Estados Unidos"), ("Paris", "França"), ("Toulouse", "França")]),
    ("Madrid, Espanha", [("Madri", "Espanha")]),
    ("Suiça", [("", "Suíça")]),
    ("no exterior, Alemanha", [("", "Alemanha")]),
    ("Cidade do México, México", [("Cidade do México", "México")]),
    ("Toronto, Canadá", [("Toronto", "Canadá")]),
    # Texto com ruído
    ("Outros: Lagarto", [("Lagarto", "SE")]),
    ("UniCesumar, no polo de Bandeirantes", [("Bandeirantes", "PR")]),
    ("UFSJ - São João del Rei - MG", [("São João del Rei", "MG")]),
    # Vazios
    ("Não se aplica (não corresponde a minha formação)", []),
    ("Não fiz", []),
    ("-", []),
    ("", []),
])
def test_lugares(texto, esperado):
    assert lugares(texto) == esperado


def test_ambiguo_usa_pista_de_uf():
    assert lugares("Santa Maria", ["RN"]) == [("Santa Maria", "RN")]
    assert lugares("Santa Maria") == [("Santa Maria", "RS")]
    assert lugares("Viçosa", ["AL"]) == [("Viçosa", "AL")]


def test_ambiguo_sem_pista_e_sem_preferencia_fica_sem_coordenada():
    locais, avisos = interpretar_locais("Bom Sucesso")  # MG, PB, PR
    assert locais and locais[0]["lat"] is None
    assert any("vários estados" in a for a in avisos)


def test_uf_que_nao_bate_gera_aviso():
    _, avisos = interpretar_locais("Porto Velho - RS")
    assert any("não existe em RS" in a for a in avisos)


def test_cidade_estrangeira_desconhecida_usa_centro_do_pais():
    (local,), avisos = interpretar_locais("Guadalajara, México")
    assert (local["cidade"], local["pais"], local["aproximado"]) == ("Guadalajara", "México", True)
    assert any("sem coordenadas" in a for a in avisos)


def test_coordenadas_presentes():
    (local,), _ = interpretar_locais("Recife")
    assert local["lat"] == pytest.approx(-8.05, abs=0.1)
    assert local["lon"] == pytest.approx(-34.9, abs=0.1)


@pytest.mark.parametrize("texto, uf", [
    ("Minas Gerais", "MG"), ("Mato-Grosso", "MT"), ("mato grosso do sul", "MS"),
    ("SP", "SP"), ("Não se aplica (Estou fora do Brasil)", ""), ("Distrito Federal", "DF"),
])
def test_uf_de_estado(texto, uf):
    assert uf_de_estado(texto) == uf
