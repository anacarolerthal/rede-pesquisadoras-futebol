"""Nome completo, nome social e nome de exibição no site."""

import re

from .texto import capitalizar_nome, chave, eh_negativa, limpar_espacos

_EMAIL_RE = re.compile(r"\S+@\S+\.\S+")

# Respostas de "nome social" que querem dizer "use meu nome completo"
_MESMO_NOME = re.compile(
    r"^(o |a )?(mesm[oa]|igual|idem|sim|nenhum|nao tenho|o mesmo nome|mesmo nome|nome completo|"
    r"pode ser o nome completo|o mesmo de cima|igual ao (de cima|anterior)|ok)$"
)


def limpar_nome_social(texto: str) -> tuple[str, list[str]]:
    if _MESMO_NOME.match(chave(texto)):
        return "", []
    return limpar_nome(texto)


def limpar_nome(texto: str) -> tuple[str, list[str]]:
    """Corrige caixa e espaços. Devolve ("", aviso) se não parecer um nome."""
    texto = limpar_espacos(texto).strip(" .,;")
    if not texto or eh_negativa(texto):
        return "", []
    if _EMAIL_RE.search(texto):
        return "", ["e-mail no lugar do nome"]
    if any(ch.isdigit() for ch in texto):
        return capitalizar_nome(texto), ["nome com números"]
    return capitalizar_nome(texto), []


def nome_de_exibicao(nome_completo: str, nome_social: str) -> tuple[str, list[str]]:
    """Regra atual do site: mostra o nome social; se vazio ou inválido, o nome completo."""
    avisos = []
    if nome_social:
        if nome_completo and not _compartilha_nome(nome_completo, nome_social):
            avisos.append("nome social sem relação aparente com o nome completo")
        return nome_social, avisos
    if nome_completo:
        return nome_completo, avisos
    return "", ["sem nome utilizável"]


def _compartilha_nome(completo: str, social: str) -> bool:
    """True se algum pedaço do nome social começa igual a algum pedaço do nome completo
    ('Liginha' ~ 'Ligia' pelas 3 primeiras letras; 'Tati' ~ 'Tatiana')."""
    partes_completo = chave(completo).split()
    for parte in chave(social).split():
        prefixo = parte[:3]
        if len(prefixo) == 3 and any(p.startswith(prefixo) for p in partes_completo):
            return True
    return False
