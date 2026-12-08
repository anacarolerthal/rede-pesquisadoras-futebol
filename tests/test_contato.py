import pytest

from pipeline.contato import limpar_email, limpar_lattes, limpar_linkedin, trocar_links_de_lugar


@pytest.mark.parametrize("contato, login, esperado", [
    ("  Ana@USP.br ", "", "ana@usp.br"),
    ("ana@gmail.con", "", "ana@gmail.com"),
    ("mailto:ana@ufrj.br", "", "ana@ufrj.br"),
    ("paula@estudante.ufjf.b", "paula@estudante.ufjf.br", "paula@estudante.ufjf.br"),
    ("maira.p .guilhem@uneso.br", "maira.p.guilhem@unesp.br", "maira.p.guilhem@unesp.br"),
    ("anagmail.com", "ana@gmail.com", "ana@gmail.com"),
    # Endereços diferentes e válidos: mantém o que a pessoa escolheu como contato
    ("ana@hotmail.com", "ana@gmail.com", "ana@hotmail.com"),
    ("natali-siqueira@hotmail.com", "natalisiqueira21@gmail.com", "natali-siqueira@hotmail.com"),
    ("x@", "", ""),
    ("", "", ""),
])
def test_email(contato, login, esperado):
    assert limpar_email(contato, login)[0] == esperado


@pytest.mark.parametrize("texto, esperado", [
    ("https://www.linkedin.com/in/fulana-de-tal/", "https://www.linkedin.com/in/fulana-de-tal"),
    ("linkedin.com/in/fulana", "https://www.linkedin.com/in/fulana"),
    ("www.linkedin.com/in/fulana?utm_source=share", "https://www.linkedin.com/in/fulana"),
    ("https://br.linkedin.com/in/n%C3%BAbia-gondim-a34", "https://www.linkedin.com/in/núbia-gondim-a34"),
    ("https://www.linkedin.com/in/sabrina/g", "https://www.linkedin.com/in/sabrina"),
    ("https://www.linkedin.com/in/kaila/?isSelfProfile=true", "https://www.linkedin.com/in/kaila"),
    ("Confira o perfil de Fulana no LinkedIn https://br.linkedin.com/in/fulana", "https://www.linkedin.com/in/fulana"),
    ("https://www.linkedin.com/feed/", ""),
    ("https://www.linkedin.com/public-profile/settings/", ""),
    ("Fulana de Tal", ""),
    ("Não tenho", ""),
    ("", ""),
])
def test_linkedin(texto, esperado):
    assert limpar_linkedin(texto)[0] == esperado


@pytest.mark.parametrize("texto, esperado", [
    ("http://lattes.cnpq.br/1234567890123456", "http://lattes.cnpq.br/1234567890123456"),
    ("https://lattes.cnpq.br/1234567890123456/", "http://lattes.cnpq.br/1234567890123456"),
    ("lattes.cnpq.br/1234567890123456", "http://lattes.cnpq.br/1234567890123456"),
    (": http://lattes.cnpq.br/1234567890123456", "http://lattes.cnpq.br/1234567890123456"),
    ("ID Lattes: 1234567890123456", "http://lattes.cnpq.br/1234567890123456"),
    ("https://buscatextual.cnpq.br/buscatextual/visualizacv.do?id=K8124727A5&tokenCaptchar=abc",
     "http://buscatextual.cnpq.br/buscatextual/visualizacv.do?id=K8124727A5"),
    ("http://lattes.cnpq.br/123456789012345", ""),  # 15 dígitos
    ("https://wwws.cnpq.br/cvlattesweb/PKG_MENU.menu?f_cod=ABC#", ""),
    ("https://share.google/xyz", ""),
    ("https://www.escavador.com/sobre/1/fulana", ""),
    ("Não tenho", ""),
])
def test_lattes(texto, esperado):
    assert limpar_lattes(texto)[0] == esperado


def test_link_trocado_de_campo():
    li, la, avisos = trocar_links_de_lugar("", "https://www.linkedin.com/in/fulana")
    assert (li, la) == ("https://www.linkedin.com/in/fulana", "") and avisos
    li, la, avisos = trocar_links_de_lugar("http://lattes.cnpq.br/1234567890123456", "")
    assert (li, la) == ("", "http://lattes.cnpq.br/1234567890123456") and avisos
