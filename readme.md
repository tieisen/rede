# API de pagamentos Rede

API FastAPI que integra a API da Rede (Itaú) ao ERP Sankhya. O projeto consulta vendas e pagamentos na Rede e atualiza os dados correspondentes no Sankhya.

## Funcionalidades

- Autenticação na API da Rede para os ambientes de teste e produção.
- Consulta de vendas parceladas e de pagamentos por ordem de crédito ou identificador.
- Rotinas para consultar pagamentos e atualizar os dados financeiros no Sankhya.
- Agendamento diário da atualização dos pagamentos do dia anterior.
- Persistência local dos tokens de acesso em SQLite.

## Estrutura do projeto

```text
rede/
├── bootstrap.py
├── __main__.py
├── example.env
├── pyproject.toml
├── readme.md
└── src/
    └── rede/
        ├── app.py
        ├── main.py
        ├── controllers/
        │   └── api.py
        ├── database/
        │   ├── database.py
        │   └── models.py
        ├── scripts/
        │   └── consultar-venda-por-nsu.py
        ├── services/
        │   ├── rotina.py
        │   ├── scheduler.py
        │   ├── token.py
        │   ├── rede/
        │   │   ├── autenticacao.py
        │   │   ├── link_pagamento.py
        │   │   └── vendas.py
        │   └── sankhya/
        │       ├── autenticacao.py
        │       ├── financeiro.py
        │       └── pagamento.py
        └── utils/
            └── log.py
```

## Instalação e execução

Use Python 3.10 ou superior. Na raiz do repositório, prepare o ambiente virtual, instale as dependências e inicialize o banco SQLite:

```powershell
python .
```

Esse comando cria o ambiente `venv` e instala o projeto na primeira execução. Em seguida, copie `example.env` para `.env`, ajuste as configurações e inicie a API:

```powershell
Copy-Item example.env .env
venv\Scripts\python -m rede.main
```

O servidor usa `HOST` e `PORT` do `.env`. A documentação interativa do FastAPI fica disponível em `/docs`.

## Configuração

Use `example.env` como modelo. Configure, conforme os ambientes e serviços utilizados:

- `HOST`, `PORT`, `API_TITLE`, `API_DESCRIPTION` e `API_VERSION` para a API.
- `COMPANY_NUMBER_LIST` com os números das empresas separados por vírgula. Essa lista define as empresas aceitas pelas rotas e processadas pelo agendador.
- `BASIC_CLIENT_*` e `URL_*` para autenticação e URLs da Rede; os sufixos identificam serviço e ambiente.
- As credenciais e configurações de acesso ao Sankhya.

O código do Sankhya também lê `URL_AUTH_SNK`, `XTOKEN` e `APP_ID`; essas variáveis não constam no `example.env` atual e devem ser configuradas quando a integração com o Sankhya for utilizada. Não versione o arquivo `.env`.

## Rotas

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/info` | Verifica o estado da API. |
| `POST` | `/auth/login` | Solicita um token de acesso à Rede. |
| `POST` | `/vendas/consulta-parcelas` | Consulta vendas parceladas. |
| `POST` | `/vendas/consulta-pgto-oc` | Consulta pagamentos por ordem de crédito. |
| `POST` | `/vendas/consulta-pgto-id` | Consulta um pagamento por `paymentId`. |
| `POST` | `/rotina/registra-pagamento` | Consulta os dados de pagamento de uma venda pelo NSU. |
| `POST` | `/rotina/atualiza-pagamento` | Atualiza os dados de pagamento no Sankhya. |

As rotas `/vendas` exigem um cabeçalho `Authorization: Bearer <token>`. Atualmente, a dependência confere apenas a presença de um Bearer não vazio; ela não valida o token recebido. Os modelos das rotas e os formatos dos corpos podem ser consultados em `/docs`.

## Agendamento

Ao iniciar a aplicação, o APScheduler registra uma execução diária às 01:00, no fuso `America/Sao_Paulo`. A tarefa busca os pagamentos do dia anterior para cada empresa em `COMPANY_NUMBER_LIST` e atualiza os dados no Sankhya.

## Documentação adicional

- [DOCUMENTACAO_TECNICA.md](./DOCUMENTACAO_TECNICA.md): modelos, rotas e serviços.
- [Termos da conciliação Rede.html](./Termos%20da%20concilia%C3%A7%C3%A3o%20Rede.html): referência dos termos da conciliação.
