from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ErrorPayload:
    code: str
    message: str
    request_id: str


class ServiceError(Exception):
    status_code = 500
    code = "internal_error"
    message = "An unexpected service error occurred."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        if message is not None:
            self.message = message

    def to_payload(self, request_id: str) -> ErrorPayload:
        return ErrorPayload(code=self.code, message=self.message, request_id=request_id)


class InvalidBuildUrlError(ServiceError):
    status_code = 400
    code = "invalid_build_url"
    message = "The build URL is not a supported HTTPS provider URL."


class BuildPayloadTooLargeError(ServiceError):
    status_code = 413
    code = "build_payload_too_large"
    message = "The downloaded build payload exceeds the configured limit."


class BuildDecodeError(ServiceError):
    status_code = 422
    code = "build_decode_failed"
    message = "The provider response is not a valid Path of Building build code."


class BuildValidationError(ServiceError):
    status_code = 422
    code = "invalid_build_document"
    message = "The Path of Building XML does not contain a valid calculation document."


class ProviderFetchError(ServiceError):
    status_code = 502
    code = "provider_fetch_failed"
    message = "The build provider could not be reached or returned an invalid response."


class ProviderTimeoutError(ServiceError):
    status_code = 504
    code = "provider_timeout"
    message = "The build provider did not respond before the configured timeout."


class CalculatorUnavailableError(ServiceError):
    status_code = 503
    code = "calculator_unavailable"
    message = "The calculation engine is not ready."


class CalculationError(ServiceError):
    status_code = 422
    code = "calculation_failed"
    message = "The build could not be calculated."