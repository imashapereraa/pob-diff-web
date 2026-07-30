from pob_calc_service.settings import Settings


def test_settings_read_service_limits(monkeypatch) -> None:
    monkeypatch.setenv("POB_PROVIDER_TIMEOUT_SECONDS", "7")
    monkeypatch.setenv("POB_MAX_COMPRESSED_BYTES", "123")

    settings = Settings.from_environment()

    assert settings.provider_timeout_seconds == 7
    assert settings.max_compressed_bytes == 123