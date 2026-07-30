import pytest

from pob_calc_service.errors import InvalidBuildUrlError
from pob_calc_service.providers import resolve_build_url


def test_resolve_pobb_build_url() -> None:
    resolved = resolve_build_url("https://pobb.in/example-build")

    assert resolved.provider.name == "pobb.in"
    assert resolved.raw_url == "https://pobb.in/pob/example-build"


@pytest.mark.parametrize(
    "url",
    [
        "http://pobb.in/example",
        "https://pobb.in/example?redirect=https://127.0.0.1",
        "https://example.com/pobb.in/example",
        "https://user@pobb.in/example",
        "https://pobb.in/",
    ],
)
def test_resolve_build_url_rejects_untrusted_urls(url: str) -> None:
    with pytest.raises(InvalidBuildUrlError):
        resolve_build_url(url)