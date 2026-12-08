"""Funções de texto usadas por todas as regras de limpeza."""

import re
import unicodedata

# Respostas que significam "não tenho / não se aplica" em qualquer coluna aberta
_NEGATIVAS = re.compile(
    r"^\s*(?:"
    r"-+|\.+|x|n/?a|nada|nenhum[a]?|sem\b.*|"
    r"n[aã]o\b.*|nao\b.*|"
    r"(?:atualmente|no momento|ainda)\s+n[aã]o\b.*|"
    r"s[oó] tenho .*|"
    r"em andamento"
    r")\s*$",
    re.IGNORECASE,
)

PARTICULAS = {"da", "das", "de", "di", "do", "dos", "du", "e", "del", "della", "van", "von", "y"}


def limpar_espacos(valor) -> str:
    """Tira espaços nas pontas, troca espaços estranhos (nbsp etc.) e colapsa repetições."""
    if valor is None:
        return ""
    texto = unicodedata.normalize("NFC", str(valor))
    texto = re.sub(r"[  -​  　]", " ", texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    return texto.strip()


def sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def chave(texto: str) -> str:
    """Forma de comparação: minúsculas, sem acento, só letras/dígitos separados por um espaço."""
    return re.sub(r"[^a-z0-9]+", " ", sem_acento(limpar_espacos(texto)).lower()).strip()


def eh_negativa(texto: str, limite: int = 60) -> bool:
    """True para respostas como "Não", "Não tenho", "-", "Não se aplica", "Nenhum".

    Respostas longas que começam com "não" mas trazem conteúdo
    ("Nenhum ligado ao doutorado. Grupo 1: ...") não contam como negativas.
    """
    texto = limpar_espacos(texto)
    if not texto:
        return True
    return len(texto) <= limite and bool(_NEGATIVAS.match(texto))


def capitalizar_nome(texto: str) -> str:
    """Corrige nomes digitados TODO EM MAIÚSCULAS ou todo em minúsculas.

    Nomes com caixa mista são mantidos como a pessoa escreveu (ex.: "DaMatta", "McCartney").
    """
    texto = limpar_espacos(texto)
    letras = [c for c in texto if c.isalpha()]
    if not letras or not (all(c.isupper() for c in letras) or all(c.islower() for c in letras)):
        return texto
    palavras = []
    for i, palavra in enumerate(texto.lower().split(" ")):
        if i > 0 and palavra in PARTICULAS:
            palavras.append(palavra)
        else:
            palavras.append("-".join(p[:1].upper() + p[1:] for p in palavra.split("-")))
    return " ".join(palavras)


def capitalizar_rotulo(texto: str) -> str:
    """Para rótulos livres (áreas, palavras-chave): só a primeira letra maiúscula se tudo estiver
    em caixa única; caso contrário mantém."""
    texto = limpar_espacos(texto).strip(" .;,")
    letras = [c for c in texto if c.isalpha()]
    if letras and (all(c.isupper() for c in letras) or all(c.islower() for c in letras)):
        texto = texto.lower()
        return texto[:1].upper() + texto[1:]
    return texto[:1].upper() + texto[1:]


def dividir_fora_de_parenteses(texto: str, separadores: str = ",;") -> list[str]:
    """Divide por vírgula/ponto e vírgula, ignorando os que estão dentro de parênteses."""
    partes, atual, nivel = [], "", 0
    for ch in texto:
        if ch == "(":
            nivel += 1
        elif ch == ")":
            nivel = max(0, nivel - 1)
        if ch in separadores and nivel == 0:
            partes.append(atual)
            atual = ""
        else:
            atual += ch
    partes.append(atual)
    return [p.strip() for p in partes if p.strip()]
