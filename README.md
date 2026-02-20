# 🔗 URL Shortener API

API REST para encurtar URLs com analytics em tempo real, construída com **FastAPI** + **SQLite** + **JWT Auth**.

## Funcionalidades

- ✅ Autenticação com JWT (register, login, perfil)
- ✅ Encurtamento com código automático (7 chars) ou slug personalizado
- ✅ Links com data de expiração
- ✅ Registro de visitas (IP, user-agent, referer)
- ✅ Analytics: cliques totais, IPs únicos, cliques por dia, top referers
- ✅ QR Code PNG gerado on-the-fly
- ✅ Rate limiting (60 req/min no redirect, 200 req/min geral)
- ✅ Documentação interativa automática (Swagger UI)

---

## Stack

| Camada | Tecnologia |
|---|---|
| Framework | [FastAPI](https://fastapi.tiangolo.com) |
| Banco de dados | SQLite via [SQLAlchemy](https://www.sqlalchemy.org) |
| Autenticação | JWT — [python-jose](https://github.com/mpdavis/python-jose) + [passlib/bcrypt](https://passlib.readthedocs.io) |
| Validação | [Pydantic v2](https://docs.pydantic.dev) |
| Rate limiting | [slowapi](https://github.com/laurentS/slowapi) |
| QR Code | [qrcode](https://github.com/lincolnloop/python-qrcode) |
| Servidor | [Uvicorn](https://www.uvicorn.org) |

---

## Estrutura do projeto

```
url-shortener/
├── app/
│   ├── main.py           # Entry point, middleware, redirect catch-all
│   ├── database.py       # Engine, sessão e Base do SQLAlchemy
│   ├── models.py         # ORM: User, URL, Visit
│   ├── schemas.py        # Pydantic: schemas de entrada e saída
│   ├── dependencies.py   # Dependência get_current_user (JWT guard)
│   ├── routers/
│   │   ├── auth.py       # POST /auth/register, /login | GET /auth/me
│   │   ├── urls.py       # CRUD de URLs + endpoint de QR Code
│   │   └── analytics.py  # GET /analytics/{url_id}
│   └── utils/
│       ├── security.py   # Hash de senha (bcrypt) e criação/decode de JWT
│       └── shortener.py  # Gerador de short codes e validação de slugs
├── .env.example
├── requirements.txt
└── README.md
```

---

## Instalação e execução

### Pré-requisitos

- Python 3.10+
- pip

### 1. Clone o repositório

```bash
git clone <url-do-repo>
cd url-shortener
```

### 2. Crie e ative o ambiente virtual

```bash
# Linux / macOS
python -m venv .venv
source .venv/bin/activate

# Windows
python -m venv .venv
.venv\Scripts\activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Configure as variáveis de ambiente

```bash
cp .env.example .env
```

Edite o `.env` e preencha ao menos o `SECRET_KEY`:

```env
# Gere uma chave segura:
# python -c "import secrets; print(secrets.token_hex(32))"
SECRET_KEY=sua-chave-secreta-aqui

DATABASE_URL=sqlite:///./shortener.db
ACCESS_TOKEN_EXPIRE_MINUTES=60
BASE_URL=http://localhost:8000
```

### 5. Inicie o servidor

```bash
uvicorn app.main:app --reload
```

O banco de dados SQLite é criado automaticamente na primeira execução.

---

## Documentação interativa

| Interface | URL |
|---|---|
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

---

## Endpoints

### Autenticação

| Método | Rota | Auth | Descrição |
|---|---|---|---|
| `POST` | `/auth/register` | — | Criar conta |
| `POST` | `/auth/login` | — | Login → retorna JWT |
| `GET` | `/auth/me` | ✅ | Dados do usuário autenticado |

### URLs

| Método | Rota | Auth | Descrição |
|---|---|---|---|
| `POST` | `/urls/` | ✅ | Encurtar uma URL |
| `GET` | `/urls/` | ✅ | Listar meus links (paginado) |
| `GET` | `/urls/{id}` | ✅ | Detalhes de um link |
| `PATCH` | `/urls/{id}` | ✅ | Atualizar título ou status |
| `DELETE` | `/urls/{id}` | ✅ | Deletar link e suas visitas |
| `GET` | `/urls/{id}/qr` | ✅ | QR Code PNG do link |

### Analytics

| Método | Rota | Auth | Descrição |
|---|---|---|---|
| `GET` | `/analytics/{id}` | ✅ | Analytics completo do link |

### Redirect

| Método | Rota | Auth | Descrição |
|---|---|---|---|
| `GET` | `/{short_code}` | — | Redireciona e registra a visita |

---

## Exemplos de uso

### Criar conta

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "voce@email.com", "password": "senha123"}'
```

### Login

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "voce@email.com", "password": "senha123"}'

# Resposta:
# { "access_token": "eyJ...", "token_type": "bearer" }
```

### Encurtar uma URL

```bash
curl -X POST http://localhost:8000/urls/ \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "original_url": "https://www.example.com/pagina-muito-longa",
    "title": "Meu link",
    "custom_code": "meu-link",
    "expires_at": "2024-12-31T23:59:59"
  }'
```

### Ver analytics

```bash
curl http://localhost:8000/analytics/1 \
  -H "Authorization: Bearer SEU_TOKEN"

# Resposta:
# {
#   "url_id": 1,
#   "short_code": "meu-link",
#   "total_clicks": 42,
#   "unique_ips": 15,
#   "clicks_by_day": [ { "date": "2024-01-20", "count": 10 }, ... ],
#   "top_referers": [ { "referer": "https://google.com", "count": 8 }, ... ],
#   "recent_visits": [ ... ]
# }
```

### Baixar QR Code

```bash
curl http://localhost:8000/urls/1/qr \
  -H "Authorization: Bearer SEU_TOKEN" \
  --output qr.png
```

---

## Banco de dados

O projeto usa **SQLite por padrão** — nenhuma instalação adicional necessária. O arquivo `shortener.db` é criado automaticamente na raiz do projeto.

Para usar **PostgreSQL** em produção, basta alterar o `.env`:

```env
DATABASE_URL=postgresql://usuario:senha@localhost:5432/shortener
```

E instalar o driver:

```bash
pip install psycopg2-binary
```

### Modelo de dados

```
User          URL              Visit
────────      ─────────────    ──────────────
id            id               id
email         original_url     url_id  ──→ URL
password      short_code       ip_address
created_at    title            user_agent
              user_id  ──→ User referer
              expires_at       created_at
              is_active
              created_at
```

---

## Rate Limiting

| Rota | Limite |
|---|---|
| `GET /{short_code}` | 60 req/min por IP |
| Demais rotas | 200 req/min por IP |

Ao exceder o limite, a API retorna `429 Too Many Requests`.

---

## Regras de negócio

- **Senhas** devem ter no mínimo 6 caracteres
- **Slugs personalizados** aceitam 3–20 caracteres alfanuméricos e hífens
- Palavras reservadas (`docs`, `auth`, `urls`, `analytics`, etc.) não podem ser usadas como slug
- Links **expirados** ou **desativados** retornam `410 Gone` no redirect
- Deletar um link remove automaticamente todas as suas visitas (cascade)

---

## Variáveis de ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `SECRET_KEY` | `dev-secret-key-...` | Chave de assinatura do JWT — **mude em produção** |
| `DATABASE_URL` | `sqlite:///./shortener.db` | URL de conexão com o banco |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Tempo de vida do JWT em minutos |
| `BASE_URL` | `http://localhost:8000` | URL base usada nos QR Codes |
