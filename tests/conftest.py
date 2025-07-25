import pytest
from app import app as flask_app # Importa a sua instância principal da app

@pytest.fixture
def app():
    """Cria e configura uma nova instância da app para cada teste."""
    
    # -- Configurações específicas para o ambiente de teste --
    # Usamos uma base de dados em memória para os testes serem rápidos e isolados
    flask_app.config.update({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", # Base de dados em memória
        "WTF_CSRF_ENABLED": False, # Desativa a proteção CSRF nos formulários para os testes
        "LOGIN_DISABLED": False, # Garante que o login está ativo
    })

    yield flask_app

@pytest.fixture
def client(app):
    """Um cliente de teste para a aplicação."""
    return app.test_client()

@pytest.fixture
def runner(app):
    """Um runner para executar comandos CLI do Flask."""
    return app.test_cli_runner()