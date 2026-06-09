# NUTRI-AGENT — Especificação Técnica Completa do Sistema

**Agente de IA para Análise de Investimentos**
Co-piloto de Pesquisa para Investidor Individual

---

| Campo | Valor |
|-------|-------|
| Versão | 3.0 (Final) |
| Data | 03 de março de 2026 |
| Classificação | Confidencial |
| Cliente | Eduardo (Investidor) |
| Equipe B2H4 | Carlos Fagundes Neto (CEO), Renan Bertolini (Dev Lead), Pedro (Consultor de Dados) |
| Contato | carlos@b2h4.ai |

---

## Changelog: v1.0 → v2.0 → v3.0

Esta versão incorpora duas rodadas de análise crítica. A v2 tratou fragilidades de ingestão, limites de modelos e segurança. A v3 corrige um erro crítico de hardware, ajusta custos de APIs e adiciona automação operacional.

### 🔴 ALTERAÇÕES v3.0 (NOVAS)

- **[HARDWARE]** LLM local corrigido: `llama3:70b-q4` → `qwen2.5:32b` / `command-r:35b` / `mistral-nemo:12b` — *70B-Q4 requer 39-42GB RAM; Mac Mini tem 32GB. Modelo não cabe, geraria swap e <1 tok/s*
- **[HARDWARE]** Tabela de modelos recomendados com RAM, velocidade e caso de uso — *Dev Lead precisa de opções claras para escolher o modelo ideal*
- **[CUSTOS]** Benzinga Pro reclassificado: removido como primário, movido para opcional — *APIs de notícias real-time custam >US$1.000/mês; FMP + Apify cobrem 90% do escopo*
- **[OPERAÇÕES]** ChromaDB Vacuum Job adicionado ao Prefect (`chroma_vacuum_job.py`) — *TTL de 90 dias precisa de enforcement automático, não apenas documentação*
- **[OPERAÇÕES]** Nota sobre upgrade de hardware (48GB/64GB) como opção futura — *Se Eduardo quiser 70B nativo, o caminho é mais RAM, não forçar no hardware atual*

### 🟠 ALTERAÇÕES v2.0 (MANTIDAS)

- **[Ingestão]** Bloomberg/Reuters migrados de Playwright direto para Apify + APIs alternativas — *Risco crítico de bloqueio anti-bot e banimento de conta premium*
- **[Ingestão]** X/Twitter agora com mecanismo híbrido de fallback (API v2 + scraper não-oficial) — *Histórico de mudanças abruptas de preço e limites da API*
- **[Agentes]** Router Pattern implementado: LLM local para sumarização, Cloud para síntese final — *Combina custo zero local com qualidade institucional do cloud*
- **[Agentes]** Price Action Agent simplificado: expositor de correlação temporal, não causal — *Evita viés de confirmação; delega interpretação ao investidor*
- **[Segurança]** Cloudflare Access (Zero Trust) + Rate Limiting + IP Whitelisting adicionados — *X-API-Key sozinha é insuficiente para endpoint exposto na internet*
- **[Dados]** Time-Weighted Retrieval implementado no RAG com decay exponencial — *Dados financeiros antigos enviesam narrativas atuais sem penalidade temporal*
- **[Dados]** Política de TTL e archival definida para ChromaDB — *Sem expurgo, base vetorial cresce indefinidamente e degrada performance*
- **[Geral]** Matriz de resiliência por coletor adicionada — *Cada fonte precisa de estratégia de fallback específica*

---

## 1. Resumo Executivo

O Nutri-Agent é um sistema de inteligência artificial projetado para funcionar como co-piloto de pesquisa para um investidor individual. O sistema processa, categoriza, analisa e sintetiza informações financeiras de múltiplas fontes — incluindo e-mails (Outlook), serviços de notícias premium (Bloomberg, Reuters), redes sociais (X/Twitter), plataformas de dados de mercado (TradingView, Investing.com) e mercados de previsão (Polymarket) — para construir narrativas de mercado coesas e reduzir a assimetria de informação entre o investidor e o mercado institucional.

O sistema não se propõe a realizar trading automatizado. Seu objetivo é fornecer uma base de conhecimento aprimorada, atualizada continuamente, que permita ao investidor tomar decisões mais informadas com velocidade e profundidade comparáveis às de um analista institucional.

### Escopo do MVP (Piloto)

**Ativos-foco:** UMG (Universal Music Group) — análise fundamentalista, mercado europeu | RSP (Invesco S&P 500 Equal Weight ETF) — análise macro, tese AI Adopters vs. AI Enablers.

**Entrega principal:** Sistema local rodando 24/7 em Mac Mini M4 Pro, com interface via Telegram Bot e Custom GPT, capaz de responder perguntas como "Qual a narrativa predominante sobre a UMG esta semana?" com base em dados ingeridos de todas as fontes configuradas.

### Princípios de Design (v2/v3)

> 🟢 **Resiliência:** Cada coletor opera com fallback independente. Nenhuma fonte única é ponto de falha.

> 🔵 **Roteamento Inteligente:** Modelo local para volume (triagem/sumarização); modelo cloud para qualidade (síntese de narrativas).

> 🔵 **Frescor de Dados:** Time-Weighted Retrieval garante que o RAG priorize informações recentes sobre similaridade semântica pura.

> 🔴 **Zero Trust:** Nenhum endpoint exposto sem camada de autenticação dupla (Cloudflare Access + API Key).

---

## 2. Problema de Negócio

| Desafio | Descrição | Impacto |
|---------|-----------|---------|
| Sobrecarga de Informação | Recebimento de ~1.000 e-mails/dia de bancos e analistas, além de notícias e dados de múltiplas fontes. | Perda de informações relevantes; fadiga de decisão. |
| Processo Manual | Triagem e análise inteiramente manuais, consumindo horas do dia. | Tempo valioso gasto em tarefas repetitivas. |
| Latência | Notícias do X/Twitter e breaking news exigem reação em minutos. | Decisões atrasadas vs. mercado institucional. |
| Dificuldade de Síntese | Consolidação de fontes distintas em visão coesa. | Narrativas fragmentadas; risco de viés de confirmação. |

**Proposta de Valor:** O Nutri-Agent transforma o investidor de um consumidor passivo de informação em um analista equipado com ferramentas de nível institucional, processando automaticamente 100% das fontes configuradas e sintetizando insights acionáveis sob demanda.

---

## 3. Stakeholders e Usuários

| Papel | Nome | Responsabilidade |
|-------|------|-----------------|
| Investidor / Cliente | Eduardo | Usuário final. Define categorias, cenários, ativos. Fornece credenciais. Valida narrativas. |
| CEO / Product Owner | Carlos Fagundes Neto | Direção estratégica. Alinhamento comercial. Visão de escala. |
| Dev Lead / Arquiteto | Renan Bertolini | Desenvolvimento completo. Arquitetura. Deploy e manutenção. |
| Consultor de Dados | Pedro | Data lake. Qualidade de dados. Otimização de embeddings. |

---

## 4. Requisitos Funcionais

### 4.1 Ingestão de Dados

> ⚠️ **ALTERAÇÃO v2/v3:** Coletores de fontes premium e X/Twitter redesenhados com estratégias de resiliência e fallback. Playwright direto em portais com anti-bot foi substituído por provedores especializados. Benzinga Pro reclassificado como opcional (v3).

| ID | Requisito | Detalhes | Prior. |
|----|-----------|----------|--------|
| RF-101 | Integração com Outlook | Microsoft Graph API. Ler e-mails não-lidos de `_Nutri/*`. Processar assunto + corpo (300 chars). Marcar como lido. Interação invisível para remetentes. | **P0** |
| RF-102 | Classificação de E-mails | Power Automate + GPT-4o-mini. 7 categorias. Move para pasta + etiqueta. Custo: <R$30/mês. | **P0** |
| RF-103 | Monitoramento X/Twitter | **[v2]** Mecanismo híbrido: Tweepy API v2 (streaming) como primário. Fallback automático para scraper não-oficial (Apify/RapidAPI) quando API falha por rate limit. Latência-alvo: <60s. | **P0** |
| RF-104 | Notícias Públicas | Playwright/BS4 para Yahoo Finance (UMG, RSP). Mínimo 5 notícias/ticker por ciclo. | **P1** |
| RF-105 | Fontes Premium | **[v3]** Estratégia em 3 níveis: (1) Financial Modeling Prep API (~US$30/mês) como primário; (2) Apify com rotação de IPs para Bloomberg/Reuters quando API não cobre; (3) RSS feeds como fallback mínimo. Benzinga Pro (>US$1.000/mês) APENAS se latência do Apify for inaceitável. PROIBIDO: Playwright direto em portal logado. | **P2** |
| RF-106 | Dados de Mercado | TradingView (gráficos, price action) + Investing.com (calendário econômico, sentimento). | **P2** |
| RF-107 | Mercados de Previsão | Polymarket: probabilidades de eventos futuros via API ou scraping. | **P3** |

#### 4.1.1 Matriz de Resiliência por Coletor

*[Novo na v2]* Cada fonte de dados possui uma estratégia de coleta primária, fallback e contingência, garantindo que nenhuma fonte única seja ponto de falha do sistema.

| Fonte | Primário | Fallback | Contingência | Risco de Bloqueio |
|-------|----------|----------|-------------|-------------------|
| Outlook | Microsoft Graph API (MSAL) | Power Automate webhook export | IMAP direto (se Graph falhar) | Baixo |
| X / Twitter | Tweepy API v2 (streaming) | Apify Twitter Scraper (a cada 5min) | RapidAPI unofficial endpoint | Alto |
| Bloomberg | Financial Modeling Prep API | Apify com rotação de IPs | RSS feed Bloomberg Markets | **🔴 Crítico** |
| Reuters | Financial Modeling Prep API | Apify com rotação de IPs | RSS feed Reuters Business | **🔴 Crítico** |
| Yahoo Finance | Playwright/BS4 (scraping) | yfinance Python lib | Alpha Vantage API | Médio |
| Investing.com | Playwright/BS4 (scraping) | investpy Python lib | Manual (calendário FOMC/CPI fixo) | Médio |
| Polymarket | API pública Polymarket | Playwright scraping | Metaculus como alternativa | Baixo |

> **Regra de fallback:** Cada coletor implementa uma interface abstrata (`AbstractCollector`). Se o método primário falha 3x consecutivas, o sistema automaticamente aciona o fallback e registra alerta no Prefect. O investidor é notificado via Telegram apenas se todos os níveis falharem.

---

### 4.2 Processamento e Análise

| ID | Requisito | Detalhes | Prior. |
|----|-----------|----------|--------|
| RF-201 | Data Lake (Nutriente) | MinIO (S3-compatível). Histórico completo para backtesting. | **P0** |
| RF-202 | Pipeline de Embeddings | **[v2]** LlamaIndex com Time-Weighted Retrieval. Chunking inteligente. Embeddings via Ollama (nomic-embed-text). ChromaDB com metadados enriquecidos: fonte, data, ticker, categoria, timestamp de coleta. | **P0** |
| RF-203 | Categorização Inteligente | 7 categorias: Macro & Juros, Equity Research, UMG/Entretenimento, AI Adopters/RSP, Alertas Críticos, Calendário Econômico, Outros/Triagem. | **P0** |
| RF-204 | Agendamento de Jobs | Prefect: Outlook 5min, X/Twitter streaming, Notícias 15min, Premium 30min. | **P1** |
| RF-205 | **[v2]** Política de TTL e Archival | Documentos no ChromaDB recebem TTL de 90 dias. Após TTL, chunks são removidos do vector DB e preservados apenas no MinIO (cold storage). Dados com >7 dias recebem penalidade exponencial de relevância no retrieval. | **P1** |

#### 4.2.1 Time-Weighted Retrieval

*[Novo na v2]* Dados financeiros têm vida útil curta. Uma notícia de 6 meses atrás sobre a UMG pode enviesar a narrativa atual se a busca semântica a considerar relevante. O sistema implementa uma busca híbrida que pondera similaridade semântica e recência temporal.

**Fórmula de Relevância:**

```
score_final = score_semântico × decay(t)
decay(t) = e^(−λ × dias_desde_publicação)
```

| Parâmetro | Valor Padrão | Efeito |
|-----------|-------------|--------|
| λ (lambda) | 0.1 | Documentos com 7 dias perdem ~50% do peso; com 30 dias, ~95% |
| Override explícito | λ = 0 | Quando o usuário pede contexto histórico ("como era a narrativa 3 meses atrás?"), o decay é desativado |
| Alertas Críticos | λ = 0.3 | Decay mais agressivo — breaking news perdem relevância em 2-3 dias |
| Equity Research | λ = 0.05 | Decay mais suave — relatórios de analista permanecem relevantes por semanas |

> **[v3] ChromaDB Vacuum Job:** O TTL de 90 dias requer enforcement automático. Criar `chroma_vacuum_job.py` como Job no Prefect, rodando semanalmente: busca metadados com `age > 90 days`, exporta JSON original para MinIO (se ainda não existir), apaga chunks do ChromaDB, e loga métricas de espaço recuperado. Sem este job, a base vetorial cresce indefinidamente e degrada performance de busca.

---

### 4.3 Agentes de IA (CrewAI)

> 🔴 **CORREÇÃO CRÍTICA v3:** Modelo local corrigido: `llama3:70b-q4` (inviável em 32GB) substituído por `qwen2.5:32b` (primário, 30 tok/s) e `mistral-nemo:12b` (secundário, 50 tok/s). Router Pattern mantido: LLM local para sumarização, cloud para síntese. Price Action Agent simplificado para correlação temporal.

| ID | Agente | Função | Prior. |
|----|--------|--------|--------|
| RF-301 | Narrative Agent | **[v3]** Duas etapas via Router Pattern: (1) LLM local (`qwen2.5:32b`) sumariza documentos recuperados pelo RAG; (2) LLM cloud (GPT-4o ou Claude) sintetiza a narrativa final com qualidade institucional. Mapeia cenários A/B/C do investidor. | **P0** |
| RF-302 | Sentiment Agent | **[v3]** LLM local (`qwen2.5:32b` ou `mistral-nemo:12b`) para classificação Bullish/Bearish/Neutro e scoring de criticidade. Sem necessidade de cloud — tarefa de extração, não síntese. | **P1** |
| RF-303 | Price Action Agent | **[v2 — Simplificado]** Não tenta estabelecer causalidade. Cruza timestamp de notícias de alto impacto com variação percentual do ticker na janela de 1h subsequente. Output: tabela de correlação temporal. Interpretação causal delegada ao investidor. | **P1** |

#### 4.3.1 Router Pattern: Roteamento Híbrido Local/Cloud

*[Novo na v2]* O Router Pattern combina o custo zero do LLM local com a qualidade de raciocínio dos modelos cloud, eliminando a fragilidade de depender exclusivamente de modelos pequenos para tarefas analíticas complexas.

| Etapa | Modelo | Tarefa | Custo | Latência |
|-------|--------|--------|-------|----------|
| 1. Retrieval | ChromaDB (local) | Busca por similaridade + time-weighted decay | R$0 | <1s |
| 2. Sumarização | Ollama `qwen2.5:32b` (local) | Sumariza cada chunk recuperado em 2-3 frases. Extrai fatos, métricas e sentimento. | R$0 | 5-15s |
| 3. Síntese | GPT-4o ou Claude Sonnet (cloud) | Recebe apenas os resumos (não os documentos originais). Sintetiza narrativa final estruturada com evidências. | ~US$0.02-0.05/query | 3-8s |
| 4. Entrega | FastAPI → Telegram/GPT | Formata e entrega a resposta ao usuário. | R$0 | <1s |

> **Economia estimada:** Com ~50 queries/dia do investidor, o custo da síntese cloud seria US$1-2.50/dia (~R$5-12/dia). Compare com US$10-25/dia se todas as queries usassem cloud diretamente sobre documentos brutos. O Router Pattern reduz o custo cloud em ~80% enquanto mantém qualidade institucional.

**Lógica de Roteamento por Complexidade:**

| Complexidade | Exemplo de Query | Roteamento | Modelo |
|-------------|-----------------|------------|--------|
| Baixa | "Quantos e-mails chegaram sobre UMG hoje?" | 100% local | `qwen2.5:32b` |
| Média | "Qual o sentimento geral sobre RSP esta semana?" | Local (sumarização) + local (síntese) | `qwen2.5:32b` |
| Alta | "Qual a narrativa predominante sobre UMG? Estamos mais perto do cenário A ou B?" | Local (sumarização) + cloud (síntese) | `qwen2.5:32b` + GPT-4o/Claude |
| Crítica | "Correlacione as notícias de hoje com o price action e sugira a direção" | Local (sumarização) + cloud (síntese) + Price Action Agent | Full pipeline |

#### 4.3.2 Compatibilidade de Hardware: Modelos Locais vs. RAM

> ⚠️ **CORREÇÃO CRÍTICA v3:** A v2 especificava `llama3:70b-q4`, que requer 39-42GB de RAM unificada apenas para carregar o modelo (sem contar context window e SO). O Mac Mini M4 Pro tem 32GB. O modelo não cabe na memória, geraria swap massivo para SSD e produziria <1 token/segundo, inviabilizando a sumarização.

| Modelo | Parâmetros | RAM Necessária | Velocidade (M4 Pro 32GB) | Recomendação |
|--------|-----------|---------------|-------------------------|-------------|
| **🟢 `qwen2.5:32b`** | 32B (Q4) | ~20GB | ~30 tok/s | **RECOMENDADO (primário)** |
| **🟢 `command-r:35b`** | 35B (Q4) | ~22GB | ~25 tok/s | **RECOMENDADO (RAG-otimizado)** |
| `mistral-nemo:12b` | 12B (Q8) | ~13GB | ~50 tok/s | Excelente para Sentiment Agent (rápido) |
| `llama3:8b` | 8B (Q8) | ~9GB | ~60 tok/s | Apenas para tarefas simples (triagem) |
| **🔴 `llama3:70b-q4`** | 70B (Q4) | **~40GB** | **<1 tok/s (SWAP)** | **INVIÁVEL em 32GB** |

> 🟢 **Configuração recomendada para o Mac Mini 32GB:** `qwen2.5:32b` como modelo primário (sumarização do Narrative Agent), `mistral-nemo:12b` como modelo secundário (Sentiment Agent, tarefas rápidas). Ambos cabem simultaneamente na RAM com ~12GB livres para SO + ChromaDB + Prefect.

> 🔵 **Opção de upgrade futuro:** Se o Eduardo quiser rodar `llama3:70b` nativamente para síntese local sem cloud, o Mac Mini precisaria ser trocado pela versão com 48GB ou 64GB de RAM unificada. Esta opção está documentada no roadmap V2 (Multi-Ativo) como investimento futuro.

---

### 4.4 Interface e Entrega

| ID | Requisito | Detalhes | Prior. |
|----|-----------|----------|--------|
| RF-401 | Bot Telegram | Interface conversacional 24/7. Modelo pull. Perguntas em linguagem natural. Relatórios estruturados. | **P0** |
| RF-402 | Custom GPT | Front-end via GPT Actions + OpenAPI spec. Comunicação via Cloudflare Tunnel seguro (v2: Zero Trust). | **P1** |
| RF-403 | Alertas Configuráveis | Telegram para alta criticidade. Preferência pull >> push. Apenas eventos críticos. | **P2** |
| RF-404 | Dashboards sob Demanda | Visualizações inline ou exportadas quando solicitado. | **P3** |

---

## 5. Requisitos Não Funcionais

| ID | Requisito | Especificação | Métrica |
|----|-----------|--------------|---------|
| RNF-01 | Latência | Tempo entre publicação e disponibilidade no sistema. | <60s X/Twitter; <5min e-mails; <15min notícias |
| RNF-02 | Privacidade | Interação com fontes não detectável por remetentes. | Zero headers adicionais. Sem auto-replies. |
| RNF-03 | Custo Operacional | Otimização de tokens. Router Pattern para 80% local. | Classificação: <R$30/mês. Síntese cloud: <R$15/dia. |
| RNF-04 | Disponibilidade | 24/7 no Mac Mini sem intervenção manual. | Uptime >99%. Auto-recovery por coletor. |
| RNF-05 | Escalabilidade | API-first para migração futura a multi-tenant. | Storage abstrato. Config separada de lógica. |
| RNF-06 | **[v2]** Segurança Zero Trust | Cloudflare Access + Rate Limiting + IP Whitelisting + X-API-Key. Dupla camada de autenticação. | 0 endpoints expostos sem auth dupla. Rate limit: 100 req/min. |
| RNF-07 | **[v2]** Frescor de Dados | Time-Weighted Retrieval com decay exponencial. TTL de 90 dias no ChromaDB. | Documentos >7 dias perdem 50% de peso. >30 dias perdem 95%. |
| RNF-08 | **[v2]** Resiliência de Coletores | Cada coletor com 3 níveis de fallback. Auto-switch em 3 falhas consecutivas. | Alerta ao investidor apenas se todos os níveis falharem. |

---

## 6. Arquitetura do Sistema

O Nutri-Agent segue uma arquitetura modular em 5 camadas, rodando localmente no Mac Mini M4 Pro, com exposição externa segura via Cloudflare Tunnel + Access (Zero Trust).

*[Referência: Figura 1 — Arquitetura Completa do Sistema Nutri-Agent — ver arquivo `arquitetura_nutri_agent_final.webp`]*

### 6.1 Camada 1 — Fontes de Dados

Sete fontes de dados alimentam o sistema. Na v2, cada fonte opera com mecanismo de fallback independente conforme Matriz de Resiliência (seção 4.1.1).

### 6.2 Camada 2 — Coletores (Mac Mini)

| Coletor | Tecnologia | Frequência | Fallback (v2/v3) |
|---------|-----------|------------|-----------------|
| `outlook_collector.py` | MSAL + Graph API | A cada 5 min | Power Automate webhook |
| `twitter_collector.py` | Tweepy API v2 | Contínuo | Apify scraper (5min) |
| `news_collector.py` | Playwright + BS4 | A cada 15 min | yfinance + Alpha Vantage |
| `premium_collector.py` | **[v3]** Financial Modeling Prep API (primário). Apify (fallback). | A cada 30 min | RSS feeds |

### 6.3 Camada 3 — Pipeline de Dados

**[v2/v3]** Pipeline agora inclui Time-Weighted Retrieval, política de TTL e ChromaDB Vacuum Job:

1. **Arquivamento:** Dados brutos → MinIO (retenção permanente).
2. **Embedding:** LlamaIndex chunking + Ollama nomic-embed-text + metadados enriquecidos (timestamp de coleta obrigatório).
3. **Indexação:** ChromaDB com TTL de 90 dias. Após TTL, chunks removidos do vector DB; raw data preservado no MinIO.
4. **[v2] Retrieval:** Busca híbrida = similaridade semântica × decay temporal (configurável por categoria).

> **[v3] ChromaDB Vacuum Job:** `chroma_vacuum_job.py` roda semanalmente via Prefect. Busca metadados com `age > 90 days`, exporta JSON para MinIO, apaga do ChromaDB, loga métricas. Sem este job, a base cresce indefinidamente.

### 6.4 Camada 4 — Agentes de IA

**[v3]** Agentes operam via Router Pattern. LLM local (`qwen2.5:32b` para sumarização, `mistral-nemo:12b` para sentimento); cloud (GPT-4o/Claude) para síntese de narrativas. Roteamento automático por complexidade. Modelo 70B descartado por incompatibilidade com 32GB RAM.

### 6.5 Camada 5 — API e Interfaces

**[v2]** Segurança reforçada com Cloudflare Access (Zero Trust) + Rate Limiting (100 req/min) + IP Whitelisting para blocos OpenAI + X-API-Key. Dupla camada de autenticação obrigatória.

---

## 7. Stack Tecnológica

| Camada | Tecnologia | Justificativa |
|--------|-----------|--------------|
| Linguagem | Python 3.11+ | Ecossistema de IA mais maduro. Apple Silicon nativo. |
| Containerização | Docker + Docker Compose | Consistência dev/prod. Deploy fácil no Mac Mini. |
| Framework Web | FastAPI | Assíncrono, OpenAPI spec automática. |
| Framework de Agentes | CrewAI | Orquestração de agentes com delegação. |
| Framework RAG | LlamaIndex | Integração nativa ChromaDB/Ollama. Time-weighted retrieval. |
| Vector Database | ChromaDB | Open-source, local, sem custo. |
| Data Lake | MinIO | S3-compatível, local, sem custo. |
| Orquestrador | Prefect | Dashboard web. Agendamento. Alertas de falha. |
| Web Scraping | Playwright + BS4 | JS sites (Playwright) + static HTML (BS4). |
| **[v3]** LLM Local | Ollama (`qwen2.5:32b` / `command-r:35b` / `mistral-nemo:12b`) | Modelos mid-weight quantizados. Cabem em 32GB com folga. 25-50 tok/s. |
| LLM Cloud | GPT-4o / Claude Sonnet | Síntese final de narrativas via Router Pattern. |
| **[v3]** Data Extraction | Apify + Financial Modeling Prep | FMP como primário (~US$30/mês). Apify para fallback. Benzinga apenas se necessário (>US$1k/mês). |
| Interface | Telegram Bot + Custom GPT | Multiplataforma. Acesso remoto. |
| **[v2]** Segurança | Cloudflare Tunnel + Access (Zero Trust) | HTTPS + auth dupla + rate limiting. |
| Hardware | Mac Mini M4 Pro (32GB, 1TB) | Eficiente. Suporta 32B quantizado. 24/7. |

---

## 8. Arquitetura de Segurança

*[Nova seção na v2]*

### 8.1 Modelo de Ameaças

| Ameaça | Vetor | Impacto | Mitigação |
|--------|-------|---------|-----------|
| Varredura de porta | URL pública do Cloudflare Tunnel | Sobrecarga do Mac Mini | Cloudflare Access + Rate Limiting (100 req/min) |
| Acesso não autorizado | Endpoint /search acessível publicamente | Leitura de dados financeiros | IP Whitelisting (blocos OpenAI) + X-API-Key + JWT |
| Brute force na API Key | Tentação de chaves na URL exposta | Acesso ao sistema | Rate limiting + bloqueio após 10 falhas + alerta Telegram |
| Exposição de credenciais | Arquivo .env comprometido | Acesso a Outlook, Bloomberg, etc. | Permissões restritas no .env. Encrypt at rest. Backup seguro. |

### 8.2 Camadas de Proteção

| Camada | Tecnologia | Configuração |
|--------|-----------|-------------|
| 1. Rede | Cloudflare Access (Zero Trust) | URL pública aceita apenas: (a) blocos IP oficiais da OpenAI (para Custom GPT); (b) IP residencial do Eduardo (para Telegram). Todos os demais: bloqueados. |
| 2. Aplicação | FastAPI Middleware | Rate Limiting: 100 req/min global, 10 req/min por IP. Bloqueio automático após 10 falhas de auth em 5 minutos. |
| 3. Autenticação | X-API-Key + JWT (opcional) | Header X-API-Key obrigatório em todas as requisições. JWT opcional para Custom GPT (validação de claims). |
| 4. Dados | .env + Permissões | Arquivo .env com chmod 600. Nenhuma credencial no código. Pydantic Settings para validação. |

---

## 9. Módulo de Classificação de E-mails

Primeira entrega de valor. Opera independentemente do restante do sistema.

### 9.1 Categorias

| Categoria | Critério | Pasta | λ Decay (v2) |
|-----------|---------|-------|-------------|
| Macro & Juros | Fed, BCE, inflação, política monetária, yields | `_Nutri/01_Macro_Juros` | 0.1 (padrão) |
| Equity Research | Análises de ações, earnings, guidance | `_Nutri/02_Equity_Research` | 0.05 (decay lento) |
| UMG / Entretenimento | Universal Music, streaming, royalties, M&A | `_Nutri/03_UMG_Pilot` | 0.08 |
| AI Adopters / RSP | ETF RSP, IA aplicada, empresas adotantes | `_Nutri/04_RSP_Pilot` | 0.08 |
| Alertas Críticos | Breaking news, movimentos >2%, black swan | `_Nutri/00_ALERTAS` | 0.3 (decay rápido) |
| Calendário Econ. | CPI, NFP, FOMC, PIB, PMI | `_Nutri/05_Calendario` | 0.2 |
| Outros / Triagem | Não classificados, revisão manual | `_Nutri/99_Triagem` | 0.15 |

### 9.2 Custo da Classificação

| Parâmetro | Valor |
|-----------|-------|
| Volume | ~1.000 e-mails/dia × 30 dias = 30.000 chamadas/mês |
| Tokens/chamada | ~400 input + 10 output = 410 tokens |
| Modelo | GPT-4o-mini ($0.15/1M input + $0.60/1M output) |
| Custo mensal | ~US$2/mês (~R$10–30/mês) |

---

## 10. Configuração e Variáveis de Ambiente

Todas as credenciais e configurações sensíveis são gerenciadas via arquivo `.env`, carregado pelo módulo `config/settings.py` (Pydantic). Nenhuma credencial é hardcoded.

| Variável | Descrição | Fornecido por |
|----------|-----------|--------------|
| `MS_GRAPH_TENANT_ID` | Tenant ID Azure AD | Eduardo |
| `MS_GRAPH_CLIENT_ID` | Client ID app Azure AD | Renan |
| `MS_GRAPH_CLIENT_SECRET` | Client Secret Azure AD | Eduardo |
| `TWITTER_BEARER_TOKEN` | Token API v2 X/Twitter | Eduardo |
| `TWITTER_USER_IDS_TO_FOLLOW` | IDs de perfis monitorados | Eduardo |
| **[v2]** `FMP_API_KEY` | Financial Modeling Prep API key | Eduardo |
| **[v3]** `BENZINGA_API_KEY` | Benzinga Pro API key (OPCIONAL — apenas se latência Apify insuficiente) | Eduardo |
| **[v2]** `APIFY_API_TOKEN` | Token Apify para scrapers cloud | Renan |
| `OPENAI_API_KEY` | API OpenAI (classificação + síntese) | Eduardo |
| `ANTHROPIC_API_KEY` | API Anthropic (fallback síntese) | Renan |
| `TELEGRAM_BOT_TOKEN` | Token Bot Telegram | Renan |
| `INTERNAL_API_KEY` | Chave auth interna FastAPI | Renan (gerada) |
| `CLOUDFLARE_TUNNEL_URL` | URL do túnel Cloudflare | Renan |
| **[v2]** `CF_ACCESS_CLIENT_ID / SECRET` | Cloudflare Access service token | Renan |

---

## 11. Faseamento e Cronograma

### Fase 1 — Classificação Inteligente (Semanas 1-2)

| Semana | Atividade | Resp. | Entrega |
|--------|-----------|-------|---------|
| 1 | Eduardo confirma categorias e cria pastas `_Nutri/` no Outlook | Eduardo | Pastas criadas |
| 1 | Config Power Automate + prompt GPT-4o-mini | Renan | Fluxo funcional |
| 2 | Teste com 100 e-mails reais. Taxa de acerto. | Ambos | Relatório de precisão |
| 2 | Ajuste few-shot. Ativação produção. | Renan | Fluxo ativo 24/7 |

### Fase 2 — Pipeline + Infraestrutura (Semanas 3-6)

| Semana | Atividade | Critério de Aceite |
|--------|-----------|-------------------|
| 3 | Docker Compose (ChromaDB, MinIO, Prefect). `.env`. README. | `docker-compose up` sem erros |
| 3-4 | Pipeline: `data_lake.py` + `embedder.py` + Time-Weighted Retrieval (v2) | Documento inserido e recuperado com decay correto |
| 4-5 | FastAPI: `/search` com RAG + Cloudflare Access Zero Trust (v2) | curl /search com auth dupla retorna 200 |
| 5 | Coletores: Outlook (Graph API) + X/Twitter (Tweepy + fallback Apify v2) | E-mails e tweets no ChromaDB. Fallback testado. |
| 5-6 | Coletores: Notícias (Playwright) + Premium (FMP API + Apify fallback v3) + Prefect | 5+ notícias/ticker. Jobs no Prefect UI. |
| 6 | **[v3]** ChromaDB Vacuum Job (`chroma_vacuum_job.py`) no Prefect. Roda semanalmente. | Job visível no Prefect UI. Teste com dados mock >90 dias. |
| 6 | Deploy no Mac Mini. Ollama `qwen2.5:32b` + `mistral-nemo:12b`. Testes integração. | Sistema local rodando 24/7 |

### Fase 3 — Agentes + Interfaces (Semanas 7-10)

| Semana | Atividade | Critério de Aceite |
|--------|-----------|-------------------|
| 7-8 | CrewAI: Narrative Agent + Sentiment Agent com Router Pattern (v3: `qwen2.5:32b`) | "Narrativa da UMG?" retorna relatório via LLM local + cloud |
| 8-9 | Price Action Agent (correlação temporal v2) + Bot Telegram | Tabela de correlação + respostas formatadas no Telegram |
| 9 | Custom GPT: OpenAPI spec + Cloudflare Tunnel + docs setup | `CUSTOM_GPT_SETUP.md` completo |
| 10 | Testes E2E. `install.sh`. Documentação final. Handoff. | `ENTREGA_FINAL.md` + 7 dias de uptime estável |

---

## 12. Análise de Custos Operacionais

### 12.1 Custos Mensais (v3)

| Componente | Estimativa | Obs. |
|-----------|-----------|------|
| GPT-4o-mini (classificação) | ~R$10–30 | 30k chamadas/mês |
| **[v2]** GPT-4o/Claude (síntese via Router) | ~R$150–375 | 50 queries/dia × 30 dias. Apenas resumos, não docs brutos. |
| **[v2]** Financial Modeling Prep API | ~US$30 (~R$150) | Plano Starter. 250 req/dia. Cobre Bloomberg + Reuters. |
| **[v3]** Benzinga Pro (OPCIONAL) | US$0 a US$1.000+ | **⚠️ Não incluído no baseline.** Apenas se latência Apify > 5min. |
| **[v2]** Apify (fallback Twitter/Premium) | ~US$50 (~R$250) | Plano Starter. Uso intermitente. |
| Ollama (LLM local) | R$0 | **[v3]** `qwen2.5:32b` + `mistral-nemo:12b` no Mac Mini |
| Power Automate + M365 | R$0 | Já pago |
| Cloudflare Tunnel + Access | R$0 | Plano gratuito |
| Docker + ChromaDB + MinIO + Prefect | R$0 | Open-source, local |
| Eletricidade (Mac Mini 24/7) | ~R$30–50 | ~30W idle |
| **TOTAL v3 (baseline)** | **R$440–855/mês** | **Sem Benzinga. Com Benzinga: +US$1k/mês.** |

> **Nota sobre custos v3:** O baseline mensal ficou em R$440-855 ao remover Benzinga Pro do escopo obrigatório. O FMP + Apify cobrem ~90% das necessidades de dados premium por uma fração do custo. Se a latência do Apify (tipicamente 2-5min) for inaceitável para breaking news, Eduardo pode optar por adicionar Benzinga, mas com ciência de que o custo sobe >US$1.000/mês. Compare com Bloomberg Terminal: ~US$2.000/mês.

### 12.2 Custo Único (Hardware)

| Item | Custo Estimado | Status |
|------|---------------|--------|
| Mac Mini M4 Pro (32GB RAM, 1TB SSD) | ~R$12.000–15.000 | Já adquirido pelo Eduardo |
| API Key OpenAI (crédito inicial) | US$20 (~R$100) | Eduardo cria conta |
| API Key X/Twitter (Basic tier) | US$100/mês | Avaliar custo vs. scraping alternativo |

---

## 13. Riscos e Mitigações

| ID | Risco | Prob. | Impacto | Mitigação (v3) |
|----|-------|-------|---------|---------------|
| R-01 | Outlook: Graph API rate limits | Média | Médio | Power Automate como 1ª camada reduz chamadas Graph. Fallback IMAP. |
| R-02 | **[v2↓]** X/Twitter: mudanças API | Alta | Alto | Mecanismo híbrido: API primária + Apify fallback + RapidAPI contingência. |
| R-03 | **[v2↓]** Bloomberg/Reuters: bloqueio | **🟢 Baixa** | Médio | APIs oficiais (FMP) eliminam scraping direto. RSS como último recurso. |
| R-04 | Viés de confirmação nos agentes | Média | Alto | **[v2]** Price Action Agent simplificado para correlação temporal. Sem claims causais. |
| R-05 | **[v3↓]** LLM local insuficiente | **🟢 Baixa** | Médio | `qwen2.5:32b` resolve 80% das tarefas a 30 tok/s. Router Pattern para cloud quando necessário. Modelo compatível com 32GB. |
| R-06 | Limite de tokens em prompts | Média | Médio | Categorização + Time-Weighted Retrieval restringem escopo. Sub-prompts por módulo. |
| R-07 | **[v2↓]** Segurança: acesso não autorizado | **🟢 Baixa** | Alto | Cloudflare Access Zero Trust + Rate Limiting + IP Whitelisting + API Key. |
| R-08 | **[v2]** ChromaDB: degradação com volume | Média | Médio | TTL de 90 dias. **[v3]** Vacuum Job automático semanal. Monitoração de performance. |

> 🟢 **Redução de risco v1 → v3:** 4 riscos tiveram probabilidade reduzida (marcados com ↓): Bloomberg/Reuters (Crítico → Baixo), LLM local (Médio → Baixo), Segurança (Alta → Baixo), X/Twitter (manteve Alta mas com 3 níveis de fallback).

---

## 14. Critérios de Aceitação do MVP

| # | Critério | Métrica | Validação |
|---|---------|---------|-----------|
| CA-01 | Classificação 24/7 | Acerto >85% nas 7 categorias | 200 e-mails manuais vs. sistema |
| CA-02 | 3+ fontes no ChromaDB | Outlook + X + Yahoo indexados | Query retorna docs de 3+ fontes |
| CA-03 | Narrative Agent funcional | Relatório estruturado UMG + RSP | Eduardo valida coerência |
| CA-04 | Bot Telegram operacional | Respostas em <30s | 10 perguntas-teste variadas |
| CA-05 | Uptime 24/7 | >95% em 7 dias consecutivos | Logs Prefect sem falhas críticas |
| CA-06 | Documentação | README + .env + ENTREGA_FINAL.md | Eduardo reinicia sistema sozinho |
| **[v2]** CA-07 | Fallback de coletores testado | Simulação de falha em cada coletor aciona fallback | Teste manual: desabilitar API primária, verificar switch |
| **[v2]** CA-08 | Time-Weighted Retrieval | Docs >7 dias com <50% de peso | Query com e sem decay, comparar resultados |
| **[v2]** CA-09 | Segurança Zero Trust | Requisição sem auth bloqueada | curl sem headers retorna 403 |
| **[v3]** CA-10 | ChromaDB Vacuum Job | Documentos >90 dias removidos do vector DB, preservados no MinIO | Executar job manualmente; verificar contagem antes/depois |

---

## 15. Visão de Produto e Escala

| Fase | Escopo | Arquitetura | Público |
|------|--------|------------|---------|
| MVP (atual) | Sistema pessoal. 2 ativos. Mac Mini. | Docker local | Eduardo |
| V2 — Multi-Ativo | 10+ ativos. Dashboards. Mais categorias. | Local + storage abstrato | Eduardo + parceiros |
| V3 — Multi-Tenant | SaaS. Cada investidor com suas fontes e ativos. | Supabase + pgvector + RLS + K8s | Family offices, gestores |
| V4 — Marketplace | Templates de agentes. Comunidade. | Micro-serviços. Multi-região. | Mercado B2C/B2B |

### Preparação para Escala no MVP

Mesmo no MVP, as seguintes práticas serão adotadas para facilitar a transição futura:

- **Separação de configuração:** Tickers, categorias e perfis monitorados ficam em `config/settings.py`, não hardcoded nos agentes.
- **API-first:** Toda funcionalidade é exposta via FastAPI. Front-ends são clientes da API.
- **Storage abstrato:** Interface para ChromaDB permite substituir por pgvector/Supabase sem refatorar agentes.
- **Metadados padronizados:** Todos os documentos seguem schema consistente (fonte, data, ticker, categoria, embedding).

---

## 16. Glossário

| Termo | Definição |
|-------|----------|
| RAG | Retrieval-Augmented Generation. Busca em base de dados + geração por LLM. |
| LLM | Large Language Model. Modelo treinado em grandes volumes de texto. |
| Embedding | Representação vetorial de texto capturando significado semântico. |
| Router Pattern | [v2] Padrão que roteia tarefas entre LLM local (volume) e cloud (qualidade). |
| Time-Weighted Retrieval | [v2] Busca que pondera similaridade semântica e recência temporal via decay exponencial. |
| Zero Trust | [v2] Modelo de segurança que não confia em nenhuma requisição por padrão, exigindo autenticação em todas as camadas. |
| TTL | [v2] Time To Live. Período após o qual dados são removidos ou arquivados. |
| ChromaDB | Banco vetorial open-source para busca por similaridade. |
| MinIO | Servidor de objetos S3-compatível. |
| CrewAI | Framework para orquestração de agentes de IA colaborativos. |
| Ollama | Plataforma para rodar LLMs localmente. |
| Prefect | Orquestrador de workflows e agendamento. |
| Cloudflare Tunnel | Serviço que expõe servidores locais via HTTPS. |
| Cloudflare Access | [v2] Camada Zero Trust que controla acesso a aplicações via IP/tokens. |
| Nutriente | Metáfora do projeto para o data lake — dados que alimentam os agentes. |
| Apify | [v2] Plataforma cloud de web scraping com rotação de IPs e resolução de captchas. |
| Financial Modeling Prep | [v2] API de dados financeiros alternativa a scraping direto de Bloomberg. |
| `chroma_vacuum_job.py` | [v3] Job Prefect semanal que remove chunks >90 dias do ChromaDB e preserva raw data no MinIO. |
| `qwen2.5:32b` | [v3] Modelo LLM de 32B parâmetros. Cabe em 32GB RAM. Recomendado para sumarização no Router Pattern. |

---

*Documento preparado por B2H4.ai · Projeto Nutri-Agent v3.0 FINAL · Março 2026 · Confidencial — uso interno*
