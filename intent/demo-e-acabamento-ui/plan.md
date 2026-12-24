# plan.md: `demo-e-acabamento-ui` (gate G3)

- **Slug:** `demo-e-acabamento-ui` (Onda 4)
- **Issue vinculada:** [#101](https://github.com/afcc2000/cras-atas/issues/101)
- **Base aprovada (G2):** `spec.md` @ `91e49cff` ([PR #104](https://github.com/afcc2000/cras-atas/pull/104)), mergeada em `sandbox/demo-e-acabamento-ui` @ `b98c1dd287227223d21a11b9277bc65bac79bc82`
- **Artefatos vinculantes:** `intent/demo-e-acabamento-ui/{intent.md,spec.md}` e o `spec-kit.yaml` deste PR · nenhum ADR novo
- **Risco:** `baixo` · **Esforço:** `3` · **WSJF:** `3.00`
- **Data / autoria:** 2026-12-23 · Arquiteto (IA), para aprovação no G3

> **Uso deste plano:** quem implementa precisa só deste arquivo, da `spec.md`, do `spec-kit.yaml` e da fatia que recebeu. Contratos em §4, testes em §5, rollback em §7. Textos de tela: copiar da `spec.md`, sem mudar uma palavra. Se algo aqui não bater com o código, pare e devolva ao Maestro: o G3 roda de novo.

### Números

`7` fatias em `4` levas, no máximo `3` por leva, `0` arquivos repetidos dentro de uma leva.

**Caminho crítico:** `W0 → W1 → W3 → W5 → W6`.

**A `DC-17` é a `W1`:** primeira fatia de produto, logo depois do CI. Pode ser escrita ao mesmo tempo que a `W0`.

As fatias usam a letra `W` para não se confundirem com `C0`, `F1`, `M1` e outras da ata com IA.

### Spec × código da base

Nada abaixo contradiz a spec. São detalhes que ela não fixou. **Aprovar o G3 aprova estas leituras.**

| # | Na spec | No código ou na medição | Como o plano resolve |
| --- | --- | --- | --- |
| 1 | Os testes de navegador só rodam no G4 até o CI mudar | O workflow não dispara para esta sandbox | A `W0` liga o CI aqui, igual à `C0` da ata com IA. A imagem `windows-latest` traz Edge e Chrome, então eles passam a rodar em todo PR |
| 2 | O teste de navegador da `DC-17` usa "o método de D4" | D4 foi testado com o player isolado, não com o app inteiro | Testado agora com o app real desta base (Edge headless, API simulada): 1,8 s. Hoje, um toque em cada botão envia `regenerate` e `reprocess` **sem diálogo**: a falha se reproduz |
| 3 | Edição aberta na tela leva ao diálogo forte | Nenhum dos dois handlers fecha a edição. Depois de "descartar", o editor abriria sobre a ata nova | Após o servidor aceitar, `state.editing = false` (§4.1). Se o pedido falhar, a edição continua aberta |
| 4 | Exceção só para um endereço literal | Escrever o endereço no `verify-hygiene.ps1` faria o script reprovar a si mesmo | O script guarda o SHA-256 do endereço (§4.3) |
| 5 | Licenças "copiadas sem alteração" e `git diff --check` com exit 0 | Os três `OFL.txt` oficiais têm espaço no fim da linha 21, e o da Roboto Flex usa CRLF. O Git barraria um e converteria o outro | `frontend/fonts/.gitattributes` com `OFL-*.txt -text -whitespace` (§4.3). Testado em repositório temporário: bytes intactos e a checagem ignora só esses arquivos |
| 6 | Cache sobe uma vez na onda | `W1` a `W5` mudam arquivos do shell antes disso | O `v5` entra só na `W6`. Até lá, quem abre a sandbox no navegador limpa o Service Worker antes (§5.3). Os testes automáticos usam perfil novo |
| 7 | D4 alinha a fala pelo topo e só rola de novo se o player a cobrir; `CA-100.1` pede a fala inteira | Fala comprida que caberia passa do fim da janela (medido na `W5`: 45 px em `390x844`) | O §4.7 mantém os passos de D4 e acrescenta um ajuste pelo fim da janela. Fala maior que o espaço livre não tem como ficar inteira: aparece desde o começo |

---

## 1. Arquivos que mudam

| Caminho | Ação | Fatia(s) | Responsabilidade |
| --- | --- | --- | --- |
| `.github/workflows/ci.yml` | alterado | `W0` | Dispara nesta sandbox; roda integração e a verificação estática |
| `frontend/js/app.js` | alterado | `W1`, `W3`, `W5`, `W6` | `W1`: confirmação. `W3`: exemplo e participantes. `W5`: erro do player. `W6`: títulos e 401 em `quiet` |
| `frontend/js/views.js` | alterado | `W1`, `W6` | `W1`: `confirmWithDialog` e fim de `confirmIfEdited`. `W6`: texto por `error_code` |
| `tests/integration/browser_harness.py` | novo | `W1` | Servidor local, API simulada e navegador headless |
| `tests/integration/test_frontend_wave4_browser.py` | novo, depois alterado | `W1`, `W5` | Provas de comportamento no navegador |
| `tests/unit/test_frontend_wave4_replace_minutes.py` | novo | `W1` | Textos e decisão única da `DC-17` |
| `tests/unit/test_frontend_wave2_safety.py` | alterado | `W1`, `W6` | `W1`: `confirmIfEdited`. `W6`: literal do cache |
| `tests/integration/test_fullstack_e2e.py` | alterado | `W1`, `W6` | `W1`: marcador da confirmação. `W6`: literal do cache |
| `frontend/fonts/{CinzelDecorative-Regular.ttf,CormorantGaramond-MediumItalic-latin.woff2,RobotoFlex-wght300-700-latin.woff2}` | novo | `W2` | As três fontes |
| `frontend/fonts/{OFL-CinzelDecorative.txt,OFL-CormorantGaramond.txt,OFL-RobotoFlex.txt,README.md,.gitattributes}` | novo | `W2` | Licenças, origem e hashes |
| `frontend/css/tokens.css` | alterado | `W2` | Três `@font-face` |
| `scripts/verify-hygiene.ps1` | alterado | `W2` | Exceção de um endereço em um arquivo |
| `tests/unit/test_frontend_fonts.py` | novo | `W2` | Fontes, licenças, peso e exceção |
| `frontend/index.html` | alterado | `W3`, `W6` | `W3`: exemplo e participantes. `W6`: `<title>` |
| `frontend/css/app.css` | alterado | `W3` | Exemplo e seleção de participantes |
| `tests/unit/test_frontend_wave4_example_speakers.py` | novo | `W3` | Exemplo e participantes |
| `backend/cras_atas/services/worker.py`, `backend/cras_atas/services/asr_cohere.py` | alterado | `W4` | Só constantes de texto |
| `scripts/start-local.ps1` | alterado | `W4` | Só o comentário da linha 6 |
| `tests/unit/test_wave4_backend_messages.py` | novo | `W4` | Textos e comentário |
| `frontend/js/player.js` | alterado | `W5` | Erro pertence a uma fonte |
| `tests/unit/test_frontend_wave4_player.py` | novo | `W5` | Contrato do erro por fonte |
| `tests/unit/test_frontend_wave3_transcript.py` | alterado | `W5` | Assinatura de `handlePlayerMediaError` |
| `tests/unit/test_frontend_wave3_player.py` | alterado | `W5`, `W6` | `W5`: método novo. `W6`: literal do cache |
| `frontend/sw.js` | alterado | `W6` | Três fontes no `APP_SHELL` e `v5` |
| `tests/unit/test_frontend_wave3_progress.py` | alterado | `W6` | Literal do cache |
| `tests/unit/test_frontend_shell_cache.py` | novo | `W6` | **Único** lugar com o número exato do cache |
| `tests/unit/test_frontend_wave4_finish.py` | novo | `W6` | Títulos, mensagens e 401 em `quiet` |

**Fora da lista = não mexe.** Em especial `pyproject.toml`, `uv.lock`, rotas, schemas, `db.py`, `diarization.py`, `auth.py`, `frontend/js/{api,recorder,export}.js`, `print.css` e o manifesto. Zero dependência nova. `Docs/STATE.md` muda só em PR de docs do Maestro ou do Release; `intent/BACKLOG.md` é do Produto.

---

## 2. Ordem do trabalho

```mermaid
flowchart TD
  W0["W0 · CI nesta sandbox<br/>mergeada primeiro"]
  W1["W1 · DC-17: confirmar antes<br/>de substituir a ata"]
  W2["W2 · Fontes e licenças"]
  W3["W3 · Exemplo e participantes"]
  W4["W4 · Mensagens do backend"]
  W5["W5 · Erro do player"]
  W6["W6 · Acabamento e cache v5"]
  W0 --> W1 & W2 & W4
  W1 --> W3
  W3 --> W5
  W5 & W2 & W4 --> W6
```

| Leva | Fatias | Condição para mergear |
| --- | --- | --- |
| **1** | `W0`, `W1`, `W2` | `W0` entra primeiro. `W1` e `W2` são escritas junto e mergeadas depois de atualizar a branch, com o CI verde |
| **2** | `W3`, `W4` | `W1` mergeada para a `W3`; `W0` mergeada para a `W4` |
| **3** | `W5` | `W3` mergeada |
| **4** | `W6` | `W5`, `W2` e `W4` mergeadas |

- **Fila de tela:** `W1 → W3 → W5 → W6` dividem `app.js`. Ficam com **o mesmo Dev**, uma por vez, cada branch aberta da ponta já mergeada.
- **CI:** nenhuma fatia além da `W0` é mergeada sem o job `verify` ativo e verde no último commit.
- **Branches e merge:** `feat/onda4-<fatia>` a partir da ponta de `sandbox/demo-e-acabamento-ui`; sempre **merge commit** (`gh pr merge --merge`), porque o rollback usa `git revert -m 1`.

### 2.1 Sync com `sandbox/ata-ia-assinatura`

As duas frentes não dependem uma da outra. Quem for mergeado depois se ajusta. **Ordem recomendada:** G4 desta onda, sync, e só então a `F2` da ata com IA.

| Item | Regra |
| --- | --- |
| **Quando** | Depois do G4 desta onda e antes da `F2`. Nunca com `S1`, `F1` ou `F2` abertas |
| **Quem faz** | O Dev da fila de tela desta onda. O Maestro resolve `Docs/STATE.md` e `intent/BACKLOG.md` |
| **Branch** | `integ/ata-ia-onda4-sync-<data>`, da ponta de `sandbox/ata-ia-assinatura` |
| **Comando** | `git merge --no-ff origin/sandbox/demo-e-acabamento-ui`, depois PR com merge commit para `sandbox/ata-ia-assinatura` |
| **Precisa passar** | Bateria completa (§5) mais o CI verde; `CA-DC17.*` **executados**, sem skip; `test_frontend_shell_cache.py` com o número novo; revisão do diff de `app.js` por quem escreveu a `W1` |

Conflitos esperados e solução:

| Arquivo | Como resolver |
| --- | --- |
| `app.js` | `applyRoute`: ficam os dois trechos, primeiro o `aiSettings.leave()` da ata com IA, depois o `document.title` desta onda. A linha com `· cras.atas` sai. `ROUTE_TITLES`: somar as entradas, nesta ordem: `gravar`, `historico`, `privacidade`, `configuracoes`, `reuniao`. Se a `F2` já tiver entrado: em `askConsent`, somar os parâmetros; em `handleReprocess` e `handleRegenerate`, a decisão fica em `replaceMinutesPrompt` |
| `views.js` | Ficam `confirmWithDialog(opener)` e o texto por `error_code`. `confirmIfEdited` não volta |
| `index.html` | Os dois lados. No `consent-dialog`, a linha da IA fica logo antes da caixa de consentimento. `ai-consent-dialog` e `example-dialog` ficam inteiros, um depois do outro: o Git mostra um só `</dialog>` para os dois, e falta fechar o primeiro |
| `sw.js` | União das listas: 20 itens. `CACHE_NAME = "cras-atas-shell-v8"`: maior número das duas frentes (`v5` aqui, `v7` na ata com IA) **mais 1**, nunca reutilizado. Se uma delas subir o cache antes do sync, vale a regra, não o `v8` |
| `ci.yml` | O da ata com IA, com as duas sandboxes nos gatilhos |
| 4 testes com o literal do cache | Fica o padrão `v\d+`, igual nas duas frentes. Em `test_frontend_wave2_safety.py` só o comentário do topo conflita: fica o desta onda |
| `test_frontend_shell_cache.py` | As duas frentes criam o arquivo, e só o desta onda confere a lista. Ficam os 3 testes da ata com IA **e** `test_shell_has_fonts_and_expected_cache`, com `FONT_PATHS` e `EXPECTED_APP_SHELL`. Valores: `EXPECTED_CACHE_NAME = "cras-atas-shell-v8"`; `/js/ai-settings.js` e `/js/ai-text.js` na lista; `== 18` vira `== 20`; no comentário do topo, a sequência passa a ser Onda 4 = `v5`, `S1` = `v6`, `F1` = `v7`, sync = `v8`, `F2` = `v9` |
| `test_frontend_wave4_finish.py` | Não conflita, mas falha depois do merge. Em `test_titles`, a lista esperada de `ROUTE_TITLES` passa a ser exatamente `["gravar", "historico", "privacidade", "configuracoes", "reuniao"]`. Continua lista exata e em ordem; nenhuma outra linha do teste muda |
| `worker.py`, `start-local.ps1`, `app.css` | Trechos distantes. Ficam os dois |

**Testes que o sync pode mudar:** só `test_frontend_shell_cache.py`, `test_titles` e o comentário de `test_frontend_wave2_safety.py`, como na tabela. Outro teste que quebrar indica erro na resolução: corrija a resolução, não o teste.

Simulado em 2026-12-24 com `4d74647` (esta onda) e `e906ab0` (ata com IA): conflitam `ci.yml`, `index.html`, `app.js`, `sw.js`, `test_frontend_shell_cache.py`, `test_frontend_wave2_safety.py`, `Docs/STATE.md` e `intent/BACKLOG.md`. Com a tabela aplicada, nenhuma outra lista fechada das duas frentes quebra.

**Se a `F2` entrar antes desta onda:** o sync mantém `engine`, `outcome` e os textos dela, e passa a decisão de confirmar para `replaceMinutesPrompt`. Escolher um lado inteiro é errado: um perde a confirmação, o outro perde o aviso de envio.

---

## 3. Fatias

| Fatia | Leva | Arquivos | Depende de | RFs / CAs | Risco | Perfil | Dono sugerido |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **W0** CI nesta sandbox | 1 | `.github/workflows/ci.yml` | nenhuma | Apoia todos | baixo | padrão | Dev-3 |
| **W1** `DC-17`: confirmar antes de substituir a ata | 1 | `frontend/js/{app,views}.js`, `tests/integration/{browser_harness,test_frontend_wave4_browser,test_fullstack_e2e}.py`, `tests/unit/{test_frontend_wave4_replace_minutes,test_frontend_wave2_safety}.py` | W0 | RF-11; CA-DC17.1, CA-DC17.2, CA-DC17.3, CA-DC17.4, CA-DC17.5, CA-DC17.6 | baixo | padrão | Dev-3 |
| **W2** Fontes e licenças | 1 | `frontend/fonts/*`, `frontend/css/tokens.css`, `scripts/verify-hygiene.ps1`, `tests/unit/test_frontend_fonts.py` | W0 | RF-04; CA-36.1, CA-36.3 | baixo | padrão | Dev livre |
| **W3** Exemplo e participantes | 2 | `frontend/index.html`, `frontend/js/app.js`, `frontend/css/app.css`, `tests/unit/test_frontend_wave4_example_speakers.py` | W1 | RF-01, RF-02, RF-03; CA-29.1, CA-29.2, CA-29.3, CA-29.4, CA-37.1, CA-37.2, CA-37.3 | baixo | padrão | Dev-3 |
| **W4** Mensagens do backend | 2 | `backend/cras_atas/services/{worker,asr_cohere}.py`, `scripts/start-local.ps1`, `tests/unit/test_wave4_backend_messages.py` | W0 | RF-08, RF-10; CA-ERR.1, CA-ERR.3, CA-N51.2 | baixo | padrão | Dev livre |
| **W5** Erro do player | 3 | `frontend/js/{player,app}.js`, `tests/integration/test_frontend_wave4_browser.py`, `tests/unit/{test_frontend_wave4_player,test_frontend_wave3_transcript,test_frontend_wave3_player}.py` | W3 | RF-06, RF-07; CA-99.1, CA-99.2, CA-99.3, CA-100.1, CA-100.2, CA-100.3 | baixo; o mais delicado | padrão | Dev-3 |
| **W6** Acabamento e cache | 4 | `frontend/index.html`, `frontend/js/{app,views}.js`, `frontend/sw.js`, `tests/unit/{test_frontend_wave4_finish,test_frontend_shell_cache,test_frontend_wave2_safety,test_frontend_wave3_player,test_frontend_wave3_progress}.py`, `tests/integration/test_fullstack_e2e.py` | W5, W2, W4 | RF-04, RF-05, RF-08, RF-09; CA-36.2, CA-36.4, CA-ERR.1, CA-ERR.2, CA-ERR.3, CA-N51.1 | baixo | padrão | Dev-3 |

- Nenhuma fatia é sênior: não há migração, contrato novo nem dado pessoal novo. `W5` (corrida assíncrona) e `W6` (estado de pareamento na tela) pedem revisão atenta.
- "Dono sugerido" é só sugestão. O Maestro aloca conforme a fila da ata com IA; a regra fixa é **um só Dev** em `W1`, `W3`, `W5` e `W6`.
- **Se faltar tempo**, a `#100` (RF-07) sai primeiro: some do PR da `W5`. A `W1` não sai.

---

## 4. Contratos travados

Iguais no `spec-kit.yaml`. Precisou mudar? Volta ao Maestro.

### 4.1 Confirmar antes de substituir (`W1`)

```js
// app.js — única função que decide se há diálogo e qual.
// action: { type: "reprocess", modeLabel }
//       | { type: "regenerate", editedElsewhere?: true }   // true só depois do 409
// detail: state.detail da mesma reunião
// devolve { title, message, confirmLabel, strong } ou null
function replaceMinutesPrompt(action, detail) { … }

// views.js — opener é opcional; sem ele, vale o document.activeElement de hoje
confirmWithDialog(dialog, { title, message, confirmLabel, cancelLabel, opener })
```

| Ação | Condição, nesta ordem | Resultado |
| --- | --- | --- |
| `reprocess` | `minutes.is_edited`, participante renomeado (`display_name` diferente de `default_label`) ou `state.editing` | forte |
| `reprocess` | `detail.minutes` existe | simples: tudo |
| `reprocess` | nenhuma das duas | `null` |
| `regenerate` | `editedElsewhere`, `minutes.is_edited` ou `state.editing` | forte |
| `regenerate` | `detail.minutes` existe | simples: só a ata |
| `regenerate` | sem ata | `null` |

1. Títulos, mensagens e botões: tabela "Textos" de D8, literais. `modeLabel` = `views.asrProviderLabel(provider || meeting.asr_provider, state.health)`.
2. A regra não olha a tela nem o botão: vale também na tela de falha, quando `detail.minutes` existe.
3. `handleReprocess(meeting, button, { asrProvider = null } = {})`. `confirmIfEdited` some de `app.js` e `views.js`. `hasManualChanges` pode ficar como ajudante de `replaceMinutesPrompt`, chamada só por ela.
4. Os dois handlers passam `opener: button`.
5. `regenerate` envia `force: Boolean(prompt && prompt.strong)`. Com `409 minutes_edited`, chama `replaceMinutesPrompt({ type: "regenerate", editedElsewhere: true }, state.detail)`, mostra o forte e só então repete com `force: true`.
6. Ordem: decidir, perguntar, `button.disabled = true`, `stopPlayer()` (só no reprocessar), enviar. Cancelar volta antes de tudo isso.
7. Servidor aceitou: `state.editing = false` antes de redesenhar. Servidor recusou ou a rede caiu: a edição aberta continua na tela.
8. O foco inicial continua em `"Cancelar"`.

### 4.2 Navegador nos testes (`W1`, usado pela `W5`)

- `browser_harness.py` usa só a biblioteca padrão. Sobe `ThreadingHTTPServer` em `127.0.0.1`, porta `0`, e serve os arquivos **reais** de `frontend/`.
- `/api/v1/*` responde com dados fictícios em memória, no formato dos schemas, e registra método, caminho e corpo de cada pedido. Cada cenário pode segurar uma resposta (`/status`) ou trocar o código HTTP.
- Uma página de teste abre o app em `<iframe>` da mesma origem, com o tamanho do cenário, executa os passos e envia o resultado por `POST /__test__/result`. O Python espera esse envio; não usa tempo virtual.
- Navegador: Edge e, na falta dele, Chrome, nos caminhos padrão do Windows. Opções: `--headless=new --disable-gpu --no-first-run --no-default-browser-check --autoplay-policy=no-user-gesture-required --window-size=1500,1100`, com `--user-data-dir` em pasta temporária nova.
- Limite de 30 s por abertura. Ao fim, encerra a árvore do processo que o próprio teste abriu, nunca outro navegador, e apaga a pasta.
- **Sem navegador:** `pytest.skip` com aviso no PC; com `CI=true`, **falha**.
- Nenhum acesso à internet e nenhum banco real.

### 4.3 Fontes (`W2`)

| Arquivo | Origem | Bytes |
| --- | --- | --- |
| `CinzelDecorative-Regular.ttf` | `google/fonts`, commit `5d2cc6c36247e1cc7077899a7f12eb92471a7d00`, `ofl/cinzeldecorative/`. Conferir: `git hash-object` = `2308d3465b2363164b4a7ee58b1a107fa7a90ff2` | 60.408 |
| `CormorantGaramond-MediumItalic-latin.woff2` | URL do bloco `/* latin */` de `https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@1,500&display=swap` | 23.924 |
| `RobotoFlex-wght300-700-latin.woff2` | URL do bloco `/* latin */` de `https://fonts.googleapis.com/css2?family=Roboto+Flex:wght@300..700&display=swap` | 34.672 |

- O Google Fonts só entrega WOFF2 se o pedido vier com o identificador de um navegador atual. Só no desenvolvimento: o app nunca acessa esse endereço.
- Se um peso divergir, registrar o real no `README.md`. A soma das três fica em **até 125.000 bytes**. A Cinzel não pode divergir: é o arquivo oficial inteiro.
- **Licenças**, byte a byte do `google/fonts` (`OFL.txt`):

| Destino | Commit | SHA-256 dos bytes |
| --- | --- | --- |
| `OFL-CinzelDecorative.txt` | `5d2cc6c36247e1cc7077899a7f12eb92471a7d00` | `1e5d6660366ddcfca4f2fc10e2acfba9fa4d97d40aec80d7dbfd41d730a420ae` |
| `OFL-CormorantGaramond.txt` | `28bc5f04830e4c1355ed94d407e545c36f412a9e` | `60700d351cac4650c51f3f9db318d2a420f8b45052dba2715eb5fec41f0f6956` |
| `OFL-RobotoFlex.txt` | `ea38d571f5afd617cab890d5e86377c75ced3e99` | `9cbaed04b20c853f99840efe5dc96956f6f6120ed83a0ade35f9281a2b63e5d0` |

- `frontend/fonts/.gitattributes`, uma linha: `OFL-*.txt -text -whitespace`. Entra no **mesmo commit** das licenças, e antes delas no `git add`.
- `frontend/fonts/README.md`: tabela com URL de origem, data, bytes e SHA-256 dos seis arquivos, e o link do `FONTLOG.txt` da Cinzel. Sem o endereço de e-mail.
- **`@font-face`** no início de `tokens.css`: `src: url("/fonts/<arquivo>")` com `format("truetype")` ou `format("woff2")`, `font-display: swap` e `font-weight` `400`; `500` com `font-style: italic`; `300 700`. As duas `latin` levam o `unicode-range` do bloco de origem. As variáveis `--f-*` não mudam.
- **`verify-hygiene.ps1`:** só na regra `personal email address` e só quando o caminho rastreado é `frontend/fonts/OFL-CinzelDecorative.txt`, o script tira da lista as ocorrências cujo SHA-256 (UTF-8, texto exato) é `3b6ab71a091f26379cc13688cda85e6025b25504e2c0154ae892b0755dba6b7f`. Se sobrar alguma, falha. O endereço não é escrito em nenhum arquivo além da licença, nem em commit, PR ou teste.

### 4.4 Exemplo de ata (`W3`)

- Ids: `example-dialog`, `example-heading` (`tabindex="-1"`), `btn-example`, `btn-example-close`. Texto integral em D1.
- `openExample()` chama `views.openDialog(dom.exampleDialog, { focus: $("example-heading") })`. Um único `closeExample()` atende o botão e o evento `cancel`, e devolve o foco a `#btn-example`.
- Visibilidade: em `updateCaptureVisibility`, `dom.btnExample.hidden = dom.btnImportAudio.hidden;`, sem mudar a linha existente de `btnImportAudio`, que tem teste.
- `#btn-example` fica em linha própria, sem `btn-primary` e sem `data-requires-server`.

### 4.5 Participantes (`W3`)

- Para `import` e `consent`: `fieldset#<p>-speakers[aria-describedby="<p>-speakers-hint"]`, `legend`, cinco rádios `name="<p>-speakers-choice"` com `value` `1`, `2`, `3`, `4+` e vazio (`"Não sei"`, `checked` no HTML), `div#<p>-speakers-exact-row[hidden]` com `label` e `select#<p>-speakers-exact`, e `p#<p>-speakers-hint`.
- `readSpeakers(fieldset)` devolve inteiro ou `null`:

| Escolha | Lista | Devolve |
| --- | --- | --- |
| `1`, `2`, `3` | ignorada | o número |
| `4+` | vazia | `null` |
| `4+` | `4` a `20` | o número da lista |
| vazio | ignorada | `null` |

- `syncSpeakers(fieldset)` roda em cada `change`: mostra ou esconde a lista, limpa o valor ao sair de `4+` e troca a dica. Não move o foco.
- `resetSpeakers(fieldset)` volta a `"Não sei"` e chama `syncSpeakers`. É usada em `askConsent` e logo **depois** de `dom.importForm.reset()`.
- `buildMeetingFormData` e a API não mudam: `null` continua omitindo `expected_speakers`.

### 4.6 Mensagens (`W4` e `W6`)

- `worker.py`: `ASR_MODEL_UNAVAILABLE_MESSAGE` e `ASR_FAILED_MESSAGE` com os textos de D5. `asr_cohere.py`: `_UNAVAILABLE_MESSAGE = "Modo alternativo de transcrição indisponível."` e `_FAILED_MESSAGE = "Falha no modo alternativo de transcrição."` (só log).
- `views.js` (`W6`): `const TRANSCRIPTION_ERROR_TEXTS = { asr_model_unavailable: "…", asr_failed: "…" };`. `renderProcessingCard` usa `TRANSCRIPTION_ERROR_TEXTS[meeting.error_code] || meeting.error_message || <texto atual>`. Para esses dois códigos, a dica é só `"O áudio original continua guardado no PC."`. Os botões não mudam.
- `DIARIZATION_FAILED_MESSAGE` e as outras constantes ficam como estão (BACKLOG).

### 4.7 Player (`W5`)

```js
// player.js
onMediaError(meetingId, source)          // source = generation no momento do erro
isCurrentSource(source)                  // sourceSet && source === generation
// app.js
async function handlePlayerMediaError(meetingId, source)
```

1. `stillShowing()` ganha `&& player.isCurrentSource(source)`. Nada mais muda na ordem: `noteBackendResult` continua antes, também para fonte antiga.
2. Imediatamente antes do único `player.showError(AUDIO_ERROR_MESSAGE)`: `const speech = focusedVisibleSpeech();`. Imediatamente depois: `keepSpeechVisible(speech);`.
3. `focusedVisibleSpeech()` devolve `document.activeElement` se ele casa com `.segment, .time-link`, está dentro de `#apoio-transcricao` e aparece ao menos em parte entre a base do player e o fim da janela. Senão, `null`.
4. `keepSpeechVisible(speech)` não faz nada se `speech` é `null`, perdeu o foco ou já cabe inteiro nesse espaço. Senão, nesta ordem, medindo de novo antes de cada passo:
   1. `speech.scrollIntoView({ block: "start" })`.
   2. **Descobrir:** `coberto = base do player - topo da fala`. Se `coberto >= 1`, `window.scrollBy(0, -(coberto + 8))`.
   3. **Subir:** `sobra = fim da fala - window.innerHeight`. Se `sobra > 0`, `window.scrollBy(0, sobra)` e repetir o passo 2 **uma vez**. Senão, acabou.
5. Sem `focus()`, sem animação, sem mudar `scroll-margin-top`.

**Onde a fala para**, com o erro aberto. Espaço livre = altura da janela menos a base do player **preso no topo**:

| Fala | Resultado |
| --- | --- |
| Já cabia inteira depois do erro | A tela não rola |
| Cabe no espaço livre | Inteira entre a base do player e o fim da janela |
| Maior que o espaço livre | Começo 8 px abaixo do player; o fim passa da janela e a pessoa rola para ler o resto |

- **Player ainda solto (não preso no topo):** a regra é a mesma. Enquanto ele está solto, sobe junto com a fala. Por isso o passo 3 rola a sobra **inteira** e só depois mede o player.
- **Não usar** "rolar a menor entre a sobra e a folga até o player": com o player solto, a folga medida é menor que a real e a fala continua cortada. Aconteceu em `1280x800`, com a primeira fala.
- A tolerância de 1 px do passo 2 é o arredondamento da rolagem no navegador.

### 4.8 Título, 401 e cache (`W6`)

- `const HOME_TITLE = "Cras Atas — transforme a gravação da reunião em ata";`, igual ao `<title>`. Rota `gravar` usa `HOME_TITLE` puro. As demais: `` `${ROUTE_TITLES[route.name]} · Cras Atas` `` e `` `${detail.meeting.title || "Reunião"} · Cras Atas` ``. `ROUTE_TITLES` continua com as mesmas chaves.
- `ensurePaired`, `catch`, ramo `quiet`, dentro do `if (!isAbort(error))`: `if (error.status === 401) { state.paired = false; }` e depois `noteBackendResult(error)`. Sem `callApi` nem `requestPairing` nesse ramo.
- `sw.js`: `CACHE_NAME = "cras-atas-shell-v5"` e as três fontes no `APP_SHELL` (18 itens). Licenças e `README.md` ficam fora.
- Nos quatro testes com o literal `v4`, a checagem passa a usar o padrão `cras-atas-shell-v\d+`. O número exato e a lista ficam só em `test_frontend_shell_cache.py`: `EXPECTED_CACHE_NAME = "cras-atas-shell-v5"`.

### 4.9 CI (`W0`)

Partir do `ci.yml` da ponta de `sandbox/ata-ia-assinatura` e trocar o gatilho dela por `sandbox/demo-e-acabamento-ui`. Diferenças para o arquivo atual desta base:

1. `sandbox/demo-e-acabamento-ui` em `pull_request` e em `push`, sem tirar `sandbox/mvp-cras-atas`.
2. Nome do job: `Lint, tests, frontend static checks, and repository hygiene`.
3. O passo de testes vira `uv run pytest tests/unit tests/integration -m "not ml_e2e" -v`.
4. Passo novo com `scripts/verify-frontend-static.ps1 -Stage all`.

Sem segredo, sem permissão nova, limite de 15 min.

### 4.10 Testes atuais que podem mudar

Lista fechada. Qualquer outro teste que quebrar indica erro na fatia.

| Fatia | Arquivo | Mudança |
| --- | --- | --- |
| `W1` | `test_frontend_wave2_safety.py` | `assert "confirmIfEdited: true," in source` vira `assert "confirmIfEdited" not in VIEWS_JS` |
| `W1` | `test_fullstack_e2e.py` | O marcador `confirmIfEdited && hasManualChanges(meeting.id)` vira `replaceMinutesPrompt(` |
| `W5` | `test_frontend_wave3_player.py` | `PUBLIC_METHODS` ganha `isCurrentSource`; `reportMediaError(meetingId)` ganha `source` |
| `W5` | `test_frontend_wave3_transcript.py` | Assinaturas com `source` e `player.isCurrentSource(source)` na lista de `stillShowing` |
| `W6` | `test_frontend_wave2_safety.py` | `v4` vira padrão; o teste passa a se chamar `test_service_worker_cache_is_versioned_and_guards_kept`. A checagem de que `v3` sumiu fica |
| `W6` | `test_frontend_wave3_player.py`, `test_frontend_wave3_progress.py`, `test_fullstack_e2e.py` | `v4` vira padrão |

---

## 5. Testes que provam

**Bateria de toda fatia**, exit 0 em todos:

```powershell
uv run ruff check backend tests
uv run pytest tests/unit tests/integration -m "not ml_e2e" -v
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
git diff --check
```

Resultado esperado: zero falha e nenhum skip novo. Os testes de `test_frontend_wave4_browser.py` aparecem como `PASSED`, não `SKIPPED`.

**Antes de implementar `W1` e `W5`:** rodar o teste novo sobre o código antigo e registrar no PR que ele falha. As linhas que precisam falhar estão marcadas com ✱.

### 5.1 Por critério

`N` = navegador, passo de §5.3. `B` = `tests/integration/test_frontend_wave4_browser.py`.

| CA | Fatia | Teste | Resultado esperado |
| --- | --- | --- | --- |
| CA-29.1 | `W3` | `test_frontend_wave4_example_speakers.py::test_example_opens_from_first_screen_without_api`; N1 | Botão e diálogo existem; abrir não chama `api` nem gravação |
| CA-29.2 | `W3` | `…::test_example_is_labeled_and_fictional` | Tem `Exemplo` e `fictícias`; sem `@`, telefone ou data |
| CA-29.3 | `W3` | `…::test_example_is_read_only_and_returns_focus`; N1 | Um só botão, o de fechar; foco volta a `#btn-example`; Histórico igual |
| CA-29.4 | `W3` | `…::test_example_has_no_jargon`; N1 | Sem `backend`, `ASR`, `Whisper`, `Cohere`, `token`, `JSON`, `Markdown`, `LLM`, `provider`, `diarização`; abre offline; sem rolagem lateral |
| CA-37.1 | `W3` | `…::test_speaker_choice_markup`; N2 | Cinco rádios por formulário, `"Não sei"` marcado, nenhum `type="number"` |
| CA-37.2 | `W3` | `…::test_read_speakers_mapping_and_both_submissions`; N2; `test_meetings_api.py` atual | As cinco linhas da tabela de D2, em importar e gravar |
| CA-37.3 | `W3` | `…::test_speaker_choice_accessible_and_resets`; N2 | `fieldset`, `legend`, dica ligada; volta a `"Não sei"` após envio e cancelamento |
| CA-36.1 | `W2` | `test_frontend_fonts.py::test_font_faces_are_local_and_within_budget`; N3 | Três `@font-face`, só URL local, arquivos existentes, soma até 125.000 bytes |
| CA-36.2 | `W6` | `test_frontend_shell_cache.py::test_shell_has_fonts_and_expected_cache`; N3 | Fontes no shell; `document.fonts.check` verdadeiro nas três, online e com o servidor parado |
| CA-36.3 | `W2` | `test_frontend_fonts.py::test_licenses_and_hashes_match_readme` e `::test_hygiene_exception_is_exact` | Hashes iguais; a auditoria passa com a licença e falha nos dois casos proibidos |
| CA-36.4 | `W6` | `test_frontend_wave4_finish.py::test_titles` | `<title>` e `HOME_TITLE` exatos; demais com `· Cras Atas`; nada sobre nuvem ou privacidade |
| CA-99.1, CA-99.3 | `W5` | `B::test_late_error_from_old_source_is_ignored` ✱; `test_frontend_wave4_player.py::test_error_belongs_to_a_source` | `/status` retido, novo toque, liberar: sem erro na tela e botão `"Pausar"` |
| CA-99.2 | `W5` | `B::test_current_source_errors_still_reach_the_user` | Erro atual aparece; 401 abre o pareamento; rede cai no banner; outra reunião não recebe erro |
| CA-100.1, CA-100.3 | `W5` | `B::test_focused_speech_stays_visible_after_error` ✱ | Em `640x400`, `195x422`, `390x844` e `1280x800`: fala inteira abaixo do player e acima do fim da janela. Falha no código antigo nas duas primeiras. Fala longe da janela: a tela não rola |
| CA-100.1 (fala comprida) | `W5` | `B::test_long_focused_speech_fits_or_shows_its_start` ✱ | Tabela abaixo |
| CA-100.2 | `W5` | `B::test_error_announcement_and_focus_are_preserved` | `role="alert"` com o texto, `activeElement` igual, nenhum `focus()` após o erro |
| CA-ERR.1 | `W4`, `W6` | `test_wave4_backend_messages.py::test_transcription_messages_are_plain`; `test_frontend_wave4_finish.py::test_worker_and_screen_texts_match` | Textos de D5, idênticos nos dois lados |
| CA-ERR.2 | `W6` | `test_frontend_wave4_finish.py::test_error_text_comes_from_code`; N4 | Mensagem antiga no banco aparece com o texto novo |
| CA-ERR.3 | `W4`, `W6` | `test_meetings_api.py` e `test_fullstack_e2e.py` atuais | Falha e reprocessamento seguem iguais |
| CA-N51.1 | `W6` | `test_frontend_wave4_finish.py::test_quiet_401_clears_paired`; N5 | 401 zera `state.paired` no ramo `quiet`, sem `callApi` nem pareamento |
| CA-N51.2 | `W4` | `test_wave4_backend_messages.py::test_start_local_header_and_syntax` | Linha 6 exata; `Parser::ParseFile` com zero erro; diff só no bloco de comentário |
| CA-DC17.1, CA-DC17.2 | `W1` | `B::test_existing_minutes_are_never_replaced_without_confirmation` ✱; `test_frontend_wave4_replace_minutes.py::test_replace_prompt_texts_and_single_decision_point` | Um diálogo com o texto certo; zero pedido antes de confirmar |
| CA-DC17.3 | `W1` | os dois testes acima | Só o forte com ata editada, renomeação (ao reprocessar) ou edição aberta. Depois do aceite, o editor não reabre |
| CA-DC17.4 | `W1` | `B::test_existing_minutes_are_never_replaced_without_confirmation` | Sem ata: um toque, zero diálogo. Falha com ata guardada: confirma |
| CA-DC17.5 | `W1` | mesmo teste; N6 | `"Cancelar"` e `Esc`: zero pedido, áudio tocando, foco no botão tocado mesmo com o foco retirado antes |
| CA-DC17.6 | `W1` | mesmo teste; `test_frontend_wave4_replace_minutes.py::test_force_only_after_strong_prompt` | Simples envia `force: false`; `409` abre o forte; cancelar ali não repete o pedido |

**Fala comprida (`CA-100.1`), `test_long_focused_speech_fits_or_shows_its_start`.** Nas quatro janelas (`640x400`, `195x422`, `390x844`, `1280x800`), com a primeira e com a segunda fala:

1. Com o áudio tocando, mostrar a caixa de erro com o texto real só para medir e escondê-la de novo. `livre = innerHeight - (base do player - topo de #audio-player-slot)`. Isso dá o espaço com o player preso, sem precisar rolar.
2. Fixar a altura da fala (`box-sizing: border-box` e `height`, só na página do teste), alinhá-la com `scrollIntoView({ block: "start" })`, dar o foco com `preventScroll` e disparar o erro.
3. Medir depois do erro, com tolerância de 1 px. Nos dois casos, a fala continua com o foco.

| Caso | Altura da fala | Critério | No código de `004c00c6` |
| --- | --- | --- | --- |
| Cabe ✱ | `livre - 4` px | `topo >= base do player` e `fim <= innerHeight` | **Falha nas quatro janelas** |
| Não cabe | `livre + 100` px | `topo` entre a base do player e 8 px abaixo dela | Não precisa falhar |

Referência medida em `390x844`: `livre` = 585 px. Fala de 581 px: hoje vai de 320 a 901 px; com a regra, de 263 a 844 px. Antes de corrigir, rodar o teste sobre `004c00c6` e registrar a falha no PR da `W5`.

### 5.2 Por requisito

| RF | Fatias | Critérios |
| --- | --- | --- |
| RF-01 | `W3` | CA-29.1, CA-29.2, CA-29.3, CA-29.4 |
| RF-02 | `W3` | CA-37.1, CA-37.3 |
| RF-03 | `W3` | CA-37.2 |
| RF-04 | `W2`, `W6` | CA-36.1, CA-36.2, CA-36.3 |
| RF-05 | `W6` | CA-36.4 |
| RF-06 | `W5` | CA-99.1, CA-99.2, CA-99.3 |
| RF-07 | `W5` | CA-100.1, CA-100.2, CA-100.3 |
| RF-08 | `W4`, `W6` | CA-ERR.1, CA-ERR.2, CA-ERR.3 |
| RF-09 | `W6` | CA-N51.1 |
| RF-10 | `W4` | CA-N51.2 |
| RF-11 | `W1` | CA-DC17.1, CA-DC17.2, CA-DC17.3, CA-DC17.4, CA-DC17.5, CA-DC17.6 |

### 5.3 Conferência no navegador

Banco temporário, dados fictícios, nunca o banco real. Antes da `W6`, limpar em DevTools > Application > Storage > Clear site data. Registrar no PR: viewport, passo e resultado.

| Passo | Fatia | O que conferir |
| --- | --- | --- |
| **N1** | `W3` | `390x844` e desktop: abrir com 1 clique e com `Enter`; rede sem pedido novo; fechar pelo botão e por `Esc`; mesmo total no Histórico; abrir com o servidor parado; em `360x800` e `430x932`, `scrollWidth <= clientWidth` |
| **N2** | `W3` | Toque e setas nos dois formulários; corpo do envio nas cinco linhas de D2; alvos `>= 44 px`; seleção visível em escala de cinza; reinício após envio e cancelamento |
| **N3** | `W6` | Rede sem origem externa; `document.fonts.check` das três, online e offline; troca de `v4` para `v5` em perfil que já tinha o app; acentos e `ç` com a fonte certa |
| **N4** | `W6` | Reunião fictícia com `error_code` dos dois tipos e `error_message` antigo |
| **N5** | `W6` | Sessão caducada com ticket inválido mantém o aviso; repetir com rede caída e com ticket válido |
| **N6** | `W1` | `390x844` e desktop, por toque e por teclado: reprocessar e gerar de novo, cancelar e confirmar |

**No G4 final**, o QA repete N1 a N6 no topo da sandbox e mostra a saída dos testes de navegador executados.

**Só em aparelho real**, sem bloquear o G4 e registrado como não verificado até alguém testar: NVDA, VoiceOver e TalkBack; iPhone, iPad e Android; zoom de 200% pelo menu do navegador.

---

## 6. Riscos

| Risco | Como o plano reduz |
| --- | --- |
| **Passo mais arriscado: `W5`.** Corrida entre `/status`, novo toque e pareamento | Teste que segura a resposta, com falha comprovada no código antigo; um só `showError`; revisão atenta |
| Alguma tela substituir a ata sem perguntar | Decisão numa função só; o teste conta pedidos e diálogos em todos os casos, inclusive na falha com ata guardada |
| O sync com a ata com IA desfazer a confirmação | `CA-DC17.*` executados no PR de sync e revisão de quem fez a `W1` (§2.1) |
| Teste de navegador instável no CI | Espera por condição, não por tempo fixo; perfil novo; limite de 30 s. Instabilidade vira correção do teste, nunca skip |
| Fonte com peso ou conteúdo diferente do medido | Limite total, hash da Cinzel e hashes registrados |
| Exceção de e-mail abrir brecha | Um caminho e um hash; o teste prova os dois casos proibidos |
| PWA mostrar arquivo antigo durante a onda | `v5` na última fatia; limpeza no roteiro; aparelho do usuário só recebe a onda completa |
| 401 em `quiet` abrir o pareamento sobre o aviso | O ramo não chama `callApi`; `test_fullstack_e2e.py` já protege |

**Alternativas não escolhidas**

| Alternativa | Por que não |
| --- | --- |
| Uma fatia por issue, em paralelo | Seis mudanças em `app.js` ao mesmo tempo, com conflito em cada merge |
| Uma fatia única | Atrasa a `DC-17` e torna o rollback tudo ou nada |
| `DC-17` depois do exemplo | Mantém a perda de ata por mais tempo |
| `v5` logo na `W2` | As fatias seguintes mudariam o shell com o mesmo número: a PWA ficaria com arquivo antigo |
| Playwright ou Selenium | Dependência nova; o método com a biblioteca padrão já funciona |
| Fazer o sync no meio da onda | Dois syncs e risco de conflito com `S1` e `F1` em andamento |

---

## 7. Rollback

**Onda inteira**, onde ela tiver sido mergeada: `git revert -m 1 --no-edit <merge>`. Sem passo de banco.

| Fatia | Comando | Antes, reverter | Efeito |
| --- | --- | --- | --- |
| `W6` | `git revert -m 1 --no-edit <merge>` | nada | Volta a `v4`: o navegador reinstala o shell. Títulos e mensagens antigas voltam |
| `W5` | idem | `W6`, ou subir o cache | Erro atrasado e fala escondida voltam |
| `W4` | idem | `W6` (o teste compara os textos) | Mensagem antiga nas falhas novas |
| `W3` | idem | `W6` e `W5`, ou subir o cache | Volta o campo numérico; o exemplo some |
| `W2` | idem | `W6` | Voltam as fontes de reserva |
| `W1` | idem | `W6`, `W5` e `W3`, ou subir o cache | **Volta a substituição sem aviso.** Só com motivo forte |
| `W0` | idem | todas | O CI deixa de rodar nesta sandbox |

- **"Subir o cache":** reverter só uma fatia do meio exige, no mesmo PR, `CACHE_NAME` com um número nunca usado e o teste do cache atualizado. Hoje é `cras-atas-shell-v9`: `v6` e `v7` são da ata com IA, e `v8` fica para o sync (§2.1). Depois do sync, é o maior número mais 1.
- Nenhum rollback apaga reunião, ata ou áudio.
