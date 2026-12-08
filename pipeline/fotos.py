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


VERSAO_RECORTE = "3"  # mude para reprocessar todas as fotos (ex.: depois de alterar o enquadramento)


def nome_publico(drive_id: str, foco: tuple | None = None) -> str:
    extra = f":{foco}" if foco else ""
    return hashlib.sha256(f"{drive_id}:{VERSAO_RECORTE}{extra}".encode()).hexdigest()[:16] + ".jpg"


ARQUIVO_FOCO = Path(__file__).parent / "referencias" / "fotos_foco.csv"


def carregar_focos(arquivo: Path = ARQUIVO_FOCO) -> dict[str, tuple[float, float, float]]:
    """Enquadramento manual, para as fotos em que a detecção automática erra.

    Cada linha: pessoa (id público), x e y do centro do rosto e tamanho do recorte,
    todos como fração da imagem (0 a 1; o tamanho é fração do lado menor)."""
    import csv

    if not arquivo.exists():
        return {}
    focos = {}
    with arquivo.open(encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            try:
                focos[linha["pessoa"].strip()] = (float(linha["x"]), float(linha["y"]), float(linha["tamanho"]))
            except (KeyError, ValueError):
                continue
    return focos


def _aparar_bordas(imagem: Image.Image) -> Image.Image:
    """Tira margens lisas (ex.: print de tela com a foto no meio e faixas brancas/pretas em volta).

    Marca o que difere da cor das bordas, apaga detalhes pequenos (ícones, textos da interface)
    e fica com o maior bloco. Só corta se sobrar uma área razoável."""
    try:
        import cv2
        import numpy as np
    except ImportError:  # pragma: no cover
        return imagem
    escala = 600 / max(imagem.size)
    peq = np.asarray(imagem.resize((max(1, round(imagem.width * escala)), max(1, round(imagem.height * escala))))).astype(int)
    borda = np.concatenate([peq[0], peq[-1], peq[:, 0], peq[:, -1]])
    fundo = np.median(borda, axis=0)
    if np.abs(borda - fundo).sum(1).mean() > 25:  # bordas não são lisas: é uma foto comum
        return imagem
    diferente = (np.abs(peq - fundo).sum(2) > 45).astype("uint8")
    k = max(3, int(min(peq.shape[:2]) * 0.04))
    diferente = cv2.morphologyEx(diferente, cv2.MORPH_OPEN, np.ones((k, k), "uint8"))
    n, rotulos, stats, _ = cv2.connectedComponentsWithStats(diferente)
    if n <= 1:
        return imagem
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = stats[i, :4]
    if w * h < 0.15 * peq.shape[0] * peq.shape[1] or w * h > 0.97 * peq.shape[0] * peq.shape[1]:
        return imagem
    f = 1 / escala
    return imagem.crop((round(x * f), round(y * f), round((x + w) * f), round((y + h) * f)))


def _rosto(imagem: Image.Image):
    """Rosto mais confiável (x, y, largura, altura) ou None. Usa os detectores clássicos do OpenCV.

    Escolhe pela confiança do detector, não pelo tamanho: assim um rosto estampado na camiseta
    ou num pôster ao fundo não ganha só por ser maior."""
    try:
        import cv2
        import numpy as np
    except ImportError:  # pragma: no cover
        return None
    escala = 800 / max(imagem.size)
    pequena = imagem.resize((round(imagem.width * escala), round(imagem.height * escala))) if escala < 1 else imagem
    cinza = cv2.equalizeHist(cv2.cvtColor(np.asarray(pequena), cv2.COLOR_RGB2GRAY))
    minimo = max(20, int(min(cinza.shape) * 0.05))
    tentativas = (
        ("haarcascade_frontalface_alt.xml", 4),
        ("haarcascade_frontalface_default.xml", 6),
        ("haarcascade_profileface.xml", 5),
    )
    for modelo, vizinhos in tentativas:
        detector = cv2.CascadeClassifier(cv2.data.haarcascades + modelo)
        if detector.empty():
            continue
        caixas, _, pesos = detector.detectMultiScale3(
            cinza, scaleFactor=1.05, minNeighbors=vizinhos, minSize=(minimo, minimo), outputRejectLevels=True
        )
        if len(caixas):
            candidatos = list(zip([tuple(map(float, c)) for c in caixas], np.ravel(pesos)))
            # Um "rosto" logo abaixo de outro, na mesma linha vertical, está no corpo da pessoa
            # (estampa de camiseta, por exemplo): fica de fora.
            def no_corpo(c):
                x, y, w, h = c
                return any(
                    oy + oh <= y + h * 0.2 and abs((ox + ow / 2) - (x + w / 2)) < max(w, ow) * 0.8 and y - oy < 4 * max(h, oh)
                    for (ox, oy, ow, oh), _ in candidatos if (ox, oy, ow, oh) != c
                )
            candidatos = [c for c in candidatos if not no_corpo(c[0])] or candidatos
            x, y, w, h = max(candidatos, key=lambda c: c[1])[0]
            f = 1 / min(escala, 1)
            return x * f, y * f, w * f, h * f
    return None


def enquadrar(imagem: Image.Image, foco: tuple | None = None) -> Image.Image:
    """Recorte quadrado: centrado no rosto, se houver; senão, no terço de cima (onde o rosto costuma estar)."""
    if foco:
        largura, altura = imagem.size
        fx, fy, ft = foco
        lado = min(ft * min(largura, altura), largura, altura)
        cx, cy = fx * largura, fy * altura
        esquerda = min(max(cx - lado / 2, 0), largura - lado)
        topo = min(max(cy - lado / 2, 0), altura - lado)
        return imagem.crop((round(esquerda), round(topo), round(esquerda + lado), round(topo + lado)))
    imagem = _aparar_bordas(imagem)
    largura, altura = imagem.size
    rosto = _rosto(imagem)
    if rosto:
        x, y, w, h = rosto
        lado = min(max(w, h) * 2.2, largura, altura)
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


def reduzir(conteudo: bytes, foco: tuple | None = None) -> bytes:
    imagem = Image.open(io.BytesIO(conteudo))
    imagem = ImageOps.exif_transpose(imagem)  # respeita a rotação do celular antes de jogar o EXIF fora
    imagem = imagem.convert("RGB")
    imagem = enquadrar(imagem, foco)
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
    focos = carregar_focos()
    caminhos, avisos = {}, []
    contagem = {"existentes": 0, "baixadas": 0, "falhas": 0, "removidas": 0}
    usados = set()
    for pessoa, url in urls_por_pessoa.items():
        drive_id = id_do_drive(url)
        if not drive_id:
            continue
        foco = focos.get(pessoa)
        nome = nome_publico(drive_id, foco)
        usados.add(nome)
        destino = PASTA_FOTOS / nome
        if destino.exists():
            contagem["existentes"] += 1
        else:
            try:
                destino.write_bytes(reduzir(baixar(drive_id), foco))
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
