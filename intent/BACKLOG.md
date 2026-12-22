# Backlog Priorizado (WSJF) — Cras Atas

Fórmula: `WSJF = (valor + urgência + redução de risco) / esforço`.
Sem estimativa formal do Arquiteto (G2), utiliza-se esforço `3 (est.)`.

| slug | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ata-confiavel | Onda 1 — Confiabilidade da ata extrativa e eliminação de bugs silenciosos (#28, #33, #30, #32) | 5 | 5 | 4 | 2 | 7.00 | release (G5) |
| hierarquia-ata-ui | Onda 2 — Hierarquia da ata no topo, padrões seguros e UI sem jargão ASR (#38, #45, #47, #42, #44, #29 parcial) | 5 | 4 | 4 | 2 | 6.50 | release (G5) |
| cohere-transcribe-asr | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR | 4 | 3 | 3 | 3 | 3.33 | release (G5) |
| acesso-mobile | Prontidão para uso mobile — UI responsiva, conexões celular ↔ PC local e guia de acesso pelo celular | 5 | 4 | 4 | 4 | 3.25 | release (G5) |
| mvp-cras-atas | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas | 5 | 4 | 4 | 4 | 3.25 | release (G5) |

> **Estado da `acesso-mobile` (Issue #51):** `G4` 100% concluído em `sandbox/acesso-mobile` (`f7eac9ce`), com as 7 fatias `M1`–`M6` + `M1b` entregues em 8 PRs de código (#58, #59, #63, #67, #68, #74, #78 e #81). Pacote de release `v0.2.3-acesso-mobile` em `release/acesso-mobile` → `sandbox/acesso-mobile` (PR draft), aguardando aprovação humana de `@afcc2000` (**G5**). A versão `v0.2.3-acesso-mobile` foi escolhida por ser o próximo slot livre da trilha `v0.2.x` (a `v0.2.2-hierarquia-ata-ui` está reservada pelo PR #82), sem colidir com `v0.1.0-mvp`, `v0.2.0-cohere-asr` nem `v0.2.1-ata-confiavel`.
>
> **Promoção:** antes de `acesso-mobile` na `main` precisam entrar o MVP (PR #16, único PR atual com base `main`) e o Cohere (merge do PR #49 na sandbox e novo PR `sandbox/cohere-transcribe-asr` → `main`); depois abre-se `sandbox/acesso-mobile` → `main`. Os PRs #66 (`ata-confiavel`) e #82 (`hierarquia-ata-ui`) são frentes irmãs também pendentes de G5; a integração com `hierarquia-ata-ui` tem conflitos de código previstos em `frontend/index.html`, `frontend/js/app.js`, `frontend/js/views.js` e `tests/integration/test_fullstack_e2e.py` (além de `Docs/STATE.md` e `intent/BACKLOG.md`; contra o pacote #82 também `CHANGELOG.md`), e ambas usam o cache `cras-atas-shell-v3` no Service Worker. Contra `ata-confiavel`, os conflitos ficam restritos à documentação (`Docs/STATE.md` e `intent/BACKLOG.md`; com o pacote #66 também `CHANGELOG.md`).

## Cobertura por item — `acesso-mobile` (Issue #51)

| Item | Entrega principal | Fatia / PR | Status |
| --- | --- | --- | --- |
| #38 | Ata entregável-primeiro na ordem real do DOM, selo `"Ata pronta"` e barra sticky com ações | `M3`/`M4` · [#59](https://github.com/afcc2000/cras-atas/pull/59), [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #39 | Medidor de nível de áudio (Web Audio API), alerta de silêncio e `"Descartar"` discreto | `M2`/`M3`/`M4` · [#58](https://github.com/afcc2000/cras-atas/pull/58), [#59](https://github.com/afcc2000/cras-atas/pull/59), [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #40 | Foco contrastante por superfície, alvos `>= 44 px` e `.check-row` acessível | `M3`/`M4` · [#59](https://github.com/afcc2000/cras-atas/pull/59), [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #41 | Upload próprio em PT-BR (`"Escolher arquivo de áudio"`, nome/tamanho, trocar/remover) | `M3`/`M4` · [#59](https://github.com/afcc2000/cras-atas/pull/59), [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #42 | Reprocessamento com padrão seguro (motor pronto pré-selecionado; aviso explícito de `~340 MB`) | `M4` · [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #43 | Estado offline acionável com `"Tentar de novo"` sem recarregar a página e `"Configurar conexão"` | `M2`/`M3`/`M4` · [#58](https://github.com/afcc2000/cras-atas/pull/58), [#59](https://github.com/afcc2000/cras-atas/pull/59), [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #44 | Ações destrutivas rebaixadas no Histórico, Processamento e Gravação | `M3`/`M4` · [#59](https://github.com/afcc2000/cras-atas/pull/59), [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #45 | `"Compartilhar"` primário no mobile e `"Baixar arquivo de texto"` em PT-BR claro | `M4` · [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #47 | Barra sticky de edição (`"Cancelar edição"` / `"Salvar ata"`) acessível sem rolar o formulário | `M3`/`M4` · [#59](https://github.com/afcc2000/cras-atas/pull/59), [#74](https://github.com/afcc2000/cras-atas/pull/74) | Concluído (`qa:pass`) |
| #51 (operação mobile) | Pareamento por ticket efêmero + QR local, CORS opt-in, rate limiting, `-ExposeLan`/Tailscale e guia `Docs/ACESSO-MOBILE.md` | `M1`/`M1b`/`M5`/`M6` · [#63](https://github.com/afcc2000/cras-atas/pull/63), [#68](https://github.com/afcc2000/cras-atas/pull/68), [#67](https://github.com/afcc2000/cras-atas/pull/67), [#81](https://github.com/afcc2000/cras-atas/pull/81), [#78](https://github.com/afcc2000/cras-atas/pull/78) | Concluído (`qa:pass`) |

**Pendências e riscos abertos (sem suavização):**

- **Nada foi testado em celular físico:** instalação do ícone/PWA, microfone real, cookies do Safari/iOS, LAN real e Tailscale real não foram exercitados; os comandos `tailscale serve` (inclusive `--https=443 --set-path=/ off`) não foram executados. A auditoria do `M4` foi em `openbot_browser` (`390×844` e `360×800`) com ASR roteirizado e dados sintéticos.
- **Nit em `frontend/js/app.js` (`ensurePaired`, ramo `quiet`):** resposta `401` no ramo `quiet` não zera `state.paired`.
- **Comentário `"sem token"` em `scripts/start-local.ps1:6`:** o modo loopback padrão usa `CRAS_ACCESS_TOKEN` do `.env` quando ele já existe; o comentário está desatualizado.
- **Cache `cras-atas-shell-v3`:** mesmo `CACHE_NAME` de `sandbox/hierarquia-ata-ui`; elevar para `cras-atas-shell-v4` na integração.
- **CI:** `.github/workflows/ci.yml` continua monitorando apenas `sandbox/mvp-cras-atas` e não roda nesta base sandbox; a evidência é a bateria local sobre `f7eac9ce` (`ruff`, `pytest -q` com `456 passed, 3 skipped`, `58 checks` de frontend estático e `verify-hygiene.ps1` limpo). Rollback documentado em `CHANGELOG.md`.
