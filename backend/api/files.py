import base64
from pathlib import Path
from pydantic import BaseModel, Field
from web3 import Web3
from datetime import datetime, timezone
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile
)
from backend.schemas.files import (
    FileListItem,
    AuthorizedFileItem
)
from backend.services.user_service import (
    buscar_usuario_por_endereco,
    consultar_paciente_por_username,
    buscar_usuario_por_endereco
)
from backend.services.blockchain_service import(
    file_registry,
    consent_manager
) 
from backend.services.file_service import (
    registrar_arquivo,
    consultar_arquivo_autorizado,
)
from backend.security.dependencies import (
    obter_usuario_autenticado,
    exigir_csrf,
    exigir_profissional_ou_instituicao_com_csrf,
    exigir_paciente
)

router = APIRouter(
    prefix="/files",
    tags=["Arquivos"],
    dependencies=[Depends(obter_usuario_autenticado)],
)


# =========================================================
# SCHEMAS
# =========================================================

class FileAccessRequest(BaseModel):
    consent_id: int = Field(
        ...,
        gt=0,
        description=(
            "Identificador do consentimento "
            "registrado na blockchain."
        ),
    )


# =========================================================
# CADASTRAR ARQUIVO
# =========================================================

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MiB



@router.post("/", status_code=201)
async def cadastrar_arquivo(
    username_paciente: str = Form(
        ...,
        min_length=1,
        description="Nome de usuário do paciente."
    ),
    categoria: str = Form(
        ...,
        description=(
            "Categoria do documento: RESULTADOS_LABORATORIAIS, "
            "EXAMES_IMAGEM ou HISTORICO_MEDICO."
        ),
    ),
    arquivo: UploadFile = File(...),
    usuario: dict = Depends(
        exigir_profissional_ou_instituicao_com_csrf
    ),
):
    """
    Registra um documento clínico para o paciente
    informado pelo profissional autenticado.
    """

    try:
        paciente = consultar_paciente_por_username(
            username_paciente
        )

        if paciente is None:
            raise HTTPException(
                status_code=404,
                detail="Paciente não encontrado ou indisponível.",
            )

        conteudo = await arquivo.read(MAX_FILE_SIZE + 1)

        if len(conteudo) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Arquivo excede o limite de 10 MiB.",
            )

        resultado = registrar_arquivo(
            endereco_paciente=paciente["account_address"],
            endereco_responsavel=usuario["account_address"],
            nome_arquivo=arquivo.filename or "arquivo.bin",
            conteudo=conteudo,
            categoria=categoria,
        )

        # Retornar somente os dados necessários ao cliente.
        return {
            "message": "Documento registrado com sucesso.",
            "file_id": resultado["file_id"],
            "patient_username": paciente["username"],
            "category": categoria,
        }

    except HTTPException:
        raise

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Dados inválidos para o registro do arquivo.",
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível registrar o arquivo.",
        )

    finally:
        await arquivo.close()


# =========================================================
# LISTAR DOCUMENTOS DO PACIENTE
# =========================================================

@router.get(
    "/mine",
    response_model=list[FileListItem]
)
def listar_meus_arquivos(
    usuario: dict = Depends(exigir_paciente),
):
    """
    Lista os metadados dos documentos vinculados
    ao paciente autenticado.

    Não recupera o conteúdo dos documentos.
    """

    paciente = Web3.to_checksum_address(
        usuario["account_address"]
    )

    categorias_validas = {
        Web3.keccak(text="RESULTADOS_LABORATORIAIS"):
            "RESULTADOS_LABORATORIAIS",

        Web3.keccak(text="EXAMES_IMAGEM"):
            "EXAMES_IMAGEM",

        Web3.keccak(text="HISTORICO_MEDICO"):
            "HISTORICO_MEDICO",
    }

    try:
        eventos = (
            file_registry.events
            .FileRegistered()
            .get_logs(
                from_block=0,
                to_block="latest",
                argument_filters={
                    "patient": paciente
                },
            )
        )

        documentos = []

        for evento in eventos:
            file_id_bytes = evento["args"]["fileId"]

            (
                titular,
                hash_arquivo,
                categoria_bytes,
                data_registro,
                existe,
            ) = file_registry.functions.getFileInfo(
                file_id_bytes
            ).call()

            if not existe:
                continue

            if Web3.to_checksum_address(titular) != paciente:
                continue

            categoria = categorias_validas.get(
                categoria_bytes
            )

            if categoria is None:
                continue

            endereco_responsavel = (
                file_registry.functions
                .getFileRegistrar(file_id_bytes)
                .call()
            )

            responsavel = buscar_usuario_por_endereco(
                endereco_responsavel
            )

            nome_responsavel = (
                responsavel["username"]
                if responsavel
                else "Responsável não identificado"
            )

            documentos.append(
                FileListItem(
                    file_id=Web3.to_hex(file_id_bytes),
                    category=categoria,
                    registered_at_iso=datetime.fromtimestamp(
                        data_registro,
                        tz=timezone.utc
                    ).isoformat(),
                    registered_by=nome_responsavel,
                )
            )

        documentos.sort(
            key=lambda item: item.registered_at_iso,
            reverse=True,
        )

        return documentos

    except Exception:
        raise HTTPException(
            status_code=502,
            detail=(
                "Não foi possível consultar "
                "os documentos na blockchain."
            ),
        )

# =========================================================
# LISTAR DOCUMENTOS ABRANGIDOS POR UM CONSENTIMENTO
# =========================================================

@router.get(
    "/authorized/{consent_id}",
    response_model=list[AuthorizedFileItem],
)
def listar_arquivos_autorizados(
    consent_id: int,
    usuario: dict = Depends(obter_usuario_autenticado),
):
    """
    Lista metadados de documentos abrangidos
    por um consentimento válido do destinatário
    autenticado.

    Não recupera conteúdo clínico.
    """

    if consent_id < 1:
        raise HTTPException(
            status_code=400,
            detail="Identificador de consentimento inválido.",
        )

    eh_profissional = (
        usuario["entity_type"] == "person"
        and "professional" in usuario["roles"]
    )

    eh_instituicao = (
        usuario["entity_type"] == "institution"
    )

    if not (eh_profissional or eh_instituicao):
        raise HTTPException(
            status_code=403,
            detail="Operação não permitida.",
        )

    destinatario = Web3.to_checksum_address(
        usuario["account_address"]
    )

    categorias_validas = {
        Web3.keccak(text="RESULTADOS_LABORATORIAIS"):
            "RESULTADOS_LABORATORIAIS",
        Web3.keccak(text="EXAMES_IMAGEM"):
            "EXAMES_IMAGEM",
        Web3.keccak(text="HISTORICO_MEDICO"):
            "HISTORICO_MEDICO",
    }

    try:
        (
            paciente,
            receptor,
            tipo,
            categoria_consentida,
            arquivos_consentidos,
            expiracao,
            ativo,
            valido,
        ) = consent_manager.functions.getConsentStatus(
            consent_id
        ).call()

        # O consentimento precisa pertencer
        # ao destinatário autenticado.
        if Web3.to_checksum_address(receptor) != destinatario:
            raise HTTPException(
                status_code=403,
                detail="Consentimento não disponível.",
            )

        # Revogações e expirações impedem a listagem.
        if not ativo or not valido:
            raise HTTPException(
                status_code=403,
                detail="Consentimento revogado ou expirado.",
            )

        paciente = Web3.to_checksum_address(paciente)

        eventos = (
            file_registry.events
            .FileRegistered()
            .get_logs(
                from_block=0,
                to_block="latest",
                argument_filters={"patient": paciente},
            )
        )

        documentos = []

        for evento in eventos:
            file_id_bytes = evento["args"]["fileId"]

            (
                titular_arquivo,
                hash_arquivo,
                categoria_arquivo,
                data_registro,
                existe,
            ) = file_registry.functions.getFileInfo(
                file_id_bytes
            ).call()

            if not existe:
                continue

            if Web3.to_checksum_address(
                titular_arquivo
            ) != paciente:
                continue

            # Validar o escopo no próprio ConsentManager.
            # eth_call não envia transação.
            autorizado = (
                consent_manager.functions.authorizeAccess(
                    consent_id,
                    file_id_bytes,
                    categoria_arquivo,
                    paciente,
                ).call({"from": destinatario})
            )

            if not autorizado:
                continue

            categoria = categorias_validas.get(
                categoria_arquivo
            )

            if categoria is None:
                continue

            responsavel_endereco = (
                file_registry.functions
                .getFileRegistrar(file_id_bytes)
                .call()
            )

            responsavel = buscar_usuario_por_endereco(
                responsavel_endereco
            )

            nome_responsavel = (
                responsavel["username"]
                if responsavel
                else "Responsável não identificado"
            )

            documentos.append(
                AuthorizedFileItem(
                    file_id=Web3.to_hex(file_id_bytes),
                    category=categoria,
                    registered_at_iso=datetime.fromtimestamp(
                        data_registro,
                        tz=timezone.utc,
                    ).isoformat(),
                    registered_by=nome_responsavel,
                )
            )

        documentos.sort(
            key=lambda item: item.registered_at_iso,
            reverse=True,
        )

        return documentos

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=502,
            detail=(
                "Não foi possível consultar "
                "os documentos autorizados."
            ),
        )

# =========================================================
# CONSULTAR METADADOS DO ARQUIVO
# =========================================================

@router.get("/{file_id}")
def consultar_arquivo(
    file_id: str,
    usuario: dict = Depends(obter_usuario_autenticado),
):
    """
    Consulta os metadados de um arquivo registrado
    no contrato FileRegistry.
    """

    try:
        file_id_bytes = Web3.to_bytes(hexstr=file_id)

        if len(file_id_bytes) != 32:
            raise ValueError(
                "O identificador do arquivo deve possuir 32 bytes."
            )

        (
            paciente,
            hash_arquivo,
            categoria_bytes,
            data_registro,
            existe,
        ) = file_registry.functions.getFileInfo(
            file_id_bytes
        ).call()

        if not existe:
            raise HTTPException(
                status_code=404,
                detail="Arquivo não encontrado na blockchain."
            )
        # Consultar o responsável pelo registro.
        responsavel = file_registry.functions.getFileRegistrar(
            file_id_bytes
        ).call()

        # Identidade obtida da sessão autenticada.
        solicitante = Web3.to_checksum_address(
            usuario["account_address"]
        )

        # Permitir consulta somente ao titular ou responsável.
        if solicitante not in (
            Web3.to_checksum_address(paciente),
            Web3.to_checksum_address(responsavel),
        ):
            raise HTTPException(
                status_code=403,
                detail="Usuário não autorizado a consultar este arquivo.",
            )

        categorias_validas = {
            Web3.keccak(text="RESULTADOS_LABORATORIAIS"):
                "RESULTADOS_LABORATORIAIS",
            Web3.keccak(text="EXAMES_IMAGEM"):
                "EXAMES_IMAGEM",
            Web3.keccak(text="HISTORICO_MEDICO"):
                "HISTORICO_MEDICO",
        }

        categoria = categorias_validas.get(categoria_bytes)

        if categoria is None:
            raise ValueError(
                "Categoria registrada para o arquivo é inválida."
            )

        return {
            "file_id": Web3.to_hex(file_id_bytes),
            "patient": Web3.to_checksum_address(paciente),
            "registered_by": Web3.to_checksum_address(responsavel),
            "category": categoria,
            "file_hash": Web3.to_hex(hash_arquivo),
            "registered_at": data_registro,
            "exists": existe,
        }

    except HTTPException:
        raise

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Identificador ou metadados do arquivo inválidos."
        )

    except Exception as erro:
        raise HTTPException(
            status_code=500,
            detail="Não foi possível consultar os metadados do arquivo."
        )


# =========================================================
# ACESSAR ARQUIVO MEDIANTE CONSENTIMENTO
# =========================================================

@router.post("/{file_id}/access")
def acessar_arquivo(
    file_id: str,
    dados: FileAccessRequest,
    usuario: dict = Depends(
        exigir_profissional_ou_instituicao_com_csrf
    ),
):
    """
    Verifica o consentimento, autoriza ou nega o acesso,
    valida a integridade e registra a tentativa no AccessAudit.

    O conteúdo recuperado é retornado em Base64.
    """

    try:
        resultado = consultar_arquivo_autorizado(
            file_id=file_id,
            consent_id=dados.consent_id,
            endereco_profissional=usuario["account_address"],
        )

        # Converter conteúdo binário para Base64
        conteudo_base64 = base64.b64encode(
            resultado["content"]
        ).decode("utf-8")

        return {
            "message": resultado["message"],
            "file_id": resultado["file_id"],
            "patient": resultado["patient"],
            "recipient": resultado["recipient"],
            "consent_id": resultado["consent_id"],
            "consent_type": resultado["consent_type"],
            "category": resultado["category"],
            "file_hash": resultado["file_hash"],
            "registered_at": resultado["registered_at"],
            "expires_at": resultado["expires_at"],
            "integrity_valid": resultado["integrity_valid"],
            "content_base64": conteudo_base64,
            "content_encoding": "base64",
            "filename": Path(
                resultado["storage_reference"]
            ).name,
            "audit": {
                "audit_id": resultado["audit_id"],
                "transaction_hash": resultado["audit_transaction_hash"],
                "block_number": resultado["audit_block_number"],
                "gas_used": resultado["audit_gas_used"],
            },
        }

    except FileNotFoundError as erro:
        raise HTTPException(
            status_code=404,
            detail=str(erro)
        )

    except PermissionError as erro:
        raise HTTPException(
            status_code=403,
            detail=str(erro)
        )

    except ValueError as erro:
        status = (
            409 if "Integridade comprometida" in str(erro)
            else 400
        )

        raise HTTPException(
            status_code=status,
            detail=str(erro)
        )

    except RuntimeError as erro:
        raise HTTPException(
            status_code=500,
            detail=str(erro)
        )

    except Exception as erro:
        raise HTTPException(
            status_code=500,
            detail=f"Falha ao acessar arquivo: {erro}"
        )
