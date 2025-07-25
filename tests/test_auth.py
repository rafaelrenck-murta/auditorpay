def test_login_page_loads(client):
    """
    TESTE 1: Garante que a página de login (rota /login) carrega com sucesso.
    """
    # Usa o 'client' para fazer um pedido GET para a rota /login
    response = client.get('/login')

    # 'assert' é a palavra-chave para verificar se algo é verdadeiro.
    # Se a condição for falsa, o teste falha.

    # Verificação 1: O código de status HTTP deve ser 200 (OK)
    assert response.status_code == 200
    
    # Verificação 2: O HTML da página deve conter um texto que esperamos encontrar
    # Usamos b'' para indicar que estamos a procurar em 'bytes'
    assert b"Por favor, faca o login" in response.data