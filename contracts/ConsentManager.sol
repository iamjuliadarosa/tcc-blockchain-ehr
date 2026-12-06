
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract ConsentManager {

    enum ConsentType {
        FullAccess,
        CategoryAccess,
        SpecificFiles
    }

    struct Consent {
        uint256 id;
        address patient;
        address recipient;
        ConsentType consentType;
        bytes32 category;
        bytes32[] fileIds;
        uint256 expiresAt;
        bool active;
    }

    uint256 private nextConsentId = 1;

    mapping(uint256 => Consent) private consents;

    event ConsentGranted(
        uint256 indexed consentId,
        address indexed patient,
        address indexed recipient,
        ConsentType consentType,
        bytes32 category,
        uint256 expiresAt
    );

    event ConsentRevoked(
        uint256 indexed consentId,
        address indexed patient
    );

    // =====================================================
    // CONCESSÃO DE ACESSO COMPLETO
    // =====================================================

    function grantFullAccess(
        address recipient,
        uint256 expiresAt
    ) external returns (uint256) {

        _validateRecipient(recipient, expiresAt);

        uint256 consentId = nextConsentId++;

        Consent storage consent = consents[consentId];

        consent.id = consentId;
        consent.patient = msg.sender;
        consent.recipient = recipient;
        consent.consentType = ConsentType.FullAccess;
        consent.expiresAt = expiresAt;
        consent.active = true;

        emit ConsentGranted(
            consentId,
            msg.sender,
            recipient,
            ConsentType.FullAccess,
            bytes32(0),
            expiresAt
        );

        return consentId;
    }

    // =====================================================
    // CONCESSÃO DE ACESSO POR CATEGORIA
    // =====================================================

    function grantCategoryAccess(
        address recipient,
        bytes32 category,
        uint256 expiresAt
    ) external returns (uint256) {

        _validateRecipient(recipient, expiresAt);

        require(category != bytes32(0), "Invalid category");

        uint256 consentId = nextConsentId++;

        Consent storage consent = consents[consentId];

        consent.id = consentId;
        consent.patient = msg.sender;
        consent.recipient = recipient;
        consent.consentType = ConsentType.CategoryAccess;
        consent.category = category;
        consent.expiresAt = expiresAt;
        consent.active = true;

        emit ConsentGranted(
            consentId,
            msg.sender,
            recipient,
            ConsentType.CategoryAccess,
            category,
            expiresAt
        );

        return consentId;
    }

    // =====================================================
    // CONCESSÃO DE ACESSO A DOCUMENTOS ESPECÍFICOS
    // =====================================================

    function grantSpecificFiles(
        address recipient,
        bytes32[] calldata fileIds,
        uint256 expiresAt
    ) external returns (uint256) {

        _validateRecipient(recipient, expiresAt);

        require(fileIds.length > 0, "Empty file list");

        uint256 consentId = nextConsentId++;

        Consent storage consent = consents[consentId];

        consent.id = consentId;
        consent.patient = msg.sender;
        consent.recipient = recipient;
        consent.consentType = ConsentType.SpecificFiles;
        consent.expiresAt = expiresAt;
        consent.active = true;

        for (uint256 i = 0; i < fileIds.length; i++) {

            require(
                fileIds[i] != bytes32(0),
                "Invalid file ID"
            );

            for (uint256 j = 0; j < i; j++) {
                require(
                    fileIds[i] != fileIds[j],
                    "Duplicate file ID"
                );
            }

            consent.fileIds.push(fileIds[i]);
        }

        emit ConsentGranted(
            consentId,
            msg.sender,
            recipient,
            ConsentType.SpecificFiles,
            bytes32(0),
            expiresAt
        );

        return consentId;
    }

    // =====================================================
    // REVOGAÇÃO
    // =====================================================

    function revokeConsent(uint256 consentId) external {

        Consent storage consent = consents[consentId];

        require(
            consent.patient == msg.sender,
            "Not the patient"
        );

        require(
            consent.active,
            "Consent already inactive"
        );

        consent.active = false;

        emit ConsentRevoked(
            consentId,
            msg.sender
        );
    }

    // =====================================================
    // VALIDAÇÃO DO CONSENTIMENTO
    // =====================================================

    function checkConsent(
        uint256 consentId
    ) public view returns (bool) {

        Consent storage consent = consents[consentId];

        return (
            consent.patient != address(0) &&
            consent.active &&
            consent.expiresAt > block.timestamp
        );
    }

    // =====================================================
    // AUTORIZAÇÃO DE ACESSO A UM DOCUMENTO
    // =====================================================

    function authorizeAccess(
        uint256 consentId,
        bytes32 requestedFileId,
        bytes32 requestedCategory,
        address filePatient
    ) external view returns (bool) {

        Consent storage consent = consents[consentId];

        if (!checkConsent(consentId)) {
            return false;
        }

        if (consent.recipient != msg.sender) {
            return false;
        }

        if (consent.patient != filePatient) {
            return false;
        }

        // Acesso a todos os documentos do paciente
        if (consent.consentType == ConsentType.FullAccess) {
            return true;
        }

        // Acesso a uma categoria específica
        if (consent.consentType == ConsentType.CategoryAccess) {
            return consent.category == requestedCategory;
        }

        // Acesso somente aos documentos selecionados
        if (consent.consentType == ConsentType.SpecificFiles) {

            for (uint256 i = 0; i < consent.fileIds.length; i++) {
                if (consent.fileIds[i] == requestedFileId) {
                    return true;
                }
            }
        }

        return false;
    }

    // =====================================================
    // CONSULTA DO CONSENTIMENTO
    // =====================================================

    function getConsentStatus(
        uint256 consentId
    ) external view returns (
        address patient,
        address recipient,
        ConsentType consentType,
        bytes32 category,
        bytes32[] memory fileIds,
        uint256 expiresAt,
        bool active,
        bool valid
    ) {

        Consent storage consent = consents[consentId];

        return (
            consent.patient,
            consent.recipient,
            consent.consentType,
            consent.category,
            consent.fileIds,
            consent.expiresAt,
            consent.active,
            checkConsent(consentId)
        );
    }

    // =====================================================
    // VALIDAÇÕES INTERNAS
    // =====================================================

    function _validateRecipient(
        address recipient,
        uint256 expiresAt
    ) internal view {

        require(
            recipient != address(0),
            "Invalid recipient"
        );

        require(
            recipient != msg.sender,
            "Invalid recipient"
        );

        require(
            expiresAt > block.timestamp,
            "Invalid expiration"
        );
    }
}