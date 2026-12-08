import pytest

from pipeline.instituicoes import interpretar_instituicoes


def siglas(texto, uf="", cidade=""):
    return [r["sigla"] or r["nome"] for r in interpretar_instituicoes(texto, uf, cidade)[0]]


@pytest.mark.parametrize("texto, esperado", [
    ("USP - São Paulo", ["USP"]),
    ("Universidade de São Paulo", ["USP"]),
    ("usp", ["USP"]),
    ("UFSC- Santa Catarina", ["UFSC"]),
    ("Unicamp - Universidade Estadual de Campinas", ["UNICAMP"]),
    ("Universidades Estadual de Campinas (UNICAMP)", ["UNICAMP"]),
    ("UNB - Universidade de Brasilia", ["UnB"]),
    ("UFPEL - Universidade Federal de Pelotas", ["UFPel"]),
    ("PUC- Minas", ["PUC Minas"]),
    ("PUC - São Paulo", ["PUC-SP"]),
    ("PUCRS - Rio Grande do Sul", ["PUCRS"]),
    ("PUC-PR - Paraná", ["PUCPR"]),
    ("Universidade Federal de São Carlos", ["UFSCar"]),
    ("Universidade Estadual do Centro-Oeste", ["UNICENTRO"]),
    ("Unesa", ["Estácio"]),
    ("Facos. Atual UniCnec", ["UNICNEC"]),
    ("Zuerich Universitaet", ["UZH"]),
    ("Université de Paris V - Sorbonne", ["Paris Cité"]),
    ("The Fletcher School at the Tufts University", ["Tufts"]),
    ("UNIVERSIDADE DO PORTO - PORTO - PORTUGAL", ["U.Porto"]),
    # Mais de uma
    ("Unicamp e Cásper Líbero", ["UNICAMP", "FCL"]),
    ("UFCSPA (Psicologia) e FMP (Direito)", ["UFCSPA", "FMP"]),
    ("UEM - Universidade Estadual de Maringá e Duke University (USA)", ["UEM", "Duke"]),
    # Palavras comuns que também são siglas não disparam em minúsculas
    ("uma universidade", ["Uma universidade"]),
    # Vazios
    ("Não se aplica.", []),
    ("Não tenho essa formação", []),
    ("Só tenho especialização", []),
    ("EM ANDAMENTO", []),
    ("-", []),
    # Fora da tabela: mantém o texto
    ("Ceppe - São Paulo", ["Ceppe - São Paulo"]),
])
def test_instituicoes(texto, esperado):
    assert siglas(texto) == esperado


def test_puc_generica_pela_cidade():
    assert siglas("UFMG E PUC (2 graduações)", "MG", "Belo Horizonte") == ["UFMG", "PUC Minas"]
    assert siglas("PUC", "SP", "Campinas") == ["PUC-Campinas"]
    assert siglas("PUC", "RJ", "Rio de Janeiro") == ["PUC-Rio"]


def test_duas_sem_separador_fica_a_da_cidade():
    assert siglas("UFSC - Centro Universitário São Camilo", "SP", "São Paulo") == ["São Camilo"]
