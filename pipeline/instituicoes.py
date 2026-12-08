"""Reconhecimento de instituições de ensino em texto livre.

A tabela INSTITUICOES tem uma linha por instituição: sigla, nome oficial, UF (ou país, para o
exterior) e apelidos (grafias alternativas). Uma instituição nova que aparecer nas respostas
entra aqui com uma linha.

O reconhecimento procura, no texto, a sigla como palavra isolada ("UFF", "Unicamp") ou
o nome/apelido por extenso ("Universidade Federal Fluminense"). O que não for reconhecido
é mantido como a pessoa escreveu (só com espaços e caixa corrigidos) e vira aviso.
"""

import re
from functools import lru_cache

from .texto import capitalizar_rotulo, chave, eh_negativa, limpar_espacos

# (sigla, nome, uf_ou_pais, [apelidos])
INSTITUICOES = [
    # --- Federais -------------------------------------------------------------------
    ("UFAC", "Universidade Federal do Acre", "AC", []),
    ("UFAL", "Universidade Federal de Alagoas", "AL", []),
    ("UNIFAP", "Universidade Federal do Amapá", "AP", []),
    ("UFAM", "Universidade Federal do Amazonas", "AM", []),
    ("UFBA", "Universidade Federal da Bahia", "BA", []),
    ("UFRB", "Universidade Federal do Recôncavo da Bahia", "BA", []),
    ("UFOB", "Universidade Federal do Oeste da Bahia", "BA", []),
    ("UFSB", "Universidade Federal do Sul da Bahia", "BA", []),
    ("UNIVASF", "Universidade Federal do Vale do São Francisco", "PE", []),
    ("UFC", "Universidade Federal do Ceará", "CE", []),
    ("UFCA", "Universidade Federal do Cariri", "CE", []),
    ("UNILAB", "Universidade da Integração Internacional da Lusofonia Afro-Brasileira", "CE",
     ["universidade federal da lusofonia afro brasileira", "lusofonia afro brasileira"]),
    ("UnB", "Universidade de Brasília", "DF", []),
    ("UFES", "Universidade Federal do Espírito Santo", "ES", []),
    ("UFG", "Universidade Federal de Goiás", "GO", []),
    ("UFCAT", "Universidade Federal de Catalão", "GO", []),
    ("UFJ", "Universidade Federal de Jataí", "GO", []),
    ("UFMA", "Universidade Federal do Maranhão", "MA", []),
    ("UFMT", "Universidade Federal de Mato Grosso", "MT", []),
    ("UFR", "Universidade Federal de Rondonópolis", "MT", []),
    ("UFMS", "Universidade Federal de Mato Grosso do Sul", "MS", []),
    ("UFGD", "Universidade Federal da Grande Dourados", "MS", []),
    ("UFMG", "Universidade Federal de Minas Gerais", "MG", []),
    ("UFOP", "Universidade Federal de Ouro Preto", "MG", []),
    ("UFV", "Universidade Federal de Viçosa", "MG", []),
    ("UFJF", "Universidade Federal de Juiz de Fora", "MG", []),
    ("UFU", "Universidade Federal de Uberlândia", "MG", []),
    ("UFTM", "Universidade Federal do Triângulo Mineiro", "MG", []),
    ("UFLA", "Universidade Federal de Lavras", "MG", []),
    ("UFSJ", "Universidade Federal de São João del-Rei", "MG", []),
    ("UNIFAL", "Universidade Federal de Alfenas", "MG", []),
    ("UNIFEI", "Universidade Federal de Itajubá", "MG", []),
    ("UFVJM", "Universidade Federal dos Vales do Jequitinhonha e Mucuri", "MG",
     ["universidade federal dos vales do jequinhonha e mucuri"]),
    ("UFPA", "Universidade Federal do Pará", "PA", []),
    ("UFRA", "Universidade Federal Rural da Amazônia", "PA", []),
    ("UFOPA", "Universidade Federal do Oeste do Pará", "PA", []),
    ("UNIFESSPA", "Universidade Federal do Sul e Sudeste do Pará", "PA", []),
    ("UFPB", "Universidade Federal da Paraíba", "PB", []),
    ("UFCG", "Universidade Federal de Campina Grande", "PB", []),
    ("UFPE", "Universidade Federal de Pernambuco", "PE", []),
    ("UFRPE", "Universidade Federal Rural de Pernambuco", "PE", []),
    ("UFAPE", "Universidade Federal do Agreste de Pernambuco", "PE", []),
    ("UFPI", "Universidade Federal do Piauí", "PI", []),
    ("UFDPar", "Universidade Federal do Delta do Parnaíba", "PI", []),
    ("UFPR", "Universidade Federal do Paraná", "PR", []),
    ("UTFPR", "Universidade Tecnológica Federal do Paraná", "PR", []),
    ("UNILA", "Universidade Federal da Integração Latino-Americana", "PR", []),
    ("UFFS", "Universidade Federal da Fronteira Sul", "SC", []),
    ("UFRJ", "Universidade Federal do Rio de Janeiro", "RJ", []),
    ("UFF", "Universidade Federal Fluminense", "RJ", []),
    ("UFRRJ", "Universidade Federal Rural do Rio de Janeiro", "RJ", ["rural do rio de janeiro"]),
    ("UNIRIO", "Universidade Federal do Estado do Rio de Janeiro", "RJ", []),
    ("UFRN", "Universidade Federal do Rio Grande do Norte", "RN", []),
    ("UFERSA", "Universidade Federal Rural do Semi-Árido", "RN", []),
    ("UFRGS", "Universidade Federal do Rio Grande do Sul", "RS", []),
    ("UFSM", "Universidade Federal de Santa Maria", "RS", []),
    ("UFPel", "Universidade Federal de Pelotas", "RS", []),
    ("FURG", "Universidade Federal do Rio Grande", "RS", []),
    ("UNIPAMPA", "Universidade Federal do Pampa", "RS", []),
    ("UFCSPA", "Universidade Federal de Ciências da Saúde de Porto Alegre", "RS", []),
    ("UNIR", "Universidade Federal de Rondônia", "RO", []),
    ("UFRR", "Universidade Federal de Roraima", "RR", []),
    ("UFSC", "Universidade Federal de Santa Catarina", "SC", []),
    ("UFS", "Universidade Federal de Sergipe", "SE", []),
    ("UNIFESP", "Universidade Federal de São Paulo", "SP", []),
    ("UFSCar", "Universidade Federal de São Carlos", "SP", []),
    ("UFABC", "Universidade Federal do ABC", "SP", []),
    ("UFT", "Universidade Federal do Tocantins", "TO", []),
    ("UFNT", "Universidade Federal do Norte do Tocantins", "TO", []),
    # --- Estaduais ------------------------------------------------------------------
    ("USP", "Universidade de São Paulo", "SP", []),
    ("UNICAMP", "Universidade Estadual de Campinas", "SP", []),
    ("UNESP", "Universidade Estadual Paulista Júlio de Mesquita Filho", "SP", ["universidade estadual paulista"]),
    ("UERJ", "Universidade do Estado do Rio de Janeiro", "RJ", []),
    ("UENF", "Universidade Estadual do Norte Fluminense Darcy Ribeiro", "RJ", []),
    ("UEL", "Universidade Estadual de Londrina", "PR", []),
    ("UEM", "Universidade Estadual de Maringá", "PR", []),
    ("UEPG", "Universidade Estadual de Ponta Grossa", "PR", []),
    ("UNICENTRO", "Universidade Estadual do Centro-Oeste", "PR", []),
    ("UNIOESTE", "Universidade Estadual do Oeste do Paraná", "PR", []),
    ("UENP", "Universidade Estadual do Norte do Paraná", "PR", []),
    ("UNESPAR", "Universidade Estadual do Paraná", "PR", []),
    ("UNEB", "Universidade do Estado da Bahia", "BA", []),
    ("UESB", "Universidade Estadual do Sudoeste da Bahia", "BA", ["universidades estadual do sudoeste da bahia"]),
    ("UESC", "Universidade Estadual de Santa Cruz", "BA", []),
    ("UEFS", "Universidade Estadual de Feira de Santana", "BA", []),
    ("UECE", "Universidade Estadual do Ceará", "CE", []),
    ("URCA", "Universidade Regional do Cariri", "CE", []),
    ("UEPB", "Universidade Estadual da Paraíba", "PB", []),
    ("UPE", "Universidade de Pernambuco", "PE", []),
    ("UESPI", "Universidade Estadual do Piauí", "PI", []),
    ("UERN", "Universidade do Estado do Rio Grande do Norte", "RN", []),
    ("UEMA", "Universidade Estadual do Maranhão", "MA", []),
    ("UEPA", "Universidade do Estado do Pará", "PA", []),
    ("UEA", "Universidade do Estado do Amazonas", "AM", []),
    ("UEG", "Universidade Estadual de Goiás", "GO", []),
    ("UNIMONTES", "Universidade Estadual de Montes Claros", "MG", []),
    ("UEMG", "Universidade do Estado de Minas Gerais", "MG", []),
    ("UDESC", "Universidade do Estado de Santa Catarina", "SC", []),
    ("UERGS", "Universidade Estadual do Rio Grande do Sul", "RS", []),
    ("UNEMAT", "Universidade do Estado de Mato Grosso", "MT", []),
    ("UEMS", "Universidade Estadual de Mato Grosso do Sul", "MS", []),
    ("UNEAL", "Universidade Estadual de Alagoas", "AL", []),
    ("UNITINS", "Universidade Estadual do Tocantins", "TO", []),
    # --- Institutos federais (os mais comuns; outros entram como texto) --------------
    ("IFPB", "Instituto Federal da Paraíba", "PB", []),
    ("IFRN", "Instituto Federal do Rio Grande do Norte", "RN", []),
    ("IFSP", "Instituto Federal de São Paulo", "SP", []),
    ("IFSULDEMINAS", "Instituto Federal do Sul de Minas Gerais", "MG", ["instituto federal do sul de minas"]),
    ("IFMG", "Instituto Federal de Minas Gerais", "MG", []),
    ("IFRJ", "Instituto Federal do Rio de Janeiro", "RJ", []),
    ("IFBA", "Instituto Federal da Bahia", "BA", []),
    ("IFCE", "Instituto Federal do Ceará", "CE", []),
    ("IFPE", "Instituto Federal de Pernambuco", "PE", []),
    ("IFSC", "Instituto Federal de Santa Catarina", "SC", []),
    ("IFRS", "Instituto Federal do Rio Grande do Sul", "RS", []),
    ("IFG", "Instituto Federal de Goiás", "GO", []),
    # --- Comunitárias, confessionais e privadas -------------------------------------
    ("PUC-SP", "Pontifícia Universidade Católica de São Paulo", "SP", ["puc sao paulo", "puc sp", "pucsp"]),
    ("PUC-Rio", "Pontifícia Universidade Católica do Rio de Janeiro", "RJ", ["puc rio", "puc rj"]),
    ("PUC Minas", "Pontifícia Universidade Católica de Minas Gerais", "MG", ["puc minas", "puc mg"]),
    ("PUC-Campinas", "Pontifícia Universidade Católica de Campinas", "SP", ["puc campinas", "puccamp"]),
    ("PUCPR", "Pontifícia Universidade Católica do Paraná", "PR", ["puc pr", "puc parana"]),
    ("PUCRS", "Pontifícia Universidade Católica do Rio Grande do Sul", "RS", ["puc rs", "puc rio grande do sul"]),
    ("PUC Goiás", "Pontifícia Universidade Católica de Goiás", "GO", ["puc goias", "puc go"]),
    ("UNICAP", "Universidade Católica de Pernambuco", "PE", []),
    ("UCSal", "Universidade Católica do Salvador", "BA", []),
    ("Mackenzie", "Universidade Presbiteriana Mackenzie", "SP", ["upm"]),
    ("FGV", "Fundação Getulio Vargas", "", ["fundacao getulio vargas"]),
    ("FCL", "Faculdade Cásper Líbero", "SP", ["casper libero"]),
    ("ESPM", "Escola Superior de Propaganda e Marketing", "SP", []),
    ("FESPSP", "Fundação Escola de Sociologia e Política de São Paulo", "SP",
     ["fundacao de sociologia e politica"]),
    ("UMESP", "Universidade Metodista de São Paulo", "SP", ["universidade metodista de sao paulo"]),
    ("UNIMEP", "Universidade Metodista de Piracicaba", "SP", ["universidade metodista de piracicaba"]),
    ("UNISAGRADO", "Centro Universitário Sagrado Coração", "SP", []),
    ("USF", "Universidade São Francisco", "SP", []),
    ("UNIFRAN", "Universidade de Franca", "SP", []),
    ("UNISA", "Universidade Santo Amaro", "SP", []),
    ("São Camilo", "Centro Universitário São Camilo", "SP", ["centro universitario sao camilo", "centro universitario sao camili"]),
    ("UNIP", "Universidade Paulista", "SP", []),
    ("Metrocamp", "Faculdade Metropolitana de Campinas", "SP", []),
    ("ESAMC", "Escola Superior de Administração, Marketing e Comunicação", "", []),
    ("FHO", "Fundação Hermínio Ometto", "SP", []),
    ("UNIARA", "Universidade de Araraquara", "SP", []),
    ("Anhembi Morumbi", "Universidade Anhembi Morumbi", "SP", []),
    ("UNINOVE", "Universidade Nove de Julho", "SP", []),
    ("UNIFOR", "Universidade de Fortaleza", "CE", []),
    ("UNISC", "Universidade de Santa Cruz do Sul", "RS", []),
    ("ULBRA", "Universidade Luterana do Brasil", "RS", []),
    ("UPF", "Universidade de Passo Fundo", "RS", []),
    ("UniRitter", "Centro Universitário Ritter dos Reis", "RS", []),
    ("UNISINOS", "Universidade do Vale do Rio dos Sinos", "RS", []),
    ("UNICNEC", "Centro Universitário Cenecista de Osório", "RS", ["facos"]),
    ("FMP", "Fundação Escola Superior do Ministério Público", "RS", []),
    ("UNESC", "Universidade do Extremo Sul Catarinense", "SC", []),
    ("UNIVALI", "Universidade do Vale do Itajaí", "SC", []),
    ("IELUSC", "Faculdade IELUSC", "SC", []),
    ("UNIASSELVI", "Centro Universitário Leonardo da Vinci", "", []),
    ("Unicesumar", "Universidade Cesumar", "", []),
    ("UTP", "Universidade Tuiuti do Paraná", "PR", ["universidade tuiuti"]),
    ("UniBrasil", "Centro Universitário UniBrasil", "PR", []),
    ("UniFOA", "Centro Universitário de Volta Redonda", "RJ", []),
    ("UVA", "Universidade Veiga de Almeida", "RJ", ["veiga de almeida"]),
    ("Estácio", "Universidade Estácio de Sá", "RJ", ["unesa", "estacio de sa", "estacio"]),
    ("UCB-RJ", "Universidade Castelo Branco", "RJ", ["universidade castelo branco"]),
    ("UGF", "Universidade Gama Filho", "RJ", ["gama filho"]),
    ("UNIVERSO", "Universidade Salgado de Oliveira", "", ["salgado de oliveira"]),
    ("UNA", "Centro Universitário UNA", "MG", []),
    ("UNIFEMM", "Centro Universitário de Sete Lagoas", "MG", []),
    ("FEPI", "Centro Universitário de Itajubá", "MG", []),
    ("UNIFG", "Centro Universitário dos Guararapes", "PE", ["faculdade dos guararapes"]),
    ("IDP", "Instituto Brasileiro de Ensino, Desenvolvimento e Pesquisa", "DF", []),
    ("CEUB", "Centro Universitário de Brasília", "DF", []),
    ("UCB", "Universidade Católica de Brasília", "DF", ["universidade catolica de brasilia"]),
    ("UNIFACS", "Universidade Salvador", "BA", []),
    ("Faculdade da Cidade", "Faculdade da Cidade", "RJ", ["faculdade da cidade"]),
    # --- Exterior -------------------------------------------------------------------
    ("U.Porto", "Universidade do Porto", "Portugal", ["universidade do porto", "uporto", "u porto"]),
    ("NOVA", "Universidade NOVA de Lisboa", "Portugal", ["universidade nova de lisboa"]),
    ("ULisboa", "Universidade de Lisboa", "Portugal", ["universidade de lisboa"]),
    ("UC", "Universidade de Coimbra", "Portugal", ["universidade de coimbra"]),
    ("UFP-PT", "Universidade Fernando Pessoa", "Portugal", ["universidade fernando pessoa"]),
    ("IADE", "IADE – Faculdade de Design, Tecnologia e Comunicação", "Portugal", []),
    ("UNSAM", "Universidad Nacional de San Martín", "Argentina", ["universidade nacional de san martin"]),
    ("DSHS", "Universidade Alemã do Esporte de Colônia (Deutsche Sporthochschule Köln)", "Alemanha",
     ["universidade alema do esporte", "deutsche sporthochschule"]),
    ("DIT", "Deggendorf Institute of Technology", "Alemanha", ["deggendorf institute of technology"]),
    ("UZH", "Universidade de Zurique", "Suíça", ["zuerich universitaet", "universitat zurich", "universitaet zuerich",
                                                 "universidade de zurique", "university of zurich"]),
    ("Tufts", "Tufts University", "Estados Unidos", ["tufts university", "fletcher school"]),
    ("KSU", "Kent State University", "Estados Unidos", ["kent state university"]),
    ("Duke", "Duke University", "Estados Unidos", ["duke university"]),
    ("QUT", "Queensland University of Technology", "Austrália", ["queensland university of technology"]),
    ("Bristol", "University of Bristol", "Reino Unido", ["university of bristol"]),
    ("St Mary's", "St Mary's University, Twickenham", "Reino Unido", ["st mary s university", "st marys university"]),
    ("Paris Cité", "Université Paris Cité (antiga Paris V – René Descartes)", "França",
     ["universite de paris v", "paris v", "paris descartes", "universite paris cite"]),
    ("Swansea", "Swansea University", "Reino Unido", ["swansea university"]),
]

# Siglas que são palavras comuns: só valem em maiúsculas exatas no texto
_SIGLAS_SENSIVEIS = {"UNA", "UVA", "UC", "NOVA", "DIT", "UPE", "UPM", "FMP", "UTP", "FCL", "FHO", "UFR", "UFJ", "Duke"}


@lru_cache(maxsize=1)
def _indice():
    por_sigla, por_nome = {}, []
    for sigla, nome, local, apelidos in INSTITUICOES:
        registro = {"sigla": sigla, "nome": nome, "local": local}
        por_sigla[chave(sigla)] = registro
        for texto in [nome, *apelidos]:
            por_nome.append((chave(texto), registro))
    por_nome.sort(key=lambda x: -len(x[0]))  # nomes mais longos primeiro
    return por_sigla, por_nome


# "PUC" sozinho: decide pela UF da cidade onde a pessoa estudou
_PUC_POR_UF = {"SP": "PUC-SP", "RJ": "PUC-Rio", "MG": "PUC Minas", "PR": "PUCPR", "RS": "PUCRS", "GO": "PUC Goiás"}


def interpretar_instituicoes(texto: str, uf_cidade: str = "", cidade: str = "") -> tuple[list[dict], list[str]]:
    """Lista de instituições reconhecidas + avisos.

    uf_cidade/cidade: onde a pessoa disse que fez o curso. Servem para desempatar
    ("PUC" em Belo Horizonte = PUC Minas; "UFSC - Centro Universitário São Camilo" em São Paulo
    = São Camilo).
    """
    resultado, avisos = _interpretar(texto)
    if not uf_cidade:
        return resultado, avisos
    # PUC genérica
    if "puc" in chave(texto).split() and not any(r["sigla"].startswith("PUC") for r in resultado):
        sigla = "PUC-Campinas" if chave(cidade) == "campinas" else _PUC_POR_UF.get(uf_cidade)
        if sigla:
            registro = next(r for r in _indice()[0].values() if r["sigla"] == sigla)
            resultado = [r for r in resultado if r["sigla"]] + [_saida(registro)]
            avisos = [a for a in avisos if "não reconhecida" not in a and "fora da tabela" not in a]
            avisos.append(f"'PUC' interpretada como {sigla} pela cidade do curso")
    # Duas instituições sem separador: fica a que bate com o estado da cidade
    if any("sem separador" in a for a in avisos):
        da_uf = [r for r in resultado if r["local"] == uf_cidade]
        if da_uf and len(da_uf) < len(resultado):
            descartadas = [r["sigla"] for r in resultado if r not in da_uf]
            resultado = da_uf
            avisos = [a for a in avisos if "sem separador" not in a]
            avisos.append(f"descartada por não bater com a cidade do curso: {', '.join(descartadas)}")
    return resultado, avisos


def _interpretar(texto: str) -> tuple[list[dict], list[str]]:
    texto = limpar_espacos(texto)
    if not texto or eh_negativa(texto) or chave(texto).startswith("nao se aplica"):
        return [], []
    por_sigla, por_nome = _indice()
    k = f" {chave(texto)} "
    achados: list[tuple[int, int, dict]] = []

    def ocupado(ini, fim):
        return any(not (fim <= a or ini >= b) for a, b, _ in achados)

    # 1) Nomes por extenso e apelidos (mais longos primeiro)
    for nome_k, registro in por_nome:
        for m in re.finditer(rf"(?<= ){re.escape(nome_k)}(?= )", k):
            if not ocupado(m.start(), m.end()):
                achados.append((m.start(), m.end(), registro))
    # 2) Siglas como palavra isolada
    for m in re.finditer(r"(?<= )[a-z0-9]+(?= )", k):
        registro = por_sigla.get(m.group())
        if not registro or ocupado(m.start(), m.end()):
            continue
        if registro["sigla"] in _SIGLAS_SENSIVEIS and not re.search(rf"\b{re.escape(registro['sigla'])}\b", texto):
            continue
        achados.append((m.start(), m.end(), registro))

    vistos, resultado = set(), []
    for _, _, registro in sorted(achados, key=lambda x: x[0]):
        if registro["sigla"] not in vistos:
            vistos.add(registro["sigla"])
            resultado.append(_saida(registro))

    avisos = []
    if not resultado:
        return [{"sigla": "", "nome": _limpar_livre(texto), "local": ""}], [
            f"instituição fora da tabela: '{texto}'"]
    sobra = _sobra(k, achados)
    if sobra:
        if re.search(r"\b(e|E)\b|;|\+", texto) or len(resultado) > 1:
            avisos.append(f"parte do texto não reconhecida: '{sobra}'")
    if len(resultado) > 1 and not re.search(r"\s(e|E)\s|;|\+|,", texto):
        avisos.append("mais de uma instituição sem separador claro (conferir)")
    return resultado, avisos


_PALAVRAS_IGNORADAS = {
    "e", "de", "do", "da", "dos", "das", "campus", "graduacoes", "graduacao", "2", "duas", "atual",
    "universidade", "universidades", "faculdade", "centro", "universitario", "federal", "estadual",
    "usa", "eua", "brasil", "portugal", "argentina", "australia", "reino", "unido", "londres", "lisboa",
    "the", "at", "of", "school", "polo", "sp", "rj", "mg", "pr", "rs", "sc", "ba", "pe", "direito",
    "psicologia", "fchs", "unidade", "em", "andamento", "bauru", "erechim", "chapeco", "sousa",
    "ribeirao", "preto", "recife", "niteroi", "santa", "maria", "muzambinho", "pau", "ferros",
}


def _sobra(k: str, achados) -> str:
    """Palavras do texto que não fazem parte de nenhuma instituição reconhecida."""
    marcado = list(k)
    for ini, fim, _ in achados:
        for i in range(ini, fim):
            marcado[i] = " "
    resto = [p for p in "".join(marcado).split() if p not in _PALAVRAS_IGNORADAS and len(p) > 2]
    # nomes de cidade/estado depois da sigla ("USP - São Paulo") não contam como sobra
    from .locais import _buscar_municipio, uf_de_estado
    resto = [p for p in resto if not _buscar_municipio(p) and not uf_de_estado(p)]
    return " ".join(resto)


def _saida(registro: dict) -> dict:
    return {"sigla": registro["sigla"], "nome": registro["nome"], "local": registro["local"]}


def _limpar_livre(texto: str) -> str:
    texto = re.sub(r"^\s*outros?\s*[:\-–]\s*", "", texto, flags=re.IGNORECASE)
    return capitalizar_rotulo(texto) if (texto.isupper() or texto.islower()) else texto.strip(" .;,")
