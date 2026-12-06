
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)


class IdentityCreateRequest(BaseModel):

    entity_type: Literal[
        "person",
        "institution"
    ] = Field(
        title="Tipo de entidade",
        description=(
            "Define se a identidade representa uma pessoa "
            "ou uma instituição de saúde."
        ),
        examples=["person"]
    )

    roles: list[
        Literal["patient", "professional"]
    ] = Field(
        default_factory=list,
        title="Papéis da pessoa",
        description=(
            "Uma pessoa pode possuir o papel patient, "
            "professional ou ambos. Instituições devem "
            "enviar uma lista vazia."
        ),
        examples=[["patient", "professional"]]
    )

    identifier: str = Field(
        min_length=1,
        max_length=200,
        title="Identificador da entidade",
        description=(
            "Identificador opaco utilizado pelo backend "
            "para gerar o hash registrado na blockchain. "
            "Não informe CPF, CNPJ ou outros dados pessoais."
        ),
        examples=["PESSOA-DEMO-001"]
    )

    @field_validator("identifier")
    @classmethod
    def validate_identifier(cls, value):
        value = value.strip()

        if not value:
            raise ValueError(
                "O identificador não pode estar vazio."
            )

        return value

    @model_validator(mode="after")
    def validate_identity(self):

        if self.entity_type == "person":

            if not self.roles:
                raise ValueError(
                    "Uma pessoa deve possuir pelo menos um papel."
                )

            if len(self.roles) != len(set(self.roles)):
                raise ValueError(
                    "Não informe papéis duplicados."
                )

        elif self.entity_type == "institution":

            if self.roles:
                raise ValueError(
                    "Instituições não possuem papéis de paciente "
                    "ou profissional."
                )

        return self


class IdentityResponse(BaseModel):

    account: str
    entity_type: str
    roles: list[str]
    roles_code: int
    identifier_hash: str
    active: bool