import pytest

from pipeline.categorias import interpretar_areas, interpretar_palavras_chave

EF = "Educação Física / Ciências do Esporte / Fisioterapia"
ECON = "Economia / Administração / Marketing / Turismo"


@pytest.mark.parametrize("texto, esperado", [
    ("Comunicação (jornalismo, audiovisual, mídias digitais, publicidade, relações públicas)", ["Comunicação"]),
    ("Artes (artes visuais, fotografia, audiovisual/cinema, design, artes cênicas, música, moda e áreas correlatas)", ["Artes"]),
    ("Letras/Linguística", ["Letras / Linguística"]),
    ("tenho duas graduações: Jornalismo e Educação Física", [EF, "Comunicação"]),
    ("Direito e Psicologia", ["Direito", "Psicologia"]),
    ("Ciências Contábeis ", [ECON]),
    ("Educação Especial", ["Pedagogia / Educação"]),
    ("Educação em Ciências e Matemática", ["Pedagogia / Educação"]),
    ("Ciências Sociais Aplicadas (Arquitetura e Urbanismo)", ["Arquitetura e Urbanismo"]),
    ("estudos do lazer", ["Estudos do Lazer"]),
    ("PATOLOGIA/ODONTOLOGIA", ["Odontologia"]),
    ("Nutrição", ["Nutrição"]),
    ("Não se Aplica (não tenho essa formação)", []),
])
def test_areas(texto, esperado):
    assert interpretar_areas(texto)[0] == esperado


def test_palavras_chave_opcoes_com_virgula_dentro():
    texto = ("Futebol de Mulheres, Profissionais da mídia no futebol: narradoras, jornalistas, comentaristas, "
             "Profissionais do Futebol: comissão técnica; Treinadoras/es; arbitragem, etc, "
             "Entidades, Confederações ou organizações desportivas, Profissionalização de jogodoras/es")
    opcoes, livres, _ = interpretar_palavras_chave(texto)
    assert opcoes == [
        "Futebol de Mulheres", "Profissionais da Mídia no Futebol",
        "Profissionais do Futebol (comissão técnica, treinadoras/es, arbitragem)",
        "Profissionalização de Jogadoras/es", "Entidades, Confederações ou Organizações Desportivas",
    ]
    assert livres == []


def test_palavras_chave_livres():
    opcoes, livres, _ = interpretar_palavras_chave(
        "Gênero, Saúde mental, Lazer, Pedagogia do futebol de mulheres, Marca e consumo; Diversidade, equidade e inclusão.")
    assert opcoes == ["Gênero", "Saúde Física / Mental"]
    assert livres == ["Lazer", "Pedagogia do futebol de mulheres", "Marca e consumo", "Diversidade, equidade e inclusão"]


def test_palavras_chave_padroniza_livres_repetidos():
    assert interpretar_palavras_chave("SAFs")[1] == ["SAF (Sociedade Anônima do Futebol)"]
    assert interpretar_palavras_chave("SAF")[1] == ["SAF (Sociedade Anônima do Futebol)"]


from pipeline.categorias import interpretar_grupos, limpar_grupos  # noqa: E402


@pytest.mark.parametrize("texto, esperado", [
    ("Não", ""), ("-", ""), ("Atualmente não integro nenhum grupo de pesquisa.", ""),
    ("Não, mas pertencia ao GEFuT", ""),
    ("Sim, pertenço. GRUCE - Grupo de Pesquisa", "GRUCE - Grupo de Pesquisa"),
    ("Sim, o LEOS - Laboratório", "LEOS - Laboratório"),
    ("Nenhum ligado ao doutorado. Grupo 1: Nesefis (Saúde) Grupo 2: LABIOMEC", "Nesefis (Saúde); LABIOMEC"),
    ("Faço parte do grupo de estudos do LEME (UERJ).", "LEME (UERJ)"),
    ("Grupo de pesquisa X -http://dgp.cnpq.br/dgp/espelhogrupo/1", "Grupo de pesquisa X"),
    ("Até o momento nenhum", ""),
    ("Grupo Corpo e Educação", "Grupo Corpo e Educação"),
])
def test_limpar_grupos(texto, esperado):
    assert limpar_grupos(texto)[0] == esperado


@pytest.mark.parametrize("texto, esperado", [
    ("Observatório Social do Futebol (LEME/UERJ)", ["LEME"]),
    ("Leme", ["LEME"]),
    ("Laboratório de Estudos em Mídia e Esporte (UERJ)", ["LEME"]),
    ("INCT Futebol, Navi - UFSC", ["INCT Futebol", "NAVI"]),
    ("GEAC (USP); GEFUT (UFMG)", ["GEFuT"]),
    ("Olé - FFLCH USP", ["OLÉ"]),
    ("GEPESEFE- Grupo de Estudos Socioculturais em Educação Física e Esporte", []),
    ("Rede Memória do Esporte Museu do Futebol", ["Rede de Memória do Esporte"]),
])
def test_interpretar_grupos(texto, esperado):
    assert [g["sigla"] for g in interpretar_grupos(texto)] == esperado


def test_corpo_so_com_ufba():
    assert [g["sigla"] for g in interpretar_grupos("GRUPO CORPO_UFBA")] == ["CORPO/UFBA"]
    assert [g["sigla"] for g in interpretar_grupos("Grupo Corpo e Educação")] == []
