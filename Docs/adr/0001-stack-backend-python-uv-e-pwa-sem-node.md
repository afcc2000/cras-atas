# ADR-0001: Stack Backend Python 3.12 gerenciado por `uv` e Frontend PWA sem Node.js

- **Status:** Proposto (Gate G2 — `mvp-cras-atas`)
- **Data:** 2026-12-14
- **Contexto:** `intent/mvp-cras-atas/spec.md` · Issue [#1](https://github.com/afcc2000/cras-atas/issues/1)

## Contexto

O backend do Cras Atas executará localmente em Windows 11 (Intel Core Ultra 9 288V, 32 GB RAM, Intel Arc 140V, sem GPU NVIDIA). Na máquina de referência atualmente existem PowerShell 5.1, Git, `gh`, `winget`, `.NET Runtime` (sem `.NET SDK`) e `tailscale`; **não** há Python real, Node.js, Docker, WSL nem `ffmpeg` instalados.

Precisamos de um stack que:
1. Permita instalar e reproduzir todo o ambiente em um comando no Windows 11 sem privilégios de administrador nem compilação nativa complexa;
2. Tenha ecossistema maduro para ASR em PT-BR e diarização open-source em CPU;
3. Sirva um PWA mobile-first confiável na mesma origem (evitando CORS e múltiplas portas no túnel HTTPS).

## Decisão

1. **Backend em Python 3.12 + FastAPI + Uvicorn + SQLite**, gerenciado por **`uv` (Astral)** portátil (`scripts/bootstrap.ps1` instala `uv` via `winget` ou download portátil em `.tools/uv/`, provisiona Python 3.12 gerenciado via `uv python install 3.12` evitando o alias da Microsoft Store, e sincroniza `.venv` via `uv sync` com `uv.lock`).
2. **Frontend PWA em HTML5 semântico + CSS3 (tokens Cras) + Vanilla JS (ESM)**, servido diretamente pelo FastAPI (`StaticFiles`) na mesma origem (`127.0.0.1:8420`), sem Node.js, npm ou bundler.

## Alternativas descartadas

1. **Backend em C# / .NET:**
   - *Motivo da rejeição:* a máquina possui apenas `.NET Runtime` (sem SDK para compilar), e a integração com `faster-whisper` (CTranslate2), `sherpa-onnx` (ONNX Runtime) e `imageio-ffmpeg` (binário FFmpeg estático em wheel PyPI compatível com Smart App Control) é substancialmente mais madura e direta em Python com wheels Windows x64 pré-compilados.
2. **Backend em Docker / WSL2:**
   - *Motivo da rejeição:* nem Docker nem WSL estão instalados no host local; exigir virtualização adicionaria atrito operacional alto, overhead de RAM e requisitos de privilégio de administrador no Windows.
3. **Frontend em React / Vite / Next.js:**
   - *Motivo da rejeição:* exigiria instalar Node.js + pipeline de build adicional para uma interface mobile-first focada em 3 telas (captura/upload, detalhe/revisão de ata e histórico), aumentando complexidade de manutenção e duplicando servidores no desenvolvimento.

## Consequências

- **Positivas:** bootstrap 100% reproduzível com único binário `uv` (~30 MB); zero dependência de Node.js, Docker, WSL ou `ffmpeg.exe` no PATH; mesma origem para API + PWA + Service Worker; execução idêntica no PC Windows 11 e no GitHub Actions (`astral-sh/setup-uv`).
- **Negativas / Trade-offs:** componentes de UI são construídos com helpers DOM em Vanilla JS em vez de JSX (mitigado por arquitetura modular limpa em `frontend/js/` e proibição estrita de `innerHTML`, o que também elimina vetores de XSS).
