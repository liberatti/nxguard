# Elasticsearch & Kibana Seed Assets

Este diretório contém o serviço de provisionamento e os arquivos JSON/NDJSON de inicialização (seeds) para o **Elasticsearch** e **Kibana** utilizados pelo NXGuard para armazenamento, correlação multi-nó (`server_id`) e visualização de transações HTTP/WAF.

---

## 📁 Estrutura de Arquivos

```text
engine/elasticsearch/
├── elasticsearch_setup.py            # Provisionamento via API (Connect & Setup, template, índice, Data View e importação)
├── index_template.json               # Template composable do índice (_index_template/nxguard_trn_template)
├── index_settings.json               # Definição isolada de settings (shards, replicas, refresh)
├── index_mappings.json               # Definição isolada de mappings dos campos (inclui server_id e audit.messages.message.keyword)
└── dashboards/
    ├── index_pattern.json            # Data View / Index Pattern base (nxguard_trn*)
    ├── security_insights.ndjson      # 1. NxGuard - Security Insights
    ├── threat_detection_log.ndjson   # 2. NxGuard - Threat Detection Log
    └── web_traffic_analytics.ndjson  # 3. NxGuard - Web Traffic Analytics (estilo AWStats)
```

---

## ⚡ Setup via Interface do NXGuard (Recomendado)

1. Acesse **Settings > Logs & Retention** (`/nxg/settings`) e selecione **Elasticsearch / OpenSearch**.
2. Em **Elasticsearch Cluster Connection**, preencha `Elasticsearch URL`, usuário e senha e clique em **Connect & Setup**:
   - Testa a conexão e autenticação (`/_cluster/health`).
   - Cria/atualiza o index template (`nxguard_trn_template`), o índice diário (`nxguard_trn-YYYY.MM.DD`) e o usuário do dashboard.
   - Se `Dashboards URL` estiver preenchida, cria também o Data View (`nxguard_trn*`) para uso imediato no **Discover**.
3. Em **Dashboards & Analytics (Kibana / OpenSearch)**, preencha `Dashboards URL` e credenciais e clique em **Connect & Setup**:
   - Testa a conexão (`/api/status`), garante o Data View e importa os 3 arquivos `.ndjson` da pasta `dashboards/`.
4. Clique em **Save** e **Apply** para ativar o envio dos logs correlacionados pelo cluster (cada nó envia com seu respectivo `server_id`).

---

## 📊 Dashboards Provisionados no Kibana

Cada arquivo `.ndjson` em `dashboards/` é autossuficiente e referencia o Data View `nxguard_trn*`:

### 1. `security_insights.ndjson` — **NxGuard - Security Insights** (20 painéis)
Visão executiva de segurança, performance e balanceamento entre nós:
- **KPIs de Tráfego & Defesa**: total de requisições, ameaças bloqueadas, taxa de bloqueio, latência média e acertos de cache IPXA.
- **Balanceamento por Nó (`server_id`)**: gráfico de distribuição e tabela por `server_id` com **cross-filtering** — ao clicar em um nó, todos os demais painéis são filtrados para aquele nó.
- **Top Triggered Rules**: ranking das regras ModSecurity acionadas exibindo tanto o `rule_id` quanto a mensagem legível (`audit.messages.message.keyword`).
- **Camadas & GeoIP**: ações por camada (NGINX, IPXA, ModSecurity), países de origem, status HTTP e serviços/rotas mais visados.

### 2. `threat_detection_log.ndjson` — **NxGuard - Threat Detection Log** (9 painéis)
Investigação detalhada de incidentes e auditoria de transações WAF:
- **Distribuição por Nó (`server_id`)**: filtro interativo por nó emissor do log.
- **Tabela `nxguard_threat_detection_search`**: stream pesquisável com timestamp, `server_id`, IP de origem, país, serviço, rota, status HTTP, ação do WAF e regras acionadas.
- **Filtros por Severidade, Ação e Categoria**: ideal para triagem de falsos positivos e geração de exceções SecLang.

### 3. `web_traffic_analytics.ndjson` — **NxGuard - Web Traffic Analytics** (17 painéis)
Painel de analytics HTTP completo no estilo **AWStats**:
- **Visitantes & Tráfego**: visitantes únicos, requisições por hora/dia, banda consumida e códigos de resposta HTTP.
- **Conteúdo & Clientes**: URLs mais acessadas, referrers, user-agents/navegadores e distribuição geográfica.
- **Balanceamento por Nó (`server_id`)**: distribuição de carga entre os nós `main` e `worker` com filtro cruzado.

---

## 🧩 Campos Principais no Mapping (`index_mappings.json`)

| Campo | Tipo | Uso |
|---|---|---|
| `server_id` | `keyword` | Identificador único do nó NXGuard (`main` ou `worker`) para balanceamento e filtro cruzado |
| `@timestamp` | `date` | Timestamp da transação correlacionada (usado pelo Data View `nxguard_trn*`) |
| `audit.messages.rule_id` | `keyword` | ID da regra ModSecurity / CRS acionada |
| `audit.messages.message.keyword` | `keyword` | Mensagem descritiva da regra para agregação em *Top Triggered Rules* |
| `waf.action` / `waf.score` | `keyword` / `integer` | Ação aplicada e pontuação de anomalia |
| `http.status` / `http.method` / `http.uri` | `integer` / `keyword` | Metadados da requisição e resposta HTTP |
| `client.ip` / `geo.country_iso_code` | `ip` / `keyword` | Endereço de origem e país resolvido via GeoIP |

---

## 🛠️ Notas Operacionais & Troubleshooting

- **Multi-nó (`main` + `worker`)**: cada nó do gateway envia suas transações correlacionadas diretamente ao Elasticsearch usando seu próprio `server_id`, permitindo auditar o balanceamento de carga e isolar incidentes por instância.
- **Discover imediato**: o `Connect & Setup` cria o Data View `nxguard_trn*` automaticamente caso `Dashboards URL` esteja configurada, permitindo explorar documentos no **Discover** sem configuração manual.
- **Inicialização do Elasticsearch**: em clusters recém-subidos, aguarde o índice `.security-7` ficar disponível antes de rodar o `Connect & Setup` caso veja `503` temporário nos logs de inicialização.

---

## 🚀 Aplicação Manual via API / cURL

### 1. Elasticsearch (porta `9200`)

#### A) Criar o Index Template Composable:
```bash
curl -X PUT "http://localhost:9200/_index_template/nxguard_trn_template" \
  -H "Content-Type: application/json" \
  -d @index_template.json
```

#### B) Criar um Índice Inicial Diretamente:
```bash
curl -X PUT "http://localhost:9200/nxguard_trn-$(date +%Y.%m.%d)" \
  -H "Content-Type: application/json" \
  -d '{
    "settings": '"$(cat index_settings.json)"',
    "mappings": '"$(cat index_mappings.json)"'
  }'
```

### 2. Kibana (porta `5601`)

#### Opção A: Importação via UI do Kibana
1. Acesse o Kibana em `http://localhost:5601`.
2. Vá em **Stack Management > Saved Objects > Import**.
3. Importe os arquivos desejados em `dashboards/` (`security_insights.ndjson`, `threat_detection_log.ndjson`, `web_traffic_analytics.ndjson`).
4. Marque *Automatically overwrite existing objects* e confirme.

#### Opção B: Importação via API cURL
```bash
for f in dashboards/*.ndjson; do
  curl -X POST "http://localhost:5601/api/saved_objects/_import?overwrite=true" \
    -H "kbn-xsrf: true" \
    --form file=@"$f"
done
```
