---
description: Explore Security Insights, Threat Detection Log & Details (AI Analysis, Raw JSON), 3 dashboards Kibana, filtro por server_id e esquema completo do log.
---

# Observabilidade & Kibana SIEM

O NXGuard suporta dois backends de telemetria selecionáveis em **Settings > Logs & Retention**:

- **DuckDB (Embutido)**: zero dependências externas; ideal para implantações single-node e agregações SQL locais rápidas.
- **Elasticsearch & Kibana**: streaming em tempo real de múltiplos nós (`main` e `worker`) com dashboards prontos e uso imediato no Discover.

## Security Insights

A visão **Security Insights** (`/nxg/security-insights`) exibe vazão de requisições, ameaças bloqueadas, taxa de acerto do cache IPXA, latência não-upstream, categorias de inspeção e ações do WAF. Use o seletor de período junto aos filtros `sensor`, `route` e `service` para refinar as métricas.

![Tela Security Insights com métricas de tráfego, latência e inspeção em tempo real](/assets/snapshots/observability/security-insights.png)

## Threat Detection Log

A tela **Threat Detection Log** (`/nxg/threat-detection`) fornece um stream pesquisável de transações para triagem de incidentes. Filtre por serviço, status HTTP, IP de origem, país, pontuação de anomalia e regras ModSecurity acionadas, com botões de refresh e exportação JSON alinhados ao título.

![Tela Threat Detection Log com filtros avançados e exportação JSON](/assets/snapshots/observability/threat-detection.png)

### Dialog Threat Detection Details

Clique em qualquer linha da tabela para abrir **Threat Detection Details**. O cabeçalho exibe o `ID` da transação e badges rápidos (método, status HTTP, ação e camada de bloqueio, como `GET`, `403`, `blocked`, `waf`), com quatro abas: **`Overview`**, **`AI Analysis`**, **`HTTP & Payload`** e **`Raw JSON`**.

#### Aba Overview

Resume metadados da requisição, contexto de roteamento, nó do gateway, pontuação de anomalia, motivo de bloqueio e regras ModSecurity acionadas:

![Threat Detection Details — aba Overview com metadados, server ID, motivo de bloqueio e regras WAF](/assets/snapshots/observability/dialog-threat-overview.png)

| Campo | Descrição |
|---|---|
| `REQUEST` | Método HTTP e URI completa (ex.: `GET /test-perf?file=..%2F..%2Fetc%2Fpasswd`) |
| `CLIENT IP` / `DESTINATION` | Endereço:porta de origem do cliente e listener de destino no gateway |
| `HTTP / DURATION` | Versão HTTP negociada e duração total da transação |
| `SERVER ID` | Identificador do nó (`main` ou `worker`) que processou a requisição |
| `ROUTE / SERVICE` / `TIMESTAMP` | Serviço/rota correspondente e data/hora do evento |
| `ANOMALY SCORE` / `BLOCK REASON` | Pontuação de anomalia calculada e motivo pelo qual o tráfego foi bloqueado |
| `Matched WAF Rules` | Lista de regras ModSecurity acionadas (ou aviso caso bloqueado por NGINX/mTLS/IPXA) |

#### Aba AI Analysis

Oferece triagem assistida por IA em um clique diretamente sobre a transação usando o provedor LLM configurado (badge exibindo provedor e modelo, ex.: `gemini · gemini-flash-lite-latest`):

![Threat Detection Details — aba AI Analysis com Explain Log, sugestões de regras e Log Explanation](/assets/snapshots/observability/dialog-threat-ai.png)

- **`Explain Log`**: gera uma **Log Explanation** em linguagem clara detalhando o que a requisição tentou fazer e por que foi bloqueada.
- **`Suggest Block Rule`**: sugere uma `SecRule` customizada com log e audit para bloquear padrões semelhantes.
- **`Suggest Allow Rule`** (com badge `Recommended` quando aplicável): gera uma exceção específica para mitigar falsos positivos com segurança.

#### Aba Raw JSON

Exibe o payload JSON completo e formatado da transação (`_id`, `action`, `blocked_by`, `destination`, `geoip`, `http`, `ipxa`, `logtime`, `mtls`, `rate_limit`, `reputation`, `route_name`, `score`, `sensor`, `server_id`, `service`, `source`, `unique_id`, `upstream`, `user_agent`) com o botão **`Copy JSON`** para chamados ou correlação no SIEM:

![Threat Detection Details — aba Raw JSON com payload completo da transação e botão Copy JSON](/assets/snapshots/observability/dialog-threat-raw-json.png)

---

## Setup em 1 Clique no Elasticsearch & Kibana

1. Acesse **Settings** (`/nxg/settings`) e selecione **Elasticsearch / OpenSearch**.
2. Em **Elasticsearch Cluster Connection**, informe `Elasticsearch URL`, usuário e senha e clique em **Connect & Setup**:
   - Testa a conexão e autenticação (`/_cluster/health`).
   - Cria/atualiza o index template composable (`nxguard_trn_template`) e o índice diário (`nxguard_trn-YYYY.MM.DD`).
   - Cria automaticamente o Data View `nxguard_trn*` para uso no **Discover** caso `Dashboards URL` esteja preenchida.
3. Em **Dashboards & Analytics (Kibana / OpenSearch)**, informe `Dashboards URL` e credenciais e clique em **Connect & Setup** para importar os 3 arquivos `.ndjson` de `engine/elasticsearch/dashboards/`.

> [!NOTE]
> Os botões **Connect & Setup** permanecem sempre habilitados para que você possa retestar a conexão ou reimportar dashboards atualizados após upgrades.

## Dashboards Incluídos no Kibana

| Arquivo | Nome do Dashboard | Painéis | Destaques |
|---|---|---|---|
| `security_insights.ndjson` | **NxGuard - Security Insights** | 20 | KPIs de tráfego, latência não-upstream, cache IPXA, **Top Triggered Rules** com `audit.messages.message.keyword` e balanceamento por `server_id` |
| `threat_detection_log.ndjson` | **NxGuard - Threat Detection Log** | 9 | Busca detalhada (`nxguard_threat_detection_search`), gráficos de `server_id` e filtros por severidade/ação |
| `web_traffic_analytics.ndjson` | **NxGuard - Web Traffic Analytics** | 17 | Analytics estilo AWStats: visitantes únicos, banda, status HTTP, URLs mais acessadas, referrers, browsers, GeoIP e balanceamento por `server_id` |

## Filtro Cruzado Multi-Nó (`server_id`)

Cada nó do gateway marca os logs correlacionados com seu próprio `server_id` (`keyword`). Clicar em um nó no gráfico de `server_id` filtra todas as demais views do dashboard, facilitando auditar balanceamento de carga ou isolar anomalias por instância.

---

## Esquema Completo do Transaction Log

Lista completa dos campos indexados em `nxguard_trn-*` (e exibidos na aba **Raw JSON**), espelhando `engine/elasticsearch/index_mappings.json`:

### 1. Identificação, Nó & Veredito

| Campo | Tipo | Descrição |
|---|---|---|
| `logtime` | `date` | Timestamp correlacionado da transação (ISO-8601 / epoch millis) |
| `unique_id` | `keyword` | ID único que correlaciona logs de acesso e auditoria WAF |
| `server_id` | `keyword` | Identificador do nó gateway (`main` / `worker`) para balanceamento e filtro cruzado |
| `action` | `keyword` | Veredito final da transação (`allowed`, `blocked`, etc.; possui `.keyword`) |
| `blocked_by` | `keyword` | Camada responsável pelo bloqueio (`waf`, `geoip`, `rbl`, `rate_limit`, `mtls`, etc.) |
| `score` | `integer` | Pontuação global de anomalia calculada |
| `limit_req_status` | `keyword` | Status da avaliação de rate limit do NGINX |
| `geoip_status` | `keyword` | Status da verificação GeoIP |
| `rbl_status` | `keyword` | Status da verificação de reputação RBL |
| `ipxa` | `keyword` | Resultado/status da consulta ao IPXA |

### 2. Roteamento, Serviço, Sensor & Upstream

| Campo | Tipo | Descrição |
|---|---|---|
| `route_name` | `keyword` | Nome da rota correspondente (possui `.keyword`) |
| `route._id` / `route.name` | `keyword` | Identificador e nome da rota (`.name` possui `.keyword`) |
| `service._id` / `service.name` | `keyword` | Identificador e nome do Serviço/virtual host (`.name` possui `.keyword`) |
| `sensor._id` / `sensor.name` | `keyword` | Identificador e nome do Sensor de segurança (`.name` possui `.keyword`) |
| `sensor.action` / `sensor.blocked_by` | `keyword` | Decisão e origem do bloqueio no nível do sensor |
| `upstream._id` / `upstream.name` | `keyword` | Identificador e nome do pool Upstream (`.name` possui `.keyword`) |
| `upstream.target` / `upstream.status` | `keyword` | Endpoint backend selecionado (`host:port`) e status do upstream |

### 3. Rede, Cliente & User-Agent

| Campo | Tipo | Descrição |
|---|---|---|
| `source.ip` | `ip` | Endereço IP de origem do cliente |
| `source.port` | `integer` | Porta efêmera de origem do cliente |
| `source.geo.ip` | `ip` | IP utilizado na resolução GeoIP |
| `source.geo.country` | `keyword` | País resolvido via GeoIP (possui `.keyword`) |
| `destination.ip` | `ip` | Endereço IP de destino no gateway |
| `destination.port` | `integer` | Porta de escuta do gateway (`80`, `443`, etc.) |
| `destination.host` | `keyword` | Header HTTP `Host` requisitado (possui `.keyword`) |
| `user_agent.family` | `keyword` | Família do navegador/cliente identificada (possui `.keyword`) |
| `user_agent.major` / `user_agent.minor` | `integer` | Versões principal e secundária do cliente |

### 4. Camadas de Borda (Rate Limit, GeoIP, Reputação & mTLS)

| Campo | Tipo | Descrição |
|---|---|---|
| `rate_limit.action` / `rate_limit.zone` | `keyword` | Ação de rate limiting aplicada e zona NGINX correspondente |
| `geoip.action` / `geoip.country_code` | `keyword` | Ação aplicada pelo GeoIP e código ISO do país |
| `reputation.action` | `keyword` | Ação de reputação RBL retornada pelo IPXA |
| `reputation.trusted` | `boolean` | `true` quando o IP corresponde a um perfil de **Feeds Confiáveis** |
| `reputation.reasons` | `keyword` | Nomes das listas RBL/ameaças acionadas (possui `.keyword`) |
| `reputation.score` | `integer` | Pontuação de risco do IPXA |
| `mtls.enabled` / `mtls.verified` | `boolean` | Indica se mTLS de cliente está ativo e se a verificação passou |
| `mtls.fingerprint` | `keyword` | Fingerprint do certificado do cliente |
| `mtls.subject_dn` / `mtls.issuer_dn` | `keyword` | Subject DN e Issuer DN do certificado do cliente |

### 5. Transação HTTP (`http.*`)

| Campo | Tipo | Descrição |
|---|---|---|
| `http.version` | `keyword` | Versão do protocolo HTTP (`1.1`, `2.0`, etc.) |
| `http.duration` | `float` | Duração total do processamento da requisição (segundos) |
| `http.uht` / `http.urt` | `float` | Tempo de header (`uht`) e tempo de resposta (`urt`) do upstream |
| `http.referer` | `keyword` | Cabeçalho HTTP `Referer` (possui `.keyword`) |
| `http.request_line` | `text` | Linha completa da requisição HTTP |
| `http.request.method` | `keyword` | Método HTTP (`GET`, `POST`, etc.; possui `.keyword`) |
| `http.request.uri` | `keyword` | URI da requisição incluindo query string (possui `.keyword`) |
| `http.request.bytes` | `long` | Tamanho da requisição recebida em bytes |
| `http.request.body` | `text` | Payload do corpo da requisição (quando auditado) |
| `http.request.headers` | `nested` | Pares de headers da requisição (`name`: `keyword`, `value`: `keyword`) |
| `http.request.files` | `nested` | Metadados de uploads (`name`: `keyword`, `size`: `long`, `filename`: `keyword`) |
| `http.response.status_code` | `integer` | Código de status HTTP retornado (`200`, `403`, `502`, etc.) |
| `http.response.bytes` | `long` | Tamanho da resposta enviada em bytes |
| `http.response.body` | `text` | Payload do corpo da resposta (quando auditado) |
| `http.response.headers` | `nested` | Pares de headers da resposta (`name`: `keyword`, `value`: `keyword`) |

### 6. Auditoria WAF ModSecurity (`audit.*`)

| Campo | Tipo | Descrição |
|---|---|---|
| `audit.engine` / `audit.connector` / `audit.mode` | `keyword` | Versão do motor ModSecurity, conector e modo de operação |
| `audit.components` / `audit.rulesets` | `keyword` | Componentes carregados e identificadores dos rulesets |
| `audit.is_interrupted` | `boolean` | `true` quando o ModSecurity interrompeu a transação |
| `audit.handler` / `audit.server` | `keyword` | Handler e banner do servidor registrados pelo ModSecurity |
| `audit.matched_rules` | `keyword` | Lista de IDs de regras acionadas |
| `audit.error_messages` | `text` | Linhas brutas de erro do ModSecurity |
| `audit.files` | `nested` | Arquivos auditados no upload (`name`: `keyword`, `size`: `long`, `filename`: `keyword`) |
| `audit.stopwatch` | `object` | Tempos por fase (`p1`, `p2`, `p3`, `p4`, `p5`, `sr`, `sw`, `l`, `gc` — todos `long`) |
| `audit.messages.rule_code` / `audit.messages.ruleId` | `keyword` | Código / ID da regra acionada |
| `audit.messages.message` | `text` | Mensagem legível da regra (possui `.keyword`, `ignore_above: 512`) |
| `audit.messages.text` | `text` | Texto completo formatado da entrada da regra |
| `audit.messages.severity` | `keyword` | Severidade da regra (`CRITICAL`, `WARNING`, `NOTICE`, etc.) |
| `audit.messages.data` / `audit.messages.match` | `text` | Trecho correspondente (`logdata`) e expressão que casou |
| `audit.messages.reference` | `text` | Referência externa da regra |
| `audit.messages.file` / `audit.messages.lineNumber` | `keyword` | Arquivo `.conf` de origem e número da linha |
| `audit.messages.tags` | `keyword` | Tags do CRS e tags customizadas |
| `audit.messages.ver` / `rev` / `maturity` / `accuracy` | `keyword` | Metadados de versão, revisão, maturidade e precisão da regra |
