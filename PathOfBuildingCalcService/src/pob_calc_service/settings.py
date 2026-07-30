import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    provider_timeout_seconds: float
    max_compressed_bytes: int
    max_xml_bytes: int

    @classmethod
    def from_environment(cls) -> "Settings":
        return cls(
            provider_timeout_seconds=float(os.environ.get("POB_PROVIDER_TIMEOUT_SECONDS", "5")),
            max_compressed_bytes=int(os.environ.get("POB_MAX_COMPRESSED_BYTES", str(1_000_000))),
            max_xml_bytes=int(os.environ.get("POB_MAX_XML_BYTES", str(10_000_000))),
        )