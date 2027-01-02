# Especificação Técnica (G2): Escolher o modelo de IA da ata (`escolher-modelo-ia`)

- **Slug:** `escolher-modelo-ia` · **Issue viva:** [#263](https://github.com/afcc2000/cras-atas/issues/263)
- **Intent (G1):** [`intent.md`](intent.md) ([PR #264](https://github.com/afcc2000/cras-atas/pull/264))
- **Base:** `sandbox/visual-liquid-glass` @ `789de9e84fdbe25f73d367d3817cfd6dd32e96ea` (não está em `main`)
- **ADR nova:** [ADR-0022](../../Docs/adr/0022-modelo-da-ata-escolhido-pelo-app.md) · **Relacionadas:** ADR-0012, ADR-0013, ADR-0015, ADR-0018, ADR-0021, ADR-0023
- **Data:** 2026-12-31 · **Autor:** Arquiteto (Gate G2)

> **Premissas reversíveis, não decisões do André:** Q1, Q2 e Q3 do intent seguem as recomendações escritas nele, e Q4 e Q5 são premissas desta spec. O André ainda não respondeu.
>
> **Só documento:** nenhum provedor real foi chamado e `auth.json` não foi lido. O que foi observado vem dos binários fixados (Claude Code `2.1.332`, Codex `0.180.0`), rodados com os argumentos do app contra um servidor local falso, com pasta de configuração temporária, credencial fictícia e o resto da rede bloqueado. A única exceção é a comparação com conta logada: ela saiu do cache de modelos que o CLI guarda no PC.
>
> **Correção:** a primeira versão desta spec dizia que só um modelo do Codex recebia ferramenta. Estava errado: a sonda olhava só o campo `tools` do pedido. Ver [PA-1](#pontos-de-atenção).
>
> **Emenda de 2027-01-01:** o dono decidiu a PA-1 (manter o ChatGPT com a barreira de abortar, [ADR-0024](../../Docs/adr/0024-chatgpt-mantido-com-ferramentas-e-aborto.md)). A etapa 2 continua fechada até o isolamento ser corrigido.
>
> **Emenda de 2027-01-02 (etapa 2):** sobre `sandbox/visual-liquid-glass` @ `304d07d`. Em 02/01, `@afcc2000` respondeu "Pode" a corrigir o isolamento do ChatGPT e, **depois**, abrir a lista **Modelo** no cartão dele. A correção está na [D15 da ata com IA](../ata-ia-assinatura/spec.md#d15-chatgpt-sem-ferramentas-emenda-g2-2027-01-02) ([ADR-0025](../../Docs/adr/0025-chatgpt-em-thread-isolada-do-app-server.md)); a [etapa 2](#etapa-2-chatgpt) está abaixo e o plano é o §12 do [plano da ata](../ata-ia-assinatura/plan.md). Onde o texto da etapa 1 diz que o ChatGPT não muda ou não tem seletor, vale para a etapa 1.

## Etapas

| Etapa | O que entrega | Situação |
| --- | --- | --- |
| **1. Claude** | Seletor **Padrão da conta**, `opus`, `sonnet`, `haiku`; registro e rótulo do modelo em cada ata, dos dois provedores e do serviço externo | Segue para o G3: `plan.md` e `spec-kit.yaml` |
| **2. ChatGPT** | Seletor do ChatGPT, com **Padrão da conta** | Definida pela emenda de 02/01/2027. Só entra **depois** da correção do isolamento (D15) integrada |

- A etapa 1 **não muda nada no caminho do ChatGPT**: argumentos, ambiente, leitor de eventos, classificação de erro, mensagens e cartão ficam como estão. O cartão não ganha seletor.
- A única novidade numa ata do ChatGPT é o registro local do que o app pediu, gravado depois da chamada.
- A etapa 1 não depende da PA-1 nem a decide.
- A etapa 2 só abre depois de corrigido o isolamento do Codex (D15, integrada). A emenda de 02/01 define a etapa; o G2 e o G3 dela são os do PR que traz a D15. Aprovar o G2 da etapa 1 não a aprovou.

## Resumo

- Em Ajustes, o cartão do Claude ganha um seletor: **Padrão da conta** (inicial, comportamento de hoje) ou um apelido de uma lista curta, presa à versão do CLI.
- Cada ata nova de IA guarda o modelo **pedido** e, só no Claude, o nome que o CLI diz ter **enviado**. O `codex exec` não informa o modelo, e a tela não afirma nenhum.
- Modelo do Claude indisponível: mensagem própria, transcrição salva, nenhuma ata com outro modelo, escolha mantida.
- **Achado que já vale para a #105:** no Codex `0.180.0`, **todo** modelo embutido recebe ferramentas com os argumentos do app, inclusive o padrão offline. O que segura é o app abortar a geração na primeira chamada. O dono decidiu manter assim na sandbox ([PA-1](#pontos-de-atenção)).

## Requisitos funcionais

| RF | Etapa | Requisito | Rastreabilidade no intent |
| --- | --- | --- | --- |
| **RF-01** | 1 Claude · 2 ChatGPT | Cada provedor tem escolha própria de modelo, com **Padrão da conta** como valor inicial. Com ele o app não passa `--model`. | Escopo: "Escolha por provedor" e "Padrão da conta"; CA-MOD-01 |
| **RF-02** | 1 · 2 | As opções vêm só de uma lista curta. Não há texto livre, preço, limite nem promessa de que a assinatura libera o modelo. | Premissas: "A lista oferecida não será inventada"; Fora de escopo: "nomes inventados"; Riscos: "Catálogo incerto" |
| **RF-03** | 1 · 2 | A escolha é salva no PC, sobrevive a recarregar e reiniciar, vale para as **próximas** gerações (processar, gerar, regenerar e testar conexão) e não altera atas. | Resultado esperado: "A escolha vale para as próximas atas"; CA-MOD-02; Q3 |
| **RF-04** | 1 · 2 | O servidor só aceita nome da lista do provedor. Todo nome que o app vai passar em `--model` (da escolha ou do `.env`) passa antes por validação de formato. | Escopo: "aplicado no servidor"; CA-MOD-08 |
| **RF-05** | 1 (todos) | Toda ata nova de IA grava o modelo pedido (`padrão da conta` ou nome) e, quando o CLI informa, o nome enviado. Edição e regravação de falantes não mudam o registro. | Escopo: "Registro e exibição em cada ata"; CA-MOD-03 |
| **RF-06** | 1 (todos) | A tela da reunião mostra provedor e modelo, no PC e no celular. Ata sem registro mostra **modelo não registrado**; nunca a escolha atual nem um modelo suposto. | Resultado esperado; CA-MOD-03, CA-MOD-05, CA-MOD-06 |
| **RF-07** | 1 Claude · 2 ChatGPT | Modelo indisponível ou recusado gera mensagem própria em PT-BR, sugerindo outro modelo ou **Padrão da conta**. A transcrição é salva e ata existente não muda. | Escopo: "Modelo indisponível"; CA-MOD-04 |
| **RF-08** | 1 Claude · 2 ChatGPT | Com modelo escolhido, ata escrita por outro modelo é descartada quando detectável. Sem nova tentativa automática e sem trocar a escolha. | CA-MOD-04; Q2 |
| **RF-09** | 1 | Trocar o modelo exige a mesma permissão de gerenciar a IA. O servidor recusa. Sem permissão, o celular só lê. Nenhuma outra rota aceita modelo. | Escopo: "Celular e permissão"; CA-MOD-06; Q1 |
| **RF-10** | 1 Claude · 2 ChatGPT | O `.env` com modelo prevalece e a tela informa, sem mostrar o valor. A escolha no app nunca muda a disponibilidade do provedor. | Escopo: "Relação com o `.env`"; CA-MOD-07 |
| **RF-11** | 1 | Banco, API e exportação mudam só por adição; a versão anterior do app continua abrindo o banco; atas antigas não são reescritas. | Riscos: "Dado novo no banco local"; CA-MOD-05, CA-MOD-08 |
| **RF-12** | 1 | Atualizar `Docs/ATA-COM-IA.md` e `Docs/PRIVACY.md`; manter opt-in, consentimento, aviso de envio, D14, rótulo experimental, login, ligar/desligar e edição. | Escopo: "Documentação" e "Preservar"; CA-MOD-08 |
| **RF-13** | 1 | O caminho do ChatGPT não muda: mesmos argumentos, ambiente, leitor de eventos, classificação, mensagens e cartão. | Escopo: "Preservar"; CA-MOD-08 |
| **RF-14** | 2 ChatGPT | A lista do ChatGPT só existe com o isolamento da D15 integrado. Escolha, permissão, controle pelo celular, registro na ata e modelo indisponível funcionam como no Claude. | Escopo: "Escolha por provedor", "Modelo indisponível" e "Celular e permissão"; CA-MOD-01, 02, 04, 06, 07 |

## Requisitos não funcionais

**Desempenho**
- Ler e salvar a escolha é só SQLite; a lista é constante no código. Nenhuma chamada a mais ao CLI e nenhuma chamada ao modelo para montar a tela.
- O prazo (`CRAS_AI_TIMEOUT_SEC`) não muda. Modelo mais lento pode cair em `timeout`, já tratado.

**Segurança**
- O nome do modelo vai como item separado da lista de argumentos, sem shell. Formato aceito, conferido sobre o texto **inteiro** (`fullmatch`): `[A-Za-z0-9][A-Za-z0-9._-]{0,63}(\[1m\])?`. Nunca começa por `-`, nunca tem espaço, quebra de linha nem caractere de `cmd`.
- O isolamento não afrouxa: nenhum argumento atual sai; o único argumento novo é `--model`. Na sonda, os três apelidos recebem as mesmas duas ferramentas do padrão.
- A escrita usa a checagem que já existe para gerenciar a IA: PC; ou celular com o controle ligado, sessão pareada, HTTPS, mesma origem, `X-Cras-Local` e o limite de frequência. O corpo recusado não é ecoado.
- Gerar, regenerar e processar não recebem modelo no pedido. Editar a ata recusa campo extra, como hoje. A resposta do modelo não consegue preencher os campos de registro.

**LGPD**
- Nenhum dado novo da reunião sai do PC, nenhum destino novo, nenhum consentimento novo: o mesmo texto vai ao mesmo provedor.
- O nome do modelo é metadado local, sem credencial. O valor do `.env` não aparece em Ajustes, erro nem log.
- Um valor que pareça caminho de arquivo (possível no serviço externo) não é gravado nem mostrado.
- Excluir a reunião apaga os campos novos junto com a ata.

**Observabilidade (inclui LLM)**
- Log **sem nome de modelo**. `model` já está em `SAFE_FIELDS` (`logging_utils.py`), então a regra é não passar modelo de IA nesse campo.
- Campos novos em `SAFE_FIELDS`: `model_source` (`default` | `app` | `env`) e `model_unavailable` (booleano). Evento `ai_model_changed` com `provider`, `origin` e `model_source`.
- Nunca logar prompt, resposta, erro bruto, caminho do CLI ou token (como hoje).

## Design

### Origem da lista de modelos (etapa 1)

| Provedor | Opções além de **Padrão da conta** | Vale para | Fonte |
| --- | --- | --- | --- |
| Claude | `opus`, `sonnet`, `haiku` (apelidos do CLI) | Claude Code `2.1.332` | `claude --help` do binário, opção `--model`; [CLI reference](https://code.claude.com/docs/en/cli-reference); [Model configuration](https://code.claude.com/docs/en/model-config) |
| ChatGPT | nenhuma na etapa 1; na etapa 2, os 12 modelos listados no catálogo embutido | Codex `0.180.0` | ver [etapa 2](#etapa-2-chatgpt) |

Regras:
- A lista é uma constante do código, presa à **versão exata**. Ela só recorta o que o CLI oficial publica; não acrescenta nome.
- Há opções só com o provedor em `experimental` (hoje o único estado utilizável). Fora disso: só **Padrão da conta**. O estado `ready` define a lista dele na M1.
- Atualizar o CLI já desliga o teste daquele provedor (D10); a nova evidência revisa também a lista.
- Testes injetam listas fictícias (`modelo-ficticio-a`).

**Confirmado** (leitura e sonda em 2026-12-31):
- `--model` aceita apelido (`fable`, `opus`, `sonnet`, entre outros) ou nome completo; não há comando que liste modelos. Os apelidos "update over time".
- Em `2.1.332`: `opus` → `claude-opus-5-5`, `sonnet` → `claude-sonnet-5-5`, `haiku` → `claude-haiku-5-5`. A documentação atual pede CLI `2.1.354` ou mais novo para Opus 5.6 e Sonnet 5.6.
- Com os argumentos do app, o pedido leva `StructuredOutput` e `DeferredToolPlaceholder` no padrão e nos três apelidos.
- O binário tem a mensagem `There's an issue with the selected model (` (vista na sonda), a mensagem `is not available with the Claude Pro plan` (não reproduzida) e a variável `CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK`, que desliga trocas automáticas de modelo.
- Na sonda, com chave fictícia e com login `claude.ai` fictício, respondendo 404 ou 403 ao modelo pedido, o CLI **não** trocou de modelo, com ou sem a variável.

**Não confirmado** (não prometer na tela):
- Se cada assinatura libera cada apelido, e a que nome cada um resolve numa conta real.
- O texto real de recusa de um modelo pela assinatura.
- Se o CLI troca de modelo num caso que a sonda não provocou.

Texto na tela, sob o seletor: "Nomes publicados pelo programa oficial. Sua conta ou assinatura pode não oferecer todos. O consumo da conta muda conforme o modelo."

### Modelo efetivo: o que dá para ler

| Provedor | Saída do CLI | O que a ata grava |
| --- | --- | --- |
| Claude | `--output-format json` traz `modelUsage`; a chave é o **nome que o CLI enviou**, não um recibo do servidor (na sonda, o servidor respondeu outro nome e a chave não mudou). | Pedido + `model_reported` |
| ChatGPT | Nenhum evento do `codex exec --json` traz o modelo. | Só o pedido: `padrão da conta`, ou o nome do `.env` |
| `openai_compatible` | Fora do CLI. | Só o pedido (`CRAS_LLM_MODEL`) |

`model_reported` no Claude: com apelido pedido, a chave daquela família quando há exatamente uma; em **Padrão da conta** ou com nome completo no `.env`, a chave quando há exatamente uma. Nos outros casos fica vazio.

### Modelo escolhido sem troca automática (Claude)

- Com modelo escolhido (app ou `.env`), o processo filho recebe `CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK=1`. Em **Padrão da conta**, o ambiente não muda.
- Conferência: pedido `opus`, `sonnet` ou `haiku`, `modelUsage` com chaves e **nenhuma** começando por `claude-<apelido>-` → a resposta é descartada como modelo indisponível. Uma chave a mais, de outra família, não descarta.

### Como reconhecer modelo indisponível (Claude)

Não há estado novo em `AIStatus` (a versão anterior quebraria ao ler o banco). É `unavailable` mais um sinal `model_unavailable`.

| Sinal | Base |
| --- | --- |
| Falha que seria `unavailable` com `There's an issue with the selected model (` | Visto na sonda (404) e no binário |
| Falha com `is not available with the Claude Pro plan` (ver exceção abaixo) | Só no binário; não reproduzido |
| Resposta de outra família ([conferência](#modelo-escolhido-sem-troca-automática-claude)) | Regra própria |
| Modelo salvo que não está na lista desta versão, ou nome do `.env` fora do formato | Regra própria; o CLI não é chamado para gerar |

- Login, limite de uso, rede e prazo mantêm os códigos atuais e têm prioridade.
- **Exceção:** a mensagem do plano Pro é reconhecida **antes** da classificação. Uma das duas redações do binário pede "sign out and sign in again", e o classificador de hoje a lê como `session_expired`.
- Outra falha `unavailable` com modelo escolhido no app acrescenta na tela: "Se continuar, escolha outro modelo ou Padrão da conta."
- Resultado com `model_unavailable` **não** grava status do provedor (a conta continua conectada).

| Caso | Texto |
| --- | --- |
| Nome escolhido no app | "O modelo {modelo} não está disponível para esta conta ou assinatura. Escolha outro modelo ou Padrão da conta em Ajustes." |
| Padrão da conta | "O modelo padrão desta conta não está disponível. Escolha um modelo em Ajustes." |
| Vindo do `.env` | "O modelo definido no arquivo de configuração do PC não está disponível para esta conta ou assinatura." |

Na tela da reunião, soma-se o que já é dito hoje: a transcrição foi salva, ou a ata anterior continua.

### `.env` e teste experimental (Claude)

| Situação | Comportamento |
| --- | --- |
| `CRAS_AI_CLAUDE_MODEL` vazia | Vale a escolha do app |
| Variável preenchida, provedor `ready` (futuro) | Vale o `.env`; seletor some e a tela diz "Definido no arquivo de configuração do PC."; `PUT` responde `409 ai_managed_by_env` |
| Variável preenchida, `CRAS_AI_EXPERIMENTAL=true` | Como hoje (D10): o provedor fica indisponível. A tela diz: "Definido no arquivo de configuração do PC. No teste experimental, deixe a variável do modelo vazia." (PA-2) |
| `CRAS_MINUTES_PROVIDER` fixa o motor | Como hoje: aba gerenciada pelo `.env`; sem seletor; `PUT` responde `409 ai_managed_by_env` |
| Escolha no app, experimental | `resolve_profiles` não a lê: o provedor continua `experimental` e o app passa `--model` |

A última linha **revê**, para o Claude, a frase da D10 "Modelo padrão quer dizer que o app não passa `--model`": o app só passa os três apelidos, cujas ferramentas a sonda conferiu, e a qualidade já é declarada como não avaliada. A condição sobre o `.env` e o hash do `ata.md` não mudam.

Hoje não há ninguém usando modelo do `.env`: os dois provedores só funcionam em `experimental`, que exige a variável vazia. A validação de formato não quebra configuração em uso.

### Componentes e fluxo (etapa 1)

| Componente | Mudança |
| --- | --- |
| `services/ai/contracts.py` | Lista por provedor e versão; formato do nome; `ConnectorError` ganha `model_unavailable` (aditivo ao contrato travado) |
| `services/ai/connector.py` | Só no Claude: validação, variável de sem-troca, leitura de `modelUsage`, sinais. `complete` continua devolvendo `str`; o nome enviado sai por atributo do conector |
| `services/ai/runtime.py` | Resolve o modelo de cada chamada (`.env` → escolha do app → nenhum) e devolve pedido e nome enviado junto do resultado |
| `services/worker.py`, `services/minutes.py`, `routes/meetings.py`, `db.py`, `schemas.py`, `services/export.py` | Gravam e devolvem os campos novos |
| `routes/ai.py`, `services/ai/settings.py` | Rota de escolha e campos no estado |
| `frontend` (`ai-settings.js`, `ai-text.js`, `views.js`, `app.js`, `api.js`, `sw.js`) | Seletor, rótulo e mensagens; cache do PWA sobe |

```mermaid
sequenceDiagram
    participant U as Tela
    participant A as API
    participant R as Runtime
    participant C as Claude Code
    U->>A: PUT /ai/claude/model
    A->>A: permissão, corpo, .env, lista
    A-->>U: estado com a escolha
    U->>A: processar ou gerar ata
    A->>R: gerar
    R->>R: modelo = .env, escolha ou nenhum
    R->>C: argumentos atuais + --model se houver
    C-->>R: resposta com modelUsage
    R-->>A: ata + pedido + enviado, ou modelo indisponível
```

- A escolha é lida no **início** da geração. Trocar durante uma chamada só afeta a próxima.
- Trocar o modelo não encerra chamadas, não muda o provedor ligado e não pede novo aceite. Desligar e sair da conta não apagam a escolha.
- Modelo salvo que saiu da lista, ou editado à mão no banco: não cai em silêncio no padrão; é modelo indisponível.

### Contratos de API (tudo aditivo)

| Rota | Mudança |
| --- | --- |
| `GET /api/v1/ai` | Em cada `providers[]`: `model: string \| null` (escolha do app; `null` = padrão), `model_options: string[]` (vazio = só padrão), `model_managed_by_env: bool`, `model_unavailable: string \| null`. Nunca o valor do `.env`. No ChatGPT, na etapa 1, sempre `null`, `[]`, `false` e `null` |
| `PUT /api/v1/ai/{provider}/model` (nova) | Corpo `{"model": "opus"}` ou `{"model": null}`. Devolve o estado, como `PUT /active` |
| `POST …/check`, `POST …/test` | Mesmos campos do provedor; `test` usa o modelo escolhido e pode trazer `model_unavailable` |
| Regenerar e detalhe da reunião | `model_unavailable: string \| null`: o nome pedido no app, `"default"` ou `"env"` |
| `MinutesOut` | `model_requested: string \| null` (nome ou `"default"`), `model_reported: string \| null` |

Ordem das recusas do `PUT`: `403 ai_pc_only` (mesmo motivo de hoje) → `429` (celular) → `400` provedor ou corpo inválido → `409 ai_managed_by_env` → `409 ai_not_available` (provedor sem lista; só para nome, não para `null`) → `400 ai_model_invalid` (**código novo**: "Este modelo não está na lista. Atualize a tela."). Na etapa 1, `PUT /ai/chatgpt/model` com nome responde `409 ai_not_available`.

### Modelo de dados

```sql
CREATE TABLE IF NOT EXISTS ai_model_choice (
    provider   TEXT PRIMARY KEY,   -- 'claude' (etapa 1)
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

`Gerada por {provedor}[ (em teste — qualidade não avaliada)] · {modelo}[, editada por você]`

| Registro | `{modelo}` | Exemplo |
| --- | --- | --- |
| Há `model_reported` | o nome informado | "Gerada por Claude · claude-opus-5-5" |
| Pedido `default`, sem nome informado | `padrão da conta` | "Gerada por ChatGPT · padrão da conta" |
| Pedido com nome, sem nome informado | `modelo pedido: <nome>` | "Gerada por ChatGPT · modelo pedido: modelo-ficticio-a" |
| Sem registro (ata antiga ou selo diferente) | `modelo não registrado` | "Gerada por Claude · modelo não registrado" |

O serviço externo usa o mesmo sufixo depois do texto de hoje. Ata antiga local, sem IA, continua "Gerada no PC". A exportação (Markdown e JSON) **não muda**: os campos novos entram na lista de exclusão do JSON.

## Etapa 2: ChatGPT

**Pré-condição:** [D15](../ata-ia-assinatura/spec.md#d15-chatgpt-sem-ferramentas-emenda-g2-2027-01-02) integrada (thread isolada, pasta própria, falha fechada e vigia). Sem ela, o cartão do ChatGPT não ganha seletor.

### Origem da lista

Lista fixa no código, presa à versão exata `0.180.0`: os 12 modelos marcados para listagem no catálogo embutido do binário, na ordem de prioridade do catálogo. Os marcados como ocultos ficam fora.

`gpt-6.3-astra`, `gpt-6.2-sol`, `gpt-6.2-astra`, `gpt-6.1-terra`, `gpt-6.1-sol`, `gpt-6-astra`, `gpt-6-sol`, `gpt-6-luna`, `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna`, `gpt-5.5`

- `gpt-5.5` e `gpt-5.6-luna`, fora da lista candidata anterior porque recebiam ferramentas a mais, entram: na thread isolada, o modelo padrão e os 12 receberam **zero** ferramentas (sonda offline de 02/01/2027).
- **A conta não é consultada** para montar a tela. Uma conta logada pode oferecer lista diferente da embutida; o nome que ela não oferecer falha na geração. É o mesmo aviso sob o seletor do Claude.
- Descartado: cruzar com o `model/list` da conta (método novo, consulta à conta para montar a tela) e ler o `models_cache.json` (formato interno, na pasta da credencial).
- Trocar a versão do Codex desliga o teste do ChatGPT (D10, D15.4) e pede lista e prova novas.

### Igual ao Claude

| Item | ChatGPT |
| --- | --- |
| **Padrão da conta** (inicial) | `thread/start` sem `model` |
| Nome escolhido | vai no campo `model` do `thread/start`, nunca na linha de comando; mesma validação de formato |
| Salvar | `ai_model_choice`, `provider = 'chatgpt'`; sem migração nova |
| Permissão e celular | a mesma de gerenciar a IA: PC sempre; celular nas condições da D11. Sem permissão, só leitura |
| API | mesmos campos e a mesma rota `PUT /api/v1/ai/chatgpt/model`, com as mesmas recusas |
| `CRAS_AI_CHATGPT_MODEL` preenchida | mesma regra do Claude: no teste experimental o provedor fica indisponível (D10) e a tela diz para deixar vazia |
| Testar conexão | usa o modelo escolhido |
| Registro na ata | `model_requested` = nome ou `default`; `model_reported` = o `model` da resposta do `thread/start` (nome que o programa usou, não um recibo do servidor) |
| Tela | mesmo seletor e mesmos textos; nenhum aviso de consentimento novo por causa do modelo |

### Modelo indisponível

Nunca há troca automática nem nova tentativa; a transcrição fica salva, a ata anterior intacta e a escolha mantida. O status do provedor não muda.

| Sinal | Com modelo passado pelo app | Em **Padrão da conta** |
| --- | --- | --- |
| Aviso `Model metadata for ... not found` | aborta: modelo indisponível | aviso comum, segue |
| Evento `model/rerouted` | aborta: modelo indisponível (a ata não é gravada) | aceita e grava em `model_reported` o modelo de destino. Na correção (antes da etapa 2) este evento ainda encerra como `refused` |
| Modelo salvo fora da lista desta versão, ou nome fora do formato | modelo indisponível; o Codex não é chamado para gerar | — |
| Turno com falha | tabela de mensagens de hoje; se der `unavailable`, a tela já sugere outro modelo ou **Padrão da conta** | tabela de mensagens de hoje |

**Não verificado:** o que o servidor responde, numa conta real, a um modelo listado que ela não oferece; qual é o padrão de uma conta logada. Não se cria reconhecimento de texto que ninguém viu: o dono confere no teste real ([#273](https://github.com/afcc2000/cras-atas/issues/273)).

### Prova

Servidor falso e dados fictícios: para o padrão e para cada um dos 12, `thread/start` com o campo certo, um pedido com zero ferramentas (roteiro do CA-ATA-52) e registro correto; lista vazia fora da versão exata; `gpt-daybreak-*`, `codex-auto-review` e nomes hostis recusados; permissão pelo celular igual à do Claude.

## Decisões e alternativas descartadas

As decisões de arquitetura estão na [ADR-0022](../../Docs/adr/0022-modelo-da-ata-escolhido-pelo-app.md).

| Decisão | Alternativas descartadas |
| --- | --- |
| Duas etapas, Claude primeiro | Entregar os dois juntos (o Claude ficaria preso à PA-1); oferecer o seletor do ChatGPT já (dependia da PA-1) |
| Etapa 2 com lista fixa dos 12 listados do binário | Lista cruzada com a conta ou lida do cache do CLI (ver [etapa 2](#etapa-2-chatgpt)); texto livre |
| Em **Padrão da conta**, aceitar `model/rerouted` e registrar o destino | Descartar a ata: ninguém escolheu modelo, e o registro diz qual foi |
| Registrar o modelo também nas atas do ChatGPT já na etapa 1 | Só nas do Claude: atas geradas nesse intervalo ficariam sem registro para sempre |
| Claude por apelido | Nomes completos fixados (catálogo próprio); `fable`, `best`, `opusplan`, `[1m]` (PA-3) |
| Sem texto livre | Campo livre: entrada arbitrária para a linha de comando |
| Sem estado `AIStatus` novo | `model_unavailable` como estado: quebra a volta de versão |
| Selo `model_stamp` | Gatilho no SQLite; ignorar a volta de versão |
| Guardar pedido e enviado | Só o pedido (perde o nome no Padrão do Claude); só o enviado (ChatGPT fica vazio) |

## Cobertura dos critérios de aceite

Tudo com CLI falso e dados fictícios. A coluna da etapa 2 é provada pela emenda de 02/01 (plano da ata, §12).

| CA | RF | Como se prova na etapa 1 | Fica para a etapa 2 |
| --- | --- | --- | --- |
| CA-MOD-01 | RF-01, RF-05 | Sem escolha: argumentos iguais aos de hoje, sem `--model`; rótulo "padrão da conta", ou o nome quando o falso devolve `modelUsage` | Opção na tela do ChatGPT |
| CA-MOD-02 | RF-01, RF-03 | Escolher no Claude; reabrir o app; `--model` certo; ChatGPT igual; voltar ao padrão remove `--model` | Escolha própria do ChatGPT |
| CA-MOD-03 | RF-05, RF-06 | Gerar, trocar a escolha, editar e renomear falante: rótulo não muda; sufixos presentes; Claude, ChatGPT e serviço externo | — |
| CA-MOD-04 | RF-07, RF-08 | Falso devolve cada sinal: mensagem, transcrição salva, ata anterior intacta, **uma** chamada, escolha mantida, status do provedor inalterado | Sinais do ChatGPT |
| CA-MOD-05 | RF-06, RF-11 | Banco criado pelo esquema anterior: conteúdo idêntico e "modelo não registrado"; regravação simulada da versão anterior também | — |
| CA-MOD-06 | RF-09 | Matriz de permissão para o `PUT`: PC aceita; celular sem a flag, HTTP, outra origem e sem token recusados; `GET` mostra a escolha | — |
| CA-MOD-07 | RF-10 | Experimental + variável vazia + escolha: segue `experimental`. Com variável: texto certo e `PUT` recusado | Variável do ChatGPT na tela |
| CA-MOD-08 | RF-02, RF-04, RF-11, RF-12, RF-13 | Nomes hostis (`-x`, espaço, quebra de linha no fim, 65 caracteres) recusados; logs sem nome de modelo; argumentos e ambiente do ChatGPT idênticos aos de hoje; exportação e suítes atuais verdes; guia atualizado | — |

## Pontos de atenção

- **PA-1. No Codex `0.180.0`, todo modelo recebe ferramentas (afeta a #105, hoje). Decidida em 01/01/2027: opção (a). Em 02/01/2027 o dono pediu a correção (D15, ADR-0025); a etapa 2 abre depois dela integrada.**
  - **Decisão de `@afcc2000`:** "Manter e colocar no backlog os testes reais para eu fazer com uma conta real" (19:22, no chat com o Maestro). Vale só na sandbox e no Codex `0.180.0`; trocar a versão ou ir para `main` pede nova decisão. Risco que sobra e limites na [ADR-0024](../../Docs/adr/0024-chatgpt-mantido-com-ferramentas-e-aborto.md). Testes com conta real na [#273](https://github.com/afcc2000/cras-atas/issues/273).
  - **Política.** A spec da #105 diz "sem ferramentas, sem MCP, sem disco" (D4) e que, se o teste mostrar que o modelo ainda alcança leitura de disco, o ChatGPT **não é oferecido** (D2, CA-ATA-10).
  - **Observado**, com os argumentos do app e um modelo falso pedindo as ferramentas:
    - Os 12 modelos embutidos e o padrão offline recebem ferramentas. Na maioria: `exec` (roda JavaScript que chama, entre outras, `apply_patch` e a leitura de recursos MCP), subagentes, mensagens e espera. Não há shell.
    - Nenhuma destas opções tirou o `exec` nem os subagentes: `features.goals`, `sleep_tool`, `unified_exec`, `code_mode_host`, `multi_agent_v2`, `tool_suggest` e `tool_search` em `false`, testadas no padrão (além das que o app já passa).
    - `--sandbox read-only` recusou as escritas testadas.
    - **Leitura parcial de disco:** o erro do `apply_patch` distingue, fora do diretório da chamada, arquivo que não existe, linha que não está nele e linha que está. Quem controlar o modelo testa palpites sobre arquivos do usuário.
    - **Barreira do app:** toda chamada testada gerou item de ferramenta, que o vigia recusa. No caminho de geração do conector (mesmos argumentos, vigia e encerramento), 10 de 10 gerações via `exec` terminaram em `refused` e o resultado da ferramenta **não** chegou a sair para o servidor. É uma corrida entre o CLI e o encerramento do processo, não uma garantia. Parte das chamadas só gera o evento depois de executada.
    - A ata de uma geração abortada é descartada: quem falou na reunião não recebe o resultado.
  - **Opção (c) investigada** ([comentário no PR #265](https://github.com/afcc2000/cras-atas/pull/265#issuecomment-8257730325)): dois caminhos zeraram as ferramentas na sonda. São melhoria futura, sem início aprovado; faltam o desenho e o teste com conta real. O comentário registra ainda dois achados que valem hoje para a #105.
  - **Opções apresentadas** (o Arquiteto não afrouxa a regra sozinho): (a) aceitar a barreira de abortar, com o resíduo acima escrito numa ADR e a D4 da #105 corrigida; (b) aplicar a D2 ao pé da letra e não oferecer o ChatGPT até tirar as ferramentas; (c) tirar as ferramentas por um dos caminhos investigados. A recomendação do Arquiteto e do Maestro era (b) enquanto (c) não passasse no G4; o dono escolheu (a).
  - **Nesta feature:** a etapa 2 espera a correção do isolamento (D15, agora especificada). A etapa 1 não toca no caminho do ChatGPT.
- **PA-2. `.env` com modelo desliga o teste experimental.** O CA-MOD-07 diz que o valor "prevalece"; a D10 torna o provedor indisponível com a variável preenchida. Premissa: manter a D10 e avisar na tela. Alternativa: aceitar o modelo do `.env` no experimental, o que amplia o que a D10 liberou.
- **PA-3. `fable` pode cobrar créditos sem perguntar.** A documentação diz que, com `-p`, um pedido Fable que cairia em créditos é cobrado sem pergunta. Fica fora até o André pedir.
- **PA-4. "O valor nunca sai em tela" × "mostrar o modelo usado".** `config.py` e `.env.example` prometem não mostrar o modelo do `.env`; o CA-MOD-03 manda mostrar o modelo de cada ata, que pode ser o mesmo. Premissa: a ata mostra; Ajustes, erro e log não mostram; os dois comentários são ajustados. Alternativa: mostrar "definido no PC" na ata, com perda de rastreabilidade.
- **PA-5. Lista curta × "catálogo próprio" fora de escopo.** O intent permite "catálogo curto documentado" nas premissas e exclui "catálogo próprio" no fora de escopo. A lista aqui só recorta apelidos publicados pelo CLI e pode divergir da conta. Aberta.
- **PA-6. CLI fixado não alcança os modelos mais novos do Claude.** Os apelidos resolvem para a geração 5.5 em `2.1.332`. Subir a versão é outra mudança, com nova evidência (D10).
- **PA-7. Nada foi validado com conta real.** Antes de dar a etapa 1 por aceita, o André confere no PC, com transcrição fictícia: cada opção que for usar, o nome mostrado na ata e o texto de uma recusa. Se a recusa real não for reconhecida, a mensagem cai na genérica com a sugestão de trocar o modelo.
- **PA-8. Spec e plano no mesmo PR.** O fluxo da squad pede o plano depois do aceite da spec; o pedido foi fazer os dois agora. O plano só vale se a spec for aceita como está: mudança na spec refaz o plano.
- **PA-9. A feature fica incompleta até a etapa 2.** O intent pede escolha nos dois provedores; CA-MOD-01 e CA-MOD-02 ficam parciais até a etapa 2 ser integrada.
- **PA-10. Celular.** Com a R3 da #105 (ADR-0023), o controle pelo celular passa a vir ligado. Um celular pareado, com HTTPS, poderá trocar o modelo, e com isso o consumo da conta. É a mesma permissão de gerenciar a IA; `CRAS_AI_REMOTE_CONTROL=false` desliga.
- **Riscos:** consumo da conta muda com o modelo; modelo menor pode recusar uma transcrição longa (não verificado) ou escrever ata pior, e não há avaliação por modelo; configurações gerenciadas da máquina podem remapear apelidos, e a ata remapeada para outra família é descartada (saída: Padrão da conta).
- **Dependências:** `sandbox/visual-liquid-glass`, a #105 e a versão fixada do Claude Code. A R3 da #105 altera arquivos que a etapa 1 também altera (ver plano).

## Perguntas abertas do intent

| Pergunta | Situação |
| --- | --- |
| Q1. Quem pode trocar o modelo? | **Carregada adiante** como premissa: PC sempre; celular com a permissão que já vale para gerenciar a IA (controle ligado, sessão pareada, HTTPS). Sem resposta do André |
| Q2. E se o modelo não estiver disponível? | **Carregada adiante:** não trocar sozinho. Sem resposta do André |
| Q3. Vale só para as próximas atas, por provedor? | **Carregada adiante:** sim. Sem resposta do André |
| Q4 (nova). Oferecer `fable`? | Premissa: não (PA-3) |
| Q5 (nova). Ata pode mostrar o modelo que veio do `.env`? | Premissa: sim (PA-4) |

## Risco

**Alto.** Migração no banco local, escrita liberada ao celular pareado, escolha do usuário que vira argumento de processo e mudança no caminho que chama o provedor com dado de reunião. Esta feature não manda dado novo para fora do PC. O isolamento do Codex, que já existe na #105, é mais fraco do que o pedido; o dono aceitou o risco na sandbox (PA-1, ADR-0024).

## Esforço

**3** de 5. Uma rota, uma tabela e quatro colunas, ajustes no conector e um seletor; o trabalho maior está na classificação dos erros e nos testes de volta de versão. WSJF do intent mantido: **3.00**.
