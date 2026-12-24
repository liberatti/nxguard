---
description: Configure virtual hosts no NXGuard com Details (SANs, portas, Force SSL, TLS/mTLS, rate limit), HTTP Headers e rotas prioritárias na dialog Edit Route.
---

# Serviços & Roteamento

Um **Serviço** define um ponto de entrada exposto (virtual host) no NGINX, reunindo domínios, portas, certificados TLS/mTLS, limites de borda, cabeçalhos HTTP e rotas ordenadas por prioridade.

## Listagem & Filtros de Serviços

Acesse **Services** (`/nxg/services`) para consultar, pesquisar, ativar ou desativar virtual hosts.

![Lista de serviços com busca, filtros de status e TLS, resumo de portas e alternador de ativação](/assets/snapshots/services/list.png)

### Controles da Barra & Colunas

| Controle / Coluna | Descrição |
|---|---|
| `Create` | Abre o assistente para cadastrar um novo Serviço |
| Campo de busca | Filtra por nome ou domínio (`Search by name or domain...`) |
| `Status` / `TLS / SSL` | Refina por estado ativo ou configuração TLS |
| `NAME` | Identificador do serviço e resumo de protocolo/porta (ex.: `HTTPS:443 · HTTP:80`) |
| `DOMAINS` | Domínio principal e chips SAN associados ao virtual host |
| `ROUTES` | Prévia da rota principal com contador das demais (ex.: `+4`) |
| `ACTIONS` | Botão rápido de ativar/desativar e menu de ações (Editar, Excluir) |

---

## Editando um Serviço

Ao abrir um serviço (`/nxg/services/edit/:id`), você encontra três abas dedicadas: **Details**, **HTTP Headers** e **Routes**.

### Aba 1: Details

A aba **Details** controla limites do NGINX, domínios, portas, compressão e terminação TLS/mTLS.

![Edição de Serviço — aba Details com General Information, SANs, Rate Limiting, Compression, Port Bindings e SSL/TLS](/assets/snapshots/services/edit-details.png)

| Seção | Campo | Finalidade |
|---|---|---|
| **General Information** | `Name` | Identificador único do Serviço (ex.: `local-dev`) |
| | `Buffer (KB)` | Tamanho de alocação do buffer de proxy (ex.: `1024`) |
| | `Request Body Limit (MB)` | Limite máximo de upload mapeado para `client_max_body_size` |
| | `Request Timeout (seconds)` | Timeout de leitura/envio do upstream antes de retornar `504` |
| **Domains (SANs)** | `Domain name` | Adiciona ou remove nomes de servidor comparados ao header `Host` |
| **Rate Limiting** | `Rate Limiting` | Requisições por segundo permitidas por cliente (`0` desabilita) |
| **Compression** | `Add MIME Type` | Gerencia os chips MIME elegíveis para compressão gzip (`text/plain`, `application/json`, `text/css`, etc.) |
| **Port Bindings** | `PORT`, `PROTOCOL`, `FORCE SSL` | Associa listeners como `443` (`HTTPS`) e `80` (`HTTP`), com redirecionamento opcional HTTP→HTTPS |
| **SSL / TLS Configuration** | `Certificate` | Seleciona certificado da CA Interna, ACME ou PEM customizado |
| | `Require Client Certificate (mTLS)` | Exige autenticação mútua TLS por certificado de cliente |
| | `Protocol version` | Liga/desliga versões TLS permitidas (`TLSv1`, `TLSv1.1`, `TLSv1.2`, `TLSv1.3`) |

> [!TIP]
> Para ambientes de produção modernos, mantenha apenas `TLSv1.2` e `TLSv1.3` ativos e habilite **Force SSL** no binding `HTTP:80`.

---

### Aba 2: HTTP Headers

A aba **HTTP Headers** gerencia cabeçalhos enviados nas respostas aos clientes e cabeçalhos encaminhados aos backends.

![Edição de Serviço — aba HTTP Headers com Response Headers e Upstream Request Headers](/assets/snapshots/services/edit-headers.png)

| Seção | Diretivas NGINX | Finalidade & Exemplos |
|---|---|---|
| **Response Headers** | `add_header` / `proxy_hide_header` | Adiciona cabeçalhos de segurança ou oculta banners do servidor nas respostas ao cliente (ex.: `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `X-XSS-Protection` e remoção de `X-Powered-By`) |
| **Upstream Request Headers** | `proxy_set_header` | Adiciona ou sobrescreve cabeçalhos encaminhados aos backends (ex.: headers customizados de tenant, roteamento ou correlação) |

Use `Create` em qualquer uma das seções para incluir um novo par `HEADER NAME` / `HEADER VALUE` e clique em **Save**.

---

### Aba 3: Routes

A aba **Routes** mapeia expressões regulares de URL para um **redirecionamento** ou **Upstream**, vinculando um **Security Sensor** a cada rota.

![Edição de Serviço — aba Routes com ordenação drag-and-drop, regex de caminho, destinos e sensores](/assets/snapshots/services/edit-routes.png)

> [!IMPORTANT]
> A **prioridade das rotas é avaliada de cima para baixo**. Arraste e solte as linhas para posicionar caminhos específicos (como `^/$` ou `^/(nxg/api.*)`) acima de rotas genéricas.

| Coluna | Descrição |
|---|---|
| `PRIORITY` | Ordem de avaliação (`#1`, `#2`, ...) atualizada ao arrastar linhas |
| `NAME` | Nome da rota e badges de operação como `Monitor Only` |
| `DESTINATION` | Regra de redirecionamento (`REDIRECT 301` URL) ou pool upstream de destino |
| `REQUEST PATH` | Expressão regular avaliada contra a URI (ex.: `^/$`, `^/(nxg/api.*)`) |
| `SECURITY SENSOR` | [Sensor](/pt/guide/sensors) vinculado para aplicar GeoIP, RBL e ModSecurity |

#### Dialog de Edição de Rota

Clique em **Create** ou abra o menu de ações de uma rota (**Edit**) para configurar destino, regex de URL, política WAF, métodos HTTP permitidos e content types:

![Dialog de edição de rota com Routing Target, URL Path Matching, Security & WAF Policy e HTTP Methods & Content](/assets/snapshots/services/dialog-edit-route.png)

| Seção | Campo / Controle | Finalidade |
|---|---|---|
| **Routing Target & Identity** | `Name` | Identificador único da rota dentro do Serviço (ex.: `api-req`) |
| | `Type` | Tipo de destino (`UPSTREAM` ou redirecionamento) |
| | `Upstream` | Pool de backend selecionado em [Upstreams](/pt/guide/upstreams-certificates) (ex.: `NXGuard_API`) |
| | `Preserve Client Host` | Encaminha o header `Host` original ao upstream (equivalente ao `ProxyPreserveHost On` do Apache) |
| **URL Path Matching** | `Request Path` | Adiciona ou remove chips de regex avaliados contra a URI (ex.: `^/(nxg/api.*)`, `^/(nxg/socket.io.*)`) |
| **Security & WAF Policy** | `Security Sensor` | Seletor vinculando um [Sensor](/pt/guide/sensors) reutilizável (ex.: `NXGuard_API_Sensor`) |
| | `Monitor Only` | Inspeciona e registra anomalias de segurança sem bloquear requisições |
| **HTTP Methods & Content** | `Allowed HTTP Methods` | Seleciona métodos permitidos (`GET`, `HEAD`, `POST`, `OPTIONS`, `PUT`, `PATCH`, `DELETE`) |
| | `Cache Methods` | Lista opcional de métodos HTTP cacheáveis |
| | `Allowed Content Types` | Restringe MIME types aceitos (`application/json`, `multipart/form-data`, `application/x-www-form-urlencoded`, `text/xml`, `application/xml`, `application/soap+xml`) |

> [!TIP]
> Ao publicar uma nova rota ou endurecer um sensor, ative **Monitor Only** primeiro, analise os eventos em [Observabilidade & Kibana SIEM](/pt/guide/observability-siem) e depois reative o bloqueio.

Clique em **Save** na dialog e em **Save** no formulário do Serviço para persistir o virtual host na próxima aplicação de configuração.
