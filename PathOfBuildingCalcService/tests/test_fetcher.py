import ssl

from pob_calc_service.fetcher import _system_ssl_context


def test_provider_ssl_context_uses_required_hostname_verification() -> None:
    context = _system_ssl_context()

    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname
