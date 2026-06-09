# PLANO FASE 1 — Classificação Inteligente de E-mails

**Projeto:** Nutri-Agent  
**Fase:** 1 de 3  
**Prazo:** Semanas 1-2 (14 dias)  
**Autor:** Chief Orchestrator (dev-co)  
**Data:** 2026-03-03  
**Status:** 🟡 Aguardando respostas do Eduardo

---

## 1. Perguntas Bloqueadoras para Eduardo

Sem as respostas abaixo, a Fase 1 **não pode iniciar**:

| # | Pergunta | Por quê | Bloqueio |
|---|----------|---------|----------|
| P1 | Você já tem uma conta Microsoft 365 com acesso ao Outlook via Microsoft Graph API? Se sim, qual o tenant? Se não, é Outlook.com pessoal ou corporativo? | Define se usaremos delegated permissions (pessoal) ou application permissions (tenant). Muda completamente o fluxo de auth. | **Crítico** |
| P2 | Você já tem licença do Power Automate? (Está inclusa em M365 Business Basic+). Qual o plano M365 atual? | Power Automate Premium custa extra. Se for plano pessoal/família, Power Automate pode não estar disponível — precisamos de alternativa (Azure Logic Apps ou script Python direto). | **Crítico** |
| P3 | Você consegue registrar um App no Azure AD (portal.azure.com → App Registrations) e nos fornecer Tenant ID + Client ID + Client Secret? Ou prefere que façamos juntos numa sessão? | MSAL precisa de app registrado. Eduardo precisa ser admin do tenant ou ter permissão. | **Crítico** |
| P4 | As pastas `_Nutri/01_Macro_Juros` até `_Nutri/99_Triagem` já existem no Outlook? Se não, você as cria ou nós documentamos o passo a passo? | O sistema move e-mails para essas pastas. Precisam existir antes de ativar. | **Médio** |
| P5 | Você já tem API Key da OpenAI? Se sim, qual o tier (Free/Tier 1/Tier 2+)? | GPT-4o-mini tem rate limits por tier. Free tier = 3 RPM. Precisamos de pelo menos Tier 1 (60 RPM) para 1.000 e-mails/dia. | **Crítico** |
| P6 | Confirma as 7 categorias da spec (Macro & Juros, Equity Research, UMG/Entretenimento, AI Adopters/RSP, Alertas Críticos, Calendário Econômico, Outros/Triagem)? Quer adicionar/remover/renomear alguma? | Precisamos congelar categorias antes de escrever o prompt de classificação. | **Médio** |
| P7 | O volume de ~1.000 e-mails/dia é estimativa ou medido? Pode variar muito (ex: dias de FOMC)? | Impacta sizing do rate limit e estimativa de custo. | **Baixo** |

### Dependência de Credenciais — Ordem

```
Eduardo fornece → Nós criamos
─────────────────────────────────
1. Tenant ID + permissão admin Azure  →  App Registration (Client ID + Secret)
2. API Key OpenAI (Tier 1+)           →  Prompt de classificação
3. Confirmação de categorias          →  Pastas no Outlook + prompt final
4. Acesso Power Automate              →  Fluxo de automação
```

---

## 2. Estrutura de Diretórios do Projeto

```
nutri-agent/
├── README.md                    # Setup guide
├── docker-compose.yml           # Fase 2+ (não usado na Fase 1)
├── .env.example                 # Template de variáveis
├── .env                         # Credenciais (gitignored)
├── .gitignore
│
├── config/
│   ├── settings.py              # Pydantic Settings (carrega .env)
│   └── categories.py            # 7 categorias + mapeamento de pastas
│
├── classifier/
│   ├── __init__.py
│   ├── prompt.py                # Prompt GPT-4o-mini (system + few-shot)
│   ├── classifier.py            # Lógica de classificação (chama OpenAI API)
│   └── tests/
│       ├── test_classifier.py   # Unit tests (mock OpenAI)
│       └── test_data/
│           └── sample_emails.json  # 50+ e-mails anotados manualmente
│
├── outlook/
│   ├── __init__.py
│   ├── auth.py                  # MSAL auth (token acquisition)
│   ├── reader.py                # Graph API: ler e-mails não-lidos
│   ├── mover.py                 # Graph API: mover e-mail para pasta
│   └── tests/
│       └── test_outlook.py      # Unit tests (mock Graph API)
│
├── power_automate/
│   └── FLOW_SETUP.md            # Step-by-step para configurar o fluxo
│                                 # (alternativa low-code à abordagem Python)
│
├── scripts/
│   ├── classify_batch.py        # Script: classifica lote de e-mails
│   ├── accuracy_report.py       # Script: gera relatório de precisão
│   └── setup_folders.py         # Script: cria pastas _Nutri/ via Graph API
│
├── docs/
│   ├── SPEC_v3.md               # Spec completa (referência)
│   ├── PLANO_FASE1.md           # Este documento
│   └── ACCURACY_REPORT.md       # Resultado dos testes (gerado)
│
└── pyproject.toml               # Dependências: msal, openai, httpx, pytest
```

**Decisão arquitetural:** A Fase 1 tem **dois caminhos**:
- **Caminho A (Power Automate):** Low-code. Mais rápido de montar. Depende de licença PA.
- **Caminho B (Python puro):** Script Python com MSAL + OpenAI SDK. Mais controle. Base para Fase 2.

**Recomendação:** Implementar **Caminho B (Python)** como primário, com **Caminho A** documentado como alternativa. Motivo: o código Python é reutilizável na Fase 2 (outlook_collector.py), enquanto Power Automate seria descartado.

---

## 3. Task Packets

> ⚠️ **Nota:** Os agentes BEA e DPA ainda não estão configurados na Fábrica. Os task packets abaixo ficam prontos para atribuição assim que forem provisionados.

### Task Packet TP-F1-01 — Outlook Integration (Backend Agent)

| Campo | Valor |
|-------|-------|
| **Agente** | BEA (Backend Agent) |
| **Escopo** | `outlook/auth.py`, `outlook/reader.py`, `outlook/mover.py`, `config/settings.py`, `scripts/setup_folders.py` |
| **Pré-requisito** | Respostas P1, P3, P4 do Eduardo |
| **Entrada** | Tenant ID, Client ID, Client Secret |
| **Saída esperada** | Módulo que: (1) autentica via MSAL client credentials flow, (2) lê e-mails não-lidos de inbox ou `_Nutri/`, (3) move e-mail para subpasta por categoria, (4) marca como lido. Script que cria pastas `_Nutri/*` automaticamente. |
| **Constraints** | Sem interação visível para remetentes. Sem auto-reply. Sem headers adicionais. Read-only scope + Mail.ReadWrite. |
| **Testes** | Unit tests com mock do Graph API. Integration test com 10 e-mails reais (após credenciais). |
| **Done Criteria** | ✅ Lint ✅ Typecheck ✅ Tests pass ✅ Build pass ✅ PR com evidências |

### Task Packet TP-F1-02 — Email Classifier (Data Pipeline Agent)

| Campo | Valor |
|-------|-------|
| **Agente** | DPA (Data Pipeline Agent) |
| **Escopo** | `classifier/prompt.py`, `classifier/classifier.py`, `config/categories.py`, `scripts/classify_batch.py`, `scripts/accuracy_report.py` |
| **Pré-requisito** | Respostas P5, P6 do Eduardo. TP-F1-01 completo (para e-mails reais). |
| **Entrada** | API Key OpenAI, categorias confirmadas |
| **Saída esperada** | Módulo que: (1) recebe subject + body (300 chars), (2) chama GPT-4o-mini com prompt system + few-shot, (3) retorna categoria + confidence score. Script de batch que classifica N e-mails e gera relatório de precisão. |
| **Constraints** | Max 410 tokens/chamada. Custo <R$30/mês para 30k chamadas. Prompt deve ser determinístico (temperature=0). |
| **Testes** | Unit tests com mock OpenAI. Accuracy test com 200 e-mails anotados manualmente (50 por Eduardo, 150 sintéticos). Target: >85%. |
| **Done Criteria** | ✅ Lint ✅ Typecheck ✅ Tests pass ✅ Accuracy >85% ✅ PR com relatório |

### Task Packet TP-F1-03 — Integration + Deployment (BEA + DPA)

| Campo | Valor |
|-------|-------|
| **Agente** | BEA + DPA (colaborativo) |
| **Escopo** | `scripts/classify_batch.py` (versão integrada), documentação |
| **Pré-requisito** | TP-F1-01 e TP-F1-02 completos |
| **Saída esperada** | Script end-to-end que: (1) lê e-mails não-lidos, (2) classifica cada um, (3) move para pasta correta, (4) marca como lido. Pode rodar como cron job (a cada 5 min). README com setup instructions. |
| **Testes** | E2E test com 100 e-mails reais. Relatório de precisão documentado. |
| **Done Criteria** | ✅ 100 e-mails classificados com >85% acerto ✅ Eduardo valida resultado ✅ Script rodando em loop no Mac Mini |

---

## 4. Critérios de Aceite — Fase 1 (CA-01)

Da spec (seção 14), o critério CA-01:

> **Classificação 24/7** — Acerto >85% nas 7 categorias. Validação: 200 e-mails manuais vs. sistema.

Detalhamento:

| # | Critério | Métrica | Como testar | Quem valida |
|---|---------|---------|-------------|-------------|
| CA-01a | Precisão global | >85% accuracy em 200 e-mails anotados | `scripts/accuracy_report.py` vs. anotação manual | Eduardo + CO |
| CA-01b | Precisão por categoria | Nenhuma categoria <70% (evitar que "Outros/Triagem" vire lixeira) | Confusion matrix por categoria | DPA |
| CA-01c | Latência de classificação | <5 min entre e-mail chegar e ser movido para pasta | Timestamp de recebimento vs. timestamp de movimentação | BEA |
| CA-01d | Custo mensal | <R$30/mês para 30k classificações | Dashboard OpenAI usage | CO |
| CA-01e | Invisibilidade | Zero e-mails de resposta automática, zero headers extras | Verificação manual por Eduardo | Eduardo |
| CA-01f | Uptime | Script rodando sem falha por 48h consecutivas | Logs do processo | BEA |
| CA-01g | Documentação | README suficiente para Eduardo reiniciar o script sozinho | Eduardo testa restart | Eduardo |

---

## 5. Riscos da Fase 1 e Mitigações

| # | Risco | Prob. | Impacto | Mitigação | Owner |
|---|-------|-------|---------|-----------|-------|
| R-F1-01 | Eduardo não tem Power Automate (plano pessoal) | Média | Médio | Caminho B (Python puro) já é o plano primário. PA é apenas documentado como alternativa. | CO |
| R-F1-02 | Graph API rate limit (throttling) | Baixa | Médio | Polling a cada 5 min com batch de até 50 e-mails. Implementar retry com exponential backoff. | BEA |
| R-F1-03 | Precisão <85% no primeiro prompt | Alta | Médio | Budget de 3 iterações de prompt engineering na semana 2. Few-shot com exemplos reais do Eduardo. Fallback: reduzir para 5 categorias (merge UMG+RSP em "Teses"). | DPA |
| R-F1-04 | Eduardo demora para fornecer credenciais | Média | Alto | Desenvolvimento com mocks (mock Graph API, mock OpenAI). Integration tests só no final. Enviar lista de credenciais HOJE. | CO |
| R-F1-05 | Categorias ambíguas (e-mail cabe em 2+) | Alta | Baixo | Prompt retorna top-2 categorias + confidence. Se diff <10%, marca como "Triagem" para revisão humana. | DPA |
| R-F1-06 | Token budget por e-mail estoura | Baixa | Baixo | Truncar body em 300 chars (spec). Se subject sozinho for suficiente (>80% dos casos de bancos), otimizar para subject-only mode. | DPA |
| R-F1-07 | Agentes BEA/DPA não disponíveis | **Alta** | **Alto** | **Agentes ainda não provisionados na Fábrica.** Pedir ao Boris/Carlos para configurar BEA e DPA como agentes OpenClaw antes de iniciar execução. | CO |

---

## 6. Cronograma Detalhado

### Semana 1

| Dia | Atividade | Responsável | Bloqueador |
|-----|-----------|-------------|------------|
| D1 | Enviar perguntas P1-P7 ao Eduardo | CO | — |
| D1 | Provisionar agentes BEA e DPA | CO → Boris | — |
| D1-D2 | BEA: scaffold do projeto + `outlook/auth.py` (com mocks) | BEA | — |
| D2-D3 | DPA: `classifier/prompt.py` + `classifier/classifier.py` (com mocks) | DPA | P6 (categorias) |
| D3-D4 | Eduardo: criar pastas `_Nutri/*` no Outlook + fornecer credenciais | Eduardo | P1, P3, P4 |
| D4-D5 | BEA: `outlook/reader.py` + `outlook/mover.py` com credenciais reais | BEA | P1, P3 |
| D5 | DPA: first accuracy test com 50 e-mails sintéticos | DPA | P5, P6 |

### Semana 2

| Dia | Atividade | Responsável | Bloqueador |
|-----|-----------|-------------|------------|
| D6 | Integration: end-to-end script (ler → classificar → mover) | BEA + DPA | TP-F1-01, TP-F1-02 |
| D7-D8 | Teste com 100 e-mails reais. Relatório de precisão v1. | DPA | Credenciais |
| D8-D9 | Prompt tuning (iteração 2/3 se <85%) | DPA | Relatório v1 |
| D9-D10 | Teste final: 200 e-mails. Relatório de precisão final. | DPA + Eduardo | — |
| D10 | Script rodando em loop no Mac Mini. Documentação. | BEA | — |
| D10-D14 | Monitoramento de 48h. Ajustes finos. | BEA | — |

---

## 7. Definition of Ready — Checklist

Para a Fase 1 ser considerada **Ready to Start**:

- [ ] Eduardo respondeu P1 (tipo de conta Outlook)
- [ ] Eduardo respondeu P3 (Azure AD App Registration)
- [ ] Eduardo respondeu P5 (API Key OpenAI + tier)
- [ ] Eduardo respondeu P6 (categorias confirmadas)
- [ ] Agentes BEA e DPA provisionados na Fábrica
- [ ] Spec v3 revisada e aceita pelo time

**DoR parcial aceito:** Podemos iniciar com mocks se tivermos P6 (categorias). Credenciais Azure + OpenAI podem chegar até D3.

---

*Documento gerado pelo Chief Orchestrator (dev-co) · Nutri-Agent · Fase 1 · 2026-03-03*
