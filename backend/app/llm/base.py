from abc import ABC, abstractmethod

from app.llm.types import LLMRequest, LLMResponse
from app.schemas.llm_model import LLMProvider


class BaseLLMAdapter(ABC):

    def __init__(
        self,
        model_identifier: str,
    ) -> None:

        if not model_identifier.strip():
            raise ValueError(
                "Model identifier cannot be empty"
            )

        self.model_identifier = model_identifier

    @property
    @abstractmethod
    def provider(self) -> LLMProvider:
        """Return the provider name."""

        raise NotImplementedError

    @abstractmethod
    def generate(
        self,
        request: LLMRequest,
    ) -> LLMResponse:
        """Generate a standardized LLM response."""

        raise NotImplementedError