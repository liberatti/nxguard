---
description: Gerencie pools de backend (upstreams), healthchecks ativos, sessões sticky, CA Interna, ACME/Let's Encrypt e certificados mTLS no NXGuard.
---

# Upstreams & Certificados

Os Serviços encaminham tráfego para **Upstreams** (pools de servidores backend) e terminam conexões criptografadas com **Certificados** gerenciados centralmente pela PKI do NXGuard.

## Upstreams & Health Checks

Acesse **Upstreams** (`/nxg/upstreams`) para configurar targets de backend, protocolos (`HTTP`, `HTTPS`, `AJP`), balanceamento, sessões sticky e verificações ativas de saúde.

![Lista de upstreams com filtros de Health, Protocol e In Use além dos chips de targets](/assets/snapshots/upstreams/list.png)

### Filtros & Colunas

- **Filtros**: isole rapidamente pools degradados usando **Health** (`Healthy` / `Unhealthy`), **Protocol**, **In Use** (em uso por ao menos uma rota) e busca textual.
- **Sticky Sessions**: pools com afinidade de sessão exibem o badge `Sticky` ao lado do nome.
- **Targets**: lista os endpoints `host:port` que compõem o pool.
- **In Use**: mostra quantas rotas apontam para o upstream, evitando exclusões acidentais.

> [!TIP]
> Durante incidentes, filtre por **Health = Unhealthy** para localizar imediatamente os pools com falha de healthcheck sem precisar rolar por serviços saudáveis.

---

## Certificados & PKI

Acesse **Certificates** (`/nxg/certificates`) para gerenciar certificados autoassinados da CA Interna, certificados automáticos ACME / Let's Encrypt e pares PEM enviados manualmente.

![Lista de certificados com filtros de Status e In Use, provedor, subjects e renovação](/assets/snapshots/certificates/list.png)

| Coluna | Descrição |
|---|---|
| `STATUS` | Indicador visual de validade; clique no ícone para abrir **Certificate Details** |
| `NAME` | Identificador amigável do certificado (ex.: `nxguard.local`) |
| `PROVIDER` | Origem da emissão (`SELF` / CA Interna, `ACME` ou PEM customizado) |
| `SUBJECTS` | Common Name e SANs cobertos pelo certificado |
| `IN USE` | Quantidade de serviços usando o certificado (ex.: `1 service`) |
| `PENDING RENEWAL` | Destaca certificados aguardando renovação |

> [!NOTE]
> Combine os filtros **Status** e **In Use** para localizar certificados próximos do vencimento que estejam vinculados a serviços em produção.
