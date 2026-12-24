"""HTTP client for local Ollama service with explicit error classification."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from app.core.exceptions import ModelNotAvailableError, OllamaUnavailableError


@dataclass(frozen=True)
class OllamaHealthStatus:
    """Live connectivity and model availability status for Ollama."""

    reachable: bool
    model_available: bool
    configured_url: str
    configured_model: str
    available_models: list[str]
    error: str | None = None


def _model_matches(configured: str, available_name: str) -> bool:
    """Match model names with or without explicit ':latest' tag."""
    cfg = configured.strip().lower()
    avail = available_name.strip().lower()
    if cfg == avail:
        return True
    if ":" not in cfg and avail == f"{cfg}:latest":
        return True
    if ":" not in cfg and avail.startswith(f"{cfg}:"):
        return True
    return False


class OllamaClient:
    """Synchronous HTTP client communicating with the local Ollama REST API."""

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "llama3.1",
        timeout_seconds: float = 90.0,
        health_timeout_seconds: float = 3.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.health_timeout_seconds = health_timeout_seconds
        self._transport = transport

    def _create_client(self, timeout: float) -> httpx.Client:
        kwargs: dict[str, Any] = {"base_url": self.base_url, "timeout": timeout}
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.Client(**kwargs)

    def check_health(self) -> OllamaHealthStatus:
        """Check whether Ollama daemon is reachable and configured model is pulled."""
        try:
            with self._create_client(self.health_timeout_seconds) as client:
                resp = client.get("/api/tags")
                resp.raise_for_status()
                payload = resp.json()
        except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as exc:
            return OllamaHealthStatus(
                reachable=False,
                model_available=False,
                configured_url=self.base_url,
                configured_model=self.model,
                available_models=[],
                error=f"Tidak dapat terhubung ke Ollama di {self.base_url}: {exc}",
            )
        except Exception as exc:  # noqa: BLE001
            return OllamaHealthStatus(
                reachable=False,
                model_available=False,
                configured_url=self.base_url,
                configured_model=self.model,
                available_models=[],
                error=f"Gagal memeriksa status Ollama: {exc}",
            )

        models_raw = payload.get("models", []) if isinstance(payload, dict) else []
        available = [
            str(item.get("name", "")).strip()
            for item in models_raw
            if isinstance(item, dict) and item.get("name")
        ]
        found = any(_model_matches(self.model, name) for name in available)

        return OllamaHealthStatus(
            reachable=True,
            model_available=found,
            configured_url=self.base_url,
            configured_model=self.model,
            available_models=available,
            error=(
                None
                if found
                else f"Model '{self.model}' belum tersedia di Ollama. Jalankan: ollama pull {self.model}"
            ),
        )

    def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.1,
    ) -> str:
        """Send a chat completion request requesting structured JSON output.

        Raises:
            OllamaUnavailableError: If Ollama is unreachable or times out.
            ModelNotAvailableError: If the requested model is not installed in Ollama.
        """
        request_body = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "keep_alive": "30m",
            "options": {
                "temperature": temperature,
                "num_ctx": 4096,
                "num_predict": 1024,
            },
        }

        try:
            with self._create_client(self.timeout_seconds) as client:
                resp = client.post("/api/chat", json=request_body)
        except httpx.TimeoutException as exc:
            raise OllamaUnavailableError(
                f"Timeout menunggu respons Ollama ({int(self.timeout_seconds)} detik) di '{self.base_url}'. "
                "Model LLM sedang memproses terlalu lama di CPU; coba teks lebih ringkas atau mode Deterministik.",
                details={"base_url": self.base_url, "reason": str(exc)},
            ) from exc
        except (httpx.ConnectError, httpx.NetworkError) as exc:
            raise OllamaUnavailableError(
                f"Koneksi ke Ollama di '{self.base_url}' gagal atau terputus. "
                "Pastikan service Ollama sedang berjalan.",
                details={"base_url": self.base_url, "reason": str(exc)},
            ) from exc

        if resp.status_code == 404:
            detail_msg = self._extract_error_message(resp)
            raise ModelNotAvailableError(
                f"Model Ollama '{self.model}' tidak tersedia. "
                f"Unduh terlebih dahulu dengan perintah: ollama pull {self.model}",
                details={"model": self.model, "ollama_error": detail_msg},
            )

        if resp.status_code >= 400:
            detail_msg = self._extract_error_message(resp)
            if "not found" in detail_msg.lower() and self.model.lower() in detail_msg.lower():
                raise ModelNotAvailableError(
                    f"Model Ollama '{self.model}' tidak ditemukan. "
                    f"Jalankan: ollama pull {self.model}",
                    details={"model": self.model, "ollama_error": detail_msg},
                )
            raise OllamaUnavailableError(
                f"Ollama mengembalikan error HTTP {resp.status_code}.",
                details={"status_code": resp.status_code, "ollama_error": detail_msg},
            )

        try:
            data = resp.json()
        except ValueError as exc:
            raise OllamaUnavailableError(
                "Respons API Ollama bukan JSON yang valid.",
                details={"raw_text": resp.text[:300]},
            ) from exc

        content = (
            data.get("message", {}).get("content", "")
            if isinstance(data, dict)
            else ""
        )
        if not isinstance(content, str) or not content.strip():
            raise OllamaUnavailableError(
                "Ollama mengembalikan konten respons kosong.",
                details={"response_keys": list(data.keys()) if isinstance(data, dict) else []},
            )
        return content.strip()

    @staticmethod
    def _extract_error_message(resp: httpx.Response) -> str:
        try:
            body = resp.json()
            if isinstance(body, dict) and "error" in body:
                return str(body["error"])
        except ValueError:
            pass
        return resp.text[:300]
