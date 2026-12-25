"""Integridade dos downloads (plano 4.4; CA-DIAR-03, RF-07): S1.

Sem rede: um `opener` falso entrega bytes de brinquedo no lugar do servidor.
"""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from scripts.diarization_eval import __main__ as cli
from scripts.diarization_eval import contracts, integrity

RELEASES = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
HF_C = (
    "https://huggingface.co/joosthel/Nemotron-3-Diarization-ONNX/resolve/"
    "4a911fc3ca821b76a99fffd5ce5135bd1efca540/"
)


class FakeServer:
    """Entrega um conteúdo fixo por URL e anota cada pedido."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files
        self.requests: list[urllib.request.Request] = []

    def __call__(self, request: urllib.request.Request, timeout: float) -> io.BytesIO:
        assert timeout > 0
        self.requests.append(request)
        return io.BytesIO(self.files[request.full_url])

    @property
    def urls(self) -> list[str]:
        return [request.full_url for request in self.requests]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_assets_urls_and_candidates_match_the_plan() -> None:
    assets = integrity.load_assets()
    by_id = {asset.id: asset for asset in assets}
    assert len(assets) == 15
    assert all("/download/v2.0.4/" not in asset.url for asset in assets)
    assert by_id["C-preprocessor"].filename == "preprocessor_core.onnx"
    assert by_id["voice-supertonic"].filename.endswith("2026-05-11.tar.bz2")
    assert by_id["voice-supertonic"].license == "OpenRAIL-M"
    assert by_id["voice-cadu"].candidate == "voz"
    assert by_id["check-wespeaker"].candidate == "checagem"


def file_asset(asset_id: str, url: str, data: bytes, **changes: Any) -> integrity.Asset:
    values: dict[str, Any] = {
        "id": asset_id,
        "candidate": "A",
        "url": url,
        "bytes": len(data),
        "sha256": sha256(data),
        "license": "MIT",
        "author_hash": False,
        "kind": "file",
        "area": "models",
    }
    values.update(changes)
    return integrity.Asset(**values)


def make_archive(path: Path, members: list[tuple[tarfile.TarInfo, bytes | None]]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:bz2") as archive:
        for info, data in members:
            archive.addfile(info, io.BytesIO(data) if data is not None else None)
    path.write_bytes(buffer.getvalue())
    return buffer.getvalue()


def regular(name: str, data: bytes) -> tuple[tarfile.TarInfo, bytes]:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    return info, data


def leftovers(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.rglob("*") if p.name.endswith(".part"))


def test_wrong_hash_stops_e0(study_cache: Path, tmp_path: Path) -> None:
    expected = b"modelo verdadeiro"
    first = file_asset("A-embedding", RELEASES + "x/primeiro.onnx", expected)
    second = file_asset("B-embedding", RELEASES + "x/segundo.onnx", b"outro")
    tampered = b"modelo adulterado"
    assert len(tampered) == len(expected)  # mesmo tamanho, hash diferente
    server = FakeServer({first.url: tampered, second.url: b"outro"})
    cache = contracts.open_cache()
    manifest = tmp_path / "R" / "manifesto.json"

    with pytest.raises(contracts.IntegrityError) as failure:
        integrity.prepare(cache, [first, second], manifest_path=manifest, opener=server)

    assert failure.value.exit_code == 3
    assert "A-embedding" in str(failure.value)
    assert server.urls == [first.url]  # sem nova tentativa e sem seguir para o próximo
    assert leftovers(study_cache) == []
    assert not integrity.asset_path(cache, first).exists()
    assert not manifest.exists()


def test_wrong_size_stops_e0_without_reading_everything(tmp_path: Path) -> None:
    asset = file_asset("C-constants", HF_C + "constants.npz", b"12345")
    server = FakeServer({asset.url: b"1234567890" * 1000})
    cache = contracts.open_cache()
    with pytest.raises(contracts.IntegrityError, match="tamanho"):
        integrity.prepare(cache, [asset], manifest_path=tmp_path / "m.json", opener=server)
    assert leftovers(cache.root) == []


def test_download_uses_part_file_generic_agent_and_writes_manifest(tmp_path: Path) -> None:
    data = b"pesos de brinquedo"
    asset = file_asset("A-embedding", RELEASES + "speaker-recongition-models/x.onnx", data)
    server = FakeServer({asset.url: data})
    cache = contracts.open_cache()
    manifest = tmp_path / "manifesto.json"

    records = integrity.prepare(cache, [asset], manifest_path=manifest, opener=server)

    target = integrity.asset_path(cache, asset)
    assert target == cache.sub("models") / "A-embedding" / "x.onnx"
    assert target.read_bytes() == data
    agent = server.requests[0].get_header("User-agent")
    assert agent == integrity.USER_AGENT
    assert "cras" not in agent.lower()
    assert "diar" not in agent.lower()
    document = json.loads(manifest.read_text(encoding="utf-8"))
    contracts.validate_result("manifesto", document)
    assert document["assets"] == records
    assert records[0]["sha256"] == sha256(data)
    # Segunda vez: o arquivo já está lá e confere; nada é baixado.
    integrity.prepare(cache, [asset], manifest_path=manifest, opener=server)
    assert len(server.requests) == 1


def test_first_hash_is_pinned_for_b(tmp_path: Path) -> None:
    original = b"titanet large de brinquedo"
    asset = file_asset(
        "B-embedding",
        RELEASES + "speaker-recongition-models/nemo_en_titanet_large.onnx",
        original,
        candidate="B",
        sha256=None,
        license="CC-BY-4.0",
    )
    manifest = tmp_path / "manifesto.json"
    server = FakeServer({asset.url: original})
    cache = contracts.open_cache()

    integrity.prepare(cache, [asset], manifest_path=manifest, opener=server)

    pinned = json.loads(manifest.read_text(encoding="utf-8"))["assets"][0]
    assert pinned["id"] == "B-embedding"
    assert pinned["sha256"] == sha256(original)
    assert pinned["author_hash"] is False

    # A segunda baixa (`prepare --verify-remote B`) só compara com o hash fixado.
    integrity.verify_remote(cache, [asset], "B", manifest_path=manifest, opener=server)
    assert leftovers(cache.root) == []
    server.files[asset.url] = b"titanet large trocado!!!!!"
    assert len(server.files[asset.url]) == len(original)
    with pytest.raises(contracts.IntegrityError):
        integrity.verify_remote(cache, [asset], "B", manifest_path=manifest, opener=server)
    assert leftovers(cache.root) == []

    # Daí em diante o hash do manifesto é obrigatório, também numa pasta nova.
    integrity.asset_path(cache, asset).unlink()
    with pytest.raises(contracts.IntegrityError):
        integrity.prepare(cache, [asset], manifest_path=manifest, opener=server)
    assert not integrity.asset_path(cache, asset).exists()
    assert leftovers(cache.root) == []
    assert json.loads(manifest.read_text(encoding="utf-8"))["assets"][0] == pinned


def test_verify_remote_needs_a_pinned_hash(tmp_path: Path) -> None:
    asset = file_asset("B-embedding", RELEASES + "x/b.onnx", b"b", candidate="B", sha256=None)
    server = FakeServer({asset.url: b"b"})
    with pytest.raises(contracts.UsageError):
        integrity.verify_remote(
            contracts.open_cache(),
            [asset],
            "B",
            manifest_path=tmp_path / "nao-existe.json",
            opener=server,
        )
    assert server.requests == []


def test_git_blob_is_checked_for_c_files(tmp_path: Path) -> None:
    code = b"print('ola')\n"
    blob = hashlib.sha1(b"blob %d\0" % len(code) + code, usedforsecurity=False).hexdigest()
    asset = file_asset(
        "C-diarize", HF_C + "diarize.py", code, candidate="C", sha256=None, git_blob=blob
    )
    cache = contracts.open_cache()
    manifest = tmp_path / "manifesto.json"
    integrity.prepare(cache, [asset], manifest_path=manifest, opener=FakeServer({asset.url: code}))
    path = integrity.asset_path(cache, asset)
    assert integrity.git_blob_sha1(path) == blob
    integrity.require_git_blob(path, blob)

    path.write_bytes(b"print('olA')\n")
    with pytest.raises(contracts.IntegrityError):
        integrity.require_git_blob(path, blob)

    path.unlink()
    with pytest.raises(contracts.IntegrityError):
        integrity.prepare(
            cache,
            [asset],
            manifest_path=tmp_path / "outro.json",
            opener=FakeServer({asset.url: b"print('olA')\n"}),
        )


def test_archive_stays_inside_destination(tmp_path: Path) -> None:
    outside = tmp_path / "fora.txt"
    evil_cases: list[list[tuple[tarfile.TarInfo, bytes | None]]] = []
    evil_cases.append([regular("pacote/ok.txt", b"ok"), regular("../fora.txt", b"x")])
    evil_cases.append([regular(str(outside).replace("\\", "/"), b"x")])
    link = tarfile.TarInfo("pacote/atalho")
    link.type = tarfile.SYMTYPE
    link.linkname = "../../fora.txt"
    evil_cases.append([regular("pacote/ok.txt", b"ok"), (link, None)])
    hard = tarfile.TarInfo("pacote/duro")
    hard.type = tarfile.LNKTYPE
    hard.linkname = "pacote/ok.txt"
    evil_cases.append([regular("pacote/ok.txt", b"ok"), (hard, None)])

    work = tmp_path / "work"
    work.mkdir()
    for number, members in enumerate(evil_cases):
        archive = work / f"ruim-{number}.tar.bz2"
        make_archive(archive, members)
        dest = work / f"destino-{number}"
        with pytest.raises(contracts.IntegrityError):
            integrity.safe_extract(archive, dest)
        assert not dest.exists()
        assert not outside.exists()
        assert sorted(p.name for p in work.iterdir()) == sorted(
            [f"ruim-{n}.tar.bz2" for n in range(number + 1)]
        )

    good = work / "bom.tar.bz2"
    make_archive(good, [regular("pacote/modelo.onnx", b"pesos"), regular("pacote/LEIA", b"x")])
    dest = work / "destino-bom"
    integrity.safe_extract(good, dest)
    assert (dest / "pacote" / "modelo.onnx").read_bytes() == b"pesos"
    with pytest.raises(contracts.IntegrityError):
        integrity.safe_extract(good, dest)  # a pasta de destino precisa ser nova


def test_archive_asset_is_extracted_and_inner_file_checked(tmp_path: Path) -> None:
    inner = b"segmentacao int8"
    extra = b"arquivo auxiliar que nao deve ser instalado"
    source = tmp_path / "fonte.tar.bz2"
    data = make_archive(
        source,
        [regular("seg-3-0/model.int8.onnx", inner), regular("seg-3-0/LEIA.txt", extra)],
    )
    asset = file_asset(
        "A-segmentation",
        RELEASES + "speaker-segmentation-models/seg-3-0.tar.bz2",
        data,
        kind="archive",
        inner=(integrity.InnerFile("seg-3-0/model.int8.onnx", len(inner), sha256(inner)),),
    )
    cache = contracts.open_cache()
    records = integrity.prepare(
        cache, [asset], manifest_path=tmp_path / "m.json", opener=FakeServer({asset.url: data})
    )
    extracted = integrity.asset_path(cache, asset)
    assert extracted == cache.sub("models") / "A-segmentation"
    assert (extracted / "seg-3-0" / "model.int8.onnx").read_bytes() == inner
    assert not (extracted / "seg-3-0" / "LEIA.txt").exists()
    assert records[0]["installed_files"] == 1
    assert records[0]["installed_bytes"] == len(inner)
    assert (cache.sub("downloads") / "seg-3-0.tar.bz2").is_file()

    bad_inner = dataclasses_replace_inner(asset, sha256(b"outra coisa"))
    other = contracts.open_cache(str(tmp_path / "outro-cache"))
    with pytest.raises(contracts.IntegrityError):
        integrity.prepare(
            other,
            [bad_inner],
            manifest_path=tmp_path / "m2.json",
            opener=FakeServer({asset.url: data}),
        )
    assert not integrity.asset_path(other, bad_inner).exists()


def test_voice_package_folder(tmp_path: Path) -> None:
    voice = b"voz ficticia"
    source = tmp_path / "vits-piper-pt_BR-cadu-medium.tar.bz2"
    package = source.name.removesuffix(".tar.bz2")
    data = make_archive(source, [regular(f"{package}/model.onnx", voice)])
    asset = file_asset(
        "voice-cadu",
        RELEASES + "tts-models/" + source.name,
        data,
        kind="archive",
        area="voices",
        inner=(integrity.InnerFile("model.onnx", len(voice), sha256(voice)),),
    )
    cache = contracts.open_cache()
    integrity.prepare(
        cache,
        [asset],
        manifest_path=tmp_path / "manifest.json",
        opener=FakeServer({asset.url: data}),
    )
    installed = integrity.asset_path(cache, asset)
    assert installed == cache.sub("voices") / package
    assert (installed / "model.onnx").read_bytes() == voice
    assert not (installed / package / "model.onnx").exists()


def test_installed_size_counts_each_file_once(tmp_path: Path) -> None:
    one, two = b"primeiro", b"segundo"
    source = tmp_path / "pacote.tar.bz2"
    data = make_archive(source, [regular("pacote/a.bin", one), regular("pacote/b.bin", two)])
    asset = file_asset(
        "voice-cadu",
        RELEASES + "tts-models/" + source.name,
        data,
        kind="archive",
        area="voices",
        inner=(
            integrity.InnerFile("a.bin", len(one), sha256(one)),
            integrity.InnerFile("b.bin", len(two), sha256(two)),
        ),
    )
    records = integrity.prepare(
        contracts.open_cache(),
        [asset],
        manifest_path=tmp_path / "m.json",
        opener=FakeServer({asset.url: data}),
    )
    assert records[0]["installed_bytes"] == len(one) + len(two)
    assert records[0]["installed_files"] == 2


def dataclasses_replace_inner(asset: integrity.Asset, digest: str) -> integrity.Asset:
    import dataclasses

    first = asset.inner[0]
    return dataclasses.replace(asset, inner=(dataclasses.replace(first, sha256=digest),))


def test_a_is_copied_from_the_app_cache_without_touching_it(
    app_models: Path, tmp_path: Path
) -> None:
    weights = b"titanet small do app"
    app_file = app_models / "nemo_en_titanet_small.onnx"
    app_file.parent.mkdir(parents=True)
    app_file.write_bytes(weights)
    before = app_file.stat().st_mtime_ns
    asset = file_asset(
        "A-embedding",
        RELEASES + "speaker-recongition-models/nemo_en_titanet_small.onnx",
        weights,
        app_cache_path="nemo_en_titanet_small.onnx",
    )
    server = FakeServer({})
    cache = contracts.open_cache()
    integrity.prepare(
        cache, [asset], manifest_path=tmp_path / "m.json", opener=server, app_models=app_models
    )
    assert server.requests == []
    assert integrity.asset_path(cache, asset).read_bytes() == weights
    assert app_file.read_bytes() == weights
    assert app_file.stat().st_mtime_ns == before


def test_prepare_command_exits_3_on_wrong_hash(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    asset = file_asset("C-model", HF_C + "model.int8.onnx", b"certo")
    server = FakeServer({asset.url: b"errad"})
    monkeypatch.setattr(integrity, "load_assets", lambda *_a, **_k: [asset])
    monkeypatch.setattr(integrity, "open_url", server)
    monkeypatch.setattr(integrity, "MANIFEST_PATH", tmp_path / "manifesto.json")
    assert cli.main(["prepare"]) == 3
    assert "C-model" in capsys.readouterr().err
    assert leftovers(tmp_path) == []


def test_network_is_blocked_in_these_tests() -> None:
    request = urllib.request.Request(RELEASES + "x/y.onnx")  # noqa: S310 - URL fixa https
    with pytest.raises(RuntimeError, match="rede bloqueada"):
        integrity.open_url(request, timeout=1)


def test_assets_json_repeats_d7() -> None:
    assets = {asset.id: asset for asset in integrity.load_assets()}
    expected: dict[str, tuple[int, str | None]] = {
        "A-segmentation": (
            6958444,
            "24615ee884c897d9d2ba09bb4d30da6bb1b15e685065962db5b02e76e4996488",
        ),
        "A-embedding": (
            40257283,
            "ad4a1802485d8b34c722d2a9d04249662f2ece5d28a7a039063ca22f515a789e",
        ),
        "B-embedding": (101405493, None),
        "C-model": (
            103726888,
            "17fd04215d655d2feee413a44f96e57d4ebd96cdd9cdbdf8c26da266e08bc835",
        ),
        "C-preprocessor": (
            135897,
            "28e815a770a8cbe47c351cd36908dd129a0b36ab31461aa8f370a369419703e1",
        ),
        "C-constants": (6244, "fd49737a61e90e1990f4e90a3c0088f2f3ef649860ecdaa4abc76ad2428876df"),
        "C-diarize": (29205, None),
        "C-license": (2619, None),
        "C-notice": (3748, None),
        "voice-cadu": (
            67207562,
            "aba78157d4b89acc17ddef15a70f4b2474f4c189d4de6035002ac7fec9d5d303",
        ),
        "voice-faber": (
            67183065,
            "7add3f923ad6bc25ca8a192805fd1a64d1b3893e4611c4a9719545a825039a83",
        ),
        "voice-jeff": (
            67207052,
            "da4c870fc7b20600c74261b3e1dd1c816da2ce063e18c46e1f2cd86dea88f3f0",
        ),
        "voice-edresson": (
            67081775,
            "670569e755cc48cda0a2f6a3ccba0698815566297069961edcd5f7daaf3d47a5",
        ),
        "voice-supertonic": (
            128774318,
            "82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427",
        ),
        "check-wespeaker": (
            26530589,
            "ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b",
        ),
    }
    assert {key: (a.bytes, a.sha256) for key, a in assets.items()} == expected
    inner = assets["A-segmentation"].inner[0]
    assert (inner.path, inner.bytes, inner.sha256) == (
        "sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx",
        1540506,
        "d582f4b4c6b48205de7e0643c57df0df5615a3c176189be3fc461e9d18827b5d",
    )
    assert {key: assets[key].git_blob for key in ("C-diarize", "C-license", "C-notice")} == {
        "C-diarize": "f5b301bc922208c9b7c1c3f9e9b51db803a5fdec",
        "C-license": "ec297ac5456384786644013ec196da33b916be97",
        "C-notice": "b427088d8139bf12a886e424c5e252278c543c6b",
    }
    for asset in assets.values():
        assert asset.url.startswith((RELEASES, HF_C))
        assert asset.sha256 is not None or asset.id == "B-embedding" or asset.git_blob
        assert asset.license
    assert "model.onnx" not in {asset.filename for asset in assets.values()}  # fp32 fica fora
    total_c = sum(a.bytes for a in assets.values() if a.candidate == "C" and a.area == "models")
    assert total_c < 150_000_000


def _two_file_voice(tmp_path: Path) -> tuple[integrity.Asset, bytes, bytes, bytes]:
    one, two = b"primeiro", b"segundo"
    source = tmp_path / "pacote.tar.bz2"
    data = make_archive(source, [regular("pacote/a.bin", one), regular("pacote/b.bin", two)])
    asset = file_asset(
        "voice-cadu", RELEASES + "tts-models/" + source.name, data, kind="archive", area="voices"
    )
    return asset, data, one, two


def test_interrupted_extraction_is_redone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Ctrl+C no meio da extração não deixa pasta que pareça completa."""
    asset, data, one, two = _two_file_voice(tmp_path)
    cache = contracts.open_cache()
    real_extract = integrity.safe_extract

    def interrupted(archive: Path, destination: Path) -> None:
        (destination / "pacote").mkdir(parents=True)
        (destination / "pacote" / "a.bin").write_bytes(one)
        raise KeyboardInterrupt

    monkeypatch.setattr(integrity, "safe_extract", interrupted)
    server = FakeServer({asset.url: data})
    with pytest.raises(KeyboardInterrupt):
        integrity.prepare(cache, [asset], manifest_path=tmp_path / "m.json", opener=server)
    assert not integrity.asset_path(cache, asset).exists()

    monkeypatch.setattr(integrity, "safe_extract", real_extract)
    records = integrity.prepare(cache, [asset], manifest_path=tmp_path / "m.json", opener=server)
    installed = integrity.asset_path(cache, asset)
    assert (installed / "a.bin").read_bytes() == one
    assert (installed / "b.bin").read_bytes() == two
    assert records[0]["installed_files"] == 2
    assert leftovers(cache.root) == []


def test_prepare_again_keeps_voices_and_recordings(tmp_path: Path) -> None:
    """Depois da X2, rodar `prepare` de novo só atualiza `assets`."""
    data = b"pesos de brinquedo"
    asset = file_asset("A-embedding", RELEASES + "speaker-recongition-models/x.onnx", data)
    manifest = tmp_path / "manifesto.json"
    voices = [{"id": "V01", "source": "piper", "license": "CC0", "position": 1}]
    recordings = [{"id": "med-2a", "set": "medicao", "voices": ["V01"], "duration": 360.0}]
    old_entry = {"id": "voice-cadu", "candidate": "voz", "sha256": sha256(b"voz")}
    stale = {"id": "A-embedding", "candidate": "A", "sha256": sha256(data), "installed_files": 9}
    manifest.write_text(
        json.dumps(
            {
                "schema": 1,
                "inputs": {"assets.json": "0" * 64, "vozes.json": "1" * 64},
                "assets": [old_entry, stale],
                "voices": voices,
                "recordings": recordings,
                "note": "campo de outra etapa",
            }
        ),
        encoding="utf-8",
    )
    server = FakeServer({asset.url: data})
    integrity.prepare(contracts.open_cache(), [asset], manifest_path=manifest, opener=server)
    document = json.loads(manifest.read_text(encoding="utf-8"))
    assert document["voices"] == voices
    assert document["recordings"] == recordings
    assert document["note"] == "campo de outra etapa"
    assert document["inputs"]["vozes.json"] == "1" * 64
    assert document["inputs"]["assets.json"] != "0" * 64
    assert [entry["id"] for entry in document["assets"]] == ["voice-cadu", "A-embedding"]
    assert document["assets"][0] == old_entry
    assert document["assets"][1]["installed_files"] == 1


def test_interrupted_copy_from_app_cache_is_redone(
    monkeypatch: pytest.MonkeyPatch, app_models: Path, tmp_path: Path
) -> None:
    import shutil

    weights = b"titanet small do app"
    app_file = app_models / "nemo_en_titanet_small.onnx"
    app_file.parent.mkdir(parents=True)
    app_file.write_bytes(weights)
    asset = file_asset(
        "A-embedding",
        RELEASES + "speaker-recongition-models/nemo_en_titanet_small.onnx",
        weights,
        app_cache_path="nemo_en_titanet_small.onnx",
    )
    cache = contracts.open_cache()
    real_copy = shutil.copyfile

    def interrupted(source: Path, target: Path) -> None:
        Path(target).write_bytes(weights[:5])
        raise KeyboardInterrupt

    monkeypatch.setattr(shutil, "copyfile", interrupted)
    with pytest.raises(KeyboardInterrupt):
        integrity.prepare(
            cache, [asset], manifest_path=tmp_path / "m.json", opener=FakeServer({}),
            app_models=app_models,
        )
    monkeypatch.setattr(shutil, "copyfile", real_copy)
    integrity.prepare(
        cache, [asset], manifest_path=tmp_path / "m.json", opener=FakeServer({}),
        app_models=app_models,
    )
    assert integrity.asset_path(cache, asset).read_bytes() == weights
    assert leftovers(cache.root) == []


def _toy_model_assets(tmp_path: Path) -> tuple[list[integrity.Asset], FakeServer]:
    """Os três modelos de A e B de assets.json, com bytes de brinquedo no lugar dos pesos."""
    import dataclasses

    inner = b"segmentacao de brinquedo"
    archive = make_archive(tmp_path / "fonte.tar.bz2", [regular("seg/model.int8.onnx", inner)])
    contents = {"A-segmentation": archive, "A-embedding": b"small", "B-embedding": b"large"}
    real = {asset.id: asset for asset in integrity.load_assets()}
    assets = []
    for asset_id, data in contents.items():
        changes: dict[str, Any] = {"bytes": len(data), "sha256": sha256(data)}
        if asset_id == "A-segmentation":
            changes["inner"] = (
                integrity.InnerFile("seg/model.int8.onnx", len(inner), sha256(inner)),
            )
        if asset_id == "A-embedding":
            changes["app_cache_path"] = None  # sem o cache do app: baixa do servidor falso
        assets.append(dataclasses.replace(real[asset_id], **changes))
    return assets, FakeServer({asset.url: contents[asset.id] for asset in assets})


@pytest.mark.parametrize(
    ("candidate", "expected"),
    [("B", ["A-segmentation", "B-embedding"]), ("A", ["A-segmentation", "A-embedding"])],
)
def test_verify_remote_checks_every_model_the_candidate_uses(
    tmp_path: Path, candidate: str, expected: list[str]
) -> None:
    assets, server = _toy_model_assets(tmp_path)
    cache = contracts.open_cache()
    manifest = tmp_path / "manifesto.json"
    integrity.prepare(cache, assets, manifest_path=manifest, opener=server)
    server.requests.clear()

    integrity.verify_remote(cache, assets, candidate, manifest_path=manifest, opener=server)

    urls = {asset.id: asset.url for asset in assets}
    assert server.urls == [urls[asset_id] for asset_id in expected]
    assert leftovers(cache.root) == []


def test_prepared_manifest_lists_who_uses_the_segmentation(tmp_path: Path) -> None:
    assets, server = _toy_model_assets(tmp_path)
    manifest = tmp_path / "manifesto.json"

    integrity.prepare(contracts.open_cache(), assets, manifest_path=manifest, opener=server)

    document = json.loads(manifest.read_text(encoding="utf-8"))
    contracts.validate_result("manifesto", document)
    assert [(entry["id"], entry["candidate"]) for entry in document["assets"]] == [
        ("A-segmentation", ["A", "B"]),
        ("A-embedding", "A"),
        ("B-embedding", "B"),
    ]
