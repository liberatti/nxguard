---
description: Implante o NXGuard via Docker Compose, entenda a arquitetura NGINX/LuaJIT/ModSecurity v3 e faça seu primeiro login no console.
---

# Introdução & Início Rápido

O **NXGuard** é um API Gateway corporativo, proxy reverso e Web Application Firewall construído sobre **NGINX 1.31**, **OpenResty / LuaJIT**, **ModSecurity v3.0.14** e **OWASP CRS 4.25+**. Ele une verificação de reputação na borda em sub-milissegundos via **IPXA** com telemetria dual (**DuckDB** embutido ou **Elasticsearch / Kibana**), snapshots versionados de configuração e análise de regras SecLang assistida por IA.

## Visão Geral da Arquitetura

Cada requisição recebida passa por três etapas antes de chegar às aplicações de backend:

1. **Entrada & Pré-Validação LuaJIT na Borda**: os workers do NGINX avaliam bloqueios GeoIP por país, feeds RBL, rate limiting e listas de bypass do IPXA em microssegundos.
2. **Avaliação ModSecurity v3 & OWASP CRS**: inspeção profunda de Camada 7 contra o OWASP CRS 4.25+ e categorias SecLang customizadas (`11000–11999`), com modo de aplicação por rota.
3. **Control Plane Versionado & Telemetria Dual**: eventos de auditoria são indexados localmente no DuckDB ou transmitidos ao Elasticsearch/Kibana, enquanto toda alteração gera um snapshot imutável com hash **RFC 8785**.

![Diagrama de Arquitetura do NXGuard](/assets/architecture_diagram.png)

## Início Rápido com Docker Compose

Crie um arquivo `docker-compose.yml` para subir um gateway NXGuard single-node junto com o IPXA:

```yaml
services:
  nxguard:
    image: liberatti/nxguard:latest
    restart: unless-stopped
    depends_on:
      - ipxa
    environment:
      NXGUARD_ROLE: "main"
      NGINX_WORKER_PROCESSES: "auto"
      JWT_SECRET_KEY: "replace-with-a-strong-random-secret"
      TZ: "UTC"
    ports:
      - "5000:5000"   # Console de Gestão & API
      - "80:80"       # Gateway HTTP
      - "443:443"     # Gateway HTTPS
    volumes:
      - nxguard_data:/data

  ipxa:
    image: liberatti/ipxa:latest
    restart: unless-stopped
    volumes:
      - ipxa_data:/data

volumes:
  nxguard_data:
  ipxa_data:
```

Inicie a stack:

```bash
docker compose up -d
```

> [!WARNING]
> Sempre substitua `JWT_SECRET_KEY` por um segredo aleatório forte antes de expor o NXGuard fora do localhost. Em clusters multi-nó, todos os workers Gunicorn e nós devem compartilhar o mesmo `JWT_SECRET_KEY`.

## Primeiro Login no Console

| Configuração | Valor Padrão |
|---|---|
| URL do Console | `http://localhost:5000/nxg` |
| Administrador | `admin@nxguard.local` |
| Senha Inicial | `admin` |
| Portas do Gateway | `80` (HTTP) / `443` (HTTPS) |

> [!TIP]
> Após entrar, altere a senha padrão e siga esta ordem recomendada de configuração:
> 1. Verifique a saúde do cluster e integrações em [System Overview & Cluster](/pt/guide/cluster-overview).
> 2. Cadastre seus pools de backend em [Upstreams & Certificados](/pt/guide/upstreams-certificates).
> 3. Configure uma política reutilizável em [Sensores & Políticas](/pt/guide/sensors).
> 4. Exponha sua aplicação em [Serviços & Roteamento](/pt/guide/services).
