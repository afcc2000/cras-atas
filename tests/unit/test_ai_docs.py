"""Frases obrigatórias na documentação da ata com IA (D1; plan.md §4.9 e §5.4; RF-13; CA-ATA-13)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

GUIDE = "Docs/ATA-COM-IA.md"
PRIVACY = "Docs/PRIVACY.md"
README = "README.md"
ACCESS = "Docs/ACESSO-MOBILE.md"

PROVIDERS = {
    "claude": {
        "name": "Claude",
        "company": "Anthropic",
        "policy": "https://www.anthropic.com/legal/privacy",
        "training": "https://claude.ai/settings/data-privacy-controls",
    },
    "chatgpt": {
        "name": "ChatGPT",
        "company": "OpenAI",
        "policy": "https://openai.com/policies/privacy-policy/",
        "training": (
            "https://help.openai.com/en/articles/"
            "5722486-how-your-data-is-used-to-improve-model-performance"
        ),
    },
}
CHATGPT_TRAINING_PATH = "Settings > Data controls > Improve the model for everyone"

# N3, N4 e N6 de §4.9: valem nos três documentos.
EVERYWHERE = (
    "O áudio nunca sai do PC.",
    "Uso pessoal, só neste PC e com a sua própria conta. "
    "O provedor pode limitar ou recusar este uso.",
    "Desligar não recolhe o que já foi enviado.",
)
# N5 e N7: no guia e na política.
NOTICE = (
    "Celulares pareados também usam a sua conta. Pareie só aparelhos seus.",
    "A sua conta é pessoal. Se a opção de treino estiver ligada, o texto da reunião pode treinar "
    "modelos. Confira antes de ligar.",
)
# Exceção ao que não é enviado: o título padrão leva data e hora (review da D1).
TITLE_EXCEPTION = (
    "Se a reunião ficar sem título, o app usa `Reunião de <data e hora>` como título, "
    "e o título é enviado. Em arquivo importado, a data e a hora do título são as do envio, "
    "não as da reunião."
)
# N9, N10, T2 e T4: textos da tela, iguais nos dois provedores.
SCREEN = (
    "Conferi a opção de treino da minha conta",
    '"Agora não"',
    '"Ligar"',
    "`Gerada no PC`",
    "`, editada por você`",
    "Confira com a transcrição antes de compartilhar",
)


def _provider_statements(path: str, provider: dict[str, str]) -> list[str]:
    """N1, N2 e N8 (e T1, T2, D14, T5 no guia) com o nome ou a empresa do provedor."""
    name, company = provider["name"], provider["company"]
    statements = [
        "O texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC "
        f"e vão para a {company}.",
        f"[Política de privacidade da {company}]({provider['policy']})",
        f"({provider['training']})",
    ]
    if path == GUIDE:
        statements += [
            f"O texto desta reunião será enviado à {company} para escrever a ata",
            f"`Gerada por {name}`",
            f"A ata não foi gerada. O {name} não respondeu: <motivo>. A transcrição está salva.",
            f"Seu texto será substituído por uma ata nova do {name}. "
            "Se a IA falhar, seu texto fica como está.",
        ]
    return statements


def _required() -> dict[str, list[str]]:
    required: dict[str, list[str]] = {
        GUIDE: [*EVERYWHERE, *NOTICE, *SCREEN, CHATGPT_TRAINING_PATH, TITLE_EXCEPTION],
        PRIVACY: [*EVERYWHERE, *NOTICE, CHATGPT_TRAINING_PATH, TITLE_EXCEPTION],
        README: [*EVERYWHERE],
    }
    for provider in PROVIDERS.values():
        for path in (GUIDE, PRIVACY):
            required[path] += _provider_statements(path, provider)
    # Envio opcional, o que é enviado e como desligar.
    required[GUIDE] += [
        "A ata com IA é **opcional** e vem desligada.",
        "Toque em \"Desligar\".",
        'aba "Ajustes"',
        # Roteiro §5.4 e regras do isolamento (§4.10).
        *(f"### Passo {number}." for number in range(1, 11)),
        "Cada comando faz até 2 chamadas ao modelo",
        "**Reprovou: não repetir**, mesmo que só o primeiro teste tenha sido feito.",
        "isolation --provider claude --confirmo-uso-da-minha-conta",
        "isolation --provider chatgpt --confirmo-uso-da-minha-conta",
    ]
    required[PRIVACY] += [
        "O envio é **opcional** e vem desligado.",
        '**Como desligar:** toque em "Desligar" na aba "Ajustes"',
    ]
    required[README] += [
        "O envio é opcional e vem desligado.",
        "o texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC "
        "e vão para a Anthropic (Claude) ou para a OpenAI (ChatGPT).",
        '**Como desligar:** toque em "Desligar" na aba "Ajustes"',
        "(Docs/ATA-COM-IA.md)",
    ]
    return required


def _flat(text: str) -> str:
    # Quebra de linha e CRLF não mudam a frase.
    return " ".join(text.split())


def test_docs_have_required_statements() -> None:
    docs = {
        path: _flat((ROOT / path).read_text(encoding="utf-8"))
        for path in (GUIDE, PRIVACY, README)
    }

    missing = [
        f"{path}: {statement}"
        for path, statements in _required().items()
        for statement in statements
        if _flat(statement) not in docs[path]
    ]

    assert missing == []


def test_docs_do_not_promise_that_everything_stays_local() -> None:
    forbidden = re.compile(
        r"(sempre (é |são |fica |ficam )?(100% )?(local|no PC)|nada sai do (PC|computador)"
        r"|100% (local|offline)|aba \"?Configurações)",
        re.IGNORECASE,
    )

    found = [
        f"{path}: {match.group(0)}"
        for path in (GUIDE, PRIVACY, README)
        for match in forbidden.finditer(_flat((ROOT / path).read_text(encoding="utf-8")))
    ]

    assert found == []


def test_docs_describe_experimental_state() -> None:
    """D10 (X3; CA-ATA-18): o teste experimental nos três documentos, sem afirmar qualidade."""
    everywhere = (
        "Em teste — qualidade não avaliada",
        "`CRAS_AI_EXPERIMENTAL=true`",
        "`CRAS_AI_EXPERIMENTAL=false`",
        "`2.1.332`",
        "`0.180.0`",
        "`ready` continua exigindo a avaliação completa (D9)",
    )
    required = {
        GUIDE: [
            *everywhere,
            "## Teste experimental",
            "só a rodada 1",
            "10 de 10 respostas válidas",
            "As rodadas 2 e 3 foram dispensadas",
            "https://github.com/afcc2000/cras-atas/issues/105#issuecomment-8080600880",
            "Não foi medido",
            "Gerada por Claude (em teste — qualidade não avaliada)",
            "Gerada por ChatGPT (em teste — qualidade não avaliada)",
        ],
        PRIVACY: list(everywhere),
        README: list(everywhere),
    }
    for path, statements in required.items():
        text = _flat((ROOT / path).read_text(encoding="utf-8"))
        assert [item for item in statements if item not in text] == [], path
        # A `M1` troca a frase da situação oficial: o trecho novo não pode repeti-la.
        assert len(re.findall(r"ainda não foram avaliados", text.replace("**", ""))) <= 1, path


def test_docs_describe_phone_control() -> None:
    """D11 (R2; CA-ATA-26, CA-ATA-27): o controle pelo celular nos quatro documentos."""
    texts = {
        path: _flat((ROOT / path).read_text(encoding="utf-8"))
        for path in (GUIDE, ACCESS, PRIVACY, README)
    }
    guide = texts[GUIDE]
    assert "Ligar (só no PC)" not in guide
    assert "Ligar (no PC ou no celular pareado)" in guide
    for statement in (
        # Como ativar e como desligar o controle.
        "CRAS_AI_REMOTE_CONTROL=true",
        "CRAS_AI_REMOTE_CONTROL=false",
        # As seis condições, em palavras simples.
        "as seis condições",
        "Ativado no PC",
        "Sessão pareada",
        "CRAS_ACCESS_TOKEN",
        "HTTPS",
        "Mesma origem",
        "Sec-Fetch-Site: same-origin",
        "Cabeçalho próprio",
        "X-Cras-Local: 1",
        "Fora da internet pública",
        "Tailscale-Funnel-Request",
        # Os cinco motivos que a tela mostra.
        "Para ligar pelo celular, ative uma vez no PC (veja o guia) e reinicie o app.",
        "Configure o pareamento no PC para ligar pelo celular.",
        "Pela internet pública, só dá para desligar.",
        "Para ligar pelo celular, abra o app pelo endereço https do PC.",
        "Para ligar, abra o app direto pelo endereço do PC.",
        # Limite, origem do aceite e o que continua no PC.
        "Muitas ações seguidas. Espere um minuto e tente de novo.",
        "Ligada pelo celular em dd/mm às hh:mm",
        "continua exigindo o PC",
        "Celular perdido ou roubado",
        "Tire o celular do Tailscale",
        "Troque `CRAS_ACCESS_TOKEN` no `.env` do PC",
        # Roteiro manual da CA-ATA-27 (HTTPS pelo Serve e depois HTTP pela LAN).
        "Roteiro no celular real (CA-ATA-27)",
        "scripts/start-local.ps1 -ExposeTailscale",
        "reunião fictícia",
        "só em loopback",
        "scripts/start-local.ps1 -ExposeLan",
        "pareie de novo nesse endereço",
        "o cookie do endereço `https` não vale aqui",
        # O botão "Desligar" só aparece com provedor ativo: depois de desligar no
        # HTTPS, o roteiro manda religar no PC antes de conferir a tela na LAN.
        "toque em **Ligar**, marque a conferência da opção de treino e confirme em **Ligar**",
        "o botão **Desligar** no celular só aparece com um provedor ativo",
        "mantém **Desligar**",
        # O limite é só o cabeçalho do Funnel, não uma promessa de "só tailnet".
        "Outros túneis ou proxies montados pelo dono do PC não são detectados pelo app.",
        "mudar o provedor definido no `.env`",
    ):
        assert statement in guide, statement
    assert "só da tailnet privada" not in guide
    assert "nem de endereço público" not in guide
    script = guide[guide.index("Roteiro no celular real (CA-ATA-27)"):]
    script = script[:script.index("## Teste experimental")]
    assert (
        script.index("toque em **Desligar**")
        < script.index("toque em **Ligar**, marque a conferência da opção de treino")
        < script.index("scripts/start-local.ps1 -ExposeLan")
        < script.index("`https_required`")
        < script.index("mantém **Desligar**")
    )

    access = texts[ACCESS]
    for statement in ("HTTPS", "Tailscale Funnel", "recusado", "HTTP da rede local"):
        assert statement in access, statement
    assert "Outros túneis ou proxies" in access

    privacy = texts[PRIVACY]
    for statement in (
        "O aceite pode ser dado no celular pareado",
        "(`pc`/`paired`)",
        "consent_at",
        "Ligada pelo celular em dd/mm às hh:mm",
        "CRAS_AI_REMOTE_CONTROL=true",
        "Outros túneis ou proxies montados pelo dono do PC não são detectados pelo app.",
    ):
        assert statement in privacy, statement
    assert "dentro da tailnet privada" not in privacy

    readme = texts[README]
    assert readme.count("CRAS_AI_REMOTE_CONTROL") == 1
    assert "celular pareado" in readme.split("CRAS_AI_REMOTE_CONTROL")[1][:200]


def test_docs_describe_chatgpt_login() -> None:
    """D12 (L2; CA-ATA-28, CA-ATA-33, CA-ATA-34): login do ChatGPT, Claude remoto e roteiro."""
    texts = {
        path: _flat((ROOT / path).read_text(encoding="utf-8"))
        for path in (GUIDE, PRIVACY, README)
    }
    for path, text in texts.items():
        assert "não faz login" not in text, path

    guide = texts[GUIDE]
    for statement in (
        # Login do ChatGPT por código (ativar na segurança da conta).
        "**Entrar no ChatGPT**",
        "login por código",
        "segurança da conta do ChatGPT",
        "https://auth.openai.com/codex/device",
        "Digite este código só se você acabou de tocar em Entrar. Não envie a ninguém.",
        "Conta conectada. Falta ligar.",
        "Não deu para abrir o login. Confira se o login por código está ativado na "
        "segurança do ChatGPT.",
        "15 minutos",
        "a cada 3 segundos",
        "**Cancelar**",
        "código vale",
        # Roteiro do Claude por acesso remoto, marcado como não testado.
        "Claude por acesso remoto (não testado)",
        "não testado",
        "Área de Trabalho Remota",
        "Tailscale",
        "`claude auth login`",
        "**Verificar**",
        "senha do Windows controla o PC inteiro",
        # Roteiro da CA-ATA-34.
        "Roteiro no celular real (CA-ATA-34)",
        "codex login status",
        "reunião fictícia",
        "sem conta, código, endereço ou token",
    ):
        assert statement in guide, statement
    assert "O app não faz login" not in guide

    privacy = texts[PRIVACY]
    assert "o app inicia o login por código" in privacy
    assert "não vê nem guarda token" in privacy

    readme = texts[README]
    assert "login por código" in readme
    assert "não guarda token" in readme


def test_docs_describe_ai_only_minutes() -> None:
    """D14 (N2; RF-18, RF-19): sem IA conectada só há transcrição, sem motor local de reserva."""
    guide = _flat((ROOT / GUIDE).read_text(encoding="utf-8"))
    privacy = _flat((ROOT / PRIVACY).read_text(encoding="utf-8"))
    readme = _flat((ROOT / README).read_text(encoding="utf-8"))

    assert "Gerar com o motor local" not in guide
    assert "Sem ela, a ata é escrita no próprio PC" not in guide
    assert "A próxima ata é escrita no PC" not in guide
    assert "Sem ela, as reuniões ficam só com a transcrição, sem ata." in guide
    assert "As próximas reuniões ficam só com a transcrição, sem ata." in guide
    assert "A ata não foi gerada porque a IA foi desligada. A transcrição está salva." in guide
    assert "Transcrição pronta. A ata só é gerada com IA, e nenhuma está conectada." in guide
    assert "Sem IA conectada, o app gera apenas a transcrição, sem ata" in privacy
    assert "Sem IA conectada, o app faz apenas a transcrição, sem gerar ata" in readme
    assert "Sem IA conectada, as reuniões ficam só com a transcrição, sem ata." in readme


def test_docs_describe_claude_login_and_risk() -> None:
    """D13 (C2; RF-16, RF-17): chave, risco, versão e repasse sem guarda nos documentos."""
    guide = _flat((ROOT / GUIDE).read_text(encoding="utf-8"))
    privacy = _flat((ROOT / PRIVACY).read_text(encoding="utf-8"))
    readme = _flat((ROOT / README).read_text(encoding="utf-8"))

    for statement in (
        "Entrar no Claude pelo app (desligado, com risco)",
        "CRAS_AI_CLAUDE_LOGIN=true",
        "CRAS_AI_CLAUDE_LOGIN=false",
        "A Anthropic não permite que outro app abra este login. "
        "Sua conta pode ser bloqueada e você pode perder a assinatura.",
        "2.1.332",
        "login real do Claude pelo app ainda não foi testado",
        "Se continuar dizendo que a sessão expirou depois de entrar, "
        "toque em **Ligar** e depois em **Testar**",
        "Use só o link que o app mostrar. Não envie o código a ninguém.",
        "Cole aqui o código que a página mostrar",
        "Abrir a página da Anthropic",
        "Claude por acesso remoto (não testado)",
    ):
        assert statement in guide, statement

    assert "CRAS_AI_CLAUDE_LOGIN=false" in privacy
    assert "repassa o código de uso único, sem guardar" in privacy
    assert "não vê nem guarda token" in privacy
    assert "não foi testado" in privacy

    assert "CRAS_AI_CLAUDE_LOGIN=true" in readme
    assert "a Anthropic não permite e a conta pode ser bloqueada" in readme
    assert "não testado com conta real" in readme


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


def test_docs_describe_model_choice() -> None:
    """ADR-0022 (#263): onde escolher o modelo, o que fica gravado e o que não muda (RF-13)."""
    guide = _flat((ROOT / GUIDE).read_text(encoding="utf-8"))
    for phrase in (
        "## Modelo da ata",
        "Padrão da conta",
        "`opus`, `sonnet` e `haiku`",
        "CRAS_AI_CLAUDE_MODEL",
        "CRAS_AI_CHATGPT_MODEL",
        "O valor não aparece em Ajustes, erro nem log; a ata gerada registra o modelo pedido.",
        "O ChatGPT não tem escolha de modelo na tela.",
        "O app não troca de modelo sozinho",
        "Conferência no PC (PA-7)",
    ):
        assert phrase in guide, phrase
    privacy = _flat((ROOT / PRIVACY).read_text(encoding="utf-8"))
    for phrase in (
        "O nome do modelo fica guardado no banco local do PC",
        "o celular pareado com permissão de controle pode trocar o modelo",
    ):
        assert phrase in privacy, phrase
