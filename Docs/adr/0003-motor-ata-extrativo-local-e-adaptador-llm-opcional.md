# ADR-0003: Motor de Geração de Ata Extrativo Local (`local_extractive`) com Adaptador LLM Opcional Anti-Alucinação

- **Status:** Proposto (Gate G2 — `mvp-cras-atas`)
- **Data:** 2026-12-14
- **Complementada por:** [ADR-0013](0013-motor-real-da-ata-configuracao-em-runtime-e-fallback.md) (motores `claude` e `chatgpt`, configuração em runtime e fallback; o restante desta ADR continua valendo)
- **Revista por:** [ADR-0021](0021-a-ata-so-e-gerada-com-ia.md) (30/12/2026): o motor local deixa de gerar ata para o usuário; o restante continua valendo
- **Contexto:** `intent/mvp-cras-atas/spec.md` · Issue [#1](https://github.com/afcc2000/cras-atas/issues/1)

## Contexto

O `intent.md` exige gerar automaticamente uma ata estruturada em PT-BR com 5 seções obrigatórias (`RF-07`) e **fidelidade factual estrita** (`RNF-07`: zero fatos, nomes, prazos ou decisões inventados; declarar `"Nenhuma registrada na transcrição"` quando ausentes), mantendo execução local no PC do usuário (onde `ollama` não está pré-instalado) e privacidade de reuniões confidenciais.

## Decisão

Implementar o serviço `backend/cras_atas/services/minutes.py` com arquitetura de provedor plugável e **dois modos**:

1. **Modo Padrão (`CRAS_MINUTES_PROVIDER=local_extractive` — 100% offline, determinístico e zero-alucinação):**
   - Constrói cabeçalho e lista de participantes diretamente dos metadados e da tabela `SPEAKERS`;
   - Gera o resumo executivo selecionando sentenças literais representativas dos turnos da transcrição (scoring determinístico por cobertura de tópicos/falantes e posição);
   - Identifica decisões e ações em PT-BR via regras lexicais explícitas de compromisso/decisão, extraindo texto literal, responsável (falante em 1ª pessoa ou participante nominalmente citado; caso contrário `"A definir"`), prazo/contexto apenas se pronunciado e lista obrigatória `evidence_segment_ids`;
   - Quando nenhuma decisão ou ação for encontrada, preenche literalmente `"Nenhuma registrada na transcrição"`.
2. **Modo Opcional (`CRAS_MINUTES_PROVIDER=openai_compatible` via `.env` local não versionado):**
   - Compatível com **Ollama local** (`http://127.0.0.1:11434/v1`, 100% offline se o usuário instalar Ollama futuramente) ou endpoint OpenAI-compatible externo (exigindo opt-in explícito `CRAS_ALLOW_EXTERNAL_LLM=true` + aviso visível na UI quando apontar para fora de loopback).
   - **Guardrails obrigatórios anti-alucinação:** temperatura `0.0`, saída JSON validada por Pydantic, exigência de `evidence_segment_ids` existentes na transcrição para cada decisão/ação (itens sem evidência válida são rejeitados), e fallback automático para `local_extractive` em caso de timeout, indisponibilidade ou violação de schema.

## Alternativas descartadas

1. **Tornar Ollama + modelo 7B/8B obrigatório já na v1:**
   - *Motivo da rejeição:* Ollama não está instalado no Windows 11 de referência e exigiria baixar ~4–5 GB extras de modelo LLM além do ASR/diarização, além de não ser viável em CI gratuito do GitHub Actions e ainda demandar guardrails contra alucinação.
2. **Usar API de nuvem (OpenAI/Anthropic/Gemini) como único motor:**
   - *Motivo da rejeição:* viola o princípio de privacidade local por padrão (áudios/reuniões confidenciais sairiam do PC do usuário) e introduz dependência obrigatória de chave paga em um repositório público.

## Consequências

- **Positivas:** funciona 100% offline fora da caixa após o bootstrap; zero custo recorrente; cumpre `RNF-07` e `CA-04` por construção com rastreabilidade por segmento; 100% determinístico em testes automatizados; pronto para evoluir para síntese generativa local (Ollama) ou híbrida sem mudar a API nem o schema da ata.
- **Negativas / Trade-offs:** a prosa do modo `local_extractive` é mais literal/extrativa do que uma redação de LLM de grande porte (mitigado pela revisão/edição rápida na UI prevista no `RF-08` e pela possibilidade de ativar Ollama local via `.env` quando desejado).
