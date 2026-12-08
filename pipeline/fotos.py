"""Baixa as fotos enviadas pelo formulário (Google Drive) e publica cópias reduzidas no site.

- Só baixa fotos que ainda não estão em docs/data/fotos/ (cada arquivo do Drive tem um ID fixo).
- Converte qualquer formato (JPEG, PNG, HEIC do iPhone...) para JPEG de até 400 px.
- Remove metadados EXIF (que podem conter localização GPS de onde a foto foi tirada).
- O nome do arquivo publicado é um hash do ID do Drive, para não expor o ID.
- Fotos de pessoas que saíram da base são apagadas na mesma execução.

Requer: Drive API ativada no projeto do Google Cloud e a pasta de fotos do formulário
compartilhada com a conta de serviço (Leitor).
"""

import hashlib
import io
import re
from pathlib import Path

from PIL import Image, ImageOps

try:  # suporte a HEIC (fotos de iPhone)
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:  # pragma: no cover
    pass

PASTA_FOTOS = Path("docs/data/fotos")

# Fotos de celular podem passar de 100 megapixels; o limite padrão do Pillow só gera um aviso falso
Image.MAX_IMAGE_PIXELS = 300_000_000
LADO_MAXIMO = 400
QUALIDADE = 82

_ID_DRIVE = re.compile(r"(?:id=|/d/)([\w-]{20,})")


def id_do_drive(url: str) -> str:
    m = _ID_DRIVE.search(url or "")
    return m.group(1) if m else ""


VERSAO_RECORTE = "2"  # mude para reprocessar todas as fotos (ex.: depois de alterar o enquadramento)


def nome_publico(drive_id: str) -> str:
    return hashlib.sha256(f"{drive_id}:{VERSAO_RECORTE}".encode()).hexdigest()[:16] + ".jpg"


def _rosto(imagem: Image.Image):
    """Maior rosto encontrado (x, y, largura, altura) ou None. Usa o detector clássico do OpenCV."""
    try:
        import cv2
        import numpy as np
    except ImportError:  # pragma: no cover
        return None
    escala = 800 / max(imagem.size)
    pequena = imagem.resize((round(imagem.width * escala), round(imagem.height * escala))) if escala < 1 else imagem
    cinza = cv2.equalizeHist(cv2.cvtColor(np.asarray(pequena), cv2.COLOR_RGB2GRAY))
    rostos = []
    for modelo in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
        detector = cv2.CascadeClassifier(cv2.data.haarcascades + modelo)
        if detector.empty():
            continue
        minimo = max(24, int(min(cinza.shape) * 0.08))
        rostos = list(detector.detectMultiScale(cinza, scaleFactor=1.1, minNeighbors=6, minSize=(minimo, minimo)))
        if rostos:
            break
    if not rostos:
        return None
    x, y, w, h = max(rostos, key=lambda r: r[2] * r[3])
    f = 1 / min(escala, 1)
    return x * f, y * f, w * f, h * f


def enquadrar(imagem: Image.Image) -> Image.Image:
    """Recorte quadrado: centrado no rosto, se houver; senão, no terço de cima (onde o rosto costuma estar)."""
    largura, altura = imagem.size
    rosto = _rosto(imagem)
    if rosto:
        x, y, w, h = rosto
        lado = min(max(w, h) * 2.6, largura, altura)
        cx, cy = x + w / 2, y + h / 2 + h * 0.15  # um pouco abaixo do centro do rosto, para pegar ombros
    else:
        lado = min(largura, altura)
        cx, cy = largura / 2, (lado / 2 if altura > largura else altura / 2)
        if altura > largura:
            cy = min(altura * 0.38, altura - lado / 2)
            cy = max(cy, lado / 2)
    esquerda = min(max(cx - lado / 2, 0), largura - lado)
    topo = min(max(cy - lado / 2, 0), altura - lado)
    return imagem.crop((round(esquerda), round(topo), round(esquerda + lado), round(topo + lado)))


def reduzir(conteudo: bytes) -> bytes:
    imagem = Image.open(io.BytesIO(conteudo))
    imagem = ImageOps.exif_transpose(imagem)  # respeita a rotação do celular antes de jogar o EXIF fora
    imagem = imagem.convert("RGB")
    imagem = enquadrar(imagem)
    imagem.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    saida = io.BytesIO()
    imagem.save(saida, "JPEG", quality=QUALIDADE, optimize=True)  # salvo sem EXIF
    return saida.getvalue()


def sincronizar(urls_por_pessoa: dict[str, str], baixar) -> tuple[dict[str, str], dict[str, int], list[tuple[str, str]]]:
    """Garante uma foto publicada para cada pessoa que enviou foto.

    urls_por_pessoa: {id_da_pessoa: url_do_drive}
    baixar: função(drive_id) -> bytes (injetada, para poder testar sem internet)
    Devolve ({id_da_pessoa: caminho_relativo_no_site}, contagens, [(id_da_pessoa, aviso)]).
    """
    PASTA_FOTOS.mkdir(parents=True, exist_ok=True)
    caminhos, avisos = {}, []
    contagem = {"existentes": 0, "baixadas": 0, "falhas": 0, "removidas": 0}
    usados = set()
    for pessoa, url in urls_por_pessoa.items():
        drive_id = id_do_drive(url)
        if not drive_id:
            continue
        nome = nome_publico(drive_id)
        usados.add(nome)
        destino = PASTA_FOTOS / nome
        if destino.exists():
            contagem["existentes"] += 1
        else:
            try:
                destino.write_bytes(reduzir(baixar(drive_id)))
                contagem["baixadas"] += 1
            except Exception as erro:  # sem acesso, arquivo apagado, formato ilegível...
                contagem["falhas"] += 1
                avisos.append((pessoa, f"foto não baixada: {type(erro).__name__}"))
                continue
        caminhos[pessoa] = f"data/fotos/{nome}"
    for arquivo in PASTA_FOTOS.glob("*.jpg"):
        if arquivo.name not in usados:
            arquivo.unlink()
            contagem["removidas"] += 1
    return caminhos, contagem, avisos


def baixador_drive(credenciais):
    """Cria a função de download usando as credenciais da conta de serviço."""
    from google.auth.transport.requests import AuthorizedSession

    sessao = AuthorizedSession(credenciais)

    def baixar(drive_id: str) -> bytes:
        resposta = sessao.get(
            f"https://www.googleapis.com/drive/v3/files/{drive_id}",
            params={"alt": "media", "supportsAllDrives": "true"},
            timeout=60,
        )
        resposta.raise_for_status()
        return resposta.content

    return baixar
