"""Colunas de múltipla escolha com opção "Outros": áreas de formação, palavras-chave, bolsas."""

import re

from .texto import capitalizar_rotulo, chave, dividir_fora_de_parenteses, eh_negativa, limpar_espacos

# --------------------------------------------------------------------------------------
# Áreas de formação
# --------------------------------------------------------------------------------------

# As 14 opções do formulário, com o rótulo usado no site
AREAS = [
    "Educação Física / Ciências do Esporte / Fisioterapia",
    "Comunicação",
    "História",
    "Ciências Sociais",
    "Letras / Linguística",
    "Direito",
    "Psicologia",
    "Geografia",
    "Pedagogia / Educação",
    "Artes",
    "Biblioteconomia, Patrimônio, Memória e Museologia",
    "Relações Internacionais",
    "Exatas / Tecnologia / Engenharias",
    "Economia / Administração / Marketing / Turismo",
]

# Regras aplicadas em ordem; cada trecho reconhecido é retirado do texto antes da regra seguinte
# (assim "Educação Física" não conta também como "Educação", e "Ciências Sociais Aplicadas" não
# conta como "Ciências Sociais").
_REGRAS_AREA = [
    # Áreas fora das 14 opções que se repetem: rótulo padronizado
    (r"arquitetura|urbanismo|planejamento urbano( e regional)?|ciencias? socia(?:l|is) aplicadas?", "Arquitetura e Urbanismo"),
    (r"educacao em ciencias( e matematica)?|ensino de ciencias( e matematica)?", "Pedagogia / Educação"),
    (r"estudos do lazer", "Estudos do Lazer"),
    (r"odontologia|patologia", "Odontologia"),
    (r"medicina veterinaria", "Medicina Veterinária"),
    (r"ciencias biologicas|biologia", "Ciências Biológicas"),
    (r"ciencias? da religiao", "Ciências da Religião"),
    (r"filosofia", "Filosofia"),
    (r"estudos latino americanos", "Estudos Latino-Americanos"),
    (r"tecnologia e sociedade", "Tecnologia e Sociedade"),
    (r"(interdisciplinar em )?ciencias humanas", "Ciências Humanas (interdisciplinar)"),
    # Opções do formulário
    (r"educacao fisica|ciencias? do esporte|fisioterapia", AREAS[0]),
    (r"comunicacao|jornalismo|audiovisual|midias? digita\w*|publicidade|relacoes publicas", AREAS[1]),
    (r"historia", AREAS[2]),
    (r"ciencias sociais|antropologia|sociologia|ciencia politica", AREAS[3]),
    (r"letras|linguistica|literatura", AREAS[4]),
    (r"direito", AREAS[5]),
    (r"psicologia", AREAS[6]),
    (r"geografia", AREAS[7]),
    (r"pedagogia|educacao", AREAS[8]),
    (r"artes|fotografia|cinema|design|musica|moda|teatro|danca", AREAS[9]),
    (r"biblioteconomia|patrimonio|memoria|museologia|arquivologia", AREAS[10]),
    (r"relacoes internacionais|diplomacia", AREAS[11]),
    (r"exatas|engenharias?|computacao|matematica|estatistica|sistemas de informacao|tecnologia", AREAS[12]),
    (r"economia|administracao|marketing|turismo|contab\w*|gestao|comercio exterior|financas", AREAS[13]),
]

# Palavras que sobram sem significar uma área ("tenho duas graduações: X e Y")
_SOBRAS_AREA = {
    "e", "em", "de", "do", "da", "tenho", "duas", "graduacoes", "graduacao", "formacoes", "formacao",
    "area", "interdisciplinar", "ciencia", "ciencias", "social", "e areas correlatas", "areas", "correlatas",
    "visuais", "cenicas", "impacto", "esporte", "especial", "regional", "internacional",
}


# --------------------------------------------------------------------------------------
# Grupos de pesquisa
# --------------------------------------------------------------------------------------

_SEM_GRUPO = re.compile(
    r"^(?:(?:atualmente|no momento|ainda|hoje|at[eé] o momento)\s+)?(?:n[aã]o|nenhum[a]?|sem grupo|-+|n/?a)\b",
    re.IGNORECASE,
)
_PREFIXO_GRUPO = re.compile(
    r"^(?:fa[çc]o parte|participo|sou (?:membro|integrante|pesquisadora)|integro)\s+"
    r"(?:d[oa]s?|de)?\s*(?:(?:grupo|n[uú]cleo|laborat[oó]rio)(?: de (?:estudos|pesquisa))?\s+(?:d[oa]s?|de)\s+)?",
    re.IGNORECASE,
)


def limpar_grupos(texto: str) -> tuple[str, list[str]]:
    """Texto livre dos grupos de pesquisa. "Não", "Nenhum", "Atualmente não integro..." → vazio.

    Respostas que começam com negação mas citam grupos depois de um ponto
    ("Nenhum ligado ao doutorado. Grupo 1: ...") são mantidas.
    """
    texto = limpar_espacos(texto).strip(" .;")
    if not texto or eh_negativa(texto):
        return "", []
    # "Nenhum ligado ao doutorado. Grupo 1: X Grupo 2: Y" → "X; Y"
    if re.search(r"\bgrupo\s*1\s*:", texto, re.IGNORECASE):
        texto = texto[re.search(r"\bgrupo\s*1\s*:", texto, re.IGNORECASE).start():]
        partes = re.split(r"[,;]?\s*\bgrupo\s*\d+\s*:\s*", texto, flags=re.IGNORECASE)
        texto = "; ".join(p.strip(" ,;.") for p in partes if p.strip(" ,;."))
    # "Não, ..." / "Atualmente, não. Mas ..." / "Nenhum": sem grupo
    if _SEM_GRUPO.match(re.sub(r"^(atualmente|no momento|hoje),", r"\1", texto, flags=re.IGNORECASE)):
        return "", []
    # Links (ex.: espelho do grupo no CNPq) saem; o nome do grupo fica
    texto = re.sub(r"\s*[-–]?\s*(?:https?://|www\.)\S+", "", texto).strip(" -–,;.")
    # "Faço parte do grupo de estudos do LEME (UERJ)" → "LEME (UERJ)"
    texto = _PREFIXO_GRUPO.sub("", texto).strip()
    # "Sim. X", "Sim, pertenço. X", "Sim, o X" → "X"
    texto = re.sub(r"^sim\b[\s,.:;-]*(pertenç?o[\s,.:;-]*|participo[\s,.:;-]*|faço parte[\s,.:;-]*)?(d[oa]s?\s+|o\s+|a\s+)?",
                   "", texto, flags=re.IGNORECASE).strip()
    return texto[:1].upper() + texto[1:], []


# Grupos citados por mais de uma pessoa, para o site ligar quem participa do mesmo grupo.
# (sigla, nome, instituição, [apelidos]). Grupo novo que aparecer em várias respostas entra aqui.
GRUPOS = [
    ("LEME", "Laboratório de Estudos em Mídia e Esporte", "UERJ",
     ["laboratorio de estudos em midia e esporte", "observatorio social do futebol"]),
    ("INCT Futebol", "INCT Estudos do Futebol Brasileiro", "",
     ["inct futebol", "inct estudos do futebol brasileiro", "inct", "estudos do futebol brasileiro"]),
    ("GEFuT", "Grupo de Estudos sobre Futebol e Torcidas", "UFMG", ["grupo de estudos sobre futebol e torcidas"]),
    ("Ludens", "Ludens", "USP", []),
    ("OLÉ", "Observatório do Lazer e do Esporte", "USP", ["observatorio do lazer e do esporte"]),
    ("LEOS", "Laboratório de Estudos Olímpicos e Socioculturais do Esporte", "UFV",
     ["laboratorio de estudos olimpicos e socioculturais do esporte",
      "laboratorio de estudos olimpicos e socioculturais dos esportes"]),
    ("NAVI", "NAVI", "UFSC", []),
    ("GEPEH", "Grupo de Estudos e Pesquisas em Esporte e Humanidades", "UNICAMP",
     ["grupo de estudos e pesquisas em esporte e humanidades"]),
    # Só pela sigla: "Grupo de Estudos Socioculturais em Educação Física e Esporte" é o GEPESEFE
    ("GESEF", "Grupo de Estudos Socioculturais em Educação Física", "UFRGS", []),
    ("EduSertão", "Núcleo de Estudo, Pesquisa e Extensão em Educação Física, Esporte e Lazer", "", []),
    ("Rede de Memória do Esporte", "Rede de Memória do Esporte", "",
     ["rede de memoria do esporte", "rede memoria do esporte"]),
    ("Coletivo Marta", "Coletivo Marta – Grupo de Pesquisa em Comunicação e Culturas Esportivas", "",
     ["coletivo marta"]),
    ("FEGECCAP", "FEGECCAP", "UFPE", []),
    ("CORPO/UFBA", "Grupo Cotidiano, Pesquisa, Resgate e Orientação", "UFBA",
     ["grupo corpo ufba", "grupo cotidiano pesquisa resgate e orientacao", "corpo faced ufba"]),
    ("GEPEE", "Grupo de Estudos e Pesquisas Elas no Esporte", "",
     ["grupo de estudos e pesquisas elas no esporte", "elas no esporte"]),
    ("Lab. Futsal e Futebol", "Laboratório de Pesquisas Interdisciplinares em Futsal e Futebol", "",
     ["laboratorio de pesquisas interdisciplinares em futsal e futebol"]),
    ("Rede Ibero-Americana", "Rede Ibero-Americana de Estudos sobre Futebol", "",
     ["rede ibero americana de estudos sobre futebol", "rede ibero americana de pesquisas sobre o futebol"]),
    ("Mundo Dentro e Fora das Quatro Linhas", "Grupo de Estudos Mundo Dentro e Fora das Quatro Linhas", "",
     ["mundo dentro e fora das quatro linhas", "mundo dentro e fora das 4 linhas"]),
    ("Futebol na Sala de Aula", "Futebol na Sala de Aula", "", ["futebol na sala de aula"]),
    ("Observatório do Futebol e do Torcer", "Observatório do Futebol e do Torcer", "",
     ["observatorio do futebol e do torcer"]),
    ("Rede de Pesquisadoras", "Rede de Mulheres Pesquisadoras de Futebol no Brasil", "",
     ["rede de mulheres pesquisadoras de futebol", "rede de mulheres pesquisadoras do futebol"]),
]


def interpretar_grupos(texto: str) -> list[dict]:
    """Grupos da tabela GRUPOS citados no texto (já limpo por limpar_grupos)."""
    if not texto:
        return []
    k = f" {chave(texto)} "
    achados = []
    for sigla, nome, inst, apelidos in GRUPOS:
        termos = sorted({chave(sigla), *(chave(a) for a in apelidos)}, key=len, reverse=True)
        posicoes = [m.start() for t in termos for m in re.finditer(rf"(?<= ){re.escape(t)}(?= )", k)]
        if posicoes:
            achados.append((min(posicoes), {"sigla": sigla, "nome": nome, "instituicao": inst}))
    return [g for _, g in sorted(achados, key=lambda x: x[0])]
# --------------------------------------------------------------------------------------

# (texto da opção no formulário, rótulo no site). O texto do formulário é usado para achar a
# opção dentro da resposta, porque algumas opções têm vírgulas por dentro.
PALAVRAS_CHAVE = [
    ("Futebol de Mulheres", "Futebol de Mulheres"),
    ("Gênero", "Gênero"),
    ("Violências no Futebol ( assédio, misoginia, racismo, patrimonial, infância, homofobia, física...)", "Violências no Futebol"),
    ("Cultura Torcedora/ Modos de Torcer", "Cultura Torcedora / Modos de Torcer"),
    ("Memória e História", "Memória e História"),
    ("Cobertura e Recepção Midiática", "Cobertura e Recepção Midiática"),
    ("Comunidade LGBTQIAPN+", "Comunidade LGBTQIAPN+"),
    ("Cultura de Fãs", "Cultura de Fãs"),
    ("Masculinidades", "Masculinidades"),
    ("Formação de atletas", "Formação de Atletas"),
    ("Identidade nacional", "Identidade Nacional"),
    ("Cultura Digital", "Cultura Digital"),
    ("Profissionais da mídia no futebol: narradoras, jornalistas, comentaristas", "Profissionais da Mídia no Futebol"),
    ("Profissionais do Futebol: comissão técnica; Treinadoras/es; arbitragem, etc", "Profissionais do Futebol (comissão técnica, treinadoras/es, arbitragem)"),
    ("Profissionais do Futebol: comissão técnica; Treinadoras/es; arbitragem", "Profissionais do Futebol (comissão técnica, treinadoras/es, arbitragem)"),
    ("Questões etnico-raciais", "Questões Étnico-Raciais"),
    ("Política e Ativismos", "Política e Ativismos"),
    ("Relações de trabalho no futebol", "Relações de Trabalho no Futebol"),
    ("Futebol Profissional", "Futebol Profissional"),
    ("Futebol de Base", "Futebol de Base"),
    ("Políticas públicas (municipais, estaduais, nacionais, internacionais)", "Políticas Públicas"),
    ("Estudos do território/geografia do futebol", "Estudos do Território / Geografia do Futebol"),
    ("Capitalismo e mercantilização do futebol", "Capitalismo e Mercantilização do Futebol"),
    ("Consumo / Marketing", "Consumo / Marketing"),
    ("Mega Eventos (Copas do Mundo (M/F), Jogos Olímpicos, Jogos Paralímpicos)", "Megaeventos"),
    ("Profissionalização de jogodoras/es", "Profissionalização de Jogadoras/es"),
    ("Futebol dos homens", "Futebol dos Homens"),
    ("Gestão Esportiva", "Gestão Esportiva"),
    ("Futsal", "Futsal"),
    ("Estádios e Arenas", "Estádios e Arenas"),
    ("Campeonatos Nacionais", "Campeonatos Nacionais"),
    ("Entidades, Confederações ou organizações desportivas", "Entidades, Confederações ou Organizações Desportivas"),
    ("Futebol de Várzea/ Amador/ Baba", "Futebol de Várzea / Amador / Baba"),
    ("Museologia/ Patrimônio", "Museologia / Patrimônio"),
    ("Saúde Física / Mental", "Saúde Física / Mental"),
    ("Práticas Educativas e de Acessibilidade", "Práticas Educativas e de Acessibilidade"),
    ("Economia Política", "Economia Política"),
    ("Análise de desempenho", "Análise de Desempenho"),
    ("Bets", "Bets"),
    ("Futebol indígena", "Futebol Indígena"),
    ("Migração e Imigração", "Migração e Imigração"),
    ("Moda (Uniforme, vestuários, comportamentos, costumes)", "Moda"),
    ("Campeonatos Internacionais (não considerar mega eventos)", "Campeonatos Internacionais"),
    ("Futebol Quilombola", "Futebol Quilombola"),
    ("Religião", "Religião"),
    ("Divulgação Científica", "Divulgação Científica"),
    ("Futbol Callejero/ metodologia do futebol de rua", "Futbol Callejero / Metodologia do Futebol de Rua"),
    ("Equipamentos esportivos populares e/ou públicos (não estádios, nem arenas)", "Equipamentos Esportivos Populares e/ou Públicos"),
]

# Respostas livres que são, na prática, uma das opções
_PALAVRAS_SINONIMOS = {
    "saude mental": "Saúde Física / Mental",
    "racismo no futebol": "Questões Étnico-Raciais",
    "torcidas organizadas de futebol": "Cultura Torcedora / Modos de Torcer",
    "torcidas organizadas": "Cultura Torcedora / Modos de Torcer",
    "metodologia callejera": "Futbol Callejero / Metodologia do Futebol de Rua",
    "memoria do esporte": "Memória e História",
    "mulheres do no futebol": "Futebol de Mulheres",
    "jornalismo esportivo": "Cobertura e Recepção Midiática",
    "futebol e politica ditadura": "Política e Ativismos",
}

# Respostas livres que se repetem com grafias diferentes
_PALAVRAS_LIVRES_PADRAO = {
    "saf": "SAF (Sociedade Anônima do Futebol)",
    "safs": "SAF (Sociedade Anônima do Futebol)",
    "corporeidade": "Corpo e Corporeidade",
    "corpo": "Corpo e Corporeidade",
    "corpo corporeidade": "Corpo e Corporeidade",
    # Termos longos encurtados (decisão da equipe)
    "futebol e cultura escolar diferenciacao entre esporte da escola e esporte na escola": "Futebol e cultura escolar",
    "ensino aprendizado do futebol para mulheres participacao de meninas e mulheres no futebol e no esporte":
        "Ensino-aprendizado do futebol para mulheres",
    "estou pesquisando sobre o impacto dos livros que o gustavo scarpa recomendou": "Gustavo Scarpa",
}


def interpretar_palavras_chave(texto: str) -> tuple[list[str], list[str], list[str]]:
    """Devolve (opções do formulário, termos livres, avisos)."""
    texto = limpar_espacos(texto)
    if not texto:
        return [], [], []
    # O Google Forms junta as opções marcadas com ", ". Como algumas opções têm vírgulas
    # por dentro, juntamos segmentos consecutivos até formar o texto exato de uma opção.
    segmentos = dividir_fora_de_parenteses(texto, ",")
    por_chave = {chave(original): rotulo for original, rotulo in PALAVRAS_CHAVE}
    maior = max(len(dividir_fora_de_parenteses(o, ",")) for o, _ in PALAVRAS_CHAVE)
    opcoes, sobra, i = [], [], 0
    while i < len(segmentos):
        for tamanho in range(min(maior, len(segmentos) - i), 0, -1):
            candidato = chave(", ".join(segmentos[i:i + tamanho]))
            if candidato in por_chave:
                if por_chave[candidato] not in opcoes:
                    opcoes.append(por_chave[candidato])
                i += tamanho
                break
        else:
            sobra.append(segmentos[i])
            i += 1
    livres, avisos = [], []
    # O que sobrou são os termos de "Outros", separados por vírgula ou ponto e vírgula.
    # Trecho que começa com minúscula continua o anterior ("Diversidade, equidade e inclusão").
    termos: list[str] = []
    for parte in re.split(r"(?<=;)", ", ".join(sobra)):
        for t in dividir_fora_de_parenteses(parte, ",;"):
            if termos and t[:1].islower() and not parte.strip().startswith(t):
                termos[-1] = f"{termos[-1]}, {t}"
            else:
                termos.append(t)
    for termo in termos:
        termo = termo.strip(" .")
        tk = chave(termo)
        if not tk or tk == "etc":
            continue
        if tk in _PALAVRAS_SINONIMOS:
            rotulo = _PALAVRAS_SINONIMOS[tk]
            if rotulo not in opcoes:
                opcoes.append(rotulo)
            continue
        termo = _PALAVRAS_LIVRES_PADRAO.get(tk, capitalizar_rotulo(termo))
        if termo not in livres:
            livres.append(termo)
        if len(termo) > 60:
            avisos.append(f"termo livre muito longo: '{termo}'")
    ordem = {rotulo: i for i, (_, rotulo) in enumerate(PALAVRAS_CHAVE)}
    opcoes.sort(key=lambda r: ordem[r])
    return opcoes, livres, avisos


def interpretar_areas(texto: str) -> tuple[list[str], list[str]]:
    texto = limpar_espacos(texto)
    if not texto or eh_negativa(texto) or chave(texto).startswith("nao se aplica"):
        return [], []
    # Opção do formulário marcada: o parêntese explicativo ("Artes (artes visuais, ...,
    # audiovisual/cinema ...)") não pode disparar outras áreas
    sem_parentese = re.sub(r"\(.*\)", "", texto).strip()
    for rotulo in AREAS:
        if chave(sem_parentese) == chave(rotulo) and "(" in texto:
            return [rotulo], []
    k = f" {chave(texto)} "
    areas = []
    for padrao, rotulo in _REGRAS_AREA:
        if re.search(rf"(?<= )(?:{padrao})(?= )", k):
            if rotulo not in areas:
                areas.append(rotulo)
            k = re.sub(rf"(?<= )(?:{padrao})(?= )", " ", k)
            k = re.sub(r"\s+", " ", k)
            if not k.startswith(" "):
                k = " " + k
    sobra = [p for p in k.split() if p not in _SOBRAS_AREA and len(p) > 2]
    avisos = []
    if not areas:
        return [capitalizar_rotulo(texto)], [f"área fora da lista: '{texto}'"]
    if sobra:
        avisos.append(f"parte da área não reconhecida: '{' '.join(sobra)}' (em '{texto}')")
    return areas, avisos


# --------------------------------------------------------------------------------------
# Bolsas
# --------------------------------------------------------------------------------------

# (padrão no texto, rótulo); várias podem valer na mesma resposta
_BOLSAS = [
    (r"iniciacao cientifica|\bic\b|pibic", "Iniciação Científica"),
    (r"(?<!durante o )(?<!pos )\bmestrado\b(?! sanduiche)", "Mestrado"),
    (r"sanduiche|pdse", "Doutorado sanduíche"),
    (r"(?<!pos )\bdoutorado\b(?! sanduiche)", "Doutorado"),
    (r"pos doutorado", "Pós-doutorado"),
    (r"produtividade|\bpq\b", "Produtividade em Pesquisa (PQ)"),
    (r"especializacao", "Especialização"),
    (r"extens", "Extensão"),
    (r"pibid", "PIBID"),
    (r"residencia pedagog", "Residência Pedagógica"),
    (r"monitor", "Monitoria"),
    (r"\bpet\b", "PET"),
    (r"permanencia|assistencia estudantil", "Permanência / assistência estudantil"),
    (r"prouni", "ProUni"),
    (r"ciencia sem fronteiras|fulbright|\bafs\b", "Intercâmbio"),
    (r"apoio tecnico", "Apoio técnico à pesquisa"),
    (r"jovem cientista|jovem pesquisadora", "Jovem pesquisadora / cientista"),
    (r"estagio", "Estágio"),
]
_ORDEM_BOLSAS = [r for _, r in _BOLSAS] + ["Outras bolsas"]


def interpretar_bolsas(texto: str) -> list[str]:
    """Lista padronizada de bolsas que a pessoa já teve. "Não" → []."""
    texto = limpar_espacos(texto)
    if not texto or chave(texto) in {"nao", "n", "nunca"}:
        return []
    bolsas = set()
    for segmento in dividir_fora_de_parenteses(texto, ",;"):
        k = chave(segmento)
        if k in {"sim", "nao", ""}:
            continue
        achou = False
        for padrao, rotulo in _BOLSAS:
            if re.search(padrao, k):
                bolsas.add(rotulo)
                achou = True
        if not achou:
            bolsas.add("Outras bolsas")
    return sorted(bolsas, key=_ORDEM_BOLSAS.index)
