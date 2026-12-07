# Rede de Mulheres Pesquisadoras de Futebol no Brasil — mapa

Site estático (GitHub Pages) com o mapa das pesquisadoras, atualizado a partir das respostas do formulário.

## Como funciona

```
Google Sheets (privado)                GitHub Actions (semanal ou manual)              GitHub Pages
"Respostas ao formulário 2"  ──API──▶  1. lê as respostas (conta de serviço)    ──▶   docs/index.html
"Dicionário" (correções)               2. limpa coluna a coluna (pipeline/)            docs/data/pesquisadoras.json
                                       3. descarta campos sensíveis
                                       4. grava o JSON e faz commit
```

A planilha nunca é publicada nem alterada. Só o JSON tratado, com campos não sensíveis, entra no repositório.

## Estrutura

| Caminho | O que é |
|---|---|
| `pipeline/config.py` | ID da planilha, nome da aba e mapeamento das colunas (nome curto e se é público) |
| `pipeline/sheets.py` | Leitura da planilha pela API com a conta de serviço |
| `pipeline/limpeza.py` | Regras de limpeza, uma função por coluna |
| `pipeline/exportar.py` | Seleção dos campos públicos e escrita do JSON |
| `pipeline/main.py` | Ponto de entrada (`python -m pipeline.main`) |
| `docs/` | O site servido pelo GitHub Pages |
| `ci/atualizar-dados.yml` | Agendamento no GitHub Actions. **Mover para `.github/workflows/` antes do primeiro push** (`mkdir -p .github/workflows && mv ci/atualizar-dados.yml .github/workflows/`) |
| `.secrets/` | Chave da conta de serviço (**nunca vai para o git**) |
| `data/` | Cópias locais para desenvolvimento (**nunca vão para o git**) |

## Rodando localmente

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # e preencha
python -m pipeline.main
```

## Conta de serviço do Google

1. Projeto no Google Cloud com a **Google Sheets API** ativada.
2. Conta de serviço criada nesse projeto, com uma chave JSON salva em `.secrets/service-account.json`.
3. A planilha compartilhada com o e-mail da conta de serviço (`...@...iam.gserviceaccount.com`) como **Leitor**
   (ou **Editor**, se o script for escrever a aba "Respostas tratadas").
4. No GitHub, o conteúdo inteiro do JSON vai no secret `GOOGLE_SERVICE_ACCOUNT_JSON` e o ID da planilha no secret `SPREADSHEET_ID`.

## Dados pessoais

Etnia, deficiência, data de nascimento, identidade de gênero e o e-mail de login do formulário nunca saem do pipeline.
O e-mail de contato só é publicado quando a pessoa respondeu "SIM" à pergunta de contato público.
A lista do que é publicado está em `pipeline/config.py` (campo `publico`).
