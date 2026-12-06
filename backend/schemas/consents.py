from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)
from web3 import Web3


CATEGORIAS_VALIDAS = {
    "RESULTADOS_LABORATORIAIS",
    "EXAMES_IMAGEM",
    "HISTORICO_MEDICO",
}


class ConsentGrantRequest(BaseModel):
    recipient_id: int = Field(
        ...,
        gt=0,
        description="Identificador interno do profissional ou instituição."
    )

    consent_type: Literal[
        "HISTORICO_COMPLETO",
        "CATEGORIA",
        "ARQUIVOS_ESPECIFICOS",
    ] = Field(
        description=(
            "Tipo de autorização: HISTORICO_COMPLETO, "
            "CATEGORIA ou ARQUIVOS_ESPECIFICOS."
        ),
        examples=["CATEGORIA"],
    )

    expiration: int = Field(
        gt=0,
        description="Timestamp Unix de expiração do consentimento."
    )

    category: str | None = Field(
        default=None,
        description=(
            "Categoria autorizada. Obrigatória quando consent_type "
            "for CATEGORIA."
        ),
        examples=["RESULTADOS_LABORATORIAIS"],
    )

    file_ids: list[str] | None = Field(
        default=None,
        description=(
            "Lista de identificadores dos arquivos autorizados. "
            "Obrigatória quando consent_type for ARQUIVOS_ESPECIFICOS."
        ),
    )

    @field_validator("category")
    @classmethod
    def validate_category(cls, value):
        if value is None:
            return value

        value = value.strip().upper()

        if value not in CATEGORIAS_VALIDAS:
            raise ValueError("Categoria de documento inválida.")

        return value

    @field_validator("file_ids")
    @classmethod
    def validate_file_ids(cls, value):
        if value is None:
            return value

        for file_id in value:
            try:
                file_id_bytes = Web3.to_bytes(hexstr=file_id)
            except (ValueError, TypeError):
                raise ValueError(
                    f"Identificador de arquivo inválido: {file_id}"
                )

            if len(file_id_bytes) != 32:
                raise ValueError(
                    "Cada identificador deve possuir 32 bytes."
                )

        return value

    @model_validator(mode="after")
    def validate_consent_data(self):
        if self.consent_type == "CATEGORIA":
            if not self.category:
                raise ValueError(
                    "Informe a categoria para esse consentimento."
                )

            if self.file_ids:
                raise ValueError(
                    "Não informe arquivos específicos em um "
                    "consentimento por categoria."
                )

        elif self.consent_type == "ARQUIVOS_ESPECIFICOS":
            if not self.file_ids:
                raise ValueError(
                    "Informe pelo menos um arquivo específico."
                )

            if self.category:
                raise ValueError(
                    "Não informe categoria em um consentimento "
                    "de arquivos específicos."
                )

        elif self.consent_type == "HISTORICO_COMPLETO":
            if self.category or self.file_ids:
                raise ValueError(
                    "O acesso completo não necessita de categoria "
                    "ou lista de arquivos."
                )

        return self


class ConsentAuthorizeRequest(BaseModel):
    file_id: str = Field(
        description="Identificador do arquivo que se deseja acessar."
    )

    @field_validator("file_id")
    @classmethod
    def validate_file_id(cls, value):
        try:
            file_id_bytes = Web3.to_bytes(hexstr=value)

        except (ValueError, TypeError):
            raise ValueError(
                "Identificador de arquivo inválido."
            )

        if len(file_id_bytes) != 32:
            raise ValueError(
                "O identificador do arquivo deve possuir 32 bytes."
            )

        return value

class ConsentListItem(BaseModel):
    consent_id: int
    consent_type: str
    category: str | None = None
    file_count: int
    expires_at_iso: str
    active: bool
    valid: bool

class ConsentRecipientItem(BaseModel):
    id: int
    username: str
    entity_type: Literal["person", "institution"]


class ConsentReceivedItem(BaseModel):
    consent_id: int
    patient_username: str
    consent_type: str
    category: str | None = None
    file_count: int
    expires_at_iso: str
    active: bool
    valid: bool
