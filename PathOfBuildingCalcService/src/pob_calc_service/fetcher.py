import ssl

import httpx
import truststore

from .errors import BuildPayloadTooLargeError, ProviderFetchError, ProviderTimeoutError
from .providers import ProviderUrl
from .settings import Settings


class BuildCodeFetcher:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def fetch(self, provider_url: ProviderUrl) -> bytes:
        timeout = httpx.Timeout(self._settings.provider_timeout_seconds)
        client = self._client or httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=False,
            verify=_system_ssl_context(),
        )
        close_client = self._client is None
        try:
            async with client.stream(
                "GET",
                provider_url.raw_url,
                headers={"user-agent": "PathOfBuildingCalcService/0.1"},
            ) as response:
                if response.is_redirect or response.status_code != 200:
                    raise ProviderFetchError()
                content_length = response.headers.get("content-length")
                if content_length is not None and int(content_length) > self._settings.max_compressed_bytes:
                    raise BuildPayloadTooLargeError()

                chunks: list[bytes] = []
                received_bytes = 0
                async for chunk in response.aiter_bytes():
                    received_bytes += len(chunk)
                    if received_bytes > self._settings.max_compressed_bytes:
                        raise BuildPayloadTooLargeError()
                    chunks.append(chunk)
                return b"".join(chunks)
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError() from exc
        except ValueError as exc:
            raise ProviderFetchError() from exc
        except httpx.HTTPError as exc:
            raise ProviderFetchError() from exc
        finally:
            if close_client:
                await client.aclose()


def _system_ssl_context() -> ssl.SSLContext:
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)