"""Reconhecimento de cidades, estados e países em texto livre, com coordenadas para o mapa.

As cidades brasileiras vêm da base do IBGE (referencias/municipios.csv, 5.570 municípios).
Cidades e países estrangeiros vêm das tabelas abaixo; quando aparecer um lugar novo no
exterior, basta acrescentá-lo em CIDADES_EXTERIOR.

Cada lugar reconhecido vira um dicionário:
    {"cidade": "Juiz de Fora", "uf": "MG", "pais": "Brasil", "lat": -21.76, "lon": -43.35}
"""

import csv
import difflib
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .texto import chave, eh_negativa, limpar_espacos

# --------------------------------------------------------------------------------------
# Tabelas de referência
# --------------------------------------------------------------------------------------

ESTADOS = {
    # uf: (nome, região, lat, lon)
    "AC": ("Acre", "Norte", -8.77, -70.55),
    "AL": ("Alagoas", "Nordeste", -9.71, -35.73),
    "AP": ("Amapá", "Norte", 1.41, -51.77),
    "AM": ("Amazonas", "Norte", -3.07, -61.66),
    "BA": ("Bahia", "Nordeste", -12.96, -38.51),
    "CE": ("Ceará", "Nordeste", -3.71, -38.54),
    "DF": ("Distrito Federal", "Centro-Oeste", -15.83, -47.86),
    "ES": ("Espírito Santo", "Sudeste", -19.19, -40.34),
    "GO": ("Goiás", "Centro-Oeste", -16.64, -49.31),
    "MA": ("Maranhão", "Nordeste", -2.55, -44.30),
    "MT": ("Mato Grosso", "Centro-Oeste", -12.64, -55.42),
    "MS": ("Mato Grosso do Sul", "Centro-Oeste", -20.51, -54.54),
    "MG": ("Minas Gerais", "Sudeste", -18.10, -44.38),
    "PA": ("Pará", "Norte", -5.53, -52.29),
    "PB": ("Paraíba", "Nordeste", -7.06, -35.55),
    "PR": ("Paraná", "Sul", -24.89, -51.55),
    "PE": ("Pernambuco", "Nordeste", -8.28, -35.07),
    "PI": ("Piauí", "Nordeste", -8.28, -43.68),
    "RJ": ("Rio de Janeiro", "Sudeste", -22.84, -43.15),
    "RN": ("Rio Grande do Norte", "Nordeste", -5.22, -36.52),
    "RS": ("Rio Grande do Sul", "Sul", -30.01, -51.22),
    "RO": ("Rondônia", "Norte", -11.22, -62.80),
    "RR": ("Roraima", "Norte", 1.89, -61.22),
    "SC": ("Santa Catarina", "Sul", -27.33, -49.44),
    "SP": ("São Paulo", "Sudeste", -23.55, -46.64),
    "SE": ("Sergipe", "Nordeste", -10.90, -37.07),
    "TO": ("Tocantins", "Norte", -10.25, -48.25),
}
_ESTADO_POR_CHAVE = {chave(nome): uf for uf, (nome, *_) in ESTADOS.items()}
_ESTADO_POR_CHAVE.update({"mato grosso": "MT", "goias": "GO", "brasilia": "DF"})
_ESTADO_POR_CHAVE.pop("brasilia")  # Brasília é cidade; DF é reconhecido por "distrito federal"/"DF"

PAISES = {
    # chave: (nome de exibição, lat, lon) — coordenadas aproximadas do centro do país
    "portugal": ("Portugal", 39.5, -8.0),
    "argentina": ("Argentina", -34.0, -64.0),
    "estados unidos": ("Estados Unidos", 39.8, -98.6),
    "eua": ("Estados Unidos", 39.8, -98.6),
    "usa": ("Estados Unidos", 39.8, -98.6),
    "united states": ("Estados Unidos", 39.8, -98.6),
    "reino unido": ("Reino Unido", 54.0, -2.0),
    "uk": ("Reino Unido", 54.0, -2.0),
    "inglaterra": ("Reino Unido", 52.4, -1.5),
    "escocia": ("Reino Unido", 56.5, -4.2),
    "pais de gales": ("Reino Unido", 52.1, -3.8),
    "alemanha": ("Alemanha", 51.0, 10.0),
    "franca": ("França", 46.6, 2.2),
    "suica": ("Suíça", 46.8, 8.2),
    "canada": ("Canadá", 56.0, -106.0),
    "australia": ("Austrália", -25.0, 134.0),
    "espanha": ("Espanha", 40.0, -4.0),
    "italia": ("Itália", 42.8, 12.8),
    "chile": ("Chile", -35.7, -71.5),
    "uruguai": ("Uruguai", -32.5, -55.8),
    "paraguai": ("Paraguai", -23.4, -58.4),
    "mexico": ("México", 23.6, -102.5),
    "colombia": ("Colômbia", 4.6, -74.3),
    "peru": ("Peru", -9.2, -75.0),
    "japao": ("Japão", 36.2, 138.3),
    "holanda": ("Países Baixos", 52.1, 5.3),
    "paises baixos": ("Países Baixos", 52.1, 5.3),
    "belgica": ("Bélgica", 50.5, 4.5),
    "irlanda": ("Irlanda", 53.4, -8.2),
    "austria": ("Áustria", 47.5, 14.6),
    "dinamarca": ("Dinamarca", 56.3, 9.5),
    "suecia": ("Suécia", 60.1, 18.6),
    "noruega": ("Noruega", 60.5, 8.5),
    "mocambique": ("Moçambique", -18.7, 35.5),
    "angola": ("Angola", -11.2, 17.9),
    "cabo verde": ("Cabo Verde", 16.0, -24.0),
    "africa do sul": ("África do Sul", -30.6, 22.9),
    "catar": ("Catar", 25.4, 51.2),
    "qatar": ("Catar", 25.4, 51.2),
    "china": ("China", 35.9, 104.2),
    "cuba": ("Cuba", 21.5, -77.8),
}

CIDADES_EXTERIOR = {
    # chave: (cidade, país, lat, lon)
    "lisboa": ("Lisboa", "Portugal", 38.72, -9.14),
    "porto": ("Porto", "Portugal", 41.15, -8.61),
    "coimbra": ("Coimbra", "Portugal", 40.21, -8.43),
    "braga": ("Braga", "Portugal", 41.55, -8.42),
    "londres": ("Londres", "Reino Unido", 51.51, -0.13),
    "london": ("Londres", "Reino Unido", 51.51, -0.13),
    "bristol": ("Bristol", "Reino Unido", 51.45, -2.59),
    "swansea": ("Swansea", "Reino Unido", 51.62, -3.94),
    "loughborough": ("Loughborough", "Reino Unido", 52.77, -1.21),
    "manchester": ("Manchester", "Reino Unido", 53.48, -2.24),
    "paris": ("Paris", "França", 48.86, 2.35),
    "toulouse": ("Toulouse", "França", 43.60, 1.44),
    "boston": ("Boston", "Estados Unidos", 42.36, -71.06),
    "kent": ("Kent (Ohio)", "Estados Unidos", 41.15, -81.36),
    "durham": ("Durham (Carolina do Norte)", "Estados Unidos", 35.99, -78.90),
    "detroit": ("Detroit", "Estados Unidos", 42.33, -83.05),
    "berkeley": ("Berkeley", "Estados Unidos", 37.87, -122.27),
    "nyc": ("Nova York", "Estados Unidos", 40.71, -74.01),
    "nova york": ("Nova York", "Estados Unidos", 40.71, -74.01),
    "nova iorque": ("Nova York", "Estados Unidos", 40.71, -74.01),
    "new york": ("Nova York", "Estados Unidos", 40.71, -74.01),
    "medford": ("Medford", "Estados Unidos", 42.42, -71.11),
    "brisbane": ("Brisbane", "Austrália", -27.47, 153.03),
    "buenos aires": ("Buenos Aires", "Argentina", -34.60, -58.38),
    "san martin": ("San Martín", "Argentina", -34.57, -58.54),
    "montreal": ("Montreal", "Canadá", 45.50, -73.57),
    "toronto": ("Toronto", "Canadá", 43.65, -79.38),
    "deggendorf": ("Deggendorf", "Alemanha", 48.84, 12.96),
    "colonia": ("Colônia", "Alemanha", 50.94, 6.96),
    "berlim": ("Berlim", "Alemanha", 52.52, 13.40),
    "appenzell": ("Appenzell", "Suíça", 47.33, 9.41),
    "zurique": ("Zurique", "Suíça", 47.38, 8.54),
    "zurich": ("Zurique", "Suíça", 47.38, 8.54),
    "madri": ("Madri", "Espanha", 40.42, -3.70),
    "madrid": ("Madri", "Espanha", 40.42, -3.70),
    "barcelona": ("Barcelona", "Espanha", 41.39, 2.17),
    "montevideu": ("Montevidéu", "Uruguai", -34.90, -56.16),
    "santiago": ("Santiago", "Chile", -33.45, -70.67),
    "cidade do mexico": ("Cidade do México", "México", 19.43, -99.13),
    "bogota": ("Bogotá", "Colômbia", 4.71, -74.07),
    "lima": ("Lima", "Peru", -12.05, -77.04),
    "roma": ("Roma", "Itália", 41.90, 12.50),
    "amsterda": ("Amsterdã", "Países Baixos", 52.37, 4.90),
    "maputo": ("Maputo", "Moçambique", -25.97, 32.57),
    "luanda": ("Luanda", "Angola", -8.84, 13.23),
}
# Estados/províncias estrangeiros: não são cidades, mas indicam o país
SUBDIVISOES_EXTERIOR = {
    "ohio": "estados unidos", "michigan": "estados unidos", "carolina do norte": "estados unidos",
    "north carolina": "estados unidos", "california": "estados unidos", "massachusetts": "estados unidos",
    "texas": "estados unidos", "florida": "estados unidos", "illinois": "estados unidos",
    "nova jersey": "estados unidos", "new jersey": "estados unidos", "pensilvania": "estados unidos",
    "ma": None,  # "MA" é Maranhão no Brasil; listado aqui só para documentar que não é Massachusetts
    "ai": "suica", "appenzell innerrhoden": "suica",
    "queensland": "australia", "quebec": "canada", "ontario": "canada",
    "baviera": "alemanha", "renania do norte vestfalia": "alemanha",
    "provincia de buenos aires": "argentina",
}
SUBDIVISOES_EXTERIOR = {k: v for k, v in SUBDIVISOES_EXTERIOR.items() if v}

# Nomes que existem como município brasileiro mas que, sem outra pista, quase sempre
# querem dizer a cidade estrangeira. Com um país ao lado, o país sempre decide.
_EXTERIOR_PREFERIDO = {"paris", "londres", "lisboa", "boston", "berkeley"}

# Quando um nome existe em mais de um estado e não há nenhuma pista de UF,
# usa-se esta preferência (cidades universitárias mais prováveis neste público).
PREFERENCIA_AMBIGUOS = {
    "santa maria": "RS", "vicosa": "MG", "redencao": "CE", "amparo": "SP",
    "bandeirantes": "PR", "itabaiana": "SE", "campo grande": "MS", "natividade": "TO",
    "sao bento": "PB", "bom jesus": "PI", "valenca": "RJ", "palmas": "TO",
    "rio branco": "AC", "presidente prudente": "SP", "planaltina": "DF", "sao carlos": "SP",
    "santa cruz": "RN", "cruzeiro do sul": "AC", "sao jose": "SC", "santa ines": "MA",
}

# Grafias alternativas comuns
APELIDOS_CIDADE = {
    "assu": "acu",
    "bh": "belo horizonte",
    "sampa": "sao paulo",
    "floripa": "florianopolis",
    "poa": "porto alegre",
    "brasilia df": "brasilia",
    "sao joao del rey": "sao joao del rei",
}

_PALAVRAS_RUIDO = {
    "apenas", "nasci", "no", "na", "em", "de", "do", "da", "fui", "criada", "mas", "polo",
    "campus", "cidade", "municipio", "exterior", "o", "a", "os", "as", "estado", "anos",
    "atualmente", "moro", "morei", "sou", "eu", "brasil", "e", "regiao", "metropolitana",
}

# Pedaços que são nome de instituição, não de lugar ("UNIVERSIDADE DO PORTO")
_INSTITUICAO_RE = re.compile(
    r"\b(universidade|universidad|university|universite|universitat|faculdade|faculty|"
    r"instituto|institute|college|escola|school|centro universitario)\b"
)

# Municípios com " e " no nome, protegidos antes de quebrar o texto em " e "
_NOMES_COM_E = ["Abreu e Lima", "Passa e Fica", "Pontes e Lacerda"]


@dataclass
class _Municipio:
    nome: str
    uf: str
    lat: float
    lon: float
    capital: bool


@lru_cache(maxsize=1)
def _municipios() -> dict[str, list[_Municipio]]:
    indice: dict[str, list[_Municipio]] = {}
    caminho = Path(__file__).parent / "referencias" / "municipios.csv"
    with caminho.open(encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            m = _Municipio(
                linha["nome"], linha["uf"], float(linha["latitude"]),
                float(linha["longitude"]), linha["capital"] == "1",
            )
            indice.setdefault(chave(m.nome), []).append(m)
    return indice


def uf_de_estado(texto: str) -> str:
    """'Minas Gerais' -> 'MG'; 'mg' -> 'MG'; 'Não se aplica (fora do Brasil)' -> ''."""
    k = chave(texto)
    if k.upper() in ESTADOS:
        return k.upper()
    if k in _ESTADO_POR_CHAVE:
        return _ESTADO_POR_CHAVE[k]
    return ""


# --------------------------------------------------------------------------------------
# Leitura de texto livre
# --------------------------------------------------------------------------------------

_UF_RE = "|".join(ESTADOS)


def _quebrar(texto: str) -> list[str]:
    """Quebra o texto em pedaços candidatos a cidade/estado/país."""
    t = limpar_espacos(texto)
    for i, nome in enumerate(_NOMES_COM_E):
        t = re.sub(re.escape(nome), f"\x00{i}\x00", t, flags=re.IGNORECASE)
    # "Assu-RN", "CARAVELAS-BA", "Lavras-MG": hífen colado seguido de UF vira separador
    t = re.sub(rf"\s*-\s*(?=(?:{_UF_RE})\b)", " / ", t, flags=re.IGNORECASE)
    # "Bauru SP", "Raposos MG": UF maiúscula no fim de um trecho, separada só por espaço
    t = re.sub(rf"\s+({_UF_RE})(?=\s*(?:[;,/()]|$))", r" / \1", t)
    # " - " com espaços é separador; hífen dentro de nome ("Embu-Guaçu") é mantido
    t = re.sub(r"\s+[-–]\s*|\s*[-–]\s+", " / ", t)
    pedacos = re.split(r"\s*(?:[;,/()\[\]|]|\be\b|\bE\b|\.\s)\s*", t)
    saida = []
    for p in pedacos:
        p = re.sub(r"\x00(\d)\x00", lambda m: _NOMES_COM_E[int(m.group(1))], p).strip(" .:-")
        if p:
            saida.append(p)
    return saida


def _buscar_municipio(k: str) -> list[_Municipio]:
    k = APELIDOS_CIDADE.get(k, k)
    return list(_municipios().get(k, []))


def _municipio_dentro(k: str) -> tuple[list[_Municipio], str]:
    """Procura o nome de município mais longo contido no pedaço (ex.: 'em Manaus')."""
    palavras = k.split()
    for tamanho in range(len(palavras), 0, -1):
        for inicio in range(0, len(palavras) - tamanho + 1):
            trecho = palavras[inicio:inicio + tamanho]
            if all(p in _PALAVRAS_RUIDO for p in trecho):
                continue
            candidato = " ".join(trecho)
            if len(candidato) < 4:
                continue
            achados = _buscar_municipio(candidato)
            if achados:
                return achados, candidato
    return [], ""


def _aproximar(k: str, ufs: list[str]) -> list[_Municipio]:
    """Correção de erro de digitação ('Campins' -> 'Campinas'), só para nomes razoavelmente longos."""
    if len(k) < 6:
        return []
    indice = _municipios()
    if ufs:
        universo = [c for c, ms in indice.items() if any(m.uf in ufs for m in ms)]
        achado = difflib.get_close_matches(k, universo, n=1, cutoff=0.86)
        if achado:
            return [m for m in indice[achado[0]] if m.uf in ufs] or indice[achado[0]]
    achado = difflib.get_close_matches(k, list(indice), n=2, cutoff=0.9)
    if len(achado) == 1:
        return indice[achado[0]]
    return []


@dataclass
class _Pendente:
    texto: str
    candidatos: list[_Municipio] = field(default_factory=list)
    exterior: tuple | None = None
    uf: str = ""
    pais: tuple | None = None
    aviso: str = ""


def interpretar_locais(texto: str, ufs_pista: list[str] | None = None) -> tuple[list[dict], list[str]]:
    """Transforma uma resposta de cidade em lista de lugares + lista de avisos.

    ufs_pista: UFs prováveis vindas de outras colunas da mesma pessoa (estado onde atua,
    estado onde nasceu, UF da instituição), usadas só para desempatar nomes repetidos.
    """
    ufs_pista = [u for u in (ufs_pista or []) if u]
    avisos: list[str] = []
    texto = limpar_espacos(texto)
    if eh_negativa(texto) or chave(texto).startswith("nao se aplica"):
        return [], []
    # O formulário pedia para marcar "Outros" e escrever a cidade; às vezes sobra o rótulo
    texto = re.sub(r"^\s*outros?\s*[:\-–]\s*", "", texto, flags=re.IGNORECASE)

    pendentes: list[_Pendente] = []
    atual: _Pendente | None = None

    def fechar():
        nonlocal atual
        if atual is not None:
            pendentes.append(atual)
            atual = None

    ignorados: list[str] = []
    for pedaco in _quebrar(texto):
        k = chave(pedaco)
        if not k or all(p in _PALAVRAS_RUIDO for p in k.split()):
            continue
        if _INSTITUICAO_RE.search(k):
            ignorados.append(pedaco)
            continue
        uf = k.upper() if k.upper() in ESTADOS and len(k) == 2 else _ESTADO_POR_CHAVE.get(k, "")
        pais = PAISES.get(k)
        if k in SUBDIVISOES_EXTERIOR:
            pais = PAISES[SUBDIVISOES_EXTERIOR[k]]
        municipios = _buscar_municipio(k)
        exterior = CIDADES_EXTERIOR.get(k)
        # "França" (com cedilha) é o país, "Franca" é o município paulista
        if pais and municipios and (
            chave(pedaco) in SUBDIVISOES_EXTERIOR
            or pedaco.strip().lower() == pais[0].lower()
            or (atual is not None and (atual.exterior or not atual.candidatos) and not atual.pais)
        ):
            municipios = []
        # País repetido ("Detroit, Michigan, EUA"): já foi aplicado ao lugar anterior
        if pais and not municipios and atual is None and pendentes and pendentes[-1].pais == pais:
            continue

        # Nome de estado logo depois de uma cidade ainda sem UF: é o estado dela
        # ("Niterói, Rio de Janeiro"); sozinho, "Rio de Janeiro" é a cidade.
        if uf and atual is not None and not atual.uf and not atual.pais and (atual.candidatos or not municipios):
            atual.uf = uf
            fechar()
            continue
        if uf and not municipios:
            fechar()
            pendentes.append(_Pendente(texto=pedaco, uf=uf))
            continue
        if pais and not municipios:
            if atual is not None and not atual.pais and not atual.uf:
                atual.pais = pais
                fechar()
            elif atual is None and pendentes and pendentes[-1].pais == pais:
                pass
            else:
                fechar()
                pendentes.append(_Pendente(texto="", pais=pais))
            continue
        if municipios or exterior:
            fechar()
            atual = _Pendente(texto=pedaco, candidatos=municipios, exterior=exterior)
            continue

        # Pedaço não reconhecido: procura um município dentro dele, depois tenta corrigir digitação
        achados, trecho = _municipio_dentro(k)
        if achados:
            fechar()
            atual = _Pendente(texto=trecho, candidatos=achados,
                              aviso=f"cidade encontrada dentro do texto: '{pedaco}'")
            continue
        if len(k.split()) <= 4 and not any(ch.isdigit() for ch in k):
            aproximados = _aproximar(k, ufs_pista)
            if aproximados:
                fechar()
                atual = _Pendente(texto=pedaco, candidatos=aproximados,
                                  aviso=f"grafia corrigida: '{pedaco}' -> '{aproximados[0].nome}'")
                continue
            # Pode ser cidade estrangeira desconhecida; só vale se vier um país depois
            fechar()
            atual = _Pendente(texto=pedaco)
            continue
        # Texto longo sem lugar reconhecível: ignora (ex.: "(Linguística)", "em andamento")
        ignorados.append(pedaco)
        fechar()
    fechar()

    locais: list[dict] = []
    for p in pendentes:
        if p.aviso:
            avisos.append(p.aviso)
        if not p.candidatos and not p.exterior and not p.pais and not p.uf:
            ignorados.append(p.texto)  # palavra solta sem país depois: não é lugar conhecido
            continue
        local = _resolver(p, ufs_pista, avisos)
        if local and local not in locais:
            locais.append(local)
    if len(locais) > 1:
        avisos.append(f"{len(locais)} lugares na mesma resposta")
    if not locais:
        avisos.append("nenhum lugar reconhecido" + (f" em: '{texto}'" if ignorados else ""))
    return locais, avisos


def _resolver(p: _Pendente, ufs_pista: list[str], avisos: list[str]) -> dict | None:
    # País (com ou sem cidade estrangeira)
    if p.pais:
        nome_pais, plat, plon = p.pais
        if p.exterior and p.exterior[1] == nome_pais:
            cidade, pais, lat, lon = p.exterior
            return _local(cidade, "", pais, lat, lon)
        if p.texto and not p.candidatos and not p.exterior:
            avisos.append(f"cidade no exterior sem coordenadas: '{p.texto}' ({nome_pais})")
            return _local(_titulo(p.texto), "", nome_pais, plat, plon, aproximado=True)
        if p.exterior:  # "Porto, Portugal" já cai no caso acima; aqui país diverge da cidade
            cidade, pais, lat, lon = p.exterior
            return _local(cidade, "", pais, lat, lon)
        return _local("", "", nome_pais, plat, plon, aproximado=True)

    # Só estado
    if p.uf and not p.candidatos and not p.exterior:
        nome, _, lat, lon = ESTADOS[p.uf]
        return _local("", p.uf, "Brasil", lat, lon, aproximado=True)

    k = chave(p.texto)
    # Cidade estrangeira conhecida (sem país explícito)
    if p.exterior and (not p.candidatos or k in _EXTERIOR_PREFERIDO):
        cidade, pais, lat, lon = p.exterior
        return _local(cidade, "", pais, lat, lon)

    candidatos = p.candidatos
    if not candidatos:
        if p.texto:
            avisos.append(f"lugar não reconhecido: '{p.texto}'")
        return None

    if p.uf:
        da_uf = [m for m in candidatos if m.uf == p.uf]
        if da_uf:
            candidatos = da_uf
        else:
            avisos.append(f"'{candidatos[0].nome}' não existe em {p.uf}")
    if len(candidatos) > 1:
        for uf in ufs_pista:
            da_pista = [m for m in candidatos if m.uf == uf]
            if da_pista:
                candidatos = da_pista
                break
    if len(candidatos) > 1:
        capitais = [m for m in candidatos if m.capital]
        preferida = PREFERENCIA_AMBIGUOS.get(chave(candidatos[0].nome))
        if capitais:
            candidatos = capitais
        elif preferida and any(m.uf == preferida for m in candidatos):
            candidatos = [m for m in candidatos if m.uf == preferida]
        else:
            ufs = ", ".join(sorted(m.uf for m in candidatos))
            avisos.append(f"'{candidatos[0].nome}' existe em vários estados ({ufs}); faltou a UF")
            return _local(candidatos[0].nome, "", "Brasil", None, None)
    m = candidatos[0]
    return _local(m.nome, m.uf, "Brasil", m.lat, m.lon)


def estado_e_regiao(locais: list[dict], estado_texto: str, regiao_texto: str) -> tuple[dict, list[str], list[dict]]:
    """Estado e região a partir da cidade reconhecida (a cidade manda).

    Sem cidade reconhecida, usa o estado/região marcados no formulário e devolve um lugar
    aproximado no centro do estado, para a pessoa ainda aparecer no mapa.
    Devolve (info, avisos, locais_ajustados).
    """
    avisos = []
    uf_marcada = uf_de_estado(estado_texto)
    exterior_marcado = "nao se aplica" in chave(estado_texto) or "nao se aplica" in chave(regiao_texto)
    if locais:
        principal = locais[0]
        if principal["pais"] != "Brasil":
            info = {"uf": "", "estado": "", "regiao": "Exterior", "pais": principal["pais"]}
            if uf_marcada:
                avisos.append(f"cidade no exterior, mas estado marcado: {estado_texto}")
        else:
            uf = principal["uf"]
            nome, regiao = (ESTADOS[uf][0], ESTADOS[uf][1]) if uf else ("", "")
            info = {"uf": uf, "estado": nome, "regiao": regiao, "pais": "Brasil"}
            if uf and uf_marcada and uf != uf_marcada:
                avisos.append(f"cidade em {uf}, mas estado marcado: {estado_texto} (vale a cidade)")
        return info, avisos, locais
    if uf_marcada:
        nome, regiao, lat, lon = ESTADOS[uf_marcada]
        return ({"uf": uf_marcada, "estado": nome, "regiao": regiao, "pais": "Brasil"}, avisos,
                [_local("", uf_marcada, "Brasil", lat, lon, aproximado=True)])
    if exterior_marcado:
        return {"uf": "", "estado": "", "regiao": "Exterior", "pais": ""}, avisos, []
    return {"uf": "", "estado": "", "regiao": "", "pais": ""}, avisos, []


def _local(cidade, uf, pais, lat, lon, aproximado=False) -> dict:
    return {
        "cidade": cidade, "uf": uf, "pais": pais,
        "lat": None if lat is None else round(lat, 4),
        "lon": None if lon is None else round(lon, 4),
        "aproximado": aproximado,
    }


def _titulo(texto: str) -> str:
    texto = limpar_espacos(texto)
    return texto if not texto.isupper() and not texto.islower() else texto.title()
