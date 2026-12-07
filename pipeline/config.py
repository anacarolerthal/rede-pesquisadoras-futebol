"""Configuração do pipeline: planilha, aba e mapeamento das colunas."""

import os

from dotenv import load_dotenv

load_dotenv()

SPREADSHEET_ID = os.environ.get("SPREADSHEET_ID", "")
ABA_RESPOSTAS = "Respostas ao formulário 2"
ABA_DICIONARIO = "Dicionário"  # correções manuais (valor bruto -> padronizado); opcional

SAIDA_JSON = "docs/data/pesquisadoras.json"
SAIDA_METADADOS = "docs/data/metadados.json"

# Cada coluna do formulário é identificada pelo início do cabeçalho (os cabeçalhos são longos
# e podem ganhar ajustes de texto). `publico` diz se o campo pode ir para o site.
# Campos marcados como "a decidir" estão como False até a equipe decidir.
COLUNAS = [
    # (início do cabeçalho, nome curto, público)
    ("Carimbo de data/hora", "carimbo", False),  # usado como chave interna
    ("Endereço de e-mail", "email_formulario", False),
    ("Nome Completo", "nome_completo", True),
    ("Nome social", "nome_social", True),
    ("E-mail", "email", False),  # só vai ao site se email_publico == Sim (ver exportar.py)
    ("Esse email pode ser um contato público", "email_publico", False),
    ("Linkedin", "linkedin", True),
    ("Link do currículo Lattes", "lattes", True),
    ("Identidade étnico-racial", "identidade_etnico_racial", False),  # dado sensível
    ("Você é uma pessoa com deficiência", "pcd", False),  # dado sensível
    ("Data de Nascimento", "data_nascimento", False),
    ("Identidade de gênero", "identidade_genero", False),
    ("Qual é o seu nível de escolaridade", "escolaridade", True),
    ("Você já foi bolsista", "bolsista", False),  # a decidir
    ("Área de formação na graduação", "area_graduacao", True),
    ("Área de formação no mestrado", "area_mestrado", True),
    ("Área de formação no doutorado", "area_doutorado", True),
    ("Região onde nasceu", "regiao_nascimento", False),  # a decidir
    ("Estado onde nasceu", "estado_nascimento", False),  # a decidir
    ("Cidade onde nasceu", "cidade_nascimento", False),  # a decidir
    ("Cidade onde realiza/realizou a Graduação", "cidade_graduacao", True),
    ("Cidade onde realiza/realizou o Mestrado", "cidade_mestrado", True),
    ("Cidade onde realiza/realizou o Doutorado", "cidade_doutorado", True),
    ("Cidade onde realiza/realizou o Pós Doc", "cidade_posdoc", True),
    ("Instituição onde fez a graduação", "instituicao_graduacao", True),
    ("Instituição onde fez o Mestrado", "instituicao_mestrado", True),
    ("Instituição onde fez o Doutorado", "instituicao_doutorado", True),
    ("Região onde atua hoje", "regiao_atuacao", True),
    ("Estado onde atua hoje", "estado_atuacao", True),
    ("Cidade onde atua hoje", "cidade_atuacao", True),
    ("Leia com atenção os sub-temas", "palavras_chave", True),
    ("Você pertence atualmente a algum grupo de pesquisa", "grupos_pesquisa", True),
    ("Inclua nesta seção uma foto", "foto", True),
    ("Inclua uma mini bio", "mini_bio", True),
]

CAMPOS_PUBLICOS = [nome for _, nome, publico in COLUNAS if publico]
