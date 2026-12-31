# Especificação Técnica (G2): Escolher o modelo de IA da ata por provedor (`escolher-modelo-ia`)

- **Slug:** `escolher-modelo-ia` · **Issue viva:** [#263](https://github.com/afcc2000/cras-atas/issues/263)
- **Intent (G1):** [`intent.md`](intent.md) ([PR #264](https://github.com/afcc2000/cras-atas/pull/264))
- **Base:** `sandbox/visual-liquid-glass` @ `d784b04c2d85b1a928853357e77d3b6c2e99202d` (não está em `main`)
- **ADR nova:** [ADR-0022](../../Docs/adr/0022-modelo-da-ata-escolhido-pelo-app.md) · **Relacionadas:** ADR-0012, ADR-0013, ADR-0015, ADR-0018, ADR-0021
- **Data:** 2026-12-31 · **Autor:** Arquiteto (Gate G2)

> **Premissas reversíveis, não decisões do André:** Q1, Q2 e Q3 do intent seguem as recomendações escritas nele. O André ainda não respondeu.
>
> **Só documento:** nenhum provedor real foi chamado e `auth.json` não foi lido. O que foi observado vem dos binários fixados (Claude Code `2.1.332`, Codex `0.180.0`), rodados com os argumentos do app contra um servidor local falso, com pasta de configuração temporária, chave fictícia e o resto da rede bloqueado. A única exceção é a comparação com conta logada: ela saiu do cache de modelos que o CLI guarda no PC.
>
> **Correção:** a primeira versão desta spec dizia que só um modelo do Codex recebia ferramenta. Estava errado: a sonda olhava só o campo `tools` do pedido. Ver [PA-1](#pontos-de-atenção).

## Resumo

- Em Ajustes, cada provedor ganha um seletor: **Padrão da conta** (inicial, comportamento de hoje) ou um modelo de uma **lista curta, presa à versão do CLI**.
- Cada ata nova de IA guarda o modelo **pedido** e, só no Claude, o nome que o CLI diz ter **enviado**. O `codex exec` não informa o modelo.
- Modelo indisponível: mensagem própria, transcrição salva, nenhuma ata com outro modelo, escolha mantida.
- **Achado que pede decisão, já vale para a #105:** no Codex `0.180.0`, **todo** modelo embutido recebe ferramentas com os argumentos do app, inclusive o padrão offline. O que segura é o app abortar a geração na primeira chamada ([PA-1](#pontos-de-atenção)).
- Uma conta logada pode oferecer lista diferente da embutida: a lista fixa pode conter nome que a conta não oferece ([Lista fixa × lista da conta](#lista-fixa--lista-da-conta)).

## Requisitos funcionais

| RF | Requisito | Rastreabilidade no intent |
| --- | --- | --- |
| **RF-01** | Claude e ChatGPT têm escolha própria de modelo, com **Padrão da conta** como valor inicial. Com ele o app não passa `--model`. | Escopo: "Escolha por provedor" e "Padrão da conta"; CA-MOD-01 |
| **RF-02** | As opções vêm só da lista curta da seção [Origem da lista](#origem-da-lista-de-modelos). Não há campo de texto livre, preço, limite nem promessa de que a assinatura libera o modelo. | Premissas: "A lista oferecida não será inventada"; Fora de escopo: "nomes inventados"; Riscos: "Catálogo incerto" |
| **RF-03** | A escolha é salva no PC, sobrevive a recarregar e reiniciar, vale para as **próximas** gerações (processar, gerar, regenerar e testar conexão) e não altera atas. | Resultado esperado: "A escolha vale para as próximas atas"; CA-MOD-02; Q3 |
| **RF-04** | O servidor só aceita nome da lista do provedor. Antes de virar argumento, todo nome (do app ou do `.env`) passa por validação de formato. | Escopo: "aplicado no servidor"; CA-MOD-08 |
| **RF-05** | Toda ata nova de IA grava o modelo pedido (`padrão da conta` ou nome) e, quando o CLI informa, o nome enviado. Edição e regravação de falantes não mudam o registro. | Escopo: "Registro e exibição em cada ata"; CA-MOD-03 |
| **RF-06** | A tela da reunião mostra provedor e modelo, no PC e no celular. Ata sem registro mostra **modelo não registrado**; nunca a escolha atual nem um modelo suposto. | Resultado esperado; CA-MOD-03, CA-MOD-05, CA-MOD-06 |
| **RF-07** | Modelo indisponível ou recusado gera mensagem própria em PT-BR, sugerindo outro modelo ou **Padrão da conta**. A transcrição é salva e ata existente não muda. | Escopo: "Modelo indisponível"; CA-MOD-04 |
| **RF-08** | Com modelo escolhido, ata escrita por outro modelo é descartada quando detectável. Sem nova tentativa automática e sem trocar a escolha. | CA-MOD-04; Q2 |
| **RF-09** | Trocar o modelo exige a mesma permissão de gerenciar a IA: PC sempre; celular só nas condições da D11. O servidor recusa. Sem permissão, o celular só lê. | Escopo: "Celular e permissão"; CA-MOD-06; Q1 |
| **RF-10** | O `.env` com modelo prevalece e a tela informa, sem mostrar o valor. A escolha no app nunca muda a disponibilidade do provedor. | Escopo: "Relação com o `.env`"; CA-MOD-07 |
| **RF-11** | Banco, API e exportação mudam só por adição; a versão anterior do app continua abrindo o banco; atas antigas não são reescritas. | Riscos: "Dado novo no banco local"; CA-MOD-05, CA-MOD-08 |
| **RF-12** | Atualizar `Docs/ATA-COM-IA.md`; manter opt-in, consentimento, aviso de envio, D14, rótulo experimental, login, ligar/desligar e edição. | Escopo: "Documentação" e "Preservar"; CA-MOD-08 |

## Requisitos não funcionais

**Desempenho**
- Ler e salvar a escolha é só SQLite; a lista é constante no código. Nenhuma chamada a mais ao CLI e nenhuma chamada ao modelo para montar a tela.
- O prazo (`CRAS_AI_TIMEOUT_SEC`) não muda. Modelo mais lento pode cair em `timeout`, já tratado.

**Segurança**
- Nome do modelo vai como item separado da lista de argumentos, sem shell. Formato aceito: `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}(\[1m\])?$` (nunca começa por `-`). Vale em `claude_call_args` e `codex_call_args`.
- Isolamento não afrouxa: nenhum argumento atual sai; modelo só entra na lista se, na sonda, não receber ferramenta (direta ou dentro do `exec`) que o padrão não receba. Isso **não** quer dizer que o padrão não receba ferramenta (PA-1). O leitor de eventos do Codex continua abortando todo item que não seja `reasoning` ou `agent_message`.
- A escrita exige `X-Cras-Local`, sessão pareada, HTTPS, mesma origem e o limite de frequência já existentes para o celular. O corpo recusado não é ecoado.

**LGPD**
- Nenhum dado novo da reunião sai do PC, nenhum destino novo, nenhum consentimento novo: o mesmo texto vai ao mesmo provedor.
- O nome do modelo é metadado local, sem credencial. O valor do `.env` não aparece em Ajustes, erro ou log.
- Excluir a reunião apaga os campos novos junto com a ata.

**Observabilidade (inclui LLM)**
- Log **sem nome de modelo**. `model` já está em `SAFE_FIELDS` (`logging_utils.py`), então a regra é não passar modelo de IA nesse campo.
- Campos novos em `SAFE_FIELDS`: `model_source` (`default` | `app` | `env`) e `model_unavailable` (booleano). Evento `ai_model_changed` com `provider`, `origin` e `model_source`.
- Nunca logar prompt, resposta, erro bruto, caminho do CLI ou token (como hoje).

## Design

### Origem da lista de modelos

| Provedor | Opções além de **Padrão da conta** | Vale para | Fonte |
| --- | --- | --- | --- |
| Claude | `opus`, `sonnet`, `haiku` (apelidos do CLI) | Claude Code `2.1.332` | `claude --help` do binário, opção `--model`; [CLI reference](https://code.claude.com/docs/en/cli-reference); [Model configuration](https://code.claude.com/docs/en/model-config) |
| ChatGPT | `gpt-6.3-astra`, `gpt-6.2-sol`, `gpt-6.2-astra`, `gpt-6.1-terra`, `gpt-6.1-sol`, `gpt-6-astra`, `gpt-6-sol`, `gpt-6-luna`, `gpt-5.6-sol`, `gpt-5.6-terra` | Codex `0.180.0` | Catálogo do próprio binário: `codex debug models --bundled` e `model/list` do `app-server` (12 visíveis; `gpt-5.5` e `gpt-5.6-luna` fora pela regra de ferramentas, PA-1); `codex exec --help`; [App server](https://learn.chatgpt.com/docs/app-server) |

Regras:
- A lista é uma constante do código, ao lado dos perfis, presa à **versão exata**. Ela só recorta o que o CLI oficial publica; não acrescenta nome.
- Há opções só com o provedor em `experimental` (hoje o único estado utilizável). Fora disso: só **Padrão da conta**. O estado `ready` define a lista dele na M1.
- Atualizar o CLI já desliga o teste daquele provedor (D10); a nova evidência revisa também a lista.
- Testes injetam listas fictícias (`modelo-ficticio-a`).

**Confirmado** (leitura em 2026-12-31):
- Claude: `--model` aceita apelido (`fable`, `opus`, `sonnet`, entre outros) ou nome completo; não há comando que liste modelos. Os apelidos "update over time".
- Claude `2.1.332`, na sonda: `opus` → `claude-opus-5-5`, `sonnet` → `claude-sonnet-5-5`, `haiku` → `claude-haiku-5-5`. A documentação atual pede CLI `2.1.354` ou mais novo para Opus 5.6 e Sonnet 5.6.
- Codex: `-m, --model` no `codex exec --help`; o `app-server` tem `model/list` (o `app-server` é marcado como experimental).
- Codex: `model/list` sem login devolve o catálogo embutido no binário.
- Codex: uma conta logada pode oferecer lista diferente da embutida (cache de modelos do CLI, lido no PC sem chamar modelo). Nesse cache, os campos que definem ferramentas nos modelos em comum eram iguais aos embutidos; isso não vale para outra conta nem para depois.
- A [documentação da OpenAI](https://learn.chatgpt.com/docs/models) (lida só em resumo, não literal) diz que modelos visíveis dependem de plano, workspace e liberação.

**Não confirmado** (não prometer na tela):
- Se cada assinatura libera cada nome da lista.
- Se o `model/list` com conta logada devolve a mesma lista do cache.
- O que o `codex exec` faz com um nome da lista que a conta não oferece: recusa do servidor ou aviso de metadados ausentes.
- Qual modelo é o padrão de uma conta logada. A ordem de prioridade do cache não prova.
- Se os apelidos do Claude resolvem para os mesmos nomes numa conta de assinatura (a sonda usou chave fictícia).
- O texto real de recusa de um modelo pela assinatura do ChatGPT.

Texto na tela, sob o seletor: "Nomes publicados pelo programa oficial. Sua conta ou assinatura pode não oferecer todos. O consumo da conta muda conforme o modelo."

### Lista fixa × lista da conta

A lista do ChatGPT pode conter nome que a conta do dono não oferece. Três saídas:

| Saída | O que muda | Custo |
| --- | --- | --- |
| **(a) Lista fixa** (proposta) | Nada é consultado. O nome que a conta não oferece falha na geração: mensagem de modelo indisponível, transcrição salva, escolha mantida | O dono descobre tentando |
| (b) Lista fixa cruzada com o `model/list` da conta | Esconde o que a conta não oferece; nunca acrescenta nome | Método novo na lista fechada do `app-server`, que hoje é o controle de isolamento dele; consulta à conta para montar a tela; não confirmado que responde como o cache |
| (c) Ler o `models_cache.json` do CLI | Mesmo efeito, sem processo novo | Formato interno, sem contrato, dentro da pasta onde fica a credencial; o app não lê arquivos ali |

Proposta: **(a)**, com o aviso na tela. (b) só com emenda deste G2 e nova conferência do `app-server`. (c) não é recomendada. O André pode escolher (b).

### Modelo efetivo: o que dá para ler

| Provedor | Saída do CLI | O que a ata grava |
| --- | --- | --- |
| Claude | `--output-format json` traz `modelUsage`; a chave é o **nome que o CLI enviou**, não um recibo do servidor (na sonda, o servidor respondeu outro nome e a chave não mudou). A documentação manda ler o modelo desse campo. | Pedido + `model_reported`, quando há **uma** chave válida |
| ChatGPT | Nenhum evento do `codex exec --json` traz o modelo. | Só o pedido. Padrão da conta fica sem nome |
| `openai_compatible` | Fora do CLI. | Pedido (`CRAS_LLM_MODEL`) |

### Modelo escolhido sem troca automática

- **Claude:** o CLI pode trocar de modelo quando a API recusa o pedido. Com modelo escolhido (app ou `.env`), o processo filho recebe `CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK=1` ([Model configuration](https://code.claude.com/docs/en/model-config)). Em Padrão da conta, nada muda.
- **Claude, conferência:** pedido `opus`, `sonnet` ou `haiku` e alguma chave de `modelUsage` que não comece por `claude-<apelido>-` → a resposta é descartada como modelo indisponível.
- **ChatGPT:** o aviso `model rerouted:` já aborta a geração hoje; passa a ser classificado como modelo indisponível quando há modelo escolhido.

### Como reconhecer modelo indisponível

Não há estado novo em `AIStatus` (a versão anterior quebraria ao ler o banco). É `unavailable` mais um sinal `model_unavailable`.

| Provedor | Sinal | Base |
| --- | --- | --- |
| Claude | `There's an issue with the selected model (` | Visto na sonda (404) e no binário |
| Claude | `is not available with the Claude Pro plan` | Só no binário; não reproduzido |
| ChatGPT | Item `error` com ``Model metadata for `<pedido>` not found``, ou `model rerouted:` | Visto na sonda. Hoje o vigia aborta esse item como `refused`; passa a classificá-lo como modelo indisponível, **ainda abortando** |
| Ambos | Falha que seria `unavailable`, com modelo escolhido, cuja mensagem cita o nome pedido | Regra própria. Na sonda o Codex repassa a mensagem do servidor (`unexpected status 404 … model: …`, texto do servidor falso); que o texto real cite o nome não está confirmado |

- Login, limite de uso, rede e prazo mantêm os códigos atuais e têm prioridade.
- Falha genérica `unavailable` com modelo escolhido acrescenta: "Se continuar, escolha outro modelo ou Padrão da conta."
- Resultado com `model_unavailable` **não** grava status do provedor (a conta continua conectada).

Mensagens:

| Caso | Texto |
| --- | --- |
| Nome escolhido | "O modelo {modelo} não está disponível para esta conta ou assinatura. Escolha outro modelo ou Padrão da conta em Ajustes." |
| Padrão da conta | "O modelo padrão desta conta não está disponível. Escolha um modelo em Ajustes." |
| Vindo do `.env` | "O modelo definido no arquivo de configuração do PC não está disponível para esta conta ou assinatura." |

Na tela da reunião, soma-se o que já é dito hoje: a transcrição foi salva, ou a ata anterior continua.

### `.env` e teste experimental

| Situação | Comportamento |
| --- | --- |
| Variável de modelo vazia | Vale a escolha do app |
| Variável preenchida, provedor `ready` (futuro) | Vale o `.env`; seletor travado com "Definido no arquivo de configuração do PC"; `PUT` responde `409 ai_managed_by_env` |
| Variável preenchida, `CRAS_AI_EXPERIMENTAL=true` | Como hoje (D10): o provedor fica indisponível. A tela diz: "Definido no arquivo de configuração do PC. No teste experimental, deixe a variável do modelo vazia." (PA-2) |
| `CRAS_MINUTES_PROVIDER` fixa o motor | Como hoje: aba gerenciada pelo `.env`; sem seletor |
| Escolha no app, experimental | `resolve_profiles` não a lê: o provedor continua `experimental` e o app passa `--model` |

A última linha **revê** a frase da D10 "Modelo padrão quer dizer que o app não passa `--model`": o app só passa nomes da lista, cujas ferramentas a sonda conferiu um a um, e a qualidade já é declarada como não avaliada. A condição sobre o `.env` e o hash do `ata.md` não mudam.

### Componentes e fluxo

| Componente | Mudança |
| --- | --- |
| `services/ai/contracts.py` | Lista por provedor e versão; `ConnectorError` ganha `model_unavailable` (aditivo ao contrato travado) |
| `services/ai/connector.py` | Validação de formato; variável de sem-fallback; leitura de `modelUsage`; classificação, incluindo os dois avisos de modelo no vigia do Codex. `complete` continua devolvendo `str`; o nome enviado sai por atributo do conector |
| `services/ai/runtime.py` | Resolve o modelo de cada chamada (`.env` → escolha do app → nenhum) e devolve pedido e nome enviado junto do resultado |
| `services/worker.py`, `routes/meetings.py`, `db.py`, `schemas.py` | Gravam e devolvem os campos novos |
| `routes/ai.py`, `services/ai/settings.py` | Rota de escolha e campos no estado |
| `frontend` (`index.html`, `views.js`, `app.js`, `ai-text.js`) | Seletor, rótulo e mensagens; cache do PWA sobe |

```mermaid
sequenceDiagram
    participant U as Tela
    participant A as API
    participant R as Runtime
    participant C as CLI oficial
    U->>A: PUT /ai/{provider}/model
    A->>A: permissão, formato, lista
    A-->>U: estado com a escolha
    U->>A: processar ou gerar ata
    A->>R: gerar
    R->>R: modelo = .env, escolha ou nenhum
    R->>C: argumentos atuais + --model se houver
    C-->>R: resposta (Claude: modelUsage)
    R-->>A: ata + pedido + enviado, ou modelo indisponível
```

- A escolha é lida no **início** da geração. Trocar durante uma chamada só afeta a próxima.
- Trocar o modelo não encerra chamadas, não muda o provedor ligado e não pede novo aceite. Desligar e sair da conta não apagam a escolha.
- Modelo salvo que saiu da lista, ou editado à mão no banco: não cai em silêncio no padrão; é modelo indisponível.

### Contratos de API (tudo aditivo)

| Rota | Mudança |
| --- | --- |
| `GET /api/v1/ai` | Em cada `providers[]`: `model: string \| null` (escolha do app; `null` = padrão), `model_options: string[]` (vazio = só padrão), `model_managed_by_env: bool`. Nunca o valor do `.env` |
| `PUT /api/v1/ai/{provider}/model` (nova) | Corpo `{"model": "opus"}` ou `{"model": null}`. Devolve o estado, como `PUT /active` |
| `POST …/check`, `POST …/test` | Mesmos campos novos do provedor; `test` usa o modelo escolhido e pode trazer `model_unavailable: string \| null` |
| Regenerar e detalhe da reunião | `model_unavailable: string \| null` (nome ou `"default"`) |
| `MinutesOut` | `model_requested: string \| null`, `model_reported: string \| null` |

Ordem das recusas do `PUT`: `403 ai_pc_only` (mesmo motivo de `routes/ai.py`), `429` (celular), `400` corpo inválido, `409 ai_managed_by_env`, `409 ai_not_available` (só para nome, não para `null`), `400 ai_model_invalid` (**código novo**: "Este modelo não está na lista. Atualize a tela.").

### Modelo de dados

```sql
CREATE TABLE IF NOT EXISTS ai_model_choice (
    provider   TEXT PRIMARY KEY,   -- 'claude' | 'chatgpt'
    model      TEXT NOT NULL,      -- sem linha = padrão da conta
    updated_at TEXT NOT NULL
);
ALTER TABLE minutes  ADD COLUMN model_requested TEXT;  -- NULL = não registrado; 'default' ou nome
ALTER TABLE minutes  ADD COLUMN model_reported  TEXT;
ALTER TABLE minutes  ADD COLUMN model_stamp     TEXT;  -- updated_at do registro
ALTER TABLE meetings ADD COLUMN minutes_skip_model TEXT;
```

- Migração no padrão do `init_db`: cada `ALTER TABLE` protegido por `PRAGMA table_info`; nada é reescrito.
- **Volta de versão:** a versão anterior ignora a tabela e as colunas. Como ela regrava a ata sem tocar nas colunas novas, o registro antigo ficaria colado numa ata nova. Por isso o modelo só é exibido se `model_stamp = updated_at`. A versão nova mantém o selo ao editar ou renomear falantes. Efeito aceito: ata editada **na versão anterior** passa a mostrar "modelo não registrado".
- `minutes_skip_model` só é lido com `minutes_skip_reason = 'unavailable'`. Borda aceita: falha genérica gravada pela versão anterior sobre um registro antigo pode citar o modelo antigo até a próxima geração.

### Rótulo da ata

| Registro | Texto (sufixos atuais de teste e de edição continuam) |
| --- | --- |
| `model_reported` presente | "Gerada por Claude · claude-opus-5-5" |
| Pedido `default`, sem nome | "Gerada por ChatGPT · padrão da conta" |
| Pedido com nome, sem `model_reported` | "Gerada por ChatGPT · gpt-6-sol" |
| Sem registro (ata antiga ou selo diferente) | "… · modelo não registrado" |
| Ata antiga local, sem IA | "Gerada no PC" (sem texto de modelo) |

A exportação (Markdown e JSON) **não muda**: os campos novos entram na lista de exclusão do JSON.

## Decisões e alternativas descartadas

As decisões de arquitetura estão na [ADR-0022](../../Docs/adr/0022-modelo-da-ata-escolhido-pelo-app.md).

| Decisão | Alternativas descartadas |
| --- | --- |
| Lista curta por versão exata | Cruzar com o `model/list` da conta (método novo no `app-server`; fica como opção do André); ler o `models_cache.json` (formato interno); ler `codex debug models` em execução; oferecer os 12 nomes |
| Sem texto livre | Campo livre: nome desconhecido aborta no Codex e abre entrada arbitrária para o argv |
| Claude por apelido | Nomes completos fixados (catálogo próprio); `fable`, `best`, `opusplan`, `[1m]` (PA-3) |
| Sem estado `AIStatus` novo | `model_unavailable` como estado: quebra a volta de versão |
| Selo `model_stamp` | Gatilho no SQLite; ignorar a volta de versão |
| Guardar pedido e enviado | Só o pedido (perde o nome no Padrão do Claude); só o enviado (ChatGPT fica vazio) |

## Cobertura dos critérios de aceite

Tudo com CLI falso e dados fictícios.

| CA | RF | Como se prova |
| --- | --- | --- |
| CA-MOD-01 | RF-01, RF-05 | Sem escolha: argumentos iguais aos de hoje, sem `--model`; rótulo "padrão da conta", ou o nome quando o falso devolve `modelUsage` |
| CA-MOD-02 | RF-01, RF-03 | Escolher só no Claude; reabrir o app; `--model` certo; ChatGPT intacto; voltar ao padrão remove `--model` |
| CA-MOD-03 | RF-05, RF-06 | Gerar, trocar a escolha, editar e renomear falante: rótulo da ata não muda; sufixos presentes |
| CA-MOD-04 | RF-07, RF-08 | Falso devolve cada sinal, inclusive o aviso de metadados antes do turno: mensagem (não `refused`), transcrição salva, ata anterior intacta, **uma** chamada, escolha mantida, status do provedor inalterado. Item de ferramenta continua `refused` |
| CA-MOD-05 | RF-06, RF-11 | Banco criado pelo esquema anterior: conteúdo idêntico e "modelo não registrado"; regravação simulada da versão anterior também |
| CA-MOD-06 | RF-09 | Matriz de `routes/ai.py` para o `PUT`: PC aceita; celular sem a flag, HTTP, outra origem e sem token recusados; `GET` mostra a escolha |
| CA-MOD-07 | RF-10 | Experimental + variáveis vazias + escolha: segue `experimental`. Com variável: travado, texto certo, `PUT` recusado |
| CA-MOD-08 | RF-04, RF-11, RF-12 | Nomes hostis (`-x`, espaço, quebra de linha, 65 caracteres) recusados; logs sem nome de modelo; exportação e suítes atuais verdes; guia atualizado |

## Pontos de atenção

- **PA-1. No Codex `0.180.0`, todo modelo recebe ferramentas (afeta a #105, hoje). Aberta, sem decisão.**
  - **Política.** A spec da #105 diz "sem ferramentas, sem MCP, sem disco" (D4) e que, se o teste mostrar que o modelo ainda alcança leitura de disco, o ChatGPT **não é oferecido** (D2, CA-ATA-10).
  - **Observado**, com os argumentos do app e um modelo falso pedindo as ferramentas:
    - Os 12 modelos embutidos e o padrão offline recebem ferramentas. Na maioria: `exec` (roda JavaScript que chama, entre outras, `apply_patch` e a leitura de recursos MCP), subagentes, mensagens e espera. Não há shell.
    - Nenhuma destas opções tirou o `exec` nem os subagentes: `features.goals`, `sleep_tool`, `unified_exec`, `code_mode_host`, `multi_agent_v2`, `tool_suggest` e `tool_search` em `false`, testadas no padrão (além das que o app já passa).
    - `--sandbox read-only` recusou as escritas testadas.
    - **Leitura parcial de disco:** o erro do `apply_patch` distingue, fora do diretório da chamada, arquivo que não existe, linha que não está nele e linha que está. Quem controlar o modelo testa palpites sobre arquivos do usuário.
    - **Barreira do app:** toda chamada testada gerou item de ferramenta, que o vigia recusa. No caminho de geração do conector (mesmos argumentos, vigia e encerramento), 10 de 10 gerações via `exec` terminaram em `refused` e o resultado da ferramenta **não** chegou a sair para o servidor. É uma corrida entre o CLI e o encerramento do processo, não uma garantia. Parte das chamadas só gera o evento depois de executada.
    - A ata de uma geração abortada é descartada: quem falou na reunião não recebe o resultado.
  - **O que o fato da lista da conta reduz:** pouco. Ele mostra que a sonda offline não prevê o padrão de uma conta. Como todos os embutidos recebem ferramenta, descobrir qual é o padrão deixou de decidir a questão.
  - **Continua em aberto:** se a barreira de abortar basta para a D2 e a CA-ATA-10; o que acontece com conta real; se existe forma suportada de tirar as ferramentas.
  - **Opções** (decisão do André; o Arquiteto não afrouxa a regra sozinho): (a) aceitar a barreira de abortar, com o resíduo acima escrito numa ADR e a D4 da #105 corrigida; (b) aplicar a D2 ao pé da letra e não oferecer o ChatGPT até tirar as ferramentas; (c) investigar antes outra forma de desligá-las. Recomendo (b) enquanto não houver decisão, e (c) em paralelo.
  - **Nesta feature:** a escolha não amplia as ferramentas. `gpt-5.5` (recebe `tool_search` e `apply_patch` diretos) e `gpt-5.6-luna` (recebe outra família de subagentes dentro do `exec`) ficam fora. Se o André escolher (b), o seletor do ChatGPT espera junto; o do Claude não depende disto.
- **PA-2. `.env` com modelo desliga o teste experimental.** O CA-MOD-07 diz que o valor "prevalece"; a D10 torna o provedor indisponível com a variável preenchida. Premissa: manter a D10 e avisar na tela. Alternativa: aceitar o modelo do `.env` no experimental, o que amplia o que a D10 liberou (inclusive os dois que ficaram fora da lista).
- **PA-3. `fable` pode cobrar créditos sem perguntar.** A documentação diz que, com `-p`, um pedido Fable que cairia em créditos é cobrado sem pergunta. Fica fora até o André pedir.
- **PA-4. "O valor nunca sai em tela" × "mostrar o modelo usado".** `config.py` promete não mostrar o modelo do `.env`; o CA-MOD-03 manda mostrar o modelo de cada ata, que pode ser o mesmo. Premissa: a ata mostra; Ajustes não mostra o valor do `.env`; o comentário do código é ajustado. Alternativa: mostrar "definido no PC" na ata, com perda de rastreabilidade.
- **PA-5. Lista curta × "catálogo próprio" fora de escopo.** O intent permite "catálogo curto documentado" nas premissas e exclui "catálogo próprio" no fora de escopo. A lista aqui só recorta nomes publicados pelo CLI e pode divergir da conta: ver [Lista fixa × lista da conta](#lista-fixa--lista-da-conta). Aberta.
- **PA-6. CLI fixado não alcança os modelos mais novos do Claude.** Os apelidos resolvem para a geração 5.5 em `2.1.332`. Subir a versão é outra mudança, com nova evidência (D10).
- **PA-7. Nada foi validado com conta real.** Antes de dar a feature por aceita, o André confere no PC, com transcrição fictícia: cada opção que for usar, o nome mostrado na ata e o texto de uma recusa. Se a recusa real não for reconhecida, a mensagem cai na genérica com a sugestão de trocar o modelo.
- **Riscos:** consumo da conta muda com o modelo; modelo menor pode recusar uma transcrição longa (não verificado) ou escrever ata pior, e não há avaliação por modelo; uma chave extra legítima em `modelUsage` faria descartar ata com apelido escolhido (não visto na sonda, a saída é Padrão da conta); configurações gerenciadas da máquina podem remapear apelidos.
- **Dependências:** `sandbox/visual-liquid-glass` e a #105; as versões fixadas dos CLIs; `Docs/STATE.md` também muda no PR #262.

## Perguntas abertas do intent

| Pergunta | Situação |
| --- | --- |
| Q1. Quem pode trocar o modelo? | **Carregada adiante** como premissa: PC sempre; celular só com `CRAS_AI_REMOTE_CONTROL=true` e HTTPS. Sem resposta do André |
| Q2. E se o modelo não estiver disponível? | **Carregada adiante:** não trocar sozinho. Sem resposta do André |
| Q3. Vale só para as próximas atas, por provedor? | **Carregada adiante:** sim. Sem resposta do André |
| Q4 (nova). Oferecer `fable`? | Premissa: não (PA-3) |
| Q5 (nova). Ata pode mostrar o modelo que veio do `.env`? | Premissa: sim (PA-4) |

## Risco

**Alto.** Migração no banco local, escrita liberada ao celular pareado, escolha do usuário que vira argumento de processo e mudança no caminho que chama o provedor com dado de reunião. Esta feature não manda dado novo para fora do PC. O isolamento do Codex, que já existe na #105, é mais fraco do que o escrito (PA-1).

## Esforço

**3** de 5. Uma rota, uma tabela e quatro colunas, ajustes no conector e um seletor; o trabalho maior está na classificação dos erros e nos testes de volta de versão. WSJF do intent mantido: **3.00**.
