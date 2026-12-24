# ADR-0015: Instalador por usuário com ambiente pronto

- **Status:** Proposto, adiado em 24/12/2026 com a onda `primeiro-uso` ([decisão](https://github.com/afcc2000/cras-atas/issues/154#issuecomment-8031764367)); rever na retomada
- **Data:** 2026-12-24
- **Contexto:** `intent/primeiro-uso/spec.md` · Issue [#154](https://github.com/afcc2000/cras-atas/issues/154) · Mantém a ADR-0001 e a ADR-0002

## Contexto

Hoje a instalação roda `scripts/bootstrap.ps1`: procura `uv`, tenta `winget`, instala Python e sincroniza dependências. O público da Onda 5 não usa terminal, pode não ter administrador e pode perder a conexão no meio.

Em teste com o Smart App Control ligado, executáveis novos e sem assinatura foram bloqueados, inclusive os que o `uv` cria em `.venv\Scripts`. Uma pasta com Python e dependências já prontos funcionou.

## Decisão

1. O instalador é feito com **Inno Setup**, versão fixada por SHA-256, em PT-BR.
2. Instala **por usuário**, sem elevação, em `%LOCALAPPDATA%\Programs\Cras Atas`.
3. O build monta o ambiente completo: `python-build-standalone` fixado e dependências de `uv.lock`, com hash, sem `venv` nem `pip`. No PC da pessoa não há resolução de dependências.
4. O app roda por `pythonw.exe -I -m …`, nunca por `Scripts\*.exe`.
5. O FFmpeg (GPLv3) não vai no instalador; vem no preparo, da origem pública.
6. Dados e modelos ficam fora da pasta do programa. Atualizar e reparar trocam só o programa.
7. O build tem um passo de assinatura desligado até a decisão de `@afcc2000`.

## Alternativas descartadas

1. **Rodar `uv sync` no PC:** precisa de rede, a retomada do `uv` não é documentada e os executáveis gerados são bloqueados pelo Smart App Control.
2. **WiX/MSI:** voltado a implantação administrada; mais complexo sem ganho para um usuário.
3. **NSIS:** atende, com mais script próprio para atualização, idioma e remoção.
4. **MSIX:** exige assinatura e isola a pasta de dados, removida com o app. Volta à mesa só se a loja entrar no escopo.
5. **PyInstaller ou similar:** gera executável novo, sem reputação, a cada versão.
6. **Python *embeddable* ou do python.org:** o primeiro não dá suporte a `pip`; o segundo altera o sistema da pessoa.
7. **Instalar por máquina:** pede administrador.

## Consequências

- **Positivas:** instala sem internet, igual em todo PC, e o reparo é reinstalar.
- **Negativas:** correção de segurança em Python, dependência ou DLL exige um instalador novo. O arquivo fica perto de 100 MB.
- **Limite:** sem assinatura, o Smart App Control ligado bloqueia o instalador. Esta ADR não resolve isso; ver D9 da spec.
- As DLLs `msvcp140*.dll` são levadas junto se o teste em Windows limpo mostrar que faltam. A licença de redistribuição precisa ser confirmada antes da distribuição pública.
- O caminho de desenvolvimento não muda.
