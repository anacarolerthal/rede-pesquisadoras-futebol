"""E-mail, LinkedIn e Lattes."""

import difflib
import re
from urllib.parse import unquote, urlparse

from .texto import chave, limpar_espacos

# --------------------------------------------------------------------------------------
# E-mail
# --------------------------------------------------------------------------------------

_EMAIL_VALIDO = re.compile(r"^[a-z0-9._%+'-]+@[a-z0-9.-]+\.[a-z]{2,}$")

# Erros de digitação comuns em provedores conhecidos
_DOMINIOS_CORRIGIDOS = {
    "gmail.con": "gmail.com", "gmail.co": "gmail.com", "gmial.com": "gmail.com",
    "gmai.com": "gmail.com", "gmail.cm": "gmail.com", "gmail.com.br": "gmail.com",
    "hotmail.con": "hotmail.com", "hotmal.com": "hotmail.com", "hotmai.com": "hotmail.com",
    "outlook.con": "outlook.com", "yahoo.con.br": "yahoo.com.br", "yaho.com.br": "yahoo.com.br",
}


def _normalizar_email(texto: str) -> str:
    texto = limpar_espacos(texto).lower()
    texto = re.sub(r"^mailto:", "", texto)
    texto = re.sub(r"\s+", "", texto).strip(".,;<>()")
    if "@" in texto:
        usuario, dominio = texto.rsplit("@", 1)
        texto = f"{usuario}@{_DOMINIOS_CORRIGIDOS.get(dominio, dominio)}"
    return texto


def email_valido(texto: str) -> bool:
    return bool(_EMAIL_VALIDO.match(texto))


def limpar_email(contato: str, login: str = "") -> tuple[str, list[str]]:
    """E-mail de contato padronizado. Se estiver inválido e o e-mail de login for quase igual
    (mesmo endereço com erro de digitação), usa o de login."""
    original = limpar_espacos(contato)
    email = _normalizar_email(original)
    login = _normalizar_email(login)
    if email_valido(login) and email != login and _mesmo_endereco_com_erro(email, login):
        return login, [f"e-mail corrigido pelo e-mail de login: '{original}'"]
    if email_valido(email):
        return email, []
    if not original:
        return "", []
    return "", [f"e-mail inválido: '{original}'"]


_PROVEDORES = {
    "gmail.com", "hotmail.com", "hotmail.com.br", "outlook.com", "outlook.com.br", "live.com",
    "yahoo.com", "yahoo.com.br", "icloud.com", "uol.com.br", "bol.com.br", "terra.com.br",
    "msn.com", "protonmail.com", "proton.me", "ig.com.br",
}


def _mesmo_endereco_com_erro(email: str, login: str) -> bool:
    """O contato é o próprio login com erro de digitação? (mesmo usuário, domínio quase igual,
    e o domínio digitado não é um provedor real, caso em que seria outro endereço legítimo)."""
    if "@" not in email:
        return difflib.SequenceMatcher(None, email, login).ratio() >= 0.9
    u1, d1 = email.rsplit("@", 1)
    u2, d2 = login.rsplit("@", 1)
    if u1.replace(".", "") != u2.replace(".", ""):
        return False
    if not email_valido(email):
        return True
    return d1 not in _PROVEDORES and difflib.SequenceMatcher(None, d1, d2).ratio() >= 0.8


def resposta_sim(texto: str) -> bool:
    return chave(texto) in {"sim", "s", "yes", "pode", "autorizo"}


# --------------------------------------------------------------------------------------
# Links
# --------------------------------------------------------------------------------------

_URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|br|org|net|me|io|google)(?:/\S*)?", re.IGNORECASE)


def _urls(texto: str) -> list[str]:
    """Todas as URLs dentro do texto (inclusive sem https:// e grudadas em outras palavras)."""
    texto = limpar_espacos(texto)
    return [u.rstrip(".,;)]>\"'") for u in _URL_RE.findall(texto)]


def _parse(url: str):
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url
    return urlparse(url)


# LinkedIn --------------------------------------------------------------------------

def _linkedin_de_url(url: str) -> tuple[str, str]:
    """Devolve (url_canônica, motivo_se_inválida)."""
    p = _parse(url)
    host = p.netloc.lower()
    if not host.endswith("linkedin.com"):
        return "", ""
    partes = [unquote(x) for x in p.path.split("/") if x]
    if len(partes) >= 2 and partes[0] in ("in", "pub"):
        if partes[0] == "pub":
            return "https://www.linkedin.com/pub/" + "/".join(partes[1:]), ""
        return f"https://www.linkedin.com/in/{partes[1]}", ""
    return "", f"link do LinkedIn que não é de perfil ({'/'.join(partes[:2]) or 'página inicial'})"


def limpar_linkedin(texto: str) -> tuple[str, list[str]]:
    texto = limpar_espacos(texto)
    if not texto:
        return "", []
    motivo = ""
    for url in _urls(texto):
        canonica, m = _linkedin_de_url(url)
        if canonica:
            return canonica, []
        motivo = motivo or m
    if motivo:
        return "", [motivo]
    if _urls(texto):
        return "", [f"link que não é do LinkedIn: '{texto[:80]}'"]
    if re.match(r"^\s*n[aã]o\b|^\s*-+\s*$|^\s*n/?a\s*$", texto, re.IGNORECASE):
        return "", []  # "Não tenho" e afins
    return "", [f"texto sem link: '{texto[:80]}'"]


# Lattes -----------------------------------------------------------------------------

_ID16_RE = re.compile(r"(?<!\d)(\d{16})(?!\d)")
_IDK_RE = re.compile(r"\b(K\d{7}[A-Z]\d)\b")


def limpar_lattes(texto: str) -> tuple[str, list[str]]:
    """Link do Lattes no formato canônico.

    Aceitos: lattes.cnpq.br/<16 dígitos>, "ID Lattes: <16 dígitos>" e o identificador
    K0000000A0 do buscatextual (vira o link público sem o token de captcha).
    Links internos de edição do currículo (cvlattesweb), encurtadores e outros sites
    não identificam o currículo e viram aviso.
    """
    texto = limpar_espacos(texto)
    if not texto:
        return "", []
    m = _ID16_RE.search(texto)
    if m:
        return f"http://lattes.cnpq.br/{m.group(1)}", []
    m = _IDK_RE.search(texto)
    if m:
        return f"http://buscatextual.cnpq.br/buscatextual/visualizacv.do?id={m.group(1)}", []
    if re.search(r"(?<!\d)\d{14,15}(?!\d)", texto):
        return "", [f"ID do Lattes incompleto (faltam dígitos): '{texto[:80]}'"]
    baixo = texto.lower()
    if "cvlattesweb" in baixo:
        return "", ["link da área de edição do Lattes (só funciona para a dona do currículo)"]
    if "buscatextual" in baixo:
        return "", ["link do buscatextual sem o identificador do currículo"]
    if "share.google" in baixo or "goo.gl" in baixo or "bit.ly" in baixo:
        return "", [f"link encurtado, não dá para saber o currículo: '{texto[:80]}'"]
    if _urls(texto):
        return "", [f"link que não é do Lattes: '{texto[:80]}'"]
    if re.match(r"^\s*n[aã]o\b|^\s*-+\s*$|^\s*n/?a\s*$", texto, re.IGNORECASE):
        return "", []
    return "", [f"texto sem link: '{texto[:80]}'"]


def trocar_links_de_lugar(linkedin: str, lattes: str) -> tuple[str, str, list[str]]:
    """Se o link do LinkedIn foi colado no campo do Lattes (ou vice-versa) e o campo certo
    está vazio, move para o lugar certo."""
    avisos = []
    if not limpar_linkedin(linkedin)[0] and limpar_linkedin(lattes)[0]:
        avisos.append("link do LinkedIn estava no campo do Lattes")
        linkedin, lattes = lattes, ("" if not limpar_lattes(linkedin)[0] else linkedin)
    elif not limpar_lattes(lattes)[0] and limpar_lattes(linkedin)[0]:
        avisos.append("link do Lattes estava no campo do LinkedIn")
        lattes, linkedin = linkedin, ("" if not limpar_linkedin(lattes)[0] else lattes)
    return linkedin, lattes, avisos
