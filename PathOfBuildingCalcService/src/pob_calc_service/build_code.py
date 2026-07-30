import base64
import binascii
import zlib

from .errors import BuildDecodeError, BuildPayloadTooLargeError


def decode_build_code(encoded_build: bytes, *, max_compressed_bytes: int, max_xml_bytes: int) -> str:
    if len(encoded_build) > max_compressed_bytes:
        raise BuildPayloadTooLargeError()
    try:
        normalized = encoded_build.strip().replace(b"-", b"+").replace(b"_", b"/")
        normalized += b"=" * (-len(normalized) % 4)
        compressed = base64.b64decode(normalized, validate=True)
        if len(compressed) > max_compressed_bytes:
            raise BuildPayloadTooLargeError()
        decompressor = zlib.decompressobj()
        xml_bytes = decompressor.decompress(compressed, max_xml_bytes + 1)
        if len(xml_bytes) > max_xml_bytes or decompressor.unconsumed_tail:
            raise BuildPayloadTooLargeError()
        xml_bytes += decompressor.flush(max_xml_bytes + 1 - len(xml_bytes))
    except BuildPayloadTooLargeError:
        raise
    except (binascii.Error, UnicodeError, ValueError, zlib.error) as exc:
        raise BuildDecodeError() from exc

    if len(xml_bytes) > max_xml_bytes:
        raise BuildPayloadTooLargeError()
    try:
        return xml_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BuildDecodeError() from exc