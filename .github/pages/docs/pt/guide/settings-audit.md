---
description: Configure parâmetros globais do gateway, PKI/CA, Connect & Setup Elasticsearch/Kibana, snapshots RFC 8785, comparação DeepDiff e rollback em 1 clique.
---

# Configurações, Auditoria & Rollback

O NXGuard centraliza os parâmetros globais em **Settings** (`/nxg/settings`) e registra cada revisão aplicada no histórico imutável **Configuration Audit & History** (`/nxg/settings/audit`).

## Configuração Global

Use **Settings** para gerenciar:

- **Rede & Listeners**: portas base do gateway e padrões de proxy.
- **CA Interna & ACME / DNS**: emissão automática de certificados e cadeia de confiança PKI.
- **Logs & Retenção**: escolha entre DuckDB embutido ou Elasticsearch/Kibana externo com os botões **Connect & Setup**.
- **IPXA Threat Intelligence**: conexão com o serviço de reputação GeoIP e RBL.
- **Provedores de IA**: credenciais Gemini, Groq ou OpenAI para análise assistida de regras SecLang.

![Tela de Configuração Global com ajustes de rede, logs e integrações](/assets/snapshots/settings/global-settings.png)

> [!IMPORTANT]
> No setup do **Elasticsearch / OpenSearch**, o provisionamento acontece exclusivamente ao clicar em **Connect & Setup** — salvar ou aplicar configurações não sobrescreve objetos salvos do Kibana inesperadamente.

---

## Configuration Audit & History

Toda alteração em Serviços, Upstreams, Sensores, Certificados ou Settings gera um snapshot versionado em **Configuration Audit & History** (`/nxg/settings/audit`).

![Tabela de Configuration Audit & History com SCN, hash RFC 8785, entidades, diff, restore e download JSON](/assets/snapshots/settings/audit-history.png)

### Colunas & Ações

| Coluna / Ação | Descrição |
|---|---|
| `Import Configuration` | Importa um snapshot JSON exportado anteriormente |
| `STATUS` | Identifica a revisão `ACTIVE` atual vs. histórico `ARCHIVED` |
| `SCN` | System Change Number sequencial sincronizado entre todos os nós do cluster |
| `CREATED AT` | Data e hora em que o snapshot foi registrado |
| `RFC 8785 HASH` | Hash canônico determinístico com botão de cópia para verificação de integridade |
| `CONFIGURED ENTITIES` | Resumo compacto de serviços, upstreams, sensores e certificados |
| `View Diff` | Comparação visual **DeepDiff** destacando itens adicionados, removidos ou alterados |
| `Restore This Version` | Rollback em um clique para qualquer snapshot arquivado |
| `Download JSON` | Exporta o snapshot completo para backup ou promoção entre ambientes |
| `Limpar Histórico` | Remove snapshots antigos acima de `retain_versions`, preservando a SCN ativa e uma baseline consolidada |

> [!TIP]
> Antes de grandes alterações de roteamento ou regras, baixe o JSON do snapshot `ACTIVE` atual como ponto de restauração offline complementar ao histórico automático.
