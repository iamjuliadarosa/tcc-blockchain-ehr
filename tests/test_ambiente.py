
def test_contratos_disponiveis(blockchain, contratos):
    """Verifica a conexão e os contratos implantados."""

    assert blockchain.is_connected()

    assert blockchain.eth.chain_id > 0

    consent_manager = contratos["ConsentManager"]

    funcoes = [
        item["name"]
        for item in consent_manager.abi
        if item["type"] == "function"
    ]

    assert "grantFullAccess" in funcoes
    assert "grantCategoryAccess" in funcoes
    assert "grantSpecificFiles" in funcoes
    assert "authorizeAccess" in funcoes
