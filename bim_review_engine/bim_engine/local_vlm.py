"""WP4A — controlled local visual-language model adapter (llama.cpp + mtmd).

This module is the *only* place that knows how a local GGUF vision model is
started and called. It plugs into the existing provider-neutral interface
(:class:`bim_engine.vision.VisualModelProvider`) so the rest of the engine keeps
using the same request/response contract, validation and evidence pipeline.

Design boundaries (deliberate):

* **Loopback only.** ``llama-server`` is bound to ``127.0.0.1`` on an ephemeral
  port. There is no cloud fallback, no API key and no telemetry.
* **Bundled-assets discipline.** A JSON manifest identifies the exact model,
  mmproj projector, quantization, SHA-256 digests and runtime build. The adapter
  refuses missing, oversized/short or hash-mismatched files. A frozen build
  refuses this path entirely because WP4A does not package model weights.
* **No engineering authority.** The adapter returns text. Schema validation and
  any engineering decision belong to the caller. The model never writes
  comparisons or findings.
* **Bounded lifecycle.** One server process per assist pass, one request at a
  time, explicit timeouts, cancellation and a ``finally`` shutdown.

The runtime assets may live outside the repository (development/benchmark
storage); WP4A does not package them. See ``snapshots/wp4a`` for the manifest and
evidence.
"""

from __future__ import annotations

import base64
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from .constants import (
    VRESP_ERROR,
    VRESP_INCOMPLETE,
    VRESP_OK,
    VRESP_REFUSED,
    VRESP_TIMEOUT,
)
from .discovery import sha256_file
from .vision import (
    PROVIDER_LLAMA_CPP_LOCAL,
    ImageInput,
    ProviderCapabilities,
    VisionConfigError,
    VisionRequest,
    VisionResponse,
    VisionUsage,
    VisualModelProvider,
)

LOCAL_VLM_ADAPTER_VERSION = "1.0.0"
LOCAL_VLM_MANIFEST_VERSION = "1.0.0"
LOCAL_VLM_PROMPT_FAMILY = "local_candidate_selection"

#: The exact tested runtime family (WP3). A different build is allowed only when
#: the manifest states it explicitly; it is never assumed compatible.
KNOWN_RUNTIME_BUILD_PREFIX = "b12017"

_TRUTHY = {"1", "true", "yes", "on"}
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

# The local runtime child needs only what the OS and the runtime require to
# start. It never needs provider, consent, data-root or application
# configuration. This is an allowlist with the same rule ``ocr_worker`` applies
# to its inference child: a credential whose name was never copied cannot leak,
# and a dynamically named one (e.g. ``MY_PROVIDER_AUTH``) is not copied either.
_CHILD_ENV_ALLOW = frozenset(
    {
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "WINDIR",
        "PATH",
        "PATHEXT",
        "TEMP",
        "TMP",
        "TMPDIR",
        "COMSPEC",
        "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE",
        "PROCESSOR_IDENTIFIER",
        "OS",
    }
)

_CHILD_ENV_FORBIDDEN_SUFFIXES = ("_KEY", "_KEY_ID", "_SECRET", "_TOKEN", "_PASSWORD")

_CHILD_ENV_FORBIDDEN_TOKENS = (
    "API_KEY",
    "APIKEY",
    "API-KEY",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "TOKEN",
    "CREDENTIAL",
    "AUTHORIZATION",
    "BEARER",
    "ACCESS_KEY",
    "PRIVATE_KEY",
    "AUTH",
)


def _forbidden_env_name(name: str) -> bool:
    upper = str(name).upper()
    if upper.endswith(_CHILD_ENV_FORBIDDEN_SUFFIXES):
        return True
    return any(token in upper for token in _CHILD_ENV_FORBIDDEN_TOKENS)


def _server_environment(extra: Mapping[str, str] | None = None) -> dict[str, str]:
    """Build the local runtime child environment from an allowlist only."""

    env: dict[str, str] = {}
    for name, value in os.environ.items():
        if str(name).upper() in _CHILD_ENV_ALLOW:
            env[name] = value
    for name, value in (extra or {}).items():
        key = str(name)
        if _forbidden_env_name(key):
            continue
        env[key] = str(value)
    return env


class LocalVlmError(RuntimeError):
    """A local VLM asset/runtime problem (never a cloud or provider error)."""


class LocalVlmUnavailable(LocalVlmError):
    """The model or runtime cannot be used. The caller must degrade, not fall back."""

    def __init__(self, code: str, message: str, *, detail: str | None = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.detail = detail

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class LocalVlmAssets:
    """A verified local model bundle (weights + vision projector + runtime)."""

    model_id: str
    revision: str
    quantization: str
    model_path: Path
    model_sha256: str
    model_bytes: int
    mmproj_path: Path
    mmproj_sha256: str
    mmproj_bytes: int
    runtime_build: str
    llama_server_path: Path
    llama_server_sha256: str
    backend: str = "cpu"
    license: str | None = None
    manifest_path: Path | None = None
    manifest_version: str = LOCAL_VLM_MANIFEST_VERSION

    def provenance(self) -> dict[str, Any]:
        """Safe-for-storage identity. Paths are retained (assets are not secret)."""
        return {
            "adapter_version": LOCAL_VLM_ADAPTER_VERSION,
            "provider": PROVIDER_LLAMA_CPP_LOCAL,
            "model_id": self.model_id,
            "revision": self.revision,
            "quantization": self.quantization,
            "model_sha256": self.model_sha256,
            "model_bytes": self.model_bytes,
            "mmproj_sha256": self.mmproj_sha256,
            "mmproj_bytes": self.mmproj_bytes,
            "runtime_build": self.runtime_build,
            "llama_server_sha256": self.llama_server_sha256,
            "backend": self.backend,
            "license": self.license,
            "manifest_version": self.manifest_version,
            "loopback_only": True,
            "requires_api_key": False,
            "network_egress": False,
        }


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in _TRUTHY


def _read_manifest(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise LocalVlmUnavailable(
            "manifest_missing", f"local VLM manifest not found: {path}"
        ) from exc
    except (OSError, ValueError) as exc:
        raise LocalVlmUnavailable(
            "manifest_invalid", f"local VLM manifest is unreadable: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise LocalVlmUnavailable("manifest_invalid", "manifest must be a JSON object")
    version = str(data.get("manifest_version") or "")
    if version != LOCAL_VLM_MANIFEST_VERSION:
        raise LocalVlmUnavailable(
            "manifest_version_unsupported",
            f"manifest_version {version!r} is not {LOCAL_VLM_MANIFEST_VERSION!r}",
        )
    return data


def _resolve_path(base: Path, raw: Any) -> Path:
    if not raw:
        raise LocalVlmUnavailable("manifest_incomplete", "a required asset path is missing")
    path = Path(str(raw)).expanduser()
    if not path.is_absolute():
        path = base / path
    return path.resolve()


def _verify_file(
    path: Path,
    *,
    expected_bytes: Any,
    expected_sha256: Any,
    role: str,
) -> tuple[int, str]:
    """Verify existence, declared size and SHA-256. Never trust a bare path."""
    try:
        actual_bytes = path.stat().st_size
    except OSError as exc:
        raise LocalVlmUnavailable(
            f"{role}_missing", f"{role} not found: {path}", detail=str(exc)
        ) from exc
    if expected_bytes is not None:
        try:
            declared = int(expected_bytes)
        except (TypeError, ValueError) as exc:
            raise LocalVlmUnavailable(
                "manifest_invalid", f"{role} declared bytes are not an integer"
            ) from exc
        if declared != actual_bytes:
            raise LocalVlmUnavailable(
                f"{role}_size_mismatch",
                f"{role} is {actual_bytes} bytes but the manifest declares {declared}",
            )
    declared_sha = str(expected_sha256 or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", declared_sha):
        raise LocalVlmUnavailable(
            "manifest_invalid", f"{role} has no valid SHA-256 in the manifest"
        )
    actual_sha = sha256_file(path)
    if actual_sha != declared_sha:
        raise LocalVlmUnavailable(
            f"{role}_sha256_mismatch",
            f"{role} SHA-256 does not match the approved manifest",
            detail=f"expected {declared_sha}, got {actual_sha}",
        )
    return actual_bytes, actual_sha


def load_local_vlm_assets(
    manifest_path: str | Path,
    *,
    verify_hashes: bool = True,
) -> LocalVlmAssets:
    """Load and verify the local model bundle from a manifest.

    ``verify_hashes=False`` is for *status display only* (existence and size);
    inference always verifies the hashes before the runtime is started.
    """
    path = Path(manifest_path).expanduser().resolve()
    data = _read_manifest(path)
    base = path.parent
    model_path = _resolve_path(base, data.get("model_path"))
    mmproj_path = _resolve_path(base, data.get("mmproj_path"))
    runtime_path = _resolve_path(base, data.get("llama_server_path"))
    runtime_build = str(data.get("runtime_build") or "").strip()
    if not runtime_build:
        raise LocalVlmUnavailable("manifest_incomplete", "runtime_build is required")
    backend = str(data.get("backend") or "cpu").strip().lower()
    if backend not in {"cpu", "vulkan", "cuda", "sycl", "metal"}:
        raise LocalVlmUnavailable(
            "manifest_invalid", f"unsupported backend declaration: {backend!r}"
        )
    if verify_hashes:
        model_bytes, model_sha = _verify_file(
            model_path,
            expected_bytes=data.get("model_bytes"),
            expected_sha256=data.get("model_sha256"),
            role="model",
        )
        mmproj_bytes, mmproj_sha = _verify_file(
            mmproj_path,
            expected_bytes=data.get("mmproj_bytes"),
            expected_sha256=data.get("mmproj_sha256"),
            role="mmproj",
        )
        _, server_sha = _verify_file(
            runtime_path,
            expected_bytes=data.get("llama_server_bytes"),
            expected_sha256=data.get("llama_server_sha256"),
            role="llama_server",
        )
    else:
        # Existence/size only. A missing file still fails closed.
        model_bytes = _stat_size(model_path, "model")
        mmproj_bytes = _stat_size(mmproj_path, "mmproj")
        server_sha = str(data.get("llama_server_sha256") or "")
        _stat_size(runtime_path, "llama_server")
        model_sha = str(data.get("model_sha256") or "").lower()
        mmproj_sha = str(data.get("mmproj_sha256") or "").lower()
    return LocalVlmAssets(
        model_id=str(data.get("model_id") or "").strip(),
        revision=str(data.get("revision") or "").strip(),
        quantization=str(data.get("quantization") or "").strip(),
        model_path=model_path,
        model_sha256=model_sha,
        model_bytes=int(model_bytes),
        mmproj_path=mmproj_path,
        mmproj_sha256=mmproj_sha,
        mmproj_bytes=int(mmproj_bytes),
        runtime_build=runtime_build,
        llama_server_path=runtime_path,
        llama_server_sha256=server_sha,
        backend=backend,
        license=str(data.get("license") or "") or None,
        manifest_path=path,
        manifest_version=str(data.get("manifest_version") or LOCAL_VLM_MANIFEST_VERSION),
    )


def _stat_size(path: Path, role: str) -> int:
    try:
        return path.stat().st_size
    except OSError as exc:
        raise LocalVlmUnavailable(
            f"{role}_missing", f"{role} not found: {path}", detail=str(exc)
        ) from exc


def frozen_build_refusal() -> LocalVlmUnavailable | None:
    """Frozen builds refuse local VLM until an authorized packaging slice.

    This is intentionally stricter than OCR: WP4A does not ship model weights, so
    a frozen application that somehow finds a model directory must not run it.
    """
    if bool(getattr(sys, "frozen", False)):
        return LocalVlmUnavailable(
            "frozen_build_not_packaged",
            "staðbundin myndgervigreind er ekki pökkuð í þessari útgáfu",
        )
    return None


def resolve_local_vlm_manifest(config: Any | None) -> Path | None:
    """Resolve the configured manifest path without touching the model bytes."""
    if config is None:
        return None
    raw = getattr(config, "local_vlm_manifest", None)
    if raw:
        return Path(raw).expanduser().resolve()
    model_dir = getattr(config, "local_vlm_model_dir", None)
    if model_dir:
        return (Path(model_dir).expanduser().resolve() / "manifest.json")
    env = os.environ.get("BIM_LOCAL_VLM_MANIFEST")
    if env:
        return Path(env).expanduser().resolve()
    return None


def local_vlm_status(config: Any | None, *, verify_hashes: bool = False) -> dict[str, Any]:
    """Truthful readiness for the UI/diagnostics. Never starts inference.

    ``available`` requires an enabled flag, a non-frozen build, a readable
    manifest and present assets. With ``verify_hashes=False`` the hashes are
    reported but not re-read (status must stay instant on a 1.5 GB bundle); a run
    always verifies them.
    """
    enabled = bool(getattr(config, "local_vlm_enabled", False)) if config else False
    payload: dict[str, Any] = {
        "adapter_version": LOCAL_VLM_ADAPTER_VERSION,
        "provider": PROVIDER_LLAMA_CPP_LOCAL,
        "enabled": enabled,
        "state": "disabled",
        "available": False,
        "reason": None,
        "manifest": None,
        "assets": None,
        "hashes_verified": False,
        "loopback_only": True,
        "requires_api_key": False,
        "network_egress": False,
        "frozen_build": bool(getattr(sys, "frozen", False)),
    }
    refusal = frozen_build_refusal()
    if refusal is not None:
        payload["state"] = "unavailable"
        payload["reason"] = f"{refusal.code}: {refusal.message}"
        payload["refusal"] = refusal.to_dict()
        return payload
    if not enabled:
        payload["reason"] = "local visual assistance is not enabled for this review"
        return payload
    manifest = resolve_local_vlm_manifest(config)
    payload["manifest"] = str(manifest) if manifest else None
    if manifest is None:
        payload["state"] = "unavailable"
        payload["reason"] = "no local VLM manifest is configured"
        return payload
    try:
        assets = load_local_vlm_assets(manifest, verify_hashes=verify_hashes)
    except LocalVlmUnavailable as exc:
        payload["state"] = "unavailable"
        payload["reason"] = f"{exc.code}: {exc.message}"
        payload["refusal"] = exc.to_dict()
        return payload
    payload["assets"] = assets.provenance()
    payload["hashes_verified"] = bool(verify_hashes)
    payload["available"] = True
    payload["state"] = "available"
    return payload


# ---------------------------------------------------------------------------
# llama-server lifecycle
# ---------------------------------------------------------------------------


def _free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _tail(path: Path | None, limit: int = 1200) -> str:
    if path is None:
        return ""
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    return data[-limit:].decode("utf-8", errors="replace")


@dataclass
class LocalLlamaServer:
    """One warm, loopback-only ``llama-server`` process."""

    assets: LocalVlmAssets
    log_dir: Path | None = None
    ctx_size: int = 8192
    threads: int = 8
    threads_batch: int | None = None
    gpu_layers: int = 0
    parallel: int = 1
    image_max_tokens: int = 1024
    image_min_tokens: int | None = None
    load_timeout_s: float = 180.0
    extra_args: Sequence[str] = ()
    env: Mapping[str, str] | None = None

    _process: subprocess.Popen | None = field(default=None, init=False, repr=False)
    _port: int | None = field(default=None, init=False)
    _log_path: Path | None = field(default=None, init=False)
    _log_handle: Any = field(default=None, init=False, repr=False)
    _load_ms: int = field(default=0, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    # -- introspection ------------------------------------------------------
    @property
    def base_url(self) -> str:
        if self._port is None:
            raise LocalVlmUnavailable("server_not_started", "llama-server is not running")
        return f"http://127.0.0.1:{self._port}"

    @property
    def pid(self) -> int | None:
        return self._process.pid if self._process is not None else None

    @property
    def load_ms(self) -> int:
        return self._load_ms

    @property
    def log_path(self) -> Path | None:
        return self._log_path

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def command(self) -> list[str]:
        cmd = [
            str(self.assets.llama_server_path),
            "-m", str(self.assets.model_path),
            "--mmproj", str(self.assets.mmproj_path),
            "--host", "127.0.0.1",
            "--port", str(self._port if self._port is not None else 0),
            "-c", str(int(self.ctx_size)),
            "-np", str(max(1, int(self.parallel))),
            "-t", str(max(1, int(self.threads))),
            "-tb", str(max(1, int(self.threads_batch or self.threads))),
            "-ngl", str(int(self.gpu_layers)),
            "--temp", "0",
            "--no-webui",
            "--image-max-tokens", str(int(self.image_max_tokens)),
            "--reasoning", "off",
            "--reasoning-budget", "0",
        ]
        if self.image_min_tokens is not None:
            cmd.extend(["--image-min-tokens", str(int(self.image_min_tokens))])
        cmd.extend(str(arg) for arg in self.extra_args)
        return cmd

    # -- lifecycle ----------------------------------------------------------
    def start(self) -> None:
        with self._lock:
            if self.is_running():
                return
            # The runtime must be the verified file from the manifest, and the
            # endpoint is loopback by construction.
            if not self.assets.llama_server_path.is_file():
                raise LocalVlmUnavailable(
                    "llama_server_missing",
                    f"llama-server not found: {self.assets.llama_server_path}",
                )
            self._port = _free_loopback_port()
            if self.log_dir is not None:
                self.log_dir.mkdir(parents=True, exist_ok=True)
                self._log_path = self.log_dir / (
                    f"llama-server-{os.getpid()}-{self._port}.log"
                )
                self._log_handle = open(
                    self._log_path, "w", encoding="utf-8", errors="replace"
                )
            t0 = time.perf_counter()
            creationflags = 0
            if os.name == "nt":
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            environment = _server_environment(self.env)
            try:
                self._process = subprocess.Popen(
                    self.command(),
                    stdin=subprocess.DEVNULL,
                    stdout=self._log_handle or subprocess.DEVNULL,
                    stderr=subprocess.STDOUT if self._log_handle else subprocess.DEVNULL,
                    env=environment,
                    creationflags=creationflags,
                )
            except OSError as exc:
                self._close_log()
                self._process = None
                raise LocalVlmUnavailable(
                    "llama_server_start_failed", f"could not start llama-server: {exc}"
                ) from exc
            deadline = t0 + float(self.load_timeout_s)
            health = self.base_url + "/health"
            while time.perf_counter() < deadline:
                if self._process.poll() is not None:
                    tail = _tail(self._log_path)
                    self._stop_locked()
                    raise LocalVlmUnavailable(
                        "llama_server_exited",
                        "llama-server exited while loading the model",
                        detail=tail or None,
                    )
                try:
                    with urllib.request.urlopen(health, timeout=2) as response:
                        if response.status == 200:
                            self._load_ms = int((time.perf_counter() - t0) * 1000)
                            return
                except Exception:  # noqa: BLE001 - readiness probe only
                    pass
                time.sleep(0.25)
            tail = _tail(self._log_path)
            self._stop_locked()
            raise LocalVlmUnavailable(
                "llama_server_load_timeout",
                f"llama-server did not become ready within {self.load_timeout_s:.0f}s",
                detail=tail or None,
            )

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()

    def _stop_locked(self) -> None:
        """Stop the child; the caller holds ``self._lock``.

        ``start()`` calls this from its failure paths while it already holds the
        lock (``self._lock`` is not reentrant), so the stop body must not take it
        again.
        """

        process = self._process
        self._process = None
        if process is not None:
            try:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        try:
                            process.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            pass
            except Exception:  # noqa: BLE001 - shutdown must not raise
                pass
        self._port = None
        self._close_log()

    def _close_log(self) -> None:
        handle = self._log_handle
        self._log_handle = None
        if handle is not None:
            try:
                handle.close()
            except Exception:  # noqa: BLE001
                pass

    def __enter__(self) -> "LocalLlamaServer":
        self.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.stop()


# ---------------------------------------------------------------------------
# Provider
# ---------------------------------------------------------------------------

#: Injected in tests; production uses :func:`_post_json`.
PostJson = Callable[[str, dict[str, Any], float], dict[str, Any]]


def _post_json(url: str, body: dict[str, Any], timeout_s: float) -> dict[str, Any]:
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            raw = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError:
        raise
    raw_obj = json.loads(raw)
    if not isinstance(raw_obj, dict):
        raise ValueError("provider response is not a JSON object")
    return raw_obj


def _assert_loopback(endpoint: str) -> None:
    after = endpoint.split("://", 1)[-1]
    host = after.split("/", 1)[0].rsplit(":", 1)[0]
    if host not in _LOOPBACK_HOSTS:
        raise LocalVlmUnavailable(
            "endpoint_not_loopback",
            f"refusing a non-loopback local VLM endpoint: {host}",
        )


class LocalLlamaCppProvider(VisualModelProvider):
    """A local llama.cpp vision provider implementing the shipped contract.

    ``is_live`` is False because no data leaves the process/machine. It does not
    require authorization: the model is a local application asset, not a cloud
    account. ``_ensure_mock_provider`` accepts it because it is neither live nor
    authorization-requiring.
    """

    kind = PROVIDER_LLAMA_CPP_LOCAL
    name = "local_llama_cpp"
    is_live = False
    is_local = True
    requires_authorization = False
    max_retries = 0

    def __init__(
        self,
        server: LocalLlamaServer,
        *,
        model: str | None = None,
        max_output_tokens: int = 512,
        json_schema: dict[str, Any] | None = None,
        authorize: Callable[[], bool] | None = None,
        cancel: Callable[[], bool] | None = None,
        post_json: PostJson | None = None,
        request_timeout_s: float = 180.0,
    ):
        super().__init__(authorized=True)
        self.server = server
        self.model = model or server.assets.model_id or "local-vlm"
        self.model_version = (
            f"{server.assets.revision}/{server.assets.quantization}"
            if server.assets.revision
            else server.assets.quantization or None
        )
        self.max_output_tokens = int(max_output_tokens)
        self.json_schema = json_schema
        self._authorize = authorize
        self._cancel = cancel
        self._post = post_json or _post_json
        self.request_timeout_s = float(request_timeout_s)
        self._request_lock = threading.Lock()

    # -- contract -----------------------------------------------------------
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            vision=True,
            supports_multiple_images=False,
            supports_json_schema=True,
            max_context_tokens=int(self.server.ctx_size),
            max_output_tokens=self.max_output_tokens,
            max_images_per_request=1,
            # A localized crop is small; the runtime caps image tokens itself.
            max_image_pixels=None,
        )

    def provenance(self) -> dict[str, Any]:
        prov = super().provenance()
        prov.update(self.server.assets.provenance())
        prov.update(
            {
                "ctx_size": int(self.server.ctx_size),
                "threads": int(self.server.threads),
                "gpu_layers": int(self.server.gpu_layers),
                "image_max_tokens": int(self.server.image_max_tokens),
                "max_output_tokens": int(self.max_output_tokens),
                "load_ms": int(self.server.load_ms),
                "log_path": str(self.server.log_path) if self.server.log_path else None,
            }
        )
        return prov

    def _body(self, request: VisionRequest) -> dict[str, Any]:
        content: list[dict[str, Any]] = [{"type": "text", "text": request.user_prompt}]
        for image in request.images:
            b64 = base64.b64encode(image.data).decode("ascii")
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{image.media_type};base64,{b64}"},
                }
            )
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": content},
            ],
            "temperature": 0,
            "stream": False,
            "max_tokens": int(request.max_output_tokens or self.max_output_tokens),
        }
        schema = request.context.get("response_json_schema") or self.json_schema
        if schema:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": str(request.context.get("response_schema_name") or "vlm_choice"),
                    "strict": True,
                    "schema": schema,
                },
            }
        else:
            body["response_format"] = {"type": "json_object"}
        return body

    def _parse(
        self,
        parsed: dict[str, Any],
        request: VisionRequest,
        latency_ms: int,
        http_status: int,
    ) -> VisionResponse:
        choices = parsed.get("choices") or []
        if not choices:
            return VisionResponse.transport_error(
                self.kind,
                self.model,
                VRESP_ERROR,
                "local model returned no choices",
                latency_ms,
                http_status=http_status,
            )
        choice = choices[0] or {}
        message = choice.get("message") or {}
        text = message.get("content")
        if text is None:
            text = ""
        finish = choice.get("finish_reason")
        usage_raw = parsed.get("usage") or {}
        usage = VisionUsage(
            input_tokens=usage_raw.get("prompt_tokens"),
            output_tokens=usage_raw.get("completion_tokens"),
            total_tokens=usage_raw.get("total_tokens"),
            images=len(request.images),
            raw={
                key: usage_raw.get(key)
                for key in (
                    "prompt_tokens_details",
                    "completion_tokens_details",
                )
                if key in usage_raw
            }
            or None,
        )
        timings = parsed.get("timings")
        if isinstance(timings, dict):
            usage.raw = dict(usage.raw or {})
            usage.raw["timings"] = timings
        truncated = finish == "length"
        return VisionResponse(
            ok=True,
            transport_status=VRESP_INCOMPLETE if truncated else VRESP_OK,
            text=text if isinstance(text, str) else json.dumps(text),
            provider=self.kind,
            model=self.model,
            latency_ms=latency_ms,
            http_status=http_status,
            usage=usage,
            finish_reason=finish,
        )

    def analyze(self, request: VisionRequest) -> VisionResponse:
        if not request.images:
            return VisionResponse.refused(self.kind, "no image supplied")
        if self._authorize is not None and not self._authorize():
            return VisionResponse.refused(
                self.kind, "local visual assistance is not authorized for this run"
            )
        if self._cancel is not None and self._cancel():
            return VisionResponse.refused(
                self.kind, "cancelled before the local model was called"
            )
        with self._request_lock:
            if self._cancel is not None and self._cancel():
                return VisionResponse.refused(
                    self.kind, "cancelled before the local model was called"
                )
            try:
                self.server.start()
            except LocalVlmUnavailable as exc:
                return VisionResponse.transport_error(
                    self.kind, self.model, VRESP_ERROR, f"{exc.code}: {exc.message}"
                )
            endpoint = self.server.base_url + "/v1/chat/completions"
            _assert_loopback(endpoint)
            body = self._body(request)
            timeout_s = float(request.timeout_s or self.request_timeout_s)
            t0 = time.perf_counter()
            try:
                parsed = self._post(endpoint, body, timeout_s)
            except urllib.error.HTTPError as exc:
                latency = int((time.perf_counter() - t0) * 1000)
                detail = ""
                try:
                    detail = exc.read().decode("utf-8", errors="replace")[:500]
                except Exception:  # noqa: BLE001
                    pass
                # This runtime rejects ``json_schema`` on some builds; retry once
                # with JSON-object mode. The caller's strict validation is
                # unchanged, so a malformed object is still refused downstream.
                if exc.code == 400 and "response_format" in body:
                    fallback = dict(body)
                    fallback["response_format"] = {"type": "json_object"}
                    try:
                        parsed = self._post(endpoint, fallback, timeout_s)
                    except urllib.error.HTTPError as exc2:
                        return VisionResponse.transport_error(
                            self.kind,
                            self.model,
                            VRESP_ERROR,
                            f"HTTP {exc2.code}: local model request was rejected",
                            int((time.perf_counter() - t0) * 1000),
                            http_status=exc2.code,
                        )
                    except (TimeoutError, urllib.error.URLError) as exc2:
                        return VisionResponse.transport_error(
                            self.kind,
                            self.model,
                            VRESP_TIMEOUT,
                            f"local model request timed out: {exc2}",
                            int((time.perf_counter() - t0) * 1000),
                        )
                    latency = int((time.perf_counter() - t0) * 1000)
                    return self._parse(parsed, request, latency, 200)
                return VisionResponse.transport_error(
                    self.kind,
                    self.model,
                    VRESP_ERROR,
                    f"HTTP {exc.code}: {detail}",
                    latency,
                    http_status=exc.code,
                )
            except (TimeoutError, urllib.error.URLError, socket.timeout) as exc:
                return VisionResponse.transport_error(
                    self.kind,
                    self.model,
                    VRESP_TIMEOUT,
                    f"local model request timed out: {exc}",
                    int((time.perf_counter() - t0) * 1000),
                )
            except (ValueError, json.JSONDecodeError) as exc:
                return VisionResponse.transport_error(
                    self.kind,
                    self.model,
                    VRESP_ERROR,
                    f"unparseable local model response: {exc}",
                    int((time.perf_counter() - t0) * 1000),
                )
            latency = int((time.perf_counter() - t0) * 1000)
            return self._parse(parsed, request, latency, 200)

    def close(self) -> None:
        """Stop the local runtime. Safe to call repeatedly."""
        self.server.stop()


__all__ = [
    "LOCAL_VLM_ADAPTER_VERSION",
    "LOCAL_VLM_MANIFEST_VERSION",
    "LOCAL_VLM_PROMPT_FAMILY",
    "KNOWN_RUNTIME_BUILD_PREFIX",
    "LocalVlmError",
    "LocalVlmUnavailable",
    "LocalVlmAssets",
    "LocalLlamaServer",
    "LocalLlamaCppProvider",
    "load_local_vlm_assets",
    "local_vlm_status",
    "resolve_local_vlm_manifest",
]
