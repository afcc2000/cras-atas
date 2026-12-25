"""F3: decode via `imageio-ffmpeg` sem PyAV, upload seguro, modelos, adaptadores ML e alinhamento.

Tudo roda offline e rapido: audio gerado em `tmp_path` (tons NumPy recodificados pelo FFmpeg do
`imageio-ffmpeg`), modelos e runtimes ML substituidos por fakes quando necessario.
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import io
import math
import re
import subprocess
import sys
import tarfile
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from starlette.datastructures import UploadFile
from tests.conftest import FakeASR, FakeDiarizer
from tests.fixtures.generate_synthetic_meeting import (
    FORMAT_CODEC_ARGS,
    generate_encoded_audio,
    generate_tone_wav,
)

from cras_atas.config import Settings
from cras_atas.schemas import ErrorCode, RawASRSegment, RawDiarizationTurn, WordTimestamp
from cras_atas.services import alignment, asr, audio, diarization, models
from cras_atas.services.alignment import align_transcript_and_diarization
from cras_atas.services.audio import (
    ALLOWED_EXTENSIONS,
    AudioDecodeError,
    AudioValidationError,
    decode_to_pcm16k_mono,
    probe_audio_file,
    resolve_ffmpeg_exe,
    save_uploaded_audio,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
UUID4_AUDIO_NAME = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\.(m4a|mp3|wav|webm|ogg)$"
)
TONE_SECONDS = 2.0
DURATION_TOLERANCE_SEC = 0.15


# --- Fixtures ---------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def encoded_audio(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Tom estereo 44,1 kHz recodificado em todos os formatos contratados (gerado uma vez)."""
    base = tmp_path_factory.mktemp("encoded")
    source = generate_tone_wav(base / "source.wav", duration_sec=TONE_SECONDS)
    return {
        case: generate_encoded_audio(source, base / f"{case}{ext}", codec_args)
        for case, (ext, codec_args) in FORMAT_CODEC_ARGS.items()
    }


class SpyUpload:
    """UploadFile minimo que registra o tamanho de cada leitura (prova o streaming)."""

    def __init__(self, data: bytes, filename: str | None) -> None:
        self._buffer = io.BytesIO(data)
        self.filename = filename
        self.read_sizes: list[int] = []

    async def read(self, size: int = -1) -> bytes:
        self.read_sizes.append(size)
        return self._buffer.read(size)


def _upload(data: bytes, filename: str | None) -> UploadFile:
    return UploadFile(file=io.BytesIO(data), filename=filename)


def _save(upload: Any, meeting_id: str, root: Path, max_bytes: int = 50 * 1024 * 1024) -> Any:
    return asyncio.run(save_uploaded_audio(upload, meeting_id, root, max_bytes))


def _files_under(root: Path) -> list[Path]:
    return [p for p in root.rglob("*") if p.is_file()] if root.exists() else []


# --- Dependencias: PyAV fisicamente ausente -----------------------------------------------------


def test_av_physically_absent_from_venv_and_lockfile() -> None:
    assert importlib.util.find_spec("av") is None
    lock = (REPO_ROOT / "uv.lock").read_text(encoding="utf-8")
    assert re.search(r'^name = "av"$', lock, flags=re.MULTILINE) is None
    assert re.search(r'^name = "imageio-ffmpeg"\nversion = "0\.8\.2"$', lock, flags=re.MULTILINE)
    for platform_tag in ("win_amd64", "manylinux_2_28_x86_64"):
        assert f"imageio_ffmpeg-0.8.2-py3-none-{platform_tag}.whl" in lock
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'exclude-dependencies = ["av"]' in pyproject
    assert '"imageio-ffmpeg>=0.5"' in pyproject
    assert '"av' not in pyproject.replace('["av"]', "")


def test_faster_whisper_imports_through_adapter_without_av() -> None:
    asr.install_faster_whisper_audio_adapter()
    asr.install_faster_whisper_audio_adapter()  # idempotente
    import faster_whisper
    from faster_whisper import WhisperModel

    assert WhisperModel is not None
    assert asr.is_audio_adapter_installed()
    adapter = sys.modules["faster_whisper.audio"]
    assert adapter.decode_audio is asr.decode_audio
    assert adapter.pad_or_trim is asr.pad_or_trim
    assert faster_whisper.decode_audio is asr.decode_audio
    assert "av" not in sys.modules


def test_pad_or_trim_matches_faster_whisper_contract() -> None:
    features = np.arange(2 * 5, dtype=np.float32).reshape(2, 5)
    padded = asr.pad_or_trim(features, length=8)
    assert padded.shape == (2, 8)
    assert np.array_equal(padded[:, :5], features)
    assert not padded[:, 5:].any()
    trimmed = asr.pad_or_trim(features, length=3)
    assert np.array_equal(trimmed, features[:, :3])
    assert asr.pad_or_trim(features, length=1, axis=0).shape == (1, 5)
    assert asr.pad_or_trim(features, length=5) is features


# --- FFmpeg via imageio-ffmpeg ------------------------------------------------------------------


def test_resolve_ffmpeg_exe_uses_bundled_wheel_binary() -> None:
    exe = Path(resolve_ffmpeg_exe())
    assert exe.is_file()
    assert "imageio_ffmpeg" in exe.parts
    version = subprocess.run(  # noqa: S603 - binario do proprio wheel, argumentos fixos
        [str(exe), "-version"], capture_output=True, timeout=30, check=False
    )
    assert version.returncode == 0
    assert version.stdout.startswith(b"ffmpeg version")


def test_resolve_ffmpeg_exe_honors_imageio_env_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    custom = tmp_path / "ffmpeg-local.exe"
    monkeypatch.setenv("IMAGEIO_FFMPEG_EXE", str(custom))
    assert resolve_ffmpeg_exe() == str(custom)


def test_resolve_ffmpeg_exe_failure_is_readable(monkeypatch: pytest.MonkeyPatch) -> None:
    import imageio_ffmpeg

    def _boom() -> str:
        raise RuntimeError("No ffmpeg exe could be found")

    monkeypatch.setattr(imageio_ffmpeg, "get_ffmpeg_exe", _boom)
    with pytest.raises(AudioDecodeError) as excinfo:
        resolve_ffmpeg_exe()
    assert excinfo.value.code == "audio_decode_failed"
    assert "IMAGEIO_FFMPEG_EXE" in str(excinfo.value)


def test_codec_matrix_covers_all_contracted_audio_formats() -> None:
    contracted = frozenset({".m4a", ".mp3", ".wav", ".webm", ".ogg"})
    assert contracted == ALLOWED_EXTENSIONS
    assert {ext for ext, _ in FORMAT_CODEC_ARGS.values()} == ALLOWED_EXTENSIONS


@pytest.mark.parametrize("case", sorted(FORMAT_CODEC_ARGS))
def test_decode_audio_formats_to_16k_mono_float32(
    case: str, encoded_audio: dict[str, Path]
) -> None:
    path = encoded_audio[case]
    probe_audio_file(path)
    samples, duration = decode_to_pcm16k_mono(path)
    assert samples.dtype == np.float32
    assert samples.ndim == 1
    assert samples.flags.writeable
    assert duration == pytest.approx(samples.size / 16000)
    assert duration == pytest.approx(TONE_SECONDS, abs=DURATION_TOLERANCE_SEC)
    peak = float(np.max(np.abs(samples)))
    assert 0.1 < peak <= 1.01
    assert np.isfinite(samples).all()


def test_decode_audio_resamples_44k_stereo_to_16k_mono(tmp_path: Path) -> None:
    source = generate_tone_wav(tmp_path / "stereo.wav", duration_sec=1.0, sample_rate=44100)
    samples, duration = decode_to_pcm16k_mono(source)
    assert samples.size == 16000
    assert duration == pytest.approx(1.0)
    samples_8k, duration_8k = decode_to_pcm16k_mono(source, sample_rate=8000)
    assert samples_8k.size == 8000
    assert duration_8k == pytest.approx(1.0)


def test_faster_whisper_decode_audio_adapter_paths_streams_and_stereo(tmp_path: Path) -> None:
    source = generate_tone_wav(tmp_path / "stereo.wav", duration_sec=1.0, sample_rate=44100)
    from_path = asr.decode_audio(str(source))
    assert isinstance(from_path, np.ndarray)
    assert from_path.dtype == np.float32
    assert from_path.size == 16000
    with open(source, "rb") as fh:
        from_stream = asr.decode_audio(fh)
    assert isinstance(from_stream, np.ndarray)
    assert np.allclose(from_stream, from_path)
    left, right = asr.decode_audio(source, split_stereo=True)
    assert left.size == right.size == 16000
    assert not np.allclose(left, right)  # 440 Hz x 660 Hz: canais distintos
    with pytest.raises(TypeError):
        asr.decode_audio(12345)  # type: ignore[arg-type]


@pytest.mark.parametrize("ext", sorted(ALLOWED_EXTENSIONS))
def test_corrupted_audio_rejected_by_probe_and_decode(ext: str, tmp_path: Path) -> None:
    path = tmp_path / f"corrompido{ext}"
    path.write_bytes(np.random.default_rng(42).bytes(4096))
    with pytest.raises(AudioValidationError) as probe_exc:
        probe_audio_file(path)
    assert probe_exc.value.code == ErrorCode.INVALID_AUDIO
    with pytest.raises(AudioDecodeError) as decode_exc:
        decode_to_pcm16k_mono(path)
    assert decode_exc.value.code == "audio_decode_failed"
    for exc in (probe_exc.value, decode_exc.value):
        assert str(tmp_path) not in str(exc)
        assert path.name not in str(exc)


def test_truncated_wav_header_and_missing_file_rejected(tmp_path: Path) -> None:
    header_only = tmp_path / "header.wav"
    header_only.write_bytes(b"RIFF\x00\x00\x00\x00WAVE")
    with pytest.raises(AudioValidationError):
        probe_audio_file(header_only)
    with pytest.raises(AudioDecodeError):
        decode_to_pcm16k_mono(header_only)
    with pytest.raises(AudioDecodeError):
        decode_to_pcm16k_mono(tmp_path / "inexistente.wav")
    with pytest.raises(AudioValidationError):
        probe_audio_file(tmp_path / "inexistente.wav")


def test_ffmpeg_audio_invocation_is_shell_free_with_fixed_args(
    monkeypatch: pytest.MonkeyPatch, encoded_audio: dict[str, Path]
) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    real_run = subprocess.run

    def _spy(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append((list(args), dict(kwargs)))
        return real_run(args, **kwargs)

    monkeypatch.setattr(audio.subprocess, "run", _spy)
    path = encoded_audio["webm_opus"]
    probe_audio_file(path)
    decode_to_pcm16k_mono(path)
    assert len(calls) == 2
    for args, kwargs in calls:
        assert all(isinstance(a, str) for a in args)
        assert kwargs["shell"] is False
        assert kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs["timeout"] > 0
        assert args[1] == "-nostdin"
        input_arg = args[args.index("-i") + 1]
        assert Path(input_arg).is_absolute()
        assert args[-3:] == ["-f", "f32le", "pipe:1"]
    probe_args, probe_kwargs = calls[0]
    assert probe_args[probe_args.index("-t") + 1] == "1"
    assert probe_kwargs["timeout"] == audio.PROBE_TIMEOUT_SEC
    assert calls[1][1]["timeout"] == audio.DECODE_TIMEOUT_SEC
    assert "-t" not in calls[1][0]


def test_ffmpeg_timeout_becomes_clean_audio_error(
    monkeypatch: pytest.MonkeyPatch, encoded_audio: dict[str, Path]
) -> None:
    def _timeout(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(cmd=args, timeout=kwargs["timeout"])

    monkeypatch.setattr(audio.subprocess, "run", _timeout)
    path = encoded_audio["wav"]
    with pytest.raises(AudioValidationError) as probe_exc:
        probe_audio_file(path)
    assert probe_exc.value.code == ErrorCode.INVALID_AUDIO
    with pytest.raises(AudioDecodeError) as decode_exc:
        decode_to_pcm16k_mono(path)
    assert decode_exc.value.__cause__ is None
    assert decode_exc.value.__suppress_context__


def test_decode_audio_with_no_samples_fails(
    monkeypatch: pytest.MonkeyPatch, encoded_audio: dict[str, Path]
) -> None:
    def _empty(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args, 0, stdout=b"\x00\x00", stderr=b"")

    monkeypatch.setattr(audio.subprocess, "run", _empty)
    with pytest.raises(AudioDecodeError):
        decode_to_pcm16k_mono(encoded_audio["wav"])
    with pytest.raises(AudioValidationError):
        probe_audio_file(encoded_audio["wav"])


# --- Upload seguro (streaming + limite + UUID v4) ------------------------------------------------


@pytest.mark.parametrize("case", sorted(FORMAT_CODEC_ARGS))
def test_upload_accepts_contracted_audio_with_uuid4_name(
    case: str, encoded_audio: dict[str, Path], tmp_path: Path
) -> None:
    data = encoded_audio[case].read_bytes()
    ext = FORMAT_CODEC_ARGS[case][0]
    meeting_id = str(uuid.uuid4())
    root = tmp_path / "audio"
    hostile_name = f"..\\../-i evil;rm -rf $HOME{ext.upper()}"
    path, mime, size = _save(_upload(data, hostile_name), meeting_id, root)
    assert path.parent == root / meeting_id
    assert UUID4_AUDIO_NAME.match(path.name)
    assert uuid.UUID(path.stem).version == 4
    assert path.suffix == ext
    assert "evil" not in str(path)
    assert size == len(data)
    assert path.read_bytes() == data
    assert mime == audio.AUDIO_MIME_TYPES[ext]
    assert _files_under(root) == [path]


def test_upload_streams_in_1mb_chunks(tmp_path: Path) -> None:
    source = generate_tone_wav(tmp_path / "longo.wav", duration_sec=15.0)
    data = source.read_bytes()
    assert len(data) > 2 * audio.UPLOAD_CHUNK_BYTES
    spy = SpyUpload(data, "reuniao.wav")
    path, mime, size = _save(spy, str(uuid.uuid4()), tmp_path / "audio")
    assert size == len(data)
    assert mime == "audio/wav"
    assert spy.read_sizes
    assert all(s == audio.UPLOAD_CHUNK_BYTES for s in spy.read_sizes)
    assert len(spy.read_sizes) >= 3
    assert path.read_bytes() == data


@pytest.mark.parametrize(
    "filename",
    ["malware.exe", "video.mp4", "sem_extensao", "", None, "audio.wav.exe", "nota.txt"],
)
def test_upload_rejects_unsupported_audio_format(filename: str | None, tmp_path: Path) -> None:
    root = tmp_path / "audio"
    with pytest.raises(AudioValidationError) as excinfo:
        _save(_upload(b"conteudo", filename), str(uuid.uuid4()), root)
    assert excinfo.value.code == ErrorCode.UNSUPPORTED_FORMAT
    assert not root.exists()


def test_upload_rejects_too_large_and_cleans_up(
    encoded_audio: dict[str, Path], tmp_path: Path
) -> None:
    data = encoded_audio["wav"].read_bytes()
    root = tmp_path / "audio"
    with pytest.raises(AudioValidationError) as excinfo:
        _save(_upload(data, "grande.wav"), str(uuid.uuid4()), root, max_bytes=len(data) - 1)
    assert excinfo.value.code == ErrorCode.FILE_TOO_LARGE
    assert _files_under(root) == []
    assert list(root.iterdir()) == []


def test_upload_rejects_empty_audio_file(tmp_path: Path) -> None:
    root = tmp_path / "audio"
    with pytest.raises(AudioValidationError) as excinfo:
        _save(_upload(b"", "vazio.m4a"), str(uuid.uuid4()), root)
    assert excinfo.value.code == ErrorCode.EMPTY_FILE
    assert _files_under(root) == []


def test_upload_rejects_corrupted_audio_and_keeps_existing_files(tmp_path: Path) -> None:
    root = tmp_path / "audio"
    meeting_id = str(uuid.uuid4())
    existing = root / meeting_id / "anterior.wav"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"preexistente")
    with pytest.raises(AudioValidationError) as excinfo:
        _save(_upload(b"isto nao e audio" * 64, "corrompido.webm"), meeting_id, root)
    assert excinfo.value.code == ErrorCode.INVALID_AUDIO
    assert _files_under(root) == [existing]


@pytest.mark.parametrize("meeting_id", ["../fora", "nao-e-uuid", "", "..\\x"])
def test_upload_rejects_invalid_meeting_id(meeting_id: str, tmp_path: Path) -> None:
    root = tmp_path / "audio"
    with pytest.raises(ValueError, match="meeting_id"):
        _save(_upload(b"x", "ok.wav"), meeting_id, root)
    assert not root.exists()


# --- Modelos (SHA-256, download atomico, CLI) ----------------------------------------------------


def _ps1_hashes() -> set[str]:
    script = (REPO_ROOT / "scripts" / "download-models.ps1").read_text(encoding="utf-8")
    return {h.lower() for h in re.findall(r"'([0-9A-Fa-f]{64})'", script)}


def test_model_pins_match_download_script() -> None:
    assert _ps1_hashes() == {
        models.SEGMENTATION_ARCHIVE_SHA256,
        models.SEGMENTATION_MODEL_SHA256,
        models.EMBEDDING_SHA256,
    }
    script = (REPO_ROOT / "scripts" / "download-models.ps1").read_text(encoding="utf-8")
    for url in (models.SEGMENTATION_ARCHIVE_URL, models.EMBEDDING_URL):
        assert url.startswith("https://github.com/k2-fsa/sherpa-onnx/releases/download/")
        assert url in script


def test_https_only_model_download(tmp_path: Path) -> None:
    with pytest.raises(models.ModelError):
        models._https_download("http://example.invalid/model.onnx", tmp_path / "x")


def _fake_model_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, embedding_bytes: bytes = b"emb-model"
) -> dict[str, int]:
    seg_bytes = b"seg-model-int8"
    archive = tmp_path / "release.tar.bz2"
    with tarfile.open(archive, "w:bz2") as tar:
        info = tarfile.TarInfo("sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx")
        info.size = len(seg_bytes)
        tar.addfile(info, io.BytesIO(seg_bytes))
    archive_bytes = archive.read_bytes()
    monkeypatch.setattr(
        models, "SEGMENTATION_ARCHIVE_SHA256", hashlib.sha256(archive_bytes).hexdigest()
    )
    monkeypatch.setattr(models, "SEGMENTATION_MODEL_SHA256", hashlib.sha256(seg_bytes).hexdigest())
    monkeypatch.setattr(models, "EMBEDDING_SHA256", hashlib.sha256(b"emb-model").hexdigest())
    counter = {"downloads": 0}

    def _downloader(url: str, destination: Path) -> None:
        counter["downloads"] += 1
        payload = archive_bytes if url == models.SEGMENTATION_ARCHIVE_URL else embedding_bytes
        destination.write_bytes(payload)

    monkeypatch.setattr(models, "_https_download", _downloader)
    return counter


def test_ensure_diarization_models_downloads_verifies_and_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    counter = _fake_model_release(tmp_path, monkeypatch)
    models_dir = tmp_path / "models"
    segmentation, embedding = models.ensure_diarization_models(models_dir)
    assert segmentation.read_bytes() == b"seg-model-int8"
    assert embedding.read_bytes() == b"emb-model"
    assert counter["downloads"] == 2
    leftovers = [p.name for p in models_dir.rglob("*") if ".part" in p.name or ".extract" in p.name]
    assert leftovers == []
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", models_dir=str(models_dir))
    assert (segmentation, embedding) == (
        settings.segmentation_model_path(),
        settings.embedding_model_path(),
    )
    assert settings.is_diarization_ready()
    assert models.ensure_diarization_models(models_dir) == (segmentation, embedding)
    assert counter["downloads"] == 2  # cache valido: nenhum download novo


def test_ensure_diarization_models_rejects_bad_sha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_model_release(tmp_path, monkeypatch, embedding_bytes=b"adulterado")
    models_dir = tmp_path / "models"
    with pytest.raises(models.ModelError, match="SHA-256"):
        models.ensure_embedding_model(models_dir)
    assert [p for p in models_dir.rglob("*") if p.is_file()] == []


def test_models_cli_reports_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_model_release(tmp_path, monkeypatch, embedding_bytes=b"adulterado")
    code = models.main(["download", "--models-dir", str(tmp_path / "m"), "--skip-whisper"])
    assert code == 1


# --- Adaptadores ML (sem carregar modelos reais) -------------------------------------------------


def test_convert_whisper_segments_to_dtos() -> None:
    word = SimpleNamespace(start=0.5, end=0.9, word=" Bom", probability=1.2)
    blank_word = SimpleNamespace(start=0.9, end=1.0, word="  ", probability=0.5)
    segments = [
        SimpleNamespace(
            start=0.5, end=1.0, text="  Bom dia. ", words=[word, blank_word], avg_logprob=-0.1
        ),
        SimpleNamespace(start=1.0, end=1.5, text="   ", words=[], avg_logprob=-0.2),
        SimpleNamespace(start=2.0, end=1.0, text="Fim", words=None, avg_logprob=None),
    ]
    converted = asr.convert_whisper_segments(segments)
    assert [s.text for s in converted] == ["Bom dia.", "Fim"]
    first = converted[0]
    assert first.confidence == pytest.approx(math.exp(-0.1))
    assert [w.word for w in first.words] == [" Bom"]
    assert first.words[0].probability == 1.0
    assert converted[1].end >= converted[1].start
    assert converted[1].confidence is None


class _FakeWhisperModel:
    def __init__(self) -> None:
        self.calls: list[tuple[np.ndarray, dict[str, Any]]] = []

    def transcribe(self, audio_in: np.ndarray, **kwargs: Any) -> tuple[Any, Any]:
        self.calls.append((audio_in, kwargs))
        seg = SimpleNamespace(start=0.0, end=1.0, text="Bom dia", words=[], avg_logprob=-0.05)
        return iter([seg]), SimpleNamespace(language="pt")


def test_faster_whisper_asr_transcribe_contract() -> None:
    engine = asr.FasterWhisperASR("tiny", cpu_threads=2)
    fake = _FakeWhisperModel()
    engine._model = fake
    assert isinstance(engine, asr.ASRProtocol)
    result = engine.transcribe(np.zeros((1600, 1), dtype=np.float64))
    assert [s.text for s in result] == ["Bom dia"]
    audio_in, kwargs = fake.calls[0]
    assert audio_in.dtype == np.float32
    assert audio_in.ndim == 1
    assert kwargs == {"language": "pt", "vad_filter": True, "word_timestamps": True}
    with pytest.raises(ValueError, match="16 kHz"):
        engine.transcribe(np.zeros(10, dtype=np.float32), sample_rate=8000)
    with pytest.raises(AudioDecodeError):
        engine.transcribe(np.zeros(0, dtype=np.float32))


def test_faster_whisper_asr_prefers_local_cache_then_downloads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    engine = asr.FasterWhisperASR("tiny", whisper_cache_dir=tmp_path / "whisper")
    flags: list[bool] = []
    sentinel = object()

    def _create(*, local_files_only: bool) -> Any:
        flags.append(local_files_only)
        if local_files_only:
            raise FileNotFoundError("modelo nao esta no cache")
        return sentinel

    monkeypatch.setattr(engine, "_create_model", _create)
    assert engine._load_model() is sentinel
    assert engine._load_model() is sentinel
    assert flags == [True, False]
    assert (tmp_path / "whisper").is_dir()


def test_ml_adapters_from_settings(settings: Settings) -> None:
    engine = asr.FasterWhisperASR.from_settings(settings)
    assert engine.model_size == settings.whisper_model
    assert engine.compute_type == "int8"
    assert engine.cpu_threads == settings.effective_cpu_threads
    assert engine.whisper_cache_dir == settings.whisper_cache_dir()
    diarizer = diarization.SherpaOnnxDiarizer.from_settings(settings)
    assert diarizer.segmentation_model == settings.segmentation_model_path()
    assert diarizer.embedding_model == settings.embedding_model_path()
    assert diarizer.threshold == pytest.approx(0.55)
    assert isinstance(diarizer, diarization.DiarizerProtocol)
    assert isinstance(FakeDiarizer(), diarization.DiarizerProtocol)
    assert isinstance(FakeASR(), asr.ASRProtocol)


def test_diarization_clusters_and_config(tmp_path: Path) -> None:
    assert diarization.num_clusters_for(None) == -1
    assert diarization.num_clusters_for(2) == 2
    for invalid in (0, 21):
        with pytest.raises(ValueError):
            diarization.num_clusters_for(invalid)
    diarizer = diarization.SherpaOnnxDiarizer(
        tmp_path / "seg.onnx", tmp_path / "emb.onnx", threshold=0.7, num_threads=3
    )
    config = diarizer.build_config(2)
    assert config.clustering.num_clusters == 2
    assert config.clustering.threshold == pytest.approx(0.7)
    assert config.segmentation.provider == "cpu"
    assert config.embedding.provider == "cpu"
    assert config.segmentation.num_threads == 3
    assert config.min_duration_on == pytest.approx(0.3)
    assert config.min_duration_off == pytest.approx(0.5)


def test_diarization_missing_models_fail_cleanly(tmp_path: Path) -> None:
    diarizer = diarization.SherpaOnnxDiarizer(tmp_path / "seg.onnx", tmp_path / "emb.onnx")
    with pytest.raises(diarization.DiarizationError) as excinfo:
        diarizer.diarize(np.zeros(16000, dtype=np.float32))
    assert str(tmp_path) not in str(excinfo.value)
    assert "download-models.ps1" in str(excinfo.value)


# --- Alinhamento temporal deterministico ---------------------------------------------------------


def _words(*items: tuple[float, float, str]) -> list[WordTimestamp]:
    return [WordTimestamp(start=s, end=e, word=w, probability=0.9) for s, e, w in items]


def _turn(start: float, end: float, speaker: int) -> RawDiarizationTurn:
    return RawDiarizationTurn(start=start, end=end, speaker=speaker)


def test_alignment_with_fake_pipeline_two_speakers() -> None:
    speakers, segments = align_transcript_and_diarization(
        FakeASR().segments, FakeDiarizer().turns
    )
    assert [(s.speaker_key, s.default_label) for s in speakers] == [
        ("SPEAKER_01", "Falante 1"),
        ("SPEAKER_02", "Falante 2"),
    ]
    assert [(s.speaker_key, s.text) for s in segments] == [
        ("SPEAKER_01", "Bom dia, vamos comecar."),
        ("SPEAKER_02", "Decidimos adiar a entrega."),
    ]
    assert [s.seq_index for s in segments] == [0, 1]


def test_alignment_labels_follow_first_appearance() -> None:
    asr_segments = [
        RawASRSegment(start=0.0, end=2.0, text="primeiro"),
        RawASRSegment(start=4.0, end=6.0, text="segundo"),
        RawASRSegment(start=8.0, end=10.0, text="terceiro"),
    ]
    turns = [_turn(0.0, 2.0, 7), _turn(4.0, 6.0, 3), _turn(8.0, 10.0, 7)]
    speakers, segments = align_transcript_and_diarization(asr_segments, turns)
    assert [s.speaker_key for s in segments] == ["SPEAKER_01", "SPEAKER_02", "SPEAKER_01"]
    assert [(s.speaker_key, s.segment_count) for s in speakers] == [
        ("SPEAKER_01", 2),
        ("SPEAKER_02", 1),
    ]
    assert speakers[0].talk_time_sec == pytest.approx(4.0)


def test_alignment_splits_segment_by_word_level_speaker() -> None:
    segment = RawASRSegment(
        start=0.0,
        end=4.0,
        text="Bom dia. Obrigada.",
        words=_words((0.0, 0.5, " Bom"), (0.5, 1.0, " dia."), (2.6, 3.4, " Obrigada.")),
    )
    turns = [_turn(0.0, 1.2, 0), _turn(2.5, 4.0, 1)]
    speakers, segments = align_transcript_and_diarization([segment], turns)
    assert [(s.speaker_key, s.text, s.start_sec, s.end_sec) for s in segments] == [
        ("SPEAKER_01", "Bom dia.", 0.0, 1.0),
        ("SPEAKER_02", "Obrigada.", 2.6, 3.4),
    ]
    assert len(speakers) == 2
    assert segments[0].confidence == pytest.approx(0.9)


@pytest.mark.parametrize(("gap", "expected_segments"), [(1.0, 1), (1.2, 1), (1.5, 2)])
def test_alignment_merges_same_speaker_within_gap(gap: float, expected_segments: int) -> None:
    asr_segments = [
        RawASRSegment(start=0.0, end=2.0, text="parte um"),
        RawASRSegment(start=2.0 + gap, end=4.0 + gap, text="parte dois"),
    ]
    turns = [_turn(0.0, 10.0, 0)]
    _speakers, segments = align_transcript_and_diarization(asr_segments, turns)
    assert len(segments) == expected_segments
    if expected_segments == 1:
        assert segments[0].text == "parte um parte dois"
        assert segments[0].end_sec == pytest.approx(4.0 + gap)


def test_alignment_caps_merged_segment_length() -> None:
    asr_segments = [
        RawASRSegment(start=float(i * 5), end=float(i * 5 + 5), text=f"frase {i}")
        for i in range(10)
    ]
    _speakers, segments = align_transcript_and_diarization(
        asr_segments, [_turn(0.0, 50.0, 0)], max_segment_sec=20.0
    )
    assert len(segments) == 3
    assert all(s.end_sec - s.start_sec <= 20.0 for s in segments)
    assert " ".join(s.text for s in segments) == " ".join(f"frase {i}" for i in range(10))


def test_alignment_merges_diarization_turns_and_uses_nearest_turn() -> None:
    # Palavra cai no silencio entre turnos de falantes diferentes: vai para o turno mais proximo.
    segment = RawASRSegment(
        start=0.0,
        end=6.0,
        text="a b c",
        words=_words((0.0, 1.0, " a"), (3.1, 3.3, " b"), (5.0, 6.0, " c")),
    )
    turns = [_turn(0.0, 1.0, 0), _turn(1.5, 2.9, 0), _turn(4.5, 6.0, 1)]
    _speakers, segments = align_transcript_and_diarization([segment], turns)
    assert [(s.speaker_key, s.text) for s in segments] == [
        ("SPEAKER_01", "a b"),
        ("SPEAKER_02", "c"),
    ]


def test_alignment_without_diarization_is_single_speaker() -> None:
    speakers, segments = align_transcript_and_diarization(FakeASR().segments, [])
    assert [s.speaker_key for s in speakers] == ["SPEAKER_01"]
    assert {s.speaker_key for s in segments} == {"SPEAKER_01"}
    assert align_transcript_and_diarization([], []) == ([], [])


def test_alignment_is_deterministic_and_ordered() -> None:
    asr_segments = [
        RawASRSegment(
            start=3.0, end=3.0, text="instante", words=_words((3.0, 3.0, " instante"))
        ),
        RawASRSegment(start=0.0, end=1.0, text="inicio"),
        RawASRSegment(start=5.0, end=6.0, text="   "),
    ]
    turns = [_turn(2.0, 4.0, 1), _turn(0.0, 2.0, 1), _turn(2.0, 4.0, 0)]
    first = align_transcript_and_diarization(asr_segments, turns, merge_gap_sec=0.5)
    second = align_transcript_and_diarization(list(reversed(asr_segments)), turns, 0.5)

    def _strip(result: Any) -> Any:
        speakers, segments = result
        return speakers, [s.model_dump(exclude={"id"}) for s in segments]

    assert _strip(first) == _strip(second)
    _speakers, segments = first
    assert [s.text for s in segments] == ["inicio", "instante"]
    assert all(s.start_sec < s.end_sec for s in segments)
    starts = [s.start_sec for s in segments]
    assert starts == sorted(starts)
    assert len({s.id for s in segments}) == len(segments)


def test_alignment_rejects_invalid_parameters() -> None:
    with pytest.raises(ValueError):
        align_transcript_and_diarization([], [], merge_gap_sec=-0.1)
    with pytest.raises(ValueError):
        align_transcript_and_diarization([], [], max_segment_sec=0)
    assert alignment.speaker_key_for(1) == "SPEAKER_01"
    assert alignment.default_label_for(12) == "Falante 12"
