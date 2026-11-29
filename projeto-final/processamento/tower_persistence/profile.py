import unicodedata
from dataclasses import dataclass


def clean_name(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Nome e Sobrenome devem ser preenchidos")
    cleaned = unicodedata.normalize("NFC", " ".join(value.split()))
    if not cleaned or any(unicodedata.category(char) == "Cc" for char in cleaned):
        raise ValueError("Nome e Sobrenome devem ser preenchidos com texto válido")
    return cleaned


@dataclass(frozen=True)
class Profile:
    given_name: str
    family_name: str

    def __post_init__(self):
        object.__setattr__(self, "given_name", clean_name(self.given_name))
        object.__setattr__(self, "family_name", clean_name(self.family_name))

    @property
    def full_name(self) -> str:
        return f"{self.given_name} {self.family_name}"

    @property
    def normalized_name(self) -> str:
        decomposed = unicodedata.normalize("NFD", self.full_name.casefold())
        return "".join(char for char in decomposed if not unicodedata.combining(char))
