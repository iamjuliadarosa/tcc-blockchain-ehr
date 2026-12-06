// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;


// Interface para consulta de identidades existentes.
interface IIdentityRegistry {

    function getIdentity(
        address account
    ) external view returns (
        uint8 entityType,
        bytes32 identifier,
        uint8 roles,
        bool active
    );
}


contract FileRegistry {

    uint8 private constant PERSON = 1;
    uint8 private constant INSTITUTION = 2;

    uint8 private constant PATIENT = 1;
    uint8 private constant PROFESSIONAL = 2;

    IIdentityRegistry public immutable identityRegistry;


    struct FileRecord {
        bytes32 fileId;
        address patient;
        address registeredBy;
        bytes32 fileHash;
        string storageReference;
        bytes32 category;
        uint256 registeredAt;
        bool exists;
    }


    mapping(bytes32 => FileRecord) private files;


    event FileRegistered(
        bytes32 indexed fileId,
        address indexed patient,
        address indexed registeredBy,
        bytes32 fileHash,
        bytes32 category,
        uint256 registeredAt
    );


    constructor(address identityRegistryAddress) {

        require(
            identityRegistryAddress != address(0),
            "Invalid IdentityRegistry address"
        );

        require(
            identityRegistryAddress.code.length > 0,
            "IdentityRegistry contract not found"
        );

        identityRegistry = IIdentityRegistry(
            identityRegistryAddress
        );
    }


    // =====================================================
    // VALIDACAO DO PACIENTE
    // =====================================================

    function _validatePatient(
        address patient
    ) internal view {

        (
            uint8 entityType,
            ,
            uint8 roles,
            bool active
        ) = identityRegistry.getIdentity(patient);

        require(active, "Patient is inactive");

        require(
            entityType == PERSON,
            "Patient must be a person"
        );

        require(
            (roles & PATIENT) != 0,
            "Identity does not have patient role"
        );
    }


    // =====================================================
    // VALIDACAO DO RESPONSAVEL PELO REGISTRO
    // =====================================================

    function _validateRegistrar(
        address registrar
    ) internal view {

        (
            uint8 entityType,
            ,
            uint8 roles,
            bool active
        ) = identityRegistry.getIdentity(registrar);

        require(active, "Registrar is inactive");

        bool isProfessional = (
            entityType == PERSON &&
            (roles & PROFESSIONAL) != 0
        );

        bool isInstitution = (
            entityType == INSTITUTION
        );

        require(
            isProfessional || isInstitution,
            "Registrar is not authorized"
        );
    }


    // =====================================================
    // REGISTRAR ARQUIVO
    // =====================================================

    function registerFile(
        bytes32 fileId,
        address patient,
        bytes32 fileHash,
        string calldata storageReference,
        bytes32 category
    ) external {

        require(fileId != bytes32(0), "Invalid file ID");
        require(patient != address(0), "Invalid patient");
        require(fileHash != bytes32(0), "Invalid file hash");

        require(
            bytes(storageReference).length > 0,
            "Invalid reference"
        );

        require(
            category != bytes32(0),
            "Invalid category"
        );

        require(
            !files[fileId].exists,
            "File already registered"
        );

        _validatePatient(patient);
        _validateRegistrar(msg.sender);

        files[fileId] = FileRecord({
            fileId: fileId,
            patient: patient,
            registeredBy: msg.sender,
            fileHash: fileHash,
            storageReference: storageReference,
            category: category,
            registeredAt: block.timestamp,
            exists: true
        });

        emit FileRegistered(
            fileId,
            patient,
            msg.sender,
            fileHash,
            category,
            block.timestamp
        );
    }


    // =====================================================
    // CONSULTAR REFERENCIA DE ARMAZENAMENTO
    // =====================================================

    function fetchFilePath(
        bytes32 fileId
    ) external view returns (string memory) {

        require(files[fileId].exists, "File not found");

        return files[fileId].storageReference;
    }


    // =====================================================
    // CONSULTAR HASH
    // =====================================================

    function fetchFileHash(
        bytes32 fileId
    ) external view returns (bytes32) {

        require(files[fileId].exists, "File not found");

        return files[fileId].fileHash;
    }


    // =====================================================
    // CONSULTAR CATEGORIA
    // =====================================================

    function fetchFileCategory(
        bytes32 fileId
    ) external view returns (bytes32) {

        require(files[fileId].exists, "File not found");

        return files[fileId].category;
    }


    // =====================================================
    // CONSULTAR METADADOS
    // =====================================================

    function getFileInfo(
        bytes32 fileId
    ) external view returns (
        address patient,
        bytes32 fileHash,
        bytes32 category,
        uint256 registeredAt,
        bool exists
    ) {

        FileRecord storage file = files[fileId];

        return (
            file.patient,
            file.fileHash,
            file.category,
            file.registeredAt,
            file.exists
        );
    }


    // =====================================================
    // CONSULTAR RESPONSAVEL PELO REGISTRO
    // =====================================================

    function getFileRegistrar(
        bytes32 fileId
    ) external view returns (address) {

        require(files[fileId].exists, "File not found");

        return files[fileId].registeredBy;
    }


    // =====================================================
    // VALIDAR INTEGRIDADE
    // =====================================================

    function validateFile(
        bytes32 fileId,
        bytes32 calculatedHash
    ) external view returns (bool) {

        require(files[fileId].exists, "File not found");

        return files[fileId].fileHash == calculatedHash;
    }
}