---
description: Organize fases do OWASP CRS 4.25+ (P1–P6), crie regras SecLang customizadas (11000–11999), importe pacotes ZIP e ajuste detecções com IA.
---

# Categorias de Regras & IA

O módulo **Rule Categories** (`/nxg/rule-categories`) organiza os arquivos do OWASP Core Rule Set (CRS) e pacotes SecLang customizados por fase de execução, escopo, sequência e provedor.

![Tela Rule Categories com importação SecLang ZIP, filtros de fase/escopo/provedor e badges System Protected](/assets/snapshots/rules/rule-categories.png)

## Navegando & Filtrando Categorias

| Controle / Coluna | Descrição |
|---|---|
| `Import SecLang (.zip)` | Envia pacotes `.conf` externos diretamente pelo console |
| `Create` | Cria uma nova categoria de regras customizada |
| Campo de busca | Filtra por nome, ID ou fase (`Search categories by name, ID or phase...`) |
| `Phase` | Filtra pela fase de execução do ModSecurity (`P1` até `P6`) |
| `Scope` | Separa regras de inspeção `Request` ou `Response` |
| `Provider` | Diferencia categorias padrão `core-rule-set` de provedores customizados |
| `SEQUENCE` | Ordem de execução (`#10`, `#20`, ..., `#270`) |
| `System Protected` | Badge que protege categorias centrais do OWASP CRS contra exclusão acidental |

## Faixa de IDs para Regras Customizadas

Ao criar regras ModSecurity próprias no NXGuard, utilize a faixa reservada documentada no projeto (`11000–11999`) para evitar colisões com o OWASP CRS (`900000+`).

## Revisão de Regras Assistida por IA

Ao investigar transações bloqueadas ou ajustar categorias ruidosas, o Assistente de IA do NXGuard analisa os eventos acionados e sugere regras SecLang prontas:

- Compara a **regra anterior** e a **regra modificada** para deixar explícito o que está mudando.
- Gera regras configuradas por padrão com **log e auditlog**, mantendo `msg` e `logdata` claros para triagem no SIEM.
- Oferece botão de cópia rápida em ícone diretamente sobre cada `SecRule` sugerida.

> [!TIP]
> Após importar ou editar uma categoria customizada, vincule-a ao [Sensor](/pt/guide/sensors) desejado na aba **Security Inspection** e valide em modo **Monitor Only** antes de ativar o bloqueio.
