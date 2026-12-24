---
description: Monitore clusters multi-nó main e worker, sincronização leve por SCN (/nxg/api/config/scn), recursos do gateway e saúde das integrações.
---

# System Overview & Cluster

A tela **System Overview** (`/nxg/system-overview`) oferece um painel operacional único para monitorar o cluster do gateway, a sincronização de configuração (**SCN**), a saúde das integrações e os totais de recursos.

![System Overview exibindo nós do cluster, status de sincronização SCN, recursos e integrações](/assets/snapshots/overview/system-overview.png)

## Nós do Cluster & Sincronização SCN

O NXGuard suporta arquitetura horizontal **main + worker**:

- O nó **main** hospeda o console de gestão, o banco DuckDB do control plane e o repositório autoritativo de configuração.
- Cada nó **worker** expõe o gateway HTTP/HTTPS de alta vazão e participa da sincronização do cluster.
- Tanto os nós `main` quanto `worker` aparecem em **Cluster Nodes** e **Active Nodes** com seu status ao vivo e o **SCN** (System Change Number) aplicado.

> [!NOTE]
> Os nós workers realizam polling leve em `/nxg/api/config/scn` e baixam o bundle completo de configuração **somente quando o SCN muda**, evitando tráfego e reloads desnecessários no control plane.

## Recursos do Gateway

O painel resume a saúde e disponibilidade das entidades configuradas:

| Recurso | Razão Exibida | Significado |
|---|---|---|
| **Services** | `ativos / total` | Virtual hosts habilitados sobre o total cadastrado |
| **Upstreams** | `healthy / unhealthy` | Pools de backend aprovados nos healthchecks vs. degradados |
| **Certificates** | `válidos / expirados` | Certificados TLS válidos vs. expirados que exigem renovação |

## Saúde das Integrações

Antes de direcionar tráfego de produção, confirme os indicadores das integrações externas:

- **Elasticsearch**: conectividade com o cluster e disponibilidade do index template.
- **Kibana / OpenSearch Dashboards**: disponibilidade do serviço de dashboards para análise SIEM.
- **IPXA**: conectividade ao vivo com a API de reputação GeoIP e RBL.
- **Provedor de IA**: integração LLM configurada (Gemini, Groq ou OpenAI) para revisão de regras SecLang.

> [!TIP]
> Se um worker exibir um SCN atrasado após uma alteração, acesse [Configurações, Auditoria & Rollback](/pt/guide/settings-audit) para confirmar se o snapshot mais recente foi aplicado.
