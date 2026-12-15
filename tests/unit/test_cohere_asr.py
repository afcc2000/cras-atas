"""C4 (AC-04/AC-05): Cohere Transcribe 2.0 nano 100% offline, sem pesos reais e sem rede.

- Provisionamento: manifesto dos 15 ativos, SHA-256 duplo, `byte-shuffle-gzip-v1`,
  corrupcao/truncamento/path-traversal rejeitados sem `.part`, cache idempotente e CLI/PS1.
- Motor: STFT NumPy (sem `torch`/`av`), chunking > 35 s, 4 sessoes ORT mockadas
  (`verbatim`/`clean`), `CohereWordAligner` + `alignment.py`, `create_asr()` e erros.
"""

from __future__ import annotations

import gzip
import hashlib
import importlib.util
import itertools
import json
import logging
import os
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from tokenizers import Tokenizer, decoders, normalizers
from tokenizers import models as tokenizer_models

from cras_atas.config import (
    COHERE_MODEL_DIRNAME,
    COHERE_REQUIRED_FILES,
    Settings,
    has_cohere_model,
)
from cras_atas.schemas import ASRProvider, ErrorCode, RawDiarizationTurn
from cras_atas.services import asr_cohere, models
from cras_atas.services.alignment import align_transcript_and_diarization
from cras_atas.services.asr import (
    ASRError,
    ASRModelUnavailableError,
    FasterWhisperASR,
    create_asr,
)
from cras_atas.services.asr_cohere import (
    GRAPH_ALIGNMENT,
    GRAPH_CACHE_INIT,
    GRAPH_DECODER,
    GRAPH_ENCODER,
    SESSION_GRAPHS,
    CohereTranscribeASR,
    CohereWordAligner,
    _decode_merged,
    _place_word_boundaries,
    chunk_audio,
    extract_log_mel_features,
    label_spans,
)
from cras_atas.services.audio import AudioDecodeError
from cras_atas.services.models import (
    COHERE_BASE_URL,
    COHERE_BSGZ_BLOCK_BYTES,
    COHERE_ENCODING_BSGZ,
    COHERE_ENCODING_RAW,
    COHERE_MODEL_MANIFEST,
    COHERE_REPO_COMMIT,
    CohereAssetSpec,
    ModelError,
    ensure_cohere_model,
    restore_byte_shuffle_gzip,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SR = 16_000


# --- Manifesto (tabela do plan.md § 4.1) ------------------------------------------------------


def _raw(rel: str, size: int, sha: str) -> tuple[str, str, str, int, str, int, str]:
    return (rel, rel, "raw", size, sha, size, sha)


def _packed(
    rel: str, asset_bytes: int, asset_sha: str, size: int, sha: str
) -> tuple[str, str, str, int, str, int, str]:
    return (rel, f"{rel}.bsgz", "byte-shuffle-gzip-v1", asset_bytes, asset_sha, size, sha)


# (target_rel, asset_rel, encoding, asset_bytes, asset_sha256, expected_bytes, expected_sha256)
PLAN_MANIFEST = (
    _raw(
        "config.json",
        11722,
        "116dbc63cec3d0e1b0400ae0cc97e834b6e8367229179e69c83798c566786a4f",
    ),
    _raw(
        "processor_config.json",
        1187,
        "c6b8badb39b4621af0348edf9c2fca088ff178d8b6e664933c5023ced493b773",
    ),
    _raw(
        "LICENSE",
        11358,
        "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    ),
    _raw(
        "NOTICE.md",
        1047,
        "04a97d8d67c65624225f57f43a505157ec20eb997070364bc628c118c76ce374",
    ),
    _raw(
        "frontend.f32",
        133184,
        "9146ac7cbdcc9daa9d28e4ef7ee9959b44a6990a30e8af2698ead4ab49176f9f",
    ),
    _raw(
        "tokenizer.json",
        1816684,
        "e1d0e811976d86979b8d4320d26b52c626b45588b1d9bb39846613bdb054fee5",
    ),
    _raw(
        "encoder/model_with_timestamps.onnx",
        525031,
        "0978b13c8fc9389338e8df61bd10f8ad18176c97977ab37df6d9a14f233e28fb",
    ),
    _packed(
        "encoder/model.onnx.data",
        205877976,
        "c1bbe19608d61f0296c2c3e54b7423e68ead2a347bef7350dd688d5f434d4ea9",
        339908608,
        "1d7d711fcf022efc109bc9bc76b683fb4dba174cc4af4b61cfe3155ff1b0b8f1",
    ),
    _raw(
        "cache_init/model.onnx",
        11955,
        "a890b3b7f34edc7a721852155380418f3cc95c8f88204c07a4005aa8756b7888",
    ),
    _packed(
        "cache_init/model.onnx.data",
        4206269,
        "95a43b7152f665fe9616e9fa5886bed9f3ed9b69bb99b214d4b811c4d2213cc6",
        4874240,
        "dd3593f02f13bdce47c0c2be0ec510dc55cc22c811b76e6c7292ec7f773187ab",
    ),
    _raw(
        "decoder/model.onnx",
        235381,
        "29a52b7c228dce41c68e9ca404449d29de05280aa237fe48c3ce655a6de3a8fa",
    ),
    _packed(
        "decoder/model.onnx.data",
        70880047,
        "eedfd7c657c4ac80c3d81348776754c6d99d62d7480e07b7f0394064800c6225",
        142659584,
        "71b41f9a8fc277cb8a7b84960341ade869e37b64f9707d37a914aab3163d3ae6",
    ),
    _raw(
        "alignment/model.onnx",
        53866384,
        "e8d96f56a20f784674850d326ff3db525b3e8671661a8d279c4c01b3529797a7",
    ),
    _raw(
        "alignment_tokenizer/tokenizer.json",
        1639617,
        "f8cc0473d6eddf38289a2084c3a12bbf211911ff95819fe5f3ee43c113bb1587",
    ),
    _raw(
        "alignment_tokenizer/tokenizer_config.json",
        269,
        "0c661b8af99274bf302673793b8e85ae90050d330a8be42cf121f61c64c75f68",
    ),
)


def test_cohere_manifest_matches_plan_table_for_15_assets() -> None:
    actual = tuple(
        (
            s.target_rel,
            s.asset_rel,
            s.encoding,
            s.asset_bytes,
            s.asset_sha256,
            s.expected_bytes,
            s.expected_sha256,
        )
        for s in COHERE_MODEL_MANIFEST
    )
    assert len(COHERE_MODEL_MANIFEST) == 15
    assert actual == PLAN_MANIFEST


def test_cohere_manifest_sha256_format_and_required_files() -> None:
    hexdigits = set("0123456789abcdef")
    targets = [s.target_rel for s in COHERE_MODEL_MANIFEST]
    assert len(set(targets)) == 15
    for spec in COHERE_MODEL_MANIFEST:
        for digest in (spec.asset_sha256, spec.expected_sha256):
            assert len(digest) == 64
            assert set(digest) <= hexdigits
        assert spec.encoding in (COHERE_ENCODING_RAW, COHERE_ENCODING_BSGZ)
        if spec.encoding == COHERE_ENCODING_RAW:
            assert spec.asset_rel == spec.target_rel
            assert (spec.asset_bytes, spec.asset_sha256) == (
                spec.expected_bytes,
                spec.expected_sha256,
            )
        else:
            assert spec.asset_rel == f"{spec.target_rel}.bsgz"
            assert spec.asset_bytes < spec.expected_bytes
            assert spec.asset_sha256 != spec.expected_sha256
    # Os 13 arquivos de runtime (`has_cohere_model`) + LICENSE e NOTICE.md (Apache 2.0).
    assert set(COHERE_REQUIRED_FILES) <= set(targets)
    assert set(targets) - set(COHERE_REQUIRED_FILES) == {"LICENSE", "NOTICE.md"}
    assert sum(s.encoding == COHERE_ENCODING_BSGZ for s in COHERE_MODEL_MANIFEST) == 3


def test_cohere_model_base_url_pinned_to_commit() -> None:
    assert COHERE_REPO_COMMIT == "0f160e8363f4febc59b4d8524a12239995f25b5f"
    assert COHERE_BASE_URL == (
        "https://huggingface.co/whisperian/cohere-transcribe-2.0-nano-onnx/resolve/"
        "0f160e8363f4febc59b4d8524a12239995f25b5f"
    )
    assert COHERE_BSGZ_BLOCK_BYTES == 1024 * 1024
    assert COHERE_MODEL_DIRNAME == "cohere-transcribe-2.0-nano"


# --- byte-shuffle-gzip-v1 -------------------------------------------------------------------------


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _shuffle_blocks(data: bytes, block_bytes: int = COHERE_BSGZ_BLOCK_BYTES) -> bytes:
    """Inverso do `restore_byte_shuffle_gzip`: bytes de cada float agrupados em 4 planos."""
    out = bytearray()
    for start in range(0, len(data), block_bytes):
        block = data[start : start + block_bytes]
        aligned = (len(block) // 4) * 4
        planes = np.frombuffer(block[:aligned], dtype=np.uint8).reshape(-1, 4).T.tobytes()
        out += planes + block[aligned:]
    return bytes(out)


def _bsgz(data: bytes, block_bytes: int = COHERE_BSGZ_BLOCK_BYTES) -> bytes:
    return gzip.compress(_shuffle_blocks(data, block_bytes), mtime=0)


def _float_payload(count: int, tail: bytes = b"") -> bytes:
    return np.linspace(-1.0, 1.0, count, dtype=np.float32).tobytes() + tail


def test_bsgz_restore_round_trip_multi_block_with_unaligned_tail(tmp_path: Path) -> None:
    data = _float_payload(50, tail=b"xyz")  # 203 bytes: 3 blocos de 64 + resto de 11 bytes
    source = tmp_path / "asset.bsgz"
    source.write_bytes(_bsgz(data, 64))
    assert _shuffle_blocks(data, 64) != data
    destination = tmp_path / "restored.part"
    restore_byte_shuffle_gzip(source, destination, len(data), _sha(data), block_bytes=64)
    assert destination.read_bytes() == data


def test_bsgz_restore_default_block_size(tmp_path: Path) -> None:
    data = _float_payload(300_000, tail=b"ab")  # > 1 MiB: 2 blocos padrao
    source = tmp_path / "asset.bsgz"
    source.write_bytes(_bsgz(data))
    destination = tmp_path / "restored.part"
    restore_byte_shuffle_gzip(source, destination, len(data), _sha(data).upper())
    assert destination.read_bytes() == data


def _corrupt_middle(payload: bytes) -> bytes:
    middle = len(payload) // 2
    return payload[:middle] + bytes(b ^ 0xFF for b in payload[middle : middle + 16]) + payload[
        middle + 16 :
    ]


@pytest.mark.parametrize(
    "mangle",
    [
        pytest.param(lambda payload: b"isto nao e gzip" * 8, id="not-gzip"),
        pytest.param(_corrupt_middle, id="flipped-bytes"),
        pytest.param(lambda payload: payload[: len(payload) // 2], id="truncated-file"),
    ],
)
def test_bsgz_rejects_corrupted_or_truncated_stream(
    tmp_path: Path, mangle: Callable[[bytes], bytes]
) -> None:
    data = _float_payload(4096)
    source = tmp_path / "asset.bsgz"
    source.write_bytes(mangle(_bsgz(data, 1024)))
    with pytest.raises(ModelError) as excinfo:
        restore_byte_shuffle_gzip(source, tmp_path / "out.part", len(data), _sha(data), 1024)
    assert str(tmp_path) not in str(excinfo.value)


def test_bsgz_rejects_truncated_payload(tmp_path: Path) -> None:
    data = _float_payload(256)
    source = tmp_path / "asset.bsgz"
    source.write_bytes(_bsgz(data, 64))
    with pytest.raises(ModelError, match="truncado"):
        restore_byte_shuffle_gzip(source, tmp_path / "out.part", len(data) + 16, _sha(data), 64)


def test_bsgz_rejects_oversized_payload(tmp_path: Path) -> None:
    data = _float_payload(256)
    source = tmp_path / "asset.bsgz"
    source.write_bytes(_bsgz(data, 64))
    with pytest.raises(ModelError, match="excede"):
        restore_byte_shuffle_gzip(source, tmp_path / "out.part", len(data) - 64, _sha(data), 64)


def test_bsgz_rejects_wrong_restored_sha256(tmp_path: Path) -> None:
    data = _float_payload(256)
    source = tmp_path / "asset.bsgz"
    source.write_bytes(_bsgz(data, 64))
    with pytest.raises(ModelError, match="SHA-256"):
        restore_byte_shuffle_gzip(source, tmp_path / "out.part", len(data), "0" * 64, 64)


# --- ensure_cohere_model (downloader falso, manifesto sintetico com os 15 caminhos reais) ------


class _FakeHub:
    """Downloader falso: URL -> bytes; conta chamadas (0 rede real)."""

    def __init__(self, assets: dict[str, bytes]) -> None:
        self.assets = dict(assets)
        self.calls: list[str] = []

    def __call__(self, url: str, destination: Path) -> None:
        self.calls.append(url)
        if url not in self.assets:
            raise OSError(f"404 {destination}")
        destination.write_bytes(self.assets[url])


def _fake_release() -> tuple[list[CohereAssetSpec], dict[str, bytes], dict[str, bytes]]:
    specs: list[CohereAssetSpec] = []
    assets: dict[str, bytes] = {}
    finals: dict[str, bytes] = {}
    for idx, real in enumerate(COHERE_MODEL_MANIFEST):
        if real.encoding == COHERE_ENCODING_BSGZ:
            content = _float_payload(300_000 + idx, tail=b"!?")
            asset = _bsgz(content)
        else:
            content = f"{real.target_rel}#{idx}\n".encode() * (20 + idx)
            asset = content
        specs.append(
            CohereAssetSpec(
                real.target_rel,
                real.asset_rel,
                real.encoding,
                len(content),
                _sha(content),
                len(asset),
                _sha(asset),
            )
        )
        assets[f"{COHERE_BASE_URL}/{real.asset_rel}"] = asset
        finals[real.target_rel] = content
    return specs, assets, finals


def _leftovers(root: Path) -> list[Path]:
    return [
        path
        for path in root.rglob("*")
        if path.name.endswith(".part") or path.name.startswith(".bsgz-") or path.suffix == ".bsgz"
    ]


def _spec_index(specs: list[CohereAssetSpec], target_rel: str) -> int:
    return next(i for i, s in enumerate(specs) if s.target_rel == target_rel)


def test_ensure_cohere_model_installs_all_15_assets_with_double_sha256(tmp_path: Path) -> None:
    specs, assets, finals = _fake_release()
    hub = _FakeHub(assets)
    root = ensure_cohere_model(tmp_path, downloader=hub, manifest=specs)
    assert root == tmp_path / COHERE_MODEL_DIRNAME
    assert sorted(hub.calls) == sorted(assets)
    assert len(hub.calls) == 15
    for spec in specs:
        target = root / spec.target_rel
        assert target.read_bytes() == finals[spec.target_rel]
        assert _sha(target.read_bytes()) == spec.expected_sha256
    assert has_cohere_model(tmp_path)
    assert _leftovers(tmp_path) == []
    assert all(url.startswith("https://") for url in hub.calls)


def test_ensure_cohere_model_cache_idempotent_zero_redownloads(tmp_path: Path) -> None:
    specs, assets, _finals = _fake_release()
    ensure_cohere_model(tmp_path, downloader=_FakeHub(assets), manifest=specs)
    second = _FakeHub(assets)
    ensure_cohere_model(tmp_path, downloader=second, manifest=specs)
    assert second.calls == []


def test_ensure_cohere_model_repairs_only_invalid_file(tmp_path: Path) -> None:
    specs, assets, finals = _fake_release()
    root = ensure_cohere_model(tmp_path, downloader=_FakeHub(assets), manifest=specs)
    (root / "decoder/model.onnx.data").write_bytes(b"corrompido")
    (root / "tokenizer.json").unlink()
    hub = _FakeHub(assets)
    ensure_cohere_model(tmp_path, downloader=hub, manifest=specs)
    assert sorted(hub.calls) == sorted(
        [f"{COHERE_BASE_URL}/decoder/model.onnx.data.bsgz", f"{COHERE_BASE_URL}/tokenizer.json"]
    )
    assert (root / "decoder/model.onnx.data").read_bytes() == finals["decoder/model.onnx.data"]
    assert _leftovers(tmp_path) == []


@pytest.mark.parametrize("target_rel", ["config.json", "encoder/model.onnx.data"])
@pytest.mark.parametrize("tamper", ["flip", "truncate", "extend"])
def test_ensure_cohere_model_rejects_bad_asset_sha256_without_part(
    tmp_path: Path, target_rel: str, tamper: str
) -> None:
    specs, assets, _finals = _fake_release()
    url = f"{COHERE_BASE_URL}/{specs[_spec_index(specs, target_rel)].asset_rel}"
    good = assets[url]
    assets[url] = {
        "flip": bytes([good[0] ^ 0x01]) + good[1:],
        "truncate": good[:-1],
        "extend": good + b"\x00",
    }[tamper]
    with pytest.raises(ModelError, match="SHA-256") as excinfo:
        ensure_cohere_model(tmp_path, downloader=_FakeHub(assets), manifest=specs)
    assert str(tmp_path) not in str(excinfo.value)
    assert not (tmp_path / COHERE_MODEL_DIRNAME / target_rel).exists()
    assert _leftovers(tmp_path) == []


def test_ensure_cohere_model_rejects_corrupted_bsgz_without_part(tmp_path: Path) -> None:
    specs, assets, _finals = _fake_release()
    idx = _spec_index(specs, "cache_init/model.onnx.data")
    url = f"{COHERE_BASE_URL}/{specs[idx].asset_rel}"
    broken = _corrupt_middle(assets[url])
    # O ativo "confere" (SHA do proprio arquivo corrompido): a falha vem da restauracao.
    specs[idx] = CohereAssetSpec(
        specs[idx].target_rel,
        specs[idx].asset_rel,
        specs[idx].encoding,
        specs[idx].expected_bytes,
        specs[idx].expected_sha256,
        len(broken),
        _sha(broken),
    )
    assets[url] = broken
    with pytest.raises(ModelError):
        ensure_cohere_model(tmp_path, downloader=_FakeHub(assets), manifest=specs)
    assert not (tmp_path / COHERE_MODEL_DIRNAME / "cache_init/model.onnx.data").exists()
    assert _leftovers(tmp_path) == []


def test_ensure_cohere_model_rejects_restored_sha256_mismatch(tmp_path: Path) -> None:
    specs, assets, _finals = _fake_release()
    idx = _spec_index(specs, "encoder/model.onnx.data")
    spec = specs[idx]
    specs[idx] = CohereAssetSpec(
        spec.target_rel,
        spec.asset_rel,
        spec.encoding,
        spec.expected_bytes,
        "f" * 64,
        spec.asset_bytes,
        spec.asset_sha256,
    )
    with pytest.raises(ModelError, match="SHA-256"):
        ensure_cohere_model(tmp_path, downloader=_FakeHub(assets), manifest=specs)
    assert not (tmp_path / COHERE_MODEL_DIRNAME / "encoder/model.onnx.data").exists()
    assert _leftovers(tmp_path) == []


def test_ensure_cohere_model_download_failure_is_model_error(tmp_path: Path) -> None:
    specs, _assets, _finals = _fake_release()
    with pytest.raises(ModelError, match="Falha ao baixar") as excinfo:
        ensure_cohere_model(tmp_path, downloader=_FakeHub({}), manifest=specs)
    assert str(tmp_path) not in str(excinfo.value)
    assert _leftovers(tmp_path) == []


_TRAVERSAL_PATHS = ["../evil.bin", "a/../../evil.bin", "..", ".", "", "   ", "/etc/evil.bin"]
if os.name == "nt":
    _TRAVERSAL_PATHS += ["..\\evil.bin", "C:/evil.bin", "C:evil.bin", "\\\\host\\share\\evil.bin"]


@pytest.mark.parametrize("field", ["target_rel", "asset_rel"])
@pytest.mark.parametrize("bad_path", _TRAVERSAL_PATHS)
def test_cohere_manifest_traversal_rejected_before_download(
    tmp_path: Path, field: str, bad_path: str
) -> None:
    specs, assets, _finals = _fake_release()
    last = specs[-1]
    values = {
        "target_rel": last.target_rel,
        "asset_rel": last.asset_rel,
        "encoding": last.encoding,
        "expected_bytes": last.expected_bytes,
        "expected_sha256": last.expected_sha256,
        "asset_bytes": last.asset_bytes,
        "asset_sha256": last.asset_sha256,
    }
    values[field] = bad_path
    specs[-1] = CohereAssetSpec(**values)
    hub = _FakeHub(assets)
    models_dir = tmp_path / "models"
    with pytest.raises(ModelError, match="Caminho invalido"):
        ensure_cohere_model(models_dir, downloader=hub, manifest=specs)
    assert hub.calls == []  # validacao de TODOS os caminhos antes do 1o download
    assert not (tmp_path / "evil.bin").exists()
    assert not (models_dir / "evil.bin").exists()
    assert _leftovers(tmp_path) == []


# --- CLI e download-models.ps1 --------------------------------------------------------------------


def test_cohere_model_cli_include_cohere_and_skip_diarization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[str, Any]] = []

    def fake_cohere(models_dir: Path) -> Path:
        calls.append(("cohere", models_dir))
        return models_dir / COHERE_MODEL_DIRNAME

    def forbidden(*args: Any, **kwargs: Any) -> Any:
        calls.append(("forbidden", args))
        raise AssertionError("nao deveria ser chamado")

    monkeypatch.setattr(models, "ensure_cohere_model", fake_cohere)
    monkeypatch.setattr(models, "ensure_diarization_models", forbidden)
    monkeypatch.setattr(models, "ensure_whisper_model", forbidden)
    argv = [
        "download",
        "--models-dir",
        str(tmp_path),
        "--skip-diarization",
        "--skip-whisper",
        "--include-cohere",
    ]
    assert models.main(argv) == 0
    assert calls == [("cohere", tmp_path)]
    out = capsys.readouterr().out
    assert "Cohere Transcribe 2.0 nano" in out
    assert "[models] OK:" in out

    # Sem `--include-cohere` o Cohere nunca e baixado.
    calls.clear()
    assert models.main(["download", "--models-dir", str(tmp_path), "--skip-diarization",
                        "--skip-whisper"]) == 0
    assert calls == []


def test_cohere_model_cli_reports_model_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def failing(models_dir: Path) -> Path:
        raise ModelError("SHA-256 invalido para decoder/model.onnx.data.bsgz")

    monkeypatch.setattr(models, "ensure_cohere_model", failing)
    argv = ["download", "--models-dir", str(tmp_path), "--skip-diarization", "--skip-whisper",
            "--include-cohere"]
    assert models.main(argv) == 1
    assert "[models] ERRO: SHA-256 invalido" in capsys.readouterr().err


def test_download_script_delegates_cohere_model_without_sha256_pins() -> None:
    script = (REPO_ROOT / "scripts" / "download-models.ps1").read_text(encoding="utf-8-sig")
    assert "[switch]$IncludeCohere" in script
    assert "[switch]$SkipDiarization" in script
    for flag in ("--locked", "--skip-diarization", "--skip-whisper", "--include-cohere"):
        assert flag in script
    assert "cras_atas.services.models" in script
    for spec in COHERE_MODEL_MANIFEST:  # hashes ficam so no Python (test_model_pins_match...)
        assert spec.asset_sha256 not in script.lower()
        assert spec.expected_sha256 not in script.lower()


# --- Sem torch/av ---------------------------------------------------------------------------------


def test_no_torch_or_av_installed_or_imported() -> None:
    assert importlib.util.find_spec("av") is None
    assert importlib.util.find_spec("torch") is None
    assert asr_cohere.extract_log_mel_features is extract_log_mel_features
    assert "torch" not in sys.modules
    assert "av" not in sys.modules


# --- Front-end log-Mel NumPy ----------------------------------------------------------------------


def _frontend_tables(seed: int = 7) -> np.ndarray:
    n = np.arange(400, dtype=np.float64)
    window = 0.5 - 0.5 * np.cos(2 * np.pi * n / 400)
    mel = np.random.default_rng(seed).random((128, 257)) / 257.0
    return np.concatenate((window, mel.reshape(-1))).astype(np.float32)


def _test_audio(seconds: float, seed: int = 3) -> np.ndarray:
    count = int(seconds * SR)
    t = np.arange(count, dtype=np.float64) / SR
    noise = np.random.default_rng(seed).standard_normal(count) * 0.05
    return (0.3 * np.sin(2 * np.pi * 220 * t) + noise).astype(np.float32)


def _reference_log_mel(audio: np.ndarray, tables: np.ndarray) -> np.ndarray:
    """Referencia float64 quadro a quadro (semantica de `torch.stft(center=True)`)."""
    n_fft, win, hop = 512, 400, 160
    count = audio.shape[0]
    rng = np.random.default_rng(count)
    dithered = audio.astype(np.float32) + np.float32(1e-5) * rng.standard_normal(count).astype(
        np.float32
    )
    wave = dithered.astype(np.float64)
    emphasized = np.concatenate(([wave[0]], wave[1:] - 0.97 * wave[:-1]))
    window = np.zeros(n_fft)
    window[56:456] = tables[:win]
    mel = tables[win:].reshape(128, 257).astype(np.float64)
    padded = np.concatenate((np.zeros(n_fft // 2), emphasized, np.zeros(n_fft // 2)))
    num_frames = 1 + (padded.shape[0] - n_fft) // hop
    out = np.empty((num_frames, 128))
    for i in range(num_frames):
        power = np.abs(np.fft.rfft(padded[i * hop : i * hop + n_fft] * window)) ** 2
        out[i] = np.log(mel @ power + 2.0**-24)
    valid = count // hop
    mean = out[:valid].mean(axis=0)
    std = out[:valid].std(axis=0, ddof=1)
    normalized = (out - mean) / (std + 1e-5)
    normalized[valid:] = 0.0
    return normalized


def test_log_mel_features_shape_mask_and_normalization() -> None:
    features = extract_log_mel_features(_test_audio(1.0), _frontend_tables())
    values, mask = features["input_features"], features["attention_mask"]
    assert values.shape == (1, 101, 128)  # 1 + 16000 // 160 quadros (center=True)
    assert values.dtype == np.float32
    assert mask.shape == (1, 101)
    assert mask.dtype == np.bool_
    assert int(mask.sum()) == 100
    assert not mask[0, -1]
    assert np.all(values[0, ~mask[0]] == 0.0)
    valid = values[0, mask[0]].astype(np.float64)
    np.testing.assert_allclose(valid.mean(axis=0), 0.0, atol=1e-4)
    np.testing.assert_allclose(valid.std(axis=0, ddof=1), 1.0, atol=1e-3)


def test_log_mel_features_match_float64_reference() -> None:
    audio, tables = _test_audio(1.3), _frontend_tables()
    features = extract_log_mel_features(audio, tables)["input_features"][0]
    np.testing.assert_allclose(features, _reference_log_mel(audio, tables), atol=2e-3)


def test_log_mel_features_deterministic() -> None:
    audio, tables = _test_audio(0.7), _frontend_tables()
    first = extract_log_mel_features(audio, tables)
    second = extract_log_mel_features(audio.copy(), tables)
    np.testing.assert_array_equal(first["input_features"], second["input_features"])
    np.testing.assert_array_equal(first["attention_mask"], second["attention_mask"])


def test_log_mel_features_rejects_short_audio_and_bad_tables() -> None:
    with pytest.raises(ValueError, match="dois quadros"):
        extract_log_mel_features(np.zeros(319, dtype=np.float32), _frontend_tables())
    with pytest.raises(ValueError, match="front-end"):
        extract_log_mel_features(np.zeros(16000, dtype=np.float32), np.zeros(10, np.float32))


# --- Chunking > 35 s ------------------------------------------------------------------------------


def test_chunk_audio_over_35s_cuts_at_low_energy() -> None:
    rng = np.random.default_rng(11)
    audio = (rng.standard_normal(80 * SR) * 0.1).astype(np.float32)
    audio[528_000:531_200] = 0.0  # pausa em 33,0-33,2 s (dentro dos ultimos 5 s do 1o chunk)
    chunks = list(chunk_audio(audio))
    offsets = [offset for offset, _ in chunks]
    assert offsets[0] == 0
    assert offsets[1] == 528_000  # corte exatamente no trecho de menor energia
    assert len(chunks) == 3
    assert all(chunk.shape[0] <= 560_000 for _, chunk in chunks)
    # Contiguos e sem perda: a concatenacao reconstroi o audio inteiro.
    for (offset, chunk), (next_offset, _) in itertools.pairwise(chunks):
        assert offset + chunk.shape[0] == next_offset
    np.testing.assert_array_equal(np.concatenate([c for _, c in chunks]), audio)


def test_chunk_audio_short_and_tiny_remainder() -> None:
    assert list(chunk_audio(np.zeros(319, dtype=np.float32))) == []
    [(offset, chunk)] = list(chunk_audio(np.ones(320, dtype=np.float32)))
    assert (offset, chunk.shape[0]) == (0, 320)
    [(offset, chunk)] = list(chunk_audio(np.ones(560_000, dtype=np.float32)))
    assert (offset, chunk.shape[0]) == (0, 560_000)
    # Resto < 20 ms (2 quadros) apos um corte e descartado com seguranca.
    audio = np.ones(1000, dtype=np.float32)
    audio[600:800] = 0.0
    parts = list(
        chunk_audio(audio, max_chunk_samples=900, boundary_search_samples=400,
                    energy_window_samples=100, hop_length=160)
    )
    assert [(o, c.shape[0]) for o, c in parts] == [(0, 600), (600, 400)]
    parts = list(
        chunk_audio(audio, max_chunk_samples=900, boundary_search_samples=400,
                    energy_window_samples=100, hop_length=250)
    )
    assert [(o, c.shape[0]) for o, c in parts] == [(0, 600)]


# --- Tokenizers sinteticos + alinhador ------------------------------------------------------------

SPECIAL_TOKENS = ("<unk>", "<pad>", "<s>", "</s>", "<|pt|>", "<|verbatim|>", "<|clean|>", "<|sot|>")
EOS_ID = 3
PROMPTS = {"verbatim": [7, 4, 5], "clean": [7, 4, 6]}
TEXT_PIECES = ("▁Bom", "▁dia,", "▁vamos", "▁começar.", "▁pessoal", ",", "▁a", "▁reunião.")
TOKEN = {piece: len(SPECIAL_TOKENS) + i for i, piece in enumerate(TEXT_PIECES)}
SCRIPT = [TOKEN["▁Bom"], TOKEN["▁dia,"], TOKEN["▁vamos"], TOKEN["▁começar."]]
SCRIPT_TEXT = "Bom dia, vamos começar."
ALIGN_CHARS = [*"abcdefghijklmnopqrstuvwxyzáâãçéêíóôõú", "▁"]
PROCESSOR = {
    "subsampling_factor": 8,
    "word_boundary_window_frames": 48,
    "word_boundary_penalty": 0.05,
    "word_boundary_min_duration_frames": 6,
    "feature_extractor": {"hop_length": 160, "sampling_rate": SR},
}


def _text_tokenizer() -> Tokenizer:
    vocab = {token: i for i, token in enumerate((*SPECIAL_TOKENS, *TEXT_PIECES))}
    tokenizer = Tokenizer(tokenizer_models.WordLevel(vocab, unk_token="<unk>"))
    tokenizer.normalizer = normalizers.Sequence(
        [normalizers.Prepend("▁"), normalizers.Replace(" ", "▁")]
    )
    tokenizer.decoder = decoders.Sequence(
        [decoders.Replace("▁", " "), decoders.Fuse(), decoders.Strip(" ", 1, 0)]
    )
    tokenizer.add_special_tokens(list(SPECIAL_TOKENS))
    return tokenizer


def _alignment_tokenizer() -> Tokenizer:
    vocab = {char: i for i, char in enumerate(ALIGN_CHARS)}
    return Tokenizer(tokenizer_models.BPE(vocab, []))  # sem unk: pontuacao some (como no real)


def _labels(word: str) -> list[int]:
    normalized = unicodedata.normalize("NFKC", word).casefold()
    return _alignment_tokenizer().encode(normalized, add_special_tokens=False).ids


def _ctc_logits(
    word_labels: list[list[int]], first_frames: list[int], frames: int
) -> np.ndarray:
    blank = len(ALIGN_CHARS) - 1
    logits = np.full((1, frames, len(ALIGN_CHARS)), -8.0, dtype=np.float32)
    logits[0, :, blank] = 0.0
    for labels, first in zip(word_labels, first_frames, strict=True):
        for k, label in enumerate(labels):
            logits[0, first + k, blank] = -8.0
            logits[0, first + k, label] = 0.0
    return logits


def _aligner() -> CohereWordAligner:
    return CohereWordAligner(_text_tokenizer(), _alignment_tokenizer(), PROCESSOR)


def test_label_spans_and_word_boundaries() -> None:
    # Rotulos repetidos ("2", "2") exigem um branco entre eles no caminho CTC.
    logits = _ctc_logits([[1], [2], [2]], [2, 5, 7], 10)
    spans = label_spans(logits[0], [1, 2, 2], len(ALIGN_CHARS) - 1, 8)
    assert spans is not None
    assert spans.tolist() == [[16, 24], [40, 48], [56, 64]]
    # Poucos quadros: o caminho se divide em meios-quadros (hop = subsampling // 2).
    short = _ctc_logits([[1], [2]], [0, 1], 2)
    halves = label_spans(short[0], [1, 1, 2], len(ALIGN_CHARS) - 1, 8)
    assert halves is not None
    assert halves.shape == (3, 2)
    assert halves[:, 0].tolist() == sorted(halves[:, 0].tolist())
    assert all(end - start >= 4 for start, end in halves.tolist())
    assert label_spans(logits[0], [], 0, 8) is None
    assert label_spans(logits[0, :2], [1, 2, 3, 4, 5], len(ALIGN_CHARS) - 1, 8) is None

    flat = np.zeros(80)
    assert _place_word_boundaries(flat, flat, [(16.0, 24.0), (40.0, 56.0)], 48, 0.05, 6) == [
        (16, 24),
        (40, 56),
    ]
    # Palavra mais curta que `min_duration` sem folga de janela: inviavel.
    assert _place_word_boundaries(flat, flat, [(10.0, 12.0)], 0, 0.05, 6) is None
    assert _place_word_boundaries(flat, flat, [], 48, 0.05, 6) == []


def test_word_aligner_timestamps_and_alignment_py_integration() -> None:
    words = ["Bom", "dia,", "vamos", "começar."]
    valid = 400  # 4 s de features -> 50 quadros do encoder
    outputs = {
        "word_timestamp_logits": _ctc_logits([_labels(w) for w in words], [2, 8, 30, 40], 50),
        "word_boundary_logits": np.zeros((1, valid + 1, 2), dtype=np.float32),
    }
    timed = _aligner().align(SCRIPT_TEXT, outputs, valid, 0.0)
    assert timed is not None
    assert [w for w, _, _ in timed] == words
    expected = [(0.16, 0.40), (0.64, 0.88), (2.40, 2.80), (3.20, 3.76)]
    for (_, start, end), (exp_start, exp_end) in zip(timed, expected, strict=True):
        assert start == pytest.approx(exp_start, abs=1e-6)
        assert end == pytest.approx(exp_end, abs=1e-6)

    shifted = _aligner().align(SCRIPT_TEXT, outputs, valid, 35.0)
    assert shifted is not None
    assert [s for _, s, _ in shifted] == pytest.approx([35.16, 35.64, 37.40, 38.20])

    # Pausa >= 0,8 s quebra o segmento; palavras com espaco inicial (contrato do alignment.py).
    segments = asr_cohere._segments_from_words(timed)
    assert [s.text for s in segments] == ["Bom dia,", "vamos começar."]
    assert [w.word for s in segments for w in s.words] == ["Bom", " dia,", " vamos", " começar."]

    turns = [
        RawDiarizationTurn(start=0.0, end=1.2, speaker=0),
        RawDiarizationTurn(start=2.2, end=4.0, speaker=1),
    ]
    speakers, aligned = align_transcript_and_diarization(segments, turns)
    assert [(s.speaker_key, s.text) for s in aligned] == [
        ("SPEAKER_01", "Bom dia,"),
        ("SPEAKER_02", "vamos começar."),
    ]
    assert len(speakers) == 2
    assert aligned[0].start_sec == pytest.approx(0.16)
    assert aligned[1].start_sec == pytest.approx(2.40)


def test_word_aligner_attaches_unaligned_punctuation() -> None:
    text = ", Bom dia , pessoal"
    words = ["Bom", "dia", "pessoal"]
    outputs = {
        "word_timestamp_logits": _ctc_logits([_labels(w) for w in words], [2, 10, 20], 40),
        "word_boundary_logits": np.zeros((1, 321, 2), dtype=np.float32),
    }
    timed = _aligner().align(text, outputs, 320, 0.0)
    assert timed is not None
    # Pecas sem rotulo de alinhamento (pontuacao isolada) nao se perdem.
    assert [w for w, _, _ in timed] == [", Bom", "dia ,", "pessoal"]
    starts = [s for _, s, _ in timed]
    assert starts == sorted(starts)


def test_word_aligner_returns_none_when_unalignable() -> None:
    outputs = {
        "word_timestamp_logits": np.zeros((1, 2, len(ALIGN_CHARS)), dtype=np.float32),
        "word_boundary_logits": np.zeros((1, 17, 2), dtype=np.float32),
    }
    assert _aligner().align(SCRIPT_TEXT, outputs, 16, 0.0) is None  # 2 quadros p/ 18 rotulos
    assert _aligner().align(", .", outputs, 16, 0.0) is None
    assert _aligner().align(SCRIPT_TEXT, outputs, 0, 0.0) is None


def test_word_aligner_requires_blank_symbol() -> None:
    tokenizer = Tokenizer(tokenizer_models.BPE({"a": 0}, []))
    with pytest.raises(ValueError, match="espaco"):
        CohereWordAligner(_text_tokenizer(), tokenizer, PROCESSOR)


# --- 4 sessoes ORT mockadas -----------------------------------------------------------------------


class _IO:
    def __init__(self, name: str, shape: list[Any] | None = None) -> None:
        self.name = name
        self.shape = shape or []


class _FakeSession:
    def __init__(
        self,
        inputs: list[tuple[str, list[Any] | None]],
        outputs: list[str],
        fn: Callable[[dict[str, np.ndarray]], dict[str, np.ndarray]],
    ) -> None:
        self._inputs = [_IO(name, shape) for name, shape in inputs]
        self._outputs = [_IO(name) for name in outputs]
        self.fn = fn
        self.calls: list[dict[str, np.ndarray]] = []

    def get_inputs(self) -> list[_IO]:
        return self._inputs

    def get_outputs(self) -> list[_IO]:
        return self._outputs

    def run(self, output_names: Any, feeds: dict[str, np.ndarray]) -> list[np.ndarray]:
        assert output_names is None
        assert set(feeds) == {item.name for item in self._inputs}
        self.calls.append(feeds)
        result = self.fn(feeds)
        return [result[item.name] for item in self._outputs]


class _FakeRuntime:
    """Encoder, cache_init, decoder (KV-cache) e alignment com contratos do bundle real."""

    def __init__(self) -> None:
        self.created: list[tuple[str, int, bool]] = []
        self.decoder_calls: list[dict[str, Any]] = []
        self.chunks: list[int] = []
        self.decoder_error: Exception | None = None
        self._step = 0

    def create(self, path: Path, *, cpu_threads: int, enable_mem_arena: bool) -> _FakeSession:
        graph = next(g for g in SESSION_GRAPHS if path.as_posix().endswith(g))
        self.created.append((graph, cpu_threads, enable_mem_arena))
        return {
            GRAPH_ENCODER: self._encoder,
            GRAPH_CACHE_INIT: self._cache_init,
            GRAPH_DECODER: self._decoder,
            GRAPH_ALIGNMENT: self._alignment,
        }[graph]()

    def _encoder(self) -> _FakeSession:
        def run(feeds: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
            features, mask = feeds["input_features"], feeds["input.attention_mask"]
            assert features.dtype == np.float32
            assert features.shape[2] == 128
            assert mask.dtype == np.bool_
            # +2 quadros de padding (mascara 0) para exercitar o `cross_bias` = -1e4.
            frames = (features.shape[1] - 1) // 8 + 1 + 2
            valid = (int(mask.sum()) - 1) // 8 + 1
            enc_mask = np.zeros((1, frames), dtype=np.int32)
            enc_mask[0, :valid] = 1
            hidden = np.zeros((1, frames, 8), dtype=np.float32)
            self.chunks.append(int(mask.sum()))
            return {
                "last_hidden_state": hidden,
                "output.attention_mask": enc_mask,
                "timestamp_hidden": hidden,
                "boundary_hidden": hidden,
            }

        return _FakeSession(
            [("input_features", None), ("input.attention_mask", None)],
            ["last_hidden_state", "output.attention_mask", "timestamp_hidden", "boundary_hidden"],
            run,
        )

    def _cache_init(self) -> _FakeSession:
        def run(feeds: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
            hidden = feeds["encoder_outputs.last_hidden_state"]
            assert feeds["encoder_outputs.attention_mask"].dtype == np.int32
            cache = np.zeros((1, 2, hidden.shape[1], 4), dtype=np.float32)
            return {"cross_attn.0.encoder.key": cache, "cross_attn.0.encoder.value": cache + 1}

        return _FakeSession(
            [("encoder_outputs.last_hidden_state", None), ("encoder_outputs.attention_mask", None)],
            ["cross_attn.0.encoder.key", "cross_attn.0.encoder.value"],
            run,
        )

    def _decoder(self) -> _FakeSession:
        vocab = len(SPECIAL_TOKENS) + len(TEXT_PIECES)
        script = [*SCRIPT, EOS_ID]

        def run(feeds: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
            if self.decoder_error is not None:
                raise self.decoder_error
            past = feeds["past_key_values.0.decoder.key"]
            if past.shape[2] == 0:
                self._step = 0
            ids, positions = feeds["input_ids"], feeds["position_ids"]
            assert ids.dtype == np.int64
            assert positions.dtype == np.int64
            bias = feeds["cross_bias"]
            assert bias.shape == (1, 1, 1, feeds["cross_attn.0.encoder.key"].shape[2])
            self.decoder_calls.append(
                {
                    "input_ids": ids[0].tolist(),
                    "position_ids": positions[0].tolist(),
                    "past": int(past.shape[2]),
                    "bias": sorted(set(bias.reshape(-1).tolist())),
                }
            )
            seq = ids.shape[1]
            logits = np.full((1, seq, vocab), -5.0, dtype=np.float32)
            logits[0, -1, script[self._step]] = 0.0
            self._step += 1
            grow = np.ones((1, 2, seq, 4), dtype=np.float32)
            present = np.concatenate((past, grow), axis=2)
            return {
                "logits": logits,
                "present.0.decoder.key": present,
                "present.0.decoder.value": present,
            }

        return _FakeSession(
            [
                ("input_ids", None),
                ("position_ids", None),
                ("cross_bias", None),
                ("cross_attn.0.encoder.key", None),
                ("cross_attn.0.encoder.value", None),
                ("past_key_values.0.decoder.key", [1, 2, "past", 4]),
                ("past_key_values.0.decoder.value", [1, 2, "past", 4]),
            ],
            ["logits", "present.0.decoder.key", "present.0.decoder.value"],
            run,
        )

    def _alignment(self) -> _FakeSession:
        labels = [_labels(w) for w in ("Bom", "dia,", "vamos", "começar.")]

        def run(feeds: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
            assert feeds["attention_mask"].dtype == np.bool_
            valid = int(feeds["attention_mask"].sum())
            frames = (valid + 7) // 8
            spacing = (frames - 2) // len(labels)
            logits = _ctc_logits(
                labels,
                [1 + k * spacing for k in range(len(labels))],
                feeds["timestamp_hidden"].shape[1],
            )
            boundary = np.zeros((1, feeds["input_features"].shape[1], 2), dtype=np.float32)
            return {"word_timestamp_logits": logits, "word_boundary_logits": boundary}

        return _FakeSession(
            [
                ("timestamp_hidden", None),
                ("boundary_hidden", None),
                ("input_features", None),
                ("attention_mask", None),
            ],
            ["word_timestamp_logits", "word_boundary_logits"],
            run,
        )


def _write_fake_bundle(models_dir: Path) -> Path:
    root = models_dir / COHERE_MODEL_DIRNAME
    for rel in COHERE_REQUIRED_FILES:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"onnx-placeholder")
    bundle = {
        "prompts": {"pt": PROMPTS},
        "eos_token_id": EOS_ID,
        "max_length": 32,
        "max_chunk_samples": 64_000,
        "boundary_search_samples": 16_000,
        "energy_window_samples": 1600,
    }
    (root / "config.json").write_text(json.dumps({"onnx_bundle": bundle}), encoding="utf-8")
    (root / "processor_config.json").write_text(json.dumps(PROCESSOR), encoding="utf-8")
    _frontend_tables().astype("<f4").tofile(root / "frontend.f32")
    _text_tokenizer().save(str(root / "tokenizer.json"))
    _alignment_tokenizer().save(str(root / "alignment_tokenizer" / "tokenizer.json"))
    return root


@pytest.fixture
def fake_runtime(monkeypatch: pytest.MonkeyPatch) -> _FakeRuntime:
    import onnxruntime as ort

    runtime = _FakeRuntime()
    telemetry: list[bool] = []
    monkeypatch.setattr(asr_cohere, "_create_session", runtime.create)
    monkeypatch.setattr(ort, "disable_telemetry_events", lambda: telemetry.append(True))
    runtime.telemetry = telemetry  # type: ignore[attr-defined]
    return runtime


def _two_chunk_audio() -> np.ndarray:
    """7 s com pausa em 3,5-3,6 s: com chunks de 4 s o corte cai em 56 000 amostras."""
    audio = (np.random.default_rng(5).standard_normal(7 * SR) * 0.1).astype(np.float32)
    audio[56_000:57_600] = 0.0
    return audio


@pytest.mark.parametrize("mode", ["verbatim", "clean"])
def test_cohere_engine_mocked_ort_sessions(
    tmp_path: Path, fake_runtime: _FakeRuntime, mode: str
) -> None:
    _write_fake_bundle(tmp_path)
    asr = CohereTranscribeASR(tmp_path, transcript_mode=mode, auto_download=False, cpu_threads=2)
    segments = asr.transcribe(_two_chunk_audio(), SR)

    # 4 sessoes CPU, mem arena so no decoder, telemetria ORT desligada antes.
    assert sorted(fake_runtime.created) == sorted(
        [
            (GRAPH_ENCODER, 2, False),
            (GRAPH_CACHE_INIT, 2, False),
            (GRAPH_DECODER, 2, True),
            (GRAPH_ALIGNMENT, 2, False),
        ]
    )
    assert fake_runtime.telemetry == [True]  # type: ignore[attr-defined]
    # Corte no silencio (amostra 56000): 2 chunks de 3,5 s = 350 quadros validos cada.
    assert fake_runtime.chunks == [350, 350]

    # Decoder guloso: prompt do modo no 1o passo, depois 1 token/passo com KV-cache, para no EOS.
    prompt = PROMPTS[mode]
    per_chunk = len(SCRIPT) + 1
    assert len(fake_runtime.decoder_calls) == 2 * per_chunk
    for chunk in range(2):
        calls = fake_runtime.decoder_calls[chunk * per_chunk : (chunk + 1) * per_chunk]
        assert calls[0]["input_ids"] == prompt
        assert calls[0]["position_ids"] == list(range(len(prompt)))
        assert calls[0]["past"] == 0
        for step, call in enumerate(calls[1:], start=1):
            assert call["input_ids"] == [SCRIPT[step - 1]]
            assert call["position_ids"] == [len(prompt) + step - 1]
            assert call["past"] == len(prompt) + step - 1
        assert calls[0]["bias"] == [-1e4, 0.0]  # quadros do encoder fora da mascara: -1e4

    assert [s.text for s in segments] == [SCRIPT_TEXT, SCRIPT_TEXT]
    assert [w.word for w in segments[0].words] == ["Bom", " dia,", " vamos", " começar."]
    assert segments[0].start >= 0.0
    assert segments[0].end <= 3.5
    assert 3.5 <= segments[1].start <= segments[1].end <= 7.0
    starts = [w.start for s in segments for w in s.words]
    assert starts == sorted(starts)
    assert all(w.start <= w.end for s in segments for w in s.words)

    # Sessoes reutilizadas (lazy) ate `close()`.
    asr.transcribe(_two_chunk_audio(), SR)
    assert len(fake_runtime.created) == 4
    asr.close()
    assert asr._sessions is None
    assert asr._tokenizer is None
    assert asr._aligner is None
    assert asr._tables is None
    asr.transcribe(_two_chunk_audio(), SR)
    assert len(fake_runtime.created) == 8


def test_cohere_engine_fallback_segment_when_alignment_fails(
    tmp_path: Path, fake_runtime: _FakeRuntime, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_fake_bundle(tmp_path)
    monkeypatch.setattr(CohereWordAligner, "align", lambda self, *args, **kwargs: None)
    asr = CohereTranscribeASR(tmp_path, auto_download=False)
    segments = asr.transcribe(_two_chunk_audio(), SR)
    assert [(s.start, s.end, s.text, s.words) for s in segments] == [
        (0.0, 3.5, SCRIPT_TEXT, []),
        (3.5, 7.0, SCRIPT_TEXT, []),
    ]
    turns = [RawDiarizationTurn(start=0.0, end=7.0, speaker=0)]
    _speakers, aligned = align_transcript_and_diarization(segments, turns)
    assert " ".join(s.text for s in aligned) == f"{SCRIPT_TEXT} {SCRIPT_TEXT}"


def test_cohere_engine_wraps_ort_failure_without_paths(
    tmp_path: Path, fake_runtime: _FakeRuntime
) -> None:
    _write_fake_bundle(tmp_path)
    fake_runtime.decoder_error = RuntimeError(f"[ONNXRuntimeError] falha em {tmp_path}")
    asr = CohereTranscribeASR(tmp_path, auto_download=False)
    with pytest.raises(ASRError) as excinfo:
        asr.transcribe(_two_chunk_audio(), SR)
    assert not isinstance(excinfo.value, ASRModelUnavailableError)
    assert excinfo.value.code == ErrorCode.ASR_FAILED
    assert str(tmp_path) not in str(excinfo.value)
    assert excinfo.value.__cause__ is None


def test_cohere_engine_broken_bundle_is_model_unavailable(
    tmp_path: Path, fake_runtime: _FakeRuntime
) -> None:
    root = _write_fake_bundle(tmp_path)
    (root / "config.json").write_text("{ nao e json", encoding="utf-8")
    asr = CohereTranscribeASR(tmp_path, auto_download=False)
    with pytest.raises(ASRModelUnavailableError) as excinfo:
        asr.transcribe(_two_chunk_audio(), SR)
    assert str(tmp_path) not in str(excinfo.value)
    assert fake_runtime.created == []


def test_cohere_engine_unavailable_without_auto_download(tmp_path: Path) -> None:
    def forbidden(url: str, destination: Path) -> None:
        raise AssertionError("auto_download=False nunca baixa")

    asr = CohereTranscribeASR(tmp_path, auto_download=False, downloader=forbidden)
    assert not asr.is_ready()
    assert asr.model_dir == tmp_path / COHERE_MODEL_DIRNAME
    with pytest.raises(ASRModelUnavailableError) as excinfo:
        asr.prepare()
    assert excinfo.value.code == ErrorCode.ASR_MODEL_UNAVAILABLE
    assert str(tmp_path) not in str(excinfo.value)
    with pytest.raises(ASRModelUnavailableError):
        asr.transcribe(_test_audio(1.0), SR)
    assert not (tmp_path / COHERE_MODEL_DIRNAME / "config.json").exists()


def test_cohere_engine_prepare_wraps_model_download_errors(tmp_path: Path) -> None:
    def offline(url: str, destination: Path) -> None:
        raise OSError(f"sem rede: {destination}")

    asr = CohereTranscribeASR(tmp_path, auto_download=True, downloader=offline)
    with pytest.raises(ASRModelUnavailableError) as excinfo:
        asr.prepare()
    assert str(tmp_path) not in str(excinfo.value)
    assert excinfo.value.__cause__ is None
    assert _leftovers(tmp_path) == []


def test_cohere_engine_prepare_downloads_model_when_enabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[Path, Any]] = []

    def fake_ensure(models_dir: Path, downloader: Any = None) -> Path:
        calls.append((models_dir, downloader))
        return _write_fake_bundle(models_dir)

    def hub(url: str, destination: Path) -> None:
        raise AssertionError("nao usado")

    monkeypatch.setattr(asr_cohere, "ensure_cohere_model", fake_ensure)
    asr = CohereTranscribeASR(tmp_path, auto_download=True, downloader=hub)
    assert asr.prepare() == tmp_path / COHERE_MODEL_DIRNAME
    assert calls == [(tmp_path, hub)]
    assert asr.is_ready()
    assert asr.prepare() == tmp_path / COHERE_MODEL_DIRNAME  # pronto: sem novo download
    assert len(calls) == 1


def test_cohere_engine_validates_input(tmp_path: Path) -> None:
    asr = CohereTranscribeASR(tmp_path, auto_download=False)
    with pytest.raises(ValueError, match="16 kHz"):
        asr.transcribe(_test_audio(1.0), 8000)
    with pytest.raises(AudioDecodeError):
        asr.transcribe(np.zeros(0, dtype=np.float32), SR)
    bad = _test_audio(1.0)
    bad[10] = np.nan
    with pytest.raises(ASRError, match="NaN"):
        asr.transcribe(bad, SR)
    with pytest.raises(ValueError, match="Modo"):
        CohereTranscribeASR(tmp_path, transcript_mode="resumo")


def test_decode_merged_stops_at_max_length(caplog: pytest.LogCaptureFixture) -> None:
    runtime = _FakeRuntime()
    decoder = runtime._decoder()

    def never_eos(feeds: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        past = feeds["past_key_values.0.decoder.key"]
        seq = feeds["input_ids"].shape[1]
        logits = np.zeros((1, seq, 20), dtype=np.float32)
        logits[0, -1, 9] = 1.0
        present = np.concatenate((past, np.ones((1, 2, seq, 4), np.float32)), axis=2)
        return {"logits": logits, "present.0.decoder.key": present,
                "present.0.decoder.value": present}

    decoder.fn = never_eos
    cache = {
        "cross_attn.0.encoder.key": np.zeros((1, 2, 3, 4), np.float32),
        "cross_attn.0.encoder.value": np.zeros((1, 2, 3, 4), np.float32),
    }
    with caplog.at_level(logging.WARNING):
        tokens = _decode_merged(
            decoder, cache, np.ones((1, 3), np.int32), [7, 4, 5], eos_token_id=3, max_length=8
        )
    assert tokens == [9] * 5
    assert "limite de tokens" in caplog.text


# --- Factory e erros (asr.py) ---------------------------------------------------------------------


def test_create_asr_factory(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
        cohere_transcript_mode="clean",
        cohere_auto_download=False,
        cpu_threads=3,
    )
    whisper = create_asr("faster_whisper", settings)
    assert isinstance(whisper, FasterWhisperASR)
    assert whisper._model is None  # lazy: nada carregado
    cohere = create_asr(ASRProvider.COHERE_TRANSCRIBE, settings)
    assert isinstance(cohere, CohereTranscribeASR)
    assert cohere.models_dir == tmp_path / "models"
    assert cohere.transcript_mode == "clean"
    assert cohere.auto_download is False
    assert cohere.cpu_threads == 3
    assert cohere._sessions is None
    with pytest.raises(ValueError):
        create_asr("whisperx", settings)


def test_faster_whisper_close_releases_model() -> None:
    asr = FasterWhisperASR("tiny")
    asr._model = object()
    asr.close()
    assert asr._model is None
    asr.close()  # idempotente


def test_asr_error_codes() -> None:
    assert ASRError.code == ErrorCode.ASR_FAILED == "asr_failed"
    assert ASRModelUnavailableError.code == ErrorCode.ASR_MODEL_UNAVAILABLE
    assert issubclass(ASRModelUnavailableError, ASRError)
    assert issubclass(ASRError, RuntimeError)
