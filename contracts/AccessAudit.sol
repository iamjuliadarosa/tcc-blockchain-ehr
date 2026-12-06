// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract AccessAudit {

    address public administrator;

    mapping(address => bool) public authorizedServices;

    struct AccessRecord {
        uint256 id;
        address patient;
        address requester;
        bytes32 fileId;
        uint256 consentId;
        bool authorized;
        bool retrieved;
        uint256 timestamp;
    }

    uint256 private nextAccessId = 1;

    mapping(uint256 => AccessRecord) private accessRecords;

    event ServiceAuthorizationChanged(
        address indexed service,
        bool authorized
    );

    event AccessRegistered(
        uint256 indexed accessId,
        address indexed patient,
        address indexed requester,
        bytes32 fileId,
        uint256 consentId,
        bool authorized,
        bool retrieved,
        uint256 timestamp
    );

    constructor() {
        administrator = msg.sender;
    }

    modifier onlyAdministrator() {
        require(
            msg.sender == administrator,
            "Not administrator"
        );
        _;
    }

    modifier onlyAuthorizedService() {
        require(
            authorizedServices[msg.sender],
            "Service not authorized"
        );
        _;
    }

    // Autoriza um servico a registrar operacoes
    function setAuthorizedService(
        address service,
        bool authorized
    ) external onlyAdministrator {

        require(service != address(0), "Invalid service");

        authorizedServices[service] = authorized;

        emit ServiceAuthorizationChanged(
            service,
            authorized
        );
    }

    // Registra uma tentativa de acesso
    function registerAccess(
        address patient,
        address requester,
        bytes32 fileId,
        uint256 consentId,
        bool authorized,
        bool retrieved
    ) external onlyAuthorizedService returns (uint256) {

        require(patient != address(0), "Invalid patient");
        require(requester != address(0), "Invalid requester");
        require(fileId != bytes32(0), "Invalid file ID");

        // Um arquivo nao pode ser recuperado se o acesso foi negado
        require(
            !retrieved || authorized,
            "Unauthorized retrieval"
        );

        uint256 accessId = nextAccessId++;

        accessRecords[accessId] = AccessRecord({
            id: accessId,
            patient: patient,
            requester: requester,
            fileId: fileId,
            consentId: consentId,
            authorized: authorized,
            retrieved: retrieved,
            timestamp: block.timestamp
        });

        emit AccessRegistered(
            accessId,
            patient,
            requester,
            fileId,
            consentId,
            authorized,
            retrieved,
            block.timestamp
        );

        return accessId;
    }

    // Consulta um registro de auditoria
    function getAccessRecord(
        uint256 accessId
    ) external view returns (
        address patient,
        address requester,
        bytes32 fileId,
        uint256 consentId,
        bool authorized,
        bool retrieved,
        uint256 timestamp
    ) {

        AccessRecord storage record = accessRecords[accessId];

        require(record.id != 0, "Record not found");

        return (
            record.patient,
            record.requester,
            record.fileId,
            record.consentId,
            record.authorized,
            record.retrieved,
            record.timestamp
        );
    }

    // Consulta a quantidade de registros de acesso
    function getTotalAccessRecords()
        external
        view
        returns (uint256)
    {
        return nextAccessId - 1;
    }
}