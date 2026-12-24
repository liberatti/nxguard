---
description: Monte políticas WAF reutilizáveis com bloqueio GeoIP via IPXA, 21 feeds RBL, Feeds Confiáveis, anomaly scoring ModSecurity e Explain with AI.
---

# Sensores & Políticas

Um **Sensor** é um perfil de segurança reutilizável associado às rotas dos Serviços. Ele une os **controles de reputação na borda via IPXA** (bloqueio GeoIP, feeds RBL e feeds confiáveis) com inspeção de Camada 7 via **ModSecurity v3 / OWASP CRS**.

Acesse **Sensors** (`/nxg/sensors`) e clique em um sensor para editá-lo (`/nxg/sensors/edit/:id`). O editor possui duas abas: **General** e **Security Inspection**.

---

## Aba 1: General

A aba **General** define a identidade do sensor e os controles de reputação avaliados em LuaJIT antes do ModSecurity.

![Edição de Sensor — aba General com bloqueio GeoIP, feeds RBL categorizados e perfis de Feeds Confiáveis](/assets/snapshots/sensors/edit-general.png)

### Seções Principais

- **`Name` & `Description`**: identificador claro e descrição operacional (ex.: `Default — Default sensor for web application`).
- **Geo Blocked Countries**: clique no botão `GeoIP` para abrir o seletor de regiões e países bloqueados.
- **RBL Blocking Feed**: clique em `RBL Providers` para ativar feeds de inteligência de ameaças por categoria.
- **Feeds Confiáveis (Trusted Feeds)**: clique em `Feeds Confiáveis` / `Trusted Feeds` para isentar redes internas, CDNs, crawlers ou sondas de monitoramento do bloqueio RBL.

> [!WARNING]
> Mantenha sempre suas faixas RFC 1918, loopback e VPN em **Feeds Confiáveis** ao operar atrás de balanceadores internos ou proxies corporativos para evitar bloquear tráfego legítimo.

### Dialog de Bloqueio GeoIP

Clique em **`GeoIP: N Countries`** para buscar e selecionar países agrupados em **6 regiões expansíveis** (com checkboxes por grupo, botões `View/Edit`, `Select All | Deselect All` e códigos ISO):

![Dialog de bloqueio GeoIP com accordions por continente, busca e seleção de países](/assets/snapshots/sensors/dialog-geoip.png)

| Região | Países |
|---|---|
| `Africa` | 54 |
| `North America` | 3 |
| `South America` | 12 |
| `Asia` | 49 |
| `Europe` | 44 |
| `Oceania` | 14 |

Use a barra de busca superior (`Search country or region...`) para filtrar rapidamente, confira o resumo no rodapé (`N countries selected`) e clique em **Save**.

### Dialog de Bloqueio por Feeds RBL

Clique em **`N RBL Providers`** para habilitar listas de reputação divididas em **7 categorias expansíveis** com busca (`Search threat feed or category...`), checkboxes por categoria e `Select All | Deselect All`:

![Dialog de feeds RBL de bloqueio categorizados](/assets/snapshots/sensors/dialog-rbl.png)

| Categoria | Exemplos de Feeds |
|---|---|
| `Tor Exit Nodes` (4) | `dan_tor_all`, `dan_tor_exit`, `tor_all`, `tor_exit` |
| `Malware C2` (4) | `abuse_ch_c2`, `binarydefense`, `ci_bad_guys`, `feodo_tracker` |
| `Brute Force` (3) | `blocklist_de`, `bruteforceblocker`, `greensnow` |
| `Web Attacks` (3) | Listas de reputação de scanners e exploits web |
| `Compromised Hosts` (2) | Feeds de hosts comprometidos conhecidos |
| `Spam & Bogons` (3) | Fontes de spam e redes bogon/não alocadas |
| `Threat Intel` (2) | `firehol_level1`, `talos_intel` |

### Dialog de Feeds Confiáveis (Trusted Feeds)

Clique em **`N Trusted Feeds`** para isentar redes e serviços confiáveis do bloqueio RBL em **4 categorias expansíveis** com busca (`Search trusted feed or category...`), checkboxes por grupo e `Select All | Deselect All`:

![Dialog de Feeds Confiáveis com redes privadas, CDNs, crawlers e monitoramento](/assets/snapshots/sensors/dialog-trusted.png)

| Categoria | Feeds |
|---|---|
| `Private & Local Networks` (3) | `internal_networks`, `loopback_vpn`, `rfc1918_private` |
| `CDNs & Cloud Proxies` (3) | `akamai_edge`, `aws_cloudfront`, `cloudflare` |
| `Search Engine Crawlers` (4) | `applebot`, `bingbot`, `duckduckgo_bot`, `uptimerobot` |
| `Monitoring & Healthchecks` (1) | `pingdom` |

---

## Aba 2: Security Inspection

A aba **Security Inspection** ajusta o anomaly scoring do ModSecurity v3, as categorias OWASP CRS / SecLang associadas e a ativação individual de cada regra.

![Edição de Sensor — aba Security Inspection com Inspect Level, thresholds, categorias e tabela de regras](/assets/snapshots/sensors/edit-inspection.png)

### Thresholds & Controles Globais

| Controle | Finalidade |
|---|---|
| `Inspect Level` | Define o nível de rigor/paranoia do OWASP CRS (ex.: `3`) |
| `Inbound Score` | Pontuação de anomalia para bloquear requisições maliciosas (ex.: `8`) |
| `Outbound Score` | Pontuação de anomalia para bloquear respostas sensíveis (ex.: `5`) |
| `Inspection Variables` | Painel expansível para inspecionar ou ajustar variáveis do ModSecurity |
| Seletor `Category` | Associa novas [Categorias de Regras](/pt/guide/rule-categories) ao sensor |

### Gerenciando Categorias e Regras Individuais

- As categorias vinculadas aparecem como chips interativos (ex.: `905-COMMON-EXCEPTIONS`, `911-METHOD-ENFORCEMENT`). Clique em um chip para listar suas regras abaixo, ou remova-o para desvincular a categoria do sensor.
- Dentro do painel da categoria (`2 / 2 Rules`), use o filtro (`Filter rules by code, description, tag or severity...`) para localizar regras rapidamente.
- Cada linha exibe:
  - `CODE`: botão clicável que abre **View rule details**.
  - `SEVERITY` & `DESCRIPTION`: severidade, mensagem descritiva e tags CRS.
  - `ACTION`: ação aplicada, como `PASS` ou bloqueio.
  - `ACTIVE`: chave para habilitar ou desabilitar regras individualmente neste sensor sem alterar os arquivos globais da categoria.

### Detalhes da Regra & Explain with AI

Clique no botão **`CODE`** de qualquer regra para abrir **Security Rule Details** e inspecionar os parâmetros interpretados, a declaração ModSecurity `SecRule` ou o JSON bruto — com explicação integrada por IA:

![Dialog Security Rule Details com AI Rule Explanation, informações da regra e prévia do SecRule](/assets/snapshots/sensors/dialog-rule-details-ai.png)

| Seção / Controle | Descrição |
|---|---|
| `Basic` / `Advanced` / `JSON` | Alterna entre metadados simplificados, inspeção estruturada do `SecRule` (`Advanced`) e payload JSON bruto |
| `Explain with AI` | Gera uma **AI Rule Explanation** em linguagem clara detalhando a finalidade da regra, condições de disparo e possíveis falsos positivos |
| Badge de Provedor / Modelo | Exibe o LLM utilizado (ex.: `gemini · gemini-flash-lite-latest`) e o botão `Dismiss explanation` |
| `PARSED RULE INFO` | Resumo estruturado com `ID` (ex.: `911100`), `Phase` (`P1`), `Action` (`BLOCK`), `Severity` (`CRITICAL`) e `Description / Message` |
| Prévia `SecRule` | Declaração ModSecurity `SecRule` formatada com botão `Copy SecRule` em um clique |

> [!NOTE]
> O recurso **Explain with AI** utiliza o provedor LLM (Gemini, Groq ou OpenAI) configurado em [Configurações, Auditoria & Rollback](/pt/guide/settings-audit).

Clique em **Save** ao finalizar para registrar as mudanças em um novo snapshot de configuração.
