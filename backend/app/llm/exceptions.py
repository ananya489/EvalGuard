class LLMError(Exception):
    """Base exception for all LLM-related errors."""

    retryable = False


class LLMConfigurationError(LLMError):
    """Invalid or missing provider configuration."""

    pass


class LLMAuthenticationError(LLMError):
    """Invalid API credentials."""

    pass


class LLMRateLimitError(LLMError):
    """Provider rate limit exceeded."""

    retryable = True


class LLMTimeoutError(LLMError):
    """LLM request timed out."""

    retryable = True


class LLMConnectionError(LLMError):
    """Unable to connect to the provider."""

    retryable = True


class LLMProviderError(LLMError):
    """Provider failed to process the request."""

    pass


class LLMServiceUnavailableError(LLMProviderError):
    """Temporary provider-side service failure."""

    retryable = True


class LLMInvalidResponseError(LLMError):
    """Provider returned an invalid response."""

    pass


class LLMModelNotFoundError(LLMError):
    """Requested model is unavailable or not found."""

    pass