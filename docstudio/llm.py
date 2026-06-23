"""OpenAI-compatible LLM + Vision (VLM) client.

Mirrors the browser tool: one base URL / key for a text model, and an optional
(possibly different) endpoint for a vision model used to recognise images and
scanned PDFs.  Only depends on ``requests``."""
from __future__ import annotations

import base64
from typing import List, Optional, Union


class LLM:
    def __init__(self, base_url="", api_key="",
                 model="", *, vlm_model="", vlm_base_url="", vlm_api_key="",
                 temperature=0.2):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.vlm_model = vlm_model
        self.vlm_base_url = (vlm_base_url or base_url).rstrip("/")
        self.vlm_api_key = vlm_api_key or api_key
        self.temperature = temperature

    # -- discovery -------------------------------------------------------- #
    @staticmethod
    def fetch_models(base_url: str, api_key: str) -> List[str]:
        import requests
        base = base_url.rstrip("/")
        ep = base + ("/models" if base.endswith("/v1") else "/v1/models")
        r = requests.get(ep, headers={"Authorization": f"Bearer {api_key}"}, timeout=30)
        r.raise_for_status()
        data = r.json().get("data", r.json())
        ids = [(m if isinstance(m, str) else m.get("id") or m.get("name"))
               for m in (data or [])]
        return sorted({i for i in ids if i})

    # -- text ------------------------------------------------------------- #
    def chat(self, system: str, user: str) -> str:
        import requests
        if not self.base_url:
            raise ValueError("LLM.base_url is not set — pass your OpenAI-compatible "
                             "endpoint, e.g. base_url='https://api.openai.com'")
        if not self.model:
            raise ValueError("LLM.model is not set — pass the model id for your provider, "
                             "e.g. model='gpt-4o-mini'")
        ep = self._ep(self.base_url)
        r = requests.post(ep, headers=self._h(self.api_key), timeout=120, json={
            "model": self.model, "temperature": self.temperature,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]

    def cleanup_markdown(self, raw: str) -> str:
        """AI 'smart cleanup' — turn rough extracted text into clean Markdown."""
        return self.chat(
            "You convert rough text into clean, well-structured GitHub-Flavored "
            "Markdown. Preserve headings, lists, tables and math ($...$). "
            "Output only Markdown.", raw)

    # -- vision ----------------------------------------------------------- #
    @property
    def has_vision(self) -> bool:
        return bool(self.vlm_model and (self.vlm_api_key or self.api_key))

    def vlm_extract(self, image: Union[bytes, str], mode: str = "text") -> str:
        import requests
        if not self.vlm_base_url:
            raise ValueError("no vision endpoint — set vlm_base_url (or base_url) and vlm_model")
        if not self.vlm_model:
            raise ValueError("LLM.vlm_model is not set — pass the vision model id for your provider")
        data_url = self._data_url(image)
        prompt = (
            "Recognise the table(s) in the image and output ONLY standard "
            "Markdown table(s) with a header and |---| separator row, no prose."
            if mode == "table" else
            "Transcribe all text in the image as Markdown, preserving headings, "
            "lists, tables and math ($...$). Output only the content.")
        ep = self._ep(self.vlm_base_url)
        r = requests.post(ep, headers=self._h(self.vlm_api_key), timeout=180, json={
            "model": self.vlm_model, "temperature": 0.1, "max_tokens": 4096,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": data_url}}]}]})
        r.raise_for_status()
        out = r.json()["choices"][0]["message"]["content"]
        if isinstance(out, list):
            out = "".join(p.get("text", "") for p in out)
        import re
        return re.sub(r"^```(?:markdown|md)?\s*\n?|\n?```\s*$", "", out).strip()

    # -- helpers ---------------------------------------------------------- #
    @staticmethod
    def _ep(base):
        return base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")

    @staticmethod
    def _h(key):
        return {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}

    @staticmethod
    def _data_url(image):
        if isinstance(image, str) and image.startswith("data:"):
            return image
        raw = image if isinstance(image, (bytes, bytearray)) else open(image, "rb").read()
        return "data:image/png;base64," + base64.b64encode(raw).decode()
