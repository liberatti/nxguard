---
layout: home
title: NXGuard — API Gateway Corporativo & WAF
titleTemplate: false
description: WAF open-source self-hosted e firewall de aplicação web com NGINX ModSecurity v3, painel ModSecurity, API Gateway, IPXA GeoIP/RBL e Kibana SIEM.

hero:
  name: NXGuard
  text: API Gateway Corporativo & Web Application Firewall
  tagline: WAF open-source self-hosted, firewall de aplicação web e painel ModSecurity sobre NGINX ModSecurity v3, LuaJIT, OWASP CRS 4.25+, IPXA e DuckDB / Kibana.
  image:
    src: /assets/snapshots/observability/security-insights.png
    alt: NXGuard Security Insights
  actions:
    - theme: brand
      text: Primeiros Passos
      link: /pt/guide/getting-started
    - theme: alt
      text: Ver no GitHub
      link: https://github.com/liberatti/nxguard

features:
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
    title: ModSecurity v3 & OWASP CRS
    details: Integração nativa com ModSecurity v3.0.14 e OWASP CRS 4.25+ contra SQLi, XSS, RCE, SSRF, LFI/RFI e anomalias de protocolo.
    link: /pt/guide/rule-categories
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>'
    title: Núcleo NGINX 1.31 & LuaJIT
    details: Gateway de alta concorrência com módulos OpenResty LuaJIT para pré-validação GeoIP/RBL, rate limiting e proxy HTTP/HTTPS/AJP.
    link: /pt/guide/services
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>'
    title: Inteligência de Ameaças IPXA
    details: Consultas de reputação em tempo real, bloqueio geográfico por país e 21 feeds RBL categorizados com perfis de feeds confiáveis.
    link: https://liberatti.github.io/ipxa/
    linkText: Acessar IPXA
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>'
    title: Cluster Multi-Nó & Sync SCN
    details: Escale horizontalmente com nós main e worker sincronizados por polling leve de SCN e status ao vivo das integrações.
    link: /pt/guide/cluster-overview
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>'
    title: DuckDB & Elasticsearch SIEM
    details: Analytics SQL local sem dependências ou streaming ao Elasticsearch com 3 dashboards Kibana prontos e filtro por server_id.
    link: /pt/guide/observability-siem
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'
    title: Auditoria & Rollback em 1 Clique
    details: Cada alteração gera um snapshot imutável com hash RFC 8785, comparação visual DeepDiff e restauração instantânea.
    link: /pt/guide/settings-audit
---

## Início Rápido

Suba o NXGuard junto com o IPXA em segundos via **Docker Compose**, ou instale os pacotes nativos **RPM para Enterprise Linux** (Rocky, Alma ou RHEL 9/10).

::: code-group

```yaml [docker-compose.yml]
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
    ulimits:
      nofile:
        soft: 65535
        hard: 65535
    tmpfs:
      - /opt/nxguard/temp:rw,noexec,nosuid,size=64m,mode=1777
      - /opt/nxguard/logs:rw,noexec,nosuid,size=128m,mode=1777
    ports:
      - "5000:5000"   # Console de Gestão & API
      - "80:80"       # Gateway HTTP
      - "443:443"     # Gateway HTTPS
    volumes:
      - nxguard_data:/data
    deploy:
      resources:
        limits:
          memory: 2G

  ipxa:
    image: liberatti/ipxa:latest
    restart: unless-stopped
    environment:
      LOGLEVEL: "INFO"
      TZ: "UTC"
    volumes:
      - ipxa_data:/data
    deploy:
      resources:
        limits:
          memory: 512M

volumes:
  nxguard_data:
  ipxa_data:
```

```bash [Subir Stack]
# Iniciar NXGuard + IPXA em segundo plano
docker compose up -d

# Verificar status dos containers
docker compose ps

# Confirmar resposta do Console de Gestão
curl -I http://localhost:5000/nxg
```

```bash [RPM (EL9 / EL10)]
# Baixe nxguard-engine, nxguard-crs e nxguard-admin em:
# https://github.com/liberatti/nxguard/releases
sudo dnf install ./nxguard-engine-*.rpm ./nxguard-crs-*.rpm ./nxguard-admin-*.rpm

# Habilitar e iniciar os serviços do gateway
sudo systemctl enable --now nxguard-admin nxguard
```

:::

> [!WARNING]
> Sempre substitua `JWT_SECRET_KEY` por um segredo aleatório forte antes de expor o NXGuard fora do localhost. Em clusters multi-nó, todos os nós workers e o nó `main` devem compartilhar exatamente o mesmo `JWT_SECRET_KEY`.

## Acesso ao Console

<div class="nxg-access-grid">
<div class="nxg-access-card">
<div class="nxg-card-title">Console de Gestão &amp; Credenciais</div>
<div class="nxg-card-sub">Endpoints padrão e login inicial do administrador</div>
<div class="nxg-kv-list">
<div class="nxg-kv-row">
<span class="nxg-kv-label">URL do Console</span>
<code class="nxg-kv-code">http://localhost:5000/nxg</code>
</div>
<div class="nxg-kv-row">
<span class="nxg-kv-label">Administrador</span>
<code class="nxg-kv-code">admin@nxguard.local</code>
</div>
<div class="nxg-kv-row">
<span class="nxg-kv-label">Senha Inicial</span>
<code class="nxg-kv-code">admin</code>
</div>
<div class="nxg-kv-row">
<span class="nxg-kv-label">Portas do Gateway</span>
<code class="nxg-kv-code">80 (HTTP) / 443 (HTTPS)</code>
</div>
</div>
</div>

<div class="nxg-access-card">
<div class="nxg-card-title">Distribuições &amp; Próximos Passos</div>
<div class="nxg-card-sub">Containers multi-arch e pacotes nativos Enterprise Linux</div>
<div class="nxg-pills">
<span class="nxg-pill">Docker: linux/amd64 &amp; arm64</span>
<span class="nxg-pill">RPM: Rocky / Alma / RHEL 9 &amp; 10</span>
</div>
<div class="nxg-next-steps">

Ordem recomendada de configuração:

1. Verifique nós e integrações em [System Overview](/pt/guide/cluster-overview)
2. Cadastre backends em [Upstreams & Certificados](/pt/guide/upstreams-certificates)
3. Monte uma política WAF em [Sensores & Políticas](/pt/guide/sensors)
4. Exponha seu virtual host em [Serviços & Roteamento](/pt/guide/services)

Baixe os pacotes em [GitHub Releases](https://github.com/liberatti/nxguard/releases).

</div>
</div>
</div>

> [!TIP]
> Altere a senha padrão `admin` logo após o primeiro acesso e configure a retenção no DuckDB embutido ou o streaming em [Elasticsearch &amp; Kibana SIEM](/pt/guide/observability-siem) para telemetria contínua.

## ⚖️ Limitação de Responsabilidade

**Isenção de Garantia**: Este software é fornecido "COMO ESTÁ" (*AS IS*), sem qualquer garantia expressa ou implícita. Os autores e contribuidores não se responsabilizam por quaisquer reclamações, danos ou outras responsabilidades decorrentes do uso ou de quaisquer negociações relacionadas ao software.

**Uso por Sua Conta e Risco**: Você é o único responsável por quaisquer decisões tomadas ou ações executadas com base nos dados fornecidos pelo NXGuard.

## 📄 Licença

Licenciado sob a **Apache License 2.0**. Consulte o arquivo [LICENSE](https://github.com/liberatti/nxguard/blob/main/LICENSE) para todos os detalhes.
