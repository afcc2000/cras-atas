# ADR-0005: Persistência Local SQLite (`WAL` + `secure_delete`), Exclusão LGPD e Prontidão Google Play Store (TWA)

- **Status:** Proposto (Gate G2 — `mvp-cras-atas`)
- **Data:** 2026-12-14
- **Contexto:** `intent/mvp-cras-atas/spec.md` · Issue [#1](https://github.com/afcc2000/cras-atas/issues/1)

## Contexto

O Cras Atas lida com gravações de voz humana e discussões confidenciais de negócios em um projeto hospedado em repositório público (`afcc2000/cras-atas`). O `intent.md` exige:
- Persistência local confiável de reuniões, falantes, transcrições e atas editáveis (`RF-04`, `RF-06`, `RF-08`, `RF-10`);
- **Exclusão definitiva** que apague 100% dos artefatos locais (`RF-10` / `CA-06`);
- Zero vazamento de dados pessoais ou binários no Git (`RNF-06`);
- Caminho limpo para empacotamento e publicação futura na **Google Play Store** (`RNF-03`).

## Decisão

1. **Armazenamento 100% concentrado em `./data/` (ignorado pelo `.gitignore`):**
   - Metadados, falantes, segmentos, atas e jobs em **SQLite** (`./data/db/cras_atas.sqlite3`) com `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL` (leitura concorrente durante processamento do worker) e **`PRAGMA secure_delete = ON`** (sobrescreve páginas apagadas com zeros para evitar resíduos forenses no arquivo do banco após exclusão LGPD).
   - Áudios brutos em `./data/audio/<meeting_id>/<uuid>.<ext>` (UUID gerado no servidor, nunca usando o nome de arquivo enviado pelo cliente).
2. **Protocolo de exclusão definitiva (`DELETE /api/v1/meetings/{id}`):**
   - Marca/cancela eventual job ativo; remove recursivamente o diretório `./data/audio/<meeting_id>/`; executa `DELETE FROM meetings WHERE id = ?` (cascata apaga `speakers`, `segments`, `minutes` e `processing_jobs` com `secure_delete=ON`); e registra apenas evento mínimo de auditoria sem PII (`meeting_deleted`, `meeting_id`, timestamp).
3. **Estratégia PWA → Google Play Store via TWA (Trusted Web Activity / Bubblewrap):**
   - `frontend/manifest.webmanifest` completo (`standalone`, ícones `192×192`, `512×512` e `maskable`), tela acessível de **Privacidade e Dados Locais** (compatível com *Data Safety* do Google Play Console), aviso prévio de microfone (`RF-01`) e suporte a `/.well-known/assetlinks.json` via arquivo local opcional fora do Git para futura assinatura APK/AAB.
   - **Regra LGPD no Service Worker (`frontend/sw.js`):** o Service Worker faz cache **exclusivamente** do App Shell estático (`index.html`, CSS, JS, ícones) e **nunca** armazena respostas de `/api/v1/*`, áudios ou atas no Cache Storage — garantindo que uma reunião excluída no backend não permaneça em cache no celular.

## Alternativas descartadas

1. **Armazenar reuniões apenas em arquivos JSON individuais em disco:**
   - *Motivo da rejeição:* difícil garantir atomicidade na renomeação global (`RF-06`), busca rápida no histórico (`RF-10`) e concorrência segura entre o worker de transcrição e requisições HTTP da UI.
2. **Banco externo (PostgreSQL / MongoDB):**
   - *Motivo da rejeição:* exigiria serviço extra ou Docker no Windows 11 do usuário, contrariando a simplicidade operacional local da v1.
3. **App Android nativo (Kotlin) ou Flutter separado já na v1:**
   - *Motivo da rejeição:* duplicaria esforço de desenvolvimento e manutenção (além de exigir Android SDK/Gradle na máquina local) quando TWA sobre PWA mobile-first entrega experiência instalável imediata em Android/iOS na v1 e caminho direto para a Play Store no pós-MVP.

## Consequências

- **Positivas:** zero dependências de banco externo (SQLite embutido no Python); atomicidade transacional + `secure_delete=ON`; exclusão LGPD completa e verificável por teste automatizado; PWA instalável hoje e pronto para empacotamento TWA na Play Store sem reescrever o frontend.
- **Negativas / Trade-offs:** como o Service Worker não faz cache de dados da API, consultar reuniões antigas exige conexão com o PC local (alinhado ao escopo v1 e mais seguro sob LGPD).
