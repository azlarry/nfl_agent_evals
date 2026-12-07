from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlparse

import yaml


@dataclass
class Config:
    name: str
    model: str
    backend: str = "ollama"
    base_url: str = "http://127.0.0.1:11434"
    model_digest: str = ""
    temperature: float = 0
    planning: bool = True
    max_steps: int = 8
    max_retries_per_tool: int = 1
    timeout_s: float = 120
    row_cap: int = 200
    query_timeout_s: float = 2
    accuracy_threshold: float = 0.5
    context_window: int = 16384
    max_output_tokens: int = 2048
    seed: int = 42

    def __post_init__(self):
        if self.backend not in {"ollama", "openai"}:
            raise ValueError("backend must be ollama or openai")
        url = urlparse(self.base_url)
        if url.scheme != "http" or url.hostname not in {
            "localhost",
            "127.0.0.1",
            "::1",
        }:
            raise ValueError("Only HTTP loopback model servers are supported")
        if url.username or url.password or url.query or url.fragment:
            raise ValueError("Credentials, queries and fragments are not allowed")
        if not self.name or any(
            c not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in self.name
        ):
            raise ValueError(
                "name must be lowercase letters, digits, hyphens/underscores"
            )
        if (
            type(self.max_steps) is not int
            or not 1 <= self.max_steps <= 100
            or type(self.max_retries_per_tool) is not int
            or not 0 <= self.max_retries_per_tool <= 5
            or not 0 < self.timeout_s <= 3600
            or not 1 <= self.row_cap <= 1000
            or not 0 < self.query_timeout_s <= self.timeout_s
            or not 0 <= self.accuracy_threshold <= 1
            or type(self.planning) is not bool
            or not 0 <= self.temperature <= 2
        ):
            raise ValueError("Invalid configuration limits")

    def dict(self):
        return asdict(self)


def load_config(path: Path):
    return Config(**yaml.safe_load(path.read_text()))
