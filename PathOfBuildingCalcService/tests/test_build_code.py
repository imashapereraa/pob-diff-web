import base64
import zlib

import pytest

from pob_calc_service.build_code import decode_build_code
from pob_calc_service.errors import BuildDecodeError, BuildPayloadTooLargeError


def test_decode_build_code_accepts_urlsafe_compressed_xml() -> None:
    xml = b"<PathOfBuilding version=\"2\"/>"
    encoded = base64.urlsafe_b64encode(zlib.compress(xml)).rstrip(b"=")

    assert decode_build_code(encoded, max_compressed_bytes=1_000, max_xml_bytes=1_000) == xml.decode()


def test_decode_build_code_rejects_invalid_base64() -> None:
    with pytest.raises(BuildDecodeError):
        decode_build_code(b"not valid!", max_compressed_bytes=1_000, max_xml_bytes=1_000)


def test_decode_build_code_enforces_expanded_limit() -> None:
    encoded = base64.urlsafe_b64encode(zlib.compress(b"x" * 100))

    with pytest.raises(BuildPayloadTooLargeError):
        decode_build_code(encoded, max_compressed_bytes=1_000, max_xml_bytes=10)