
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract IdentityRegistry {

    enum EntityType {
        None,
        Person,
        Institution
    }

    uint8 public constant PATIENT = 1;
    uint8 public constant PROFESSIONAL = 2;

    struct Identity {
        EntityType entityType;
        bytes32 identifier;
        uint8 roles;
        bool active;
    }

    mapping(address => Identity) public identities;

    mapping(address => mapping(address => bool))
        public institutionLinks;

    address public admin;

    event PersonRegistered(
        address indexed account,
        bytes32 identifier,
        uint8 roles
    );

    event InstitutionRegistered(
        address indexed account,
        bytes32 identifier
    );

    event RoleChanged(
        address indexed account,
        uint8 roles
    );

    event InstitutionLinkChanged(
        address indexed professional,
        address indexed institution,
        bool active
    );

    event IdentityDeactivated(
        address indexed account
    );

    constructor() {
        admin = msg.sender;
    }

    modifier onlyAdmin() {
        require(msg.sender == admin, "Only admin");
        _;
    }

    // =====================================================
    // CADASTRO DE PESSOA
    // =====================================================

    function registerPerson(
        address account,
        bytes32 identifier,
        uint8 roles
    ) external onlyAdmin {

        require(account != address(0), "Invalid address");
        require(identifier != bytes32(0), "Invalid identifier");
        require(roles > 0 && roles <= 3, "Invalid roles");

        require(
            !identities[account].active,
            "Identity already registered"
        );

        identities[account] = Identity({
            entityType: EntityType.Person,
            identifier: identifier,
            roles: roles,
            active: true
        });

        emit PersonRegistered(account, identifier, roles);
    }

    // =====================================================
    // CADASTRO DE INSTITUIÇÃO
    // =====================================================

    function registerInstitution(
        address account,
        bytes32 identifier
    ) external onlyAdmin {

        require(account != address(0), "Invalid address");
        require(identifier != bytes32(0), "Invalid identifier");

        require(
            !identities[account].active,
            "Identity already registered"
        );

        identities[account] = Identity({
            entityType: EntityType.Institution,
            identifier: identifier,
            roles: 0,
            active: true
        });

        emit InstitutionRegistered(account, identifier);
    }

    // =====================================================
    // ALTERAÇÃO DOS PAPÉIS DE UMA PESSOA
    // =====================================================

    function setPersonRoles(
        address account,
        uint8 roles
    ) external onlyAdmin {

        Identity storage identity = identities[account];

        require(identity.active, "Identity not found");

        require(
            identity.entityType == EntityType.Person,
            "Not a person"
        );

        require(roles > 0 && roles <= 3, "Invalid roles");

        identity.roles = roles;

        emit RoleChanged(account, roles);
    }

    // =====================================================
    // VÍNCULO PROFISSIONAL-INSTITUIÇÃO
    // =====================================================

    function setInstitutionLink(
        address professional,
        address institution,
        bool active
    ) external onlyAdmin {

        Identity storage person = identities[professional];
        Identity storage organization = identities[institution];

        require(person.active, "Professional not found");
        require(organization.active, "Institution not found");

        require(
            person.entityType == EntityType.Person,
            "Invalid professional entity"
        );

        require(
            organization.entityType == EntityType.Institution,
            "Invalid institution entity"
        );

        require(
            (person.roles & PROFESSIONAL) != 0,
            "Identity is not professional"
        );

        institutionLinks[professional][institution] = active;

        emit InstitutionLinkChanged(
            professional,
            institution,
            active
        );
    }

    // =====================================================
    // CONSULTA DE VÍNCULO
    // =====================================================

    function isProfessionalOfInstitution(
        address professional,
        address institution
    ) external view returns (bool) {

        Identity storage person = identities[professional];
        Identity storage organization = identities[institution];

        return (
            person.active &&
            person.entityType == EntityType.Person &&
            (person.roles & PROFESSIONAL) != 0 &&
            organization.active &&
            organization.entityType == EntityType.Institution &&
            institutionLinks[professional][institution]
        );
    }

    // =====================================================
    // DESATIVAÇÃO
    // =====================================================

    function deactivateIdentity(
        address account
    ) external onlyAdmin {

        Identity storage identity = identities[account];

        require(identity.active, "Identity not found");

        identity.active = false;

        emit IdentityDeactivated(account);
    }

    // =====================================================
    // CONSULTA DE IDENTIDADE
    // =====================================================

    function getIdentity(
        address account
    ) external view returns (
        EntityType entityType,
        bytes32 identifier,
        uint8 roles,
        bool active
    ) {

        Identity storage identity = identities[account];

        return (
            identity.entityType,
            identity.identifier,
            identity.roles,
            identity.active
        );
    }
}