from abc import ABC, abstractmethod

from .types import CanonicalRequest, CanonicalResponse


class LLMClient(ABC):
    @abstractmethod
    def generate(self, request: CanonicalRequest) -> CanonicalResponse:
        raise NotImplementedError
