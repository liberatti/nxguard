---
description: Reproduza relatórios GoTestWAF, simulações de carga Locust (449 req/s, +12.0 ms p50), isolamento de CPU e validação das rotas HTTP/AJP/FastCGI.
---

# Benchmarks & Validação

O NXGuard é validado continuamente contra payloads multi-vetor de ataque, baterias de falsos positivos, rotas de conformidade de protocolo (`HTTP`, `AJP/1.3` e `FASTCGI`) e simulações de carga com alta concorrência.

---

## Relatório de Avaliação GoTestWAF

Valide a taxa de detecção e o comportamento de falsos positivos do WAF contra uma instância ativa do gateway usando **GoTestWAF**:

![Relatório de Avaliação GoTestWAF](/assets/benchmarks.png)

| Métrica | Resultado |
|---|---|
| **Configuração** | ModSecurity Paranoia Level `3` · score de entrada `5` · score de saída `5` |
| **Pontuação geral** | `71.5%` (`C-`) |
| **Segurança de API** | `92.9%` (`A-`) |
| **Segurança de Aplicações** | `50.0%` (`F`): `67.5%` dos ataques bloqueados, `32.6%` das requisições legítimas aprovadas |
| **Requisições** | `816` enviadas: `554` bloqueadas, `262` aprovadas, `0` não resolvidas ou com falha |

Executado em `2026-12-24` contra `http://localhost/test-perf/` com `--blockStatusCodes=403 --nonBlockedAsPassed`. As demais linhas da imagem são resultados de referência publicados pelo GoTestWAF.

### Reproduza Localmente

```bash
docker run --rm \
  --shm-size=2g \
  --add-host localhost:host-gateway \
  -v "${PWD}:/app/reports" \
  wallarm/gotestwaf \
  --addDebugHeader \
  --url=http://localhost/test-perf/ \
  --blockStatusCodes=403 \
  --reportFormat=html \
  --noEmailReport \
  --nonBlockedAsPassed
```

Para rodar apenas a suíte de falsos positivos, adicione `--testSet=false-pos`.

### Perfil de Inspeção de Referência

A avaliação acima utiliza o seguinte perfil base de scoring do sensor:

```yaml
inspection:
  score:
    inbound: 5
    outbound: 5
  level: 3
```

---

## Simulação de Ataque sob Carga com Locust

Simule tráfego misto sustentado (requisições legítimas junto com payloads de ataque OWASP CRS / GoTestWAF) comparando o NGINX `test-perf` direto (`http://localhost:8081/test-perf,http://localhost:8082/test-perf`) e o NXGuard (`http://localhost/test-perf`) usando `tests/locust_attack.py`.

![Benchmark de Simulação de Ataque com Locust](/assets/locust_attack_benchmark.svg)

| Métrica | Resultado |
|---|---|
| **Vazão** | `449 req/s` (`100` usuários simultâneos) |
| **Dimensionamento do Gateway** | `6` workers · `4096M` de memória |
| **Tráfego de Ataque Bloqueado** | `94.9%` (`7,617` requisições) vs `0.0%` (`0`) direto |
| **Overhead de Latência Mediana** | `+12.0 ms p50` |

### Executar a Simulação

```bash
# Instalar Locust
pip install locust

# Simulação de carga e latência (100 usuários simultâneos, ramp-up 40/s, 10 minutos)
nice -n 10 taskset -c 4-5 locust -f tests/locust_attack.py \
  --processes 2 \
  --headless \
  -u 100 -r 40 -t 10m \
  --reset-stats --only-summary
```

> [!TIP]
> **Isolamento de CPU & Metodologia de Latência:** Ao rodar Locust e Docker no mesmo host Linux, o `docker-compose.yml` fixa o container `main` em `cpuset: "0-3"` (alinhado a `NGINX_WORKER_PROCESSES=4`) e monta `/opt/nxguard/temp` e `/opt/nxguard/logs` em `tmpfs`, enquanto o ModSecurity usa `SecAuditLogType Concurrent` para evitar contenção de lock sob alta taxa de bloqueio. Combinar `taskset -c 4-5` + `nice -n 10` evita disputa com os workers NGINX/ModSecurity, `--processes 2` evita saturar um único loop `gevent` e `--only-summary` elimina overhead de terminal. Ajuste os intervalos de CPU conforme o `nproc` da sua máquina.

### Variáveis de Configuração do Locust

Ao encerrar, o Locust exibe um comparativo lado a lado entre NGINX direto e NXGuard (`Min`, `Avg`, `p50`, `p95`, `p99`, `Max`, ataques bloqueados e taxa de aprovação legítima).

| Variável | Padrão | Descrição |
|---|---|---|
| `NXG_DIRECT_URL` | `http://localhost:8081/test-perf,http://localhost:8082/test-perf` | URL(s) do backend NGINX direto, separadas por vírgula para múltiplas réplicas |
| `NXG_GATEWAY_URL` | `http://localhost/test-perf` | URL via proxy NXGuard (`NXG_ATTACK_URL` aceito como alias legado) |
| `NXG_ATTACK_RATIO` | `0.30` | Proporção de requisições com payloads de ataque (`0.0`–`1.0`) |
| `NXG_BLOCK_CODES` | `403` | Códigos HTTP separados por vírgula considerados bloqueados |
| `NXG_WAIT_MIN` | `0.10` | Tempo mínimo de espera entre requisições (segundos) |
| `NXG_WAIT_MAX` | `0.30` | Tempo máximo de espera entre requisições (segundos) |
| `NXG_IP_POOL_SIZE` | `200` | Quantidade de IPs simulados via `X-Forwarded-For` (`0` desabilita) |
| `NXG_GOTESTWAF_DIR` | *(vazio)* | Diretório opcional com casos `.yml`/`.yaml` do GoTestWAF para incluir |
| `NXG_UPDATE_DOCS` | `1` | Atualiza automaticamente os artefatos de benchmark na documentação ao sair (`0` desabilita) |
| `NXG_BENCH_WORKERS` | *(de `docker-compose.yml`)* | Sobrescreve o número de workers NGINX registrado na documentação |
| `NXG_BENCH_MEMORY` | *(de `docker-compose.yml`)* | Sobrescreve o limite de memória registrado na documentação |

---

## Validação de Protocolos & Rotas (`test-*`)

O `docker-compose.yml` local inclui três backends de teste vinculados ao serviço `local-dev` para validar o proxy HTTP, AJP e FastCGI ponta a ponta:

| Rota | Protocolo | Backend Direto | Via Gateway NXGuard |
|---|---|---|---|
| `test-perf` | `HTTP` | `http://localhost:8081/test-perf`, `http://localhost:8082/test-perf` (`2`x `nginx:alpine`) | `http://localhost/test-perf` |
| `test-ajp` | `AJP/1.3` | `http://localhost:8089/test-ajp/` (HTTP) / `ajp://localhost:8009` (Tomcat 9) | `http://localhost/test-ajp/` |
| `test-fastcgi` | `FASTCGI` | `fastcgi://localhost:9000` (PHP-FPM 8.3) | `http://localhost/test-fastcgi/` |

::: code-group

```bash [HTTP (test-perf)]
curl -i http://localhost/test-perf
```

```bash [AJP (test-ajp)]
# Retorna JSON de diagnóstico + Set-Cookie: JSESSIONID
curl -i http://localhost/test-ajp/
curl -i -X POST http://localhost/test-ajp/ -d "hello=ajp"
curl -i -X PATCH http://localhost/test-ajp/
```

```bash [FastCGI (test-fastcgi)]
# Retorna JSON de diagnóstico + Set-Cookie: PHPSESSID
curl -i http://localhost/test-fastcgi/
curl -i -X POST http://localhost/test-fastcgi/ -H "Content-Type: application/json" -d '{"hello":"fastcgi"}'
curl -i -X PATCH http://localhost/test-fastcgi/ -H "Content-Type: application/json" -d '{"hello":"patch"}'
```

:::
