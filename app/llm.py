"""IBM Granite on watsonx.ai, with an offline fallback so the demo and tests need no account."""
import os
import time

import httpx

IAM_URL = "https://iam.cloud.ibm.com/identity/token"


class Watsonx:
    def __init__(self, client: httpx.Client | None = None):
        self.key = os.getenv("WATSONX_API_KEY", "")
        self.project = os.getenv("WATSONX_PROJECT_ID", "")
        self.url = os.getenv("WATSONX_URL", "https://us-south.ml.cloud.ibm.com").rstrip("/")
        self.model = os.getenv("WATSONX_MODEL_ID", "")
        self.client = client or httpx.Client(timeout=30)
        self._token, self._expires = "", 0.0

    def disable(self) -> None:
        self.key = ""

    @property
    def enabled(self) -> bool:
        return bool(self.key and self.project and self.model)

    def _bearer(self) -> str:
        if time.time() > self._expires - 60:
            r = self.client.post(IAM_URL, data={
                "grant_type": "urn:ibm:params:oauth:grant-type:apikey", "apikey": self.key})
            r.raise_for_status()
            body = r.json()
            self._token = body["access_token"]
            self._expires = time.time() + body["expires_in"]
        return self._token

    def chat(self, system: str, user: str, max_tokens: int = 250) -> str:
        r = self.client.post(
            f"{self.url}/ml/v1/text/chat", params={"version": "2024-10-08"},
            headers={"Authorization": f"Bearer {self._bearer()}"},
            json={"model_id": self.model, "project_id": self.project, "temperature": 0,
                  "max_tokens": max_tokens,
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
