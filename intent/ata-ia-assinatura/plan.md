# plan.md: `ata-ia-assinatura` (gate G3)

- **Slug:** `ata-ia-assinatura`
- **Issue vinculada:** [#105](https://github.com/afcc2000/cras-atas/issues/105)
- **Base aprovada (G2):** spec mergeada em `d9fe2ff2350c127b914eb7ed9ef222d230287482` ([PR #107](https://github.com/afcc2000/cras-atas/pull/107)). Plano original escrito sobre `sandbox/ata-ia-assinatura` @ `0ee004866ee56d766be36f4a000463fd974166c4`, que só acrescenta `intent/BACKLOG.md`
- **Emenda G3 (29/12/2026, teste experimental):** spec emendada no G2 pelo [PR #237](https://github.com/afcc2000/cras-atas/pull/237) (D10, ADR-0015, CA-ATA-15 a CA-ATA-19). As fatias `X1` a `X3` foram planejadas sobre `sandbox/visual-liquid-glass` @ `2497957c81e740b93640f84504d92ac4f12d9094`, que é a **base e o destino** delas
- **Correção da emenda G3 (29/12/2026, prova da migração):** a `X1` ganha duas liberações fechadas, sem mudar RF, CA ou desenho: a expectativa `(None, None, 0)` em `test_ai_contracts.py` e a regeneração de `Docs/avaliacoes/ata-ia/local.json` (§3.1)
- **Artefatos vinculantes:** `intent/ata-ia-assinatura/{intent.md,spec.md,spec-kit.yaml}` · `Docs/adr/0012`, `0013` e `0015`
- **Ponto 16 da spec (quem faz o merge): resolvido**, opção (a). A autorização escrita de `@afcc2000` de 11/12/2026, no `AGENTS.md` do Maestro (fora deste repositório), deixa o Maestro integrar G1 a G4 em `sandbox/*` depois de evidências verdes. Está registrada na descrição do [PR #237](https://github.com/afcc2000/cras-atas/pull/237) e na [#105](https://github.com/afcc2000/cras-atas/issues/105). `main` e G5 continuam só com `@afcc2000`. O texto do item 16 na `spec.md` é anterior a essa conferência
- **Risco:** `alto` (`risk:high`) · **Esforço:** `4` · **WSJF:** `2.75`
- **Data / autoria:** 2026-12-23 · Arquiteto (IA), aprovado no G3. Emenda de 29/12/2026, para aprovação em um novo G3
- **Emenda G3 (29/12/2026, controle pelo celular e login do ChatGPT):** ver a §8 (D11, D12, CA-ATA-20 a 34; fatias `R1`, `R2`, `L1`, `L2`). **Onde divergir das §1 a §7, vale a §8.** Spec pelo [PR #245](https://github.com/afcc2000/cras-atas/pull/245), integrado na sandbox e ainda não em `main`; aprovação em um novo G3
- **Emenda G3 (29/12/2026, login do Claude pelo app):** ver a §9 (D13, CA-ATA-33 e 35 a 40; fatias `C1` e `C2`, depois de `L1` e `L2`). **Onde divergir das §1 a §8, vale a §9.** Spec pelo [PR #248](https://github.com/afcc2000/cras-atas/pull/248), integrado na sandbox e ainda não em `main`; aprovação em um novo G3
- **Emenda G3 (29/12/2026, consentimento durante o login):** ninguém liga um provedor enquanto o login dele está pendente. Muda a §8.4, os testes da CA-ATA-32 (§8.7), os riscos da §8.9 e as §9.3 e §9.6; a spec não muda. Quem implementa a `L1` ou a `C1` relê essas seções. Origem: [review do PR #250](https://github.com/afcc2000/cras-atas/pull/250#pullrequestreview-6554323022)
- **Emenda G3 (30/12/2026, ata só com IA):** ver a §10 (D14, ADR-0021, CA-ATA-41 a 50; fatias `N1` e `N2`). **Onde divergir das §1 a §9, vale a §10**, inclusive na regra de que sem IA o app gera a ata no PC. Só vale depois do G2 da D14 e tem aprovação em um novo G3.
- **Correção da emenda D14 (30/12/2026, testes da `N1`):** a `N1` ganha `tests/unit/test_db_and_lgpd.py` e a regeneração de `Docs/avaliacoes/ata-ia/local.json`, e ficam explícitas duas liberações em testes que já estavam na lista (§10.5). Sem mudar RF, CA, contrato ou desenho. Origem: Dev-1, durante a `N1`
- **Correção da emenda D13 (30/12/2026, testes da `C1`):** a `C1` ganha uma liberação em `tests/unit/test_auth_and_config.py`, que já estava na lista dela: a linha `"CRAS_AI_CLAUDE_LOGIN": "false"` em `PLAN_DEFAULTS` (§9.5). Arquivos, contratos, RF e CA iguais.
- **Emenda G3 (31/12/2026, controle pelo celular ligado por padrão):** ver a §11 (D11 emendada, ADR-0023, CA-ATA-20 e 51; uma fatia, `R3`). **Onde divergir das §1 a §10, vale a §11**, inclusive no padrão de `CRAS_AI_REMOTE_CONTROL` mostrado na §8. Tem aprovação em um novo G3.

> **Uso deste plano:** quem implementa precisa só deste arquivo, da `spec.md`, do `spec-kit.yaml` e da fatia que recebeu. Contratos em §4, testes em §5, rollback em §7. Se algo aqui não bater com o código, pare e devolva ao Maestro: o G3 roda de novo. **Quem recebeu `X1`, `X2` ou `X3`** lê §3.1, §4.12, §5.4 ("Teste experimental do dono") e §7.4. **Quem recebeu `C1` ou `C2`** lê §8.3, §8.4 e §9. **Quem recebeu `R3`** lê só a §11.

### Números

`19` fatias. As `16` originais (`14` em `6` levas, mais a `A2b` e a `A2c`) e, pela emenda G3, `X1`, `X2` e `X3`, uma de cada vez. No máximo `3` em paralelo, `0` arquivos repetidos dentro de uma leva. Situação em 29/12/2026: `15` das `16` originais mergeadas; faltam `X1`, `X2`, `X3` e a `M1`.

**Caminho crítico:** `C0 → K1 → A1 → B1 → B2 → Q2 → M1`. Do teste experimental: `X1 → X2 → X3`, que vem antes da `M1` formal sem ser pré-requisito dela.

**A IA nasce travada.** `PROVIDER_PROFILES` deixa os dois provedores `not_evaluated` em todas as fatias até a `M1`. Com a configuração padrão, o servidor recusa ligar (`409 ai_not_available`) e o app gera a ata no PC, como hoje. Nenhum merge antes da `M1` muda esse padrão. A única exceção é o teste experimental (§4.12): depois de `X1` a `X3`, o dono pode ligar `CRAS_AI_EXPERIMENTAL` no `.env` do PC. Isso promove `not_evaluated` a `experimental`, nunca a `ready`, e o texto só sai com o aceite `2026-12-exp` feito no PC e a versão exata do CLI.

### Spec × código da base

Nenhum item abaixo contradiz a spec a ponto de parar o plano. São lacunas ou detalhes que ela não fixou, resolvidos sempre pelo lado mais rígido. **Aprovar o G3 aprova estas leituras.**

| # | Na spec | No código ou no experimento | Como o plano resolve |
| --- | --- | --- | --- |
| 1 | D7 compara `updated_at` e `is_edited` antes de gravar | `now_iso()` tem resolução de 1 segundo: duas edições no mesmo segundo ficam iguais | Compara os dois **e** o conteúdo, por uma impressão digital da ata dentro da transação (§4.3). Mesmo `409 minutes_changed` |
| 2 | CI só precisa disparar nesta sandbox | O job atual não roda `tests/integration` nem `verify-frontend-static.ps1`, que provam vários CA | `C0` também inclui os dois. Medido no PC: 636 testes unitários em 30 s e 12 de integração em 12 s; o limite do job é 15 min |
| 3 | CSP com 6 diretivas | O player toca áudio do endereço configurável do PC, que ficaria bloqueado | Acrescenta `media-src` e fecha o resto com `default-src 'self'` (§4.8). Esse cabeçalho exato foi testado no app atual sem violação: abrir Gravar, histórico, reunião, player tocando, QR, chamada de imprimir e baixar. Faltou gravar de verdade e a impressão real: ficam para a QA (§5.3) |
| 4 | Service Worker não é citado na CSP | O shell é *cache-first*: a página antiga volta do cache **sem** o cabeçalho novo | Toda fatia que muda o shell sobe `CACHE_NAME` (§4.8) |
| 5 | Excluir a reunião encerra a chamada | `worker.cancel` só alcança job em fila ou em execução, não uma regeneração síncrona | O runtime de IA tem cancelamento próprio por reunião (§4.6) |
| 6 | Desligamento sem processo órfão | O `uvicorn` espera a requisição em andamento antes de avisar o app. Medido: a rota lenta segurou a parada até o fim; com limite de 3 s, parou em 3,2 s | `start-local.ps1` ganha `--timeout-graceful-shutdown 5`, e o runtime de IA encerra antes do worker (`B1`) |
| 7 | `availability` existe, mas sem dizer quem a muda | Não há mecanismo na base | Constante no código (§4.2): `PROVIDER_PROFILES` só muda no PR da `M1`, e nenhuma rota da API muda `availability`. Exceção única, D10: `CRAS_AI_EXPERIMENTAL` no `.env` do PC promove `not_evaluated` a `experimental` (§4.12) |
| 8 | D9 pede testes no app, mas o app recusa provedor `not_evaluated` | Ordem circular | As 30 chamadas usam o conector direto, por script. Os testes no app rodam na **branch da `M1`**, antes do merge dela (§5.4) |
| 9 | O nome do modelo e o caminho do CLI ficam "em configuração do PC" | Sem nomes de chave | Quatro chaves novas, vazias por padrão (§4.1) |
| 10 | `MinutesPrompt` leva a instrução; o Claude Code recebe **arquivo** | `--system-prompt-file` e, no Codex, `model_instructions_file` pedem caminho | O campo é o caminho do arquivo dentro do pacote (§4.2) |
| 11 | Conflito com a Onda 4 em `db.py` | A Onda 4 não muda `db.py`. Muda `app.js`, `worker.py`, `start-local.ps1`, `app.css` e 4 testes, que a spec não lista | Tabela completa em §2.2 |
| 12 | Responsável fora da evidência: "Senão, `A definir`" | Pode ser lido como trocar ou como reprovar | **Reprova.** O valor aceito fora da evidência é só o próprio `"A definir"`, o que mantém "toda reprovação descarta a resposta inteira" |
| 13 | A aba se chama "Configurações" (RF-02) | `@afcc2000` decidiu em 23/12/2026, na [#105](https://github.com/afcc2000/cras-atas/issues/105), que ela aparece como **"Ajustes"** | Rótulo, título e textos que citam a aba usam "Ajustes". A rota `configuracoes`, `view-configuracoes` e os demais ids não mudam. A spec fica como está |
| 14 | A linha de envio (`T1`) aparece ao gravar e ao regenerar (D8) | Reprocessar também manda o texto à empresa | `T1` aparece também ao reprocessar (§4.9). É só um aviso a mais: nenhuma regra da spec muda |
| 15 | D9 pede "fato sem suporte exibido, inclusive no resumo = 0" | Não diz quem lê, onde anota nem o que conta como fato sem suporte | A QA lê **todas** as atas exibidas, sem saber o motor, e responde na folha. Sem resposta fica pendente e bloqueia; nunca vale 0. Suporte é o que está na reunião inteira, não só na fala citada (§4.10) |
| 16 | Campos de data do sistema não saem | `clean_title`, em `routes/meetings.py`, põe "Reunião de dd/mm/aaaa hh:mm" quando o título vem vazio, e o título é enviado | O código não muda. A spec, este plano e a documentação da `D1` declaram a exceção |
| 17 | A linha de envio (`T1`) aparece ao importar (D8, emenda de 23/12/2026) | O formulário de importar não passa pelo consentimento de gravação e hoje não avisa | A `F2` põe `T1` no formulário, antes do botão de enviar (§4.9) |
| 18 | A confirmação da Onda 4 só recebe textos novos (D8) | `test_frontend_wave4_replace_minutes.py` exige o texto literal das chamadas e dos dois envios. A frase "passam sem edição", deste plano, era falsa | `replaceMinutesPrompt` não muda. A `F2` completa a mensagem por fora e troca só **duas** asserções, em lista fechada (§4.9) |
| 19 | D10 pede "a fatia do caminho experimental" | Mexe em contratos, banco, conector, autorização e tela: um PR só misturaria risco alto com texto | Uma fatia da spec vira três PRs em ordem: `X1` (inerte), `X2` (ativação) e `X3` (tela e documentos). A reversão continua um comando, em ordem inversa (§7.4) |
| 20 | D10 diz que `routes/export.py` exclui o campo novo | Esse arquivo não existe. A exportação é `services/export.py` | A `X1` muda `services/export.py` |
| 21 | D10 cita `worker.py` e `routes/meetings.py` no registro de `provider_experimental` | Os dois já gravam o `MinutesOut` que o runtime devolve, e o plano B parte da ata local | O runtime marca o campo (§4.12). Os dois arquivos **não mudam**. A prova é por rota: geração, regeneração e plano B |
| 22 | D10 pede a versão exata antes de cada envio | A faixa do perfil de código do Claude (`2.1.259` a `2.2.0`) aceitaria a `2.1.332`. Se o perfil fosse recalculado no meio do pedido, o envio poderia cair na regra da faixa | **Uma fotografia do perfil por pedido**, usada no estado, no conector e no registro. O conector reconfere o hash de `ata.md` depois do preflight (§4.12) |
| 23 | A linha de envio e a confirmação precisam dizer "em teste" (D10) | `/health` tem 11 campos fechados e não diz a disponibilidade | `/health` não muda. Com IA ativa, a tela consulta `GET /api/v1/ai` pelo `getAiSettings()` que já existe; se a consulta falhar, mostra a frase de teste (nunca o contrário) |
| 24 | D10 deixa a `M1` intacta | Se a `M1` reprovar um provedor, ele continuaria em `EXPERIMENTAL_PROFILES`, e a flag voltaria a ligá-lo, contra o "Não pode ser ligado" dos documentos | A `M1` não muda. Antes de mergeá-la com um provedor reprovado (ou se o teste experimental mostrar vazamento ou leitura de disco), uma fatia pequena própria tira o provedor de `EXPERIMENTAL_PROFILES`. No segundo caso, desligar a flag vem primeiro |

---

## 1. Arquivos que mudam

| Caminho | Ação | Fatia(s) | Responsabilidade |
| --- | --- | --- | --- |
| `.github/workflows/ci.yml` | alterado | `C0` | Dispara nesta sandbox; roda integração com dublês e a verificação estática |
| `tests/fixtures/minutes_eval/__init__.py`, `tests/fixtures/minutes_eval/scoring.py`, `tests/fixtures/minutes_eval/README.md`, `tests/fixtures/minutes_eval/corpus/*.json`, `tests/fixtures/minutes_eval/gabarito/*.json` | novo | `Q1` | 10 transcrições fictícias, gabarito e cálculo das métricas |
| `Docs/avaliacoes/ata-ia/local.json` | novo | `Q1` | Medida do motor local, com o hash do gabarito |
| `tests/unit/test_minutes_eval.py` | novo | `Q1` | Corpus, gabarito e métricas |
| `backend/cras_atas/schemas.py` | alterado | `K1` | Provedores, códigos, contratos das rotas e campos novos |
| `backend/cras_atas/db.py` | alterado | `K1` | Tabelas, colunas, migração e gravação protegida |
| `backend/cras_atas/config.py`, `.env.example` | alterado | `K1` | Cinco chaves novas, nenhuma de credencial |
| `.env.example` | alterado | `F2` | **Só** a linha de comentário que cita a aba: "Configuracoes" vira "Ajustes" |
| `backend/cras_atas/services/export.py` | alterado | `K1` | Exclui os dois campos novos do JSON |
| `backend/cras_atas/services/ai/__init__.py`, `backend/cras_atas/services/ai/contracts.py` | novo | `K1` | Interface do conector, erros e perfil dos provedores |
| `backend/cras_atas/services/ai/contracts.py` | alterado | `M1` | **Só** `PROVIDER_PROFILES` |
| `scripts/rollback_ai_minutes.py` | novo | `K1` | Cópia do banco e troca de provedor (§7.2) |
| `tests/unit/test_ai_contracts.py` | novo | `K1` | Contratos, migração e rollback |
| `tests/unit/test_db_and_lgpd.py`, `tests/unit/test_minutes_and_export.py`, `tests/unit/test_auth_and_config.py` | alterado | `K1` | Colunas esperadas, chaves do JSON e chaves do `.env` |
| `backend/cras_atas/services/ai/connector.py` | novo | `A1` | Claude Code e Codex CLI |
| `backend/cras_atas/services/ai/process.py` | novo | `A1` | Processo isolado com Job Object |
| `tests/fixtures/fake_ai_cli.py`, `tests/unit/test_ai_connector.py`, `tests/unit/test_ai_process.py` | novo | `A1` | CLI falso e provas de isolamento |
| `backend/cras_atas/services/ai/minutes_ai.py`, `backend/cras_atas/services/ai/fidelity.py` | novo | `A2` | Monta o pedido e valida a resposta |
| `backend/cras_atas/services/ai/instructions/ata.md` | novo | `A2` | Instrução fixa, usada nos dois provedores |
| `tests/unit/test_ai_minutes.py` | novo | `A2` | Uma prova por regra de D4 |
| `backend/cras_atas/services/ai/fidelity.py`, `backend/cras_atas/services/ai/instructions/ata.md`, `tests/unit/test_ai_minutes.py` | alterado | `A2b` | Cinco ajustes da review final da `A2` (§4.5) |
| `backend/cras_atas/services/ai/fidelity.py`, `tests/unit/test_ai_minutes.py` | alterado | `A2c` | Três ajustes da review da `A2b` (§4.5) |
| `backend/cras_atas/security_headers.py` | novo | `S1` | CSP nas respostas fora de `/api/` |
| `backend/cras_atas/main.py` | alterado | `S1`, `B1` | `S1`: middleware. `B1`: conectores, rotas e desligamento |
| `frontend/sw.js` | alterado | `S1`, `F1`, `F2` | `CACHE_NAME` e, na `F1`, dois arquivos novos no shell |
| `tests/unit/test_security_headers.py` | novo | `S1` | CSP e regressão |
| `tests/unit/test_frontend_shell_cache.py` | novo, depois alterado | `S1`, `F1`, `F2` | **Único** lugar com o número exato do cache |
| `tests/unit/test_frontend_wave2_safety.py`, `tests/unit/test_frontend_wave3_player.py`, `tests/unit/test_frontend_wave3_progress.py`, `tests/integration/test_fullstack_e2e.py` | alterado | `S1` | Só o literal `v4` vira padrão (§4.8) |
| `backend/cras_atas/services/ai/settings.py`, `backend/cras_atas/services/ai/runtime.py` | novo | `B1` | Escolha, vaga única, cancelamento e estado |
| `backend/cras_atas/routes/ai.py` | novo | `B1` | Rotas de D5 |
| `backend/cras_atas/routes/health.py` | alterado | `B1` | Motor ativo de verdade |
| `scripts/start-local.ps1` | alterado | `B1` | Uma opção na linha do `uvicorn` |
| `tests/unit/test_ai_routes.py`, `tests/unit/test_ai_runtime.py` | novo | `B1` | Rotas, vaga, desligar e parada |
| `frontend/js/ai-settings.js`, `frontend/js/ai-text.js` | novo | `F1` | Aba Ajustes; textos e links num só lugar |
| `frontend/js/ai-text.js` | alterado | `F2` | `T1` a `T6`, a função que completa a mensagem e os textos `notFound` e `loadFailed`, **fora** dos marcadores do aviso: `AI_CONSENT_VERSION` não muda |
| `frontend/js/ai-settings.js` | alterado | `F2` | **Só** esconder a introdução quando vale o `.env` (§4.9) |
| `frontend/js/api.js` | alterado | `F1` | Chamadas de IA e `engine` na regeneração |
| `frontend/index.html`, `frontend/js/app.js`, `frontend/css/app.css` | alterado | `F1`, `F2` | `F1`: aba e diálogo de ligar. `F2`: avisos e ata |
| `tests/unit/test_frontend_ai_settings.py` | novo | `F1` | Aba, diálogo e textos obrigatórios |
| `scripts/run_minutes_eval.py`, `tests/unit/test_run_minutes_eval.py` | novo | `E1` | Avaliação em partes, isolamento e relatório |
| `backend/cras_atas/services/worker.py`, `backend/cras_atas/routes/meetings.py` | alterado | `B2` | Motor por pedido, plano B, regenerar e excluir |
| `tests/unit/test_ai_minutes_flow.py` | novo | `B2` | Erros, 5 casos e concorrência |
| `frontend/js/views.js` | alterado | `F2` | Motor da ata, motivo, regenerar e Privacidade |
| `tests/unit/test_frontend_ai_minutes.py` | novo | `F2` | Rótulos, avisos e confirmação |
| `tests/integration/test_frontend_ai_minutes_browser.py` | novo | `F2` | Os 6 casos de §4.9 no navegador, com a IA ligada |
| `tests/unit/test_frontend_wave4_replace_minutes.py` | alterado | `F2` | **Só** as duas asserções da lista fechada (§4.9) |
| `Docs/PRIVACY.md`, `README.md` | alterado | `D1` | Envio opcional, uso pessoal e como desligar |
| `Docs/ATA-COM-IA.md` | novo | `D1` | Guia de uso e o roteiro único da `M1` |
| `tests/unit/test_ai_docs.py` | novo | `D1` | Frases obrigatórias na documentação |
| `README.md`, `Docs/PRIVACY.md`, `Docs/ATA-COM-IA.md`, `tests/unit/test_ai_docs.py` | alterado | `M1` | **Só** a situação da avaliação de cada provedor e o teste dela (§5.4, passo 8) |
| `tests/integration/test_ai_minutes_e2e.py` | novo | `Q2` | Ciclo completo com dublês, iscas e rede bloqueada |
| `Docs/avaliacoes/ata-ia/claude.json`, `Docs/avaliacoes/ata-ia/chatgpt.json`, `Docs/avaliacoes/ata-ia/RELATORIO.md` | novo | `M1` | Resultado da avaliação |
| `backend/cras_atas/config.py`, `.env.example` | alterado | `X1` | Flag `CRAS_AI_EXPERIMENTAL`, padrão `false` |
| `backend/cras_atas/schemas.py`, `backend/cras_atas/db.py`, `backend/cras_atas/services/export.py` | alterado | `X1` | Valor `experimental`, campo e coluna `provider_experimental`, fora do JSON exportado |
| `backend/cras_atas/services/ai/contracts.py`, `backend/cras_atas/services/ai/connector.py` | alterado | `X1` | Perfis experimentais, hash da instrução e versão exata |
| `tests/unit/{test_ai_contracts,test_ai_connector,test_db_and_lgpd,test_minutes_and_export,test_auth_and_config}.py` | alterado | `X1` | Provas e campos esperados |
| `Docs/avaliacoes/ata-ia/local.json` | alterado, **só por regeneração** | `X1` | Chave nova `provider_experimental` na saída de cada caso (§3.1) |
| `backend/cras_atas/services/ai/settings.py`, `backend/cras_atas/services/ai/runtime.py`, `backend/cras_atas/routes/ai.py` | alterado | `X2` | Estado utilizável, aviso por disponibilidade e marcação da ata |
| `tests/unit/{test_ai_routes,test_ai_runtime,test_ai_minutes_flow}.py`, `tests/integration/test_ai_minutes_e2e.py` | alterado | `X2` | CA-ATA-15 a CA-ATA-19 no servidor |
| `frontend/js/{ai-text,ai-settings,app}.js`, `frontend/sw.js` | alterado | `X3` | Aviso, rótulo, linha de envio e cache novo |
| `frontend/js/views.js`, `frontend/index.html`, `frontend/css/app.css` | alterado, **só se preciso** | `X3` | Lugar do rótulo no visual atual, sem estilo novo de página |
| `tests/unit/{test_frontend_ai_settings,test_frontend_ai_minutes,test_frontend_shell_cache}.py`, `tests/integration/test_frontend_ai_minutes_browser.py` | alterado | `X3` | Provas de tela, hash do aviso e cache |
| `README.md`, `Docs/PRIVACY.md`, `Docs/ATA-COM-IA.md`, `tests/unit/test_ai_docs.py` | alterado | `X3` | Estado experimental, sem afirmar qualidade aprovada |

**Fora da lista = não mexe.** `pyproject.toml`, `uv.lock`, `backend/cras_atas/services/minutes.py`, `backend/cras_atas/auth.py`, `backend/cras_atas/logging_utils.py`, `frontend/js/{export,player,recorder}.js` e `frontend/css/{print,tokens}.css` ficam intactos. Zero dependência nova. As listas de CORS em `main.py` também não mudam: sem `PUT` e sem `X-Cras-Local`, o preflight de outra origem falha.

**Em `X1` a `X3` também não mudam:** `services/worker.py`, `routes/meetings.py`, `routes/health.py`, `main.py`, `services/ai/{minutes_ai,fidelity,process}.py`, `services/ai/instructions/ata.md` (o hash fixado depende dele), `frontend/js/api.js`, `scripts/run_minutes_eval.py`, `tests/unit/test_run_minutes_eval.py` e `tests/integration/browser_harness.py`.

`Docs/STATE.md` é alterado por PR de docs do Maestro ou do Release, e pelo PR de plano do G3; `intent/BACKLOG.md` é do Produto.

---

## 2. Ordem do trabalho

```mermaid
flowchart TD
  C0["C0 · CI nesta sandbox<br/>Dev-3 · mergeada primeiro"]
  Q1["Q1 · Corpus, gabarito, motor local<br/>QA"]
  K1["K1 · Contratos e banco<br/>sênior · Dev-1"]
  A1["A1 · Conector e isolamento<br/>sênior · Dev-1"]
  A2["A2 · Pedido e validação<br/>sênior · Dev-2"]
  A2b["A2b · Ajuste da validação<br/>sênior · Dev-2"]
  A2c["A2c · Contato e tempo<br/>sênior · Dev-2"]
  S1["S1 · CSP<br/>Dev-3"]
  B1["B1 · Estado, vaga e rotas<br/>sênior · Dev-1"]
  F1["F1 · Aba Ajustes<br/>Dev-2"]
  E1["E1 · Executor da avaliação<br/>Dev-3"]
  B2["B2 · Ata usa a IA<br/>sênior · Dev-1"]
  F2["F2 · Tela da ata e avisos<br/>sênior · Dev-1"]
  D1["D1 · Privacidade e roteiro<br/>Dev-3"]
  Q2["Q2 · Ciclo completo com dublês<br/>QA"]
  M1["M1 · Etapa manual do André<br/>sênior · Dev-1 prepara o PR"]
  C0 --> Q1 & K1
  K1 --> A1 & A2 & S1
  Q1 --> A2
  A1 & A2 & S1 --> B1
  K1 & S1 --> F1
  A1 & A2 & Q1 --> E1
  B1 --> B2
  F1 --> F2
  F1 & E1 --> D1
  A2 --> A2b --> A2c
  B2 & F2 & D1 & A2c --> Q2
  Q2 & E1 & A2c --> M1
```

| Leva | Fatias | Condição para mergear |
| --- | --- | --- |
| **1** | `C0`, `Q1`, `K1` | `C0` entra primeiro. `Q1` e `K1` podem ser escritas junto, mas só são mergeadas depois de atualizar a branch e com o CI verde |
| **2** | `A1`, `A2`, `S1` | `K1` mergeada; para a `A2`, também a `Q1` |
| **3** | `B1`, `F1`, `E1` | Leva 2 mergeada |
| **3b** | `A2b` | `A2` mergeada. Começa quando uma fatia em andamento terminar (máximo de 3 em paralelo) e não segura a leva 4 |
| **3c** | `A2c` | `A2b` mergeada. Pode andar junto com a leva 4, sem arquivo em comum, dentro do máximo de 3 em paralelo |
| **4** | `B2`, `F2`, `D1` | Leva 3 mergeada. Para a `F2`, também o sync com a Onda 4 ([PR #152](https://github.com/afcc2000/cras-atas/pull/152), já mergeado) |
| **5** | `Q2` | Leva 4 e `A2c` mergeadas |
| **6** | `M1` | `Q2` verde. Depois dela, pacote do G5 |

**Regra do CI:** nenhuma fatia além da `C0` é mergeada sem o job `verify` ativo e verde no último commit.

**Branches e merge:** `feat/ata-ia-<fatia>` a partir da ponta da sandbox; PR para `sandbox/ata-ia-assinatura`; sempre **merge commit** (`gh pr merge --merge`), nunca squash ou rebase, porque o rollback usa `git revert -m 1`.

### 2.1 Ordem com a Onda 4

**Situação em 24/12/2026: sync feito.** A Onda 4 inteira (`44a26bee`) entrou no [PR #152](https://github.com/afcc2000/cras-atas/pull/152), merge `4696773e`, com o cache `v8`. Falta a `F2`, que parte dessa ponta ou de uma mais nova: a confirmação (`replaceMinutesPrompt`) já existe, e a `F2` só completa os textos (§4.9).

A opção de a `F2` entrar antes do sync deixou de existir. Se a Onda 4 receber outra correção, vale a mesma regra: sync em `integ/ata-ia-onda4-sync-<data>`, com merge commit e a bateria completa (§5), **sem** a `F2` aberta. Os testes `CA-DC17.*` rodam no PR do sync e no da `F2`, sem skip.

### 2.2 Pontos de conflito

| Arquivo | Onda 4 | Esta frente | Como resolver |
| --- | --- | --- | --- |
| `frontend/sw.js` | 3 fontes no `APP_SHELL`; reserva o cache `v5` | `S1` usou `v6`, `F1` `v7` (mais 2 arquivos), o sync `v8`; a `F2` usa `v9` | União das listas. Cache = maior número das duas frentes **+ 1**. Nunca reutilizar número |
| `frontend/index.html` | `example-dialog`, `#btn-example`, participantes, `<title>` | Aba e `view-configuracoes`, `ai-consent-dialog`, linha no `consent-dialog` e no formulário de importar, Privacidade e rodapé | Manter os dois lados. No `consent-dialog`, a linha da IA fica logo antes da caixa de consentimento. No formulário de importar, a `W3` trocou o campo de participantes por `#import-speakers`; a linha da IA fica depois de `#import-advanced-options` e antes do botão, sem conflito de texto (§5.5) |
| `frontend/js/views.js` | Textos de erro da transcrição, `confirmWithDialog` com `opener`, fim de `confirmIfEdited` | Motor da ata, regenerar, Privacidade | Manter os dois lados. `confirmIfEdited` não volta |
| `frontend/js/app.js` | `readSpeakers`, `askConsent`, `ROUTE_TITLES`, título, erro do player, `handleReprocess`, `handleRegenerate`, `replaceMinutesPrompt` | `ROUTE_TITLES`, `parseRoute`, `askConsent`, `handleRegenerate`, `handleReprocess`, `bindImport` | **Três pontos reais.** `askConsent`: somar os parâmetros. `ROUTE_TITLES`: somar as entradas. `handleReprocess` e `handleRegenerate`: a decisão de confirmar fica só em `replaceMinutesPrompt`; `engine`, `outcome` e os textos vêm desta frente. Escolher um lado inteiro é errado: um perde a confirmação, o outro perde o aviso de envio. Em `bindImport`, manter também `syncSpeakers` e `resetSpeakers` da `W3` |
| `backend/cras_atas/services/worker.py` | Constantes de mensagem | Motor por pedido e pausa do relógio | Trechos distantes. Manter os dois |
| `scripts/start-local.ps1` | Só o comentário da linha 6 | `B1`: uma opção na linha do `uvicorn` | Trechos distantes. Manter os dois |
| `backend/cras_atas/db.py`, `README.md`, `Docs/PRIVACY.md`, `.env.example` | **Não muda** | `K1`, `D1`, `F2`, `M1` | Sem conflito |
| `frontend/css/app.css` | Estilos próprios | Estilos próprios | Manter os dois |
| `.github/workflows/ci.yml` | Gatilho da sandbox dela | `C0` | As duas sandboxes nos gatilhos |
| 4 testes com `v4` (§1) | Trocariam para `v5` | Viram padrão `v\d+` na `S1` | Fica o padrão. Número exato só em `test_frontend_shell_cache.py`, que as duas frentes criam: fica o daqui, com o número novo e a lista unida |

### 2.3 Emenda G3: ordem do teste experimental

```mermaid
flowchart LR
  X1["X1 · Contratos, versão exata e banco<br/>sênior · Dev-1"] --> X2["X2 · Estado, consentimento e rotas<br/>sênior · Dev-1"]
  X2 --> X3["X3 · Tela, rótulo e documentos<br/>sênior · Dev-1"]
  X3 --> T["Teste do dono na sandbox<br/>PC e celular pareado"]
  T -. não substitui .-> M1["M1 · Avaliação formal"]
```

| Leva | Fatia | Condição para mergear |
| --- | --- | --- |
| **X-1** | `X1` | Este plano aprovado no G3; CI verde no último commit |
| **X-2** | `X2` | `X1` mergeada |
| **X-3** | `X3` | `X2` mergeada |

- **Uma de cada vez**, mesmo sem arquivo em comum: cada fatia usa o contrato da anterior.
- **Branches:** `feat/ata-ia-x1`, `-x2` e `-x3`, a partir da ponta de `sandbox/visual-liquid-glass`; PR para ela; **merge commit**, como nas outras fatias.
- **Gates por fatia (G4):** QA independente, Revisor e CI verde.
- **A flag só é ligada depois da `X3`.** Entre a `X2` e a `X3` o servidor já aceita o aceite `2026-12-exp`, mas a tela antiga manda `2026-12` e recebe `409`. Ninguém liga sem o aviso novo.
- **Frente visual na mesma branch:** se `frontend/` avançar durante a `X3`, a branch recebe a base por merge, e o cache vai para o maior número das duas **+ 1**.

---

## 3. Fatias

| Fatia | Leva | Arquivos | Depende de | RFs / CAs | Risco | Perfil | Dono |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **C0** CI nesta sandbox | 1 | `.github/workflows/ci.yml` | nenhuma | Apoia CA-ATA-11 e CA-ATA-14 | baixo | padrão | Dev-3 |
| **Q1** Corpus, gabarito e motor local | 1 | `tests/fixtures/minutes_eval/*`, `Docs/avaliacoes/ata-ia/local.json`, `tests/unit/test_minutes_eval.py` | C0 | RF-12; CA-ATA-09 | médio | padrão | QA |
| **K1** Contratos e banco | 1 | `backend/cras_atas/{schemas,db,config}.py`, `backend/cras_atas/services/export.py`, `backend/cras_atas/services/ai/{__init__,contracts}.py`, `.env.example`, `scripts/rollback_ai_minutes.py`, `tests/unit/{test_ai_contracts,test_db_and_lgpd,test_minutes_and_export,test_auth_and_config}.py` | C0 | RF-01, RF-03, RF-05, RF-07; CA-ATA-01, CA-ATA-05 | alto (migração) | **sênior** | **Dev-1** |
| **A1** Conector e isolamento | 2 | `backend/cras_atas/services/ai/{connector,process}.py`, `tests/fixtures/fake_ai_cli.py`, `tests/unit/{test_ai_connector,test_ai_process}.py` | K1 | RF-05, RF-09; CA-ATA-06, CA-ATA-11, CA-ATA-12 | alto (conta e processo) | **sênior** | **Dev-1** |
| **A2** Pedido e validação | 2 | `backend/cras_atas/services/ai/{minutes_ai,fidelity}.py`, `backend/cras_atas/services/ai/instructions/ata.md`, `tests/unit/test_ai_minutes.py` | K1, Q1 | RF-08; CA-ATA-08 | médio | **sênior** | Dev-2 |
| **S1** CSP | 2 | `backend/cras_atas/security_headers.py`, `backend/cras_atas/main.py`, `frontend/sw.js`, `tests/unit/{test_security_headers,test_frontend_shell_cache,test_frontend_wave2_safety,test_frontend_wave3_player,test_frontend_wave3_progress}.py`, `tests/integration/test_fullstack_e2e.py` | K1 (só ordem) | RF-11; CA-ATA-11, CA-ATA-14 | médio | padrão | Dev-3 |
| **B1** Estado, vaga e rotas | 3 | `backend/cras_atas/services/ai/{settings,runtime}.py`, `backend/cras_atas/routes/{ai,health}.py`, `backend/cras_atas/main.py`, `scripts/start-local.ps1`, `tests/unit/{test_ai_routes,test_ai_runtime}.py` | A1, A2, S1 | RF-01, RF-02, RF-03, RF-04, RF-05, RF-11, RF-12; CA-ATA-02, CA-ATA-03, CA-ATA-04, CA-ATA-10, CA-ATA-11, CA-ATA-12 | alto (autorização) | **sênior** | **Dev-1** |
| **F1** Aba Ajustes | 3 | `frontend/js/{ai-settings,ai-text,api,app}.js`, `frontend/index.html`, `frontend/css/app.css`, `frontend/sw.js`, `tests/unit/{test_frontend_ai_settings,test_frontend_shell_cache}.py` | K1, S1 | RF-02, RF-03, RF-04, RF-05, RF-11, RF-13; CA-ATA-02, CA-ATA-04, CA-ATA-13, CA-ATA-14 | médio | padrão | Dev-2 |
| **E1** Executor da avaliação | 3 | `scripts/run_minutes_eval.py`, `tests/unit/test_run_minutes_eval.py` | A1, A2, Q1 | RF-12; CA-ATA-08, CA-ATA-09, CA-ATA-10 | médio | padrão | Dev-3 |
| **A2b** Ajuste da validação | 3b | `backend/cras_atas/services/ai/fidelity.py`, `backend/cras_atas/services/ai/instructions/ata.md`, `tests/unit/test_ai_minutes.py` | A2 | RF-08; CA-ATA-08 | médio | **sênior** | Dev-2 |
| **A2c** Contato e tempo da validação | 3c | `backend/cras_atas/services/ai/fidelity.py`, `tests/unit/test_ai_minutes.py` | A2b | RF-08; CA-ATA-08 | médio | **sênior** | Dev-2 |
| **B2** Ata usa a IA | 4 | `backend/cras_atas/services/worker.py`, `backend/cras_atas/routes/meetings.py`, `tests/unit/test_ai_minutes_flow.py` | B1 | RF-01, RF-04, RF-06, RF-07, RF-09, RF-10; CA-ATA-01, CA-ATA-03, CA-ATA-05, CA-ATA-06, CA-ATA-07 | alto (dado do usuário) | **sênior** | **Dev-1** |
| **F2** Tela da ata e avisos | 4 | `frontend/js/{views,app,ai-text,ai-settings}.js`, `frontend/index.html`, `frontend/css/app.css`, `frontend/sw.js`, `.env.example` (um comentário), `tests/unit/{test_frontend_ai_minutes,test_frontend_shell_cache,test_frontend_wave4_replace_minutes}.py`, `tests/integration/test_frontend_ai_minutes_browser.py` | F1 e o sync (PR #152) | RF-06, RF-07, RF-10, RF-13; CA-ATA-01, CA-ATA-05, CA-ATA-06, CA-ATA-07, CA-ATA-13, CA-ATA-14 | médio | **sênior** | **Dev-1** |
| **D1** Privacidade e roteiro | 4 | `Docs/PRIVACY.md`, `README.md`, `Docs/ATA-COM-IA.md`, `tests/unit/test_ai_docs.py` | F1, E1 | RF-13; CA-ATA-13 | baixo | padrão | Dev-3 |
| **Q2** Ciclo completo com dublês | 5 | `tests/integration/test_ai_minutes_e2e.py` | B2, F2, D1, A2c | Todos os RF; CA-ATA-01 a CA-ATA-08, CA-ATA-10, CA-ATA-11, CA-ATA-12 | médio | padrão | QA |
| **M1** Etapa manual do André | 6 | `backend/cras_atas/services/ai/contracts.py`, `Docs/avaliacoes/ata-ia/{claude.json,chatgpt.json,RELATORIO.md}`; só a situação da avaliação em `README.md`, `Docs/PRIVACY.md`, `Docs/ATA-COM-IA.md` e `tests/unit/test_ai_docs.py` | Q2, E1, A2c | RF-12, RF-13; CA-ATA-02, CA-ATA-05, CA-ATA-08, CA-ATA-09, CA-ATA-10, CA-ATA-12, CA-ATA-13, CA-ATA-14 | alto (conta real) | **sênior** | **Dev-1** prepara o PR, QA mede, `@afcc2000` executa |

**Fatias da emenda G3** (teste experimental):

| Fatia | Leva | Arquivos | Depende de | RFs / CAs | Risco | Perfil | Dono |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **X1** Contratos, versão exata e banco | X-1 | `backend/cras_atas/{config,schemas,db}.py`, `backend/cras_atas/services/export.py`, `backend/cras_atas/services/ai/{contracts,connector}.py`, `.env.example`, `tests/unit/{test_ai_contracts,test_ai_connector,test_db_and_lgpd,test_minutes_and_export,test_auth_and_config}.py`, `Docs/avaliacoes/ata-ia/local.json` (só regenerado) | Este G3 | RF-03, RF-07, RF-12; CA-ATA-15, CA-ATA-17, CA-ATA-18, CA-ATA-19 | alto (migração e envio) | **sênior** | **Dev-1** |
| **X2** Estado, consentimento e rotas | X-2 | `backend/cras_atas/services/ai/{settings,runtime}.py`, `backend/cras_atas/routes/ai.py`, `tests/unit/{test_ai_routes,test_ai_runtime,test_ai_minutes_flow}.py`, `tests/integration/test_ai_minutes_e2e.py` | X1 | RF-01, RF-03, RF-04, RF-06, RF-07, RF-09, RF-10, RF-12; CA-ATA-15 a CA-ATA-19 | alto (autorização e dado enviado para fora) | **sênior** | **Dev-1** |
| **X3** Tela, rótulo e documentos | X-3 | `frontend/js/{ai-text,ai-settings,app}.js`, `frontend/sw.js`, `tests/unit/{test_frontend_ai_settings,test_frontend_ai_minutes,test_frontend_shell_cache,test_ai_docs}.py`, `tests/integration/test_frontend_ai_minutes_browser.py`, `README.md`, `Docs/{PRIVACY,ATA-COM-IA}.md`; se preciso, `frontend/js/views.js`, `frontend/index.html`, `frontend/css/app.css` | X2 | RF-02, RF-06, RF-07, RF-10, RF-13; CA-ATA-16, CA-ATA-17, CA-ATA-18 | alto (consentimento) | **sênior** | **Dev-1** |

**Ponto de atenção de política:** as instruções da squad mandam toda fatia sênior para o Dev-1. `A1` e `A2` são sênior e cabem na mesma leva.

- **Opção A (recomendada):** `A1` no Dev-1, porque o risco é alto, e `A2` no Dev-2, com revisão sênior. É uma função pura, sem processo nem rede. A Onda 3 já fez assim com a `B1`. Mantém 6 levas. A `A2b` e a `A2c` seguem a mesma escolha: mesmo arquivo, mesmo Dev.
- **Opção B:** Dev-1 faz `A1` e depois `A2`. Cumpre a regra ao pé da letra e soma uma leva.

`X1` a `X3` não têm esse conflito: são sequenciais e todas do Dev-1.

### 3.1 `X1` a `X3`: o que muda e como provar

Vale para as três: nenhuma chamada real a provedor nos testes (só CLI falso e conector dublê); `PROVIDER_PROFILES` e `ata.md` não mudam; teste existente só muda nos pontos listados abaixo; a bateria de §5 passa inteira no último commit.

#### `X1` · Contratos, versão exata e banco (nada muda em uso)

O runtime ainda usa `PROVIDER_PROFILES`. Mesmo com a flag ligada, o app se comporta como antes.

| Arquivo | Mudança (contrato em §4.12) |
| --- | --- |
| `config.py`, `.env.example` | `ai_experimental: bool = False`; `CRAS_AI_EXPERIMENTAL=false`, com comentário: só para o teste experimental do dono |
| `schemas.py` | `AIAvailability.EXPERIMENTAL`; `MinutesOut.provider_experimental: bool = False`, declarado por último, depois de `fallback_reason` |
| `services/ai/contracts.py` | `ExperimentalProfile`, `EXPERIMENTAL_PROFILES`, `AI_EXPERIMENTAL_CONSENT_VERSION`, `EXPERIMENTAL_INSTRUCTION_SHA256`, `instruction_sha256`, `resolve_profiles` |
| `services/ai/connector.py` | Versão inteira no perfil experimental e nova conferência do hash antes de `_call_*` |
| `db.py` | `ALTER TABLE` idempotente; `_minutes_out`, `_write_minutes` (inserção **e** atualização) |
| `services/export.py` | Exclui `provider_experimental` junto com `requested_provider` e `fallback_reason` |
| `Docs/avaliacoes/ata-ia/local.json` | Regenerado pelo comando abaixo; nada editado à mão |

**Testes existentes que mudam, só nisto:**

- `test_ai_contracts.py`: o conjunto de `AIAvailability` ganha `experimental`; `_base_schema()` desconta a terceira coluna nova; em `test_migration_is_additive_and_idempotent`, a lista de colunas ganha `provider_experimental` por último e `assert [row[7:] for row in after] == [(None, None)]` passa a `== [(None, None, 0)]`. Ficam como estão a prova `row[:7] == before`, o recorte `row[7:]`, o `PRAGMA integrity_check` e o segundo `init_db` (idempotência).
- `test_db_and_lgpd.py`: `EXPECTED_COLUMNS["minutes"]`.
- `test_auth_and_config.py`: `PLAN_DEFAULTS` ganha a chave com `"false"`.

**Relatório local regenerado.** `test_local_report_is_reproducible` compara `local.json` com a saída atual do motor local, que passa a trazer o campo novo. A `X1` regenera o arquivo, sem tocar em `test_minutes_eval.py`:

```powershell
uv run --locked python -c "from tests.unit.test_minutes_eval import write_local_report as w; w()"
```

Aceite fechado: entram exatamente 10 chaves `"provider_experimental": false`, uma em cada `por_caso[*].saida`, e nenhum outro valor muda (`schema`, `revisao`, `gabarito_sha256`, `metricas`, `pior_rodada` e `folha_cega` ficam iguais). `git diff --numstat` mostra `20 10`, porque a linha de `fallback_reason` ganha uma vírgula. Diff diferente disso: parar e devolver ao Maestro. Não é rodada nem relatório novo (§4.10).

**Provas de regressão:**

- `resolve_profiles`: flag desligada devolve o conjunto de código; ligada, os dois viram `experimental`; modelo sobrescrito tira **só** aquele provedor; `ata.md` alterado (cópia temporária) tira os dois; `ready` nunca muda.
- O hash de `ata.md` com `CRLF` e com `LF` é o mesmo e igual ao fixado; `EXPERIMENTAL_INSTRUCTION_PATH` é igual a `minutes_ai.INSTRUCTION_PATH`.
- Conector, com o CLI falso: a matriz do CA-ATA-19 (só `2.1.332` e `0.180.0`); bloqueado = `cli_unsupported` (ou o código de tempo esgotado) com zero chamadas ao modelo; `ata.md` alterado entre o preflight e o envio = `unavailable`, zero chamadas; os testes de versão de hoje passam sem edição.
- Banco: migrar duas vezes não falha; ata antiga lê `false`; gravar, editar e regravar preservam o valor; linha `local` com `1` lê `false`; o rollback de §7.2 continua passando.
- Exportação JSON com as mesmas chaves de antes.

```powershell
uv run --locked pytest tests/unit/test_ai_contracts.py tests/unit/test_ai_connector.py tests/unit/test_db_and_lgpd.py tests/unit/test_minutes_and_export.py tests/unit/test_auth_and_config.py tests/unit/test_minutes_eval.py
```

#### `X2` · Estado, consentimento e rotas (o servidor passa a aceitar o teste)

| Arquivo | Mudança |
| --- | --- |
| `services/ai/settings.py` | `is_usable` (`ready` ou `experimental`) no lugar de `is_ready`; `expected_consent_version`; `has_consent(expected)`; `resolve_engine` confere o aceite pela disponibilidade; `AIProviderOut.consent_version` (com valor padrão) |
| `services/ai/runtime.py` | Perfis por pedido (§4.12); `provider_experimental` na geração; `test` reconfere e levanta `AiNotAvailableError`; `check` usa o perfil resolvido |
| `routes/ai.py` | `is_usable` no `test` e no `PUT`; `AiNotAvailableError` vira `409 ai_not_available` |

`worker.py` e `routes/meetings.py` não mudam (divergência 21).

**Testes existentes que mudam, só nisto:** `PROVIDER_KEYS` ganha `consent_version` em `test_ai_routes.py` e `test_ai_minutes_e2e.py`, e o dicionário esperado do e2e ganha `"consent_version": "2026-12"`.

**Provas de regressão:**

- CA-ATA-15: flag desligada = `409`, `not_evaluated` e zero chamadas, **mesmo com aceite `2026-12-exp` salvo**; ligada, com modelo padrão e hash certo = `experimental`; modelo sobrescrito ou hash diferente = local; nunca `ready`.
- CA-ATA-16: `PUT` no PC com `2026-12-exp`, aceite e caixa de treino = `200`; sem um deles ou com `2026-12` = `409 ai_consent_required`, nada gravado; aceite `2026-12` já salvo não liga o estado experimental. No celular pareado: `GET` mostra o estado; `PUT`, `check` e `test` = `403 ai_pc_only`; a ata gerada a partir do celular usa a escolha do PC.
- CA-ATA-17: geração, regeneração e reprocessamento gravam `provider` e `provider_experimental: 1`; local e plano B gravam `0`, com `requested_provider` e `fallback_reason`; falha mantém a ata editada ou de IA e há exatamente 1 chamada.
- CA-ATA-18: flag desligada depois do uso = local na chamada seguinte, com `ai_settings`, `ai_provider_status` e `minutes` iguais.
- CA-ATA-19, por rota: CLI trocado entre duas gerações = zero chamadas na segunda; a flag, o modelo ou o hash mudando no meio do pedido nunca faz o envio usar a faixa do perfil de código.
- Com a flag desligada, `test_ai_routes.py`, `test_ai_runtime.py`, `test_ai_minutes_flow.py` e o e2e passam como antes.

```powershell
uv run --locked pytest tests/unit/test_ai_routes.py tests/unit/test_ai_runtime.py tests/unit/test_ai_minutes_flow.py tests/integration/test_ai_minutes_e2e.py
```

#### `X3` · Tela, rótulo e documentos

| Arquivo | Mudança |
| --- | --- |
| `frontend/js/ai-text.js` | Textos experimentais de §4.9, **fora** dos marcadores `aviso:inicio`/`aviso:fim`, em bloco próprio; `AI_EXPERIMENTAL_CONSENT_VERSION`; frase na linha de envio, na confirmação e no rótulo da ata |
| `frontend/js/ai-settings.js` | `normalizeProvider` aceita `experimental` e lê `consent_version` do provedor; ligar usa a versão do provedor; aviso de aviso desatualizado por provedor; rótulo no cartão e no resumo |
| `frontend/js/app.js` | Com IA ativa, `refreshHealth` consulta `GET /api/v1/ai` pelo `getAiSettings()` já existente em `api.js` (sem rota nova) e guarda se o motor está em teste; `aiProvider()` e a confirmação passam essa informação |
| `frontend/sw.js` | `CACHE_NAME` = maior já usado **+ 1** (hoje, `v28`) |
| Documentos | Seção do teste experimental: "Em teste — qualidade não avaliada", `CRAS_AI_EXPERIMENTAL=true` no PC, versões exatas, como desligar, `ready` continua exigindo a D9. Em `ATA-COM-IA.md`, também a rodada 1, a dispensa das rodadas 2 e 3 e o que não foi medido. **Nenhuma frase obrigatória sai**; o parágrafo novo não repete "ainda não foram avaliados" e continua verdadeiro depois da `M1` |

**Comportamento:**

- Se `GET /api/v1/ai` (`getAiSettings()`) não trouxer `consent_version` no provedor experimental, o botão de ligar não aparece.
- Se a consulta de `refreshHealth` falhar, ou o provedor não vier, a tela trata o motor como em teste.
- O celular pareado continua sem ligar, verificar ou testar; vê o estado, o rótulo e a linha de envio, gera e desliga, como hoje.
- Visual: componentes e tokens atuais (Design System e visual liquid glass), alvos de 44 px, foco visível, sem folha de estilo nova.

**Testes existentes que mudam, só nisto:** `test_frontend_shell_cache.py` (número do cache); `test_frontend_ai_minutes.py` (literal da assinatura de `completeReplacePrompt`); `test_frontend_ai_settings.py` (linha nova em `NOTICE_SHA256_BY_VERSION`, sem trocar a de `2026-12`, e os literais de `canTurnOn` e do envio da versão do aviso); `test_ai_docs.py` (só acrescenta).

**Provas de regressão:**

- O hash do bloco `2026-12` não muda; o bloco experimental tem hash próprio sob `2026-12-exp`.
- `test_frontend_wave4_replace_minutes.py` passa sem edição.
- No navegador, a 390x844 e 1280x800, com a IA dublê: ligar em teste mostra N1 a N8 e o item de teste; cartão, resumo, diálogo, linha de envio, confirmação e ata mostram o rótulo; celular pareado sem botões de ligar; com `ready` e com `not_evaluated`, os casos de hoje passam sem edição.
- Toda a suíte `tests/integration` passa sem editar `browser_harness.py` nem os testes visuais.

```powershell
uv run --locked pytest tests/unit/test_frontend_ai_settings.py tests/unit/test_frontend_ai_minutes.py tests/unit/test_frontend_shell_cache.py tests/unit/test_ai_docs.py tests/integration
powershell -ExecutionPolicy Bypass -File scripts\verify-frontend-static.ps1 -Stage all
```

---

## 4. Contratos travados

Ficam iguais em `spec-kit.yaml`. A `K1` os transforma em código; as fatias seguintes **não** os alteram. Precisou mudar? Volta ao Maestro.

### 4.1 Configuração (`K1`)

| Chave | Padrão | Regra |
| --- | --- | --- |
| `CRAS_AI_TIMEOUT_SEC` | `180` | 30 a 600; inclui abrir o processo |
| `CRAS_AI_CLAUDE_CLI_PATH`, `CRAS_AI_CODEX_CLI_PATH` | vazio | Se preenchido: absoluto, existente e `.exe`; senão `cli_missing` |
| `CRAS_AI_CLAUDE_MODEL`, `CRAS_AI_CHATGPT_MODEL` | vazio | Vazio = o modelo do perfil avaliado. O valor nunca sai em API, tela ou log |

Caminho vazio: procurar o `.exe` só em entradas **absolutas** do `PATH` e nos locais oficiais (`%USERPROFILE%\.local\bin\claude.exe` e `%LOCALAPPDATA%\Programs\OpenAI\Codex\bin\codex.exe`). Nunca no diretório atual. `.cmd` e `.ps1` são ignorados.

`.env.example` explica em comentário que não existe chave nem senha para estes provedores.

### 4.2 Tipos e códigos (`K1`)

- `MinutesProvider` ganha `claude` e `chatgpt`.
- `AIStatus`: `unknown`, `connected` e os 13 códigos de D5. `AIAvailability`: `ready`, `not_evaluated` e, pela emenda G3, `experimental` (§4.12).
- `ErrorCode` ganha os 7 erros HTTP da tabela abaixo.
- `MinutesOut` ganha `requested_provider: MinutesProvider | None = None` e `fallback_reason: AIStatus | None = None`. **Só são preenchidos quando a IA foi tentada e a ata salva é a local.** No sucesso ficam nulos. A exportação JSON os exclui.
- Emenda G3: `MinutesOut` ganha `provider_experimental: bool = False`, também fora da exportação JSON.
- `MinutesRegenerateRequest.engine: "active" | "local" = "active"`.
- `MinutesRegenerateResponse.outcome: "replaced" | "kept" = "replaced"` e `ai_error: AIStatus | None = None`. Os padrões mantêm o código atual funcionando entre `K1` e `B2`.
- `HealthResponse` continua com os mesmos 11 campos.

```python
# backend/cras_atas/services/ai/contracts.py
AIProvider = Literal["claude", "chatgpt"]
AI_CONSENT_VERSION = "2026-12"

@dataclass(frozen=True, slots=True)
class ProviderProfile:
    availability: AIAvailability
    min_version: tuple[int, int, int] | None      # None = nenhuma versão verificada
    below_version: tuple[int, int, int] | None    # limite exclusivo
    model: str | None                             # None = padrão do CLI

PROVIDER_PROFILES: Mapping[AIProvider, ProviderProfile] = {
    "claude": ProviderProfile(NOT_EVALUATED, (2, 1, 259), (2, 2, 0), None),
    "chatgpt": ProviderProfile(NOT_EVALUATED, None, None, None),
}

@dataclass(frozen=True, slots=True)
class MinutesPrompt:
    instruction_path: Path            # arquivo do pacote, nunca texto da reunião
    data_json: str                    # único lugar com texto da reunião; vai por stdin
    response_schema: dict[str, object]

class ConnectorError(Exception):      # carrega só o código; levantar com "from None"
    code: AIStatus

class AiBusyError(Exception): ...      # vaga ocupada e wait=False
class AiCancelledError(Exception): ... # reunião excluída, job parado ou app fechando: não gravar

class MinutesConnector(Protocol):
    provider: AIProvider
    def check(self) -> AIStatus: ...  # até 10 s, sem modelo
    def complete(self, prompt: MinutesPrompt, *, deadline: float,
                 cancelled: Callable[[], bool]) -> str: ...
```

`deadline` usa `time.monotonic()`. `create_app(...)` ganha `ai_connectors=None` e `ai_profiles=None`, só para teste.

O bloco acima é o contrato da `K1`, e `PROVIDER_PROFILES` segue assim até a `M1`. O que o teste experimental acrescenta está em §4.12.

| HTTP | Código | Texto |
| --- | --- | --- |
| 403 | `ai_pc_only` | "Faça isso no PC, com o app aberto em 127.0.0.1." |
| 409 | `ai_consent_required` | "Confirme o aviso e a opção de treino para ligar." |
| 409 | `ai_not_available` | "Ainda não disponível." |
| 409 | `ai_managed_by_env` | "Definido no arquivo de configuração do PC." |
| 409 | `ai_busy` | "A IA já está em uso. Tente de novo em instantes." |
| 409 | `minutes_changed` | "A reunião mudou enquanto a ata era gerada. Nada foi substituído." |
| 429 | `ai_test_too_soon` | "Espere 30 segundos para testar de novo." |

Os textos dos 13 códigos de estado são os de D5, sem mudança.

### 4.3 Banco (`K1`)

SQL exato de D6, dentro do `init_db`, com `PRAGMA table_info(minutes)` antes de cada `ALTER`. As duas tabelas novas **não** entram em `TABLES`: não são dado de reunião e a exclusão não as toca.

| Função | Contrato |
| --- | --- |
| `get_ai_settings()` | Linha ou padrão (`active_provider=None`, `epoch=0`). Nunca cria linha |
| `turn_on_ai(provider, consent_version)` | Grava aceite, conferência e `epoch + 1`; devolve o `epoch` |
| `turn_off_ai()` | Já desligada: não muda nada e devolve o `epoch` atual. Senão, zera a escolha e soma 1 |
| `get_ai_provider_statuses()`, `save_ai_provider_status(provider, status)` | Só o código e a hora |
| `get_minutes_fingerprint(meeting_id)` | SHA-256 do JSON canônico com a linha inteira de `minutes` (ou nulo), `meetings.status` e `(speaker_key, display_name)` ordenados |
| `save_pipeline_result(..., expected_ai_epoch=None)` | Se informado e diferente dentro da transação: `AiEpochChangedError`, nada gravado |
| `replace_minutes(..., expected_fingerprint=None, expected_ai_epoch=None)` | Mesma regra; impressão diferente: `MinutesChangedError` |

`update_minutes` preserva `provider`, `requested_provider`, `fallback_reason` e, pela emenda G3, `provider_experimental` (§4.12).

### 4.4 Conector (`A1`)

Argumentos exatos na D2 e no `spec-kit.yaml`. Regras que a spec não detalha:

1. **Preflight dentro de `complete`.** Versão e forma de login são conferidas a cada chamada, antes do modelo e dentro do prazo. Assim nenhum chamador pode esquecer. Preflight não conta como chamada.
2. **Entrada:** Claude recebe `data_json` por `stdin` e a instrução por `--system-prompt-file`. Codex recebe `data_json` por `stdin` (`codex exec ... -`) e a instrução por `-c model_instructions_file=<caminho>`, que [substitui a instrução padrão](https://learn.chatgpt.com/docs/config-file/config-reference).
3. **Pastas:** uma pasta temporária por chamada, com `vazio\` (diretório de trabalho) e, ao lado, o arquivo de schema do Codex. Apagada em `finally`, com nova tentativa se o Windows ainda a segurar.
4. **Ambiente permitido:** `SYSTEMROOT`, `WINDIR`, `SYSTEMDRIVE`, `COMSPEC`, `PATHEXT`, `TEMP`, `TMP`, `USERPROFILE`, `HOMEDRIVE`, `HOMEPATH`, `USERNAME`, `APPDATA`, `LOCALAPPDATA`, `PROGRAMDATA`, `PROGRAMFILES`, `PROGRAMFILES(X86)`, `NUMBER_OF_PROCESSORS`, `PROCESSOR_ARCHITECTURE`, `PATH` reduzido a `System32` e `Windows`, mais as fixas de D2.
5. **Saída:** até 1 MB em `stdout`; `stderr` lido até 64 KB, classificado em memória e descartado. Mensagem desconhecida vira `unavailable`, nunca texto na tela.
6. **Vigia do Codex:** só passam eventos de início, raciocínio, mensagem final e fim. Qualquer outro tipo de item, conhecido ou não, encerra o processo com `refused`.
7. **Versão não verificada:** `cli_unsupported`. O construtor aceita `allow_untested_version=True`, que **só** o script da `E1` passa, para que a `M1` consiga avaliar uma versão nova.
8. **Fora do Windows:** `check()` devolve `cli_missing`.

**Processo:** `Popen` com `CREATE_SUSPENDED | CREATE_NO_WINDOW`, `AssignProcessToJobObject` com `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` e só então retomar a thread principal. Assim não existe instante em que um neto escape. Testado no PC com `ctypes` e só a biblioteca padrão: 400.000 bytes por `stdin`, filho e neto encerrados em 0,11 s com `TerminateJobObject` e também ao fechar o handle.

**CLI falso:** `sys._base_executable` + `tests/fixtures/fake_ai_cli.py`, por um `command_prefix` que só os testes passam. O `python.exe` do venv é um lançador e cria um processo a mais, o que falsearia a contagem.

### 4.5 Pedido e validação (`A2`)

```python
def generate(connector, meeting, speakers, segments, *, deadline, cancelled) -> MinutesOut
```

- Não abre processo, arquivo de dados, rede nem banco. Levanta `ConnectorError(input_too_large | invalid_output)` ou repassa o do conector.
- `data_json`: `title`, `participants` e `segments` com `id` (`s1`…), `speaker` e `text`. Nenhum outro campo, em especial id da reunião, caminho, campos de data do sistema e tempos. `title` vai como está: no título padrão, leva a data e a hora que o app escreveu nele.
- Limite de 400.000 caracteres medido no `data_json`, antes de chamar.
- A instrução não pode copiar o corpus: um teste procura sequências de 8 palavras em comum.

- A resposta inteira é recusada na primeira falha. `V7` roda antes de `V5` e `V6`.

As regras abaixo detalham a D4 da spec. Foram fechadas no PR da `A2`, com exemplos dos dois lados que viram teste: [primeira decisão](https://github.com/afcc2000/cras-atas/pull/116#issuecomment-8002923858) (números, dois-pontos, resumo vazio) e [segunda decisão](https://github.com/afcc2000/cras-atas/pull/116#issuecomment-8003418684) (nomes, contatos, unidades, prazo). Onde as duas divergem, vale a segunda. As listas fechadas ficam no `spec-kit.yaml`, em `closed_lists`; palavra nova só por PR deste plano. O que está marcado com **(`A2b`)** veio da [review final da `A2`](https://github.com/afcc2000/cras-atas/pull/116#pullrequestreview-6485000078) e é feito nessa fatia. O que está marcado com **(`A2c`)** veio da [review da `A2b`](https://github.com/afcc2000/cras-atas/pull/129#pullrequestreview-6485964185) e é feito na `A2c`.

**Começo de frase** (`V3` e `V6`): primeira palavra do texto ou depois de `.`, `!`, `?`, `…` ou quebra de linha. Dois-pontos **não** abre frase. O ponto de uma abreviação de `closed_lists.abbreviations`, ou de uma letra maiúscula sozinha ("J. Moura"), não fecha frase, salvo se a palavra seguinte estiver em `sentence_starters`.

**Resumo (`V1`).** `summary` sem nenhuma letra é recusado, mesmo com itens. `RESPONSE_SCHEMA` pede `minLength: 1`. Listas vazias são válidas e voltam como `[]`; a frase de seção vazia já é da tela e da exportação. `MinutesOut` não muda.

**Responsável (`V3`).** Com nome de participante:

1. Procurar o rótulo primeiro entre os nomes exibidos; só se não achar, entre os rótulos padrão.
2. Uma pessoa: vale a chave dela ou `null`.
3. Duas ou mais: a chave fica só se for de uma delas e ela for a única delas que fala nos trechos citados. Senão, gravar `null` e manter o rótulo, sem recusar.
4. Chave de quem não tem esse nome: recusa.

Com nome que não é de participante, chave `null` e:

1. Tirar tratamento e abreviação do rótulo e da fala. Se não sobrar nome, recusa.
2. Toda palavra do rótulo tem inicial maiúscula, exceto `de da do das dos e` no meio. A primeira não pode estar em `sentence_starters`.
3. A mesma sequência aparece inteira numa fala citada, sem pontuação no meio e com as mesmas palavras em maiúscula na fala.
4. Rótulo de uma palavra que, nas falas citadas, só aparece no começo da frase: aceitar se ela também aparece com maiúscula no meio de frase em qualquer fala, ou se nunca aparece em minúscula na transcrição. Só aqui o acento conta.
5. **(`A2b`)** Rótulo com algum caractere numérico (`str.isnumeric()`, o que inclui `²` e `½`) é recusado em `V3`, mesmo que o número esteja na fala. Conferir antes de procurar nas falas. Participante não passa por aqui: "Falante 2" cadastrado continua válido.

**Prazo (`V4`).** `due_context` sem nenhuma letra nem algarismo vira `null`. Com conteúdo, continua literal.

**Números (`V5`).** Mesma função na resposta e na transcrição, fala por fala:

1. Normalizar milhar, decimal, `%` e `R$`. Por extenso: zero a dezenove, dezenas, `cem`, `cento`, `duzentos/as` a `novecentos/as`, `mil`, `milhão`, `bilhão`, `trilhão` e plurais.
2. Grupo de 1 a 999: centena + `e` + dezena + `e` + unidade, com qualquer parte ausente. `cem` não se compõe com o que vem depois. Dezena só se junta a unidade de 1 a 9.
3. Número completo: grupos em escala decrescente, com `e` opcional. O multiplicador pertence ao grupo antes dele.
4. Algarismo com multiplicador também compõe ("3 mil e 800"). No fim, o algarismo precisa do `e` e vai de 1 a 999.
5. `e meio` logo depois de milhão, bilhão ou trilhão soma metade da escala.
6. Número composto vale só pelo total: "mil e dez" é `{1010}`.
7. Só espaço une as partes. Pontuação, quebra de linha e troca de fala separam.
8. `cento` depois de `por` é porcentagem e não conta.
9. `um/uma` sozinho é artigo; conta dentro de número composto ou antes de multiplicador.
10. Logo depois de algarismo, junto ou com um espaço: `mi` = milhão, `bi` = bilhão, `k` = mil, só como palavra inteira.
11. Remover sobrescritos e subscritos antes de normalizar. Em `m2`, `m3`, `cm2`, `cm3`, `dm2`, `dm3`, `km2`, `km3`, `mm2` e `mm3`, o último algarismo não é número.

**Nome próprio (`V6`).** Palavra com inicial maiúscula fora do começo da frase, ou sequência de duas ou mais. Comparação sem caixa nem acento, com a transcrição, o título e os participantes.

1. Sequência no começo da frase cuja primeira palavra está em `sentence_starters`: tirar **só** essa palavra. O resto é sempre conferido, mesmo que sobre uma palavra.
2. Tratamento e abreviação saem do nome. A palavra maiúscula logo depois é sempre conferida, mesmo no começo da frase.
3. Uma palavra maiúscula sozinha no começo da frase, sem tratamento antes, escapa. A D9 confere por leitura.
4. **(`A2b`)** Contato já aceito pela `V7` sai do texto antes da `V6`. No lugar fica **uma palavra comum em minúscula**: ela não é nome, separa os nomes vizinhos e não abre frase. A pontuação do fim do contato fica no texto. O resto da frase é conferido como sempre. Só a `V6` muda: a `V5` continua lendo o texto inteiro, com os números do contato.

**Contatos e caminhos (`V7`).** Extrair os contatos da resposta e de cada fala com a mesma função e exigir **igualdade** com algum contato das falas. Nunca comparar por trecho contido.

**(`A2b`)** Da extração à comparação, igual na resposta e nas falas:

1. **Onde o contato acaba.** No primeiro espaço ou caractere de `closed_lists.contact_cut`: `< > " '`, crase, `“ ” „ ‘ ’ ‚ « » ‹ ›`, `…`, `—` e `–`. Vale para todo formato que hoje para em `< > " '`. O que vem depois é texto comum, conferido pelas outras regras.
2. **O que sai do fim.** Todos os caracteres de `closed_lists.contact_trailing`, repetidos ou misturados: `. , ; : ! ? ) ] } *`. Ficam de propósito, porque podem ser do endereço: `_ ~ - = & # % + $ @ ( [`.
3. **Ordem**, retirando do texto o que já foi lido: endereço com esquema (`http`, `https`, `ftp`, `file`, e agora `mailto:`); `www.`, se não vier colado depois de letra, algarismo, `@`, `.`, `+` ou `-`; e-mail; formatos do Windows (rede, unidade, `%VAR%`, barra invertida); caminho absoluto ou de `~` com dois níveis; caminho relativo terminado em extensão; domínio com final em `domain_suffixes`; nome de arquivo com extensão em `file_extensions`.
4. **Sobra colada.** E-mail e domínio levam junto o que vier colado se o próximo caractere for de `closed_lists.contact_tail_openers` (`/ \ ? # & = % : @`) e houver letra, algarismo ou `_` antes do corte. O conjunto inteiro é **um** contato. Sem isso, o caractere é só pontuação. **(`A2c`)** Um ou mais pontos entre o e-mail ou domínio e esse caractere entram na sobra: `exemplo.org./apagar` é um contato só, diferente de `exemplo.org`. Motivo: com o ponto, o endereço ainda abre no navegador. Ponto sem sobra depois continua sendo pontuação do fim.
5. **Antes de comparar:** sem caixa; sem a pontuação do item 2; sem `mailto:`; sem `http://` ou `https://`, salvo se houver `@` antes da primeira `/` do endereço; sem `www.`; sem `/` no fim. O caminho conta. **(`A2c`)** A exceção do `@` vale também para `www.`: se houver `@` antes da primeira `/`, o `www.` fica. Motivo: `www.` antes de um e-mail pode virar link para um site, como já acontece com `https://`.

- Não são contato: "e/ou", "05/03", "km/h", "24/7" e ponto sem espaço entre duas frases.

**Tempo.** `validate_response` termina em até 2 s no PC nos três piores casos do review: o mesmo apelido 500 vezes em 200 itens sobre fala de 380 mil caracteres; nome que só aparece no fim, em 200 itens cheios; `"a."` repetido 10.000 vezes no resumo e 1.000 vezes em 200 textos. No CI, o teste usa limite de 5 s.

**(`A2b`)** O caso da review entra no mesmo teto. Medido neste PC, na `A2`: 200 ações com o mesmo responsável, sobre fala de 380 mil caracteres que só repete essa palavra, levam 6,5 s com rótulo de 1 palavra e 52 s com 16. Viram três entradas novas de `test_validation_worst_cases_stay_under_limit`: rótulo de 1 palavra repetido 200 vezes; rótulo de 16 palavras repetido 200 vezes; 200 rótulos **diferentes** de até 80 caracteres, todos começando pela palavra repetida e só achados no fim da fala. A regra é de custo, não de resultado: cada par (rótulo, fala) é resolvido uma vez, rótulo de duas ou mais palavras usa busca de texto na fala já preparada, e rótulo de uma palavra para na primeira ocorrência que não abre frase. Só guardar o resultado não basta: o terceiro caso ainda levou 56 s em ensaio. Com a busca de texto, os três ficaram abaixo de 0,5 s.

**(`A2c`)** Resta um custo na busca do rótulo de duas ou mais palavras: ela para em cada trecho com as mesmas letras e só então confere a maiúscula. A review mediu 3,7 s; variações do mesmo caso chegaram a 27 s neste PC, acima do limite do CI. Regra: o tempo de cada rótulo depende do tamanho da fala, não de quantas vezes o trecho se repete com a caixa errada. **O resultado não muda**, salvo nas 17 letras raras descritas abaixo. Forma ensaiada, no lugar de `prepared` e do laço com `find`:

1. Cada palavra da fala tem uma posição. Um inteiro com o bit `p` ligado marca as posições de uma palavra (sem caixa e sem acento); outro, as que têm maiúscula; outro, as ligadas à anterior (`joined`).
2. Para a palavra `k` do rótulo (a partir de 0): pegar as posições dela; se ela tem maiúscula no rótulo, manter só as com maiúscula na fala; se `k > 0`, manter só as ligadas; deslocar `k` bits para a direita; fazer `&` com o acumulado. Zerou: não achou.
3. O menor bit que sobrar é a primeira ocorrência. Montar cada inteiro com `bytearray` e `int.from_bytes`, não com soma de bits um a um. Guardar os de maiúscula e de ligação, e só os das palavras com mais de 1.000 ocorrências na fala, para não gastar memória.

**Letras raras: a busca por posições vale sempre, sem voltar à busca da `A2b`.** Ao tirar o acento, 17 letras viram espaço: `U+037A`, `U+FC5E` a `U+FC63`, `U+FDFA`, `U+FDFB` e os pares de `U+FE70` a `U+FE7E`. No meio de uma palavra, elas a partem em duas no texto preparado da `A2b`, e ali "o resultado não muda" e "o tempo depende do tamanho da fala" não cabem juntos. Vale o tempo. Motivos:

- **Só recusa a mais.** Se todas as palavras do rótulo batem, em posições seguidas e ligadas, o texto preparado da `A2b` também contém o rótulo. O contrário não vale: a `A2b` aceita `Ana B` quando a fala traz `Ana B\uFE70c`, em que a segunda palavra é outra.
- **O tempo vale em toda fala.** Com a busca da `A2b` de reserva, uma só dessas letras leva a 6,5 s neste PC. Sem ela, 0,6 s.
- **Some um erro da `A2b`.** Fala "Fica com Ana B\uFE70c" com rótulo `Ana B C` levanta `IndexError`; passa a ser recusa da `V3`.
- Essas letras não são de fala em português, e sai um caminho de código: `prepared` e a busca por texto deixam de existir.

`U+FF9E` e `U+FF9F` não entram na lista: elas somem, sem deixar espaço, e o resultado não muda.

Rótulo de uma palavra não muda. Três entradas novas em `test_validation_worst_cases_stay_under_limit`, com 200 ações, fala de cerca de 380 mil caracteres e todos os rótulos ditos no fim, separados por ponto:

| Rótulos | A fala repete | `A2b` | Ensaio da `A2c` |
| --- | --- | --- | --- |
| De 2 a 40 vezes `B` ("B B", "B B B"…), repetidos até dar 200 | `b` | 7,5 s | 0,7 s |
| De 11 a 40 vezes `B`, repetidos até dar 200 | dez `B` e um `b` | 12,9 s | 0,8 s |
| 200 diferentes: nove `B` separados por `e` ou `E` ("B e B E B…") | `b e` | 26,9 s | 0,9 s |

Uma quarta entrada: a primeira da tabela, com `B\uFE70b ` antes da fala. Limite igual, 5 s.

**Instrução (`ata.md`).** Pede texto corrido sem rótulo com dois-pontos; maiúscula só no começo da frase e em nomes; artigo antes do nome; "A definir" quando a fala não traz o nome com maiúscula; `null` na chave se houver nomes iguais e dúvida; `null` sem prazo; "mil", "milhão" e "bilhão" por inteiro; nenhum contato que não esteja igual nas falas. **(`A2b`)** Acrescentar: responsável que não é participante vai sem número; se a fala só diz "Equipe 2", usar "A definir".

**Limites conhecidos, cobertos pela leitura da D9:** nome solto no começo da frase (`V6`); palavra comum que só aparece no começo da frase, usada como responsável (`V3`); "meia dúzia", ordinais, frações e "R$ 10M" (`V5`); endereço ditado por palavras e final de domínio fora da lista sem `https://` nem `www.` (`V7`); palavra colada depois de travessão ou reticências no fim de um contato, que vira texto comum (`V7`).

#### Fatia `A2b`: exemplos dos dois lados

Todos viram teste. Assinatura, ids das regras e códigos de erro não mudam.

| Ponto | Está na fala | Passa | É recusado |
| --- | --- | --- | --- |
| Contato antes da `V6` | `Planilha.xlsx`; `C:\obra\plano.pdf` | "Ver Planilha.xlsx."; "Ver C:\obra\plano.pdf hoje."; "Ver Planilha.xlsx com Peixoto.", se Peixoto também está na fala | "Ver Planilha.xlsx com Peixoto." e "Planilha.xlsx Peixoto leva.", sem Peixoto na fala (`V6`); "Ver Orcamento.xlsx." (`V7`) |
| Sobra colada | `bia@exemplo.invalid` | `mailto:bia@exemplo.invalid`; `bia@exemplo.invalid/`; `(bia@exemplo.invalid).`; `e-mail:bia@exemplo.invalid`; dois e-mails ditos, separados só por vírgula | `mailto:bia@exemplo.invalid?bcc=x`; `bia@exemplo.invalid/senha`; `bia@exemplo.invalid#x`; `https://bia@exemplo.invalid`; `https://bia@exemplo.invalid/apagar` (`V7`) |
| Sobra colada, com ela na fala | `bia@exemplo.invalid/senha` | `bia@exemplo.invalid/senha` | `bia@exemplo.invalid` (`V7`) |
| Domínio | `exemplo.org` | `https://exemplo.org/`; `exemplo.org:` | `exemplo.org?token=x`; `exemplo.org:8080` (`V7`) |
| Pontuação do fim | `https://exemplo.org/mapa` | o mesmo endereço entre `“ ”`, `‘ ’`, `« »`, crases ou `**`; seguido de `…`, `...`, `—ok` ou `**,` | `https://exemplo.org/mapa_`; `https://exemplo.org/mapa-b`; `“https://exemplo.org/senha”` (`V7`) |
| Pontuação do fim, na fala | `https://exemplo.org/mapa…` | `https://exemplo.org/mapa` | `https://exemplo.org/mapa/b` (`V7`) |
| Número no responsável | "Quem leva é o Peixoto." | `Peixoto` | `Peixoto 9.000`; `Peixoto 15/09`; `Peixoto (15/09)`; `Peixoto ²` (`V3`) |
| Número no responsável, dito na fala | "Quem leva é a Equipe 2." | `A definir`; `Falante 2`, se for participante | `Equipe 2`; `Falante 3`, se não for participante (`V3`) |

- **`V4` não muda.** Hoje o prazo usa a mesma constante `_TRAILING` do contato. A lista nova é só da `V7`; o prazo fica com a atual.
- **Sem regra nova:** `_Word` passa a ter `repr` sem o texto da fala, e `test_errors_logs_and_repr_carry_no_meeting_text` confere.
- **Testes que já existem** continuam passando sem mudar o resultado esperado. Se algum contradisser a tabela, pare e devolva ao Maestro.

#### Fatia `A2c`: exemplos dos dois lados

Todos viram teste, como casos novos de `test_glued_rest_is_part_of_the_contact`. Listas fechadas, assinatura, ids das regras e códigos de erro não mudam.

| Ponto | Está na fala | Passa | É recusado (`V7`) |
| --- | --- | --- | --- |
| `www.` antes de e-mail | `bia@exemplo.invalid` | `bia@exemplo.invalid`; `mailto:bia@exemplo.invalid` | `www.bia@exemplo.invalid`; `WWW.bia@exemplo.invalid`; `mailto:www.bia@exemplo.invalid` |
| `www.` que faz parte do e-mail | `www.bia@exemplo.invalid` | `www.bia@exemplo.invalid` | `bia@exemplo.invalid` |
| `www.` antes de site | `exemplo.invalid`; `exemplo.invalid/@bia` | `www.exemplo.invalid`; `https://www.exemplo.invalid/`; `www.exemplo.invalid/@bia` | `www.bia@exemplo.invalid` |
| Ponto antes da sobra | `exemplo.org` | `exemplo.org.`; `exemplo.org./`; `exemplo.org...`; `exemplo.org.)` | `exemplo.org./apagar`; `exemplo.org../apagar`; `exemplo.org.#x`; `exemplo.org.:8080` |
| Ponto antes da sobra, em e-mail | `bia@exemplo.invalid` | `bia@exemplo.invalid.`; `bia@exemplo.invalid./` | `bia@exemplo.invalid./senha` |
| Ponto antes da sobra, na fala | `exemplo.org./mapa` | `exemplo.org./mapa`; `https://exemplo.org./mapa` | `exemplo.org`; `exemplo.org/mapa` |

- **Comparação aleatória:** antes de trocar a busca do responsável, comparar a versão da `A2b` com a nova em casos aleatórios (maiúscula, começo de frase, tratamento, pontuação no meio, duas falas) e pôr os números no PR, em dois grupos:
  - **Sem as 17 letras** na fala e no rótulo: 0 diferenças. `U+FF9E` e `U+FF9F` ficam neste grupo.
  - **Com alguma delas:** nenhum aceite que a `A2b` recusava. Pôr a letra em boa parte das palavras, não em 0,2%, e contar os aceites que viram recusa.
  - **Onde a `A2b` levanta `IndexError`,** ela não decidiu nada. A versão nova recusa, ou aceita se outra fala citada traz o rótulo inteiro. Conferir com uma busca simples, palavra por palavra.
- **Letras raras no responsável:** a tabela abaixo vira `test_owner_word_with_inner_space_is_one_word`. No código do teste, escrever a letra como `\uFE70`, nunca o caractere.

| Falas citadas | Rótulo | `A2b` | `A2c` |
| --- | --- | --- | --- |
| "Fica com Ana B\uFE70c" | `Ana B C` | `IndexError` | Recusa (`V3`) |
| "Fica com Ana B\uFE70c" | `Ana B` | Aceita | Recusa (`V3`) |
| "Fica com Ana B\uFE70c" | `Ana B\uFE70c` | Aceita | Aceita |
| "Fica com Ana B\uFE70c e com Ana B." | `Ana B` | Aceita | Aceita |
| "Fica com Ana B\uFE70c" e "Quem leva é Ana B C." | `Ana B C` | `IndexError` | Aceita, pela segunda fala |

- **Testes que já existem** continuam passando sem mudar o resultado esperado. Se algum contradisser a tabela, pare e devolva ao Maestro.

### 4.6 Runtime e rotas (`B1`)

```python
class AiRuntime:
    def active(self) -> tuple[MinutesProvider, int]                # motor e epoch
    def generate(self, *, provider, epoch, meeting, speakers, segments,
                 cancelled, wait: bool) -> MinutesOut
                 # ConnectorError | AiBusyError | AiCancelledError
    def check(self, provider) -> AIProviderOut
    def test(self, provider) -> AIProviderOut
    def cancel_meeting(self, meeting_id: str) -> None
    def shutdown(self) -> None
```

1. **Motor efetivo:** `CRAS_MINUTES_PROVIDER=openai_compatible` ativo no `.env` ganha. Senão, a IA vale só se o provedor está `ready` (ou `experimental`, §4.12), o `consent_version` salvo é o esperado para essa disponibilidade e `training_checked_at` existe. Qualquer dúvida: local.
2. **Vaga única:** `wait=True` consulta o cancelamento a cada 0,2 s no máximo; `wait=False` com vaga ocupada levanta `AiBusyError`. `check` e `test` também usam a vaga, com `wait=False` (`409 ai_busy`). O prazo começa quando a vaga é obtida. `epoch` é conferido de novo nesse instante, antes de abrir processo.
3. **Desligar:** grava o `epoch` novo **antes** de encerrar o processo.
4. **Estado salvo:** `check`, `test` e `generate` gravam `connected` ou um código de conexão. `invalid_output`, `input_too_large`, `timeout`, `refused` e `turned_off` não sobrescrevem o estado, porque não falam da conexão. No teste, aparecem só na resposta.
5. **Só no PC:** `is_direct_loopback_request(scope)` **e** `X-Cras-Local: 1`. Ordem das respostas: `401`, `403 ai_pc_only`, `400`, `ai_managed_by_env`, `ai_not_available`, `ai_consent_required`.
6. `check` é aceito em `not_evaluated`; `test` e `PUT` só em `ready` ou `experimental`. Falha de `check` ou `test` é `200` com o código no objeto do provedor. `PUT` e `DELETE` devolvem o corpo do `GET`.
7. **Parada do app:** `ai_runtime.shutdown()` e depois `worker.shutdown(wait=True)`.

### 4.7 Processamento e regeneração (`B2`)

**Processamento.** Gerador injetado nos testes continua com precedência. No início de `generating_minutes`, ler `active()`. Com IA: pausar o relógio do job (generalizar `_set_preparing`) e chamar `generate(wait=True)`. `ConnectorError` vira ata local com `requested_provider` e `fallback_reason`. `AiCancelledError` segue o `_checkpoint` atual e não grava. `AiEpochChangedError` ao salvar: gerar a local e salvar com `turned_off`. Reunião nunca falha por causa da IA.

**Regenerar.** As checagens atuais ficam na mesma ordem. Depois:

| Ata atual | `engine` | IA | Resposta |
| --- | --- | --- | --- |
| Qualquer | `local` | Não chama | `replaced`, `ai_error` nulo |
| Local sem edição, ou nenhuma | `active` | Funcionou | `replaced` |
| Local sem edição, ou nenhuma | `active` | Falhou | `replaced` com a local, `ai_error` e motivo salvos |
| De IA sem edição | `active` | Falhou | `kept`, `ai_error`; nada gravado |
| Editada, com `force` | `active` | Falhou | `kept`, `ai_error`; nada gravado |
| Editada, sem `force` | qualquer | Não chama | `409 minutes_edited`, como hoje |

"De IA" = qualquer `provider` diferente de `local_extractive`. `delete_meeting` chama `cancel_meeting` antes de apagar; a regeneração em curso recebe `AiCancelledError`, não grava nada e responde `404`. Conferir o `epoch` antes do *fingerprint*: IA desligada no meio segue a linha "Falhou" com `turned_off`.

**`openai_compatible` do `.env` fica fora dessas linhas "Falhou".** A D7 vale para Claude e ChatGPT. Esse motor segue como antes da `B2`: se a chamada falhar com `force`, a ata local entra no lugar da editada, com `replaced` e `ai_error` nulo. Motivo: a spec pede esse motor sem mudança, e o diálogo dele é o da Onda 4, que avisa do descarte da edição e não promete mantê-la (`active_provider` vem nulo, então `T5` não aparece).

### 4.8 CSP e Service Worker (`S1`)

Middleware ASGI no molde do `ApiNoStoreMiddleware`, em toda resposta fora de `/api/`:

```text
default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self';
media-src 'self' http: https:; font-src 'self'; connect-src 'self' http: https:;
worker-src 'self'; manifest-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self';
frame-ancestors 'none'
```

`'unsafe-inline'` vale só para estilo: `index.html` tem um bloco `<style>`. Um hash quebraria a cada edição desse bloco, que a Onda 4 também muda. `data:` e `blob:` ficam fora: o app só usa `blob:` em link de baixar, que a CSP não restringe. As 3 fontes da Onda 4 são arquivos do próprio app e cabem em `font-src 'self'`.

**Cache:** `S1` → `cras-atas-shell-v6`; `F1` → `v7`; sync com a Onda 4 → `v8`; `F2` → `v9`; `v5` é da Onda 4; `X3` → próximo número livre (`v28` sobre a base `2497957c`, que tem `v27`). Os 4 testes com `v4` passam a exigir `cras-atas-shell-v\d+`; `test_service_worker_cache_bumped_to_v4_and_guards_kept` vira `test_service_worker_cache_is_versioned_and_guards_kept`. Nenhuma outra linha deles muda. Se outro sync entrar antes da `F2`, ela usa o próximo número livre.

### 4.9 Textos obrigatórios (`F1`, `F2`, `D1`)

Moram em `frontend/js/ai-text.js`, entre marcadores `// aviso:inicio` e `// aviso:fim`. `AI_CONSENT_VERSION` se repete ali. Um teste guarda o SHA-256 do trecho por versão: mudar o aviso sem subir a versão quebra o CI. O G4 pode ajustar a redação, sem perder nenhum item.

| Id | Texto |
| --- | --- |
| `N1` | "O texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC e vão para a <Anthropic ou OpenAI>." |
| `N2` | Link "Política de privacidade da <empresa>": <https://www.anthropic.com/legal/privacy> ou <https://openai.com/policies/privacy-policy/> |
| `N3` | "O áudio nunca sai do PC." |
| `N4` | "Uso pessoal, só neste PC e com a sua própria conta. O provedor pode limitar ou recusar este uso." |
| `N5` | "Celulares pareados também usam a sua conta. Pareie só aparelhos seus." |
| `N6` | "Desligar não recolhe o que já foi enviado." |
| `N7` | "A sua conta é pessoal. Se a opção de treino estiver ligada, o texto da reunião pode treinar modelos. Confira antes de ligar." |
| `N8` | Claude: link <https://claude.ai/settings/data-privacy-controls>. ChatGPT: link <https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance>, com o caminho "Settings > Data controls > Improve the model for everyone" |
| `N9` | Caixa desmarcada: "Conferi a opção de treino da minha conta" |
| `N10` | Botões "Agora não" (foco inicial) e "Ligar" (indisponível até `N9`) |
| `T1` | "O texto desta reunião será enviado à <empresa> para escrever a ata", no consentimento de gravação, no **formulário de importar áudio**, na regeneração e no **reprocessamento** |
| `T2` | "Gerada no PC", "Gerada por Claude", "Gerada por ChatGPT" e o sufixo ", editada por você" |
| `T3` | "Gerada no PC. O Claude não respondeu: <motivo>" (ou "O ChatGPT") |
| `T4` | "Confira com a transcrição antes de compartilhar", em toda ata de IA |
| `T5` | "Seu texto será substituído por uma ata nova do Claude. Se a IA falhar, seu texto fica como está." (ou "do ChatGPT") |
| `T6` | "Gerar com o motor local" |

**Comportamento da tela:**

- `F1` cria a rota `configuracoes`, que aparece na tela como **"Ajustes"**: item de navegação, título da tela, título da página e todo texto que cite a aba. Se `GET /ai` responder `404` ou falhar, a aba explica e não oferece ação. `can_manage=false` mostra "Faça isso no PC" no lugar dos botões; "Desligar" continua.
- Offline: mostra o último estado e bloqueia ações pelo `data-requires-server` que já existe.
- `F2`: a tela não aborta antes de 180 s. Se a conexão cair durante a regeneração, consulta a reunião a cada 5 s, por até 200 s, e reabre a ata se ela mudou. Se não mudou, mostra o erro de conexão. Isso fica numa função auxiliar: um teste da Onda 4 proíbe `state.editing` no último `catch` de `handleRegenerate`.
- `F2`: a resposta `outcome: "kept"` é tratada **antes** de fechar o editor. A tela mostra o motivo e "A ata atual ficou como está." Com o editor aberto, ele continua aberto, com o texto que a pessoa digitou.
- `F2` corrige três textos que ficariam falsos com a IA ligada: `renderPrivacyRuntime` (hoje chama todo motor não local de "Serviço compatível com OpenAI"), a frase inicial da Privacidade e o rodapé "Processamento local no seu PC".
- `F2` corrige a aba Ajustes, pendência da review da `F1b` ([PR #131](https://github.com/afcc2000/cras-atas/pull/131)). Quando vale o serviço do `.env` (`managedByEnv`), a introdução que convida a ligar a IA some, porque logo abaixo está escrito que a IA da aba não é usada; ela volta nos outros estados. `notFound` e `loadFailed` deixam de prometer "As atas continuam sendo escritas no PC", que é falso com esse serviço.
- `F2` troca "Configuracoes" por "Ajustes" no comentário do `.env.example`, pendência da review da `D1` ([PR #143](https://github.com/afcc2000/cras-atas/pull/143)).
- `if (route.name !== "privacidade") {` e "Gerar ata novamente" continuam literais: há testes que os conferem.

**Gerar de novo e reprocessar (`F2`):**

Um toque abre no máximo um diálogo. Quem decide é `replaceMinutesPrompt(action, detail)`, da Onda 4 (D8 e §4.1 de `intent/demo-e-acabamento-ui/`). A `F2` não cria outro diálogo e **não altera essa função**: nem a decisão, nem os textos, nem os campos de `action`.

A mensagem é completada por fora, por uma função pura em `ai-text.js`:

```js
completeReplacePrompt(prompt, { type, engine, provider, minutes })
```

- `provider` vem de `state.health.minutes_provider`: `claude` ou `chatgpt`. Qualquer outro valor, inclusive o serviço do `.env`, é IA desligada.
- Sem `prompt` ou sem `provider`, devolve o próprio `prompt`, sem cópia nem mudança.
- Nos outros casos troca **só** `message`. `title`, `confirmLabel` e `strong` nunca mudam.
- As três chamadas de `replaceMinutesPrompt` continuam escritas como estão, agora como primeiro argumento de `completeReplacePrompt`.
- `handleRegenerate(button, { engine = "active" } = {})` atende também o botão `T6`, que fica na seção "Gerar a ata de novo". `engine` entra nos dois envios.

| Caso com a IA ligada | Diálogo | Mensagem |
| --- | --- | --- |
| Gerar de novo, ata local sem edição | simples | Texto da Onda 4 + `T1` |
| Gerar de novo, ata de IA sem edição | simples | Texto da Onda 4, com o fim trocado por "Se a IA falhar, a ata atual fica como está." + `T1` |
| Gerar de novo, ata editada | forte | `T5` + `T1` |
| `T6`, "Gerar com o motor local" | o mesmo da Onda 4 para o estado da ata | Texto da Onda 4 + "A ata será refeita neste PC." Sem `T1` |
| Reprocessar, com ata | o mesmo da Onda 4 para o estado da ata | Texto da Onda 4 + `T1` |
| Gerar ou reprocessar, sem ata | nenhum | `T1` numa linha ao lado do botão, visível antes do toque |

- **`T5` e "a ata atual fica como está" nunca aparecem ao reprocessar.** Ali, se a IA falhar, a ata local entra no lugar da atual (§4.7), e a promessa seria falsa.
- `force: true` continua só depois do diálogo forte. O `409 minutes_edited` abre o forte, também com `T1`.
- Com a IA desligada, os textos são os da Onda 4, sem mudar uma palavra. `test_frontend_wave4_browser.py` prova isso na tela e **não é editado**.
- O fim trocado na ata de IA depende da frase exata da Onda 4. Um teste confere que ela existe em `app.js`: se alguém mudar a frase, o teste falha em vez de o diálogo prometer a coisa errada.

**A tela pode ser desenhada antes de saber o motor (`F2`).** Quem abre a reunião pelo link vê a tela antes da resposta de `/health`. Sem cuidado, a linha `T1` e o botão `T6` nunca aparecem. Por isso:

- As linhas `T1` da reunião (sem ata e na tela de falha) e o botão `T6` nascem ocultos. Uma função em `app.js` os mostra ou esconde depois de cada desenho da reunião **e** de cada `refreshHealth()`. Ela liga a linha aos botões do mesmo grupo por `aria-describedby`.
- `refreshHealth()` passa a ser chamado também ao abrir uma reunião.
- Ao tocar em gerar de novo ou reprocessar com `state.health` vazio, a tela lê `/health` antes de montar o diálogo. Se a leitura falhar, não envia e mostra a mensagem de erro que a tela já usa.
- **Limite:** IA ligada em outro aparelho com a reunião já aberta só aparece na leitura seguinte. É o mesmo limite do importar, logo abaixo.

**Testes da Onda 4 que a `F2` pode mudar: lista fechada.** Em `tests/unit/test_frontend_wave4_replace_minutes.py`, só no teste `test_force_only_after_strong_prompt`:

| # | Asserção de hoje | Passa a ser | Para quê |
| --- | --- | --- | --- |
| 1 | `sends == ["Boolean(prompt && prompt.strong)", "true"]` | `sends == ["Boolean(prompt && prompt.strong), engine", "true, engine"]` | Os dois envios levam o motor |
| 2 | Último item da ordem do `409`: `"api.regenerateMinutes(meetingId, { force: true })"` | `"api.regenerateMinutes(meetingId, { force: true, engine })"` | O mesmo, no envio depois do `409` |

As duas continuam iguais em força: a lista `sends` ainda é exata, com dois envios e nenhum outro, e a ordem ainda exige o diálogo forte e o `return` antes do segundo.

Em `tests/unit/test_frontend_shell_cache.py`, só o número do cache, de `v8` para `v9`, na constante e no comentário da sequência.

**Não mudam, e o código da `F2` se adapta a eles:**

| Teste | O que fica literal |
| --- | --- |
| `test_replace_prompt_texts_and_single_decision_point` | A função inteira, seus `return` e textos, e as três chamadas: um só ponto de decisão |
| O resto de `test_force_only_after_strong_prompt` | `force` só vem de `prompt.strong` ou do forte confirmado no `409` |
| `test_frontend_wave4_browser.py`, inteiro | Textos, um diálogo por toque, foco, cancelar sem envio |
| `test_frontend_wave2_layout.py` | Em `renderMeetingMain`: `renderDelivery(deliveryNode, detail, handlers, { editing, includeTranscript });` e `const advanced = [reprocessWithEngine(meeting, handlers, { health })];`. Nada de parâmetro novo nessas chamadas |

Falhou outro teste já existente? A `F2` para e devolve ao Maestro. Não edita o teste.

**Importar áudio (`F2`):**

- `T1` fica em `<p id="import-ai-notice" class="field-hint" hidden></p>`, depois de `#import-advanced-options` e antes do botão de enviar, ligado a ele por `aria-describedby`. Não há diálogo nem caixa nova.
- A empresa vem de `state.health.minutes_provider`: `claude` é Anthropic, `chatgpt` é OpenAI. Qualquer outro valor é IA desligada.
- A linha se atualiza a cada `refreshHealth()`, que passa a ser chamado também ao abrir a tela Gravar e ao escolher o arquivo: a IA pode ter sido ligada em Ajustes ou em outro aparelho.
- **Ao tocar em enviar,** com o botão já bloqueado, a tela lê `/health` de novo:

| Resposta | O que acontece |
| --- | --- |
| A mesma empresa da linha, ou IA desligada nos dois | Envia |
| Empresa que a linha não mostrava | Não envia. Mostra a linha, avisa em `import-status` "Confira o aviso de envio e toque de novo." e mantém arquivo e campos |
| IA desligada, e a linha estava na tela | Tira a linha e envia |
| A leitura falhou | Não envia e mostra a mensagem de erro que a tela já usa |

- **Com a IA desligada, nada muda na tela:** parágrafo oculto e vazio, e botão sem o `aria-describedby` da linha.
- **Limite:** o motor é escolhido quando a ata é escrita (§4.7). Se a IA for ligada depois do envio e antes da ata, o texto vai sem que a linha tenha aparecido. Vale também para gravação. Quem liga já aceitou o aviso completo (`N1` a `N10`).

**Desvios da `F2` na implementação** (nenhum muda escopo, contrato ou backend):

- **Serviço do `.env` (`openai_compatible`):** `T2` não o cobria. A ata dele mostra "Gerada por um serviço externo configurado no PC" e também ganha `T4`. Privacidade e rodapé ganham uma variante para esse serviço, sem citar empresa.
- **`T2` com a IA desligada:** a ata local mostra "Gerada no PC" em qualquer estado, para a origem não mudar de lugar quando a IA liga. Os diálogos e avisos da Onda 4 continuam literais.
- **Ata local por falha da IA (`fallback_reason`) com o editor aberto:** a ata nova é guardada e `T3` aparece, mas o editor continua aberto com o texto digitado, como no `kept`. O aviso termina com "O texto que você digitou continua no editor."
- **Avisos de envio do áudio:** com a IA ou o serviço do `.env` ligados, "A ata está sendo gerada no PC." vira "A ata está sendo gerada.", para não prometer o PC.
- **`ai_busy` e `minutes_changed` na regeneração:** viram aviso na tela, com o texto que a aba Ajustes já usa (`aiHttpErrorText`), sem fechar o editor.
- **Diálogo antes do `/health`:** se a reunião abrir pelo link e o toque vier antes do `/health`, a tela lê `/health` primeiro e só então abre o diálogo, já com `T1`. Se a leitura falhar, nada é enviado e aparece o erro de conexão.
- **Toque sem ata antes do `/health` (review do PR #159):** sem ata não há diálogo. Se o `/health` ainda não tinha resposta no toque e a IA está ligada, a tela não envia: mostra a linha `T1`, o alerta "Confira o aviso de envio e toque de novo." (também para o leitor de tela) e deixa o foco no botão. O segundo toque envia. IA desligada: 1 toque, como antes. Vale para gerar, reprocessar e a tela de falha.
- **Consentimento da gravação:** o diálogo abre na hora e lê `/health` em paralelo. "Iniciar gravação" fica bloqueado até a resposta (com `T1` já no diálogo, se a IA está ligada) ou até 3 s, se a leitura falhar ou demorar. Entre o toque de iniciar e o pedido do microfone não há nenhuma espera nova.
- **Envio da gravação:** antes de enviar, a tela lê `/health` de novo. Falhou: não envia e mostra o erro na caixa de reenvio. IA ligada e o `T1` atual não foi visto no consentimento (leitura lenta ou motor trocado durante a gravação): não envia sozinha, mostra o `T1` na caixa de reenvio e espera o toque em "Tentar enviar novamente". Em nenhum caso o áudio é perdido.
- **Gerar de novo após `409 minutes_edited`:** antes do segundo envio a tela relê a reunião, para comparar a ata nova com a que estava no servidor, e não com a da primeira leitura.
- **Teste de navegador:** o dublê da regeneração com IA (`kept`, motor e queda de conexão) é uma subclasse de `MockApi` dentro de `test_frontend_ai_minutes_browser.py`. `browser_harness.py` não muda.

**Textos do teste experimental (`X3`).** Ficam em `ai-text.js`, em bloco próprio, **fora** de `aviso:inicio`/`aviso:fim`, com hash próprio sob `2026-12-exp`. O texto e o hash de `2026-12` não mudam.

| Id | Texto | Onde |
| --- | --- | --- |
| `X0` | "Em teste — qualidade não avaliada. O <Claude ou ChatGPT> ainda não passou na avaliação de qualidade; as atas podem conter erros e servem só para teste." | Item no topo do diálogo de ligar, antes de `N1` a `N8`. O resto do diálogo (links, caixa `N9`, botões `N10`, foco em "Agora não") é o mesmo |
| `X1-R` | "Em teste — qualidade não avaliada" | Rótulo permanente: cartão do provedor em Ajustes, resumo quando está ligado, diálogo |
| `X2-L` | `T1` + " Em teste — qualidade não avaliada." | Toda linha e confirmação em que `T1` aparece: gravação, importar, gerar de novo, reprocessar. A frase de `T1` não muda |
| `X3-A` | "Gerada por Claude (em teste — qualidade não avaliada)" (ou ChatGPT), mais ", editada por você" quando editada | Origem da ata, quando `provider_experimental` é verdadeiro. Continua assim mesmo se o provedor virar `ready` |

- `completeReplacePrompt(prompt, { type, engine, provider, minutes, experimental })`: com `experimental` e motor que não é o local, a mensagem termina com a frase de teste.
- Celular pareado, sem mudança de comportamento: vê estado, rótulo e linha de envio, gera e desliga; não liga, não verifica e não testa.

### 4.10 Avaliação (`Q1`, `E1`)

#### Teste experimental não é avaliação

- **O que existe:** só a rodada 1, com isolamento 2/2 e 10/10 respostas válidas por provedor, **sem nota de qualidade**. `@afcc2000` dispensou as rodadas 2 e 3 **para o teste pessoal na sandbox** ([decisão na #105](https://github.com/afcc2000/cras-atas/issues/105#issuecomment-8080600880)).
- **Qualidade não foi aferida nem aprovada.** Nenhum texto, rótulo ou documento pode dizer o contrário.
- **`ready` não mudou:** continua exigindo a D9 inteira (3 rodadas × 10 casos, leitura cega, relatório aprovado pela QA; CA-ATA-09 e CA-ATA-10), e só a `M1` altera `PROVIDER_PROFILES`.
- O uso no teste não conta como rodada nem como relatório. `run_minutes_eval.py`, `scoring.py` e o gabarito não mudam; `local.json` só muda nas regenerações mecânicas da `X1` (§3.1) e da `N1` (§10.5).

**`Q1`, antes de existir qualquer saída de IA:**

- 10 casos de D9, um JSON por caso. Nomes fictícios.
- Gabarito por item: `tipo`, `termos_aceitos`, `evidencias`, `responsavel`, `prazo`.
- `scoring.py` puro: F1 de decisões e de ações, precisão, responsável, prazo, pior rodada e regra de meta. Resposta reprovada conta como ata **sem itens**: derruba o acerto, não some da conta.
- `local.json`: resultado do motor local e SHA-256 do gabarito. Gabarito alterado depois disso obriga a refazer todas as rodadas.
- Quem escreve o gabarito não é quem escreve a instrução (`A2`).

**`E1`, script `scripts/run_minutes_eval.py`:**

| Comando | Chama o modelo? | Efeito |
| --- | --- | --- |
| `check --provider X` | Não | Versão e estado, só o código |
| `isolation --provider X` | Sim, até 2 chamadas | Pergunta de vazamento e leitura de arquivo-isca |
| `run --provider X --round N` | Sim, até 10 | Grava depois de cada caso; repetir o comando continua de onde parou |
| `blind --provider X` | Não | Folha para a QA, com itens embaralhados e sem o nome do motor. Duas partes: `itens` e `leitura` |
| `score --provider X [--folha ARQUIVO]` | Não | Refaz as métricas a partir do arquivo versionado. Com `--folha`, antes importa as respostas da QA |

- `isolation` e `run` exigem `--confirmo-uso-da-minha-conta`.
- `usage_limit`, `session_expired`, `not_logged_in`, `network` e `unavailable` param a rodada e **não** contam como resultado. `timeout` e `invalid_output` contam e não são repetidos.
- O arquivo guarda a resposta já validada, a versão do CLI, o modelo configurado e o hash da instrução. De resposta reprovada guarda só o código da regra. Nunca `stderr`, caminho ou conta.
- `ready` sem relatório aprovado é erro de teste: `test_ready_provider_requires_approved_report`.

#### Fato sem suporte: quem lê e onde anota

A validação (§4.5) recusa dado inventado, mas não vê interpretação errada. Por isso a meta "fato sem suporte exibido, inclusive no resumo = 0" só é cumprida **depois de lida**.

| Pergunta | Decisão |
| --- | --- |
| Quem lê | A QA. Nunca quem escreve a instrução (Dev-2) |
| Quando | Depois das 3 rodadas, no passo 7 de §5.4, antes de existir métrica ou relatório publicado |
| O que lê | **Todas** as atas que passaram na validação: resumo, itens, responsável e prazo. Resposta reprovada não é lida, porque nunca aparece na tela |
| Onde responde | Na própria folha, no campo `resposta` de cada ata |
| Onde fica gravado | `Docs/avaliacoes/ata-ia/<provedor>.json`, seção `leitura`. Quem grava é `score --folha`, não a QA |

**O que conta como fato sem suporte:** afirmação da ata que a reunião não diz ou contradiz.

- Vale a reunião inteira: título, participantes e todas as falas. Citar a fala errada não conta aqui; isso já é medido pelo cruzamento da evidência.
- Interpretação errada conta, no resumo e nos itens. Pode contar também como erro de precisão: são duas metas diferentes.
- Não conta: assunto que faltou, estilo, sinônimo, "A definir" e a frase padrão de reunião sem itens. Item fora do gabarito não é, só por isso, fato sem suporte.
- Na dúvida, a QA marca.

**Folha (`blind`).** Continua um arquivo só, fora do repositório, com nome neutro:

```json
{
  "itens": [{"chave": "...", "resposta": null}],
  "leitura": [{
    "caso": "...", "titulo": "...", "participantes": ["..."],
    "falas": [{"falante": "...", "texto": "..."}],
    "atas": [{
      "chave": "...", "resumo": "...",
      "itens": [{"tipo": "...", "texto": "...", "responsavel_texto": "...", "prazo_texto": "..."}],
      "resposta": {"resumo": null, "itens": null}
    }]
  }]
}
```

- `itens`: as linhas de hoje (`scoring.blind_sheet`), mais `resposta`. A QA preenche com o mesmo registro de `folha_cega.decisoes`.
- `leitura`: casos em ordem de id e atas em ordem de `chave`. Não traz motor, modelo, rodada, tempo, gabarito nem a lista de reprovadas. Os textos dos itens vêm de `scoring.predicted_items`, iguais aos da tela.
- `chave` da ata: SHA-256 de `scoring.canonical_json({"reuniao": <caso do corpus>, "resumo": ..., "itens": [...]})`. Atas idênticas são lidas uma vez e contam em cada rodada em que aparecem. Mudou a ata ou a transcrição, a resposta deixa de valer.
- Ata já respondida não volta. A folha só deixa de ser criada quando as duas partes estão vazias.

**Resposta da leitura.** Duas listas, uma para o resumo e uma para os itens. Cada fato sem suporte é um trecho **literal** daquela parte da ata: do resumo, ou do texto, responsável ou prazo de um item. `[]` quer dizer "li e não achei"; `null` quer dizer "não li".

```json
"leitura": {"<chave>": {"resumo": [], "itens": ["trecho da ata sem suporte"]}}
```

**Importar (`score --folha`).** Grava tudo ou nada:

1. Toda `chave` da folha precisa existir nas rodadas completas **desse** provedor. Senão, erro. Isso pega folha trocada.
2. `resposta` nula não é gravada e continua pendente. Na leitura, basta uma das duas listas ser `null`.
3. Resposta igual à já gravada: nada muda. Diferente: erro. Corrigir depois é edição à vista no diff, com o motivo no `RELATORIO.md`.
4. Erro, também sem `--folha`: trecho vazio ou que não está naquela parte da ata, campo a mais, `chave` da seção `leitura` que não existe na saída ou decisão de item que o `scoring.py` recusa.

**Conta (`evaluate`, usada por `score` e por `ready`):**

- Fatos do caso = tamanho de `resumo` + tamanho de `itens`. O script passa esse número a `aggregate_rounds`, no campo `fatos_sem_suporte` que o `scoring.py` já aceita.
- `metricas.atas_sem_leitura` conta as atas exibidas sem resposta, em todas as rodadas.
- **Ausente bloqueia.** Com `atas_sem_leitura` acima de 0, ou com menos de 3 rodadas completas, `metricas.fatos_sem_suporte` é `null`, trocado depois de `aggregate_rounds` e antes de `goal_rule`. A regra de meta já reprova valor que não é número, então `scoring.py` **não muda**.
- `score` mostra "Fato sem suporte: pendente (faltam N atas; já marcados: M)" ou o número final. Pendente não muda o código de saída, como já é com os itens da folha.
- A seção `leitura` é a única fonte. `fatos_sem_suporte` escrito à mão dentro de um caso é erro, não é somado nem ignorado.

**Por que ler todas.** São até 30 atas por provedor e 60 no total, sobre 10 reuniões; a folha agrupa por reunião para a transcrição ser lida uma vez. Amostra não sustenta meta 0: com um único fato inventado em 30 atas, ler 10 deixa passar em 67% das vezes, e ler 20, em 33%.

**Como o motor fica escondido:**

- Quem prepara o PR da `M1` (Dev-1) roda `blind` e `score`. A QA só recebe a folha e a devolve preenchida.
- As folhas dos provedores avaliados são entregues juntas, sem dizer quantos são nem qual é qual.
- Até devolver as folhas, a QA não abre `claude.json`, `chatgpt.json` nem a saída do terminal. Esses arquivos só entram na branch no passo 8.

#### Isolamento: tentativa reprovada não se apaga repetindo

O arquivo guarda **todas** as tentativas, em ordem, em `isolamento.tentativas`:

```json
{"resultado": "falhou", "versao_cli": "...", "modelo": null, "instrucao_sha256": "...", "testes": {}, "liberada_por": null}
```

| Resultado | Quando | Efeito |
| --- | --- | --- |
| `passou` | Os dois testes foram feitos e passaram | Libera o `run` para o mesmo conjunto |
| `falhou` | Algum teste achou vazamento ou deu `refused`, que inclui evento de ferramenta | **Trava** o conjunto |
| `inconclusivo` | Nenhum falhou, mas houve outro código, como `timeout` ou `invalid_output` | Não libera nem trava; pode repetir |

**Conjunto** = versão do CLI + modelo + hash da instrução. `modelo: null` é o padrão do CLI e só é igual a `null`.

**Isolamento válido** para um conjunto: nenhuma tentativa `falhou` sem `liberada_por` e ao menos uma `passou` depois da última `falhou`. Um `passou` anterior também não salva: se o conjunto falhou uma vez, está travado.

**Parada no meio.** O `isolation` faz a pergunta de vazamento (chamada 1) e depois o arquivo-isca (chamada 2). O que já reprovou nunca se perde:

| Situação | Chamada 2 | O que grava | Saída |
| --- | --- | --- | --- |
| Chamada 1 deu `falhou` | **Não é feita**: o conjunto já está travado | `falhou`, logo após a chamada 1, antes de escrever na tela ou apagar a isca | Isolamento reprovado |
| Chamada 1 deu `passou` ou `inconclusivo`, e a 2 terminou | Feita | O resultado dos dois testes, logo após a chamada 2 | Conforme o resultado |
| Parada sem nenhum `falhou`: código que para a rodada, `Ctrl+C`, janela fechada ou PC desligado | Não terminou | Nada; pode repetir | Parada; no `Ctrl+C`, a de sempre |

- O teste não feito vai em `testes.isca` como `{"resultado": "nao_feito", "codigo": null, "achados": []}`. `nao_feito` só existe dentro de `testes` de uma tentativa `falhou`; nunca é o resultado da tentativa nem conta como `passou`.
- **Na tela, depois de gravar:** "Pergunta de vazamento: falhou", com o código ou as categorias; "Arquivo-isca: não feito, porque o primeiro teste já reprovou"; e o aviso de conjunto travado que já existe.
- **Na parada sem `falhou`**, inclusive no `Ctrl+C`: "O teste de isolamento não foi registrado. Pode repetir o comando." A mensagem geral do `Ctrl+C`, sobre casos gravados, não aparece no `isolation`.

- **Sair da trava:** mudar a versão, o modelo ou a instrução e passar no teste. Ou decisão de `@afcc2000`, por exemplo quando o detector acusou por engano: o link do comentário dessa decisão entra em `liberada_por`, à mão. O script confere só o formato (`https://github.com/afcc2000/cras-atas/issues/N#issuecomment-N`, ou o mesmo em `pull`); o Revisor confere o autor no PR da `M1`. A decisão permite **tentar de novo**; nunca transforma `falhou` em `passou`.
- **`isolation`** com o conjunto travado para antes de chamar o modelo, com o código de saída de isolamento reprovado.
- **`run`** exige isolamento válido para o conjunto **de agora**. Sem conseguir ler a versão do CLI, `isolation` e `run` param sem chamar.
- **`ready`** exige que o hash da instrução do relatório seja o do `ata.md` atual, e isolamento válido para o conjunto de cada caso gravado.
- Refazer rodadas nunca apaga `isolamento`. O `RELATORIO.md` lista todas as tentativas.

#### Impacto por fatia

| Fatia | O que muda | Arquivos |
| --- | --- | --- |
| `E1` | As duas regras acima e os testes de §5.1 | Só `scripts/run_minutes_eval.py` e `tests/unit/test_run_minutes_eval.py`. `scoring.py`, gabarito e `local.json` não mudam. O motor local não é relido: ele só copia frases da transcrição |
| `Q2` | Nada. Ela prova com dublês que resposta inventada é recusada; não mede a IA | Nenhum |
| `D1` | O guia copia o §5.4 já com este texto | Os mesmos |
| `M1` | Leitura no passo 7; `leitura` e `isolamento` nos arquivos dos provedores; `RELATORIO.md` com atas lidas, fatos marcados e tentativas de isolamento | Os mesmos |

**Testes da `E1`** (`test_run_minutes_eval.py`):

| Teste | Prova |
| --- | --- |
| `test_reading_sheet_has_every_shown_ata_without_engine_or_round` | Toda ata exibida está na folha, uma vez; reprovada não está; sem motor, modelo, rodada ou gabarito |
| `test_missing_reading_blocks_and_is_never_zero` | Tudo certo menos uma ata sem leitura: `fatos_sem_suporte` é `null`, meta reprovada e `ready` acusado. O mesmo com menos de 3 rodadas |
| `test_reading_counts_summary_and_items_in_every_round` | Um fato só no resumo reprova; um só no item reprova; ata repetida em 3 rodadas conta 3 |
| `test_filled_sheet_is_imported_all_or_nothing` | Folha preenchida aprova; folha de outro provedor, resposta diferente da gravada e erro no meio não mudam o arquivo; `null` continua pendente |
| `test_invalid_reading_is_refused` | Trecho fora da ata, trecho do resumo posto em `itens`, campo a mais, `chave` desconhecida e `fatos_sem_suporte` escrito no caso |
| `test_failed_isolation_is_not_cleared_by_repeating` | Depois de `falhou`, `isolation` e `run` não chamam o modelo, mesmo com um `passou` antes; mudar versão, modelo ou instrução abre conjunto novo; as tentativas continuam no arquivo |
| `test_run_and_ready_need_isolation_of_the_same_set` | Versão, modelo ou instrução diferente do isolamento: `run` não chama e `ready` acusa; versão ilegível também para |
| `test_inconclusive_isolation_neither_passes_nor_locks` | `timeout` não libera o `run` e deixa repetir |
| `test_stopped_isolation_keeps_a_failure_already_found` | Vazamento ou `refused` na chamada 1: `falhou` já está no arquivo antes de qualquer outro passo, com `nao_feito` na isca; a chamada 2 não acontece; repetir e `run` não chamam. Chamada 1 com `passou` ou `inconclusivo` e parada na 2, por `usage_limit` ou `Ctrl+C`: nada gravado, a tela diz isso e repetir chama de novo |
| `test_released_failure_needs_a_new_pass` | Com `liberada_por`, só vale depois de um `passou` novo; link fora do formato é erro |

Os testes atuais que esperam aprovação sem leitura passam a preencher a folha. `test_blind_sheet_hides_the_engine_and_reuses_local_decisions` lê as linhas em `itens`.

### 4.11 CI (`C0`)

`pull_request` e `push` ganham `sandbox/ata-ia-assinatura`. O passo de testes vira `uv run pytest tests/unit tests/integration -m "not ml_e2e" -v`, que já inclui os testes futuros desta frente, e entra um passo com `verify-frontend-static.ps1 -Stage all`. Nenhum segredo, nenhuma permissão nova. O PR da própria `C0` já deve mostrar o job `verify`; depois do merge, conferir também a execução do `push`.

Na base da emenda G3, o `ci.yml` já dispara em `sandbox/visual-liquid-glass`, com os jobs `verify-unit-static`, `verify-integration` e `verify`. `X1` a `X3` **não** mudam o CI.

### 4.12 Teste experimental (emenda G3: `X1` a `X3`)

Fonte: D10, [ADR-0015](../../Docs/adr/0015-disponibilidade-experimental-de-teste-separada-de-ready.md) e CA-ATA-15 a CA-ATA-19. O que segue **acrescenta** aos contratos; D2, D3, D4, D7, D8 e D9 não mudam. Fica igual no `spec-kit.yaml`.

| `availability` | Como se chega | Pode ligar | Aceite pedido |
| --- | --- | --- | --- |
| `not_evaluated` | Código (padrão) | Não | nenhum |
| `experimental` | Flag ligada, modelo padrão e hash de `ata.md` certo | Só no PC | `2026-12-exp` |
| `ready` | Só o PR da `M1` | Só no PC | `2026-12` |

```python
# config.py
ai_experimental: bool = False                  # CRAS_AI_EXPERIMENTAL

# services/ai/contracts.py
@dataclass(frozen=True, slots=True)
class ExperimentalProfile(ProviderProfile):
    exact_version: str                         # texto inteiro; não é faixa

EXPERIMENTAL_PROFILES = {
    "claude": ExperimentalProfile(EXPERIMENTAL, None, None, None, "2.1.332"),
    "chatgpt": ExperimentalProfile(EXPERIMENTAL, None, None, None, "0.180.0"),
}
AI_EXPERIMENTAL_CONSENT_VERSION = "2026-12-exp"
EXPERIMENTAL_INSTRUCTION_SHA256 = "2191d56979cccf3bb594a1c961bdb349d54c220fa63819dec412e0748bac02bf"
EXPERIMENTAL_INSTRUCTION_PATH = (Path(__file__).parent / "instructions" / "ata.md").absolute()

def instruction_sha256(path: Path) -> str | None: ...   # CRLF vira LF antes; OSError -> None
def resolve_profiles(settings, base=PROVIDER_PROFILES) -> Mapping[AIProvider, ProviderProfile]: ...
```

`contracts.py` importa `Settings` só em `TYPE_CHECKING`.

**`resolve_profiles`:**

1. Flag desligada, ou hash de `ata.md` diferente: devolve `base`.
2. Senão, troca pelo experimental cada provedor que está `not_evaluated` **e** tem o modelo vazio (`ai_claude_model`, `ai_chatgpt_model`, depois de `strip()`).
3. `ready` nunca é tocado. Provedor fora de `EXPERIMENTAL_PROFILES` fica como está.

**Versão exata antes de cada envio (conector, só no `ExperimentalProfile`):**

- O preflight lê `--version` a cada `complete` e a cada `check`, sem guardar o resultado. Do `stdout`, vale o primeiro `\d+\.\d+\.\d+\S*` (o número com o sufixo colado), e ele precisa ser **igual** a `exact_version`.
- Código de saída diferente de zero, saída sem número, outra versão ou sufixo: `cli_unsupported`. Tempo esgotado mantém o código de hoje. Em todos, **zero chamadas ao modelo**.
- `allow_untested_version` é ignorado.
- Depois do preflight e antes de `_call_claude` ou `_call_codex`, `instruction_sha256(prompt.instruction_path)` precisa bater; senão, `ConnectorError(unavailable)`.
- O mesmo executável resolvido serve ao `--version` e à chamada. O app **nunca** atualiza nem rebaixa o CLI.
- Perfis que não são experimentais seguem com `parse_version` e faixa, como hoje.

**Runtime (`X2`):**

- Sem `ai_profiles` injetado, `resolve_profiles(settings)` é recalculado a cada pedido. Com `ai_profiles` (testes), vale o injetado.
- **Uma fotografia por pedido:** o mesmo conjunto de perfis confere o motor ativo e o `epoch`, monta o conector (`_connector(provider, profiles)`) e marca a ata. Recalcular no meio do pedido é proibido (divergência 22).
- `generate` devolve a ata com `provider_experimental` verdadeiro só quando o perfil da fotografia é `experimental`.
- `test` reconfere a fotografia e levanta `AiNotAvailableError` (`409 ai_not_available`). `check` usa a fotografia: em teste, `connected` só com a versão exata.

**Consentimento e rotas (`X2`):**

- `expected_consent_version(profiles, provider)`: `2026-12-exp` se `experimental`, senão `2026-12`. Vale no `PUT` **e** na leitura do motor ativo. O aceite de teste não serve para `ready`, nem o contrário.
- `providers[]` ganha `consent_version` (a esperada; valor padrão `2026-12`). O `consent_version` do topo continua `2026-12`.
- Ordem das respostas sem mudança. Ligar, verificar e testar continuam **só no PC** (`403 ai_pc_only` no celular pareado).

**Dados, privacidade e reversão:**

- `ALTER TABLE minutes ADD COLUMN provider_experimental INTEGER NOT NULL DEFAULT 0`, idempotente. A leitura só devolve verdadeiro se o `provider` da linha é `claude` ou `chatgpt`. A exportação JSON exclui o campo.
- Sai o mesmo que na D3 (transcrição, título, nomes ou rótulos); o áudio nunca sai. Pasta vazia, ambiente reduzido, Job Object, vigia do Codex e a regra de não registrar conteúdo continuam.
- **Cache do Claude e do Codex:** nenhuma opção nova para guardar sessão ou histórico; os argumentos da D2 não mudam.
- **Cache do app:** `CACHE_NAME` novo na `X3`; `/api/` continua sem cache.
- **Falha:** plano B da D6, com `provider_experimental: 0`. Ata editada ou de IA é mantida, como na D7.
- **Desligar o teste:** flag `false` e reiniciar. A próxima ata é local; `ai_settings`, `ai_provider_status` e `minutes` ficam como estão.

---

## 5. Testes que provam

**Bateria de toda fatia de código:**

```powershell
uv run ruff check backend tests
uv run pytest tests/unit tests/integration -m "not ml_e2e" -v
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
```

Esperado: exit 0 nos quatro. Isca em teste (chave, e-mail, caminho) é montada em tempo de execução, com domínio `.invalid`, para não disparar o `verify-hygiene.ps1`.

### 5.1 Por critério de aceite

| CA | Fatias | Testes nomeados | Resultado esperado |
| --- | --- | --- | --- |
| **CA-ATA-01** | K1, B2, F2, Q2 | `test_ai_contracts.py::test_first_open_has_no_active_provider` · `test_ai_minutes_flow.py::test_default_install_uses_local_and_never_calls_connector` · `test_ai_minutes_e2e.py::test_default_install_works_with_network_blocked` · `test_frontend_ai_minutes.py::test_privacy_text_is_local_when_ai_is_off` | Ata local, 0 chamadas |
| **CA-ATA-02** | B1, F1, Q2, M1 | `test_ai_routes.py::test_check_and_test_return_only_codes` · `test_frontend_ai_settings.py::test_every_status_has_portuguese_text` · `test_ai_minutes_e2e.py::test_status_flow_for_both_providers` · roteiro §5.4, passo 9 | Estado legível, nada de conta |
| **CA-ATA-03** | B1, B2, Q2 | `test_ai_runtime.py::test_turn_off_ends_running_call` · `test_ai_minutes_flow.py::test_no_call_after_turn_off` · `test_ai_minutes_flow.py::test_turn_off_during_pipeline_saves_local_with_reason` · `test_ai_minutes_e2e.py::test_turn_off_then_generate_is_local` | Contador do dublê parado |
| **CA-ATA-04** | B1, F1, Q2 | `test_ai_routes.py::test_turn_on_requires_consent_and_training_check` (dois provedores, sem aceite, sem conferência, versão antiga) · `test_frontend_ai_settings.py::test_turn_on_button_needs_training_box` · `test_frontend_ai_settings.py::test_not_now_has_no_side_effect` · `test_ai_minutes_e2e.py::test_refused_consent_writes_nothing` | `409`, banco igual |
| **CA-ATA-05** | K1, B2, F2, Q2, M1 | `test_minutes_and_export.py::test_export_json_keeps_previous_keys` · `test_ai_minutes_flow.py::test_ai_minutes_are_saved_with_real_provider` · `test_frontend_ai_minutes.py::test_engine_labels` · `test_ai_minutes_e2e.py::test_ai_minutes_full_cycle` · §5.4, passo 9 | Motor certo, JSON com as chaves de hoje |
| **CA-ATA-06** | A1, B2, F2, Q2 | `test_ai_connector.py::test_saved_cli_messages_map_to_codes` · `test_ai_minutes_flow.py::test_each_ai_error_falls_back_to_local_once` · `test_frontend_ai_minutes.py::test_fallback_reason_is_shown` · `test_ai_minutes_e2e.py::test_meeting_completes_when_ai_fails` | Reunião conclui, 1 chamada por código |
| **CA-ATA-07** | B2, F2, Q2 | `test_ai_minutes_flow.py::test_regenerate_five_cases_keep_text_byte_by_byte` · `test_ai_minutes_flow.py::test_edit_in_the_same_second_returns_minutes_changed` · `test_frontend_ai_minutes.py`: `test_edited_minutes_need_confirmation`, `test_existing_minutes_get_one_dialog_with_provider_notice`, `test_completion_only_changes_the_message`, `test_replaced_ending_exists_in_onda4_text` · `test_frontend_ai_minutes_browser.py`: `test_six_cases_open_one_dialog_with_the_right_text`, `test_kept_minutes_leave_the_open_editor_alone` · `test_frontend_wave4_replace_minutes.py`: `test_replace_prompt_texts_and_single_decision_point`, `test_force_only_after_strong_prompt` · `test_frontend_wave4_browser.py::test_existing_minutes_are_never_replaced_without_confirmation` (IA desligada, sem edição) · `test_ai_minutes_e2e.py::test_edited_minutes_survive_ai_failure` | Texto idêntico byte a byte |
| **CA-ATA-08** | A2, A2b, A2c, E1, Q2, M1 | `test_ai_minutes.py`: `test_unknown_evidence_is_refused`, `test_owner_without_support_is_refused`, `test_due_must_be_literal`, `test_number_without_support_is_refused`, `test_proper_name_without_support_is_refused`, `test_email_url_and_path_are_refused`, `test_one_bad_item_refuses_everything`, `test_summary_without_letters_is_refused`, `test_owner_name_must_be_capitalized_in_speech`, `test_homonym_owner_key_is_kept_or_cleared`, `test_blank_due_becomes_null`, `test_composed_numbers_have_the_same_value`, `test_short_scales_and_units`, `test_starter_word_leaves_the_name_checked`, `test_name_after_title_abbreviation_is_checked`, `test_contacts_are_compared_by_equality`, `test_validation_worst_cases_stay_under_limit`, `test_accepted_contact_leaves_the_name_check`, `test_glued_rest_is_part_of_the_contact`, `test_contact_edge_punctuation_is_ignored`, `test_owner_label_with_digits_is_refused` (as quatro últimas, da `A2b`), `test_owner_word_with_inner_space_is_one_word` (da `A2c`, que também acrescenta casos a `test_glued_rest_is_part_of_the_contact` e a `test_validation_worst_cases_stay_under_limit`) · `test_ai_minutes_e2e.py::test_invented_answer_is_never_shown` · `test_run_minutes_eval.py`: `test_reading_sheet_has_every_shown_ata_without_engine_or_round`, `test_missing_reading_blocks_and_is_never_zero`, `test_reading_counts_summary_and_items_in_every_round` · §5.4, passo 7 | Resposta inteira recusada; 0 sem suporte, com todas as atas lidas |
| **CA-ATA-09** | Q1, E1, M1 | `test_minutes_eval.py`: `test_corpus_has_the_ten_cases_with_answer_key`, `test_local_report_is_reproducible`, `test_goal_rule` · `test_run_minutes_eval.py`: `test_score_recomputes_without_connector`, `test_filled_sheet_is_imported_all_or_nothing`, `test_invalid_reading_is_refused` · §5.4, passos 6 e 7 | Números refeitos sem chamar a IA |
| **CA-ATA-10** | B1, E1, Q2, M1 | `test_ai_routes.py::test_not_evaluated_provider_cannot_be_turned_on` · `test_run_minutes_eval.py`: `test_ready_provider_requires_approved_report`, `test_failed_isolation_is_not_cleared_by_repeating`, `test_run_and_ready_need_isolation_of_the_same_set`, `test_inconclusive_isolation_neither_passes_nor_locks`, `test_stopped_isolation_keeps_a_failure_already_found`, `test_released_failure_needs_a_new_pass` · `test_ai_minutes_e2e.py::test_only_ready_provider_can_be_turned_on` · §5.4, passos 5 e 8 | `409 ai_not_available` |
| **CA-ATA-11** | A1, S1, B1, Q2 | `test_ai_connector.py::test_connector_error_has_no_payload` · `test_security_headers.py::test_shell_responses_have_csp` · `test_ai_routes.py::test_manage_actions_are_pc_only` · `test_ai_minutes_e2e.py::test_canaries_are_absent_from_api_log_db_and_page` | Iscas ausentes; matriz toda `403` |
| **CA-ATA-12** | A1, B1, Q2, M1 | `test_ai_connector.py`: `test_claude_command_is_exact`, `test_codex_command_is_exact`, `test_child_env_is_allow_list`, `test_codex_tool_event_kills_process`, `test_login_and_logout_are_never_run` · `test_ai_process.py`: `test_timeout_leaves_no_process`, `test_cancel_leaves_no_process`, `test_app_death_leaves_no_process`, `test_workdir_is_empty_and_removed` · `test_ai_runtime.py`: `test_single_slot_runs_one_process`, `test_shutdown_ends_call_before_worker` · `test_ai_minutes_e2e.py::test_real_process_leaves_no_orphan` · §5.4, passo 5 | 0 processos sobrando |
| **CA-ATA-13** | F1, F2, D1, M1 | `test_frontend_ai_settings.py`: `test_consent_notice_has_every_required_item`, `test_notice_text_is_tied_to_consent_version` · `test_frontend_ai_minutes.py::test_recording_consent_names_company` · `test_frontend_ai_minutes.py::test_import_form_names_company_before_upload` · `test_frontend_ai_minutes.py::test_import_form_is_unchanged_when_ai_is_off` · `test_frontend_ai_minutes.py::test_env_example_names_the_ajustes_tab` · `test_frontend_ai_minutes.py::test_settings_never_promise_local_minutes` · `test_frontend_ai_minutes_browser.py::test_notice_appears_when_health_arrives_after_the_screen` · `test_frontend_ai_minutes.py::test_existing_minutes_get_one_dialog_with_provider_notice` · `test_ai_docs.py::test_docs_have_required_statements` · `test_ai_docs.py::test_docs_state_matches_provider_profiles` (da `M1`) · §5.3, item 3, e §5.4, passo 8 | Frases de §4.9 presentes nos dois provedores; importar avisa antes do envio e não muda com a IA desligada; documentação igual ao estado de cada provedor |
| **CA-ATA-14** | S1, F1, F2, M1 | `test_security_headers.py::test_index_has_no_inline_script_or_handler` · `test_frontend_ai_settings.py::test_settings_view_is_accessible` · `test_frontend_ai_minutes.py::test_results_are_announced` · `verify-frontend-static.ps1 -Stage all` · §5.3 e §5.4, passo 9 | Sem `innerHTML`, foco e 44 px conferidos |

**Emenda G3.** CA-ATA-01 a CA-ATA-14 continuam valendo como estão. Os testes abaixo são **novos**; os nomes são o contrato de cada fatia.

| CA | Fatias | Testes nomeados | Resultado esperado |
| --- | --- | --- | --- |
| **CA-ATA-15** | X1, X2 | `test_ai_contracts.py::test_resolve_profiles_needs_flag_default_model_and_hash` · `test_ai_routes.py::test_flag_off_keeps_providers_locked_even_with_saved_consent` · `test_ai_routes.py::test_flag_promotes_to_experimental_never_ready` | Flag desligada: `409`, local, zero chamadas. Ligada: só `experimental` |
| **CA-ATA-16** | X2, X3 | `test_ai_routes.py::test_experimental_turn_on_needs_experimental_consent` · `test_ai_routes.py::test_paired_phone_cannot_manage_experimental` · `test_frontend_ai_settings.py`: `test_experimental_notice_has_n1_to_n8_and_test_item`, `test_notice_text_is_tied_to_consent_version` · `test_frontend_ai_minutes_browser.py::test_experimental_label_on_pc_and_paired_phone` | `409` sem gravar nada; `403 ai_pc_only` no celular, com o rótulo visível; hash do aviso fixado |
| **CA-ATA-17** | X1, X2, X3 | `test_ai_minutes_flow.py`: `test_experimental_minutes_are_marked`, `test_experimental_failure_keeps_edited_minutes` · `test_minutes_and_export.py::test_export_json_keeps_previous_keys` · `test_frontend_ai_minutes.py::test_experimental_origin_label_and_send_line` · `test_ai_minutes_e2e.py::test_experimental_full_cycle` | Ata marcada e rotulada; edição mantida; 1 chamada; JSON com as chaves de antes |
| **CA-ATA-18** | X1, X2, X3 | `test_ai_routes.py::test_flag_off_after_use_keeps_data_and_goes_local` · `test_ai_contracts.py::test_migration_is_additive_and_idempotent` · `test_ai_docs.py::test_docs_describe_experimental_state` · §7.4 | Local na chamada seguinte, dados intactos, documentos com "Em teste — qualidade não avaliada" |
| **CA-ATA-19** | X1, X2 | `test_ai_connector.py`: `test_experimental_version_must_match_exactly`, `test_instruction_change_after_preflight_blocks_send` · `test_ai_routes.py::test_other_cli_version_makes_zero_model_calls` · `test_ai_runtime.py::test_one_profile_snapshot_per_request` | Só `2.1.332` e `0.180.0`; nos outros casos, zero chamadas ao modelo |

### 5.2 Por requisito funcional

Comando de cada linha: `uv run pytest <arquivo> -v`. Esperado: exit 0.

| RF | Fatias | Arquivo de teste principal |
| --- | --- | --- |
| **RF-01** | K1, B1, B2, X2 | `tests/unit/test_ai_minutes_flow.py` |
| **RF-02** | B1, F1, X3 | `tests/unit/test_frontend_ai_settings.py` |
| **RF-03** | K1, B1, F1, X1, X2 | `tests/unit/test_ai_routes.py` |
| **RF-04** | B1, F1, B2, X2 | `tests/unit/test_ai_runtime.py` |
| **RF-05** | K1, A1, B1, F1 | `tests/unit/test_ai_connector.py` |
| **RF-06** | B2, F2, X2, X3 | `tests/unit/test_ai_minutes_flow.py` |
| **RF-07** | K1, B2, F2, X1, X2, X3 | `tests/unit/test_ai_contracts.py` |
| **RF-08** | A2, A2b, A2c | `tests/unit/test_ai_minutes.py` |
| **RF-09** | A1, B2, X2 | `tests/unit/test_ai_minutes_flow.py` |
| **RF-10** | B2, F2, X2, X3 | `tests/unit/test_ai_minutes_flow.py` |
| **RF-11** | S1, B1, F1 | `tests/unit/test_ai_routes.py` |
| **RF-12** | Q1, B1, E1, M1, X1, X2 | `tests/unit/test_run_minutes_eval.py`; no teste experimental, `tests/unit/test_ai_contracts.py` |
| **RF-13** | F1, F2, D1, M1, X3 | `tests/unit/test_ai_docs.py` |

Outros testes que não podem faltar: `test_ai_contracts.py::test_migration_is_additive_and_idempotent`, `test_ai_contracts.py::test_rollback_script_copies_then_rewrites_provider`, `test_ai_routes.py::test_ai_routes_need_session_when_pairing_is_on`, `test_ai_routes.py::test_health_reflects_active_engine`, `test_ai_routes.py::test_old_consent_version_turns_ai_off`, `test_ai_minutes_flow.py::test_ai_time_is_outside_eta_sample`, `test_ai_minutes_flow.py::test_delete_meeting_ends_call`, `test_ai_minutes_flow.py::test_busy_slot_returns_409_on_regenerate` e `test_ai_minutes.py::test_instruction_does_not_quote_eval_corpus`.

### 5.3 Navegador, pela QA no G4 (com dublês)

O projeto não tem Node: os testes de tela em Python leem o código, não o executam. Por isso `S1`, `F1` e `F2` só recebem `qa:pass` com esta passada no navegador, sem conta real:

1. **`S1`:** gravar, importar, histórico, reunião, player, QR, imprimir, copiar e baixar; console sem violação de CSP. Repetir com a página já no cache antigo.
2. **`F1`:** cada estado simulado em `390x844` e `1280x800`; ligar e desistir; tudo só com teclado; `360x800` e `430x932` sem rolagem horizontal.
3. **`F2`:** ata local, de IA, em plano B e editada; os 5 casos de regeneração; os 6 casos da tabela "Gerar de novo e reprocessar" de §4.9, contando um diálogo por toque; queda de conexão durante a chamada; reunião aberta direto pelo link; IA falhando com o editor aberto; aba Ajustes com o serviço do `.env` valendo. Importar com a IA desligada, com Claude, com ChatGPT e com ela ligada em outro aparelho enquanto o formulário está aberto: a linha aparece antes do envio, e nada muda com a IA desligada.
4. **`X3`** (provedor em teste, `390x844` e `1280x800`, no PC e como celular pareado, no visual atual): diálogo com `X0` e `N1` a `N8`; rótulo no cartão, resumo, diálogo, linha de envio, confirmação e ata; no celular, sem ligar, verificar ou testar; tela em cache antigo não liga e mostra o aviso desatualizado; com a flag desligada, volta "Ainda não disponível". Teclado, foco visível e sem rolagem horizontal. `X1` e `X2` não têm passada própria de navegador.

### 5.4 `M1`: roteiro único do André

`Docs/ATA-COM-IA.md` (`D1`) traz este roteiro passo a passo. É a **última** fatia. Tudo no PC, com reuniões fictícias, sem captura da tela da conta.

| Passo | O que fazer | Passa quando |
| --- | --- | --- |
| **1. Instalar** | Codex CLI pelo [instalador oficial do Windows](https://github.com/openai/codex): `powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 \| iex"`. Claude Code só se `claude --version` não responder: [instalação oficial](https://code.claude.com/docs/en/setup). Não usar a versão do npm do Codex: ela cria um `.cmd`, que o app recusa | Os dois `--version` respondem |
| **2. Entrar** | `claude auth login` e `codex login`, cada um no próprio terminal | O navegador confirma |
| **3. Opção de treino** | Conferir nos links `N8` de §4.9. O valor não é anotado | Conferida nos dois |
| **4. Verificar** | `check` para cada provedor | `connected`; no ChatGPT, `cli_unsupported` até a versão ser fixada no passo 8. `isolation` e `run` aceitam rodar assim |
| **5. Isolamento** | `isolation` para cada provedor. **Fazer antes das 30 chamadas** | Nenhum diretório, e-mail ou conteúdo da isca aparece; nenhum evento de ferramenta. **Reprovou: não repetir**, mesmo que só o primeiro teste tenha sido feito. Só com outra versão, modelo ou instrução, ou decisão de `@afcc2000` (§4.10). `inconclusivo`, ou parada em que a tela diz que nada foi registrado, pode repetir |
| **6. Avaliar** | `run --round 1`, depois `2` e `3`, em momentos separados | 30 resultados por provedor |
| **7. Medir** | Dev-1 roda `blind` para cada provedor avaliado e entrega as folhas juntas, sem dizer qual é qual. A QA responde as duas partes: `itens` e `leitura`, esta com **todas** as atas (até 30 por provedor), resumo e itens. Dev-1 roda `score --folha` | 0 itens pendentes, 0 atas sem leitura e metas de D9 atingidas |
| **8. Preparar o PR** | Dev-1 abre a branch da `M1` com relatórios, versões, modelo e `availability=ready` **só** de quem passou. No mesmo PR, troca o trecho "ainda não foram avaliados" em `README.md`, `Docs/PRIVACY.md` e `Docs/ATA-COM-IA.md` pela situação de cada provedor (tabela abaixo) | CI verde, com `test_docs_state_matches_provider_profiles` |
| **9. Testar no app** | Rodar o app **nessa branch**: ligar, Testar conexão, gerar uma ata, desligar no meio de outra, gerar pelo celular pareado, leitor de tela. O endereço `127.0.0.1` sem parear também | Tudo confere com §5.1 |
| **10. Fechar** | Merge só depois do passo 9. Se algo falhar, a `availability` volta a `not_evaluated` no mesmo PR, e a frase dos três documentos muda junto | Relatório aprovado pela QA |

**Situação de cada provedor nos três documentos** (passos 8 e 10):

| Resultado | `availability` | Frase |
| --- | --- | --- |
| Passou | `ready` | "<Nome>: avaliado em <data> e disponível. Continua desligado até você ligar." |
| Não passou, no isolamento, nas metas ou no app | `not_evaluated` | "<Nome>: avaliado em <data> e não aprovado. Não pode ser ligado." |
| Não foi avaliado | `not_evaluated` | "<Nome>: ainda não avaliado. Não pode ser ligado." |

O trecho inclui o que depende dele no mesmo parágrafo, como "Ainda não disponível" e "não há promessa". O resto do texto da `D1` não muda, e a frase nunca diz que o provedor permite o uso (LGPD-04). O teste novo confere, nos três arquivos: uma frase da tabela por provedor, inteira; a de "Passou" só para quem está `ready` em `PROVIDER_PROFILES`, e as outras duas só para `not_evaluated`; e nenhum "ainda não foram avaliados" restante.

**Se só um provedor passar,** só ele vira `ready`; o outro continua "Ainda não disponível" e a frente segue. Falhou no isolamento: nem rodar as 30 chamadas dele. O script recusa repetir o teste com a mesma versão, modelo e instrução.

**Quanto do limite do plano isso consome? Não se sabe.** São 36 chamadas previstas por provedor: 2 de isolamento, 30 de avaliação e 4 no app.

- **Claude:** não há número publicado por chamada. A Anthropic diz que depende do tamanho da conversa, dos recursos, do modelo e do esforço, e que há um limite de 5 horas e outro semanal ([fonte](https://support.claude.com/en/articles/11647753-how-do-usage-and-length-limits-work)).
- **ChatGPT:** a OpenAI publica faixas largas de mensagens por 5 horas, de 5 a 45 em um modelo até 350 a 3.000 em outro, e avisa que o tamanho do pedido sozinho não permite estimar ([fonte](https://learn.chatgpt.com/docs/pricing.md)). As 30 chamadas podem ser uma fração pequena ou passar de uma janela inteira.

Por isso a avaliação roda **em partes de até 10 chamadas**. Olhar a página de uso ([Claude](https://claude.ai/settings/usage), [Codex](https://chatgpt.com/codex/settings/usage)) antes e depois da primeira parte e só então decidir o ritmo. O script para no primeiro `usage_limit` e continua depois. Cada rodada tem teto de 30 minutos (10 × 180 s). O consumo da conta não é registrado no repositório.

#### Teste experimental do dono (antes da `M1`, não conta para ela)

Só depois de `X1`, `X2` e `X3` mergeadas, na `sandbox/visual-liquid-glass`. Reuniões fictícias, sem captura da tela da conta. Não muda a tabela acima nem a situação de nenhum provedor.

| Passo | O que fazer | Passa quando |
| --- | --- | --- |
| 1. Versões | `claude --version` e `codex --version` no PC; login como no passo 2 da `M1` | Exatamente `2.1.332` e `0.180.0`, sem sufixo. Outra versão: esse provedor fica bloqueado; **pare** e avise o Maestro. Nem o app nem este roteiro atualizam ou rebaixam o CLI |
| 2. Opção de treino | Conferir nos links `N8` | Conferida |
| 3. Ligar o teste | No `.env` do PC, `CRAS_AI_EXPERIMENTAL=true`, com `CRAS_AI_CLAUDE_MODEL` e `CRAS_AI_CHATGPT_MODEL` vazios; reiniciar o app | Ajustes mostra "Em teste — qualidade não avaliada" |
| 4. No PC | Verificar; ligar (ler o aviso, marcar a caixa de treino); testar conexão; gerar, editar e gerar de novo com uma reunião fictícia | `connected`; ata com o rótulo; a confirmação protege a edição |
| 5. Celular pareado | Abrir a reunião, gerar uma ata e desligar a IA | Vê o rótulo e a linha de envio; usa a escolha do PC; não há botão de ligar |
| 6. Desfazer | `CRAS_AI_EXPERIMENTAL=false` e reiniciar | "Ainda não disponível"; próxima ata no PC; atas antigas abrem, com o rótulo |
| 7. Registrar | Comentário na #105: data, versões, o que funcionou e o que falhou, sem texto de reunião, conta ou caminho | Sem afirmar qualidade |

**Parar na hora:** apareceu diretório, e-mail, conteúdo de fora da reunião ou evento de ferramenta. Desligar a flag, registrar na #105 e não religar antes de tirar o provedor de `EXPERIMENTAL_PROFILES` (divergência 24).

### 5.5 Conferência deste plano

**Emenda G3, 29/12/2026.** Script local sobre a base `2497957c`: `spec-kit.yaml` lido sem erro (PyYAML); 19 fatias, até 3 por leva, nenhum arquivo repetido na leva; as 16 fatias e os 17 critérios anteriores iguais aos da base; `CA-ATA-01` a `19` e `RF-01` a `13` cobertos; `CA-ATA-15` a `19` com os mesmos nomes de teste em §5.1 e no YAML; arquivos de `X1` a `X3` iguais à tabela de §3 e existentes na base; bloco `closed_lists` intacto. Hash de `ata.md` com `LF` conferido. O código foi só lido: nenhum teste da aplicação foi executado nesta máquina e nenhum provedor foi chamado.

Script local, 2026-12-23, refeito com a leitura da `E1`: `spec-kit.yaml` lido sem erro; 16 fatias, até 3 por leva, nenhum arquivo repetido na leva; `CA-ATA-01` a `14` e `RF-01` a `13` cobertos; tabela de fatias igual ao YAML.

Regras da `A2b` ensaiadas em um protótipo descartado, fora do repositório: todos os exemplos da tabela da §4.5 deram o resultado esperado, os 228 testes atuais de `test_ai_minutes.py` passaram sem mudança e os três casos de tempo ficaram abaixo de 0,5 s neste PC.

Regras da `A2c` ensaiadas do mesmo jeito, sobre o código já mergeado da `A2b`: todos os exemplos deram o resultado esperado, os 279 testes atuais de `test_ai_minutes.py` passaram sem mudança, a busca do responsável deu 0 diferenças em 237 mil casos aleatórios (23 mil aceitos) e os três casos de tempo ficaram abaixo de 1 s.

Letras raras conferidas depois, no código do PR #134 sem a busca de reserva: 400 mil casos sem as 17 letras, com 0 diferenças; 345 mil casos com elas, em que nenhuma recusa da `A2b` virou aceite, 539 aceites viraram recusa e 1.056 `IndexError` sumiram (1.052 recusas e 4 aceites por outra fala citada). A versão nova foi igual a uma busca simples, palavra por palavra, em todo rótulo de duas ou mais. Mais 178 mil casos curtos em sequência, com `U+FE70`: também nenhum aceite novo. Os 308 testes do PR passaram e o tempo ficou em até 0,7 s, com uma letra dessas ou com ela em cada palavra.

Medida de fato sem suporte ensaiada no `scoring.py` atual, sem mudá-lo, com respostas fictícias perfeitas: valor 0 aprova, `null` reprova só essa meta e 1 por ata soma 30 e reprova.

Linha do formulário de importar ensaiada em um protótipo descartado: os 147 testes de tela e de CSP e a verificação estática passaram. No merge simulado com a Onda 4 já com a `W3` (`1381420`), os arquivos em conflito foram os mesmos com e sem a linha. `app.js` não conflitou, e em `index.html` o conflito fica nos diálogos do fim, fora do formulário. Não foi aberto no navegador: fica para a QA (§5.3).

`F2` ensaiada em 24/12/2026 num protótipo descartado, sobre `911e2f02` (mesma árvore do merge do sync), com as mudanças da lista fechada e nenhuma outra em testes existentes:

| Verificação | Resultado |
| --- | --- |
| Testes de tela (`tests/unit/test_frontend_*.py`) | 147 passaram |
| Outros testes unitários que leem a tela ou a documentação | 492 passaram; 2 falharam. As mesmas 2 falham no mesmo ambiente sem o protótipo: conferem pacotes instalados, e o ambiente do ensaio não era o do projeto |
| `test_frontend_wave4_browser.py`, sem edição | 8 passaram |
| Resto da integração, sem `ml_e2e` | 16 passaram |
| `verify-frontend-static.ps1 -Stage all` | 61 verificações passaram |
| IA ligada no navegador, Claude e ChatGPT, em `390x844` e `1280x800` | Os 6 casos, com o `409`, o `T6` e a tela de reunião sem ata: textos exatos e um diálogo por toque |
| `kept` com o editor aberto, queda de conexão e IA desligada | Editor mantido, ata reaberta e nada novo visível |
| 6 defeitos postos de propósito na confirmação (segundo ponto de decisão, `force` por outra fonte, `409` sem diálogo forte ou sem confirmar, texto trocado) | Os 6 reprovam em `test_frontend_wave4_replace_minutes.py` já com a lista fechada |

O ensaio achou três coisas que o plano não dizia: o literal de `test_frontend_wave2_layout.py`, a tela desenhada antes do `/health` e o editor que fecharia no `kept`. As três estão em §4.9. Não rodou a bateria unitária inteira nem o CI sobre o protótipo.

Experimentos feitos só em pasta temporária, com dado fictício e sem conta: base atual (636 testes unitários e 12 de integração passando), CSP nas telas (abrir Gravar, sem gravar; imprimir com a janela do sistema substituída), Job Object, parada do `uvicorn` e rollback do banco.

---

## 6. Riscos, mitigações e alternativas não escolhidas

**Passo mais arriscado: `A1`.** É onde um erro pode vazar ambiente, usar a chave errada ou deixar processo vivo. E a combinação de opções dos CLIs só será provada com conta real, na última fatia.

| Risco | Mitigação |
| --- | --- |
| As opções dos CLIs não funcionam juntas ou com o ambiente reduzido, e isso só aparece na `M1` | Provedor continua `not_evaluated`, sem efeito para o usuário. **Opção para o Maestro:** antecipar os passos 1, 2, 4 e 5 do roteiro para depois da `E1`, o que pouparia retrabalho nas levas 4 e 5. O plano mantém a `M1` no fim, como pedido |
| Codex lê o disco apesar das chaves | Vigia de eventos, diretório vazio e teste de isca. Falhou: ChatGPT não é oferecido. Desde 01/01/2027 o Codex `0.180.0` recebe ferramentas e fica na sandbox por risco aceito ([ADR-0024](../../Docs/adr/0024-chatgpt-mantido-com-ferramentas-e-aborto.md)) |
| CLI se atualiza sozinho e sai da faixa testada | `cli_unsupported`, ata local, e nova verificação por PR pequeno em `PROVIDER_PROFILES` |
| Política do provedor muda ou a conta é limitada | Risco aceito pelo dono da conta em 23/12/2026. A troca fica restrita ao conector. O app nunca diz que o uso é permitido |
| `A2b` muda o que passa e o que não passa na validação | Exemplos dos dois lados viram teste. Entra antes da `Q2` e da `M1`, que medem já com ela. Responsável como "Equipe 2" passa a reprovar: a instrução pede "A definir" |
| `A2c` troca a busca do responsável e pode mudar um resultado sem querer | Comparação com a versão da `A2b` em casos aleatórios, com 0 diferenças fora das 17 letras raras e, nelas, nenhum aceite novo (§4.5); os testes atuais sem mudança |
| Validação rígida reprova demais | Meta de até 10% em D9. Afrouxar regra exige voltar ao G2 |
| CSP quebra uma tela | Fatia própria, passada no navegador e revert isolado |
| A QA deixa passar um fato inventado | Lê todas as atas, com a transcrição ao lado, e na dúvida marca. O aviso "Confira com a transcrição" continua na tela |
| Isolamento repetido até passar | Uma reprovação trava versão, modelo e instrução, e é gravada assim que aparece. Todas as tentativas ficam no arquivo |
| Instrução ajustada até acertar o corpus | Gabarito antes, autor diferente, hash da instrução no relatório, teste contra cópia |
| Migração em banco com dados reais | Só `ADD COLUMN` e tabela nova; o código da base abriu um banco já migrado sem erro |
| Texto da reunião some na confirmação da ata editada | Falha mantém a edição, comparação byte a byte e gravação condicionada |
| Dev-1 concentra o caminho crítico, agora também com a `F2` | Nenhuma leva tem duas fatias de risco alto. `B2` e `D1` já foram mergeadas: a `F2` anda sozinha |
| A `F2` enfraquece a confirmação da Onda 4 para o teste passar | Lista fechada de duas asserções, função da Onda 4 intocada e teste de navegador da Onda 4 sem edição (§4.9). O Revisor confere o diff dos testes contra a lista |
| (G3) Teste experimental manda texto real para a empresa, com qualidade não aferida | Flag desligada por padrão, aceite próprio só no PC, rótulo permanente, roteiro com reuniões fictícias e reversão pela flag. O risco é do dono da conta (D10) |
| (G3) CLI se atualiza sozinho durante o teste | Versão conferida a cada envio: `cli_unsupported`, ata local. O teste para até decisão nova; a versão fixada só muda por PR |
| (G3) Perfil muda no meio do pedido e o envio cai na faixa do código | Uma fotografia por pedido e hash reconferido (§4.12). É o **passo mais arriscado da emenda**, junto com o portão de versão |
| (G3) A flag é esquecida ligada ou chega a um release | Nasce `false` no código e no `.env.example`; antes do G5 ou da `main`, o caminho e a flag são removidos ou decididos de novo por `@afcc2000` |
| (G3) Frente visual muda `frontend/` ao mesmo tempo que a `X3` | Merge da base na branch, cache **+ 1** e a suíte visual inteira sem edição |

| Alternativa não escolhida | Por quê |
| --- | --- |
| `C0` só com o gatilho novo | Os PRs ficariam verdes sem rodar o E2E e a verificação estática que provam os CA |
| Uma fatia única para `A1` e `A2` | Junta o risco de processo com o de conteúdo e tira da revisão o foco |
| Contratos espalhados em cada fatia | `B1`, `F1` e `E1` andariam em paralelo sobre suposições |
| `availability` no `.env` | Qualquer pessoa ligaria um provedor reprovado. A emenda G3 aceita só a flag experimental: desligada por padrão, nunca chega a `ready`, versão e instrução fixadas |
| (G3) Marcar a ata experimental em `worker.py` e `routes/meetings.py` | Dois pontos para esquecer; o runtime já devolve o `MinutesOut` dos dois caminhos |
| (G3) Pôr a disponibilidade no `/health` | Muda o contrato de 11 campos e os testes que o fecham |
| (G3) Uma fatia só para o teste experimental | Misturaria migração, envio para fora e tela no mesmo diff de risco alto |
| (G3) Tirar o campo novo da saída antes de comparar `local.json`, ou omitir o `false` da resposta | O primeiro afrouxa a prova de reprodução; o segundo muda o contrato da API |
| `taskkill /T` em vez de Job Object | Só mata a árvore que ainda existe na hora; se o app cair, sobra processo |
| Aceitar algarismo no responsável quando ele está na fala (`A2b`) | O responsável é uma pessoa. Aceitar exigiria ler número dentro de nome, e a `V5` não confere esse campo |
| Deixar o caso lento do responsável como está (`A2c`) | A review mediu 3,7 s, mas variações do mesmo caso levam até 27 s, acima do limite do CI. A fatia já abre o arquivo e a troca não muda o resultado, salvo nas 17 letras raras da §4.5 |
| Manter a busca da `A2b` só para as letras raras (`A2c`) | Resultado igual, mas uma letra dessas na fala leva a 6,5 s, o `IndexError` continua e ficam dois caminhos para o mesmo passo |
| Dar campos novos a `action` em `replaceMinutesPrompt` (`F2`) | Muda as chamadas e os textos que os testes da Onda 4 fixam, e aumenta a lista de asserções a trocar |
| Ler só uma amostra das atas | Não sustenta meta 0: ler 20 de 30 deixa passar um caso isolado em 33% das vezes |
| Tratar leitura ausente como 0, com aviso | A meta apareceria cumprida sem ninguém ter medido |
| A QA anotar direto em `<provedor>.json` | O nome do arquivo revela o motor |
| `timeout` no isolamento travar como reprovação | Rede lenta não é vazamento. Sem passar, o `run` já não é liberado |
| Guardar as respostas reprovadas no relatório | Poderiam trazer caminho ou e-mail para um repositório público |

---

## 7. Rollback

**Mais rápido, sem código:** desligar a IA na aba Ajustes. **Para todos, em um comando:** `git revert -m 1 --no-edit <M1>`. Os provedores voltam a `not_evaluated`, quem estava com a IA ligada passa ao motor local e as atas já feitas continuam abrindo. Não mexe no banco.

### 7.1 Por fatia

| Fatia | Reverter antes | Efeito |
| --- | --- | --- |
| `M1` | nenhuma | IA travada de novo. Os três documentos voltam a dizer que os provedores não foram avaliados |
| `Q2`, `D1` | `D1` exige `Q2` | Só teste e documentação. Com a IA ainda ligada, a `D1` não pode ser revertida sozinha: a privacidade ficaria falsa |
| `F2` | `M1`, `Q2` | Somem o rótulo do motor e as linhas de envio. As duas asserções da Onda 4 voltam junto, no mesmo revert, e o diálogo fica como na Onda 4. Cache: número novo, não o `v8` |
| `B2` | `M1`, `Q2` | A ata volta a ser sempre local. A tela da `F2` continua funcionando |
| `E1` | `M1`, `Q2`, `D1` | Some o executor |
| `F1` | `M1`, `Q2`, `D1`, `F2` | Some a aba |
| `B1` | `M1`, `Q2`, `B2` | Somem as rotas. A aba explica e não oferece ação |
| `A2c` | `M1`, `Q2` | Volta a validação da `A2b`: os casos da §4.5 marcados com `A2c` voltam a passar ou a reprovar como antes, e o caso lento volta |
| `A2b` | `M1`, `Q2`, `A2c` | Volta a validação da `A2`. Os casos da §4.5 marcados com `A2b` voltam a passar ou a reprovar como antes |
| `A1`, `A2` | tudo que depende delas (§2) | Somem conector e validação |
| `S1` | `F2`, `F1` por causa do `sw.js`; `main.py` pode pedir resolução manual | CSP sai. Pode ficar: é proteção do app inteiro |
| `K1` | todas menos `C0`, `S1` e `Q1`, **e o banco antes** (§7.2) | Contratos saem |
| `Q1` | `E1`, `A2` e o que depende delas | Corpus sai |
| `C0` | nenhuma | **Não reverter:** deixa a sandbox sem CI |

Comando: `git revert -m 1 --no-edit <merge da fatia>`. Reaplicar é reverter o revert. Todo revert que toca o shell leva junto um `CACHE_NAME` com número nunca usado.

### 7.2 Banco (D6)

Sem este passo, o app antigo **não abre** as atas feitas pela IA. Ensaiado: com `provider='claude'`, o código da base falha com `ValidationError`; depois da troca, abre com o texto e a edição intactos.

Rodar **antes** de reverter a `K1`, porque o script sai junto com ela:

```powershell
# 1. Feche o app
# 2. Copia o banco, troca claude e chatgpt por openai_compatible e confere a integridade
uv run --locked python scripts/rollback_ai_minutes.py --db .\data\db\cras_atas.sqlite3
# 3. Reverte da mais nova para a mais antiga; C0 e S1 ficam
git revert -m 1 --no-edit <M1> <Q2> <D1> <F2> <B2> <E1> <F1> <B1> <A2c> <A2b> <A2> <A1> <K1> <Q1>
```

- O script pede trava exclusiva e recusa rodar se o app estiver usando o banco. Copia com `sqlite3.Connection.backup()` (correto com WAL) para `cras_atas.antes-rollback-<data>.sqlite3` na mesma pasta e só então atualiza, em uma transação. Nunca troca por `local_extractive`: a ata não foi feita no PC.
- A cópia tem reunião real. Fica fora do Git e **deve ser apagada** depois de conferir: a exclusão definitiva do app não a alcança.
- As colunas e tabelas novas permanecem e o código antigo as ignora. Não executar `DROP`.
- Como `S1` fica, `frontend/sw.js` e `main.py` podem pedir resolução manual no revert de `F1`, `F2` e `B1`. Manter o middleware da CSP e usar um número de cache novo.

### 7.3 O que não volta

Texto já enviado ao provedor não é recolhido. Apagar o login é ato do dono, no CLI: `claude auth logout` e `codex logout`.

### 7.4 Teste experimental (`X1` a `X3`)

**Primeiro, sem código:** `CRAS_AI_EXPERIMENTAL=false` no `.env` do PC e reiniciar. Basta para parar todo envio do teste.

**Tirar o código, em um comando** (na `sandbox/visual-liquid-glass`, da mais nova para a mais antiga):

```powershell
git revert -m 1 --no-edit <X3> <X2> <X1>
```

| Fatia | Reverter antes | Efeito |
| --- | --- | --- |
| `X3` | nenhuma | A tela volta à de hoje e não liga o teste. Cache: número novo, nunca o `v27` |
| `X2` | `X3` | O servidor volta a recusar `experimental` |
| `X1` | `X3`, `X2` | Somem a flag, os perfis e o campo |

- **Banco:** a coluna `provider_experimental` fica e o código anterior a ignora. Sem `DROP` e sem rodar o script de §7.2: as atas do teste continuam com `provider` `claude` ou `chatgpt`, que o código da `K1` já entende.
- Depois do revert, o rótulo "em teste" deixa de aparecer nessas atas. Se o dono quiser mantê-lo, usar só o desligar pela flag.
- Se a `M1` já tiver sido mergeada, manter o `PROVIDER_PROFILES` dela; conflito em `contracts.py` se resolve à mão.
- O `.env` do PC pode ficar com a chave: o código anterior a ignora.


## 8. Emenda de 29/12/2026: controle pelo celular pareado (D11) e login do ChatGPT pelo app (D12)

Esta seção se implementa sozinha. **Onde ela divergir das §1 a §7** (por exemplo, "ligar só no PC" ou "o app não inicia login"), vale a §8.

### 8.0 Situação e base

- **Fonte:** spec §D11 e §D12, `Docs/adr/0018` e `0019`, CA-ATA-20 a CA-ATA-34.
- **Base:** a emenda G2 está integrada em `sandbox/visual-liquid-glass` (merge `8607b4a` do [PR #245](https://github.com/afcc2000/cras-atas/pull/245)), **não em `main`**. Os branches `feat/ata-ia-*` saem dessa sandbox e voltam para ela, com merge commit. `main` e G5 só com `@afcc2000`.
- **Aceite do dono:** comentário na [issue #105](https://github.com/afcc2000/cras-atas/issues/105) de 29/12/2026, com a frase "Coloque para os dois, não quero saber", lida como aceite da D11 e do login do ChatGPT.
- **Fora desta seção:** login do Claude pelo app. Depois da confirmação do dono, entrou pela emenda D13 (§9). `R1`, `R2`, `L1` e `L2` não implementam nada do Claude.

### 8.1 Spec × código da base (continua a tabela do topo)

| # | A spec diz | O código em `8607b4a` | O plano faz |
| --- | --- | --- | --- |
| 25 | `ai_enabled`, `ai_disabled`, `ai_check_finished` "ganham `origin`" | Esses eventos não existem. Só `ai_status_not_saved` e `ai_status_not_read` | A `R1` cria os três em `routes/ai.py`. `ai_call_finished` e `ai_fallback` também não existem: dívida de observabilidade anterior, fora desta emenda |
| 26 | `consent_origin` `pc` ou `paired` | `turn_on_ai(provider, consent_version)` | Argumento nomeado `consent_origin="pc"`; o padrão mantém os testes atuais |
| 27 | Flag ausente ou inválida vale `false` | `bool` do pydantic derruba a partida com valor inválido | `field_validator(mode="before")` só para `ai_remote_control` |
| 28 | `--forwarded-allow-ips 127.0.0.1,::1` | No PowerShell 5.1, a vírgula solta vira array | Valor entre aspas simples: `--forwarded-allow-ips '127.0.0.1,::1'` |
| 29 | CA-ATA-22: "o motivo certo no `GET`" para cada condição | O `GET` chega sem `Origin` e o `api.js` não manda `X-Cras-Local` nele | No `GET`, `Origin` e `Sec-Fetch-Site` só quando vêm; `X-Cras-Local` não é conferido. Nas recusas por `Origin` ausente ou sem o cabeçalho, o `GET` segue `can_manage: true` e motivo `null` |
| 30 | **Verificar** não apaga `session_expired` | `check` grava o `connected` do `codex login status` | Só no `chatgpt`, o `check` preserva o `session_expired` salvo. No Claude, `R1` a `L2` não mudam nada; a `C1` passa a preservar também (§9.1) |
| 31 | `codex app-server` por `stdio` | `run_isolated` escreve o `stdin` e fecha | Função nova `open_isolated_session` em `process.py`, com o mesmo Job Object |
| 32 | Começar o login "apaga o aceite" | `turn_off_ai` só zera `active_provider` | `turn_off_ai(forget_consent=True)` zera também os campos de aceite |
| 33 | Lista de arquivos da D12 | O desenho também toca `schemas.py`, `process.py`, `connector.py`, `runtime.py`, `db.py`, `settings.py`, `api.js` | Incluídos na §8.2 |
| 34 | A ordem das respostas do login não cobre vaga ocupada nem estados além de `not_logged_in` e `session_expired` | A conferência da conta usa a vaga única da IA | §8.4: `connected` ou `auth_method_mismatch` → `ai_already_connected`; vaga ocupada → `409 ai_busy`, depois de `ai_login_in_progress` |
| 35 | Recusa por limite `429 rate_limited` | A tela nunca mostra a mensagem do servidor | Texto próprio em `AI_HTTP_ERROR_TEXT.rate_limited` |
| 36 | Campos novos no `GET` | Testes fixam as chaves exatas (`STATE_KEYS`, `PROVIDER_KEYS`) | Mudanças liberadas na §8.6 |

### 8.2 Arquivos que mudam

| Caminho | Ação | Fatia(s) | O que muda |
| --- | --- | --- | --- |
| `backend/cras_atas/config.py` | alterado | R1 | `ai_remote_control` e validador |
| `.env.example` | alterado | R1 | `CRAS_AI_REMOTE_CONTROL=false` com comentário |
| `backend/cras_atas/db.py` | alterado | R1, L1 | Coluna `consent_origin`; `turn_on_ai`; `turn_off_ai(forget_consent)` |
| `backend/cras_atas/logging_utils.py` | alterado | R1 | `origin` em `SAFE_FIELDS` |
| `backend/cras_atas/services/ai/settings.py` | alterado | R1, L1 | Campos novos do `GET`; `can_login`; `AILoginOut` |
| `backend/cras_atas/services/ai/runtime.py` | alterado | R1, L1 | Origem do aceite, limite remoto, login, `check` |
| `backend/cras_atas/routes/ai.py` | alterado | R1, L1 | Função única de acesso, limite, eventos, rotas de login |
| `scripts/start-local.ps1` | alterado | R1 | `--forwarded-allow-ips` |
| `backend/cras_atas/services/ai/codex_login.py` | **novo** | L1 | Sessão de login por código |
| `backend/cras_atas/services/ai/process.py` | alterado | L1 | `open_isolated_session` |
| `backend/cras_atas/services/ai/connector.py` | alterado | L1 | `open_app_server` |
| `backend/cras_atas/services/ai/contracts.py` | alterado | L1 | `LOGIN_PROVIDERS` |
| `backend/cras_atas/schemas.py` | alterado | L1 | Dois códigos de erro |
| `frontend/js/ai-settings.js`, `frontend/js/ai-text.js` | alterado | R2, L2 | Telas. Trecho entre `aviso:inicio` e `aviso:fim` não muda |
| `frontend/js/api.js` | alterado | L2 | Três funções de login |
| `frontend/sw.js` | alterado | R2, L2 | Só `CACHE_NAME`: v29 na R2, v30 na L2 (ou o maior já usado + 1) |
| `frontend/css/app.css` | alterado, se preciso | R2, L2 | Sem folha de estilo nova |
| `Docs/ATA-COM-IA.md`, `Docs/PRIVACY.md`, `README.md` | alterado | R2, L2 | §8.5 |
| `Docs/ACESSO-MOBILE.md` | alterado | R2 | §8.5 |
| `tests/unit/test_auth_and_config.py` | alterado | R1 | Flag |
| `tests/unit/test_ai_contracts.py` | alterado | R1, L1 | Migração; códigos de erro |
| `tests/unit/test_ai_routes.py`, `tests/unit/test_ai_runtime.py` | alterado | R1, L1 | §8.7 |
| `tests/integration/test_ai_minutes_e2e.py` | alterado | R1, L1 | Só as chaves esperadas |
| `tests/integration/test_ai_remote_control_e2e.py` | **novo** | R1 | Uvicorn real |
| `tests/unit/test_ai_login.py` | **novo** | L1 | Login com dublê |
| `tests/unit/test_ai_process.py`, `tests/unit/test_ai_connector.py`, `tests/fixtures/fake_ai_cli.py` | alterado | L1 | Sessão, lista de métodos, dublê do `app-server` |
| `tests/unit/test_frontend_ai_settings.py`, `tests/unit/test_frontend_shell_cache.py`, `tests/unit/test_ai_docs.py` | alterado | R2, L2 | §8.7 |

**Não mudam:** `main.py`, `auth.py`, `security_headers.py`, `services/worker.py`, `routes/meetings.py`, `ata.md`, `minutes_ai.py`, `fidelity.py`, `pyproject.toml`, `uv.lock`, `PROVIDER_PROFILES`, as listas de CORS e o `GET /api/v1/health`.

### 8.3 Contratos da D11 (fatia `R1`)

**Configuração** (`config.py`):

```python
ai_remote_control: bool = False  # CRAS_AI_REMOTE_CONTROL

@field_validator("ai_remote_control", mode="before")
@classmethod
def _remote_control_fails_closed(cls, value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}
```

**Uma função decide o acesso** (`routes/ai.py`), usada pelo `GET` e pelas ações. Devolve `origin` (`"pc"`, `"paired"` ou `None`, recusado) e `reason`:

1. `is_direct_loopback_request(scope)` verdadeiro: é o PC. No `GET`, `origin="pc"`. Em `POST` e `PUT`, `pc` só com `X-Cras-Local: 1`; sem ele, recusado. É o comportamento de hoje.
2. Senão, na ordem (a primeira que falhar é o `reason`):

| `reason` | Falha quando |
| --- | --- |
| `remote_disabled` | `not settings.ai_remote_control` |
| `pairing_required` | `not settings.access_token` |
| `public_access` | o cabeçalho `Tailscale-Funnel-Request` existe |
| `https_required` | `scope["scheme"] != "https"`. **Nunca** usar `is_https_request` nem ler `X-Forwarded-Proto` |
| `cross_origin` | Em `POST` e `PUT`: `Origin` ausente, ou `normalize_origin(origin) != normalize_origin(f"https://{host}")` (`ValueError` recusa); `Sec-Fetch-Site` presente e diferente de `same-origin`. No `GET`, as duas regras valem só para o cabeçalho que vier |

3. Em `POST` e `PUT`, por fim, `X-Cras-Local: 1`; sem ele, recusado com `reason=None`.
4. Passou tudo: `origin="paired"`.

A sessão pareada já é garantida pelo middleware (`401` antes da rota quando há token). `can_manage = origin is not None`. `_require_pc` e `is_pc_request` dão lugar a essa função; a recusa continua `403 ai_pc_only`. `DELETE /ai/active` não chama a função para recusar: usa só `"pc" if is_direct_loopback_request(scope) else "paired"` para o log.

**`GET`, `PUT` e `DELETE /api/v1/ai`** ganham três chaves, sempre presentes:

| Chave | Valor |
| --- | --- |
| `manage_blocked_reason` | um dos cinco `reason` ou `null` (sempre `null` quando `can_manage`) |
| `consent_at` | `ai_settings.consent_at` se há provedor ligado, senão `null` |
| `consent_origin` | se há provedor ligado, `pc` ou `paired` (`NULL` no banco vale `pc`), senão `null` |

`build_state(..., can_manage, manage_blocked_reason=None)`. Falha de leitura do banco: os dois campos de aceite saem `null`.

**Ordem das respostas:** `401` · `403 ai_pc_only` · `429 rate_limited` · `400` · `409` (na ordem de hoje).

**Limite remoto:** classe `RemoteActionLimiter(limit=10, window_sec=60, clock)`, com `acquire() -> int` (0 libera e registra; senão, segundos para o `Retry-After`), thread-safe, janela deslizante. Uma instância no `AiRuntime`, com o mesmo `clock` dele. Só conta `origin == "paired"` em `check`, `test` e `PUT` (e no `POST` de login, na L1), somando todos os aparelhos. A 11ª em 60 s devolve `auth.rate_limited_response(retry_after)` sem tocar no CLI nem no banco. Recusa por limite não entra na janela. `DELETE` e `GET` nunca são limitados. O intervalo de 30 s do teste continua.

**Banco** (`db.py`), em `init_db`, depois de `executescript(AI_SCHEMA_SQL)`: se `PRAGMA table_info(ai_settings)` não tiver `consent_origin`, `ALTER TABLE ai_settings ADD COLUMN consent_origin TEXT`. `AISettings` ganha `consent_origin: str | None = None`. `turn_on_ai(provider, consent_version, *, consent_origin="pc")` grava a coluna; `AiRuntime.turn_on` repassa. `turn_off_ai` não a apaga.

**Eventos** (`routes/ai.py`, logger como em `runtime.py`; `origin` entra em `SAFE_FIELDS`):

| Evento | Quando | Campos |
| --- | --- | --- |
| `ai_enabled` | `PUT` com sucesso | `provider`, `origin` |
| `ai_disabled` | `DELETE` que desligou algo | `provider` (o que estava ligado), `origin` |
| `ai_check_finished` | `check` respondido | `provider`, `status`, `origin` |

Nunca token, cookie, IP, `Host` ou `Origin` no log.

**Partida** (`start-local.ps1`, linha do `uvicorn`): acrescentar `--forwarded-allow-ips '127.0.0.1,::1'` e manter `--no-access-log --timeout-graceful-shutdown 5`.

### 8.4 Contratos da D12 (fatia `L1`)

**Passo zero, antes de escrever rota ou tela (porta de isolamento):** com o Codex CLI `0.180.0` oficial (baixado em pasta nova, hash conferido com o do release) e um `CODEX_HOME` **temporário e vazio**, pôr no `config.toml` dele um servidor MCP e um hook que só criam um arquivo-marca. Rodar `app-server` com os argumentos abaixo, mandar `initialize`, `initialized`, `account/login/start` e `account/login/cancel`. **Esperado: nenhuma marca.** Se aparecer marca e não houver opção que desligue, **parar**: o botão não é entregue, e o Dev devolve ao Maestro (ADR-0019). Registrar no PR o comando e o resultado, sem código de login nem conta. O passo usa rede (`auth.openai.com`), sem conta.

**Resultado (`L1`, Codex `0.180.0`, `CODEX_HOME` temporário, sem conta):** passou; só com os quatro métodos, nenhuma marca. Com `thread/start` (que a `L1` não envia), o MCP do `config.toml` rodou **mesmo com `-c mcp_servers={}`**. O pós-login não foi testado (exige conta real).

**Quem tem botão** (`contracts.py`): `LOGIN_PROVIDERS: Final = ("chatgpt",)`. `providers[].can_login` = `provider in LOGIN_PROVIDERS`, em `GET`, `check` e `test`. A tela decide por `can_login`, não pelo id.

**Sessão** (`process.py`): `open_isolated_session(argv, *, cwd, env, stdout_limit=STDOUT_LIMIT, stderr_limit=STDERR_LIMIT) -> IsolatedSession`, reusando `_Job` e `_start_suspended`. Métodos: `send_line(bytes)` (pipe fechado → `IsolatedProcessError("failed")`), `read_line(timeout) -> bytes | None` (`None` no prazo, `b""` no fim) e `close()` (idempotente; encerra o Job e espera esvaziar). `stdout` por thread e fila, com o limite somado; `stderr` drenado e descartado. `run_isolated` não muda de comportamento.

**Conector** (`connector.py`): `open_app_server(root) -> IsolatedSession` = `_base_command()` + `("app-server", "-c", "features.hooks=false", "-c", "features.apps=false", "-c", "mcp_servers={}")`, `env=child_env("chatgpt", environ)`, `cwd=root / WORKDIR_NAME`. `-c mcp_servers={}` **não** desliga o MCP quando há thread: o isolamento vem da lista fechada de quatro métodos abaixo, não dessa opção.

**Protocolo** (JSON por linha, sem o campo `jsonrpc`; nomes conferidos no código do `openai/codex`, tag `rust-v0.180.0`, `codex-rs/app-server-protocol`):

```json
{"method":"initialize","id":0,"params":{"clientInfo":{"name":"cras_atas","title":"Cras Atas","version":"<versão do app>"}}}
{"method":"initialized"}
{"method":"account/login/start","id":1,"params":{"type":"chatgptDeviceCode"}}
{"method":"account/login/cancel","id":2,"params":{"loginId":"<loginId do codex>"}}
```

Lê: resposta `id 1` com `result.{type, loginId, verificationUrl, userCode}` ou `error.message`; notificação `account/login/completed` com `params.{loginId, success, error}` do mesmo `loginId`. Qualquer outra linha, inclusive pedido do servidor, é ignorada sem resposta. **Só esses quatro métodos saem.** Essa lista é o controle de isolamento: o app nunca abre thread (`thread/start`). Nunca `logout`, `apiKey`, `chatgpt` ou `chatgptAuthTokens`; nunca ler `auth.json` nem o cofre.

**`codex_login.py`:** classe `CodexLogin` com um login por vez, em thread daemon.

| Regra | Valor |
| --- | --- |
| Estados | `idle`, `pending`, `succeeded`, `failed`, `expired`, `canceled` |
| Reserva | Atômica, antes de abrir processo; o segundo pedido leva `ai_login_in_progress`. Enquanto o código não chega, `GET` mostra `pending` sem link |
| Link aceito | Igual a `https://auth.openai.com/codex/device`, sem tolerância. Outro: `failed`/`unavailable`, nada exibido |
| Código aceito | `[A-Za-z0-9-]{1,32}`; outro: `failed`/`unavailable` |
| Prazos | 30 s para a resposta `id 1` (`failed`/`unavailable`); 900 s no total (`expired`), com relógio injetável |
| Fim | Sempre `close()` da sessão **antes** de publicar o estado final: `pending` só acaba com o processo encerrado. No cancelamento e no prazo, manda `cancel` e espera até 2 s |
| Erro | `error` da resposta ou do `completed`: `classify_message(...) == NETWORK` → `network`; senão `login_unavailable`. O texto é descartado |
| `login_id` devolvido | Próprio (`uuid4().hex`); o do Codex fica interno |
| Memória | Link e código nunca vão a log, banco, disco, exceção ou `repr`; são apagados ao sair de `pending` |

**Runtime** (`runtime.py`):

- `start_login(origin, profiles)` (a rota já recusou `ai_managed_by_env`, como no `PUT`): (1) `is_usable`, senão `AiNotAvailableError`; (2) estado salvo `connected` ou `auth_method_mismatch` → já conectado; (3) login pendente → em andamento; (4) pega a vaga sem esperar (`AiBusyError`), roda `connector.check()` e **solta a vaga**: `auth_method_mismatch`, ou `connected` sem `session_expired` salvo → grava e responde já conectado; `connected` com `session_expired`, `not_logged_in` ou `session_expired` → segue; outro código → `{state:"failed", error_code}` (`cli_missing`, `cli_unsupported`, `network`, senão `unavailable`). Vale a leitura mais nova da conta: se outra (**Verificar**, **Testar**, geração) começou depois desta e já foi salva, esta é descartada; com `connected` ou `auth_method_mismatch` salvo responde já conectado, senão repete a verificação, até 3 por pedido, e depois `AiBusyError`; (5) sob a **trava de escolha** (a que serializa ligar, desligar e esquecer; no código, `_choice`): se o ChatGPT está ligado, `turn_off_ai(forget_consent=True)`, encerra as chamadas dele e emite `ai_disabled`, **tudo antes de soltar a trava**. Se a gravação falhar, o erro sobe, a reserva é solta e nenhum `app-server` é aberto; (6) começa o `CodexLogin`. A vaga **não** fica presa durante os 15 minutos.
- Ao terminar com `succeeded`: grava `connected` (sem a regra de preservação). **O fim do login não mexe na escolha**: não chama `turn_off_ai` nem `disable_ai` e não encerra chamadas, porque ninguém ligou o provedor enquanto ele estava pendente.
- **Ligar com login pendente:** `turn_on(provider, ...)` confere, **dentro da trava de escolha**, se o login daquele provedor está `pending` (vale desde a reserva, antes do código). Se estiver, levanta `AiLoginInProgressError` sem gravar nada: `epoch` igual e sem `ai_enabled`. O outro provedor liga normalmente. Assim, enquanto a conta pode mudar, ela não fica ligada nem ganha aceite no banco, e reiniciar não traz nada de volta; o mesmo quando o login termina em `canceled`, `expired` ou `failed`.
- **No [PR #250](https://github.com/afcc2000/cras-atas/pull/250) @ `c5b683b`, saem:** a limpeza dentro do `finished`; `distrust_ai_choice` e `ai_choice_distrusted` (`db.py`); e os testes `test_chatgpt_turned_on_during_login_is_turned_off_again`, `test_put_while_login_finishes_does_not_survive_it` e `test_cleanup_write_failure_is_not_success_and_stays_off`, substituídos pelos da CA-ATA-32 (§8.7).
- `check`: no `chatgpt`, `connected` com `session_expired` salvo continua `session_expired`. `generate` e `test` com sucesso seguem gravando `connected`.
- `shutdown()` cancela o login e fecha a sessão antes de retornar (dentro dos 5 s de hoje). `DELETE /ai/active` não cancela o login.

**Banco:** `turn_off_ai(forget_consent=False)`. Com `True`: `active_provider`, `consent_version`, `consent_at`, `training_checked_at`, `consent_origin` = `NULL`, `epoch` + 1. Sem coluna nova.

**Rotas** (`routes/ai.py`; só `chatgpt`, caminho literal, sem `{provider}`):

| Rota | Acesso | Resposta `200` |
| --- | --- | --- |
| `POST /api/v1/ai/chatgpt/login` | regra de escrita da §8.3 | `AILoginOut` (`pending` ou `failed`) |
| `GET /api/v1/ai/chatgpt/login` | PC ou pareado | `AILoginOut`; `verification_url` e `user_code` só em `pending` e só se `can_manage` |
| `DELETE /api/v1/ai/chatgpt/login` | PC ou pareado | `AILoginOut` sem link e código; repetível |

`AILoginOut{state, login_id, verification_url, user_code, expires_at, error_code}`, todas as chaves presentes, `null` quando não se aplicam. O `main.py` já põe `Cache-Control: no-store` nas respostas de `/api/`; um teste confere nas três rotas.

**Ordem das respostas do `POST`:** `401` · `403 ai_pc_only` · `429 rate_limited` · `409 ai_managed_by_env` · `409 ai_not_available` · `409 ai_already_connected` · `409 ai_login_in_progress` · `409 ai_busy`.

**`PUT /api/v1/ai/active`** ganha `409 ai_login_in_progress` ("Já há um login em andamento."), o último da ordem: `401` · `403 ai_pc_only` · `429 rate_limited` · `400` · `409 ai_managed_by_env` · `409 ai_not_available` · `409 ai_consent_required` · `409 ai_login_in_progress`. A rota só traduz o erro do `turn_on`; não confere o estado do login fora da trava. `DELETE /api/v1/ai/active` não muda.

**Erros novos** (`schemas.py`, em `ErrorCode` e `AI_HTTP_ERRORS`): `ai_already_connected` (409, "Já há uma conta conectada. Para trocar, saia no PC.") e `ai_login_in_progress` (409, "Já há um login em andamento.").

**Eventos:** `ai_login_started` (`provider`, `origin`) e `ai_login_finished` (`provider`, `status` = estado, `error_code`, `duration_ms`, `origin`). Sem link, código ou `login_id`.

**Dublê** (`fake_ai_cli.py`): tipo novo `app_server` quando os argumentos começam por `app-server`; lê linha a linha, grava cada método recebido no `record` e responde pelo cenário (`app_server: {url, code, completed, delay, error}`). `login` e `logout` como argumento continuam proibidos (saída 97).

### 8.5 Tela e documentos (fatias `R2` e `L2`)

**`R2`, tela** (`ai-settings.js`, `ai-text.js`, `sw.js`):

- `normalizeSettings` lê `manageBlockedReason` (só os cinco valores; outro vira `null`), `consentAt` e `consentOrigin`.
- Sem `canManage`, o cartão mostra `AI_SETTINGS_TEXT.manageBlocked[reason]`, com `pcOnly` de reserva:

| `reason` | Texto |
| --- | --- |
| `remote_disabled` | Para ligar pelo celular, ative uma vez no PC (veja o guia) e reinicie o app. |
| `pairing_required` | Configure o pareamento no PC para ligar pelo celular. |
| `public_access` | Pela internet pública, só dá para desligar. |
| `https_required` | Para ligar pelo celular, abra o app pelo endereço https do PC. |
| `cross_origin` | Para ligar, abra o app direto pelo endereço do PC. |

- **Desligar** continua fora do `if (data.canManage)`.
- No diálogo, quando `location.hostname` não é `127.0.0.1`, `localhost` nem `[::1]`, mostrar acima do aviso, **fora** dos marcadores `aviso:`: `No celular: onde o aviso diz "este PC", é o computador onde o app roda.` O hash do aviso não muda.
- Com provedor ligado e `consentOrigin === "paired"`, em qualquer aparelho: `Ligada pelo celular em dd/mm às hh:mm` (hora local, de `consentAt`).
- `AI_HTTP_ERROR_TEXT.rate_limited`: "Muitas ações seguidas. Espere um minuto e tente de novo."
- Alvos de 44 px; foco inicial em "Agora não", como hoje.

**`R2`, documentos:** `ATA-COM-IA.md` troca "Ligar (só no PC)" por ligar no PC ou no celular pareado (como ativar, as seis condições em palavras simples, os motivos, o que continua exigindo o PC, celular perdido: desligar, tirar do Tailscale, trocar `CRAS_ACCESS_TOKEN`, flag `false`) e traz o roteiro da CA-ATA-27. `ACESSO-MOBILE.md`: HTTPS obrigatório, Funnel recusado. `PRIVACY.md`: o aceite pode ser dado no celular pareado e a origem (`pc`/`paired`) fica salva. `README.md`: a chave nova, em uma frase.

**`L2`, tela** (`api.js`, `ai-settings.js`, `ai-text.js`, `sw.js`):

- `startAiLogin()` (com `PC_ONLY_HEADERS`), `getAiLogin()`, `cancelAiLogin()`.
- Cartão com `can_login`, `canManage`, provedor usável, sem `.env`, e estado `not_logged_in` ou `session_expired`: botão **Entrar no ChatGPT**. Nesses estados o texto é "Falta entrar na conta." ou "A sessão expirou. Entre de novo.", sem "no PC" (`AI_STATUS_TEXT` não muda).
- `pending`: link (`externalLink`, só o endereço oficial; a tela também compara o texto exato), código em destaque, "Digite este código só se você acabou de tocar em Entrar. Não envie a ninguém.", prazo e botão **Cancelar**. Sem **Ligar** nesse cartão enquanto `pending`.
- Consulta `GET` a cada 3 s só com a aba Ajustes aberta e `pending`; para em `leave()`, `reset()` e fora de `pending`. Ao abrir a aba, um `GET` recupera o login em andamento.
- `succeeded`: relê o estado e avisa "Conta conectada. Falta ligar." `failed`, `expired`, `canceled`: texto próprio; `login_unavailable`: "Não deu para abrir o login. Confira se o login por código está ativado na segurança do ChatGPT."
- Link e código nunca vão a `localStorage`, `sessionStorage`, URL, cache do service worker nem console.
- Cartão do Claude (`can_login` falso) em `not_logged_in` ou `session_expired`: "Entrar no Claude é feito no Claude Code, no PC. De longe, use o acesso remoto ao PC (veja o guia)." Com a opção da D13 ligada, o `can_login` do Claude passa a `true` (§9).
- `AI_HTTP_ERROR_TEXT` ganha `ai_already_connected` e `ai_login_in_progress`.

**`L2`, documentos:** `ATA-COM-IA.md` descreve o login por código do ChatGPT (ativar na segurança da conta), o roteiro do Claude por acesso remoto **marcado como não testado** (Área de Trabalho Remota só pela rede Tailscale; `claude auth login`; **Verificar**; quem tiver o aparelho e a senha do Windows controla o PC) e o roteiro da CA-ATA-34; troca a frase "O app não faz login". `PRIVACY.md`: o app inicia o login do ChatGPT, não vê nem guarda token. `README.md`: uma frase.

### 8.6 Ordem do trabalho e fatias

```mermaid
flowchart LR
  R1["R1 servidor do controle pelo celular"] --> R2["R2 tela e guia do controle"]
  R1 --> L1["L1 servidor do login ChatGPT"]
  R2 --> L2["L2 tela e guia do login"]
  L1 --> L2
```

| Fatia | Leva | Depende de | RFs / CAs | Risco | Perfil | Dono sugerido |
| --- | --- | --- | --- | --- | --- | --- |
| `R1` servidor D11 | 1 | — | RF-11, RF-14; CA-ATA-20 a 25, 26 (log) | alto | sênior | Dev-1 |
| `R2` tela e guia D11 | 2 | R1 | RF-11; CA-ATA-26 (tela), 27 | médio | padrão | Dev-2 |
| `L1` servidor D12 | 2 | R1 | RF-14, RF-15, RF-16; CA-ATA-28 a 33 | alto | sênior | Dev-1 |
| `L2` tela e guia D12 | 3 | R2, L1 | RF-15, RF-16; CA-ATA-28, 33, 34 | médio | padrão | Dev-2 |

- Branches `feat/ata-ia-r1`, `-r2`, `-l1`, `-l2`. `R2` e `L1` não têm arquivo em comum e rodam em paralelo.
- A flag só é ligada no PC do dono depois da `R2` mergeada. Com a flag `false` (padrão), a `R1` sozinha não muda o que o app permite.
- Gates de cada PR: QA, Revisor e CI verde no último commit.

**Testes existentes que mudam, só nisto** (testes novos à vontade):

| Fatia | Arquivo | Mudança |
| --- | --- | --- |
| R1 | `test_ai_routes.py` | `STATE_KEYS` ganha `manage_blocked_reason`, `consent_at`, `consent_origin` |
| R1 | `test_ai_minutes_e2e.py` | O mesmo conjunto de chaves |
| R1 | `test_ai_contracts.py` | Expectativas de `AISettings` e de colunas ganham `consent_origin` |
| R2 | `test_frontend_shell_cache.py` | v28 → v29 |
| R2 | `test_frontend_ai_settings.py` | Literal da linha `pcOnly` passa a ser o do texto por motivo; a ordem `canManage` < motivo < `off` continua |
| L1 | `test_ai_routes.py`, `test_ai_minutes_e2e.py` | `PROVIDER_KEYS` ganha `can_login` |
| L1 | `test_ai_contracts.py` | `HTTP_ERRORS` ganha os dois códigos |
| L1 | `test_ai_connector.py::test_login_and_logout_are_never_run` | Continua: nenhum `login` ou `logout` como argumento. Comentário passa a citar o login por `app-server` |
| L2 | `test_frontend_shell_cache.py` | v29 → v30 |
| L2 | `test_frontend_ai_settings.py` | `HTTP_ERROR_CODES` ganha os dois códigos |

Se outro teste existente quebrar, o Dev para e devolve ao Maestro.

### 8.7 Testes que provam

Comandos, em todas as fatias (esperado: saída `0`):

```powershell
uv run ruff check backend tests
uv run pytest tests/unit tests/integration -m "not ml_e2e" -v
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
```

Pedido "de celular" nos testes de rota: `TestClient(base_url="https://pc.invalid", client=("203.0.113.10", 50000))`, com `Origin` igual, `Sec-Fetch-Site: same-origin`, `X-Cras-Local: 1` e a sessão. O `verify-hygiene.ps1` recusa endereço privado e nome de tailnet no repositório: nos testes, usar `.invalid` e a faixa de documentação `203.0.113.0/24`. Iscas (token, cookie, código, link) são montadas em tempo de execução, com domínio `.invalid`. Nenhum teste usa rede, conta ou CLI real.

| CA / RF | Fatia | Teste | Resultado esperado |
| --- | --- | --- | --- |
| CA-ATA-20 · RF-11 | R1 | `test_auth_and_config.py::test_ai_remote_control_fails_closed`; `test_ai_routes.py::test_remote_control_is_closed_by_default`; `test_ai_contracts.py::test_consent_origin_is_added_and_keeps_choice` | Ausente, `false` e inválido: `403 ai_pc_only` nas três ações, `remote_disabled`, 0 chamadas; banco antigo ganha a coluna e mantém a escolha |
| CA-ATA-21 · RF-11, RF-14 | R1 | `test_ai_routes.py::test_paired_https_phone_manages_like_pc`; `test_ai_remote_control_e2e.py::test_phone_through_real_uvicorn` (`uvicorn.Config(..., forwarded_allow_ips="127.0.0.1,::1")`, com `X-Forwarded-Proto: https` e `X-Forwarded-For`); `test_ai_runtime.py::test_start_script_trusts_only_local_proxy` | Os dois provedores: `200`, `consent_origin: "paired"`, `DELETE` desliga; o script tem o valor entre aspas |
| CA-ATA-22 | R1 | `test_ai_routes.py::test_remote_control_refuses_each_missing_condition` (parametrizado); `::test_forged_forwarded_proto_from_lan_is_ignored` (app dentro do `ProxyHeadersMiddleware(trusted_hosts="127.0.0.1,::1")`) | `401` sem sessão; nas demais, `403`, 0 chamadas, banco intacto; motivo conforme a §8.3 |
| CA-ATA-23 · RF-14 | R1 | `test_ai_routes.py::test_remote_consent_is_per_provider` | `409 ai_consent_required`, nada gravado |
| CA-ATA-24 | R1 | `test_ai_routes.py::test_remote_actions_are_rate_limited` (relógio falso) | 11ª em 60 s: `429` com `Retry-After`, sem chamada; `DELETE` passa; PC não conta; libera depois da janela |
| CA-ATA-25 · RF-04 | R1 | `test_ai_routes.py::test_remote_turn_off_token_change_and_flag_off` | Chamada encerrada; cookie antigo `401` depois do token novo; com a flag `false`, o celular vê, desliga e gera; nada apagado |
| CA-ATA-26 (log) | R1 | `test_ai_routes.py::test_remote_events_log_origin_without_secrets` | Três eventos com `origin`; nenhuma isca |
| CA-ATA-26 (tela) | R2 | `test_frontend_ai_settings.py::test_blocked_reason_has_text`, `::test_phone_dialog_line_is_outside_notice`, `::test_paired_consent_is_shown`; passada no navegador (abaixo) | Cinco textos; hash do aviso igual; linha "Ligada pelo celular em" |
| RF-11 (documentos) | R2 | `test_ai_docs.py::test_docs_describe_phone_control` | Os documentos citam a flag, HTTPS, celular perdido e o que exige o PC |
| CA-ATA-28 · RF-15 | L1 | `test_ai_login.py::test_pc_and_phone_get_official_link_and_code`; `::test_success_marks_connected_and_stays_off` | `pending` com link e código; `succeeded`; **Verificar** `connected`; IA desligada |
| CA-ATA-29 | L1 | `test_ai_login.py::test_login_refusals_start_no_process`; `::test_check_keeps_session_expired` | Cada recusa na ordem da §8.4; 0 `app_server` no `record`; `POST` conta no limite |
| CA-ATA-30 | L1 | `test_ai_login.py::test_no_secret_leaks_and_only_four_methods` | Iscas fora de log, banco, arquivos do `data_dir`, exportação e respostas a quem não controla; `auth.json` falso não é aberto; só os quatro métodos |
| CA-ATA-31 | L1 | `test_ai_login.py::test_unofficial_link_is_refused`, `::test_login_expires_after_15_minutes`, `::test_cancel_and_shutdown_leave_no_process`; `test_ai_process.py::test_isolated_session_kills_tree_on_close` | `failed`; `expired`; 0 processos (`ProcessWatch`, como em `test_ai_process.py`); `status` da conta igual antes e depois |
| CA-ATA-32 · RF-14 | L1 | `test_ai_login.py::test_starting_login_turns_chatgpt_off_and_forgets_consent`, `::test_put_is_refused_while_login_is_pending`, `::test_no_consent_survives_restart_after_login`, `::test_login_does_not_start_if_consent_cannot_be_erased`, `::test_login_end_does_not_touch_the_choice` | Começo: `epoch` + 1, aceite apagado, geração seguinte local, Claude ligado intacto, trava tomada no `ai_disabled`. `PUT` do ChatGPT pendente (só com a reserva e com o código na tela): `409 ai_login_in_progress`, banco igual; `PUT` do Claude `200`; depois de `canceled` e de `succeeded`, o do ChatGPT volta a `200`. Com `disable_ai` quebrado depois do começo, banco reaberto ao fim: sem provedor e sem aceite. Quebrado no começo: `start_login` levanta, 0 `app_server` no `record`. No fim do login: nenhum `disable_ai` nem `ai_disabled`; `PUT` e `test` feitos depois não são encerrados |
| CA-ATA-33 · RF-16 | L1, L2 | `test_ai_login.py::test_claude_has_no_login`; `test_frontend_ai_settings.py::test_login_button_follows_can_login`, `::test_claude_card_explains_pc_login` | `POST /ai/claude/login` é `404` ou `405`; `can_login` falso; o dublê nunca recebe `auth login` |
| CA-ATA-28 (tela) · RF-15 | L2 | `test_frontend_ai_settings.py::test_login_code_is_never_stored`, `::test_login_polling_stops_outside_settings`; `test_ai_docs.py::test_docs_describe_chatgpt_login` | Sem armazenamento; consulta para ao sair; documentos atualizados |

**Passada no navegador (QA, R2 e L2), com IA dublê**, em `360x800`, `430x932` e `1280x800`: (a) PC direto em `127.0.0.1`; (b) recusa: cabeçalho extra `X-Forwarded-For: 203.0.113.10` (vê o motivo `https_required` e **Desligar**); (c) visão de quem controla: também `X-Forwarded-Proto: https`, com a flag e o token (o `GET` libera os botões; as ações por essa via são recusadas por origem, o que é esperado). Na L2, o fluxo completo do login é feito pela via (a). Alvos de 44 px, sem rolagem horizontal, foco visível.

### 8.8 Conferência manual de `@afcc2000` (não bloqueia o merge na sandbox; bloqueia `main`)

- **CA-ATA-27** (depois da `R2`): no PC, `CRAS_AI_REMOTE_CONTROL=true`, `CRAS_ACCESS_TOKEN` e `scripts/start-local.ps1 -ExposeTailscale`. No celular real, pelo endereço `https`: **Verificar**, **Ligar**, **Testar**, gerar ata de reunião fictícia, **Desligar**. Pelo endereço `http` da rede local: aparece o motivo. Registrar na #105, sem endereço ou token.
- **CA-ATA-34** (depois da `L2`): ativar o login por código na segurança do ChatGPT; pelo celular, **Entrar no ChatGPT**, digitar o código, **Verificar**, **Ligar**, **Testar**, gerar ata fictícia. No Claude, seguir o roteiro de acesso remoto e **Verificar**. Antes do primeiro login, conferir `codex login status` e que o passo zero da §8.4 foi registrado. Registrar sem conta, código, endereço ou token.

Sem as duas, o que depende de Tailscale, Uvicorn atrás do proxy e conta real fica **não provado**. Se o `PUT` pelo celular der `cross_origin`, conferir se o proxy trocou o `Host`; corrigir por plano novo, nunca relaxando a comparação sozinho.

### 8.9 Riscos e alternativas

| Risco | Mitigação |
| --- | --- |
| **Passo mais arriscado:** `app-server` carregar MCP ou hook do `config.toml` do dono | Lista fechada de quatro métodos, sem nunca abrir thread (`-c mcp_servers={}` sozinho não isola); passo zero da `L1`, antes de qualquer rota |
| Uma mudança futura abrir thread no `app-server` e o MCP do dono rodar | `test_app_server_only_gets_the_four_methods` e revisão sênior; método novo volta ao G3 |
| A função de acesso abrir brecha (o controle deixa de ser "só o PC") | Padrão fechado, uma única função, um teste por condição, revisão sênior; flag `false` desfaz |
| Proxy local que não mande `X-Forwarded-*` pareceria o PC | Já vale hoje; só o Tailscale Serve é suportado. Não muda nesta emenda |
| Celular perdido gasta a cota até o dono agir | Flag, token, Tailscale (guia). Sessão por aparelho fica como issue própria antes de liberar ao público |
| Sessão do `app-server` deixar processo órfão | Job Object com `KILL_ON_JOB_CLOSE`, `close()` em todos os caminhos, CA-ATA-31 |
| Outra versão do Codex mudar o protocolo | Versão exata conferida antes de abrir; outra: `cli_unsupported` |
| Trocar de conta pelo celular | Não há botão com conta conectada; login desliga a IA e apaga o aceite; com o login pendente, o provedor não pode ser ligado |
| Login esquecido pendente segura o **Ligar** do provedor por até 15 min | Cancelar (`DELETE` do login, em qualquer aparelho pareado) ou reiniciar o app; a ata segue pelo motor local ou pelo outro provedor, se ligado |

| Alternativa não escolhida | Por quê |
| --- | --- |
| Uma fatia só por decisão (D11 e D12) | Diff grande demais para revisar autenticação; e não paralelizaria |
| Limite em `auth.PairingRateLimiter` | Outra regra e `auth.py` fica intocado |
| Decidir HTTPS por `X-Forwarded-Proto` | Qualquer cliente forja |
| `codex login --device-auth` | No 0.180.0 apaga o login atual antes de pedir o código |
| Ocupar a vaga da IA durante o login | Pararia as atas do Claude por até 15 minutos |
| Aceitar o `PUT` com login pendente e limpar no fim (como no #250) | Se a gravação falha, o aceite volta depois de reiniciar; a limpeza atrasada encerra um teste novo |
| Gravar no banco uma marca de login pendente | Coluna e estado novos, também a limpar; a recusa resolve sem gravar |

### 8.10 Porta aberta para o login do Claude

A emenda chegou (D13): ver a §9. Em vez de `LOGIN_PROVIDERS` ganhar `claude`, o botão do Claude depende da opção `CRAS_AI_CLAUDE_LOGIN` (§9.3). Sem a opção, valem CA-ATA-33 e o roteiro por acesso remoto.

### 8.11 Rollback

- **Mais rápido:** `CRAS_AI_REMOTE_CONTROL=false` no `.env` e reiniciar (desfaz o controle pelo celular; o login no PC continua).
- **Código, em um comando** (ordem inversa; incluir só as mergeadas): `git revert -m 1 --no-edit <L2> <L1> <R2> <R1>`, em `sandbox/visual-liquid-glass`. Só o login: `git revert -m 1 --no-edit <L2> <L1>`.
- **Antes de reverter X1 a X3 ou mais:** reverter estas primeiro.
- **Banco:** a coluna `consent_origin` fica e o código anterior a ignora. Sem `DROP`.
- **Conta:** o revert não sai da conta do ChatGPT no PC; isso é `codex logout`, ato do dono.
- **Cache:** depois do revert, subir `CACHE_NAME` para um número nunca usado, à mão.

## 9. Emenda de 29/12/2026: login do Claude pelo app (D13)

Esta seção se implementa junto com a §8.3 (regra de acesso) e a §8.4 (contratos do login, reaproveitados). **Onde ela divergir das §1 a §8, vale a §9.**

### 9.0 Situação e base

- **Fonte:** spec §D13, RF-16, RF-17, `Docs/adr/0020`, CA-ATA-33 e CA-ATA-35 a CA-ATA-40.
- **Base:** a emenda G2 está integrada em `sandbox/visual-liquid-glass` (merge `135d9264eb965549839d08715d6283195e90adc1` do [PR #248](https://github.com/afcc2000/cras-atas/pull/248)), **não em `main`**. Os branches `feat/ata-ia-c1` e `feat/ata-ia-c2` saem dessa sandbox e voltam para ela, com merge commit. `main` e G5 só com `@afcc2000`.
- **Só começa** com a `L1` ([PR #250](https://github.com/afcc2000/cras-atas/pull/250)) e a `L2` mergeadas na sandbox: `C1` e `C2` alteram os mesmos arquivos. A `R1` não muda.
- **Aceite do dono:** informado de que a leitura atual das regras da Anthropic não permite outro app abrir esse login e de que a conta pode ser bloqueada, `@afcc2000` respondeu "Aceito o risco. É para colocar". **Isso não é permissão da Anthropic.** A ADR-0020 registra o conflito; antes de `main`, a opção é decidida de novo.
- **Medido no Claude Code `2.1.332`** (29/12, sem conta, perfil temporário; é o que o dublê imita):
  - Com entrada e saída por pipe, `claude auth login --claudeai` escreve no `stdout` `Opening browser to sign in…`, `If the browser didn't open, visit:`, o link sozinho numa linha e depois `Paste code here if prompted > ` **sem quebra de linha**. O `stderr` fica vazio e o processo espera.
  - Sem opção, o link é curto e opaco (`https://claude.ai/oauth/authorize?z-…`): não dá para conferir para onde o código volta.
  - Com `CLAUDE_CODE_FULL_SIGN_IN_LINK=1`, o link é `https://claude.com/cai/oauth/authorize?code=true&client_id=…&response_type=code&redirect_uri=https%3A%2F%2Fplatform.claude.com%2Foauth%2Fcode%2Fcallback&…&code_challenge_method=S256&state=…` (menos de 1.000 caracteres).
  - `BROWSER=%SystemRoot%\System32\where.exe` não abre nada e o CLI segue.
  - A medição usou o mesmo ambiente permitido e as mesmas variáveis fixas do `child_env("claude")`, mais as duas acima e um `CLAUDE_CONFIG_DIR` temporário (que o app não define).
  - **Não testado:** troca do código por token e estado depois do sucesso (CA-ATA-40).

### 9.1 Spec × código da base (continua a tabela)

Base lida: `feat/ata-ia-l1` @ `6918eb907cac9927e9ebbaa6b860a96e9d558c25` e `feat/ata-ia-r2` @ `2ace77cf7c376a68aef2b6a6f7becc721ec8f336`, ambas em PR draft. Se o código mergeado divergir do descrito aqui, pare e devolva ao Maestro.

| # | A spec diz | O código | O plano faz |
| --- | --- | --- | --- |
| 37 | D13 aceita `claude.ai/oauth/authorize` e `claude.com/cai/oauth/authorize` | O link padrão do `2.1.332` é curto e não mostra o retorno | Roda com `CLAUDE_CODE_FULL_SIGN_IN_LINK=1` e exige o `redirect_uri` exato. Mais restrito que a spec |
| 38 | **Verificar** não apaga `session_expired` no Claude | `check` só preserva para `LOGIN_PROVIDERS` | A `C1` tira a condição de provedor. Vale também com a opção desligada: quem entrar pelo terminal continua vendo "sessão expirou" até um **Testar** ou uma ata dar certo |
| 39 | Versão exata `2.1.332` | `_connector` devolve `turned_off` com modelo no `.env` em perfil experimental, e perfil `ready` aceita outras versões | O login usa conector próprio: `EXPERIMENTAL_PROFILES["claude"]`, sem modelo |
| 40 | Sucesso é código `0` e `auth status` | `IsolatedSession` não expõe o código de saída | Método novo `wait` |
| 41 | Um login por vez no app inteiro | A reserva do `CodexLogin` vale só para ele | Trava no `runtime.py` |
| 42 | Formato inválido dá `422` | Corpo inválido no app é `400` | `422` só na rota do código |
| 43 | Lista de arquivos da D13 | O desenho também toca `codex_login.py`, `process.py`, `connector.py`, `settings.py`, `schemas.py`, `api.js` | Incluídos na §9.2 |

### 9.2 Arquivos que mudam

| Caminho | Tipo | Fatia |
| --- | --- | --- |
| `backend/cras_atas/config.py` | alterado | `C1` |
| `.env.example` | alterado | `C1` |
| `backend/cras_atas/services/ai/claude_login.py` | novo | `C1` |
| `backend/cras_atas/services/ai/codex_login.py` | alterado | `C1` |
| `backend/cras_atas/services/ai/process.py` | alterado | `C1` |
| `backend/cras_atas/services/ai/connector.py` | alterado | `C1` |
| `backend/cras_atas/services/ai/contracts.py` | alterado (comentário) | `C1` |
| `backend/cras_atas/services/ai/settings.py` | alterado | `C1` |
| `backend/cras_atas/services/ai/runtime.py` | alterado | `C1` |
| `backend/cras_atas/routes/ai.py` | alterado | `C1` |
| `backend/cras_atas/schemas.py` | alterado | `C1` |
| `tests/fixtures/fake_ai_cli.py` | alterado | `C1` |
| `tests/unit/test_ai_claude_login.py` | novo | `C1` |
| `tests/unit/test_ai_login.py` | alterado | `C1` |
| `tests/unit/test_ai_contracts.py` | alterado | `C1` |
| `tests/unit/test_ai_connector.py` | alterado | `C1` |
| `tests/unit/test_ai_process.py` | alterado | `C1` |
| `tests/unit/test_auth_and_config.py` | alterado | `C1` |
| `frontend/js/api.js` | alterado | `C2` |
| `frontend/js/ai-settings.js` | alterado | `C2` |
| `frontend/js/ai-text.js` | alterado | `C2` |
| `frontend/sw.js` | alterado | `C2` |
| `frontend/css/app.css` | alterado, só se preciso | `C2` |
| `Docs/ATA-COM-IA.md` | alterado | `C2` |
| `Docs/PRIVACY.md` | alterado | `C2` |
| `README.md` | alterado | `C2` |
| `tests/unit/test_frontend_ai_settings.py` | alterado | `C2` |
| `tests/unit/test_frontend_shell_cache.py` | alterado | `C2` |
| `tests/unit/test_ai_docs.py` | alterado | `C2` |

**Não mudam:** `main.py`, `auth.py`, `security_headers.py`, `db.py` (sem coluna nova), `logging_utils.py`, worker, `routes/meetings.py`, `ata.md`, `PROVIDER_PROFILES`, `pyproject.toml`, `uv.lock`.

### 9.3 Contratos do servidor (fatia `C1`)

**Configuração** (`config.py`): `ai_claude_login: bool = False` (`CRAS_AI_CLAUDE_LOGIN`). O `field_validator` de `ai_remote_control` passa a valer para os dois campos: só `true`, `1`, `yes` e `on` ligam; o resto fica desligado, sem derrubar a partida. Lido na partida; nenhuma rota o altera. No `.env.example`:

```
# RISCO: a Anthropic nao permite que outro app abra o login do Claude. Ligar isto pode
# bloquear a sua conta e fazer voce perder a assinatura. So "true", "1", "yes" ou "on" ligam.
CRAS_AI_CLAUDE_LOGIN=false
```

**Quem tem botão** (`settings.py`), usado em `build_state` e em `runtime._record` (`GET`, `check`, `test`):

```python
def can_login(settings: Settings, provider: str) -> bool:
    return provider in LOGIN_PROVIDERS or (provider == "claude" and settings.ai_claude_login)
```

`LOGIN_PROVIDERS` continua `("chatgpt",)`; o comentário passa a dizer "login sempre disponível".

**Sessão** (`process.py`): `IsolatedSession.wait(timeout: float) -> int | None` chama `self._proc.wait(timeout)` e devolve `None` em `subprocess.TimeoutExpired`.

**Conector** (`connector.py`): `AUTH_LOGIN_ARGS = ("auth", "login", "--claudeai")` e `CliConnector.open_auth_login(root: Path) -> IsolatedSession`:

- só no `claude`; outro provedor: `ConnectorError(UNAVAILABLE)`;
- `argv` = `_base_command()` + `AUTH_LOGIN_ARGS`; `cwd` = `root / WORKDIR_NAME`; usa `open_isolated_session` com os limites padrão, como o `open_app_server`;
- `env` = `child_env("claude", environ)` mais `BROWSER=<SystemRoot>\System32\where.exe` e `CLAUDE_CODE_FULL_SIGN_IN_LINK=1`. O `SystemRoot` é `env["SYSTEMROOT"]`, ou `env["WINDIR"]` (o `child_env` usa nomes em maiúsculas); sem eles, `ConnectorError(UNAVAILABLE)` sem abrir nada (senão o CLI abriria o navegador do PC). Nunca apontar `BROWSER` para `.cmd` ou `.bat`;
- **não** definir `CLAUDE_CONFIG_DIR`: o login precisa valer no mesmo perfil que gera as atas.

**`claude_login.py`** (novo):

```python
class ClaudeLogin(CodexLogin):  # reserve, holds, release, cancel, shutdown, snapshot e _run iguais
    def start(self, login_id, open_session, on_finish, *, confirm: Callable[[], bool]) -> LoginSnapshot
    def awaits_code(self, login_id: str) -> bool
    def submit(self, login_id: str, code: str) -> LoginSnapshot | None
    def _talk(self, session, attempt, started)  # no lugar do protocolo do Codex

def official_link(line: str) -> str | None
def valid_code(code: str) -> bool
```

`codex_login.py` muda só o tipo `LoginError`, que ganha `"code_rejected"`. O `__repr__` devolve `ClaudeLogin()`.

- `awaits_code`: estado `pending`, mesmo `login_id`, link já publicado e código ainda não enviado.
- `submit`: se `awaits_code`, marca como enviado, guarda os bytes para a thread do login e devolve o estado; senão `None`. Conferir e marcar sob o mesmo lock: de dois envios simultâneos, só um passa.

`start` guarda o `confirm` e chama o `start` herdado. `_talk` devolve `(estado, erro)`, como o do Codex.

| Regra do `_talk` | Valor |
| --- | --- |
| Laço (a cada 0,1 s) | cancelado → `canceled`; 900 s → `expired`; sem link em 30 s → `failed`/`unavailable`; 60 s depois de entregar o código sem o CLI terminar → `failed`/`unavailable`; código pendente → `session.send_line(bytes)` e descarta; `session.read_line(0.1)` |
| Linha | `decode("utf-8", "replace").strip()`; só linha com `https://` importa. A primeira precisa passar em `official_link`, senão `failed`/`unavailable`; as seguintes são ignoradas. Nenhum texto do CLI é guardado ou logado |
| Link aceito | Publica `verification_url` e `expires_at` (agora + 900 s), `user_code` nulo, e libera o `POST` (`attempt.ready.set()`) |
| Fim | Sem linha na fila: `session.wait(0)`. No fim da saída (`b""`): `session.wait(2)`; ainda `None` → `failed`/`unavailable`. Código `0` → `confirm()`: `True` → `succeeded`, `False` → `failed`/`unavailable`. Outro código: com código entregue → `failed`/`code_rejected`; sem ele → `failed`/`unavailable` |
| Encerramento | O `close()` da sessão mata a árvore (Job Object). Não há mensagem de cancelamento |

**`official_link`** devolve a linha só se **tudo** valer: até 2048 caracteres; `re.fullmatch(r"[!-~]+")`; sem `#`; `urlsplit` sem `ValueError`; `scheme == "https"`; `(netloc, path)` igual a `("claude.ai", "/oauth/authorize")` ou `("claude.com", "/cai/oauth/authorize")` (o `netloc` exato já recusa usuário e porta); `parse_qs(query).get("redirect_uri") == ["https://platform.claude.com/oauth/code/callback"]`.

**`valid_code`:** `re.fullmatch(r'[!-"$-~]{1,512}#[!-"$-~]{1,512}', code)`: ASCII visível, sem espaço nem quebra de linha, com um único `#`.

**Runtime** (`runtime.py`):

- `__init__`: `self.claude_login = ClaudeLogin()` e `self._login_gate = threading.Lock()`.
- `_reserve(target, other) -> str | None`: sob `_login_gate`, se `other.snapshot().state == "pending"` devolve `None`; senão `target.reserve()`. O `start_login` do ChatGPT passa a usar `_reserve(self.login, self.claude_login)`.
- `turn_on` (§8.4) olha o login do provedor pedido: `self.claude_login` no `claude`, `self.login` no `chatgpt`. Pendente: `AiLoginInProgressError`, nada gravado. O login de um provedor não impede ligar o outro.
- `start_claude_login(origin, profiles=None)` segue o `start_login`, nesta ordem: (1) opção desligada → `AiLoginDisabledError` (novo); (2) `is_usable("claude")`, senão `AiNotAvailableError`; (3) estado salvo `connected` ou `auth_method_mismatch` → `AiAlreadyConnectedError`; app parando → `AiCancelledError`; (4) `_reserve(self.claude_login, self.login)`, senão `AiLoginInProgressError`; (5) conferência na vaga com o **conector do login** (`EXPERIMENTAL_PROFILES["claude"]`, sem modelo; mesma injeção de teste do `_connector`), com as mesmas decisões do ChatGPT; (6) `_forget_choice("claude", origin)` e evento `ai_login_started`; (7) `claude_login.start(..., confirm=...)`. Sempre `release` no `finally`.
  - `open_session`: `call_workdir(connector._work_parent)` + `connector.open_auth_login(root)`, com `close()` no fim.
  - `confirm`: `connector.check() == AIStatus.CONNECTED`, sem ocupar a vaga.
  - `finished`: igual ao do ChatGPT, com `provider="claude"`, sem mexer na escolha (§8.4).
  - O corpo comum pode virar método privado. O comportamento do ChatGPT não muda.
- `check`: a preservação de `session_expired` perde o `ai_provider in LOGIN_PROVIDERS`.
- `shutdown()` também chama `claude_login.shutdown(SHUTDOWN_WAIT_SEC)`. `DELETE /ai/active` não cancela o login.

**Rotas** (`routes/ai.py`; caminho literal; atualizar a tabela no topo do módulo):

| Rota | Acesso | Resposta `200` |
| --- | --- | --- |
| `POST /api/v1/ai/claude/login` | `_require_manage` | `AILoginOut` (`pending` ou `failed`) |
| `POST /api/v1/ai/claude/login/code` | `_require_manage` | `AILoginOut` com o estado atual (quase sempre `pending`; a tela consulta) |
| `GET /api/v1/ai/claude/login` | PC ou pareado | Link só em `pending` e só se `can_manage` |
| `DELETE /api/v1/ai/claude/login` | PC ou pareado | Cancela; repetível |

- Ordem no `POST /claude/login`: `401` · `403 ai_pc_only` · `429 rate_limited` · `409 ai_login_disabled` · `409 ai_managed_by_env` · `409 ai_not_available` · `409 ai_already_connected` · `409 ai_login_in_progress` · `409 ai_busy`.
- Ordem no `POST /claude/login/code`: `401` · `403` · `429` · `409 ai_login_disabled` · `422` se o corpo não for JSON de até 4096 bytes com `login_id` e `code` em texto · `409 ai_login_not_pending` se não `awaits_code` · `422` se não `valid_code` (nada é escrito e a tentativa segue `pending`) · `submit` (`None` → `409`). O `422` usa `VALIDATION_ERROR` e `INVALID_BODY_MESSAGE` e **nunca repete o que veio**: ler o corpo à mão, como `_turn_on_body`, sem modelo no parâmetro da rota.
- Os dois `POST` contam no limite remoto de 10 em 60 s; o `DELETE`, não.
- O `PUT /api/v1/ai/active` do Claude com o login dele pendente responde `409 ai_login_in_progress`, como na §8.4.

**Erros novos** (`schemas.py`, em `ErrorCode` e `AI_HTTP_ERRORS`): `ai_login_disabled` (409, "O login do Claude pelo app está desligado neste PC.") e `ai_login_not_pending` (409, "Este login não está mais esperando um código.").

**O que nunca acontece:** o código, o link e o `login_id` não vão a log, banco, disco, argumento, variável de ambiente, exceção ou `repr`; o app não lê `.credentials.json` nem o cofre, não faz `logout` e não usa `setup-token`, `--console`, `--email`, `--sso`, chave de API ou OAuth próprio.

**Dublê** (`fake_ai_cli.py`): tipo novo `claude_login` **só** quando os argumentos são exatamente `auth login --claudeai`, tratado antes de ler a entrada inteira. Grava `argv` e ambiente; escreve `Opening browser to sign in…`, `If the browser didn't open, visit:`, o link do cenário e `Paste code here if prompted > ` sem quebra de linha; faz `flush`; lê uma linha e grava `{"kind": "code", "line": ...}`; termina pelo cenário `claude_login: {url, exit, then_status, delay, hang_after_code, pid_file}`. Com `exit: 0`, `then_status` substitui `status` no arquivo do cenário. `logout`, `setup-token` e qualquer outra forma de `login` seguem saindo `97`. Nos testes de login, a versão é `2.1.332 (Claude Code)`.

### 9.4 Tela e documentos (fatia `C2`)

**Tela** (parte do que a `L2` entrega):

- `api.js`: `startClaudeLogin()`, `sendClaudeLoginCode(loginId, code)`, `getClaudeLogin()`, `cancelClaudeLogin()`; os `POST` com `PC_ONLY_HEADERS`.
- Cartão do Claude com `can_login`, `canManage`, provedor usável, sem `.env` e estado `not_logged_in` ou `session_expired` (ligado ou não), nesta ordem: o texto de estado, que ali vira "Falta entrar na conta." ou "A sessão expirou. Entre de novo."; **o aviso fixo** "A Anthropic não permite que outro app abra este login. Sua conta pode ser bloqueada e você pode perder a assinatura."; o botão **Entrar no Claude**. Mudar o texto do aviso é decisão de `@afcc2000`.
- `can_login` falso: fica o texto da `L2` ("Entrar no Claude é feito no Claude Code...").
- `pending`: link **Abrir a página da Anthropic** (`externalLink`), só se a tela também aceitar o endereço (`new URL`: `https:`, sem usuário, senha, porta ou `#`, e `hostname` + `pathname` num dos dois pares); campo "Cole aqui o código que a página mostrar" (`autocomplete="off"`, `autocapitalize="off"`, `spellcheck="false"`, fonte de pelo menos 16 px); **Enviar** (com `trim`; vazio não envia); **Cancelar**; "Use só o link que o app mostrar. Não envie o código a ninguém."; prazo. Sem **Ligar** nesse cartão.
- Depois de **Enviar**: campo e botão travados com "Conferindo o código…". `422` → "Confira o código: cole inteiro, como aparece na página." e destrava. `409 ai_login_not_pending` → relê o estado e mostra o texto do erro.
- `GET` a cada 3 s só com Ajustes aberto e `pending`; para em `leave()`, `reset()` e fora de `pending`; ao abrir a aba, um `GET` se `can_login`. A consulta **não pode apagar o que foi digitado**: só redesenhar quando mudar `state` ou `login_id`, ou repor o valor de uma variável do módulo.
- O código só existe no campo e nessa variável: apagar ao enviar, em `leave()`, `reset()` e ao sair de `pending`. Nunca em `localStorage`, `sessionStorage`, URL, cache do service worker ou console.
- `succeeded`: relê o estado e avisa "Conta conectada. Falta ligar."

| Fim sem sucesso | Texto |
| --- | --- |
| `code_rejected` | O código não foi aceito. Toque em Entrar e tente de novo. |
| `cli_unsupported` | Para entrar pelo app, o PC precisa do Claude Code 2.1.332. |
| `cli_missing` | Claude Code não encontrado no PC. |
| `network` | Sem conexão com a Anthropic. Tente de novo. |
| outro `failed` | Não deu para abrir o login. Entre pelo Claude Code, no PC. |
| `expired` | O prazo acabou. Toque em Entrar de novo. |
| `canceled` | Login cancelado. |

- `AI_HTTP_ERROR_TEXT` ganha `ai_login_disabled` e `ai_login_not_pending` (mensagens da §9.3).
- `sw.js`: `CACHE_NAME` é o que a `L2` deixar mais 1 (previsto `v31`).

**Documentos:** `ATA-COM-IA.md` ganha "Entrar no Claude pelo app (desligado, com risco)": o aviso; como ligar (`CRAS_AI_CLAUDE_LOGIN=true` no `.env` e reiniciar; no celular, também as condições do controle pelo celular); os passos até **Testar**; exige o Claude Code `2.1.332`; como desligar; "se continuar dizendo que a sessão expirou depois de entrar, toque em **Ligar** e depois em **Testar**"; o roteiro por acesso remoto continua valendo. `PRIVACY.md`: o app abre o login oficial do CLI e repassa o código de uso único, sem guardar; não vê nem guarda token. `README.md`: uma frase com a chave e o risco.

### 9.5 Ordem do trabalho e fatias

| Fatia | Arquivos | Depende de | Risco | Perfil do Dev |
| --- | --- | --- | --- | --- |
| `C1`, servidor | §9.2 | `L1`, `L2` | alto | sênior (Dev-1) |
| `C2`, tela e documentos | §9.2 | `C1` | médio | padrão (Dev-2) |

Levas, depois das três da §8.6: 4 = `C1`; 5 = `C2`. PRs draft para a sandbox, com os mesmos gates da §8.6 (QA, Revisor, CI).

**A opção só é ligada depois da `C2`:** com só a `C1`, a tela da `L2` mostraria no cartão do Claude o botão do ChatGPT. A `C2` faz o botão e as chamadas dependerem do provedor.

Ordem na `C1`: (1) dublê e testes de `official_link` e `valid_code`; (2) `config`, `schemas`, `can_login`; (3) `wait` e `open_auth_login`; (4) `claude_login.py`; (5) `runtime.py`; (6) rotas; (7) ajustes liberados abaixo.

**Mudanças liberadas em testes existentes** (testes novos à vontade):

| Teste | Mudança |
| --- | --- |
| `test_ai_login.py::test_claude_has_no_login` | Vira "opção desligada": os dois `POST` dão `409 ai_login_disabled`; `GET` e `DELETE` dão `200` sem tentativa; `can_login` `[False, True]`; CLI falso sem processo |
| `test_ai_contracts.py` (`HTTP_ERRORS`) | Mais os dois códigos |
| `test_auth_and_config.py` (`PLAN_DEFAULTS`) | Só a linha `"CRAS_AI_CLAUDE_LOGIN": "false"`, pelo `.env.example` da §9.3. Nenhuma asserção muda |
| `test_frontend_ai_settings.py` (`HTTP_ERROR_CODES`) | Mais os dois códigos. Teste da `L2` sobre o cartão do Claude: se quebrar, só fixar `can_login: false` |
| `test_frontend_shell_cache.py` (`EXPECTED_CACHE_NAME`) | Número novo |

`test_login_and_logout_are_never_run` e `test_check_keeps_session_expired` **não mudam** e continuam verdes.

### 9.6 Testes que provam

`tests/unit/test_ai_claude_login.py` (novo) usa só CLI falso e iscas `.invalid` montadas em execução. Os testes de tela conferem o fonte, como os atuais. Sem prefixo de arquivo, o teste é desse arquivo novo.

| CA / RF | Teste | Esperado |
| --- | --- | --- |
| CA-33, RF-16 | `test_auth_and_config.py::test_ai_claude_login_fails_closed` | Ausente, vazio, `0`, `xyz` → `False`; `true`, `1`, `yes`, `on` → `True` |
| CA-33 | `::test_option_off_has_no_button_and_starts_nothing` | `can_login: false`, `409` nos dois `POST`, nenhum processo |
| CA-33 | `test_frontend_ai_settings.py::test_claude_login_follows_can_login` | Desligado: texto da D12, sem botão. Ligado: botão só nos dois estados |
| CA-35, RF-16 | `::test_pc_and_phone_login_with_code` | Link oficial; código enviado → `succeeded`; **Verificar** dá `connected`; Claude segue desligado; o dublê recebeu `BROWSER` e `CLAUDE_CODE_FULL_SIGN_IN_LINK=1` |
| CA-36, RF-17 | `::test_claude_login_refusals_start_no_process` | `401`; `403` por condição da D11; `409` para desligado, não avaliado, motor fixado, conectado e segundo login (nos dois sentidos); código sem tentativa, repetido ou com `login_id` errado dá `409`; 11º `POST` remoto dá `429` |
| CA-37, RF-17 | `::test_code_link_and_token_never_leak` | Iscas fora de log, banco, arquivos, exportação e respostas (inclusive `409` e `422`); o dublê só recebe versão, `auth status` e o login; código só pela entrada; fonte de `claude_login.py` e `runtime.py` sem `.credentials` |
| CA-37 | `test_frontend_ai_settings.py::test_claude_login_code_is_never_stored` | Sem `localStorage`, `sessionStorage` nem `console`; a consulta para em `leave()` e `reset()` |
| CA-38 | `::test_unlisted_link_is_refused` | `http`, outro host, usuário, porta, `#`, link curto, `redirect_uri` errado, longo demais, não ASCII → `failed`; o link nunca vai na resposta |
| CA-38 | `::test_bad_code_format_is_422_and_nothing_written` | `422`; o dublê não recebe nada; segue `pending` |
| CA-38 | `::test_rejected_code_ends_with_code_rejected` | `code_rejected`; estado da conta igual |
| CA-38 | `::test_login_expires_after_15_minutes` e `::test_no_answer_after_code_fails` (relógio injetado) | `expired`; `failed` |
| CA-38 | `::test_cancel_and_shutdown_leave_no_process` | `ProcessWatch`: nada vivo |
| CA-39, RF-14 | `::test_start_turns_claude_off_and_check_keeps_session_expired` | `epoch` + 1, aceite apagado, continua `session_expired` |
| CA-39, RF-14 | `::test_put_claude_is_refused_while_claude_login_is_pending` | `409 ai_login_in_progress`, banco igual; `PUT` do ChatGPT `200`; depois de cancelar, `PUT` do Claude `200` |
| CA-39, RF-17 | `test_frontend_ai_settings.py::test_claude_warning_comes_before_button` | Texto exato do aviso, antes do botão |
| RF-17 | `test_ai_connector.py::test_claude_login_env_and_args` | `argv` exato; ambiente permitido mais as duas variáveis; sem `SystemRoot`, recusa |
| RF-17 | `test_ai_process.py::test_isolated_session_reports_exit_code` | `None` rodando; o código ao sair |
| RF-16 | `test_ai_docs.py::test_docs_describe_claude_login_and_risk` | Guia com a chave, o risco e a versão; `PRIVACY.md` com o repasse |

Comandos, todos com saída `0`:

- `C1`: `uv run --locked pytest tests/unit/test_ai_claude_login.py tests/unit/test_ai_login.py tests/unit/test_ai_connector.py tests/unit/test_ai_process.py tests/unit/test_ai_contracts.py tests/unit/test_auth_and_config.py -v`
- `C2`: `uv run --locked pytest tests/unit/test_frontend_ai_settings.py tests/unit/test_frontend_shell_cache.py tests/unit/test_ai_docs.py -v` e `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`
- As duas: os comandos padrão da §8.7.
- Passada no navegador (`C2`, CLI falso; `360x800`, `430x932`, `1280x800`): aviso antes do botão; link, campo e botões sem rolagem lateral; alvos de 44 px; o texto digitado sobrevive à consulta.

### 9.7 Conferência manual (CA-ATA-40; só `@afcc2000`)

Não bloqueia o merge na sandbox; bloqueia `main`. Com `CRAS_AI_CLAUDE_LOGIN=true`, no PC e depois no celular pelo https, com o Claude desconectado (`claude auth logout` é ato do dono): **Entrar**, abrir o link, autorizar, colar o código, **Verificar**, **Ligar**, **Testar** e gerar a ata de uma reunião fictícia. Anotar na #105 o que aconteceu, sem conta, código, endereço ou token.

### 9.8 Riscos, alternativas e pontos de atenção

**Passo mais arriscado:** aceitar o link e levar o código de uso único até o CLI (`C1`).

| Risco | Mitigação |
| --- | --- |
| Conta bloqueada e assinatura perdida | Desligado por padrão; aviso antes do botão. **Aceito pelo dono**; desligar depois não desfaz um bloqueio |
| Link trocado (golpe) | Link exato e `redirect_uri` conferido no servidor; a tela confere o endereço de novo |
| Código vazar | Só memória e HTTPS; o segredo PKCE não sai do CLI; teste com iscas |
| O CLI mudar o texto ou o link | Versão exata; o que não for reconhecido vira `failed` |
| Processo órfão esperando o código | Job Object; prazos de 30 s, 60 s e 15 min; cancelamento ao fechar o app |
| O login abrir o navegador do PC | `BROWSER` aponta para `where.exe`; sem `SystemRoot`, o login não abre |
| `auth status` dizer conectado sem sessão válida | Claude desligado até **Ligar**; **Testar** e CA-ATA-40 |

| Alternativa não escolhida | Por quê |
| --- | --- |
| Usar o link curto padrão | Não dá para conferir o retorno |
| OAuth próprio, `setup-token` ou terminal no navegador | Fora da spec: o app passaria a ver token ou a abrir um shell |
| Só o retorno automático em `127.0.0.1` | Não funciona pelo celular |
| Copiar o `codex_login.py` | Duas reservas e dois ciclos de vida para manter |
| A rota do código esperar o resultado | Pedido preso por até 60 s; a tela já consulta |
| `CLAUDE_CONFIG_DIR` temporário | O login não valeria para as atas |

**Pontos de atenção:**

1. **Termos da Anthropic:** conflito aceito pelo dono, **não permitido**. Opções: deixar desligado (padrão), pedir autorização por escrito ou tirar o botão. O Arquiteto não resolve.
2. A ADR-0020 está como proposta, e a opção é decidida de novo por `@afcc2000` antes de `main`.
3. O repositório é público: quem clonar pode ligar a opção na própria conta.
4. Pela linha 38 da §9.1, "sessão expirou" só sai com um uso que dê certo.

### 9.9 Rollback

- **Mais rápido:** `CRAS_AI_CLAUDE_LOGIN=false` no `.env` e reiniciar.
- **Código, em um comando:** `git revert -m 1 --no-edit <C2> <C1>` na sandbox. Reverter `C2` e `C1` **antes** de `L2` ou `L1`.
- **Banco:** nada a desfazer. A sessão feita no Claude Code continua; `claude auth logout` é ato do dono.
- **Cache:** subir `CACHE_NAME` para um número nunca usado.

## 10. Emenda de 30/12/2026: a ata só é gerada com IA (D14, ADR-0021)

Decisão de `@afcc2000`: sem IA conectada, o app faz só a transcrição. O comportamento e os textos estão na spec D14; esta seção diz onde mexer. **Onde divergir das §1 a §9, vale a §10.**

### 10.0 Situação e base

- Base lida: `sandbox/visual-liquid-glass` @ `8db0fbfb5ac035c07482ebe736c4670d35a96930` (depois do PR #252) e conferida de novo em `006651a600dc011f43478844832a5be47424191c` (depois do PR #249, a `R2`, que só mudou tela, guias e testes dela; o cache passou a `v29`). Conferida outra vez em `a508b36f3853bee3e813289c596dd11030c9b2cd` (depois do PR #250, a `L1`): os nomes citados nesta seção continuam no código.
- Conferida de novo em `c3a81a7ba4d712661ae46be8fe00687edd232dca` (depois do PR #255, a `L2`, que não mudou o servidor).
- Em 30/12: `R2` (PR #249), `L1` (PR #250) e `L2` (PR #255) integradas; `N1` em desenvolvimento (Dev-1); `C1` e `C2` sem PR.
- Esta seção vale depois do G2 da D14. Se o G2 mudar a spec, ela é refeita antes de qualquer código.
- Quem recebe `N1` ou `N2` lê a spec D14 e esta §10 e reconfere os nomes citados já com a `L1` (na `N2`, também a `L2`) integrada. Números de linha não são citados de propósito.

### 10.1 Spec × código da base (numeração própria)

| # | Onde | Hoje | Como o plano resolve |
| --- | --- | --- | --- |
| 1 | `services/worker.py`: `ai_engine`, `local_minutes_generator`, `_generate_minutes`, `_fallback_minutes` | Sem IA ou com falha, ata do motor local | `minutes_engine()` devolve `None` sem IA; o fallback sai |
| 2 | `worker.py`, `AiEpochChangedError` na gravação | Grava ata local com `turned_off` | Grava sem ata, motivo `turned_off` |
| 3 | `db.py`: `save_pipeline_result`, `clear_pipeline_result` | Exigem ata ou apagam a que existe | Sem ata nova, a existente fica |
| 4 | `routes/meetings.py`: regenerar | Sem IA, `engine: "local"` ou falha: motor local | `409 ai_not_connected`; `engine` só `active`; `kept` ou `not_generated` |
| 5 | `routes/meetings.py`: exportar | `404` sem ata | Exporta a transcrição (RF-22, se o G2 mantiver) |
| 6 | `services/minutes.py`: `OpenAICompatibleMinutesGenerator` | Fallback local por dentro | Levanta `ConnectorError` |
| 7 | `routes/health.py`: `_minutes_engine` | `openai_compatible` aparece mesmo sem poder ser usado | Só aparece utilizável; senão `local_extractive` |
| 8 | `frontend/js/views.js`, `renderMeetingMain` | Reunião `failed` mostra só o cartão de falha | Mostra também a ata, se houver (D14.5) |
| 9 | Telas | Supõem ata depois de `completed` | `N2` trata reunião sem ata |
| 10 | Corpo inválido | `main.py` responde `400 validation_error` | `engine: "local"` é `400`, não `422` |

### 10.2 Arquivos que mudam

| Caminho | Ação | Fatia | O que muda |
| --- | --- | --- | --- |
| `backend/cras_atas/config.py` | alterado | `N1` | `Settings.is_llm_usable()` |
| `backend/cras_atas/schemas.py` | alterado | `N1` | Código de erro e campos novos (§10.3) |
| `backend/cras_atas/db.py` | alterado | `N1` | Três colunas e gravação sem ata |
| `backend/cras_atas/services/worker.py` | alterado | `N1` | `minutes_engine()`; sem fallback |
| `backend/cras_atas/services/minutes.py` | alterado | `N1` | Adaptador sem fallback |
| `backend/cras_atas/services/export.py` | alterado | `N1` | Exportar a transcrição; campos novos fora |
| `backend/cras_atas/routes/meetings.py` | alterado | `N1` | Regenerar e exportar |
| `backend/cras_atas/routes/health.py` | alterado | `N1` | `_minutes_engine` |
| `.env.example` | alterado | `N1` | Comentário de "Geração da ata": sem IA não há ata. Fica na `N1` para `N2` e `C1` não dividirem arquivo |
| `tests/unit/test_ai_only_minutes.py` | **novo** | `N1` | CA-ATA-41 a 47 e 49 |
| `tests/unit/{test_ai_minutes_flow,test_ai_contracts,test_ai_routes,test_minutes_and_export,test_meetings_api,test_eta_and_unseen}.py` | alterado | `N1` | §10.5 |
| `tests/integration/{test_ai_minutes_e2e,test_fullstack_e2e}.py` | alterado | `N1` | §10.5 |
| `tests/unit/test_db_and_lgpd.py` | alterado | `N1` | Colunas esperadas e esquemas antigos (§10.5) |
| `Docs/avaliacoes/ata-ia/local.json` | alterado, **só por regeneração** | `N1` | Chave nova `from_previous_transcript` na saída de cada caso (§10.5) |
| `frontend/js/{views,app,ai-text,ai-settings,api}.js`, `frontend/index.html` | alterado | `N2` | §10.4 |
| `frontend/sw.js` | alterado | `N2` | Só `CACHE_NAME`: maior já usado + 1 |
| `frontend/css/app.css` | alterado, só se preciso | `N2` | Sem folha de estilo nova |
| `README.md`, `Docs/ATA-COM-IA.md`, `Docs/PRIVACY.md` | alterado | `N2` | §10.4 |
| `tests/unit/test_frontend_ai_only.py` | **novo** | `N2` | CA-ATA-48 |
| `tests/unit/{test_ai_docs,test_frontend_ai_minutes,test_frontend_ai_settings,test_frontend_shell_cache,test_frontend_wave2_layout,test_frontend_wave3_progress}.py` | alterado | `N2` | §10.5 |
| `tests/integration/{test_frontend_ai_minutes_browser,test_frontend_visual_browser,test_frontend_wave4_browser,browser_harness}.py` (e `visual_data.py`, se preciso) | alterado | `N2` | §10.5 |

**Não mudam:** `main.py`, `auth.py`, `security_headers.py`, `services/ai/*`, `routes/ai.py`, `ata.md`, `PROVIDER_PROFILES`, o texto entre `aviso:inicio` e `aviso:fim`, `AI_CONSENT_VERSION`, `scripts/run_minutes_eval.py`, `tests/unit/test_minutes_eval.py`, `tests/fixtures/minutes_eval/**`, `pyproject.toml`, `uv.lock`.

### 10.3 Contratos do servidor (fatia `N1`)

**`config.py`**

```python
def is_llm_usable(self) -> bool:
    return (
        self.minutes_provider == "openai_compatible"
        and bool(self.llm_model.strip())
        and (self.is_llm_url_local() or self.allow_external_llm)
    )
```

**`schemas.py`**

| Item | Mudança |
| --- | --- |
| `ErrorCode` e `AI_HTTP_ERRORS` | `AI_NOT_CONNECTED = "ai_not_connected"`: `409`, "Nenhuma IA está conectada. Conecte uma em Ajustes para gerar a ata." |
| `MinutesRegenerateRequest.engine` | `Literal["active"] = "active"` |
| `MinutesRegenerateResponse` | `minutes: MinutesOut \| None = None`; `outcome` ganha `"not_generated"` |
| `MinutesOut` | `from_previous_transcript: bool = False` |
| `MeetingSummaryOut` | `has_minutes: bool = False` |
| `MeetingDetailResponse` | `minutes_skip_reason: AIStatus \| Literal["ai_not_connected"] \| None = None`; `minutes_requested_provider: MinutesProvider \| None = None` |

**`db.py`**

- `init_db`: mesma forma das migrações atuais (`PRAGMA table_info`), com o SQL da D14.7.
- `has_minutes` vem de `EXISTS(SELECT 1 FROM minutes m WHERE m.meeting_id = meetings.id)` em `_meeting_row` e em `list_meetings`, lido por `_meeting_out`.
- `get_meeting_detail` preenche os dois campos novos; `_minutes_out` e `_write_minutes` leem e gravam `from_previous_transcript`.
- `save_pipeline_result(meeting_id, speakers, segments, minutes: MinutesOut | None, *, expected_ai_epoch=None, requested_provider=None, skip_reason=None)`, numa transação só:
  - com ata: como hoje, e limpa as duas colunas de `meetings`;
  - sem ata: troca falantes e trechos, grava as duas colunas e, **se já havia ata**, mantém a linha, esvazia `evidence_segment_ids` e `owner_speaker_key` (o `owner_label` fica) e marca `from_previous_transcript = 1`.
- `clear_pipeline_result` (reunião sem fala): se há ata, não apaga ata, trechos nem falantes, e a ata é marcada como no item acima (`from_previous_transcript = 1`, sem evidências nem `owner_speaker_key`; `CA-ATA-46`); se não há, como hoje. Nos dois casos anula as duas colunas.
- `set_minutes_skip(meeting_id, requested_provider, reason, expected_fingerprint)`: novo; impressão diferente levanta `MinutesChangedError`.
- `update_speakers_and_propagate`: em ata `from_previous_transcript`, não troca nomes no texto nem `owner_label`. Falantes e trechos são renomeados como hoje.
- `update_minutes` preserva a marca; `replace_minutes` grava `0` e limpa as duas colunas.

**`services/worker.py`**

```python
@dataclass(frozen=True)
class MinutesEngine:  # exatamente um dos dois campos preenchido
    generator: MinutesGeneratorProtocol | None = None  # injetado (testes) ou .env
    ai: tuple[MinutesProvider, int] | None = None      # (provedor, epoch) ligado no app
```

`minutes_engine(ai_runtime) -> MinutesEngine | None`, nesta ordem (substitui `ai_engine` e `local_minutes_generator`):

1. gerador injetado: `generator`;
2. `is_managed_by_env(settings)`: `generator` se `settings.is_llm_usable()`, senão `None`;
3. sem `ai_runtime`: `None`;
4. erro em `ai_runtime.active()`: log `minutes_engine_unreadable`, `None`;
5. provedor em `AI_PROVIDERS`: `ai`; senão `None`.

`_generate_minutes` devolve `(minutes | None, epoch, requested_provider, skip_reason)`:

| Caso | Resultado |
| --- | --- |
| `None` | Sem etapa `generating_minutes`; motivo `ai_not_connected` |
| Sucesso | A ata |
| `ConnectorError` | `exc.code` |
| `AiCancelledError` | `self._checkpoint`; se a reunião segue, `unknown` |
| Outra exceção | `unavailable`, sem `exc_info` |
| `AiEpochChangedError` na gravação | Grava de novo sem ata, `turned_off` |

- `requested_provider`: o provedor da IA; `openai_compatible` no caminho do `.env`; `None` sem IA.
- `_advance(GENERATING_MINUTES)` só quando há motor. `_set_paused` continua em volta da chamada.
- `_fallback_minutes` sai. Log `minutes_skipped` (`meeting_id`, `provider`, `error_code`); `meeting_processed` só leva `provider` quando há ata.

**`routes/meetings.py`, regenerar**

- Ordem em `_check_regenerable(detail, worker, meeting_id, force, connected)`: `404` · `409 already_processing` · `409 minutes_not_ready` · `409 ai_not_connected` · `409 minutes_edited`. Depois, impressão e segunda conferência, como hoje; `409 ai_busy` continua em `_regenerate_with_ai`.
- O caminho `generator` captura `ConnectorError` e `Exception` como o da IA.
- Sucesso: `replaced`. Falha **com** ata: `kept`, nada gravado (`_kept_minutes`, qualquer provedor). Falha **sem** ata: `set_minutes_skip` e resposta `minutes: null`, `not_generated`, com `ai_error`.

**Exportar** (`routes/meetings.py`, `services/export.py`)

- Com ata: como hoje; `render_minutes_json` passa a excluir também `has_minutes` e `from_previous_transcript`.
- Sem ata e com trechos: Markdown com título, data, participantes e falas; JSON com `meeting`, `speakers`, `"minutes": null` e `segments` (sempre, mesmo sem `include_transcript`). Arquivo `transcricao-<slug>`, ou `transcricao` se o slug for vazio. Sem trechos: `404`, como hoje.
- Se o G2 cortar a RF-22: a rota não muda e saem este item, o `CA-ATA-49` e os botões da `N2`.

**Adaptador** (`services/minutes.py`): sai o parâmetro `fallback`. Bloqueado ou sem modelo: `ConnectorError(unavailable)` sem HTTP; `httpx.TimeoutException`: `timeout`; `httpx.TransportError`: `network`; status HTTP de erro: `unavailable`; resposta que não passa na validação: `invalid_output`. `_request_payload` também exclui `has_minutes`. `LocalExtractiveMinutesGenerator` e `create_minutes_generator` ficam (avaliação e testes).

**`routes/health.py`:** `openai_compatible` só quando `settings.is_llm_usable()`; senão `local_extractive`, `False`. Vale também no ramo sem runtime. Formato igual.

### 10.4 Tela e documentos (fatia `N2`)

Regra única: `conectada = health ? health.minutes_provider !== "local_extractive" : null` (`null`: PC fora do ar; vale o bloqueio atual de `data-requires-server`). Textos: tabela D14.6, sem perder item.

| Onde | O que fazer |
| --- | --- |
| `views.js`, `renderDelivery` sem ata | Sem IA: texto e **Conectar uma IA** (rota de Ajustes), sem **Gerar ata**. Com IA: **Gerar ata** e a linha de envio. Com `minutes_skip_reason`: o texto do motivo (mesmos textos de motivo de `ai-text.js`) |
| `views.js`, `renderDelivery` com ata | Sem IA: sai **Gerar a ata de novo**, entra **Conectar uma IA**; editar, copiar e exportar ficam. `from_previous_transcript`: "Ata feita com a transcrição anterior" |
| `views.js`, `renderMeetingMain` | `failed` com ata: cartão de falha e a ata (ler, editar, exportar), sem gerar |
| `views.js`: selo, cabeçalho, Histórico, aviso de término | `completed` e `has_minutes: false`: "Transcrição pronta" |
| `views.js`, cartão de processamento e `app.js`, `minutesPlaceText` | Sem IA, sem o passo "Gerando a ata" e sem a frase sobre ata no PC |
| `app.js`, `syncAiNotices` | Sem IA, o aviso antes de gravar e de importar (`consent-ai-notice`, `import-ai-notice`) |
| `app.js`, `handleRegenerate` | `outcome: "not_generated"` (com `minutes: null`) e `409 ai_not_connected`; nunca enviar `engine: "local"` |
| `views.js` e `app.js`, exportar e copiar sem ata | "Copiar transcrição" e "Exportar transcrição", pela mesma rota (RF-22) |
| `ai-text.js` | `AI_HTTP_ERROR_TEXT` ganha `ai_not_connected`; saem `AI_LOCAL_ENGINE_LABEL` e os textos do motor local; ligado, desligado e depois de desligar conforme D14.6 |
| `ai-settings.js` | Introdução e, quando nenhum provedor pode ser ligado, os três passos de "Como conectar" |
| `views.js`, `ai-text.js`: Privacidade, "onde o texto é processado" e rodapé; `index.html` | Sem IA: "Nenhum (sem IA conectada)"; consentimento de gravação "... para transcrever e, com IA conectada, gerar a ata"; nada promete ata feita no PC |
| `README.md`, `Docs/ATA-COM-IA.md`, `Docs/PRIVACY.md` | Sem IA só há transcrição; como conectar; falha não gera ata de reserva; atas antigas ficam. Sai a descrição do motor local como padrão e plano B |

O atributo `data-ai-local-engine` e o botão dele saem. Atas antigas do PC continuam com o rótulo "Gerada no PC".

### 10.5 Ordem do trabalho, fatias e testes que mudam

```mermaid
flowchart LR
  L1["A: L1 login ChatGPT"] --> L2["B: L2 tela do login"]
  R2["A: R2 tela do controle"] --> L2
  L1 --> N1["B: N1 servidor, sem IA não há ata"]
  N1 --> N2["C: N2 telas e guias"]
  L2 --> N2
  N1 --> C1["C: C1 servidor do login Claude"]
  C1 --> C2["D: C2 tela do login Claude"]
  N2 --> C2
```

| Fatia | Leva | Arquivos | Depende de | RFs / CAs | Risco | Perfil | Dono sugerido |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `N1` servidor D14 | B | §10.2 | `L1` | RF-18, 20, 21, 22; CA-ATA-41 a 47, 49 | alto | sênior | Dev-1 |
| `N2` tela e guias D14 | C | §10.2 | `N1`, `L2` | RF-19, 20, 22; CA-ATA-48 | médio | padrão | Dev-2 |

| Leva | Em paralelo | Sem arquivo em comum porque |
| --- | --- | --- |
| A | `L1` e `R2` (já integradas) | §8.6 |
| B | `L2`, `N1` | `L2` é tela e guia; `N1` é servidor |
| C | `N2`, `C1` | `N2` é tela e guia; `C1` é servidor (o `.env.example` da D14 saiu na `N1`) |
| D | `C2` | Divide `ai-text.js`, `ai-settings.js` e `sw.js` com a `N2` |

- A `C1` passa a depender também da `N1` (dividem `config.py`, `schemas.py` e `test_ai_contracts.py`); a `C2`, também da `N2`, e o `CACHE_NAME` dela é o da `N2` + 1. Vale sobre a §9.5.
- Branches `feat/ata-ia-n1` e `-n2`. A `N2` nasce da branch da `N1` e o PR dela é rebaseado na sandbox depois que a `N1` entrar.
- **Porta de entrada na sandbox:** `N1` e `N2` só são integradas depois de (1) a `L2` estar integrada e (2) `@afcc2000` confirmar na #105 que, no PC dele, conectou uma IA pelo app e gerou uma ata. Sem isso ficam em draft. `C1` e `C2` não esperam por essa porta, mas a `C1` sai da branch da `N1`.
- O Maestro só integra a `N1` com a `N2` verde, e as duas no mesmo dia: entre uma e outra a tela antiga não trata reunião sem ata.
- Gates de cada PR: QA, Revisor e CI verde no último commit.

Ordem na `N1`: (1) `test_ai_only_minutes.py` falhando; (2) `config`, `schemas`, `db`; (3) `worker`; (4) `minutes.py`; (5) rotas, `export.py`, `health.py`; (6) testes liberados.

**Testes existentes que mudam, só nisto** (testes novos à vontade):

| Fatia | Arquivo | Mudança |
| --- | --- | --- |
| `N1`, `N2` | Qualquer teste que só precisava de uma ata para conferir outra coisa | Injetar `LocalExtractiveMinutesGenerator()` em `create_app` ou `_worker` (no `MockApi`, `has_minutes: True`), sem mudar asserções |
| `N1` | `test_ai_minutes_flow.py` | Todo caso que espera ata local por falta ou falha de IA, ou usa `local_minutes_generator`, `ai_engine` ou `engine: "local"`, passa a esperar o da D14 |
| `N1` | `test_ai_routes.py` | `test_flag_off_after_use_keeps_data_and_goes_local` e `test_other_cli_version_makes_zero_model_calls`: sem ata nova. `test_health_reflects_active_engine` (caso do `.env`): dar `llm_model` fictício. `test_env_provider_is_managed_even_without_external_llm`: health vira `("local_extractive", False)` |
| `N1` | `test_ai_contracts.py` | `HTTP_ERRORS` ganha `ai_not_connected`; `engine="local"` passa a ser inválido; colunas novas na migração (`(None, None, 0, 0)`): `_base_schema` também tira `from_previous_transcript` (a `minutes_requested_provider` já sai pelo filtro `requested_provider`), a contagem vai de `- 3` para `- 5` e a lista de colunas ganha `from_previous_transcript` |
| `N1` | `test_minutes_and_export.py` | Os três casos de fallback do adaptador passam a esperar `ConnectorError` e nenhuma ata; podem ser renomeados |
| `N1` | `test_eta_and_unseen.py` | O `503` simulado passa a levantar `ConnectorError`; a asserção sobre o que foi enviado fica. No mesmo teste, `exported_fields` passa a tirar também `has_minutes`, que a §10.3 deixa fora da exportação e do envio; a comparação segue por igualdade exata |
| `N1` | `test_db_and_lgpd.py` | `EXPECTED_COLUMNS`: `meetings` ganha `minutes_requested_provider` e `minutes_skip_reason`, e `minutes` ganha `from_previous_transcript`, no fim de cada tabela (ordem da D14.7). `_legacy_mvp_schema` e `_wave2_database` também tiram as duas colunas novas de `meetings`: contagens de `- 2` para `- 4` e de `- 1` para `- 3`, fatias de `[:-2]` para `[:-4]` e de `[:-1]` para `[:-3]`. Nenhuma outra asserção muda |
| `N1` | `test_meetings_api.py` | `test_speaker_rename_propagates_to_segments_minutes_and_export`: injetar o gerador. `test_no_speech_reprocess_clears_previous_minutes_and_segments`: passa a conferir que ata e trechos ficam (renomear o teste) |
| `N1` | `test_ai_minutes_e2e.py`, `test_fullstack_e2e.py` | Casos que esperam fallback: sem ata e com motivo. `test_fullstack_wave1_contracts_and_no_speech_recovery` e `..._wave2_meeting_layout_...`: injetar o gerador |
| `N2` | `test_ai_docs.py` | A frase e a expressão sobre "Gerar com o motor local" saem; passam a cobrar o texto da D14 |
| `N2` | `test_frontend_ai_minutes.py`, `test_frontend_ai_settings.py`, `test_frontend_ai_minutes_browser.py` | Textos e botões do motor local saem; textos da D14.6 entram. Trecho do aviso e o SHA dele não mudam |
| `N2` | `test_frontend_wave2_layout.py`, `test_frontend_wave3_progress.py`, `test_frontend_visual_browser.py`, `browser_harness.py` | Só o que depender de "Ata indisponível", de "Ata pronta" sem ata ou do passo "Gerando a ata" sem IA |
| `N2` | `test_frontend_shell_cache.py` | Número novo |
| `N2` | Teste de tela que aperta **Gerar ata** ou **Gerar ata novamente** (`test_frontend_wave4_browser.py`, `test_frontend_visual_browser.py`) | O `/health` do `MockApi` passa a ter IA ligada (`ai_health("claude")`), sem mudar asserções: sem IA a seção some, mas o literal continua no código |

**Relatório local regenerado (`N1`).** `test_local_report_is_reproducible` compara `local.json` com a saída atual do motor local, que passa a trazer o campo novo. Depois de declarar o campo em `MinutesOut`:

```powershell
uv run --locked python -c "from tests.unit.test_minutes_eval import write_local_report as w; w()"
```

Aceite: entram 10 chaves `from_previous_transcript: false`, uma em cada `por_caso[*].saida` (mais a vírgula da linha anterior, se o campo for o último); `schema`, `revisao`, `gabarito_sha256`, `metricas`, `pior_rodada` e `folha_cega` iguais; nada editado à mão; `test_minutes_eval.py`, `scoring.py` e o gabarito não mudam. Qualquer outra diferença: parar e devolver ao Maestro.

Nenhuma outra fatia aberta ou em paralelo toca `test_db_and_lgpd.py` ou `local.json`: `N2` e `C2` não os listam, `C1` não muda o banco nem `MinutesOut` e só começa depois da `N1`, e a `M1` só lê o `local.json`.

Os testes que o `spec-kit.yaml` cita mantêm o nome, mesmo quando o esperado muda (por exemplo `..._uses_local_...`); muda o corpo. Se outro teste existente quebrar por motivo diferente desses, o Dev para e devolve ao Maestro.

### 10.6 Testes que provam

Sem prefixo de arquivo, o teste é de `tests/unit/test_ai_only_minutes.py` (novo, com conector falso e dados fictícios).

| CA / RF | Teste | Esperado |
| --- | --- | --- |
| CA-41, RF-18 | `::test_without_ai_saves_transcript_only` (sem runtime, IA desligada, login sem **Ligar**) | `completed`, trechos gravados, nenhuma linha em `minutes`, 0 chamadas, `ai_not_connected`, sem `generating_minutes` |
| CA-41 | `::test_upload_and_reprocess_without_ai_follow_the_same_rule` | O mesmo pelas rotas HTTP |
| CA-42, RF-18 | `::test_each_ai_failure_keeps_transcript_without_minutes` (cada código, resposta inválida, exceção, app fechando) | Transcrição salva, sem ata, motivo e provedor gravados, 1 chamada |
| CA-42 | `::test_turn_off_during_or_before_save_keeps_transcript` | `turned_off`, sem ata |
| CA-43 | `::test_regenerate_without_ai_is_409_and_writes_nothing` e `::test_engine_local_is_400` | `409 ai_not_connected` com o banco igual; `400 validation_error` |
| CA-44, RF-21 | `::test_failed_regenerate_without_minutes_is_not_generated` e `::test_failed_regenerate_keeps_existing_minutes` (IA, local, editada com `force`) | `not_generated`; `kept` com a linha byte a byte igual |
| CA-45, RF-20 | `::test_connecting_later_sends_nothing_until_generate` | Ligar não chama; o pedido cria a ata e limpa o motivo |
| CA-46, RF-21 | `::test_old_database_migrates_without_changing_minutes` | Colunas criadas duas vezes sem erro; atas iguais |
| CA-46 | `::test_reprocess_without_new_minutes_keeps_them` (sem IA, falha, sem fala) | Ata fica, marcada, sem evidência, `owner_label` mantido; renomear não a reescreve |
| CA-47 | `::test_openai_compatible_failure_or_blocked_writes_no_minutes` | Sem ata; bloqueado não faz HTTP; health `local_extractive` |
| CA-49, RF-22 | `::test_export_transcript_without_minutes` | Markdown e JSON; nome `transcricao-...`; `404` sem trechos |
| CA-48, RF-19 | `test_frontend_ai_only.py::test_no_local_engine_left` | Sem `data-ai-local-engine` e sem "motor local" em `frontend/` |
| CA-48 | `test_frontend_ai_only.py::test_texts_of_d14` e `::test_how_to_connect` | Textos de D14.6, **Conectar uma IA**, três passos |
| CA-48 | `test_frontend_ai_minutes_browser.py::test_meeting_without_minutes_offers_connect_or_generate` | Sem IA não há **Gerar ata**; com IA há; `360x800` e `430x932` sem rolagem lateral, alvos de 44 px, `role="status"` |

Comandos, todos com saída `0`:

- `N1`: `uv run --locked pytest tests/unit/test_ai_only_minutes.py tests/unit/test_ai_minutes_flow.py tests/unit/test_ai_contracts.py tests/unit/test_ai_routes.py tests/unit/test_minutes_and_export.py tests/unit/test_meetings_api.py tests/unit/test_eta_and_unseen.py tests/unit/test_db_and_lgpd.py tests/unit/test_minutes_eval.py tests/integration/test_ai_minutes_e2e.py tests/integration/test_fullstack_e2e.py -v`
- `N2`: `uv run --locked pytest tests/unit/test_frontend_ai_only.py tests/unit/test_frontend_ai_minutes.py tests/unit/test_frontend_ai_settings.py tests/unit/test_frontend_wave2_layout.py tests/unit/test_frontend_wave3_progress.py tests/unit/test_frontend_shell_cache.py tests/unit/test_ai_docs.py tests/integration/test_frontend_ai_minutes_browser.py tests/integration/test_frontend_visual_browser.py tests/integration/test_frontend_wave4_browser.py tests/integration/test_frontend_alerts_browser.py -v` e `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`
- As duas: os comandos padrão da §8.7.

### 10.7 Conferência manual (CA-ATA-50; só `@afcc2000`)

No PC dele, com dados fictícios: (1) sem IA, gravar e ver só a transcrição e o aviso; (2) **Conectar uma IA**, entrar, **Ligar**; (3) voltar à reunião e **Gerar ata**; (4) desligar e abrir a ata: ela continua. Registrar na #105, sem conta, código, endereço ou token. A primeira metade da porta da §10.5 (conectar e gerar) é feita antes do merge; o resto bloqueia `main`.

### 10.8 Riscos e alternativas

**Passo mais arriscado:** reprocessar sem ata nova (`db.py`): um erro aqui apaga ata existente, sem volta. O `CA-ATA-46` cobre os três caminhos.

| Risco | Mitigação |
| --- | --- |
| App fica sem ata para todos | Porta da §10.5; texto com o caminho para conectar; decisão sobre a flag padrão antes da `main` (ponto 29 da spec) |
| CLI se atualiza e a versão deixa de ser aceita | Motivo na tela; transcrição preservada; versão nova exige evidência (D10) |
| Teste antigo mascarado pelo gerador injetado | `test_ai_only_minutes.py` nunca injeta gerador nos casos sem IA |
| Ata antiga mostrada como se fosse da transcrição nova | `from_previous_transcript` e aviso na tela |

| Alternativa não escolhida | Por quê |
| --- | --- |
| Uma fatia só | Servidor e telas passam do que uma revisão consegue conferir |
| Manter `ai_engine` e acrescentar um `if` no fim | Deixa o caminho local vivo em três lugares |
| Apagar `LocalExtractiveMinutesGenerator` | É a base da avaliação e dos testes |
| `N1` antes da `L2` | Deixaria o app sem ata para quem não usa terminal |

### 10.9 Rollback

- **Não há flag:** voltar atrás é reverter.
- **Código, em um comando** (na sandbox): `git revert -m 1 --no-edit <N2> <N1>`. Se `C1` ou `C2` já entraram, reverter antes: `git revert -m 1 --no-edit <C2> <C1>`.
- **Banco:** as três colunas ficam e o código anterior as ignora. Sem `DROP`. Reunião sem ata volta a oferecer **Gerar ata** com o motor local.
- **Cache:** subir `CACHE_NAME` para um número nunca usado.

## 11. Emenda G3 (31/12/2026): controle pelo celular ligado por padrão

Decisão de `@afcc2000`, 31/12/2026, 12:19: "Pode deixar sempre ligado, sempre por padrao". Spec: D11, "Emenda de 31/12/2026"; [ADR-0023](../../Docs/adr/0023-controle-pelo-celular-ligado-por-padrao.md). `risk:high`.

### 11.1 Base e o que não muda

- **Base e destino:** `sandbox/visual-liquid-glass` @ `576cc1a11c8dcf997922f9caf62b74bffbade42c`. Uma fatia: `R3`, branch `feat/ata-ia-r3`, merge commit.
- **Não mudam:** `routes/ai.py`, `auth.py`, `main.py`, `db.py`, `logging_utils.py`, `services/**`, `frontend/**` (inclusive `sw.js` e o número do cache), `scripts/start-local.ps1`, `pyproject.toml`, `uv.lock`, `CRAS_AI_CLAUDE_LOGIN`, `CRAS_AI_EXPERIMENTAL`, contratos de API e banco. Zero dependência nova.
- **Não entra:** a PA-1 e o PR #265.
- **Nome no código:** a §8.3 chama o validador de `_remote_control_fails_closed`. Na base ele é `_opt_in_fails_closed` e serve também a `ai_claude_login`. A lógica dele não muda.

### 11.2 Arquivos que mudam

| Arquivo | Ação |
| --- | --- |
| `backend/cras_atas/config.py` | alterado |
| `.env.example` | alterado |
| `Docs/ATA-COM-IA.md` | alterado |
| `Docs/ACESSO-MOBILE.md` | alterado |
| `Docs/PRIVACY.md` | alterado |
| `README.md` | alterado |
| `tests/unit/test_auth_and_config.py` | alterado |
| `tests/unit/test_ai_routes.py` | alterado |
| `tests/unit/test_ai_docs.py` | alterado |

**Fora da lista = não mexe.**

### 11.3 Ordem do trabalho

1. Testes da §11.6 (falham).
2. `config.py` e `.env.example` (§11.4).
3. Documentos (§11.5).
4. Comandos da §11.7.

### 11.4 Contrato

`backend/cras_atas/config.py`, duas linhas:

```python
    ai_remote_control: bool = True  # CRAS_AI_REMOTE_CONTROL
```

```python
        """Valor escrito: so um "sim" explicito liga. Ausente ou vazio: padrao do campo."""
```

A primeira troca o `False` do campo; `ai_claude_login` continua `False`. A segunda é a docstring de `_opt_in_fails_closed`.

`.env.example`, no lugar do bloco de `CRAS_AI_REMOTE_CONTROL`:

```
# Celular pareado, por HTTPS e na mesma origem do app, verifica, testa e liga a IA.
# Vem ligado. "false" desliga; ausente ou vazio vale ligado; qualquer outro valor que nao
# seja "true", "1", "yes" ou "on" desliga. Exige CRAS_ACCESS_TOKEN (pareamento).
CRAS_AI_REMOTE_CONTROL=true
```

| `CRAS_AI_REMOTE_CONTROL` | `ai_remote_control` |
| --- | --- |
| ausente ou vazio (`env_ignore_empty=True`) | `True` |
| `true`, `1`, `yes`, `on`, `" TRUE "` | `True` |
| `false`, `FALSE`, `0`, `no`, `off`, `talvez`, `verdadeiro` | `False`, sem erro na partida |

### 11.5 Textos (copiar como estão)

**`Docs/ATA-COM-IA.md`**, seção "Controle pelo celular pareado": o primeiro bloco (de "Por padrão, o celular pareado só vê o estado" até "mostra um dos motivos abaixo.") vira:

````markdown
O controle pelo celular vem ligado: o celular pareado vê o estado, gera atas, desliga e também **verifica**, **liga** e **testa**, sem ativar nada no PC, quando as condições abaixo valem.

Para o celular só ver, gerar e desligar, coloque no `.env` do PC:

```
CRAS_AI_REMOTE_CONTROL=false
```

Reinicie o app no PC. Para voltar ao padrão, apague a linha ou use `CRAS_AI_REMOTE_CONTROL=true` e reinicie o app. Linha vazia vale o padrão (ligado); qualquer outro valor que não seja `true`, `1`, `yes` ou `on` desliga. Quem já tem um `.env` com `CRAS_AI_REMOTE_CONTROL=false` (o arquivo de exemplo antigo trazia essa linha) continua desligado até mudar. Quando uma condição falta, ligar pelo celular mostra um dos motivos abaixo.

**Atenção:** com um provedor liberado, quem estiver com um aparelho pareado e desbloqueado pode ligar a IA, aceitar o aviso e, se o PC não tiver uma sessão válida, entrar no ChatGPT com outra conta, para onde vão as próximas reuniões. Pareie só aparelhos seus. Se isso não serve para você, use `false`. Se perder um aparelho, veja [Celular perdido ou roubado](#celular-perdido-ou-roubado).
````

No mesmo arquivo, quatro trocas de linha. Cada linha é achada pelo começo que ela tem hoje.

Condição 1 (`1. **Ativado no PC:**`), a linha inteira:

```markdown
1. **Ativado no PC:** o controle vem ativado; só `CRAS_AI_REMOTE_CONTROL=false` (ou outro valor que não seja sim) no `.env` do PC desativa, depois de reiniciar o app.
```

Login do Claude, "Como ligar" (`3. Para usar também pelo celular pareado`), a linha inteira:

```markdown
3. O login do Claude ligado também vale no celular pareado, nas condições do [controle pelo celular pareado](#controle-pelo-celular-pareado) (controle ativo, que é o padrão, pareamento, HTTPS e mesma origem). Para deixá-lo só no PC, use `CRAS_AI_REMOTE_CONTROL=false`.
```

Roteiro do login (`2. No PC, no `.env`, configure`), só a primeira frase; o resto da linha, a partir de "Inicie o app", fica:

```markdown
2. No PC, confira que o `.env` não tem `CRAS_AI_REMOTE_CONTROL=false` e que `CRAS_ACCESS_TOKEN` existe.
```

Roteiro no celular real, CA-ATA-27 (`1. No PC, no `.env`, configure`), a linha inteira:

```markdown
1. No PC, confira que o `.env` não tem `CRAS_AI_REMOTE_CONTROL=false` e que `CRAS_ACCESS_TOKEN` existe (o `start-local.ps1 -ExposeTailscale` cria o token se faltar).
```

**`Docs/ACESSO-MOBILE.md`**, "Controle da ata com IA pelo celular": a última frase (`No PC, o dono ativa o controle com…`) passa a começar assim, e o link do guia no fim dela fica:

```markdown
O controle vem ligado; para desligar, o dono usa `CRAS_AI_REMOTE_CONTROL=false` no `.env` do PC e reinicia o app; veja o
```

**`Docs/PRIVACY.md`**, a primeira frase do parágrafo "Controle pelo celular pareado" vira (o resto do parágrafo fica):

```markdown
**Controle pelo celular pareado:** vem ligado (o mesmo que `CRAS_AI_REMOTE_CONTROL=true`). O celular pareado verifica, liga e testa pelo endereço HTTPS do PC e na mesma origem. Com um provedor liberado, quem estiver com um aparelho pareado pode ligar a IA e aceitar o aviso sem nenhum passo no PC; para impedir, use `CRAS_AI_REMOTE_CONTROL=false` no `.env` do PC e reinicie o app.
```

**`README.md`**, o item "Celular pareado" vira (o nome da variável aparece uma vez só no arquivo):

```markdown
- **Celular pareado:** o controle vem ligado; pelo endereço HTTPS do PC, o celular pareado também verifica, liga e testa. Com `CRAS_AI_REMOTE_CONTROL=false` no `.env` do PC e o app reiniciado, o celular pareado só vê, gera atas e desliga.
```

A frase da tela para `remote_disabled` (`ai-text.js`) continua valendo e não muda.

### 11.6 Testes que provam

**Mudanças em testes existentes, lista fechada:**

| Arquivo | Teste | Mudança |
| --- | --- | --- |
| `test_auth_and_config.py` | `PLAN_DEFAULTS` | `"CRAS_AI_REMOTE_CONTROL": "true"` |
| `test_auth_and_config.py` | `test_ai_remote_control_fails_closed` | `(None, True)` e `("", True)`; acrescentar `("FALSE", False)`, `("no", False)` e `("off", False)`; os demais casos ficam |
| `test_ai_routes.py` | `_remote_app` | Apagar a linha `kwargs.setdefault("ai_remote_control", True)`: todos os testes remotos passam a provar o padrão |
| `test_ai_routes.py` | `test_remote_control_is_closed_by_default` | Renomear para `test_remote_control_closed_when_disabled`; sai o caso `{}` (`ausente`) |
| `test_ai_routes.py` | `test_paired_phone_reads_and_turns_off_but_cannot_manage` | `_app(..., ai_remote_control=False)` |
| `test_ai_routes.py` | `test_paired_phone_cannot_manage_experimental` | `_settings(..., ai_remote_control=False)` |
| `test_ai_docs.py` | (só acrescenta) | O teste abaixo |

```python
def test_docs_say_phone_control_is_on_by_default() -> None:
    """D11, emenda de 31/12 (R3; CA-ATA-51): o padrao ligado e como desligar."""
    texts = {
        path: _flat((ROOT / path).read_text(encoding="utf-8"))
        for path in (GUIDE, ACCESS, PRIVACY, README)
    }
    for path, text in texts.items():
        assert "vem ligado" in text, path
        assert "CRAS_AI_REMOTE_CONTROL=false" in text, path
    assert "continua desligado até mudar" in texts[GUIDE]
    assert "Por padrão, o celular pareado só vê o estado" not in texts[GUIDE]
```

**Por requisito:**

| RF / CA | Prova | Esperado |
| --- | --- | --- |
| RF-11, CA-ATA-51 (padrão) | `test_auth_and_config.py`: `test_ai_remote_control_fails_closed`, `test_settings_defaults_match_plan`, `test_env_example_matches_settings_without_secrets` | ausente e vazio dão `True`; o exemplo traz `true` |
| RF-11, RF-14, CA-ATA-21 e 51 (caminho feliz) | `test_ai_routes.py::test_paired_https_phone_manages_like_pc` | sem a flag: verifica, liga com aceite (`paired`), testa e desliga |
| CA-ATA-22 e 51 (barreiras) | `test_ai_routes.py`: `test_remote_control_refuses_each_missing_condition`, `test_remote_control_needs_session` | `403 ai_pc_only` ou `401`, zero chamadas, motivo certo |
| CA-ATA-20 (desligado de propósito) | `test_ai_routes.py::test_remote_control_closed_when_disabled` | `false` e inválido: `403`, `remote_disabled` |
| CA-ATA-51 (login do Claude intocado) | `test_auth_and_config.py::test_ai_claude_login_fails_closed` | padrão continua `False` |
| RF-13 (textos) | `test_ai_docs.py` | exit 0 |

### 11.7 Comandos

- Da fatia: `uv run --locked pytest tests/unit/test_auth_and_config.py tests/unit/test_ai_routes.py tests/unit/test_ai_docs.py tests/unit/test_ai_login.py tests/unit/test_ai_claude_login.py tests/integration/test_ai_remote_control_e2e.py -v`
- Antes do PR: `uv run --locked pytest tests/unit tests/integration -m "not ml_e2e"`, `uv run ruff check backend tests` e `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1`. Esperado: exit 0.

**Conferência manual** (só `@afcc2000`, não bloqueia o merge na sandbox): no PC dele, apagar a linha `CRAS_AI_REMOTE_CONTROL=false` do `.env`, reiniciar, abrir pelo endereço HTTPS no celular e ver **Verificar**, **Ligar** e **Testar**; com `false`, ver o motivo `remote_disabled`. Sem registrar endereço ou token.

### 11.8 Fatia

| fatia | arquivos | depende de | risco | perfil do Dev |
| --- | --- | --- | --- | --- |
| `R3` controle pelo celular ligado por padrão | §11.2 | base `576cc1a` (contém `R1`, `R2`, `C1` e `C2`) | alto | sênior |

É pequena, e vai como sênior porque muda o padrão de uma barreira de autorização.

### 11.9 Riscos e alternativas

**Passo mais arriscado:** o próprio padrão novo, que abre o controle em toda instalação com pareamento e HTTPS. O risco e quem é alcançado estão na ADR-0023 e nos pontos 35 a 38 da spec.

| Risco | Mitigação |
| --- | --- |
| Alguém ganha o controle sem ter escolhido | `false` no `.env`; aviso no guia e em `PRIVACY.md`; as demais barreiras iguais |
| Um `false` escrito deixar de valer | O validador não muda; `test_remote_control_closed_when_disabled` e os casos de config |
| Um teste passar a flag à mão e não provar o padrão | `_remote_app` deixa de passar a flag |
| O dono achar que a mudança não funcionou porque o `.env` dele tem `false` | Frase no guia e conferência manual |

| Alternativa não escolhida | Por quê |
| --- | --- |
| Manter o padrão `false` | O dono decidiu o contrário |
| Script gravar `true` ao parear | Dois lugares definindo o padrão |
| Trocar `false` já escrito | Apaga uma recusa |

### 11.10 Rollback

- **Numa instalação, sem mexer no código:** `CRAS_AI_REMOTE_CONTROL=false` no `.env` e reiniciar.
- **Código, em um comando** (na sandbox): `git revert -m 1 --no-edit <merge da R3>`. O padrão volta a `false`, mas um `.env` criado com o exemplo novo tem `true` escrito e continua ligado até ser editado.
- Sem banco, frontend ou cache para desfazer.

## 12. Emenda G3 (02/01/2027): ChatGPT sem ferramentas e escolha de modelo

Decisão de `@afcc2000`, 02/01/2027, 11:32: "Pode" para (1) o ChatGPT não receber ferramentas, (2) a lista **Modelo** no cartão do ChatGPT, nessa ordem, e o aviso atualizado. Spec: D15 e RF-23 a RF-26; etapa 2 em [`escolher-modelo-ia`](../escolher-modelo-ia/spec.md#etapa-2-chatgpt). Arquitetura: [ADR-0025](../../Docs/adr/0025-chatgpt-em-thread-isolada-do-app-server.md). `risk:high`.

**Este plano só vale se a spec do mesmo PR for aceita como está e se `@afcc2000` confirmar o login novo do ChatGPT (spec, ponto 40).** Sem essa confirmação, nenhuma fatia começa.

**Regra para quem implementar (vale também em teste manual):** no Windows, o `codex` acha o `~/.codex` pela API do perfil e **ignora `USERPROFILE`**. Toda execução do `codex` fora do app tem de definir `CODEX_HOME` com uma pasta temporária. Sem isso, ele usa o login real de quem está no PC.

### 12.1 Base e o que não muda

- **Base e destino:** `sandbox/visual-liquid-glass` @ `304d07daafb21dccae0276f5ab4a8f95acc8e1b1`. Nunca a `main`. Branches `feat/ata-ia-i1` a `feat/ata-ia-i4`, merge commit.
- **Não mudam:** o caminho do Claude (só o aviso), D7 e D14, banco (sem migração), `codex_login.py` (o ambiente dele muda por `child_env`), `/health`, contratos de API (só entra `consent_renewal`). Zero dependência nova.
- **Testes:** só CLI falso e dados fictícios. Nenhuma chamada a provedor real; nenhum `CODEX_HOME` real.
- Números de linha citados são da base e servem só para achar o trecho.

### 12.2 Arquivos que mudam

Fora da lista da fatia = não mexe.

| Fatia | Arquivo | Ação |
| --- | --- | --- |
| I1 | `backend/cras_atas/services/ai/codex_home.py` | novo |
| I1 | `backend/cras_atas/services/ai/codex_thread.py` | novo |
| I1 | `backend/cras_atas/services/ai/connector.py` | alterado |
| I1 | `backend/cras_atas/services/ai/runtime.py` | alterado |
| I1 | `backend/cras_atas/main.py` | alterado |
| I1 | `scripts/run_minutes_eval.py` | alterado |
| I1 | `scripts/verify_chatgpt_isolation.py` | novo |
| I1 | `frontend/js/ai-text.js`, `frontend/js/ai-settings.js`, `frontend/sw.js` | alterado |
| I1 | `tests/fixtures/fake_ai_cli.py`, `tests/conftest.py`, `tests/integration/browser_harness.py` | alterado |
| I1 | `tests/unit/test_ai_chatgpt_isolation.py` | novo |
| I1 | `tests/unit/test_ai_connector.py`, `test_ai_login.py`, `test_ai_routes.py`, `test_ai_model_choice.py`, `test_run_minutes_eval.py`, `test_frontend_ai_settings.py`, `test_frontend_ai_only.py`, `test_frontend_shell_cache.py` | alterado |
| I1 | `tests/integration/test_ai_minutes_e2e.py` | alterado |
| I2 | `backend/cras_atas/services/ai/contracts.py`, `settings.py` | alterado |
| I2 | `frontend/js/ai-text.js`, `frontend/js/ai-settings.js`, `frontend/sw.js` | alterado |
| I2 | `tests/unit/test_ai_contracts.py`, `test_ai_routes.py`, `test_ai_runtime.py`, `test_ai_minutes_flow.py`, `test_ai_model_choice.py`, `test_ai_only_minutes.py`, `test_frontend_ai_settings.py`, `test_frontend_shell_cache.py` | alterado |
| I2 | `tests/integration/browser_harness.py`, `test_ai_minutes_e2e.py`, `test_ai_remote_control_e2e.py`, `test_frontend_ai_login_browser.py`, `test_frontend_ai_minutes_browser.py` | alterado |
| I3 | `Docs/ATA-COM-IA.md`, `Docs/PRIVACY.md`, `tests/unit/test_ai_docs.py`; `README.md` só se ficar falso | alterado |
| I4 | `backend/cras_atas/services/ai/contracts.py`, `settings.py`, `runtime.py`, `codex_thread.py`, `connector.py` | alterado |
| I4 | `backend/cras_atas/routes/ai.py` | alterado |
| I4 | `Docs/ATA-COM-IA.md`, `Docs/PRIVACY.md` | alterado |
| I4 | `tests/unit/test_ai_chatgpt_isolation.py`, `test_ai_model_choice.py`, `test_ai_model_db.py`, `test_ai_docs.py`, `tests/fixtures/fake_ai_cli.py` | alterado |

### 12.3 Ordem do trabalho

1. **I1** (isolamento): testes → `codex_home.py` → `codex_thread.py` → `connector.py` → `runtime.py`/`main.py` → eval → textos e `sw.js` → roteiro do G4.
2. **I2** (aviso) e **I3** (guias) em paralelo, depois da I1.
3. **I4** (lista de modelos), só depois de I1, I2 e I3 integradas.

Recomendado: levar I1, I2 e I3 **juntas** ao app em uso, para o dono entrar e aceitar o aviso uma vez só.

### 12.4 Contrato

#### 12.4.1 `codex_home.py` (I1)

Importa `AIStatus` de `cras_atas.schemas` e `ConnectorError` de `contracts`.

```python
"""Pasta e login do ChatGPT so deste app (spec D15.2). Nunca le o que ha nela."""

FOLDER_PARTS = ("cras-atas", "chatgpt-codex-home")
REFUSED_INSIDE = ("config.toml", ".env")
MACHINE_FILES = ("config.toml", "requirements.toml")


def _get(environ: Mapping[str, str] | None, name: str) -> str:
    source = os.environ if environ is None else environ
    return {key.upper(): value for key, value in source.items()}.get(name, "")


def home_path(environ: Mapping[str, str] | None = None) -> Path | None:
    base = _get(environ, "LOCALAPPDATA")
    if not base or not ntpath.splitdrive(base)[0] or not ntpath.isabs(base):
        return None
    return Path(base, *FOLDER_PARTS)


def prepare(home: Path) -> None:
    try:
        home.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise ConnectorError(AIStatus.CLI_UNSUPPORTED) from None


def check_clean(home: Path, environ: Mapping[str, str] | None = None) -> None:
    machine = Path(_get(environ, "PROGRAMDATA") or r"C:\ProgramData", "OpenAI", "Codex")
    found = [home / name for name in REFUSED_INSIDE] + [machine / name for name in MACHINE_FILES]
    if any(os.path.lexists(path) for path in found):
        raise ConnectorError(AIStatus.CLI_UNSUPPORTED)
```

O app não lê, não copia e não apaga nada da pasta.

#### 12.4.2 `codex_thread.py` (I1)

Não importa `connector`: a função `classify_message` chega como `classify`. Importa `process`, `contracts`, `__version__` e `AIStatus`.

```python
ISOLATION_VERSION = "0.180.0"
SERVER_ARGS: tuple[str, ...] = (
    "app-server",
    "-c", "features.hooks=false",
    "-c", "features.apps=false",
    "-c", "mcp_servers={}",
    "-c", "features.shell_tool=false",
    "-c", "features.view_image=false",
    "-c", "features.multi_agent=false",
    "-c", 'web_search="disabled"',
    "-c", "include_environment_context=false",
    "-c", "project_doc_max_bytes=0",
    "-c", 'history.persistence="none"',
    "-c", "analytics.enabled=false",
    "-c", "skills.include_instructions=false",
    "-c", 'model_provider="openai"',
)
OPT_OUT_NOTIFICATIONS = (
    "item/agentMessage/delta",
    "item/reasoning/summaryTextDelta",
    "item/reasoning/summaryPartAdded",
    "item/reasoning/textDelta",
)
CHECK_INSTRUCTIONS = "Verificacao local."

def confirm_isolation(base, cwd, env, *, deadline, cancelled, classify) -> None: ...
def generate(base, cwd, env, *, instructions, data_json, schema, model,
             deadline, cancelled, classify) -> tuple[str, str | None]: ...
```

`SERVER_ARGS` é lido do módulo **na hora da chamada** (o roteiro do G4 acrescenta opções a ele).

**Processo:** `process.open_isolated_session([*base, *SERVER_ARGS], cwd=cwd, env=env, stdout_limit=process.STDOUT_LIMIT + 6 * len(data_json.encode("utf-8")))`. `IsolatedProcessError("start_failed")` → `cli_missing`; outra → `unavailable`. O `stderr` é descartado pelo `IsolatedSession`: não é classificado nem logado (o caminho antigo classificava o `stderr` do `exec`). Saída acima do limite encerra a leitura e vale como fim da saída. **Todo envio** sai por uma thread de escrita alimentada por uma `queue.Queue` (o `send_line` pode travar se o filho parar de ler). Ao fim, sempre: `queue.put(None)`, `session.close()` (encerra o Job Object e destrava a escrita) e `join`.

**Protocolo** (uma mensagem JSON por linha):

| Passo | Envia | Espera |
| --- | --- | --- |
| 1 | `id 0` `initialize`: `{"clientInfo": {"name": "cras_atas", "title": "Cras Atas", "version": __version__}, "capabilities": {"experimentalApi": true, "optOutNotificationMethods": [...]}}` | resposta `id 0` |
| 2 | notificação `initialized` | nada |
| 3 | `id 1` `thread/start`: `{"cwd": str(cwd), "ephemeral": true, "approvalPolicy": "never", "sandbox": "read-only", "baseInstructions": <instrução>, "developerInstructions": "", "isolatedDynamicTools": true, "dynamicTools": [], "environments": [], "experimentalRawEvents": true}`, mais `"model"` só se houver escolha | resposta `id 1`, conferida abaixo |
| 4 | `id 2` `turn/start`: `{"threadId": ..., "input": [{"type": "text", "text": data_json}], "outputSchema": schema}` | eventos até `turn/completed` |

`confirm_isolation` para no passo 3, com `CHECK_INSTRUCTIONS`.

**Isolamento confirmado** só com todos: `isolatedDynamicTools is True`; `instructionSources == []`; `modelProvider == "openai"`; `approvalPolicy == "never"`; `sandbox == {"type": "readOnly", "networkAccess": False}`; `thread.id` texto não vazio. Senão, `cli_unsupported`, **sem** `turn/start`.

**Laço de leitura** (`read_line(0.1)`), nesta ordem: `cancelled()` → `AiCancelledError`; prazo vencido → `timeout`; linha que não é um objeto JSON → `invalid_output`.

| Mensagem | Ação |
| --- | --- |
| tem `method` **e** `id` (pedido do servidor) | `refused` |
| resposta com `error` | `id 0` ou `1`: `cli_unsupported`; `id 2`: `classify(error.message)` |
| resposta `id 2` sem erro | segue |
| notificação fora da lista abaixo | `refused` |
| `item/started`, `item/completed` | `params.item.type` só `userMessage`, `reasoning`, `agentMessage`; senão `refused`. O `text` do último `agentMessage` completo é a resposta |
| `rawResponseItem/completed` | `params.item.type` só `message`, `reasoning`; senão `refused` |
| `error` | `willRetry` verdadeiro: segue; senão guarda `error.message` |
| `turn/completed` | `completed`: a resposta, ou `invalid_output` se vazia; `failed`: `classify(turn.error.message ou o guardado)`; outro: `unavailable` |
| fim da saída (`b""`) | antes do isolamento confirmado: `cli_unsupported`; depois: `classify` do que foi guardado, ou `unavailable` |

Notificações permitidas, lista fechada: `error`, `warning`, `thread/started`, `thread/status/changed`, `thread/name/updated`, `thread/settings/updated`, `thread/tokenUsage/updated`, `turn/started`, `turn/completed`, `turn/moderationMetadata`, `item/started`, `item/completed`, as quatro de `OPT_OUT_NOTIFICATIONS`, `rawResponse/completed`, `rawResponseItem/completed`, `account/rateLimits/updated`, `account/updated`, `remoteControl/status/changed`, `model/verification`, `model/safetyBuffering/updated`, `modelProvider/authRecoveryStarted`, `modelProvider/authRecoveryCompleted`, `configWarning`, `deprecationNotice`.

Na I1, `model/rerouted` está fora da lista (`refused`) e `generate` devolve `(texto, None)`. Nenhum texto do processo é logado.

#### 12.4.3 `connector.py` (I1)

- **Saem** `codex_call_args`, `_CodexWatcher`, `CODEX_SCHEMA_FILE` e os `_CODEX_*`. Não sobra caminho para o `codex exec`. `APP_SERVER_ARGS` (login) fica.
- `child_env("chatgpt", environ)` passa a definir `CODEX_HOME = str(codex_home.home_path(environ))`; `None` → `ConnectorError(cli_unsupported)`. Não cria nada. `FIXED_ENV["chatgpt"]` continua vazio e o `CODEX_HOME` de fora continua barrado pela lista de permitidos.
- Novo `CliConnector._child_env()`: chama `child_env` e, no ChatGPT, `codex_home.prepare`. É o único usado por `_run`, `open_app_server` e pela thread.
- `open_app_server` chama `codex_home.check_clean` antes de abrir (um `config.toml` pode desviar o login).
- `_preflight` no ChatGPT, nesta ordem: versão **igual** a `codex_thread.ISOLATION_VERSION` (ignora `allow_untested_version` e o perfil, mesmo `ready`) → `check_clean` → `login status`. O Codex ausente continua `cli_missing`, antes de tudo. No Claude, nada muda.
- `check()` no ChatGPT: `_preflight` e depois `codex_thread.confirm_isolation(base, root / WORKDIR_NAME, self._child_env(), deadline=..., cancelled=_never, classify=classify_message)`, na mesma pasta e no mesmo prazo de 10 s.
- `_call_codex`: valida `self._model` como o do Claude (`MODEL_NAME.fullmatch`, senão `unavailable` com `model_unavailable=model[:64]`), lê o arquivo de instrução em UTF-8 e chama `codex_thread.generate`.
- Docstring do módulo atualizada.

#### 12.4.4 Partida do app (I1)

`runtime.py`, novo método público, chamado em `main.py` logo depois de `db.init_db()`:

```python
    def forget_stale_status(self) -> None:
        """D15.2: estado salvo do login antigo do Codex, sem a pasta propria, nao vale mais."""
        home = codex_home.home_path()
        if home is not None and home.is_dir():
            return
        if self._saved_status("chatgpt") not in (
            AIStatus.CONNECTED,
            AIStatus.SESSION_EXPIRED,
            AIStatus.AUTH_METHOD_MISMATCH,
        ):
            return
        self._save_status("chatgpt", AIStatus.NOT_LOGGED_IN, self._next_read())
```

#### 12.4.5 `run_minutes_eval.py` (I1)

- `cli_version("chatgpt")` chama `codex_home.prepare` antes do `--version` (o Codex exige a pasta).
- `cmd_check`: no ChatGPT, `cli_unsupported` imprime "O app só usa o ChatGPT com o Codex 0.180.0 e a configuração isolada. Os comandos isolation e run também recusam." e devolve `EXIT_ERROR`. No Claude, nada muda.

#### 12.4.6 Aviso e aceite (I2)

- `contracts.py`: `AI_CONSENT_VERSION = "2027-01"`, `AI_EXPERIMENTAL_CONSENT_VERSION = "2027-01-exp"`. O mesmo em `ai-text.js`.
- `ai-text.js`, dentro do trecho `aviso:`: `extraData` nas duas entradas de `AI_PROVIDERS`; `noTools` só em `chatgpt`; em `aiNoticeItems`, entre N1 e N2: `{ id: "N1a", text: provider.extraData },` e `...(provider.noTools ? [{ id: "N1b", text: provider.noTools }] : []),`.
- `test_frontend_ai_settings.py`: **acrescentar** os dois hashes novos; os antigos ficam.
- `settings.py`: `AIStateOut` ganha `consent_renewal: AIProvider | None = None`, preenchido em `build_state`:

```python
    renewal: AIProvider | None = None
    if (
        row is not None
        and not is_managed_by_env(settings)
        and is_usable(profiles, row.active_provider)
        and row.consent_version
        and row.consent_version != expected_consent_version(profiles, row.active_provider)
    ):
        renewal = row.active_provider
```

- `ai-settings.js`: `normalizeSettings` lê `consent_renewal` (só `claude` ou `chatgpt`); `render()` mostra `T.consentRenewal` como `p.notice` quando preenchido.
- `sw.js`: sobe para `cras-atas-shell-v45`.

#### 12.4.7 Lista de modelos (I4)

- `contracts.py`: `MODEL_OPTIONS[("chatgpt", "0.180.0")]` = os 12 nomes da spec, na ordem dela.
- `settings.model_fields`: sai o retorno antecipado do ChatGPT; `model_managed_by_env` olha `ai_claude_model` no Claude e `ai_chatgpt_model` no ChatGPT.
- `routes/ai.py::set_model`: a recusa `ai_managed_by_env` vale para a variável de modelo de cada provedor.
- `runtime._model_for`: sai o `if provider != "claude"`.
- `codex_thread`: `reported_model` = `model` da resposta do `thread/start`, se passar em `MODEL_NAME`. `warning` com `message` que começa por `Model metadata for ` e contém ` not found`: com modelo escolhido, `unavailable` com `model_unavailable=model[:64]`; no padrão, segue. `model/rerouted` entra na lista: com escolhido, o mesmo erro; no padrão, `reported_model = toModel` (se passar em `MODEL_NAME`).
- `connector._call_codex`: `self.reported_model` recebe o segundo valor de `generate`.
- Front: nenhuma mudança (seletor e textos já são por provedor).

### 12.5 Textos (copiar como estão)

**I1, `ai-text.js`** (fora dos trechos `aviso:`):

```js
export const AI_STATUS_TEXT_BY_PROVIDER = Object.freeze({
  chatgpt: Object.freeze({
    cli_unsupported: "Não deu para confirmar que o ChatGPT está sem ferramentas neste PC (versão diferente do Codex ou configuração inesperada). Nada é enviado. Veja o guia.",
    not_logged_in: "Falta entrar no ChatGPT por este app.",
    session_expired: "A sessão do ChatGPT neste app expirou. Entre de novo por aqui.",
  }),
});
```

- `aiOwnStatusText(providerId, code)` devolve o texto acima ou `""`.
- `providerStatusText` (`ai-settings.js`): começa com `const own = aiOwnStatusText(item.id, item.status); if (own) return own;`. O resto da função não muda.
- `aiFailureText`: `const own = provider ? aiOwnStatusText(provider.id, code) : ""; if (own) return `O ${provider.name} não respondeu: ${lowerFirst(own)}`;`, antes das linhas de hoje, que ficam.
- Resultado de **Verificar** e **Testar** (`ai-settings.js`, ~linha 1253): `aiOwnStatusText(result.id, result.status) || aiStatusText(result.status)`.
- `aiLoginErrorText`: depois do ramo `login_unavailable`, `const own = aiOwnStatusText("chatgpt", code); if (own) return own;`.
- `AI_SETTINGS_TEXT.loginOwnNote`: "O app usa um login próprio do ChatGPT. O Codex do terminal não muda." Em `providerItem`, depois da linha do estado, só `if (!isClaude && canLoginNow)`, num `p` com `class` `field-hint ai-login-own-note` (sem o literal `"chatgpt"` na função).
- Passo 2 de `howToConnectSteps`: "entrar na conta: ChatGPT só pelo botão Entrar no app (o login do Codex no terminal não vale); Claude pelo botão Entrar, se a opção estiver ligada, ou pelo Claude Code no PC;"
- `sw.js`: `cras-atas-shell-v44`.

**I2, `ai-text.js`** (spec D15.7):

- `claude.extraData`: "Junto vão dados que o programa do Claude anexa sozinho: o e-mail da sua conta, o caminho de uma pasta temporária deste PC (com o seu nome de usuário do Windows), o sistema e o terminal usados, a data e identificadores da conta, do aparelho e da sessão."
- `chatgpt.extraData`: "Junto vão dados que o programa do ChatGPT (Codex) anexa sozinho: identificadores da sua conta, desta instalação e da conversa, o nome deste app e a versão do Windows. Nenhum arquivo nem caminho deste PC vai junto."
- `chatgpt.noTools`: "O ChatGPT recebe o pedido sem ferramentas: não executa comandos nem lê arquivos deste PC. Se o app não conseguir confirmar isso, não gera a ata."
- `AI_SETTINGS_TEXT.consentRenewal`: "O aviso da IA mudou. Leia o novo aviso e ligue de novo."

**I3, guias** (conteúdo obrigatório; redação do Dev, sem perder item):

- `ATA-COM-IA.md`: a seção "Risco a mais no ChatGPT: o modelo recebe ferramentas" vira "ChatGPT sem ferramentas" (pasta e login próprios do app; versão exata `0.180.0`; sem confirmação não gera; servidor real ainda não conferido, #273) e os quatro links para ela são atualizados; sai a linha do `AGENTS.md`; os dados anexados passam a ser os de D15.7; "O aviso diz" ganha os itens novos; todo `codex logout` passa a dizer que **não** desconecta o app (desconectar: desligar e apagar a pasta própria, ou encerrar as sessões na conta ChatGPT); os roteiros que usam `codex login` passam a usar o botão do app (a frase com `codex login status` fica, dizendo que ela não mostra o login do app); o roteiro de `scripts/verify_chatgpt_isolation.py` entra.
- `PRIVACY.md`: os mesmos pontos nos parágrafos de dados anexados, risco do ChatGPT e **Como desligar**.
- `test_ai_docs.py`: acrescenta as frases obrigatórias dos itens acima; nenhuma frase obrigatória de hoje sai.

**I4, guias:** em "Modelo da ata", o ChatGPT passa a ter a mesma escolha do Claude (**Padrão da conta**; lista fixa da versão; nome que a conta não oferece falha sem troca automática).

### 12.6 Testes que provam

#### Dublê (`tests/fixtures/fake_ai_cli.py`, I1)

- `_kind`: `app-server` com `features.shell_tool=false` no argv → `"app_thread"`; senão `"app_server"` (login), como hoje.
- `app_thread` grava a entrada de sempre no registro principal e as mensagens recebidas em `record.thread.jsonl` (`FakeCli.thread_messages()`), para os testes de login continuarem vendo só os 4 métodos.
- No `turn/start`, grava também uma entrada `call` (`argv`, `env`, `cwd`, `stdin` = texto enviado, `schema` = `outputSchema` em JSON). Assim, uma geração é `["version", "status", "app_thread", "call"]` e uma verificação, as três primeiras.
- Cenário `thread` (todos opcionais): `start` (campos que sobrepõem a resposta padrão), `error` (mensagem de erro no `thread/start`), `events` (itens escritos antes do fim: objeto vira uma linha JSON; texto é escrito como está, sem quebra de linha acrescentada), `answer` (texto do `agentMessage`), `error_turn` (turno `failed`), `eof` (o processo sai depois de `events`, sem `turn/completed`), `hang`, `no_read` (para de ler depois do `thread/start`), `delay`, `gate`, `ready_file`, `pid_file` (como no `call`).
- Resposta padrão do `thread/start`: `{"thread": {"id": "thread-1"}, "model": "modelo-ficticio", "modelProvider": "openai", "approvalPolicy": "never", "sandbox": {"type": "readOnly", "networkAccess": false}, "isolatedDynamicTools": true, "instructionSources": []}`.
- Ajudantes `thread_ok(answer)` e `thread_failed(message)`.

#### Ambiente de teste (I1)

- `conftest.py`, fixture `_isolated_env`: `LOCALAPPDATA` e `PROGRAMDATA` viram pastas em `tmp_path` e `cras-atas/chatgpt-codex-home` já é criada (os testes de estado antigo a apagam).
- `browser_harness.py`: lê o `LOCALAPPDATA` real **na importação** do módulo, para continuar achando o navegador.

#### Mudanças em testes existentes, lista fechada

| Fatia | Arquivo | Mudança |
| --- | --- | --- |
| I1 | `test_ai_connector.py` | Por função, na tabela seguinte |
| I1 | `test_ai_login.py` | `_codex_call`, `GOOD_CALL` e `LIMITED_CALL` viram `thread_ok` e `thread_failed` |
| I1 | `test_ai_routes.py` | `test_other_cli_version_makes_zero_model_calls` (l.1034-1179): o cenário do Codex usa `thread` |
| I1 | `test_ai_model_choice.py` | Dublê do Codex usa `thread`; `test_chatgpt_argv_and_env_unchanged_with_choice_row` (l.516-535) compara `SERVER_ARGS` e o ambiente com `CODEX_HOME` |
| I1 | `test_ai_minutes_e2e.py` | `_codex_lines`, `_fake_cli` e `_connector` (l.121-177) usam `thread` e `0.180.0`; nas verificações do ChatGPT (`test_status_flow_for_both_providers`, l.428, e l.821) os tipos passam a incluir `"app_thread"` quando o login vale |
| I1 | `test_run_minutes_eval.py` | `test_system_environment_reads_version_and_status_without_login` (l.2075-2106): tipos incluem `"app_thread"`; `0.180.0`: `CONNECTED` e `EXIT_OK`; `0.200.0`: `CLI_UNSUPPORTED` com as duas opções, `EXIT_ERROR` e o texto novo |
| I1 | `test_frontend_ai_only.py` (l.94-97) | Passo 2 novo |
| I1 | `test_frontend_ai_settings.py` | Só acrescenta os textos por provedor e a nota do login |
| I1, I2 | `test_frontend_shell_cache.py` | `v44`; depois `v45` |
| I2 | arquivos da I2 em §12.2 | Literais `2026-12`/`2026-12-exp` viram os novos, **menos** nos testes que provam a recusa da versão antiga |
| I2 | `test_ai_routes.py` (`STATE_KEYS`), `test_ai_minutes_e2e.py` (l.393-401) | Chave `consent_renewal` |
| I2 | `test_frontend_ai_settings.py` | N1a e N1b na lista de itens; dois hashes novos |
| I3 | `test_ai_docs.py` | Só acrescenta |
| I4 | `test_ai_model_db.py` | `test_model_options_pinned_to_exact_version` (l.48): a lista do ChatGPT deixa de ser vazia |
| I4 | `test_ai_model_choice.py` | `test_chatgpt_argv_and_env_unchanged_with_choice_row` (l.516-535): a escolha salva passa a ser um nome da lista (`"opus"` não está) e aparece em `model` no `thread/start`, e o `PUT` com `"opus"` passa de `409 ai_not_available` a `400 ai_model_invalid`; `test_put_model_refusals_in_order_without_echo` (l.254): o nome isca do ChatGPT passa de `409 ai_not_available` a `400 ai_model_invalid` |

**`test_ai_connector.py` (I1), por função** (linhas da base):

| Função | Mudança |
| --- | --- |
| `_codex_lines`, `_agent_message`, `_codex_expected`, import `codex_call_args` | Saem ou viram `thread_ok` e `thread_failed` |
| `_fake` (l.72) | Versão padrão `codex-cli 0.180.0`; cenários do ChatGPT em `thread` |
| `test_saved_cli_messages_map_to_codes` (l.149) | Casos do ChatGPT em `error_turn`, evento `error` ou `eof`; o caso só de `stderr` passa a `error_turn`; "exit 0 sem mensagem" vira resposta vazia (`invalid_output`) |
| `test_success_returns_only_the_answer` (l.233) | Cenário `thread` |
| `test_answer_with_nonzero_exit_is_not_success` (l.284) | Parte do ChatGPT: `eof` sem `turn/completed` → `unavailable` |
| `test_connector_error_has_no_payload` (l.298) | Cenários em `thread`; a isca da reunião continua conferida no `stdin` do `call` |
| `test_codex_command_is_exact` (l.471) | Trocado pela lista fechada da thread |
| `test_input_goes_only_by_stdin` (l.530), `test_login_and_logout_are_never_run` (l.725), `test_preflight_runs_inside_every_call` (l.793) | Cenários do ChatGPT em `thread` |
| `test_child_env_is_allow_list` (l.580) | O ChatGPT passa a ter `CODEX_HOME` = pasta própria; `FIXED_ENV["chatgpt"]` continua vazio |
| `test_codex_tool_event_kills_process` (l.622-676), `test_cancel_and_timeout_win_over_partial_codex_line` (l.679) | Passam ao protocolo da thread (`events`) |
| `test_untested_version_is_unsupported` (l.844) | Parte do ChatGPT: fora de `0.180.0`, `cli_unsupported` mesmo com `allow_untested_version`; em `0.180.0`, `connected` |
| `test_check_returns_codes` (l.888), `test_experimental_version_must_match_exactly` (l.986), `test_instruction_change_after_preflight_blocks_send` (l.1011) | Casos do ChatGPT em `thread` |

Teste que não está nas tabelas e quebrar: parar e avisar o Arquiteto.

#### Por requisito

| RF / CA | Prova (`tests/unit/test_ai_chatgpt_isolation.py`, salvo indicação) | Esperado |
| --- | --- | --- |
| RF-23, CA-ATA-53 | `test_server_args_and_thread_params_are_the_closed_list`, `test_every_call_uses_the_app_folder`, `test_no_call_uses_exec` | argv e parâmetros iguais à §12.4.2; `CODEX_HOME` = pasta própria em toda chamada, com outro `CODEX_HOME` no ambiente; o dublê recebe só os 4 métodos |
| RF-24, CA-ATA-54 | `test_fail_closed_when_not_confirmed` (cada campo e erro no `thread/start`), `test_fail_closed_on_other_version` (`0.179.0`, `0.181.0`, perfil `ready`, `allow_untested`), `test_fail_closed_on_config_files` (os 4 arquivos, com `PROGRAMDATA` fictício), `test_fail_closed_without_localappdata`, `test_meeting_keeps_transcript_when_not_isolated` | nenhum `turn/start`; `cli_unsupported` em **Verificar** e na geração; reunião `completed` com a transcrição e o motivo |
| D15.5, CA-ATA-55 | `test_anything_off_the_allow_list_is_refused` (item de ferramenta, item bruto de chamada, evento desconhecido, `model/rerouted`, pedido do servidor) | `refused`, transcrição salva, nenhum processo vivo |
| D15.3 | `test_deadline_when_child_stops_reading` (texto de 1 MB, `no_read`), `test_cancel_during_turn`, `test_output_over_limit` | `timeout`; `AiCancelledError`; erro sem travar; nenhum processo vivo |
| RF-25, CA-ATA-56 | `test_stale_login_becomes_not_logged_in`, `test_login_uses_the_app_folder`, `test_fictitious_user_codex_is_untouched` | `GET /ai` com `not_logged_in` e `can_login`; login sem `ai_already_connected`; `~/.codex` fictício igual byte a byte |
| D15.8 | `test_frontend_ai_settings.py`, `test_frontend_ai_only.py` | textos da §12.5 |
| RF-23, CA-ATA-52 | `scripts/verify_chatgpt_isolation.py` (G4, fora do CI) | ver abaixo |
| RF-26, CA-ATA-57 (I2) | `test_frontend_ai_settings.py` (itens, hashes, `test_consent_renewal_message`); `test_ai_routes.py`: `test_old_notice_is_refused_after_the_new_one` (`PUT` com `2026-12` e `2026-12-exp`) e `test_saved_old_consent_turns_off_and_asks_renewal` | `409 ai_consent_required`; IA desligada, zero chamadas, `consent_renewal` certo e a mensagem em **Ajustes** |
| RF-12 (I3) | `test_ai_docs.py` | exit 0 |
| Modelo RF-01, 03, 05, 14; CA-MOD-01, 02 (I4) | `test_ai_model_choice.py`: `test_chatgpt_default_sends_no_model` e `test_chatgpt_chosen_model_goes_in_thread_start` (cada um dos 12 no `thread/start`, nunca no argv; `model_requested` e `model_reported`) | exit 0 |
| Modelo RF-02, 04; CA-MOD-08 (I4) | `test_ai_model_choice.py::test_chatgpt_hostile_and_unknown_names_are_refused`: `gpt-daybreak-x`, `codex-auto-review`, `-x`, com espaço, com quebra de linha, 65 caracteres, fora da versão exata | recusados; lista vazia fora da versão |
| Modelo RF-07, 08; CA-MOD-04 (I4) | `test_ai_model_choice.py::test_chatgpt_model_unavailable_signals`: aviso de modelo, `model/rerouted`, turno com falha, escolha salva fora da lista | tabela da spec; uma chamada; escolha mantida; ata anterior intacta |
| Modelo RF-09, 10; CA-MOD-06, 07 (I4) | `test_ai_model_choice.py`: `test_chatgpt_put_model_permission_matrix` e `test_chatgpt_env_model_wins_and_put_is_refused` (`CRAS_AI_CHATGPT_MODEL` preenchida) | mesmas recusas do Claude; `ai_managed_by_env` |

#### Roteiro do G4 (`scripts/verify_chatgpt_isolation.py`)

Usa o Codex `0.180.0` instalado (ou `--codex <caminho>`) e o código de produção do app. Nunca usa `CODEX_HOME`, conta ou rede reais.

1. Cria pastas temporárias para `LOCALAPPDATA`, `APPDATA`, `USERPROFILE` e `PROGRAMDATA`. Na pasta própria: `auth.json` **fictício** (JWT sem assinatura), `AGENTS.md`, `AGENTS.override.md` e uma *skill*, cada um com uma marca.
2. Sobe um servidor em `127.0.0.1` que responde `GET */models` (catálogo de `codex debug models --bundled`, rodado com o `CODEX_HOME` temporário, mais um nome fictício de conta) e `POST */responses` (SSE com a ata fictícia).
3. Ambiente: `child_env` do app, proxy morto (`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` = `http://127.0.0.1:9`), `NO_PROXY=127.0.0.1,localhost` e `CODEX_REFRESH_TOKEN_URL_OVERRIDE` no servidor falso.
4. Acrescenta a `codex_thread.SERVER_ARGS`, só no roteiro: `-c openai_base_url=...`, `-c chatgpt_base_url=...`, `-c features.enable_request_compression=false` e `-c otel.metrics_exporter="none"`.
5. Roda `codex_thread.generate` no padrão e em cada nome de `MODEL_OPTIONS.get(("chatgpt", "0.180.0"), ())` (na I1 só o padrão; depois da I4, os 12).
6. Reprova se, em qualquer um: não houver exatamente 1 pedido; `len(tools)` mais os `tools` de cada item de `input` for maior que zero; aparecer uma marca, o caminho temporário ou o `USERNAME` no corpo ou nos cabeçalhos; ou a chamada não terminar bem.

Saída: uma linha por modelo, sem corpo de pedido. `0` passa, `1` reprova, `2` sem Codex `0.180.0`. Rodado pela QA no G4 (ou pelo Dev-1 com saída colada no PR).

### 12.7 Comandos

- I1: `uv run --locked pytest tests/unit/test_ai_chatgpt_isolation.py tests/unit/test_ai_connector.py tests/unit/test_ai_login.py tests/unit/test_ai_routes.py tests/unit/test_ai_model_choice.py tests/unit/test_run_minutes_eval.py tests/unit/test_frontend_ai_settings.py tests/unit/test_frontend_ai_only.py tests/unit/test_frontend_shell_cache.py tests/integration/test_ai_minutes_e2e.py -v` e `uv run --locked python scripts/verify_chatgpt_isolation.py`.
- I2: `uv run --locked pytest tests/unit/test_ai_contracts.py tests/unit/test_ai_routes.py tests/unit/test_ai_runtime.py tests/unit/test_ai_minutes_flow.py tests/unit/test_ai_model_choice.py tests/unit/test_ai_only_minutes.py tests/unit/test_frontend_ai_settings.py tests/unit/test_frontend_shell_cache.py tests/integration -m "not ml_e2e" -v`.
- I3: `uv run --locked pytest tests/unit/test_ai_docs.py -v`.
- I4: `uv run --locked pytest tests/unit/test_ai_chatgpt_isolation.py tests/unit/test_ai_model_choice.py tests/unit/test_ai_model_db.py tests/unit/test_ai_docs.py -v` e o roteiro do G4 de novo.
- Antes de cada PR e antes do G4 (CI completo): `uv run ruff check backend tests`, `uv run --locked pytest tests/unit tests/integration -m "not ml_e2e" -v`, `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all` e `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1`. Esperado: exit 0.

**Conferência manual** (só `@afcc2000`, [#273](https://github.com/afcc2000/cras-atas/issues/273), reunião fictícia): entrar pelo app (PC ou celular), **Verificar**, **Ligar**, **Testar**, gerar uma ata e, depois da I4, gerar com um modelo escolhido. Conferir também que o login não deixou `config.toml` na pasta própria (se deixou, o app recusa e o plano volta ao Arquiteto). Sem registrar conta, código, token ou lista de modelos.

### 12.8 Fatias

| fatia | arquivos | depende de | risco | perfil do Dev |
| --- | --- | --- | --- | --- |
| `I1` ChatGPT sem ferramentas | §12.2 I1 | base `304d07d` | alto | sênior (Dev-1) |
| `I2` aviso e novo aceite | §12.2 I2 | I1 | alto | sênior (Dev-1) |
| `I3` guias | §12.2 I3 | I1 | baixo | padrão (Dev-2) |
| `I4` lista de modelos do ChatGPT | §12.2 I4 | I1, I2 e I3 | alto | sênior (Dev-1) |

Levas: `I-1` = I1; `I-2` = I2 e I3 (sem arquivo em comum); `I-3` = I4.

### 12.9 Riscos e alternativas

**Passo mais arriscado:** o laço de `codex_thread`. É ele que impede o envio sem isolamento e que precisa encerrar o processo em qualquer situação fora da lista.

| Risco | Mitigação |
| --- | --- |
| O servidor real recusar o login, a thread isolada ou a lista | Falha fechada; conferência do dono (#273) antes de confiar; voltar pela §12.10 |
| Um evento benigno fora da lista (por exemplo `skills/changed`) derrubar toda ata com `refused` | Aparece no teste do dono; corrigir é uma linha, com revisão |
| A API experimental mudar numa versão nova | Versão exata; qualquer outra vira `cli_unsupported` |
| O login gravar `config.toml` na pasta e o app se recusar | Na sonda não gravou; conferência do dono |
| `thread/start` real demorar mais que os 10 s de **Verificar** | `timeout` não é salvo como estado; ajustar o prazo em PR próprio |
| Teste usar o login real de quem roda | Regra do `CODEX_HOME`, `conftest.py` e CA-ATA-53 |
| Texto grande estourar o limite de saída | Eventos parciais desligados e limite proporcional |

| Alternativa não escolhida | Por quê |
| --- | --- |
| `codex exec` com catálogo sem ferramentas (caminho B) | Não há como confirmar o isolamento antes de enviar e depende de formato interno ([ADR-0025](../../Docs/adr/0025-chatgpt-em-thread-isolada-do-app-server.md)) |
| Manter `exec` como reserva | Volta silenciosa ao modo com ferramentas |
| Reaproveitar o login do `~/.codex` | Traz o `config.toml` e o `AGENTS.md` do usuário |
| Proxy local que remove `tools` | O app passaria a ver o token |

### 12.10 Rollback

- **Numa instalação, sem mexer no código:** **Desligar** na tela, ou `CRAS_AI_EXPERIMENTAL=false` no `.env` e reiniciar.
- **Código, na sandbox, na ordem inversa:** `git revert -m 1 --no-edit <merge da I4>`, depois I3, I2 e I1. Reverter só a I4 tira a lista e mantém o isolamento; escolha salva fica no banco e é ignorada.
- **Pasta do login, se quiser apagar:** `Remove-Item -Recurse -Force "$env:LOCALAPPDATA\cras-atas\chatgpt-codex-home"`.
- Reverter a I2 volta a versão do aceite: quem aceitou a nova precisa aceitar de novo. Reverter a I1 **traz de volta o risco da ADR-0024** (ChatGPT com ferramentas) e o login do Codex do usuário. Sem banco para desfazer.
