# Guia para agentes

Orientações para agentes que trabalham neste repositório.

## Sobre o projeto

API FastAPI que integra a API da Rede (Itaú) — autenticação OAuth2, links de pagamento e consultas de vendas e pagamentos (`merchant-statement`) — ao ERP Sankhya. A rotina consulta pagamentos na Rede e atualiza data e identificador do pagamento no Sankhya.

Código, logs, mensagens de erro e documentação são em português. Mantenha esse idioma.

## Como executar

Requisitos: Python 3.10 ou superior.

```powershell
python .
```

O comando prepara o ambiente virtual, instala o projeto e inicializa o banco SQLite. Configure o `.env` com base em `example.env` e inicie a API:

```powershell
venv\Scripts\python -m rede.main
```

O servidor executa `rede.app:app`, usando `HOST` e `PORT` do `.env`. A documentação interativa fica em `/docs`. O projeto não possui testes automatizados, lint ou CI configurados.

## Estrutura

```text
src/rede/
├── app.py                       # FastAPI, CORS e ciclo de vida do scheduler
├── main.py                      # Inicialização do Uvicorn
├── controllers/api.py           # Rotas e modelos Pydantic
├── database/
│   ├── database.py              # SQLAlchemy e SQLite
│   └── models.py                # Modelo Token
├── models/                      # Dataclasses de Rede, Sankhya, tokens e retornos
├── scripts/                     # Scripts auxiliares
├── services/
│   ├── rotina.py                # Orquestra Rede → Sankhya
│   ├── scheduler.py             # Job diário
│   ├── token.py                 # Persistência dos tokens
│   ├── rede/
│   │   ├── autenticacao.py
│   │   ├── link_pagamento.py
│   │   └── vendas.py
│   └── sankhya/
│       ├── autenticacao.py
│       ├── financeiro.py
│       ├── pagamento.py
│       └── retorno.py           # Leitura de respostas e payload do DatasetSP.save
└── utils/log.py                 # Logging em ./logs/AAAAMM.log
```

## Rotas

| Rota | Autenticação | Serviço |
|---|---|---|
| `GET /info` | — | Health check |
| `POST /auth/login` | — | `rede.autenticacao.AutenticacaoService.logar` |
| `POST /vendas/consulta-parcelas` | Bearer | `VendasService.consultarVendasParceladas` |
| `POST /vendas/consulta-pgto-oc` | Bearer | `VendasService.consultarPagamentosOc` |
| `POST /vendas/consulta-pgto-id` | Bearer | `VendasService.consultarPagamentosId` |
| `POST /rotina/registra-pagamento` | — | `RotinaService.registrarDadosPagamento` |
| `POST /rotina/atualiza-pagamento` | — | `RotinaService.atualizarDadosPagamento` |

A dependência `validar_token` verifica apenas se há um Bearer não vazio; não valida o valor do token.

## Serviços e integrações

### Rede

- Os serviços ficam em `src/rede/services/rede/`.
- Ambientes: `trn` (teste) e `prd` (produção); pacotes: `pgto` (link de pagamento) e `vendas` (merchant-statement).
- As URLs são obtidas das variáveis `URL_*` e `URL_AUTH_*` no `.env`.
- A autenticação usa `BASIC_CLIENT_*`; `BASIC_CLIENT_SP` tem prioridade sobre o parâmetro `auth` recebido por `AutenticacaoService`.
- Serviços retornam a resposta de erro da Rede (com a chave `message`) em vez de necessariamente lançar exceção; os chamadores verificam essa chave.

### Sankhya

- Os serviços ficam em `src/rede/services/sankhya/`.
- O gateway usa `CRUDServiceProvider.loadRecords` para leitura e `DatasetSP.save` para gravação.
- A entidade `AD_REDEPAGAMENTO` é atualizada por `PagamentoService`.
- O payload de `DatasetSP.save` referencia campos por posição em `self.fields`. Monte os registros com `RegistroDataset`, que converte o nome do campo na posição.
- As datas da Rede usam `AAAA-MM-DD`; as do Sankhya, `DD/MM/AAAA`. O cruzamento usa `saleSummaryNumber` ↔ `salesumnum` e a data de vencimento.
- O código lê `URL_AUTH_SNK`, `XTOKEN` e `APP_ID`, variáveis que não estão no `example.env`.

### Tokens e agendamento

- Os tokens de Rede e Sankhya são armazenados na tabela SQLite `tokens`, uma linha por sistema, com expiração antecipada em 60 segundos.
- Métodos que chamam APIs externas usam `@AutenticacaoService.accessToken` para disponibilizar e limpar o token durante a chamada.
- O scheduler executa diariamente às 01:00, no fuso `America/Sao_Paulo`, e processa o dia anterior para cada empresa de `COMPANY_NUMBER_LIST`.

## Configuração e segurança

Use `example.env` como modelo. As variáveis principais incluem `HOST`, `PORT`, `API_TITLE`, `API_DESCRIPTION`, `API_VERSION`, `LOGGER_FORMAT`, `COMPANY_NUMBER_LIST`, `BASIC_CLIENT_*` e `URL_*`.

Nunca faça commit de `.env`, arquivos de tokens `*.json`, bancos `*.sqlite` ou da pasta `logs/`.

## Convenções

- Use nomes de métodos e variáveis em camelCase e português; nomes de classes terminam em `Service`.
- Preserve os imports absolutos existentes, que começam com `src.rede...`; execute os comandos a partir da raiz do repositório.
- Mantenha os padrões de logger, `load_dotenv()` e tratamento de erros usados nos módulos existentes.
- Dados trocados entre services, rotina e rotas usam as dataclasses de `src/rede/models/`; converta o JSON das APIs logo após a chamada (`deJson`/`deLinha`). Dicionários ficam restritos ao JSON enviado ou recebido.
- Retornos das rotinas usam `RetornoRotina`/`RetornoRegistro` (`sucesso`, `mensagem`, ...).
- O banco é SQLite em `src/rede/database/db.sqlite`; o ambiente-alvo é Windows.

## Documentação do projeto

- [readme.md](readme.md): instalação, configuração e uso da API.
- [DOCUMENTACAO_TECNICA.md](DOCUMENTACAO_TECNICA.md): banco, modelos, rotas e serviços. Atualize-o quando mudar models, rotas ou services.
