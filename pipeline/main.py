"""Ponto de entrada: python -m pipeline.main [--sem-fotos]"""

import sys

from . import config, exportar, fotos, limpeza, sheets


def main() -> None:
    if not config.SPREADSHEET_ID:
        raise SystemExit("Defina SPREADSHEET_ID no .env ou nos secrets do GitHub.")
    respostas = sheets.ler_respostas()
    dicionario = sheets.ler_dicionario()
    registros, pendencias, resumo = limpeza.limpar(respostas, dicionario)

    if "--sem-fotos" in sys.argv:
        caminhos, contagem = {}, {"puladas": len(registros)}
    else:
        urls = {r["id"]: r["foto_url_drive"] for r in registros}
        caminhos, contagem, avisos = fotos.sincronizar(urls, fotos.baixador_drive(sheets.credenciais()))
        nomes = {r["id"]: r["nome"] for r in registros}
        pendencias += [{"id": i, "nome": nomes[i], "coluna": "foto", "valor": "", "aviso": a} for i, a in avisos]

    exportar.gravar(registros, pendencias, resumo, caminhos)
    print(exportar.resumo_para_log(resumo, pendencias, contagem))


if __name__ == "__main__":
    main()
