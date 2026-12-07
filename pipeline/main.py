"""Ponto de entrada: python -m pipeline.main"""

from . import config, exportar, limpeza, sheets


def main() -> None:
    if not config.SPREADSHEET_ID:
        raise SystemExit("Defina SPREADSHEET_ID no .env ou nos secrets do GitHub.")
    respostas = sheets.ler_respostas()
    dicionario = sheets.ler_dicionario()
    tratado = limpeza.limpar(respostas, dicionario)
    n = exportar.para_json(tratado)
    exportar.metadados(n)
    print(f"{n} pesquisadoras exportadas para {config.SAIDA_JSON}")


if __name__ == "__main__":
    main()
