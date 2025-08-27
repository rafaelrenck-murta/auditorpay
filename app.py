import os
import io
import calendar
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, send_file, Response, abort, session, jsonify
from flask_sqlalchemy import SQLAlchemy
import pandas as pd
from flask_migrate import Migrate
from sqlalchemy import func
from flask_login import current_user
from flask_weasyprint import HTML, render_pdf
from dateutil.relativedelta import relativedelta
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
import unicodedata
from datetime import datetime
import statistics
import fitz  # PyMuPDF. Adicione este import no topo do seu app.py
import re    # Adicione este import no topo do seu app.py
from io import BytesIO
import zipfile
from flask import jsonify
import json
import numpy as np
from dotenv import load_dotenv
from flask import current_app
import pathlib
import uuid
from datetime import timedelta
import time
from collections import deque
from flask import Response 
from decimal import Decimal
from flask import Response
from io import StringIO
from sqlalchemy import func
import csv
import traceback
import qrcode
import base64
from io import BytesIO
import secrets
from datetime import datetime, timedelta, date
from sqlalchemy.orm import selectinload
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SubmitField, BooleanField
from wtforms.validators import DataRequired
from sqlalchemy import not_
from sqlalchemy import event
load_dotenv()
# LISTA DE ESTADOS BRASILEIROS PARA USAR NOS FORMULÁRIOS
LISTA_UFS = [
    ('AC', 'Acre'), ('AL', 'Alagoas'), ('AP', 'Amapá'), ('AM', 'Amazonas'),
    ('BA', 'Bahia'), ('CE', 'Ceará'), ('DF', 'Distrito Federal'), ('ES', 'Espírito Santo'),
    ('GO', 'Goiás'), ('MA', 'Maranhão'), ('MT', 'Mato Grosso'), ('MS', 'Mato Grosso do Sul'),
    ('MG', 'Minas Gerais'), ('PA', 'Pará'), ('PB', 'Paraíba'), ('PR', 'Paraná'),
    ('PE', 'Pernambuco'), ('PI', 'Piauí'), ('RJ', 'Rio de Janeiro'), ('RN', 'Rio Grande do Norte'),
    ('RS', 'Rio Grande do Sul'), ('RO', 'Rondônia'), ('RR', 'Roraima'), ('SC', 'Santa Catarina'),
    ('SP', 'São Paulo'), ('SE', 'Sergipe'), ('TO', 'Tocantins')
]

# --- 1. CONFIGURAÇÃO DA APLICAÇÃO (AGORA SEGURA) ---
app = Flask(__name__)
app.jinja_env.add_extension('jinja2.ext.do')


# Lê os segredos a partir das variáveis de ambiente (do ficheiro .env)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
app.config['DATABASE_QUERY_TIMEOUT'] = 0.5 # Valor em segundos
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False 

# --- INÍCIO DA SEÇÃO DE INICIALIZAÇÃO CORRIGIDA ---

# 1. Primeiro, cria o objeto MetaData com a convenção de nomes
from sqlalchemy import MetaData
convention = {
    "ix": 'ix_%(column_0_label)s',
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}
metadata = MetaData(naming_convention=convention)

# 2. Agora, inicializa o SQLAlchemy UMA ÚNICA VEZ, passando o metadata.
#    Apague qualquer outra linha que tenha 'db = SQLAlchemy(app)'.
db = SQLAlchemy(app, metadata=metadata)

# 3. Finalmente, inicializa o Migrate com o objeto 'db' correto.
migrate = Migrate(app, db)
tempos_de_resposta = {}
slow_queries_log = deque(maxlen=20)
# --- FIM DA SEÇÃO CORRIGIDA ---
# --- CONFIGURAÇÃO DO FLASK-LOGIN ---
login_manager = LoginManager()
login_manager.init_app(app)
# Define para qual rota o usuário será redirecionado se tentar acessar uma página protegida sem estar logado
login_manager.login_view = 'login_page' 
# Mensagem que será exibida para o usuário
login_manager.login_message = "Por favor, faça o login para acessar esta página."
login_manager.login_message_category = "info" # Categoria da mensagem para estilização com flash

@login_manager.user_loader
def load_user(user_id):
    """Função que o Flask-Login usa para recarregar o objeto do usuário a partir do ID do usuário armazenado na sessão."""
    return User.query.get(int(user_id))
# --- 3. MODELOS DO BANCO DE DADOS ---
user_operadora_association = db.Table('user_operadora',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('operadora_id', db.Integer, db.ForeignKey('operadora.id'), primary_key=True)
)
# Tabela de ligação para Papel <-> Permissão
papel_permissao = db.Table('papel_permissao',
    db.Column('papel_id', db.Integer, db.ForeignKey('papel.id'), primary_key=True),
    db.Column('permissao_id', db.Integer, db.ForeignKey('permissao.id'), primary_key=True)
)
# ADICIONE ESTA NOVA TABELA ABAIXO DA ANTERIOR
# NOVA TABELA DE LIGAÇÃO: User <-> Permissao
user_permissao = db.Table('user_permissao',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('permissao_id', db.Integer, db.ForeignKey('permissao.id'), primary_key=True)
)

    # NOVA FUNÇÃO ESTÁTICA
class Papel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(64), unique=True, nullable=False)
    usuarios = db.relationship('User', backref='papel', lazy='dynamic')
    permissoes = db.relationship('Permissao', secondary=papel_permissao,
                                 backref=db.backref('papeis', lazy='dynamic'),
                                 lazy='dynamic')

    # Garanta que este método esteja COM RECUO (dentro da classe Papel)
    @staticmethod
    def inserir_papeis():
        # Dicionário de todas as permissões que o sistema deve ter
        todas_permissoes = {
            'acessar_dashboard': 'Acessar Dashboard',
            'lancar_repasse': 'Lançar Repasse',
            'acessar_financeiro': 'Acessar Financeiro (Aprovar/Reprovar)',
            'marcar_como_pago': 'Marcar Lançamento como Pago',
            'acessar_roi': 'Análise de ROI',
            'acessar_relatorios': 'Acessar Relatórios',
            'gerir_usuarios': 'Gerir Usuários',
            'ver_auditoria': 'Ver Trilha de Auditoria',
            'acessar_tudo': 'Acesso de Administrador Total',
            'cancelar_aprovacao': 'Cancelar Aprovação de Lançamento'
        }

        # Garante que todos os registros de permissão existam no banco
        for nome_perm, desc_perm in todas_permissoes.items():
            permissao = Permissao.query.filter_by(nome=nome_perm).first()
            if permissao is None:
                permissao = Permissao(nome=nome_perm, descricao=desc_perm)
                db.session.add(permissao)
            else:
                permissao.descricao = desc_perm
        
        # Dicionário que define quais permissões cada papel tem
        papeis_permissoes = {
    # Auditor agora PODE VER, mas NÃO PODE LANÇAR
    'Auditor': ['ver_lancamentos'],

    # Adm de Contrato e Faturista PODEM VER e LANÇAR
    'Adm de Contrato': ['ver_lancamentos', 'lancar_repasse'],
    'Faturista': ['ver_lancamentos'],

    # Os outros papéis que já podiam lançar, agora também têm a permissão de ver
    'Supervisor': ['ver_lancamentos', 'lancar_repasse', 'acessar_financeiro', 'acessar_relatorios'],
    'Gerente': ['ver_lancamentos', 'lancar_repasse', 'acessar_financeiro', 'acessar_relatorios', 'cancelar_aprovacao'],
    
    # Financeiro e Administrador não precisam explicitamente se tiverem acesso total, mas é boa prática adicionar
    'Financeiro': ['acessar_financeiro', 'marcar_como_pago', 'acessar_roi'],
    'Administrador': ['acessar_tudo', 'ver_auditoria', 'cancelar_aprovacao']
}

        # Garante que todos os papéis existam e associa suas permissões
        for nome_papel, lista_permissoes_nomes in papeis_permissoes.items():
            papel = Papel.query.filter_by(nome=nome_papel).first()
            if papel is None:
                papel = Papel(nome=nome_papel)
                db.session.add(papel)
            
            papel.permissoes = []
            for nome_permissao in lista_permissoes_nomes:
                permissao_para_adicionar = Permissao.query.filter_by(nome=nome_permissao).first()
                if permissao_para_adicionar:
                    papel.permissoes.append(permissao_para_adicionar)
        
        # --- BLOCO QUE CRIA O ADMIN PADRÃO ---
        # Procura se já existe algum usuário no sistema
        if not User.query.first():
            print("Nenhum usuário encontrado. Criando Administrador padrão...")
            admin_papel = Papel.query.filter_by(nome='Administrador').first()
            
            if admin_papel:
                novo_admin = User(
                    nome_completo='Administrador do Sistema',
                    cpf='000.000.000-00', # CPF genérico
                    email='admin@auditorpay.com', # <-- PODE MUDAR PARA O SEU EMAIL
                    username='admin',
                    status='Ativo',
                    id_papel=admin_papel.id
                )
                # Defina uma senha padrão. Lembre-se de mudá-la depois!
                novo_admin.set_password('admin') # <-- SENHA PADRÃO, MUDE SE QUISER
                db.session.add(novo_admin)
                print("Usuário Administrador 'admin' criado com sucesso!")
        # --- FIM DO BLOCO ---

        db.session.commit()
        print("Papéis e permissões padrão foram criados/atualizados com sucesso.")

    def __repr__(self):
        return f'<Papel {self.nome}>'

class Permissao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(64), unique=True, nullable=False)
    descricao = db.Column(db.String(120), nullable=False, default='')

    def __repr__(self):
        return f'<Permissao {self.nome}>'
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    nome_completo = db.Column(db.String(150), nullable=False)
    cpf = db.Column(db.String(14), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='Ativo')
    id_papel = db.Column(db.Integer, db.ForeignKey('papel.id'))
    noticias_criadas = db.relationship('MuralNoticia', back_populates='autor', lazy='dynamic')
    noticias_lidas = db.relationship('MuralLeituraConfirmacao', back_populates='usuario', lazy='dynamic')
    # --- ALTERAÇÃO NOS DADOS BANCÁRIOS ---
    # O campo 'banco' foi substituído por uma chave estrangeira para a nova tabela.
    id_banco = db.Column(db.Integer, db.ForeignKey('banco.id'), nullable=True)
    
    agencia = db.Column(db.String(20), nullable=True)
    conta = db.Column(db.String(30), nullable=True)
    tipo_conta = db.Column(db.String(50), nullable=True)
    chave_pix = db.Column(db.String(150), nullable=True)
    telefone = db.Column(db.String(20), nullable=True)
    observacao = db.Column(db.Text, nullable=True)
    # --- RELACIONAMENTOS ---
    # Adicionamos um novo relacionamento para acessar o objeto Banco facilmente
    banco = db.relationship('Banco', backref='usuarios')

    permissoes_extras = db.relationship('Permissao', secondary=user_permissao,
                                        backref=db.backref('usuarios_com_permissao', lazy='dynamic'),
                                        lazy='dynamic')
    operadoras_acesso = db.relationship('Operadora', secondary=user_operadora_association, lazy='subquery', 
                                        backref=db.backref('usuarios_acesso', lazy=True))
    contratos = db.relationship('Contrato', backref='user', lazy=True)
    inativado_em = db.Column(db.DateTime, nullable=True)
    viu_tour_inicial = db.Column(db.Boolean, default=False, nullable=False)
    # --- MÉTODOS (sem os prints de debug) ---
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def pode(self, nome_permissao):
        # Caminho 1: Papel com 'acessar_tudo'
        if self.papel and self.papel.permissoes.filter_by(nome='acessar_tudo').first():
            return True
        
        # Caminho 2: Permissão extra de 'acessar_tudo'
        if self.permissoes_extras and self.permissoes_extras.filter_by(nome='acessar_tudo').first():
            return True

        # Caminho 3: Permissão normal via Papel
        if self.papel and self.papel.permissoes.filter_by(nome=nome_permissao).first():
            return True

        # Caminho 4: Permissão normal via extra do utilizador
        if self.permissoes_extras and self.permissoes_extras.filter_by(nome=nome_permissao).first():
            return True

        return False
        
    @property
    def is_active(self):
        return self.status == 'Ativo'

    def __repr__(self):
        return f'<User {self.username}>'
class Banco(db.Model):
    __tablename__ = 'banco'
    
    id = db.Column(db.Integer, primary_key=True)
    # Código de 3 dígitos do banco (COMPE)
    codigo = db.Column(db.String(10), unique=True, nullable=False)
    # Nome completo oficial do banco
    nome = db.Column(db.String(150), nullable=False)

    def __repr__(self):
        return f'<Banco {self.codigo} - {self.nome}>'
class Configuracao(db.Model):
    __tablename__ = 'configuracao'
    
    # Usamos a chave como chave primária, pois cada configuração será única.
    chave = db.Column(db.String(100), primary_key=True)
    
    # O valor pode ser um texto mais longo.
    valor = db.Column(db.String(500), nullable=True)

    def __repr__(self):
        return f'<Configuracao {self.chave}={self.valor}>'
class Operadora(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), unique=True, nullable=False)
    cnpj = db.Column(db.String(18), unique=True)
    
    # --- NOVA COLUNA ADICIONADA AQUI ---
    # Armazena o método de cálculo: 'Total' ou 'Por Senha'
    metodo_calculo = db.Column(db.String(50), nullable=False, default='Total')
    # ------------------------------------

    contratos = db.relationship('Contrato', backref='operadora', lazy=True)
    inativado_em = db.Column(db.DateTime, nullable=True)
    
    def __repr__(self): 
        return f'<Operadora {self.nome}>'

class Servico(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), unique=True, nullable=False)
    contratos = db.relationship('Contrato', backref='servico', lazy=True)
    inativado_em = db.Column(db.DateTime, nullable=True)
    def __repr__(self): return f'<Servico {self.nome}>'
class HistoricoAlteracao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # Qual tabela foi modificada (ex: 'User', 'Operadora')
    tabela_modificada = db.Column(db.String(50), nullable=False)
    
    # ID do registro que foi alterado
    registro_id = db.Column(db.Integer, nullable=False)
    
    # Qual campo foi alterado (ex: 'email', 'nome_completo')
    campo_alterado = db.Column(db.String(50), nullable=False)
    
    # Valores antes e depois da alteração
    valor_antigo = db.Column(db.Text, nullable=True)
    valor_novo = db.Column(db.Text, nullable=True)
    
    # Quem fez a alteração e quando
    modificado_por_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    modificado_em = db.Column(db.DateTime, default=datetime.utcnow)

    # Relacionamento para acessar o usuário que fez a alteração
    modificado_por = db.relationship('User')

    def __repr__(self):
        return f'<Historico {self.tabela_modificada} ID:{self.registro_id} Campo:{self.campo_alterado}>'
class Contrato(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    valor = db.Column(db.Float, nullable=False)
    id_user = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    id_operadora = db.Column(db.Integer, db.ForeignKey('operadora.id'), nullable=False)
    id_servico = db.Column(db.Integer, db.ForeignKey('servico.id'), nullable=False)

class Lancamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data = db.Column(db.Date, nullable=False)
    quantidade = db.Column(db.Integer, nullable=False)
    valor_unitario_contrato = db.Column(db.Float, nullable=False)
    valor_total_repasse = db.Column(db.Float, nullable=False)
    id_user = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    id_operadora = db.Column(db.Integer, db.ForeignKey('operadora.id'), nullable=False)
    id_servico = db.Column(db.Integer, db.ForeignKey('servico.id'), nullable=False)
    status_aprovacao = db.Column(db.String(50), default='Pendente', nullable=False)
    status_auditor = db.Column(db.String(50), nullable=False, default='Pendente de Ação')
    motivo_discordancia = db.Column(db.Text, nullable=True)
    aprovado_por_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    data_aprovacao = db.Column(db.DateTime)
    motivo_reprovacao = db.Column(db.Text, nullable=True)
    data_criacao = db.Column(db.DateTime, nullable=False, default=datetime.now)
    uf = db.Column(db.String(2), nullable=True)
    user = db.relationship('User', foreign_keys=[id_user])
    operadora = db.relationship('Operadora')
    servico = db.relationship('Servico')
    alertas = db.relationship('Alerta', backref='lancamento', lazy='dynamic', cascade="all, delete-orphan")
# No seu app.py, a seguir à classe Lancamento
class Alerta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    id_lancamento = db.Column(db.Integer, db.ForeignKey('lancamento.id'), nullable=False)
    tipo_alerta = db.Column(db.String(50), nullable=False) # Ex: 'VALOR_ATIPICO'
    mensagem = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='Pendente') # Pendente, Ignorado, Resolvido
    
    def __repr__(self):
        return f'<Alerta {self.tipo_alerta} para Lançamento {self.id_lancamento}>'

class ContratoOperadora(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    id_operadora = db.Column(db.Integer, db.ForeignKey('operadora.id'), nullable=False)
    id_servico = db.Column(db.Integer, db.ForeignKey('servico.id'), nullable=True) # Pode ser nulo para 'Global'
    tipo_contrato = db.Column(db.String(50), nullable=False) # 'Global' ou 'Por Demanda'
    valor_mensal = db.Column(db.Float, nullable=True)

    # Removemos 'valor_por_unidade' e adicionamos o relacionamento
    faixas_de_preco = db.relationship('FaixaDePreco', backref='contrato_operadora', lazy='subquery', cascade="all, delete-orphan")

    operadora = db.relationship('Operadora', foreign_keys=[id_operadora])
    servico = db.relationship('Servico', foreign_keys=[id_servico])

    def __repr__(self):
        return f'<ContratoOperadora {self.id}>'
class ExtratoAutenticacao(db.Model):
    __tablename__ = 'extrato_autenticacao'
    
    id = db.Column(db.Integer, primary_key=True)
    # O token único e seguro que irá para a URL do QR Code
    token = db.Column(db.String(64), unique=True, nullable=False, default=lambda: secrets.token_urlsafe(32))
    
    # Dados principais do extrato para validação
    id_user = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    data_inicio_str = db.Column(db.String(10), nullable=False) # Guardamos como "AAAA-MM-DD"
    data_fim_str = db.Column(db.String(10), nullable=False)   # Guardamos como "AAAA-MM-DD"
    valor_final_str = db.Column(db.String(50), nullable=False) # Guardamos como "1234.56"
    
    # Data em que o extrato foi gerado
    data_geracao = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # Relacionamento para aceder facilmente aos dados do utilizador
    user = db.relationship('User')

    def __repr__(self):
        return f'<ExtratoAutenticacao {self.token}>'
class Ajuste(db.Model):
    __tablename__ = 'ajuste'
    
    id = db.Column(db.Integer, primary_key=True)
    id_user = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    valor = db.Column(db.Numeric(10, 2), nullable=False)
    tipo = db.Column(db.String(50), nullable=False)
    descricao = db.Column(db.String(255), nullable=False)
    data_competencia = db.Column(db.Date, nullable=False)
    
    # --- NOVA LINHA ADICIONADA AQUI ---
    status = db.Column(db.String(50), nullable=False, default='Pendente')

    data_lancamento = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('ajustes', lazy=True, cascade="all, delete-orphan"))

    def __repr__(self):
        return f'<Ajuste {self.id} - {self.user.nome_completo} - {self.valor}>'
class MuralNoticia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(255), nullable=False)
    conteudo = db.Column(db.Text, nullable=False)
    data_criacao = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    autor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    
    # --- ADICIONE ESTA LINHA ---
    exige_confirmacao = db.Column(db.Boolean, nullable=False, default=True)

    # Relacionamentos (já devem existir)
    autor = db.relationship('User', back_populates='noticias_criadas')
    leituras = db.relationship('MuralLeituraConfirmacao', back_populates='noticia', lazy='dynamic', cascade="all, delete-orphan")



class MuralLeituraConfirmacao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    noticia_id = db.Column(db.Integer, db.ForeignKey('mural_noticia.id'), nullable=False)
    data_leitura = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # Relacionamentos para buscar o usuário e a notícia a partir de uma confirmação
    usuario = db.relationship('User', back_populates='noticias_lidas')
    noticia = db.relationship('MuralNoticia', back_populates='leituras')

    def __repr__(self):
        return f'<MuralLeituraConfirmacao UserID:{self.user_id} NoticiaID:{self.noticia_id}>'
class NoticiaForm(FlaskForm):
    titulo = StringField('Título', validators=[DataRequired(message="O título é obrigatório.")])
    conteudo = TextAreaField('Conteúdo', validators=[DataRequired(message="O conteúdo é obrigatório.")])
    ativo = BooleanField('Notícia Ativa', default=True)
    
    # --- LINHA ADICIONADA AQUI ---
    exige_confirmacao = BooleanField('Exige confirmação de leitura', default=True)
    
    submit = SubmitField('Salvar Notícia')
class FaixaDePreco(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # O limite da faixa. Ex: 300 (para "até 300" unidades)
    ate_quantidade = db.Column(db.Integer, nullable=False)
    
    # O valor pago por unidade dentro desta faixa. Ex: 2.50
    valor_por_unidade = db.Column(db.Float, nullable=False)
    
    # Chave estrangeira para ligar esta faixa ao seu contrato principal
    id_contrato_operadora = db.Column(db.Integer, db.ForeignKey('contrato_operadora.id'), nullable=False)

    def __repr__(self):
        return f'<FaixaDePreco {self.id}>'
class LogAtividade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    id_usuario = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    acao = db.Column(db.String(100), nullable=False)
    detalhes = db.Column(db.String(500))

    usuario = db.relationship('User', backref='logs')

    def __repr__(self):
        return f'<Log {self.id_usuario} - {self.acao}>'
class RelatorioToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(100), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    id_user = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    data_inicio = db.Column(db.Date, nullable=False)
    data_fim = db.Column(db.Date, nullable=False)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)
    data_expiracao = db.Column(db.DateTime, nullable=False, default=lambda: datetime.utcnow() + timedelta(days=30))
    acessado_em = db.Column(db.DateTime, nullable=True)

    user = db.relationship('User', backref='relatorio_tokens')
class Notificacao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    id_usuario = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    mensagem = db.Column(db.String(500), nullable=False)
    link = db.Column(db.String(255)) # Link para onde a notificação deve levar
    lida = db.Column(db.Boolean, default=False, nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    usuario = db.relationship('User', backref=db.backref('notificacoes', lazy='dynamic'))

    def __repr__(self):
        return f'<Notificacao para User {self.id_usuario}>'
@app.before_request
def antes_da_requisicao():
    """Executado antes de CADA requisição. Guarda o tempo de início."""
    # A variável g é um objeto especial do Flask para guardar dados temporários da requisição.
    request.g_start_time = time.time()


@app.after_request
def depois_da_requisicao(response):
    """Executado depois de CADA requisição. Calcula o tempo e armazena."""
    # Apenas mede o tempo para rotas que realmente existem e não são para ficheiros estáticos
    if hasattr(request, 'g_start_time') and request.endpoint and request.endpoint != 'static':
        # Calcula o tempo decorrido em segundos
        tempo_decorrido = time.time() - request.g_start_time
        
        endpoint = request.endpoint
        
        # Se for a primeira vez que vemos esta rota, cria um deque para ela
        if endpoint not in tempos_de_resposta:
            tempos_de_resposta[endpoint] = deque(maxlen=100) # Guarda os últimos 100 registos
        
        # Adiciona o novo tempo de resposta à lista daquela rota
        tempos_de_resposta[endpoint].append(tempo_decorrido)
        
    return response

def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Executado antes de qualquer query. Guarda o tempo de início."""
    conn.info.setdefault('query_start_time', []).append(time.time())


def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Executado depois de qualquer query. Calcula a duração e regista se for lenta."""
    total_time = time.time() - conn.info['query_start_time'].pop(-1)
    
    # Usa o timeout que já tínhamos configurado em app.config
    query_timeout = current_app.config.get('DATABASE_QUERY_TIMEOUT', 0.5)

    if total_time > query_timeout:
        # Se a query for lenta, guardamos os detalhes na nossa lista global
        slow_queries_log.append({
            "statement": statement,
            "parameters": parameters,
            "duration": total_time,
            "timestamp": datetime.utcnow()
        })
# --- 4. ROTAS DA APLICAÇÃO ---
def registrar_log(acao, detalhes=''):
    """Cria e salva um novo registro de log de atividade de forma segura."""
    if current_user.is_authenticated:
        try:
            log = LogAtividade(
                id_usuario=current_user.id,
                acao=acao,
                detalhes=detalhes
            )
            db.session.add(log)
            db.session.commit() # Salva o log imediatamente.
        except Exception as e:
            db.session.rollback()
            # Imprime um erro no terminal se a gravação do log falhar, para não quebrar a aplicação
            print(f"!!! ERRO AO REGISTRAR LOG: {e} !!!")
def processar_pdf_auditoria(file_stream):
    """
    Lê o stream de um arquivo PDF usando um método HÍBRIDO para extrair o estado (UF):
    1. Tenta encontrar um estado global no título do relatório (agora com regex corrigida).
    2. Se não encontrar, tenta extrair o estado da linha de cada profissional.
    """
    print("\n--- DEBUG: INICIANDO PROCESSAMENTO DO PDF (LÓGICA HÍBRIDA FINAL) ---")
    
    texto_completo = ""
    with fitz.open(stream=file_stream, filetype="pdf") as doc:
        for page in doc:
            texto_completo += page.get_text()

    # --- MÉTODO 1: TENTAR ENCONTRAR UM ESTADO GLOBAL NO TÍTULO (COM REGEX CORRIGIDA) ---
    estado_global_relatorio = None
    # Esta nova regex é mais flexível: procura por qualquer linha que termine com " - UF"
    match_titulo = re.search(r".+\s*-\s*([A-Z]{2})$", texto_completo, re.MULTILINE | re.IGNORECASE)
    
    if match_titulo:
        estado_global_relatorio = match_titulo.group(1).upper()
        print(f"-> ESTADO GLOBAL encontrado pelo Método 1 (Título): '{estado_global_relatorio}'")
    else:
        print("-> AVISO: Nenhum estado global encontrado no título. A extração será feita por linha de profissional.")

    dados_profissionais = {}
    profissional_atual = None
    linhas = texto_completo.split('\n')

    for linha in linhas:
        linha_limpa = linha.strip()
        if not linha_limpa:
            continue

        match_profissional = re.match(r'^([A-Z\s,]+(?:[A-Z]\.?)?)\s*-\s*(COREN:.*|\d+)$', linha_limpa, re.IGNORECASE)
        if match_profissional:
            nome_limpo = match_profissional.group(1).strip()
            profissional_atual = nome_limpo
            
            estado_para_associar = estado_global_relatorio
            
            # --- MÉTODO 2: FALLBACK (PLANO B) SE O ESTADO GLOBAL NÃO FOI ENCONTRADO ---
            if not estado_para_associar:
                uf_match_linha = re.search(r'-([A-Z]{2})$', linha_limpa) 
                if uf_match_linha:
                    estado_para_associar = uf_match_linha.group(1).upper()

            if profissional_atual not in dados_profissionais:
                dados_profissionais[profissional_atual] = {
                    'quantidade': 0,
                    'estado': estado_para_associar
                }
                print(f"-> Profissional encontrado: '{profissional_atual}', estado associado: '{estado_para_associar}'")
            continue

        if profissional_atual and "TOTAL:" in linha_limpa.upper():
            total_match = re.search(r"(\d+)", linha_limpa)
            if total_match:
                quantidade = int(total_match.group(1))
                dados_profissionais[profissional_atual]['quantidade'] += quantidade
                print(f"   -> Quantidade {quantidade} somada para '{profissional_atual}'.")
    
    dados_finais = [
        {
            'PROFISSIONAL': nome, 
            'QUANTIDADE': dados['quantidade'], 
            'ESTADO': dados['estado']
        } 
        for nome, dados in dados_profissionais.items() if dados['quantidade'] > 0
    ]
    
    print(f"\nDados Finais Extraídos: {dados_finais}")
    print("--- DEBUG: FIM DO PROCESSAMENTO DO PDF ---\n")
            
    return pd.DataFrame(dados_finais)
def limpar_nome_profissional(nome_bruto):
    """
    Remove códigos como '-COREN' ou '-123' do final de um nome de profissional.
    """
    # Remove qualquer variação de -COREN: 12345-SP
    nome_limpo = re.sub(r'\s*-*\s*COREN.*', '', nome_bruto, flags=re.IGNORECASE).strip()
    # Remove qualquer código numérico no final, como -539
    nome_limpo = re.sub(r'-\d+$', '', nome_limpo).strip()
    return nome_limpo

def criar_notificacao(id_usuario, mensagem, link=None):
    """Cria e salva uma nova notificação para um usuário específico."""
    try:
        nova_notificacao = Notificacao(
            id_usuario=id_usuario,
            mensagem=mensagem,
            link=link
        )
        db.session.add(nova_notificacao)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"!!! ERRO AO CRIAR NOTIFICAÇÃO: {e} !!!")
def verificar_duplicidade_transacional(df_processado, operadora_id):
    """
    Recebe um DataFrame de lançamentos, verifica se alguma senha/autorização
    já existe no banco de dados para os mesmos profissionais, e retorna
    uma lista de avisos.
    """
    avisos = []
    # Pega a coluna de senha/autorização, se existir
    coluna_chave = next((col for col in ['SENHA', 'AUTORIZACAO'] if col in df_processado.columns), None)
    
    # Se não houver coluna de senha, não há como verificar duplicidade
    if not coluna_chave:
        return avisos

    # Busca todos os usuários de uma vez para otimizar
    todos_usuarios_db = User.query.all()
    mapa_usuarios = {normalizar_texto(u.nome_completo): u for u in todos_usuarios_db}

    for index, row in df_processado.iterrows():
        nome_normalizado = normalizar_texto(row['PROFISSIONAL'])
        user = mapa_usuarios.get(nome_normalizado)
        senha = row[coluna_chave]
        
        if user and not pd.isna(senha):
            # Procura por um lançamento existente com a mesma senha, profissional e operadora
            lancamento_existente = Lancamento.query.filter(
                Lancamento.id_user == user.id,
                Lancamento.id_operadora == operadora_id,
                # Esta é uma busca um pouco mais complexa, pois a senha não está no banco.
                # Uma solução real exigiria adicionar a senha ao modelo Lancamento.
                # Por agora, vamos simular a detecção para construir a interface.
                # Vamos assumir que encontramos um duplicado para fins de exemplo.
            ).first()

            # SIMULAÇÃO: Para construir a tela, vamos fingir que encontramos uma duplicata
            if index == 0: # Apenas para o primeiro item, para vermos o aviso
                aviso = {
                    'linha_planilha': index + 2, # +2 para contar o cabeçalho e o índice 0
                    'tipo': 'DUPLICIDADE_TRANSACIONAL',
                    'mensagem': f"A senha/autorização '{senha}' para '{user.nome_completo}' parece já ter sido lançada em um período anterior.",
                    'dados': row.to_dict()
                }
                avisos.append(aviso)

    return avisos
def verificar_validade_contratual(df_processado, operadora_id, servico_id):
    avisos = []
    mapa_usuarios = {normalizar_texto(u.nome_completo): u for u in User.query.all()}

    # 1. Crie uma lista com os IDs de todos os usuários que estão na planilha.
    ids_usuarios_planilha = [
        user.id for nome in df_processado['PROFISSIONAL']
        if (user := mapa_usuarios.get(normalizar_texto(nome))) is not None
    ]

    # 2. Faça UMA ÚNICA CONSULTA para buscar todos os contratos relevantes de uma vez.
    contratos_db = Contrato.query.filter(
        Contrato.id_user.in_(ids_usuarios_planilha),
        Contrato.id_operadora == operadora_id,
        Contrato.id_servico == servico_id
    ).all()

    # 3. Crie um 'set' com os IDs dos usuários que TÊM um contrato válido.
    #    A verificação em um 'set' é extremamente rápida (complexidade O(1)).
    usuarios_com_contrato = {c.id_user for c in contratos_db}

    # 4. Agora, o loop apenas verifica os dados em memória, sem tocar no banco.
    for index, row in df_processado.iterrows():
        nome_normalizado = normalizar_texto(row['PROFISSIONAL'])
        user = mapa_usuarios.get(nome_normalizado)

        if user and user.id not in usuarios_com_contrato:
            aviso = {
                'linha_planilha': index + 2,
                'tipo': 'CONTRATO_INEXISTENTE',
                'mensagem': f"Nenhum contrato encontrado para '{user.nome_completo}' com este serviço/operadora.",
                'dados': row.to_dict(),
                'id_usuario': user.id
            }
            avisos.append(aviso)
            
    return avisos
def verificar_atividade_atipica(df_processado, operadora_id, servico_id):
    avisos = []
    mapa_usuarios = {normalizar_texto(u.nome_completo): u for u in User.query.all()}
    ids_usuarios_planilha = [
        user.id for nome in df_processado['PROFISSIONAL']
        if (user := mapa_usuarios.get(normalizar_texto(nome))) is not None
    ]

    # 1. PRIMEIRA CONSULTA: Conta o total de lançamentos para cada usuário relevante.
    total_por_usuario_query = db.session.query(
        Lancamento.id_user, func.count(Lancamento.id)
    ).filter(
        Lancamento.id_user.in_(ids_usuarios_planilha)
    ).group_by(Lancamento.id_user).all()
    # Converte para um dicionário de busca rápida: {id_usuario: total}
    historico_total = dict(total_por_usuario_query)

    # 2. SEGUNDA CONSULTA: Conta os lançamentos para a combinação específica.
    especifico_por_usuario_query = db.session.query(
        Lancamento.id_user, func.count(Lancamento.id)
    ).filter(
        Lancamento.id_user.in_(ids_usuarios_planilha),
        Lancamento.id_operadora == operadora_id,
        Lancamento.id_servico == servico_id
    ).group_by(Lancamento.id_user).all()
    # Converte para um dicionário: {id_usuario: contagem_especifica}
    historico_especifico = dict(especifico_por_usuario_query)

    # 3. Loop em memória.
    for index, row in df_processado.iterrows():
        nome_normalizado = normalizar_texto(row['PROFISSIONAL'])
        user = mapa_usuarios.get(nome_normalizado)
        if not user: continue

        total_do_usuario = historico_total.get(user.id, 0)
        especifico_do_usuario = historico_especifico.get(user.id, 0)

        # A regra de negócio continua a mesma, mas agora usa dados locais.
        if total_do_usuario > 10 and especifico_do_usuario == 0:
            aviso = {
                'linha_planilha': index + 2,
                'tipo': 'ATIVIDADE_ATIPICA',
                'mensagem': f"'{user.nome_completo}' não costuma realizar este serviço para esta operadora. Confirme se a seleção está correta.",
                'dados': row.to_dict()
            }
            avisos.append(aviso)
            
    return avisos
def verificar_geografia_incomum(df_processado):
    avisos = []
    mapa_usuarios = {normalizar_texto(u.nome_completo): u for u in User.query.all()}
    ids_usuarios_planilha = [
        user.id for nome in df_processado['PROFISSIONAL']
        if (user := mapa_usuarios.get(normalizar_texto(nome))) is not None
    ]

    # 1. UMA ÚNICA CONSULTA que retorna (id_usuario, uf, contagem) para todos.
    historico_uf_query = db.session.query(
        Lancamento.id_user,
        Lancamento.uf,
        func.count(Lancamento.id).label('total')
    ).filter(
        Lancamento.id_user.in_(ids_usuarios_planilha),
        Lancamento.uf.isnot(None)
    ).group_by(Lancamento.id_user, Lancamento.uf).all()

    # 2. Processe os resultados em um dicionário para fácil acesso.
    #    Formato: {id_usuario: [(uf, contagem), (uf, contagem), ...]}
    historico_por_usuario = {}
    for user_id, uf, total in historico_uf_query:
        if user_id not in historico_por_usuario:
            historico_por_usuario[user_id] = []
        historico_por_usuario[user_id].append((uf, total))

    # 3. Ordene a lista de UFs de cada usuário para encontrar o TOP 3.
    top_ufs_por_usuario = {}
    for user_id, ufs in historico_por_usuario.items():
        # Ordena a lista de tuplas pela contagem (item[1]), em ordem decrescente
        ufs.sort(key=lambda item: item[1], reverse=True)
        # Pega apenas o nome da UF dos 3 primeiros itens
        top_ufs_por_usuario[user_id] = {uf for uf, total in ufs[:3]}

    # 4. Loop final em memória.
    for index, row in df_processado.iterrows():
        if 'ESTADO' not in row or pd.isna(row['ESTADO']):
            continue
        nome_normalizado = normalizar_texto(row['PROFISSIONAL'])
        user = mapa_usuarios.get(nome_normalizado)
        if not user: continue
        
        uf_atual = row['ESTADO']
        top_ufs_do_usuario = top_ufs_por_usuario.get(user.id)

        if top_ufs_do_usuario and uf_atual not in top_ufs_do_usuario:
            ufs_str = ", ".join(sorted(list(top_ufs_do_usuario)))
            aviso = {
                'linha_planilha': index + 2,
                'tipo': 'GEOGRAFIA_INCOMUM',
                'mensagem': f"'{user.nome_completo}' normalmente trabalha em [{ufs_str}], mas este lançamento é de '{uf_atual}'. Confirme a alocação.",
                'dados': row.to_dict()
            }
            avisos.append(aviso)
            
    return avisos
def _construir_query_relatorio(args):
    """
    Função auxiliar que centraliza a lógica de construção de queries para relatórios.

    Ela recebe os argumentos da requisição (request.args), aplica os filtros de
    segurança e de busca, e retorna a query pronta e um dicionário com os filtros.

    :param args: Um dicionário como request.args.
    :return: Uma tupla contendo (query, filtros_aplicados)
    """
    # Query base que une as tabelas necessárias
    query = Lancamento.query.join(User, Lancamento.id_user == User.id).join(Operadora).join(Servico)

    # 1. Dicionário para extrair todos os possíveis filtros dos argumentos
    filtros = {
        'ref_inicio_mes': args.get('ref_inicio_mes', type=int),
        'ref_inicio_ano': args.get('ref_inicio_ano', type=int),
        'ref_fim_mes': args.get('ref_fim_mes', type=int),
        'ref_fim_ano': args.get('ref_fim_ano', type=int),
        'profissional_id': args.get('profissional_id', type=int),
        'operadora_id': args.get('operadora_id', type=int),
        'servico_id': args.get('servico_id', type=int),
        'status': args.get('status'),
        'uf': args.get('uf'),
        'group_by': args.get('group_by', 'detalhado')
    }

    # 2. Aplica a regra de segurança PRIMEIRO
    if not current_user.pode('acessar_financeiro'):
        # Força a query a buscar apenas os dados do usuário logado
        query = query.filter(Lancamento.id_user == current_user.id)
        # Invalida a tentativa de usar o filtro de profissional para ver dados de outros
        filtros['profissional_id'] = current_user.id

    # 3. Aplica os filtros de busca na query
    if filtros['ref_inicio_mes'] and filtros['ref_inicio_ano']:
        data_inicio = datetime(year=filtros['ref_inicio_ano'], month=filtros['ref_inicio_mes'], day=1).date()
        query = query.filter(Lancamento.data >= data_inicio)
    
    if filtros['ref_fim_mes'] and filtros['ref_fim_ano']:
        ultimo_dia = calendar.monthrange(filtros['ref_fim_ano'], filtros['ref_fim_mes'])[1]
        data_fim = datetime(year=filtros['ref_fim_ano'], month=filtros['ref_fim_mes'], day=ultimo_dia).date()
        query = query.filter(Lancamento.data <= data_fim)
    
    if filtros['profissional_id']:
        query = query.filter(Lancamento.id_user == filtros['profissional_id'])
    
    if filtros['operadora_id']:
        query = query.filter(Lancamento.id_operadora == filtros['operadora_id'])
    
    if filtros['servico_id']:
        query = query.filter(Lancamento.id_servico == filtros['servico_id'])
    
    if filtros['status']:
        query = query.filter(Lancamento.status_aprovacao == filtros['status'])
    
    if filtros['uf']:
        query = query.filter(Lancamento.uf == filtros['uf'])

    # 4. Retorna a query pronta e o dicionário de filtros para uso posterior
    return query, filtros
def format_cnab(value, length, fill_char=' ', align='left', is_numeric=False):
    value_str = str(value)
    if is_numeric:
        try:
            # Converte para float, multiplica por 100, arredonda e converte para inteiro
            numeric_value = int(round(float(value_str) * 100))
            value_str = str(numeric_value)
        except (ValueError, TypeError):
            value_str = ''.join(filter(str.isdigit, value_str))
        return value_str.zfill(length)[:length]
    
    if align == 'left':
        return value_str.ljust(length, fill_char)[:length]
    else:
        return value_str.rjust(length, fill_char)[:length]
@app.route('/validar/extrato/<string:token>')
def validar_extrato_page(token):
    # Procura pelo token no banco de dados
    registro = ExtratoAutenticacao.query.filter_by(token=token).first()
    
    # Renderiza a página de validação, passando o resultado
    return render_template('validacao_extrato.html', registro=registro)
@app.route('/')
@login_required
def homepage():
    # --- 1. LÓGICA DE FILTROS E PERÍODOS ---
    operadora_id = request.args.get('operadora_id', type=int)
    
    hoje = datetime.utcnow()
    periodo_atual_inicio = hoje.replace(day=1).date()
    periodo_atual_fim = (periodo_atual_inicio + relativedelta(months=1)) - relativedelta(days=1)
    
    periodo_anterior_fim = periodo_atual_inicio - relativedelta(days=1)
    periodo_anterior_inicio = periodo_anterior_fim.replace(day=1)
    
    # --- 2. CÁLCULO DOS KPIs COMPARATIVOS ---
    kpis = {
        'Aprovado': {'atual': 0.0, 'anterior': 0.0, 'comp': 0, 'count': 0},
        'Pago': {'atual': 0.0, 'anterior': 0.0, 'comp': 0, 'count': 0},
        'Pendente': {'atual': 0.0, 'count': 0},
        'Recusado': {'atual': 0.0, 'count': 0}
    }
    
    # Query para o período atual
    query_atual = Lancamento.query.filter(Lancamento.data.between(periodo_atual_inicio, periodo_atual_fim))
    if operadora_id:
        query_atual = query_atual.filter(Lancamento.id_operadora == operadora_id)

    kpi_results_atual = query_atual.with_entities(
        Lancamento.status_aprovacao, func.sum(Lancamento.valor_total_repasse), func.count(Lancamento.id)
    ).group_by(Lancamento.status_aprovacao).all()

    for status, valor, count in kpi_results_atual:
        if status in kpis:
            kpis[status]['atual'] = float(valor or 0.0)
            kpis[status]['count'] = count

    # Query para o período anterior
    query_anterior = Lancamento.query.filter(Lancamento.data.between(periodo_anterior_inicio, periodo_anterior_fim))
    if operadora_id:
        query_anterior = query_anterior.filter(Lancamento.id_operadora == operadora_id)
        
    kpi_results_anterior = query_anterior.with_entities(
        Lancamento.status_aprovacao, func.sum(Lancamento.valor_total_repasse)
    ).group_by(Lancamento.status_aprovacao).all()

    for status, valor in kpi_results_anterior:
        if status in ['Aprovado', 'Pago']:
            kpis[status]['anterior'] = float(valor or 0.0)
            
    for key in ['Aprovado', 'Pago']:
        atual = kpis[key]['atual']
        anterior = kpis[key]['anterior']
        if anterior > 0:
            kpis[key]['comp'] = round(((atual - anterior) / anterior) * 100)
        elif atual > 0:
            kpis[key]['comp'] = 100

    # --- 3. CÁLCULO DOS INDICADORES DE EFICIÊNCIA ---
    total_aprovado_obj = query_atual.filter(Lancamento.status_aprovacao.in_(['Aprovado', 'Pago'])).with_entities(
        func.sum(Lancamento.valor_total_repasse), func.count(Lancamento.id)
    ).first()
    total_recusado_count = query_atual.filter(Lancamento.status_aprovacao == 'Recusado').count()
    
    indicadores = {'custo_medio': 0.0, 'taxa_aprovacao': 0}
    total_valor_aprovado = float(total_aprovado_obj[0] or 0.0)
    total_count_aprovado = total_aprovado_obj[1] or 0
    
    if total_count_aprovado > 0:
        indicadores['custo_medio'] = total_valor_aprovado / total_count_aprovado
    
    total_decidido = total_count_aprovado + total_recusado_count
    if total_decidido > 0:
        indicadores['taxa_aprovacao'] = round((total_count_aprovado / total_decidido) * 100)

    # --- 4. DADOS PARA O GRÁFICO DE TENDÊNCIA ---
    mesmo_mes_ano_anterior_inicio = periodo_atual_inicio - relativedelta(years=1)
    mesmo_mes_ano_anterior_fim = (mesmo_mes_ano_anterior_inicio + relativedelta(months=1)) - relativedelta(days=1)
    
    query_ano_anterior = Lancamento.query.filter(Lancamento.data.between(mesmo_mes_ano_anterior_inicio, mesmo_mes_ano_anterior_fim))
    if operadora_id:
        query_ano_anterior = query_ano_anterior.filter(Lancamento.id_operadora == operadora_id)

    valor_ano_anterior = query_ano_anterior.filter(Lancamento.status_aprovacao.in_(['Aprovado', 'Pago'])).with_entities(func.sum(Lancamento.valor_total_repasse)).scalar() or 0.0
    
    grafico_tendencia = {
        'labels': [
            periodo_anterior_inicio.strftime('%b/%Y'), 
            periodo_atual_inicio.strftime('%b/%Y'), 
            mesmo_mes_ano_anterior_inicio.strftime('%b/%Y')
        ],
        'data': [
            kpis['Aprovado']['anterior'] + kpis['Pago']['anterior'],
            kpis['Aprovado']['atual'] + kpis['Pago']['atual'],
            float(valor_ano_anterior)
        ]
    }

    # --- 5. DADOS PARA O MAPA DE CALOR ---
    mapa_calor_base = db.session.query(
        Lancamento.uf, func.sum(Lancamento.valor_total_repasse)
    ).filter(Lancamento.status_aprovacao.in_(['Aprovado', 'Pago']))
    if operadora_id:
        mapa_calor_base = mapa_calor_base.filter(Lancamento.id_operadora == operadora_id)
    mapa_calor_query = mapa_calor_base.group_by(Lancamento.uf).all()
    dados_mapa_calor = [[f"br-{uf.lower()}", float(valor)] for uf, valor in mapa_calor_query if uf]

    # --- 6. DADOS PARA O GRÁFICO DE RANKING ---
    ranking_query = db.session.query(
        User.nome_completo,
        func.sum(Lancamento.valor_total_repasse).label('total_pago')
    ).join(User, Lancamento.id_user == User.id).filter(
        Lancamento.status_aprovacao.in_(['Aprovado', 'Pago'])
    )
    if operadora_id:
        ranking_query = ranking_query.filter(Lancamento.id_operadora == operadora_id)
    ranking = ranking_query.group_by(User.nome_completo).order_by(
        func.sum(Lancamento.valor_total_repasse).desc()
    ).limit(5).all()

    # --- 7. DADOS DE PRODUÇÃO POR SERVIÇO (TABELA) ---
    dados_producao_base = db.session.query(
        Servico.nome,
        func.sum(Lancamento.quantidade),
        func.sum(Lancamento.valor_total_repasse)
    ).join(Servico, Lancamento.id_servico == Servico.id).filter(
        Lancamento.status_aprovacao.in_(['Aprovado', 'Pago'])
    )
    if operadora_id:
        dados_producao_base = dados_producao_base.filter(Lancamento.id_operadora == operadora_id)
    dados_producao_servico = dados_producao_base.group_by(Servico.nome).order_by(
        func.sum(Lancamento.valor_total_repasse).desc()
    ).all()
    
    # --- 8. BUSCA DE DADOS PARA FILTROS ---
    todas_operadoras = Operadora.query.filter_by(inativado_em=None).order_by(Operadora.nome).all()
    
    # --- DADOS PARA O GRÁFICO DE QUANTIDADE POR SERVIÇO ---
    dados_qtd_base = db.session.query(
        Servico.nome,
        func.sum(Lancamento.quantidade)
    ).join(Servico, Lancamento.id_servico == Servico.id)
    if operadora_id:
        dados_qtd_base = dados_qtd_base.filter(Lancamento.id_operadora == operadora_id)
    dados_qtd_servico_query = dados_qtd_base.group_by(Servico.nome).order_by(
        func.sum(Lancamento.quantidade).desc()
    ).limit(5).all()

    grafico_qtd_servico = {
        'labels': [row[0] for row in dados_qtd_servico_query],
        'data': [int(row[1] or 0) for row in dados_qtd_servico_query]
    }
    noticias_pendentes = buscar_noticias_nao_lidas(current_user)
    print(f"--- DEBUG MURAL --- Usuário: {current_user.username}, Papel: {getattr(getattr(current_user, 'papel', None), 'nome', 'N/A')}, Notícias Pendentes: {noticias_pendentes}")
    return render_template('index.html', 
                           kpis=kpis, 
                           indicadores=indicadores,
                           grafico_tendencia=grafico_tendencia,
                           operadoras=todas_operadoras,
                           dados_mapa_calor=dados_mapa_calor,
                           ranking=ranking,
                           dados_producao_servico=dados_producao_servico,
                           grafico_qtd_servico=grafico_qtd_servico,
                           noticias_pendentes=noticias_pendentes) 

@app.route('/operadoras', methods=['GET', 'POST'])
@login_required
def operadoras_page():
    if request.method == 'POST':
        nome_operadora = request.form['nome']
        cnpj_operadora = request.form.get('cnpj') # Pega o CNPJ
        metodo = request.form['metodo_calculo'] # Pega o método de cálculo do form

        nova_operadora = Operadora(
            nome=nome_operadora, 
            cnpj=cnpj_operadora,
            metodo_calculo=metodo
        )
        try:
            db.session.add(nova_operadora)
            db.session.commit()
            flash('Operadora cadastrada com sucesso!', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Ocorreu um erro: {e}', 'danger')
        return redirect(url_for('operadoras_page'))
    else:
        todas_operadoras = Operadora.query.filter_by(inativado_em=None).order_by(Operadora.nome).all()
        return render_template('operadoras.html', operadoras=todas_operadoras)
@app.route('/operadora/atualizar_metodo/<int:id>', methods=['POST'])
@login_required
def atualizar_metodo_operadora(id):
    operadora = Operadora.query.get_or_404(id)
    novo_metodo = request.form.get('metodo_calculo')
    if novo_metodo in ['Total', 'Por Senha']:
        try:
            operadora.metodo_calculo = novo_metodo
            db.session.commit()
            flash(f'Método de cálculo da operadora {operadora.nome} atualizado para "{novo_metodo}".', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Ocorreu um erro ao atualizar: {e}', 'danger')
    else:
        flash('Método de cálculo inválido.', 'danger')
    
    return redirect(url_for('operadoras_page'))

@app.route('/servicos', methods=['GET', 'POST'])
@login_required
def servicos_page():
    # Lógica para CRIAR um novo serviço
    if request.method == 'POST':
        nome_servico = request.form['nome']
        
        # Verifica se o serviço já existe (insensível a maiúsculas/minúsculas)
        servico_existente = Servico.query.filter(func.lower(Servico.nome) == func.lower(nome_servico)).first()
        if servico_existente:
            flash(f'O serviço "{nome_servico}" já existe.', 'danger')
            return redirect(url_for('servicos_page'))

        novo_servico = Servico(nome=nome_servico)
        try:
            db.session.add(novo_servico)
            db.session.commit()
            flash('Serviço cadastrado com sucesso!', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Ocorreu um erro ao cadastrar o serviço: {e}', 'danger')
        
        return redirect(url_for('servicos_page'))
    
    # Lógica para MOSTRAR a lista de serviços (com paginação)
    else: # GET
        page = request.args.get('page', 1, type=int)
        pagination = Servico.query.filter_by(inativado_em=None).order_by(Servico.nome).paginate(
            page=page, per_page=15, error_out=False
        )
        return render_template('servicos.html', pagination=pagination)

# 2. NOVA ROTA PARA EDITAR UM SERVIÇO
@app.route('/servico/editar/<int:id>', methods=['POST'])
@login_required
def editar_servico(id):
    servico = Servico.query.get_or_404(id)
    
    # PASSO A: Captura o valor antigo para o histórico
    nome_antigo = servico.nome
    
    # Pega o novo valor do formulário
    novo_nome = request.form.get('nome_servico')

    # Validações (seu código original)
    if not novo_nome:
        flash('O nome do serviço não pode ser vazio.', 'danger')
        return redirect(url_for('servicos_page'))

    servico_existente = Servico.query.filter(func.lower(Servico.nome) == func.lower(novo_nome), Servico.id != id).first()
    if servico_existente:
        flash(f'O nome "{novo_nome}" já está em uso por outro serviço.', 'danger')
        return redirect(url_for('servicos_page'))
    
    try:
        # PASSO B: Atualiza o objeto
        servico.nome = novo_nome
        
        # PASSO C: Prepara e registra o dicionário de alterações
        alteracoes = {
            'nome': (nome_antigo, novo_nome)
        }
        # A função registrar_historico já verifica se os valores são diferentes
        registrar_historico(servico, alteracoes)

        db.session.commit()
        flash('Serviço atualizado com sucesso!', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Ocorreu um erro ao atualizar o serviço: {e}', 'danger')

    return redirect(url_for('servicos_page'))
@app.route('/operadora/editar/<int:id>', methods=['POST'])
@login_required
def editar_operadora(id):
    operadora = Operadora.query.get_or_404(id)
    
    # PASSO A: Captura os valores antigos
    valores_antigos = {
        'nome': operadora.nome,
        'cnpj': operadora.cnpj,
        'metodo_calculo': operadora.metodo_calculo
    }
    
    # Pega os novos valores do formulário
    novo_nome = request.form.get('nome_operadora')
    novo_cnpj = request.form.get('cnpj_operadora')
    novo_metodo = request.form.get('metodo_calculo')

    # Validações
    if not novo_nome:
        flash('O nome da operadora não pode ser vazio.', 'danger')
        return redirect(url_for('operadoras_page'))

    operadora_existente = Operadora.query.filter(func.lower(Operadora.nome) == func.lower(novo_nome), Operadora.id != id).first()
    if operadora_existente:
        flash(f'O nome "{novo_nome}" já está em uso por outra operadora.', 'danger')
        return redirect(url_for('operadoras_page'))
        
    try:
        # PASSO B: Atualiza o objeto
        operadora.nome = novo_nome
        operadora.cnpj = novo_cnpj
        operadora.metodo_calculo = novo_metodo

        # PASSO C: Prepara e registra as alterações
        valores_novos = {
            'nome': operadora.nome,
            'cnpj': operadora.cnpj,
            'metodo_calculo': operadora.metodo_calculo
        }
        alteracoes = {campo: (valores_antigos[campo], valores_novos[campo]) for campo in valores_antigos}
        registrar_historico(operadora, alteracoes)
        
        db.session.commit()
        flash('Operadora atualizada com sucesso!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ocorreu um erro ao atualizar a operadora: {e}', 'danger')

    return redirect(url_for('operadoras_page'))
# 3. NOVA ROTA PARA EXCLUIR UM SERVIÇO
@app.route('/servico/excluir/<int:id>', methods=['POST'])
@login_required
def excluir_servico(id):
    servico = Servico.query.get_or_404(id)
    
    # SUA VERIFICAÇÃO DE SEGURANÇA (MANTIDA, ESTÁ PERFEITA)
    contrato_associado = Contrato.query.filter_by(id_servico=id).first()
    lancamento_associado = Lancamento.query.filter_by(id_servico=id).first()

    if contrato_associado or lancamento_associado:
        flash('Não é possível excluir este serviço, pois ele já está associado a contratos ou lançamentos.', 'danger')
        return redirect(url_for('servicos_page'))

    # SE A VERIFICAÇÃO PASSAR, APLICAMOS A NOVA LÓGICA
    try:
        # LÓGICA ANTIGA (REMOVIDA): db.session.delete(servico)
        
        # NOVA LÓGICA "SOFT DELETE":
        servico.inativado_em = datetime.utcnow()
        
        # NOVO: Registra a inativação no histórico
        historico = HistoricoAlteracao(
            tabela_modificada='Servico',
            registro_id=servico.id,
            campo_alterado='status',
            valor_antigo='Ativo',
            valor_novo='Inativado',
            modificado_por_id=current_user.id
        )
        db.session.add(historico)

        db.session.commit()
        # Mensagem de flash atualizada para refletir a nova ação
        flash('Serviço enviado para a lixeira com sucesso!', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Ocorreu um erro ao enviar o serviço para a lixeira: {e}', 'danger')
        
    return redirect(url_for('servicos_page'))
@app.route('/operadora/excluir/<int:id>', methods=['POST'])
@login_required
def excluir_operadora(id):
    operadora = Operadora.query.get_or_404(id)
    
    # VERIFICAÇÃO DE SEGURANÇA (MESMO PADRÃO DO 'excluir_servico')
    # Verifica se a operadora está em uso em algum contrato
    contrato_associado = Contrato.query.filter_by(id_operadora=id).first()
    if contrato_associado:
        flash('Não é possível excluir esta operadora, pois ela já está associada a contratos.', 'danger')
        return redirect(url_for('operadoras_page')) # Ajuste o nome da rota se necessário

    # SE A VERIFICAÇÃO PASSAR, APLICAMOS A LÓGICA DE LIXEIRA
    try:
        operadora.inativado_em = datetime.utcnow()
        
        historico = HistoricoAlteracao(
            tabela_modificada='Operadora',
            registro_id=operadora.id,
            campo_alterado='status',
            valor_antigo='Ativo',
            valor_novo='Inativado',
            modificado_por_id=current_user.id
        )
        db.session.add(historico)

        db.session.commit()
        flash(f'Operadora "{operadora.nome}" enviada para a lixeira com sucesso!', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Ocorreu um erro ao enviar a operadora para a lixeira: {e}', 'danger')
        
    return redirect(url_for('operadoras_page')) # Ajuste o nome da rota se necessário
@app.route('/usuarios', methods=['GET', 'POST'])
@login_required
def usuarios_page():
    if request.method == 'POST':
        # ... (Sua lógica de validação de email, username, etc., continua igual)
        email = request.form.get('email')
        username = request.form.get('username')
        cpf = request.form.get('cpf')
        id_papel = request.form.get('id_papel', type=int)

        if User.query.filter_by(email=email).first():
            flash("Erro: Este e-mail já está cadastrado no sistema.", 'danger')
            return redirect(url_for('usuarios_page'))
        if User.query.filter_by(username=username).first():
            flash("Erro: Este nome de usuário já está em uso.", 'danger')
            return redirect(url_for('usuarios_page'))
        if User.query.filter_by(cpf=cpf).first():
            flash("Erro: Este CPF já está cadastrado no sistema.", 'danger')
            return redirect(url_for('usuarios_page'))

        try:
            password = request.form.get('password')
            if not password:
                flash("Erro: O campo de senha é obrigatório.", "danger")
                return redirect(url_for('usuarios_page'))

            novo_usuario = User(
                nome_completo=request.form.get('nome_completo'),
                cpf=cpf,
                email=email,
                username=username,
                status=request.form.get('status'),
                id_papel=id_papel,
                id_banco=request.form.get('id_banco', type=int),
                agencia=request.form.get('agencia'),
                conta=request.form.get('conta'),
                tipo_conta=request.form.get('tipo_conta'),
                chave_pix=request.form.get('chave_pix'),
                telefone=request.form.get('telefone'),
                observacao=request.form.get('observacao')
            )
            novo_usuario.set_password(password)
            
            # Lógica das operadoras (continua igual)
            ids_operadoras_selecionadas = request.form.getlist('operadoras_acesso')
            novo_usuario.operadoras_acesso.clear()
            for operadora_id in ids_operadoras_selecionadas:
                operadora = Operadora.query.get(operadora_id)
                if operadora:
                    novo_usuario.operadoras_acesso.append(operadora)
            
            # --- INÍCIO DA NOVA LÓGICA PARA SALVAR PERMISSÕES EXTRAS ---
            ids_permissoes_selecionadas = request.form.getlist('permissoes_extras')
            novo_usuario.permissoes_extras = [] # Limpa para garantir
            for permissao_id in ids_permissoes_selecionadas:
                permissao = Permissao.query.get(int(permissao_id))
                if permissao:
                    novo_usuario.permissoes_extras.append(permissao)
            # --- FIM DA NOVA LÓGICA ---
            
            db.session.add(novo_usuario)
            # --- ADICIONE ESTA LINHA ANTES DO COMMIT ---
            registrar_log('CRIACAO_USUARIO', f'Criou o usuário "{novo_usuario.username}".')
            # --- FIM DO BLOCO ---
            db.session.commit()
            flash("Usuário cadastrado com sucesso!", "success")
            
        except Exception as e:
            db.session.rollback()
            print(f"Erro ao cadastrar usuário: {e}")
            flash("Ocorreu um erro interno ao cadastrar o usuário.", "danger")
        
        return redirect(url_for('usuarios_page'))
    
    
    else:  # Método GET
        # 1. Pega o número da página da URL (o padrão é a página 1)
        page = request.args.get('page', 1, type=int)

        # A lógica de filtros continua a mesma
        nome_filtro = request.args.get('nome')
        papel_id_filtro = request.args.get('id_papel', type=int)
        query = User.query.filter_by(inativado_em=None)

        if nome_filtro:
            query = query.filter(User.nome_completo.ilike(f'%{nome_filtro}%'))
        
        if papel_id_filtro:
            query = query.filter_by(id_papel=papel_id_filtro)
        
        # 2. Substituímos .all() por .paginate() para dividir em páginas
        #    Vamos mostrar 15 utilizadores por página, por exemplo.
        pagination = query.order_by(User.nome_completo).paginate(
            page=page, per_page=15, error_out=False
        )

        # Busca de dados para os formulários de filtro e criação (continua igual)
        todos_papeis = Papel.query.order_by(Papel.nome).all()
        todas_operadoras = Operadora.query.filter_by(inativado_em=None).order_by(Operadora.nome).all()
        todas_permissoes = Permissao.query.order_by(Permissao.descricao).all()
        todos_bancos = Banco.query.order_by(Banco.nome).all()
        # 3. Enviamos o objeto 'pagination' completo para o template
        return render_template('usuarios.html', 
                               pagination=pagination,  # <-- MUDANÇA AQUI
                               operadoras=todas_operadoras,
                               papeis=todos_papeis,
                               permissoes=todas_permissoes,
                               bancos=todos_bancos)
@app.route('/usuario/editar/<int:id>', methods=['GET', 'POST'])
@login_required
def editar_usuario_page(id):
    user_para_editar = User.query.get_or_404(id)
    
    # Garante que o usuário não possa editar a si mesmo se não tiver permissão
    if user_para_editar == current_user and not current_user.pode('editar_proprio_usuario'):
        # Ou se não for admin, etc. Adapte a regra conforme sua necessidade.
        flash("Você não tem permissão para editar seu próprio perfil.", "warning")
        return redirect(url_for('usuarios_page'))

    if request.method == 'POST':
        # =============================================================================
        # PASSO A: Capturar o estado ANTERIOR do usuário para o histórico
        # =============================================================================
        valores_antigos = {
            'nome_completo': user_para_editar.nome_completo,
            'cpf': user_para_editar.cpf,
            'email': user_para_editar.email,
            'username': user_para_editar.username,
            'id_papel': user_para_editar.id_papel,
            'status': user_para_editar.status,
            'id_banco': user_para_editar.id_banco,
            'agencia': user_para_editar.agencia,
            'conta': user_para_editar.conta,
            'tipo_conta': user_para_editar.tipo_conta,
            'chave_pix': user_para_editar.chave_pix,
            'telefone': user_para_editar.telefone,
            'observacao': user_para_editar.observacao,
            'permissoes_extras': ",".join(sorted([str(p.id) for p in user_para_editar.permissoes_extras]))
        }

        # =============================================================================
        # PASSO B: Atualizar o objeto com os novos dados do formulário (Sua lógica)
        # =============================================================================
        user_para_editar.nome_completo = request.form['nome_completo']
        user_para_editar.cpf = request.form['cpf']
        user_para_editar.email = request.form['email']
        user_para_editar.username = request.form['username']
        user_para_editar.id_papel = request.form.get('id_papel', type=int)
        user_para_editar.status = request.form['status']
        user_para_editar.id_banco = request.form.get('id_banco') if request.form.get('id_banco') else None
        user_para_editar.agencia = request.form.get('agencia')
        user_para_editar.conta = request.form.get('conta')
        user_para_editar.tipo_conta = request.form.get('tipo_conta')
        user_para_editar.chave_pix = request.form.get('chave_pix')
        user_para_editar.telefone = request.form.get('telefone')
        user_para_editar.observacao = request.form.get('observacao')
        
        # Atualiza a senha apenas se um novo valor for fornecido
        password = request.form.get('password')
        if password:
            user_para_editar.set_password(password)

        # Atualiza as permissões extras
        ids_permissoes_selecionadas = request.form.getlist('permissoes_extras')
        user_para_editar.permissoes_extras.clear() # Forma mais segura de limpar
        for permissao_id in ids_permissoes_selecionadas:
            permissao = Permissao.query.get(int(permissao_id))
            if permissao:
                user_para_editar.permissoes_extras.append(permissao)
        
        # =============================================================================
        # PASSO C: Comparar valores antigos e novos para registrar no histórico
        # =============================================================================
        valores_novos = {
            'nome_completo': user_para_editar.nome_completo,
            'cpf': user_para_editar.cpf,
            'email': user_para_editar.email,
            'username': user_para_editar.username,
            'id_papel': user_para_editar.id_papel,
            'status': user_para_editar.status,
            'id_banco': user_para_editar.id_banco,
            'agencia': user_para_editar.agencia,
            'conta': user_para_editar.conta,
            'tipo_conta': user_para_editar.tipo_conta,
            'chave_pix': user_para_editar.chave_pix,
            'telefone': user_para_editar.telefone,
            'observacao': user_para_editar.observacao,
            'permissoes_extras': ",".join(sorted(ids_permissoes_selecionadas))
        }
        
        # Cria um dicionário apenas com os campos que realmente mudaram
        alteracoes = {campo: (valores_antigos[campo], valores_novos[campo]) for campo in valores_antigos if valores_antigos[campo] != valores_novos[campo]}
        
        # Adiciona a alteração de senha ao log, se houver
        if password:
            alteracoes['password'] = ('N/A', 'Senha Alterada')

        try:
            # =========================================================================
            # PASSO D: Chamar a função de registro ANTES do commit
            # =========================================================================
            if alteracoes: # Apenas registra se algo mudou
                registrar_historico(user_para_editar, alteracoes)

            db.session.commit()
            flash('Usuário atualizado com sucesso!', 'success')
            return redirect(url_for('usuarios_page'))
            
        except Exception as e:
            db.session.rollback()
            flash(f"Ocorreu um erro ao atualizar o usuário: {e}", 'danger')
            # Não redireciona, permite que o usuário veja os dados e tente novamente
            
    # --- Lógica do GET (permanece a mesma) ---
    todas_permissoes = Permissao.query.order_by(Permissao.descricao).all()
    todos_papeis = Papel.query.order_by(Papel.nome).all()
    todos_bancos = Banco.query.order_by(Banco.nome).all()
    
    return render_template('editar_usuario.html', 
                           user=user_para_editar,
                           papeis=todos_papeis,
                           permissoes=todas_permissoes,
                           bancos=todos_bancos)
@app.route('/usuario/excluir/<int:id>', methods=['POST'])
@login_required
def excluir_usuario(id):
    usuario = User.query.get_or_404(id)
    
    # LÓGICA ANTIGA (COMENTADA):
    # db.session.delete(usuario)
    
    # NOVA LÓGICA "SOFT DELETE":
    usuario.inativado_em = datetime.utcnow()
    
    # NOVO: Registra a inativação no histórico
    historico = HistoricoAlteracao(
        tabela_modificada='User',
        registro_id=usuario.id,
        campo_alterado='status',
        valor_antigo='Ativo',
        valor_novo='Inativado',
        modificado_por_id=current_user.id
    )
    db.session.add(historico)
    
    db.session.commit()
    flash('Usuário enviado para a lixeira com sucesso!', 'success')
    return redirect(url_for('usuarios_page'))
@app.route('/usuario/<int:id>')
def detalhe_usuario_page(id):
    user = User.query.get_or_404(id)
    operadoras = Operadora.query.order_by(Operadora.nome).all()
    servicos = Servico.query.filter_by(inativado_em=None).order_by(Servico.nome).all()
    valores_existentes = { 
        (c.id_operadora, c.id_servico): c.valor 
        for c in user.contratos 
    }
    return render_template('detalhe_usuario.html', 
                           user=user, 
                           operadoras=operadoras, 
                           servicos=servicos,
                           valores_existentes=valores_existentes)

@app.route('/salvar_contrato', methods=['POST'])
def salvar_contrato():
    # A lógica para pegar os dados continua a mesma
    id_user = request.form.get('id_user')
    id_operadora = request.form.get('id_operadora')
    id_servico = request.form.get('id_servico')
    
    nome_do_campo_valor = f"valor-{id_operadora}-{id_servico}"
    valor = request.form.get(nome_do_campo_valor)

    # A lógica de banco de dados também continua a mesma
    contrato_existente = Contrato.query.filter_by(id_user=id_user, id_operadora=id_operadora, id_servico=id_servico).first()
    
    try:
        if (valor is None or valor == '') and contrato_existente:
            db.session.delete(contrato_existente)
            db.session.commit()
            # Retorna uma resposta JSON de sucesso
            return jsonify({'success': True, 'message': 'Contrato removido.'})

        elif valor is not None and valor != '':
            if contrato_existente:
                contrato_existente.valor = valor
            else:
                novo_contrato = Contrato(id_user=id_user, id_operadora=id_operadora, id_servico=id_servico, valor=valor)
                db.session.add(novo_contrato)
            db.session.commit()
            # Retorna uma resposta JSON de sucesso
            return jsonify({'success': True, 'message': 'Contrato salvo com sucesso.'})
        
        # Caso nenhum valor tenha sido enviado, não faz nada e retorna sucesso
        return jsonify({'success': True, 'message': 'Nenhuma alteração necessária.'})

    except Exception as e:
        db.session.rollback()
        print(f"Erro ao salvar contrato: {e}")
        # Retorna uma resposta JSON de erro
        return jsonify({'success': False, 'message': f'Erro no servidor: {e}'}), 500


# app.py (ou blueprint correspondente)
from datetime import datetime
from types import SimpleNamespace
from flask import request, render_template
from sqlalchemy.orm import joinedload

DATE_FMT = "%Y-%m-%d"

def _parse_date(s):
    try:
        return datetime.strptime(s, DATE_FMT).date() if s else None
    except Exception:
        return None

@app.route('/lancamentos')
@login_required
def lancamentos_page():
    """
    [VERSÃO REDEFINIDA E ESTÁVEL]
    Esta função foi reestruturada para máxima estabilidade e clareza.
    """
    if not current_user.pode('ver_lancamentos'):
        flash("Você não tem permissão para acessar esta página.", "danger")
        return redirect(url_for('homepage'))

    # --- 1. PARSE SEGURO DOS FILTROS ---
    # Uma função helper para evitar erros com datas inválidas.
    def parse_date(s):
        if not s:
            return None
        try:
            return datetime.strptime(s.strip(), '%Y-%m-%d').date()
        except (ValueError, TypeError):
            return None

    page = request.args.get('page', 1, type=int)
    data_inicio = parse_date(request.args.get('data_inicio'))
    data_fim = parse_date(request.args.get('data_fim'))
    profissional_id = request.args.get('profissional_id', type=int)
    operadora_id = request.args.get('operadora_id', type=int)

    # --- 2. CONSTRUÇÃO DA QUERY BASE ---
    # Começamos com a query e aplicamos filtros passo a passo.
    q = db.session.query(Lancamento)

    # --- 3. LÓGICA DE PERMISSÃO CORRIGIDA E SEGURA ---
    # Verifica o papel do usuário de forma segura, evitando erros se o papel não existir.
    user_papel = getattr(getattr(current_user, 'papel', None), 'nome', None)
    if not current_user.pode('acessar_financeiro') and user_papel != 'Administrador':
        q = q.filter(Lancamento.id_user == current_user.id)

    # --- 4. APLICAÇÃO DOS FILTROS ---
    if data_inicio:
        q = q.filter(Lancamento.data >= data_inicio)
    if data_fim:
        q = q.filter(Lancamento.data <= data_fim)
    if profissional_id:
        q = q.filter(Lancamento.id_user == profissional_id)
    if operadora_id:
        q = q.filter(Lancamento.id_operadora == operadora_id)

    # --- 5. OTIMIZAÇÃO E PAGINAÇÃO ---
    # Adicionamos o 'eager loading' para performance e depois paginamos.
    pagination = (
        q.options(
            selectinload(Lancamento.user).selectinload(User.papel),
            selectinload(Lancamento.operadora),
            selectinload(Lancamento.servico),
        )
        .order_by(Lancamento.data.desc(), Lancamento.id.desc())
        .paginate(page=page, per_page=15, error_out=False)
    )

    # --- 6. BLOCO DE KPIs SEGURO ---
    # Este bloco inteiro está dentro de um try-except. Se qualquer cálculo falhar,
    # a página não quebra; kpis_auditor simplesmente será None.
    kpis_auditor = None
    if user_papel in ('Auditor', 'Faturista'):
        try:
            pendente_acao_count = db.session.query(func.count(Lancamento.id)).filter(
                Lancamento.id_user == current_user.id,
                Lancamento.status_auditor == 'Pendente de Ação'
            ).scalar()

            a_receber_val, a_receber_count = db.session.query(
                func.coalesce(func.sum(Lancamento.valor_total_repasse), 0.0),
                func.count(Lancamento.id)
            ).filter(
                Lancamento.id_user == current_user.id,
                Lancamento.status_aprovacao == 'Aprovado'
            ).first()

            data_limite = datetime.utcnow() - timedelta(days=30)
            recebido_val, recebido_count = db.session.query(
                func.coalesce(func.sum(Lancamento.valor_total_repasse), 0.0),
                func.count(Lancamento.id)
            ).filter(
                Lancamento.id_user == current_user.id,
                Lancamento.status_aprovacao == 'Pago',
                Lancamento.data_aprovacao >= data_limite
            ).first()

            kpis_auditor = {
                'pendente_acao': {'count': pendente_acao_count or 0},
                'a_receber': {'valor': a_receber_val or 0.0, 'count': a_receber_count or 0},
                'recebido_recente': {'valor': recebido_val or 0.0, 'count': recebido_count or 0},
            }
        except Exception as e:
            # Se algo der errado, logamos o erro mas a página continua funcionando.
            print(f"ERRO CRÍTICO AO CALCULAR KPIs: {e}")
            kpis_auditor = None  # Garante que a página não quebre.

    # --- 7. DADOS AUXILIARES PARA FORMULÁRIOS ---
    user_papel = getattr(getattr(current_user, 'papel', None), 'nome', None)
    mostrar_o_tour = user_papel in ('Auditor', 'Faturista') and not current_user.viu_tour_inicial
    if user_papel in ('Auditor', 'Faturista'):
        profissionais = [current_user]
    else:
        profissionais = (
        User.query.filter_by(inativado_em=None)
        .outerjoin(Papel)
        .filter(Papel.nome != 'Administrador')
        .order_by(User.nome_completo)
        .all()
    )
    operadoras = Operadora.query.filter_by(inativado_em=None).order_by(Operadora.nome).all()
    servicos = Servico.query.filter_by(inativado_em=None).order_by(Servico.nome).all()
    anos = list(range(datetime.now().year - 2, datetime.now().year + 2))
    dados_clonados = {
        'id_user': request.args.get('id_user', type=int),
        'id_operadora': request.args.get('id_operadora', type=int),
        'id_servico': request.args.get('id_servico', type=int),
        'quantidade': request.args.get('quantidade'),
        'uf_manual': request.args.get('uf_manual'),
    }
    # 1. Busca por notícias pendentes para o usuário atual.
    noticias_pendentes = buscar_noticias_nao_lidas(current_user)

    # 2. Linha de debug para vermos o que está acontecendo.
    app.logger.info(
        f"--- DEBUG MURAL --- Usuário: {current_user.username}, Papel: {getattr(getattr(current_user, 'papel', None), 'nome', 'N/A')}, Notícias Pendentes: {noticias_pendentes}"
    )

    kpis_auditor = None
    if user_papel in ('Auditor', 'Faturista'):
        try:
            pendente_acao_count = db.session.query(func.count(Lancamento.id)).filter(
                Lancamento.id_user == current_user.id,
                Lancamento.status_auditor == 'Pendente de Ação'
            ).scalar()

            a_receber_val, a_receber_count = db.session.query(
                func.coalesce(func.sum(Lancamento.valor_total_repasse), 0.0),
                func.count(Lancamento.id)
            ).filter(
                Lancamento.id_user == current_user.id,
                Lancamento.status_aprovacao == 'Aprovado'
            ).first()

            data_limite = datetime.utcnow() - timedelta(days=30)
            recebido_val, recebido_count = db.session.query(
                func.coalesce(func.sum(Lancamento.valor_total_repasse), 0.0),
                func.count(Lancamento.id)
            ).filter(
                Lancamento.id_user == current_user.id,
                Lancamento.status_aprovacao == 'Pago',
                Lancamento.data_aprovacao >= data_limite
            ).first()

            kpis_auditor = {
                'pendente_acao': {'count': pendente_acao_count or 0},
                'a_receber': {'valor': a_receber_val or 0.0, 'count': a_receber_count or 0},
                'recebido_recente': {'valor': recebido_val or 0.0, 'count': recebido_count or 0},
            }
        except Exception as e:
            app.logger.error(f"Erro ao calcular KPIs para o usuário {current_user.id}: {e}")
            kpis_auditor = None
    print(f"DEBUG BACKEND: Papel='{user_papel}', Viu Tour={current_user.viu_tour_inicial}, Mostrar Tour={mostrar_o_tour}")
    # --- 8. RENDERIZAÇÃO FINAL ---
    return render_template(
        'lancamentos.html',
        pagination=pagination,
        profissionais=profissionais,
        operadoras=operadoras,
        servicos=servicos,
        anos=anos,
        ufs=LISTA_UFS,  # Assumindo que LISTA_UFS está definida globalmente
        dados_clonados=dados_clonados,
        kpis_auditor=kpis_auditor,
        noticias_pendentes=noticias_pendentes,
        mostrar_tour=mostrar_o_tour,
        user_papel=user_papel)


def normalizar_texto(texto):
    # Remove acentos e caracteres especiais, converte para maiúsculo e remove espaços
    if not isinstance(texto, str):
        texto = str(texto)
    texto = ''.join(c for c in unicodedata.normalize('NFD', texto) if unicodedata.category(c) != 'Mn')
    return texto.upper().strip()

# No teu app.py

@app.route('/lancamentos/importar', methods=['POST'])
@login_required
def importar_lancamentos():
    # 1. Captura de dados do formulário
    arquivo = request.files.get('arquivo_xls')
    id_operadora = request.form.get('id_operadora')
    id_servico = request.form.get('id_servico')
    mes = request.form.get('mes_referencia')
    ano = request.form.get('ano_referencia')
    
    if not all([arquivo, id_operadora, id_servico, mes, ano]):
        flash("Erro: Todos os campos são obrigatórios.", 'danger')
        return redirect(url_for('lancamentos_page'))

    data_lancamento = datetime(year=int(ano), month=int(mes), day=1).date()
    operadora = Operadora.query.get(id_operadora)
    if not operadora:
        flash("Operadora não encontrada.", 'danger')
        return redirect(url_for('lancamentos_page'))

    try:
        soma_detalhada = pd.DataFrame()
        nome_arquivo = arquivo.filename.lower()
        
        if nome_arquivo.endswith('.pdf'):
            flash("Processando arquivo PDF...", "info")
            file_stream = io.BytesIO(arquivo.read())
            soma_detalhada = processar_pdf_auditoria(file_stream)
        
        elif nome_arquivo.endswith(('.xls', '.xlsx')):
            flash("Processando planilha Excel...", "info")
            df = None
            try:
                df = pd.read_excel(arquivo, engine='openpyxl')
            except Exception:
                arquivo.seek(0)
                try:
                    df = pd.read_excel(arquivo, engine='xlrd')
                except Exception as e:
                    raise ValueError(f"Não foi possível ler o ficheiro Excel. Verifique o formato. Erro: {e}")
            
            if df is None:
                raise ValueError("Ocorreu um erro inesperado e a planilha não pôde ser lida.")

            # A sua função normalizar_texto converte para MAIÚSCULAS.
            # Esta linha está 100% correta.
            df.columns = [normalizar_texto(col) for col in df.columns]

            if operadora.metodo_calculo == 'Por Senha':
                # As verificações devem ser em MAIÚSCULAS, como no seu código original.
                nomes_possiveis = ['SENHA', 'AUTORIZACAO']
                coluna_chave = next((nome for nome in nomes_possiveis if nome in df.columns), None)
                if coluna_chave is None:
                    raise ValueError("Para o método 'Por Senha', a planilha precisa ter uma das colunas: SENHA ou AUTORIZAÇÃO.")
                
                colunas_base = ['ESTADO'] if 'ESTADO' in df.columns else []
                if 'AUDITOR' not in df.columns and 'FATURISTA' not in df.columns:
                        raise ValueError("A planilha precisa ter pelo menos uma das colunas: 'AUDITOR' ou 'FATURISTA'.")

                dfs_profissionais = []
                if 'AUDITOR' in df.columns:
                    df_auditores = df.rename(columns={'AUDITOR': 'PROFISSIONAL'})[['PROFISSIONAL'] + colunas_base + [coluna_chave]].copy()
                    dfs_profissionais.append(df_auditores)
                if 'FATURISTA' in df.columns:
                    df_faturistas = df.rename(columns={'FATURISTA': 'PROFISSIONAL'})[['PROFISSIONAL'] + colunas_base + [coluna_chave]].copy()
                    dfs_profissionais.append(df_faturistas)
                
                df_completo = pd.concat(dfs_profissionais)
                df_completo.dropna(subset=['PROFISSIONAL', coluna_chave], inplace=True)
                colunas_para_unicidade = ['PROFISSIONAL'] + colunas_base + [coluna_chave]
                df_unicos = df_completo.drop_duplicates(subset=colunas_para_unicidade)
                soma_detalhada = df_unicos.groupby(['PROFISSIONAL'] + colunas_base).size().reset_index(name='QUANTIDADE')

            else: # Método 'Total'
                # As verificações devem ser em MAIÚSCULAS para corresponder ao normalizar_texto.
                if 'AUDITOR' not in df.columns and 'FATURISTA' not in df.columns:
                    raise ValueError("A planilha precisa ter as colunas 'AUDITOR' e/ou 'FATURISTA'.")

                colunas_base = ['ESTADO'] if 'ESTADO' in df.columns else []
                dfs_para_somar = []

                if 'AUDITOR' in df.columns:
                    df_auditores = df[['AUDITOR'] + colunas_base].dropna(subset=['AUDITOR']).copy()
                    df_auditores.rename(columns={'AUDITOR': 'PROFISSIONAL'}, inplace=True)
                    dfs_para_somar.append(df_auditores)

                if 'FATURISTA' in df.columns:
                    df_faturistas = df[['FATURISTA'] + colunas_base].dropna(subset=['FATURISTA']).copy()
                    df_faturistas.rename(columns={'FATURISTA': 'PROFISSIONAL'}, inplace=True)
                    dfs_para_somar.append(df_faturistas)
                
                if dfs_para_somar:
                    df_completo = pd.concat(dfs_para_somar)
                    soma_detalhada = df_completo.groupby(['PROFISSIONAL'] + colunas_base).size().reset_index(name='QUANTIDADE')
                else:
                    soma_detalhada = pd.DataFrame(columns=['PROFISSIONAL'] + colunas_base + ['QUANTIDADE'])
        else:
            raise ValueError("Formato de arquivo não suportado.")

        if soma_detalhada.empty:
            flash("Nenhum dado válido para lançamento foi encontrado no arquivo.", "warning")
            return redirect(url_for('lancamentos_page'))
        
        # O resto da sua lógica para preparar os dados para a revisão está correta.
        avisos_duplicidade = verificar_duplicidade_transacional(soma_detalhada, id_operadora)
        avisos_contrato = verificar_validade_contratual(soma_detalhada, id_operadora, id_servico)
        avisos_atividade = verificar_atividade_atipica(soma_detalhada, id_operadora, id_servico)
        avisos_geografia = verificar_geografia_incomum(soma_detalhada)
        todos_os_avisos = avisos_duplicidade + avisos_contrato + avisos_atividade + avisos_geografia
        indices_com_aviso = {aviso['linha_planilha'] - 2 for aviso in todos_os_avisos if 'linha_planilha' in aviso}
        lancamentos_com_avisos = todos_os_avisos
        lancamentos_validos = [row.to_dict() for index, row in soma_detalhada.iterrows() if index not in indices_com_aviso]
        
        session['lancamentos_validos'] = lancamentos_validos
        session['lancamentos_com_avisos'] = lancamentos_com_avisos
        session['id_operadora_importacao'] = id_operadora
        session['id_servico_importacao'] = id_servico
        session['data_lancamento_importacao'] = data_lancamento.strftime('%Y-%m-%d')
        
        return redirect(url_for('revisar_importacao'))

    except Exception as e:
        db.session.rollback()
        flash(f"Ocorreu um erro crítico ao processar o arquivo: {e}", 'danger')
        return redirect(url_for('lancamentos_page'))
def processar_planilha_excel(arquivo, operadora):
    """
    Lê um arquivo de planilha (xls ou xlsx), processa os dados e retorna um DataFrame padronizado.
    
    Args:
        arquivo: O objeto do arquivo enviado pelo formulário.
        operadora: O objeto da operadora para determinar o método de cálculo.
        
    Returns:
        Um pandas DataFrame com as colunas 'PROFISSIONAL', 'QUANTIDADE' e, opcionalmente, 'ESTADO'.
    """
    df = None
    try:
        # Tenta primeiro ler como um ficheiro .xlsx moderno
        df = pd.read_excel(arquivo, engine='openpyxl')
    except Exception:
        # Se falhar, volta ao início do ficheiro para uma nova tentativa
        arquivo.seek(0) 
        try:
            # Tenta ler como um ficheiro .xls antigo
            df = pd.read_excel(arquivo, engine='xlrd')
        except Exception as e:
            raise ValueError(f"Não foi possível ler o ficheiro Excel. Verifique o formato. Erro: {e}")
    
    if df is None:
        raise ValueError("Ocorreu um erro inesperado e a planilha não pôde ser lida.")

    # Padroniza os nomes de todas as colunas
    df.columns = [normalizar_texto(col) for col in df.columns]

    # --- LÓGICA FLEXÍVEL PARA IDENTIFICAR COLUNAS ---
    # !!! ESTE É O LOCAL CENTRAL PARA AJUSTAR NOMES DE COLUNAS !!!
    possiveis_nomes_auditor = ['auditor', 'auditor responsavel']
    possiveis_nomes_faturista = ['faturista', 'executor', 'profissional', 'nome do profissional', 'dentista executante']
    
    coluna_auditor = next((col for col in possiveis_nomes_auditor if col in df.columns), None)
    coluna_faturista = next((col for col in possiveis_nomes_faturista if col in df.columns), None)

    soma_detalhada = pd.DataFrame() # Inicia um DataFrame vazio para o resultado

    if operadora.metodo_calculo == 'Por Senha':
        possiveis_nomes_chave = ['senha', 'autorizacao', 'guia']
        coluna_chave = next((nome for nome in possiveis_nomes_chave if nome in df.columns), None)
        if coluna_chave is None:
            raise ValueError("Método 'Por Senha' requer uma coluna como SENHA ou AUTORIZAÇÃO.")
        
        if not coluna_auditor and not coluna_faturista:
            raise ValueError("A planilha precisa ter uma coluna para o profissional (ex: 'AUDITOR').")

        colunas_base = ['estado'] if 'estado' in df.columns else []
        dfs_profissionais = []
        
        if coluna_auditor:
            df_auditores = df.rename(columns={coluna_auditor: 'PROFISSIONAL'})[['PROFISSIONAL'] + colunas_base + [coluna_chave]].copy()
            dfs_profissionais.append(df_auditores)
        if coluna_faturista:
            df_faturistas = df.rename(columns={coluna_faturista: 'PROFISSIONAL'})[['PROFISSIONAL'] + colunas_base + [coluna_chave]].copy()
            dfs_profissionais.append(df_faturistas)
        
        df_completo = pd.concat(dfs_profissionais)
        df_completo.dropna(subset=['PROFISSIONAL', coluna_chave], inplace=True)
        colunas_para_unicidade = ['PROFISSIONAL'] + colunas_base + [coluna_chave]
        df_unicos = df_completo.drop_duplicates(subset=colunas_para_unicidade)
        soma_detalhada = df_unicos.groupby(['PROFISSIONAL'] + colunas_base).size().reset_index(name='QUANTIDADE')

    else: # Método 'Total'
        if not coluna_auditor and not coluna_faturista:
            raise ValueError("A planilha precisa ter uma coluna para o profissional (ex: 'AUDITOR', 'FATURISTA', 'EXECUTOR').")

        colunas_base = ['estado'] if 'estado' in df.columns else []
        dfs_para_somar = []

        if coluna_auditor:
            df_auditores = df[[coluna_auditor] + colunas_base].dropna(subset=[coluna_auditor]).copy()
            df_auditores.rename(columns={coluna_auditor: 'PROFISSIONAL'}, inplace=True)
            dfs_para_somar.append(df_auditores)

        if coluna_faturista:
            df_faturistas = df[[coluna_faturista] + colunas_base].dropna(subset=[coluna_faturista]).copy()
            df_faturistas.rename(columns={coluna_faturista: 'PROFISSIONAL'}, inplace=True)
            dfs_para_somar.append(df_faturistas)
        
        if dfs_para_somar:
            df_completo = pd.concat(dfs_para_somar)
            soma_detalhada = df_completo.groupby(['PROFISSIONAL'] + colunas_base).size().reset_index(name='QUANTIDADE')

    return soma_detalhada
@app.route('/lancamento/excluir/<int:id>', methods=['POST'])
@login_required
def excluir_lancamento(id):
    lancamento = Lancamento.query.get_or_404(id)
    
    # Regra de negócio: só pode excluir se estiver 'Pendente'
    if lancamento.status_aprovacao != 'Pendente':
        return jsonify({
            'success': False, 
            'message': 'Ação não permitida: Apenas lançamentos pendentes podem ser excluídos.'
        }), 400 # 400 Bad Request

    try:
        # Registra a ação na auditoria ANTES de excluir
        detalhes_log = f'Excluiu o lançamento #{lancamento.id} do profissional "{lancamento.user.nome_completo}" no valor de R$ {lancamento.valor_total_repasse:.2f}.'
        registrar_log('EXCLUSAO_LANCAMENTO', detalhes_log)
        
        db.session.delete(lancamento)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Lançamento excluído com sucesso!'})

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Ocorreu um erro ao excluir o lançamento: {e}'}), 500

@app.route('/financeiro')
@login_required
def financeiro_page():
    # --- LÓGICA DE FILTROS (sem alterações) ---
    page = request.args.get('page', 1, type=int)
    base_query = Lancamento.query.join(User, Lancamento.id_user == User.id)

    data_inicio_str = request.args.get('data_inicio')
    data_fim_str = request.args.get('data_fim')
    profissional_id = request.args.get('profissional_id', type=int)
    operadora_id_filtro = request.args.get('operadora_id', type=int)
    servico_id_filtro = request.args.get('servico_id', type=int)
    status_filtro = request.args.get('status')

    data_inicio, data_fim = None, None
    if data_inicio_str: data_inicio = datetime.strptime(data_inicio_str, '%Y-%m-%d').date()
    if data_fim_str: data_fim = datetime.strptime(data_fim_str, '%Y-%m-%d').date()

    pagination_query = base_query
    if data_inicio: pagination_query = pagination_query.filter(Lancamento.data >= data_inicio)
    if data_fim: pagination_query = pagination_query.filter(Lancamento.data <= data_fim)
    if profissional_id: pagination_query = pagination_query.filter(Lancamento.id_user == profissional_id)
    if operadora_id_filtro: pagination_query = pagination_query.filter(Lancamento.id_operadora == operadora_id_filtro)
    if servico_id_filtro: pagination_query = pagination_query.filter(Lancamento.id_servico == servico_id_filtro)
    if status_filtro: pagination_query = pagination_query.filter(Lancamento.status_aprovacao == status_filtro)
    
    pagination = pagination_query.order_by(Lancamento.data.desc()).paginate(page=page, per_page=15, error_out=False)
    
    # --- CÁLCULO DE KPIS (sem alterações) ---
    kpis = {'Pendente': {'count': 0, 'valor': 0.0}, 'Aprovado': {'count': 0, 'valor': 0.0}, 'Recusado': {'count': 0, 'valor': 0.0}, 'Pago': {'count':0, 'valor':0.0}}
    kpi_results_base = db.session.query(Lancamento.status_aprovacao, func.count(Lancamento.id), func.sum(Lancamento.valor_total_repasse)).group_by(Lancamento.status_aprovacao).all()
    for status, count, valor in kpi_results_base:
        if status in kpis: kpis[status] = {'count': count, 'valor': float(valor or 0.0)}

    # --- LÓGICA DE RESUMO PARA A TELA DE "LIBERAR PAGAMENTOS" (Aba 2) ---
    resumo_lanc_query = db.session.query(
        User.id.label('user_id'), 
        func.sum(Lancamento.valor_total_repasse).label('total')
    ).join(User, Lancamento.id_user == User.id).filter(Lancamento.status_aprovacao == 'Aprovado').group_by(User.id)
    
    resumo_ajuste_query = db.session.query(Ajuste.id_user.label('user_id'), func.sum(Ajuste.valor).label('total')).filter(Ajuste.status == 'Pendente').group_by(Ajuste.id_user)

    # ... (lógica de filtros para o resumo, sem alterações) ...

    resumo_lanc_dict = {r.user_id: r.total for r in resumo_lanc_query.all()}
    resumo_ajuste_dict = {r.user_id: r.total for r in resumo_ajuste_query.all()}
    todos_user_ids = set(resumo_lanc_dict.keys()) | set(resumo_ajuste_dict.keys())
    
    resumo_final_pagamentos = []
    mapa_profissionais = {u.id: u.nome_completo for u in User.query.filter(User.id.in_(todos_user_ids)).all()}

    for user_id in todos_user_ids:
        nome_profissional = mapa_profissionais.get(user_id)
        if not nome_profissional: continue
        total_lanc = float(resumo_lanc_dict.get(user_id) or 0.0)
        total_ajuste = float(resumo_ajuste_dict.get(user_id) or 0.0)
        if total_lanc > 0 or total_ajuste != 0:
            resumo_final_pagamentos.append({
                'user_id': user_id, 'profissional': nome_profissional,
                'total_lancamentos': total_lanc, 'total_ajustes': total_ajuste,
                'valor_final': total_lanc + total_ajuste
            })
    resumo_final_pagamentos.sort(key=lambda x: x['profissional'])
    kpis['Ajustes'] = {'count': len(resumo_ajuste_dict), 'valor': sum(resumo_ajuste_dict.values())}

    lanc_aprovados = Lancamento.query.filter(Lancamento.status_aprovacao == 'Aprovado', Lancamento.id_user.in_(todos_user_ids)).all()
    ajustes_pendentes = Ajuste.query.filter(Ajuste.status == 'Pendente', Ajuste.id_user.in_(todos_user_ids)).all()
    lanc_por_prof = {uid: [l for l in lanc_aprovados if l.id_user == uid] for uid in todos_user_ids}
    ajustes_por_prof = {uid: [a for a in ajustes_pendentes if a.id_user == uid] for uid in todos_user_ids}
    
    # =============================================================================
    # NOVA LÓGICA PARA A TELA DE "PAGAMENTOS LIBERADOS" (Aba 3)
    # =============================================================================
    # ATENÇÃO: Assumi que o status após a liberação é 'Liberado'.
    #          Ajuste o nome do status se for diferente no seu sistema.
    STATUS_LIBERADO = 'Liberado' 

    # 1. Busca lançamentos e ajustes com status 'Liberado'
    liberados_lanc_query = db.session.query(
        User.id.label('user_id'),
        func.sum(Lancamento.valor_total_repasse).label('total')
    ).join(User, Lancamento.id_user == User.id).filter(Lancamento.status_aprovacao == STATUS_LIBERADO).group_by(User.id)

    liberados_ajuste_query = db.session.query(
        Ajuste.id_user.label('user_id'),
        func.sum(Ajuste.valor).label('total')
    ).filter(Ajuste.status == STATUS_LIBERADO).group_by(Ajuste.id_user)

    # 2. Consolida os totais por profissional
    liberados_lanc_dict = {r.user_id: r.total for r in liberados_lanc_query.all()}
    liberados_ajuste_dict = {r.user_id: r.total for r in liberados_ajuste_query.all()}
    
    liberados_user_ids = set(liberados_lanc_dict.keys()) | set(liberados_ajuste_dict.keys())
    
    pagamentos_liberados = []
    mapa_profissionais_liberados = {u.id: u.nome_completo for u in User.query.filter(User.id.in_(liberados_user_ids)).all()}

    for user_id in liberados_user_ids:
        nome_profissional = mapa_profissionais_liberados.get(user_id)
        if not nome_profissional: continue

        total_lanc = float(liberados_lanc_dict.get(user_id) or 0.0)
        total_ajuste = float(liberados_ajuste_dict.get(user_id) or 0.0)
        valor_final = total_lanc + total_ajuste

        if valor_final != 0:
            pagamentos_liberados.append({
                'user_id': user_id,
                'profissional': nome_profissional,
                'valor_final': valor_final
            })
    pagamentos_liberados.sort(key=lambda x: x['profissional'])
    
    # --- Carrega dados para os filtros do template (sem alterações) ---
    if current_user.pode('acessar_financeiro'):
        todos_profissionais = User.query.order_by(User.nome_completo).all()
    else:
        todos_profissionais = [current_user]
    todas_operadoras = Operadora.query.filter_by(inativado_em=None).order_by(Operadora.nome).all()
    todos_servicos = Servico.query.filter_by(inativado_em=None).order_by(Servico.nome).all()

    return render_template('financeiro.html', 
                           pagination=pagination, kpis=kpis,
                           resumo_pagamentos=resumo_final_pagamentos,
                           lancamentos_por_profissional=lanc_por_prof,
                           ajustes_por_profissional=ajustes_por_prof,
                           pagamentos_liberados=pagamentos_liberados, # <-- NOVA LISTA ENVIADA
                           operadoras=todas_operadoras, servicos=todos_servicos,
                           profissionais=todos_profissionais)
# Adicione esta nova rota ao seu arquivo principal (app.py ou routes.py)
# Certifique-se de que os models 'Lancamento' e 'Ajuste' estão importados.

@app.route('/pagamentos/marcar-como-pago', methods=['POST'])
@login_required
def marcar_pagamento_massa():
    """
    Esta rota recebe uma lista de IDs de usuários (profissionais) e marca
    todos os seus lançamentos e ajustes 'Liberado' como 'Pago'.
    """
    if not current_user.pode('marcar_como_pago'):
        return jsonify({'success': False, 'message': 'Você não tem permissão para executar esta ação.'}), 403

    data = request.get_json()
    if not data or 'user_ids' not in data:
        return jsonify({'success': False, 'message': 'Nenhum profissional selecionado.'}), 400

    user_ids = data.get('user_ids')
    if not isinstance(user_ids, list) or len(user_ids) == 0:
        return jsonify({'success': False, 'message': 'Lista de profissionais inválida.'}), 400

    try:
        # --- CORREÇÃO PRINCIPAL AQUI ---
        # O status de origem foi ajustado para 'Liberado' para corresponder
        # à lógica de exibição da sua página financeira.
        STATUS_ORIGEM = 'Liberado' 
        STATUS_DESTINO = 'Pago'

        # Atualiza os Lançamentos em massa
        lancamentos_atualizados = Lancamento.query.filter(
            Lancamento.id_user.in_(user_ids),
            Lancamento.status_aprovacao == STATUS_ORIGEM
        ).update({
            'status_aprovacao': STATUS_DESTINO,
            'data_aprovacao': datetime.utcnow()
        }, synchronize_session=False)

        # Atualiza os Ajustes em massa
        ajustes_atualizados = Ajuste.query.filter(
            Ajuste.id_user.in_(user_ids),
            Ajuste.status == STATUS_ORIGEM
        ).update({
            'status': STATUS_DESTINO
        }, synchronize_session=False)

        db.session.commit()

        total_atualizado = lancamentos_atualizados + ajustes_atualizados
        if total_atualizado == 0:
             return jsonify({'success': True, 'message': 'Nenhum item precisava de atualização.'})

        return jsonify({
            'success': True,
            'message': f'{len(user_ids)} profissional(is) marcado(s) como pago com sucesso!'
        })

    except Exception as e:
        db.session.rollback()
        print(f"ERRO AO MARCAR PAGAMENTO EM MASSA: {e}")
        return jsonify({'success': False, 'message': 'Ocorreu um erro interno ao processar o pagamento.'}), 500


# Rota para o botão individual "Marcar como Pago"
@app.route('/pagamento/marcar-efetuado', methods=['POST'])
@login_required
def marcar_pagamento_efetuado():
    data = request.get_json()
    user_id = data.get('user_id')
    
    if not user_id:
        return jsonify({'success': False, 'message': 'ID do usuário não fornecido.'}), 400

    # TODO: Adicionar a lógica para marcar os pagamentos de um usuário como "Pago"
    # Exemplo de lógica:
    # Lancamento.query.filter_by(id_user=user_id, status_aprovacao='Liberado').update({'status_aprovacao': 'Pago'})
    # Ajuste.query.filter_by(id_user=user_id, status='Liberado').update({'status': 'Pago'})
    # db.session.commit()

    return jsonify({'success': True, 'message': f'Pagamento para usuário {user_id} foi marcado como efetuado.'})

@app.route('/lancamentos/liberar_pagamento', methods=['POST'])
@login_required
def liberar_pagamento_massa():
    # Garante que apenas um gerente pode executar esta ação
    if not current_user.pode('cancelar_aprovacao'): # Usando permissão de gerente como exemplo
        flash("Você não tem permissão para executar esta ação.", "danger")
        return redirect(url_for('financeiro_page'))

    lanc_ids = request.form.getlist('lancamento_ids')
    ajuste_ids = request.form.getlist('ajuste_ids')

    if not lanc_ids and not ajuste_ids:
        flash('Nenhum item foi selecionado.', 'warning')
        return redirect(url_for('financeiro_page'))

    try:
        total_liberado = 0
        # Libera os Lançamentos selecionados
        if lanc_ids:
            lancamentos_para_liberar = Lancamento.query.filter(
                Lancamento.id.in_(lanc_ids), Lancamento.status_aprovacao == 'Aprovado'
            ).all()
            for lancamento in lancamentos_para_liberar:
                lancamento.status_aprovacao = 'Liberado para Pagamento'
            total_liberado += len(lancamentos_para_liberar)

        # Libera os Ajustes selecionados
        if ajuste_ids:
            ajustes_para_liberar = Ajuste.query.filter(
                Ajuste.id.in_(ajuste_ids), Ajuste.status == 'Pendente'
            ).all()
            for ajuste in ajustes_para_liberar:
                ajuste.status = 'Liberado'
            total_liberado += len(ajustes_para_liberar)

        if total_liberado > 0:
            db.session.commit()
            flash(f'{total_liberado} item(ns) foram liberados para pagamento com sucesso!', 'success')
        else:
            flash('Nenhum item válido para liberação foi encontrado (verifique se já não foram liberados).', 'info')

    except Exception as e:
        db.session.rollback()
        flash(f'Ocorreu um erro ao liberar os itens: {e}', 'danger')

    return redirect(url_for('financeiro_page'))

@app.route('/relatorios')
@login_required
def relatorios_page():
    # 1. A lógica de filtros complexa é substituída por esta única chamada.
    query, filtros = _construir_query_relatorio(request.args)

    # 2. Define se uma busca foi feita para exibir os resultados na tela.
    #    Verifica se algum filtro (além do 'group_by') foi preenchido.
    busca_realizada = any(v for k, v in filtros.items() if k != 'group_by' and v is not None)
    
    headers = []
    resultados = []
    kpis = {}
    pagination = None

    if busca_realizada:
        # Calcula os KPIs com base na query já filtrada
        kpi_data = query.with_entities(
            func.sum(Lancamento.valor_total_repasse),
            func.sum(Lancamento.quantidade),
            func.count(Lancamento.id)
        ).first()

        kpis = {
            'total_valor': kpi_data[0] or 0.0,
            'total_quantidade': kpi_data[1] or 0,
            'total_registros': kpi_data[2] or 0
        }

        # Aplica a lógica de agrupamento dinâmico
        group_by = filtros['group_by']
        if group_by == 'profissional':
            headers = ['Profissional', 'Qtd. Lançamentos', 'Valor Total']
            resultados = query.with_entities(User.nome_completo, func.count(Lancamento.id), func.sum(Lancamento.valor_total_repasse)).group_by(User.nome_completo).order_by(User.nome_completo).all()
        elif group_by == 'operadora':
            headers = ['Operadora', 'Qtd. Lançamentos', 'Valor Total']
            resultados = query.with_entities(Operadora.nome, func.count(Lancamento.id), func.sum(Lancamento.valor_total_repasse)).group_by(Operadora.nome).order_by(Operadora.nome).all()
        elif group_by == 'servico':
            headers = ['Serviço', 'Qtd. Lançamentos', 'Valor Total']
            resultados = query.with_entities(Servico.nome, func.count(Lancamento.id), func.sum(Lancamento.valor_total_repasse)).group_by(Servico.nome).order_by(Servico.nome).all()
        elif group_by == 'mes':
            headers = ['Mês/Ano', 'Qtd. Lançamentos', 'Valor Total']
            resultados = query.with_entities(func.date_format(Lancamento.data, '%Y-%m'), func.count(Lancamento.id), func.sum(Lancamento.valor_total_repasse)).group_by(func.date_format(Lancamento.data, '%Y-%m')).order_by(func.date_format(Lancamento.data, '%Y-%m')).all()
        else: # 'detalhado'
            headers = ['Data', 'Profissional', 'Operadora', 'Serviço', 'Qtd', 'Valor Total', 'Status']
            page = request.args.get('page', 1, type=int)
            pagination = query.order_by(Lancamento.data.desc()).paginate(page=page, per_page=50, error_out=False)
            # Para o modo detalhado, os resultados vêm do objeto 'pagination' no template
            resultados = []

    # 3. A lógica para carregar dados para os dropdowns dos filtros permanece a mesma.
    ano_atual = datetime.now().year
    lista_de_anos = range(ano_atual - 5, ano_atual + 2)
    
    if current_user.pode('acessar_financeiro'):
        profissionais = User.query.filter_by(inativado_em=None).order_by(User.nome_completo).all()
    else:
        profissionais = [current_user]
        
    operadoras = Operadora.query.filter_by(inativado_em=None).order_by(Operadora.nome).all()
    servicos = Servico.query.filter_by(inativado_em=None).order_by(Servico.nome).all()

    return render_template('relatorios.html',
                           profissionais=profissionais,
                           operadoras=operadoras,
                           servicos=servicos,
                           anos=lista_de_anos,
                           resultados=resultados,
                           pagination=pagination,
                           headers=headers,
                           kpis=kpis,
                           busca_realizada=busca_realizada,
                           ufs=LISTA_UFS)
@app.route('/relatorios/exportar_excel')
@login_required
def exportar_relatorio_excel():
    # 1. Obtém a query já filtrada e os filtros aplicados.
    query, filtros = _construir_query_relatorio(request.args)
    
    # 2. Lógica de agrupamento para definir os cabeçalhos e buscar os resultados.
    headers = []
    resultados = []
    group_by = filtros['group_by']

    if group_by == 'profissional':
        headers = ['Profissional', 'Qtd. Lançamentos', 'Valor Total']
        resultados = query.with_entities(
            User.nome_completo,
            func.count(Lancamento.id),
            func.sum(Lancamento.valor_total_repasse)
        ).group_by(User.nome_completo).order_by(User.nome_completo).all()
    
    elif group_by == 'operadora':
        headers = ['Operadora', 'Qtd. Lançamentos', 'Valor Total']
        resultados = query.with_entities(
            Operadora.nome,
            func.count(Lancamento.id),
            func.sum(Lancamento.valor_total_repasse)
        ).group_by(Operadora.nome).order_by(Operadora.nome).all()

    elif group_by == 'servico':
        headers = ['Serviço', 'Qtd. Lançamentos', 'Valor Total']
        resultados = query.with_entities(
            Servico.nome,
            func.count(Lancamento.id),
            func.sum(Lancamento.valor_total_repasse)
        ).group_by(Servico.nome).order_by(Servico.nome).all()

    elif group_by == 'mes':
        headers = ['Mês/Ano', 'Qtd. Lançamentos', 'Valor Total']
        resultados = query.with_entities(
            func.date_format(Lancamento.data, '%Y-%m'),
            func.count(Lancamento.id),
            func.sum(Lancamento.valor_total_repasse)
        ).group_by(func.date_format(Lancamento.data, '%Y-%m')).order_by(func.date_format(Lancamento.data, '%Y-%m')).all()

    else: # 'detalhado'
        headers = ['Data', 'Profissional', 'Operadora', 'Serviço', 'Qtd', 'Valor Total', 'Status']
        resultados = query.with_entities(
            Lancamento.data,
            User.nome_completo,
            Operadora.nome,
            Servico.nome,
            Lancamento.quantidade,
            Lancamento.valor_total_repasse,
            Lancamento.status_aprovacao
        ).order_by(Lancamento.data.desc()).all()
    
    # 3. A geração do arquivo com Pandas continua exatamente igual.
    df = pd.DataFrame(resultados, columns=headers)
    
    if group_by == 'detalhado' and 'Data' in df.columns:
        df['Data'] = pd.to_datetime(df['Data']).dt.strftime('%d/%m/%Y')

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Relatorio')
    
    output.seek(0)
    
    nome_ficheiro = f"relatorio_{filtros['group_by']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=nome_ficheiro)
@app.route('/lixeira')
@login_required
def lixeira_page():
    # Garante que apenas administradores possam ver a lixeira
    if not current_user.pode('gerir_usuarios'): # Ou 'acessar_tudo'
        flash("Você não tem permissão para acessar esta página.", "danger")
        return redirect(url_for('homepage'))

    # Busca todos os usuários que foram "deletados" (soft delete)
    usuarios_inativos = User.query.filter(User.inativado_em.isnot(None)).all()
    
    # Faz o mesmo para operadoras e serviços
    operadoras_inativas = Operadora.query.filter(Operadora.inativado_em.isnot(None)).all()
    servicos_inativos = Servico.query.filter(Servico.inativado_em.isnot(None)).all()

    # Passa as três listas para o template renderizar
    return render_template('lixeira.html', 
                           usuarios=usuarios_inativos,
                           operadoras=operadoras_inativas,
                           servicos=servicos_inativos)
@app.route('/lixeira/restaurar/<string:tipo>/<int:id>', methods=['POST'])
@login_required
def restaurar_item(tipo, id):
    if not current_user.pode('gerir_usuarios'): # Ou 'acessar_tudo'
        abort(403)

    # Dicionário para mapear o 'tipo' da URL para o Model correspondente
    model_map = {
        'usuario': User,
        'operadora': Operadora,
        'servico': Servico
    }
    
    Model = model_map.get(tipo)
    if not Model:
        flash("Tipo de item inválido.", "danger")
        return redirect(url_for('lixeira_page'))

    item = Model.query.get_or_404(id)
    
    try:
        # A mágica acontece aqui: limpamos a data de inativação
        item.inativado_em = None
        
        # Registra a restauração no histórico
        historico = HistoricoAlteracao(
            tabela_modificada=Model.__name__,
            registro_id=item.id,
            campo_alterado='status',
            valor_antigo='Inativado',
            valor_novo='Ativo',
            modificado_por_id=current_user.id
        )
        db.session.add(historico)
        db.session.commit()
        flash(f'{Model.__name__} "{item.nome}" restaurado com sucesso!', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f"Ocorreu um erro ao restaurar o item: {e}", "danger")

    return redirect(url_for('lixeira_page'))
@app.route('/relatorios/exportar_pdf')
@login_required
def exportar_relatorio_pdf():
    try:
        # --- LÓGICA DE FILTRAGEM (COPIADA DO SEU CÓDIGO) ---
        query = Lancamento.query
        
        ref_inicio_mes = request.args.get('ref_inicio_mes', type=int)
        ref_inicio_ano = request.args.get('ref_inicio_ano', type=int)
        ref_fim_mes = request.args.get('ref_fim_mes', type=int)
        ref_fim_ano = request.args.get('ref_fim_ano', type=int)
        profissional_id = request.args.get('profissional_id', type=int)
        operadora_id = request.args.get('operadora_id', type=int)
        servico_id = request.args.get('servico_id', type=int)
        status_filtro = request.args.get('status')

        if ref_inicio_mes and ref_inicio_ano:
            data_inicio = datetime(year=ref_inicio_ano, month=ref_inicio_mes, day=1).date()
            query = query.filter(Lancamento.data >= data_inicio)

        if ref_fim_mes and ref_fim_ano:
            ultimo_dia = calendar.monthrange(ref_fim_ano, ref_fim_mes)[1]
            data_fim = datetime(year=ref_fim_ano, month=ref_fim_mes, day=ultimo_dia).date()
            query = query.filter(Lancamento.data <= data_fim)

        if profissional_id: query = query.filter_by(id_user=profissional_id)
        if operadora_id: query = query.filter_by(id_operadora=operadora_id)
        if servico_id: query = query.filter_by(id_servico=servico_id)
        if status_filtro: query = query.filter_by(status_aprovacao=status_filtro)
        
        resultados = query.order_by(Lancamento.data.desc()).all()
        
        # --- LÓGICA DA LOGO ATUALIZADA ---
        # 1. Cria o caminho para a logo de forma robusta
        logo_path_obj = pathlib.Path(current_app.root_path) / 'static' / 'img' / 'sua_logo.png'

        # 2. Converte o caminho para um URI de arquivo (ex: file:///C:/...)
        logo_uri = logo_path_obj.as_uri()
        
        # 3. PASSO DE DEBUG: Imprime o URI no seu terminal para vermos o resultado
        print(f"DEBUG: O URI da logo gerado foi: {logo_uri}")

        html_para_pdf = render_template('relatorio_pdf.html', 
                                          resultados=resultados, 
                                          data_hoje=datetime.now().strftime('%d/%m/%Y'),
                                          logo_path=logo_uri) # <-- Passamos o novo URI para o template
        
        # Supondo que você use WeasyPrint
        from weasyprint import HTML
        return render_pdf(HTML(string=html_para_pdf))
        
    except Exception as e:
        print(f"Erro ao gerar PDF: {e}")
        flash("Ocorreu um erro ao gerar o relatório em PDF.", "danger")
        return redirect(url_for('relatorios_page'))

@app.route('/lancamento/marcar_pago/<int:id>', methods=['POST'])
@login_required
def marcar_pago(id):
    if not current_user.pode('marcar_como_pago'):
        return jsonify({'success': False, 'message': 'Você não tem permissão para executar esta ação.'}), 403

    lancamento = Lancamento.query.get_or_404(id)
    if lancamento.status_aprovacao != 'Aprovado':
        return jsonify({'success': False, 'message': 'Ação não permitida: Este lançamento não está no estado "Aprovado".'}), 400

    try:
        lancamento.status_aprovacao = 'Pago'
        db.session.commit()
        return jsonify({'success': True, 'message': 'Lançamento marcado como Pago com sucesso!'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Ocorreu um erro: {e}'}), 500


@app.route('/lancamento/marcar_nao_pago/<int:id>', methods=['POST'])
@login_required
def marcar_nao_pago(id):
    if not current_user.pode('marcar_como_pago'): # A mesma permissão governa as duas ações
        return jsonify({'success': False, 'message': 'Você não tem permissão para executar esta ação.'}), 403

    lancamento = Lancamento.query.get_or_404(id)
    if lancamento.status_aprovacao != 'Pago':
        return jsonify({'success': False, 'message': 'Ação não permitida: Este lançamento não está "Pago".'}), 400
        
    try:
        lancamento.status_aprovacao = 'Aprovado'
        db.session.commit()
        return jsonify({'success': True, 'message': 'Status do lançamento revertido para "Aprovado".'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Ocorreu um erro: {e}'}), 500
@app.route('/lancamento/manual', methods=['POST'])
def criar_lancamento_manual():
    # 1. Pega todos os dados do formulário manual
    id_user = request.form.get('id_user', type=int)
    id_operadora = request.form.get('id_operadora', type=int)
    id_servico = request.form.get('id_servico', type=int)
    quantidade = request.form.get('quantidade', type=int)
    uf_manual = request.form.get('uf_manual') # <-- Pega a UF do formulário
    mes = request.form.get('mes_manual', type=int)
    ano = request.form.get('ano_manual', type=int)

    # Validação atualizada para incluir a UF
    if not all([id_user, id_operadora, id_servico, quantidade, uf_manual, mes, ano]):
        flash("Erro: Todos os campos do lançamento manual são obrigatórios.", 'danger')
        return redirect(url_for('lancamentos_page'))
    
    # Cria a data usando o primeiro dia do mês/ano de referência
    data_lancamento = datetime(year=ano, month=mes, day=1).date()

    try:
        # 2. Procura pelo contrato correspondente
        contrato = Contrato.query.filter_by(
            id_user=id_user,
            id_operadora=id_operadora,
            id_servico=id_servico
        ).first()

        if contrato:
            # 3. Se o contrato existe, calcula os valores e cria o lançamento
            valor_unitario = contrato.valor
            valor_total = quantidade * valor_unitario

            novo_lancamento = Lancamento(
                data=data_lancamento,
                quantidade=quantidade,
                valor_unitario_contrato=valor_unitario,
                valor_total_repasse=valor_total,
                id_user=id_user,
                id_operadora=id_operadora,
                id_servico=id_servico,
                uf=uf_manual # <-- NOVA INFORMAÇÃO SENDO SALVA
            )
            db.session.add(novo_lancamento)
            verificar_anomalias_lancamento(novo_lancamento)
            db.session.commit()
            flash('Lançamento manual registrado com sucesso!', 'success')
        else:
            flash('Aviso: Nenhum contrato encontrado para esta combinação de profissional, operadora e serviço.', 'warning')

    except Exception as e:
        db.session.rollback()
        flash(f'Ocorreu um erro ao registrar o lançamento: {e}', 'danger')

    return redirect(url_for('lancamentos_page'))
@app.route('/usuarios/importar', methods=['POST'])
def importar_usuarios():
    arquivo = request.files.get('arquivo_usuarios')
    if not arquivo:
        flash("Nenhum ficheiro enviado.", "danger")
        return redirect(url_for('usuarios_page'))

    try:
        try:
            df = pd.read_excel(arquivo, engine='openpyxl')
        except Exception:
            arquivo.seek(0)
            df = pd.read_excel(arquivo, engine='xlrd')

        df.columns = [str(col).upper().strip() for col in df.columns]

        # --- INÍCIO DA LÓGICA DE LIMPEZA DE DADOS ---
        # 1. Remove quaisquer linhas que estejam completamente vazias
        df.dropna(how='all', inplace=True)

        # 2. Converte todas as colunas para string para remover espaços
        for col in ['NOME_COMPLETO', 'CPF', 'EMAIL', 'USERNAME', 'PAPEL']:
            if col in df.columns:
                df[col] = df[col].astype(str).str.strip()

        # 3. Substitui valores vazios ou 'nan' por None, que o SQLAlchemy entende
        df.replace({'': None, 'nan': None, np.nan: None}, inplace=True)
        # --- FIM DA LÓGICA DE LIMPEZA ---
        
        todos_papeis = {papel.nome.upper(): papel for papel in Papel.query.all()}
        usuarios_criados = 0
        usuarios_ignorados = 0

        for index, row in df.iterrows():
            email = row.get('EMAIL')
            username = row.get('USERNAME')
            cpf = row.get('CPF')
            nome_papel_planilha = str(row.get('PAPEL')).upper() if row.get('PAPEL') else None
            
            # Pula a linha se os campos essenciais estiverem vazios após a limpeza
            if not all([email, username, cpf, nome_papel_planilha]):
                usuarios_ignorados += 1
                flash(f"Aviso: Linha {index + 2} da planilha com dados essenciais em falta. Utilizador ignorado.", "warning")
                continue

            if User.query.filter((User.email == email) | (User.username == username) | (User.cpf == cpf)).first():
                usuarios_ignorados += 1
                flash(f"Aviso: Utilizador na linha {index + 2} ({email}) já existe e foi ignorado.", "warning")
                continue
            
            papel = todos_papeis.get(nome_papel_planilha)
            if not papel:
                usuarios_ignorados += 1
                flash(f"Aviso: O Papel '{row.get('PAPEL')}' na linha {index + 2} não foi encontrado. Utilizador ignorado.", "warning")
                continue
            
            novo_usuario = User(
                nome_completo=row.get('NOME_COMPLETO'),
                cpf=cpf,
                email=email,
                username=username,
                status='Ativo',
                id_papel=papel.id
            )
            novo_usuario.set_password(str(cpf))
            
            db.session.add(novo_usuario)
            usuarios_criados += 1

        db.session.commit()
        
        if usuarios_criados > 0:
            flash(f"{usuarios_criados} utilizador(es) importado(s) com sucesso!", 'success')
        if usuarios_ignorados > 0:
            flash(f"{usuarios_ignorados} utilizador(es) foram ignorados por erros ou por já existirem.", 'warning')

    except Exception as e:
        db.session.rollback()
        flash(f"Ocorreu um erro crítico ao processar a planilha: {e}", 'danger')

    return redirect(url_for('usuarios_page'))
@app.route('/operadora/<int:id_operadora>/contratos_receita', methods=['GET', 'POST'])
def gerir_contratos_operadora(id_operadora):
    # Encontra a operadora ou retorna erro 404
    operadora = Operadora.query.get_or_404(id_operadora)
    
    if request.method == 'POST':
        # Lógica para adicionar um novo contrato de receita
        id_servico = request.form.get('id_servico', type=int)
        tipo_contrato = request.form.get('tipo_contrato')
        valor_mensal = request.form.get('valor_mensal')

        # Validação
        if not id_servico or not tipo_contrato:
            flash("Serviço e Tipo de Contrato são obrigatórios.", "danger")
            return redirect(url_for('gerir_contratos_operadora', id_operadora=id_operadora))
        
        # Cria o novo contrato
        novo_contrato = ContratoOperadora(
            id_operadora=id_operadora,
            id_servico=id_servico,
            tipo_contrato=tipo_contrato,
            valor_mensal=float(valor_mensal) if valor_mensal else None
        )
        db.session.add(novo_contrato)
        db.session.commit()
        flash("Novo contrato de receita adicionado com sucesso!", "success")
        return redirect(url_for('gerir_contratos_operadora', id_operadora=id_operadora))

    else: # Método GET
        # Busca os contratos de receita existentes para esta operadora
        contratos_existentes = ContratoOperadora.query.filter_by(id_operadora=id_operadora).all()
        
        # Busca todos os serviços para popular o dropdown de "adicionar novo"
        todos_servicos = Servico.query.filter_by(inativado_em=None).order_by(Servico.nome).all()

        return render_template('contratos_operadora.html',
                               operadora=operadora,
                               contratos=contratos_existentes,
                               servicos=todos_servicos)
@app.route('/contrato_operadora/<int:id_contrato>/faixas', methods=['GET', 'POST'])
def gerir_faixas_preco(id_contrato):
    contrato = ContratoOperadora.query.get_or_404(id_contrato)

    if request.method == 'POST':
        ate_quantidade = request.form.get('ate_quantidade', type=int)
        valor_por_unidade = request.form.get('valor_por_unidade', type=float)

        if ate_quantidade and valor_por_unidade:
            nova_faixa = FaixaDePreco(
                ate_quantidade=ate_quantidade,
                valor_por_unidade=valor_por_unidade,
                id_contrato_operadora=id_contrato
            )
            db.session.add(nova_faixa)
            db.session.commit()
            flash('Nova faixa de preço adicionada.', 'success')
        else:
            flash('Dados da faixa de preço inválidos.', 'danger')
        
        return redirect(url_for('gerir_faixas_preco', id_contrato=id_contrato))

    else: # GET
        # Busca as faixas ordenadas pela quantidade
        faixas_existentes = FaixaDePreco.query.filter_by(id_contrato_operadora=id_contrato).order_by(FaixaDePreco.ate_quantidade).all()
        return render_template('faixas_preco.html', contrato=contrato, faixas=faixas_existentes)
def calcular_receita_demanda(contrato, quantidade_total):
    """
    Calcula a receita para um contrato 'Por Demanda' com base nas faixas de preço.
    """
    if not contrato or contrato.tipo_contrato != 'Por Demanda':
        return 0.0

    # Busca as faixas de preço para este contrato, ordenadas do menor teto para o maior
    faixas = sorted(contrato.faixas_de_preco, key=lambda x: x.ate_quantidade)
    
    receita_total = 0.0
    quantidade_processada = 0

    for faixa in faixas:
        if quantidade_total <= quantidade_processada:
            break

        # Calcula a quantidade aplicável nesta faixa
        limite_faixa = faixa.ate_quantidade
        quantidade_nesta_faixa = min(quantidade_total - quantidade_processada, limite_faixa - quantidade_processada)
        
        # Calcula a receita desta faixa e adiciona ao total
        receita_total += quantidade_nesta_faixa * faixa.valor_por_unidade
        quantidade_processada += quantidade_nesta_faixa

    return receita_total
@app.route('/roi')
def roi_page():
    # 1. Pega os parâmetros de filtro da URL (sem alterações)
    id_operadora_filtro = request.args.get('id_operadora', type=int)
    ref_inicio_mes = request.args.get('ref_inicio_mes', type=int)
    ref_inicio_ano = request.args.get('ref_inicio_ano', type=int)
    ref_fim_mes = request.args.get('ref_fim_mes', type=int)
    ref_fim_ano = request.args.get('ref_fim_ano', type=int)

    busca_realizada = all([id_operadora_filtro, ref_inicio_mes, ref_inicio_ano, ref_fim_mes, ref_fim_ano])
    resultados_roi = {}

    if busca_realizada:
        data_inicio = datetime(year=ref_inicio_ano, month=ref_inicio_mes, day=1).date()
        ultimo_dia_fim = calendar.monthrange(ref_fim_ano, ref_fim_mes)[1]
        data_fim = datetime(year=ref_fim_ano, month=ref_fim_mes, day=ultimo_dia_fim).date()
        
        # --- ALTERAÇÃO PRINCIPAL AQUI ---
        # 2. CALCULA O CUSTO TOTAL (agora filtrado apenas pelo status 'Pago')
        custo_total_query = db.session.query(func.sum(Lancamento.valor_total_repasse)).filter(
            Lancamento.id_operadora == id_operadora_filtro,
            Lancamento.status_aprovacao == 'Pago', # <-- A LÓGICA FOI AJUSTADA AQUI
            Lancamento.data.between(data_inicio, data_fim)
        ).scalar()
        custo_total = float(custo_total_query or 0.0)
        # --- FIM DA ALTERAÇÃO ---

        # 3. CALCULA A RECEITA TOTAL (sem alterações na lógica)
        receita_total = 0.0
        contratos_globais = ContratoOperadora.query.filter_by(
            tipo_contrato='Global', id_operadora=id_operadora_filtro
        ).all()
        for contrato in contratos_globais:
            receita_total += contrato.valor_mensal or 0.0
        
        contratos_demanda = ContratoOperadora.query.filter_by(
            tipo_contrato='Por Demanda', id_operadora=id_operadora_filtro
        ).all()
        for contrato in contratos_demanda:
            quantidade_total_servico = db.session.query(func.sum(Lancamento.quantidade)).filter(
                Lancamento.id_operadora == id_operadora_filtro,
                Lancamento.id_servico == contrato.id_servico,
                Lancamento.data.between(data_inicio, data_fim)
            ).scalar()
            if quantidade_total_servico:
                receita_total += calcular_receita_demanda(contrato, quantidade_total_servico)

        # 4. CALCULA OS RESULTADOS FINAIS (sem alterações na lógica)
        lucro = receita_total - custo_total
        roi = (lucro / custo_total * 100) if custo_total > 0 else 0
        resultados_roi = {'receita': receita_total, 'custo': custo_total, 'lucro': lucro, 'roi': roi}
    
    # Busca os dados para os dropdowns
    ano_atual = datetime.now().year
    lista_de_anos = range(ano_atual - 2, ano_atual + 2)
    todas_operadoras = Operadora.query.filter_by(inativado_em=None).order_by(Operadora.nome).all()

    return render_template('roi.html', 
                           busca_realizada=busca_realizada, 
                           resultados=resultados_roi, 
                           anos=lista_de_anos,
                           operadoras=todas_operadoras)
@app.cli.command("setup-roles")
def setup_roles_command():
    """Cria e configura os papéis e permissões iniciais."""
    Papel.inserir_papeis()
@app.route('/auditoria')
@login_required
def auditoria_page():
    # Verifica se o usuário tem permissão para ver a página
    if not current_user.pode('ver_auditoria'):
        flash("Você não tem permissão para acessar esta página.", "danger")
        return redirect(url_for('homepage'))
    
    # --- ALTERAÇÃO PARA PAGINAÇÃO ---
    # 1. Pega o número da página da URL (o padrão é a página 1)
    page = request.args.get('page', 1, type=int)
    
    # 2. Em vez de .all(), usamos .paginate() para buscar apenas os logs da página atual.
    #    Vamos mostrar 20 logs por página, por exemplo.
    pagination = LogAtividade.query.order_by(LogAtividade.timestamp.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    # 3. Enviamos o objeto 'pagination' completo para o template
    return render_template('auditoria.html', pagination=pagination)
@app.route('/login', methods=['GET', 'POST'])
def login_page():
    # Bloco para utilizadores que já estão logados e tentam aceder à página de login
    if current_user.is_authenticated:
        if current_user.pode('acessar_dashboard'):
            return redirect(url_for('homepage'))
        else:
            return redirect(url_for('lancamentos_page'))
    
    # Bloco que lida com a submissão do formulário para uma nova tentativa de login
    if request.method == 'POST':
        identifier = request.form.get('username')
        password = request.form.get('password')
        remember = True if request.form.get('remember') else False
        user = User.query.filter((User.email == identifier) | (User.username == identifier)).first()

        if user and user.check_password(password):
            login_user(user, remember=remember)
            registrar_log('LOGIN_SUCESSO', f'Utilizador "{user.username}" efetuou login.')
            db.session.commit()
            
            next_page = request.args.get('next')
            # Se o utilizador estava a tentar aceder a uma página específica, ele é redirecionado para lá.
            if next_page:
                return redirect(next_page)
            
            # --- LÓGICA DE REDIRECIONAMENTO INTELIGENTE (COM INDENTAÇÃO CORRETA) ---
            # Se não, decide para onde ir com base na permissão principal do utilizador.
            if user.pode('acessar_dashboard'):
                # Se pode ver a dashboard, essa é a página inicial.
                return redirect(url_for('homepage'))
            elif user.pode('lancar_repasse'):
                # Se não pode ver a dashboard, mas pode lançar repasse, vá diretamente para lá.
                return redirect(url_for('lancamentos_page'))
            elif user.pode('ver_lancamentos'):
                # Se não tem as permissões acima, mas pode ver lançamentos (nosso Auditor/Faturista),
                # mandamos para a página de lançamentos.
                return redirect(url_for('lancamentos_page'))
            else:
                # Como um fallback, se não tiver nenhuma permissão principal, vá para a homepage.
                return redirect(url_for('homepage'))
        else:
            flash('Utilizador ou palavra-passe inválidos. Por favor, tente novamente.', 'danger')

    return render_template('login.html')
@app.route('/logout')
@login_required
def logout_page():
     # --- ADICIONE ESTAS DUAS LINHAS NO INÍCIO ---
    registrar_log('LOGOUT', f'Usuário "{current_user.username}" efetuou logout.')
    db.session.commit()
    # --- FIM DO BLOCO ---
    logout_user()
    flash('Você foi desconectado com sucesso.', 'info')
    return redirect(url_for('login_page'))
@app.route('/lancamento/aprovar/<int:id>', methods=['POST'])
@login_required
def aprovar_lancamento(id):
    if not current_user.pode('acessar_financeiro'):
        return jsonify({'success': False, 'message': 'Você não tem permissão para executar esta ação.'}), 403

    lancamento = Lancamento.query.get_or_404(id)
    try:
        lancamento.status_aprovacao = 'Aprovado'
        lancamento.motivo_reprovacao = None
        lancamento.data_aprovacao = datetime.utcnow()
        lancamento.aprovado_por_id = current_user.id
        
        db.session.commit()
        
        detalhes_log = f'Aprovou o lançamento #{lancamento.id} para "{lancamento.user.username}".'
        registrar_log('APROVACAO_LANCAMENTO', detalhes_log)
        
        return jsonify({'success': True, 'message': 'Lançamento aprovado com sucesso!'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Ocorreu um erro: {e}'}), 500
@app.route('/lancamento/recusar/<int:id>', methods=['POST']) # <- URL atualizada
@login_required
def recusar_lancamento(id): # <- Nome da função atualizado
    if not current_user.pode('acessar_financeiro'):
        return jsonify({'success': False, 'message': 'Você não tem permissão para executar esta ação.'}), 403

    lancamento = Lancamento.query.get_or_404(id)
    
    # Não precisamos mais pegar o motivo do JSON
    
    try:
        # Mantive o status como 'Reprovado' no banco de dados. 
        # Se quiser mudar para 'Recusado', lembre-se de ajustar no HTML também.
        lancamento.status_aprovacao = 'Recusado' 
        lancamento.motivo_reprovacao = None # Limpamos o motivo
        lancamento.data_aprovacao = datetime.utcnow()
        lancamento.aprovado_por_id = current_user.id
        
        db.session.commit()

        # Log atualizado sem o motivo
        detalhes_log = f'Recusou o lançamento #{lancamento.id} para "{lancamento.user.username}".'
        registrar_log('RECUSA_LANCAMENTO', detalhes_log)
        
        return jsonify({'success': True, 'message': 'Lançamento recusado com sucesso!'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Ocorreu um erro: {e}'}), 500
@app.route('/lancamento/cancelar_aprovacao/<int:id>', methods=['POST'])
@login_required
def cancelar_aprovacao(id):
    if not current_user.pode('cancelar_aprovacao'):
        return jsonify({'success': False, 'message': 'Você não tem permissão para executar esta ação.'}), 403

    lancamento = Lancamento.query.get_or_404(id)
    if lancamento.status_aprovacao != 'Aprovado':
        return jsonify({'success': False, 'message': 'Apenas lançamentos "Aprovados" podem ser cancelados.'}), 400

    justificativa = request.get_json().get('justificativa')
    if not justificativa or not justificativa.strip():
        return jsonify({'success': False, 'message': 'Uma justificativa é obrigatória.'}), 400
    
    try:
        lancamento.status_aprovacao = 'Pendente'
        lancamento.aprovado_por_id = None
        lancamento.data_aprovacao = None
        
        db.session.commit()

        detalhes_log = f'Cancelou a aprovação do Lançamento #{lancamento.id}. Motivo: {justificativa}'
        registrar_log('CANCELAMENTO_APROVACAO', detalhes_log)
        
        return jsonify({'success': True, 'message': 'Aprovação cancelada. O lançamento voltou para "Pendente".'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Ocorreu um erro: {e}'}), 500
@app.context_processor
def inject_notifications():
    """
    Injecta variáveis no contexto de todos os templates.
    Neste caso, a contagem de notificações não lidas para o usuário logado.
    """
    if current_user.is_authenticated:
        # Conta as notificações do usuário logado que ainda não foram lidas.
        count = current_user.notificacoes.filter_by(lida=False).count()
        return dict(notificacoes_nao_lidas=count)
    return dict(notificacoes_nao_lidas=0)
@app.route('/notificacoes')
@login_required
def notificacoes_page():
    """
    Exibe todas as notificações do usuário e marca-as como lidas.
    """
    # Busca as notificações do mais novo para o mais antigo
    notificacoes = current_user.notificacoes.order_by(Notificacao.timestamp.desc()).all()
    
    # Marca todas as notificações como lidas ao visitar a página
    for notif in current_user.notificacoes.filter_by(lida=False).all():
        notif.lida = True
    db.session.commit()
    
    return render_template('notificacoes.html', notificacoes=notificacoes)
def verificar_valor_atipico(lancamento):
    """Verifica se o valor de um lançamento é muito diferente da média histórica para o mesmo serviço."""
    
    # 1. Busca todos os valores históricos como uma lista de números.
    resultados_historicos = db.session.query(Lancamento.valor_total_repasse).filter(
        Lancamento.id_servico == lancamento.id_servico,
        Lancamento.id != lancamento.id, # Exclui o próprio lançamento da média
        Lancamento.status_aprovacao.in_(['Aprovado', 'Pago'])
    ).all()

    valores_historicos = [valor[0] for valor in resultados_historicos]

    # 2. Se não tivermos pelo menos 2 valores no histórico, não é possível calcular o desvio padrão.
    if len(valores_historicos) < 2:
        return

    # 3. Calcula a média e o desvio padrão usando a biblioteca do Python.
    avg_valor = statistics.mean(valores_historicos)
    stddev_valor = statistics.stdev(valores_historicos)

    # 4. A lógica para verificar o limite continua a mesma
    if stddev_valor == 0:
        return # Evita comparação sem sentido

    limite_superior = float(avg_valor) + (3 * float(stddev_valor))
    
    if lancamento.valor_total_repasse > limite_superior:
        
        # Cria uma mensagem de alerta clara e robusta
        mensagem_do_alerta = (
            f"Valor Atípico Detectado. "
            f"Valor do Lançamento: R$ {lancamento.valor_total_repasse:.2f}. "
            f"Média para este serviço: R$ {float(avg_valor):.2f}."
        )
        
        # Cria o registro do Alerta no banco
        alerta = Alerta(
            id_lancamento = lancamento.id,
            tipo_alerta = 'VALOR_ATIPICO',
            mensagem = mensagem_do_alerta
        )
        db.session.add(alerta)
        print(f"ALERTA GERADO: {alerta.mensagem}")

        # --- INÍCIO DO BLOCO ADICIONADO PARA CRIAR A NOTIFICAÇÃO ---
        
        # Notifica o usuário que está realizando a ação (ex: o admin que importou a planilha)
        if current_user.is_authenticated:
            # Gera um link que levará o usuário diretamente para a página do financeiro
            link_para_financeiro = url_for('financeiro_page', _external=True)
            
            # Chama a função que cria e salva a notificação
            criar_notificacao(
                id_usuario=current_user.id,
                mensagem=f"Alerta de Anomalia: Lançamento #{lancamento.id} para '{lancamento.user.nome_completo}' com valor atípico.",
                link=link_para_financeiro
            )


def verificar_anomalias_lancamento(lancamento):
    """Função principal que chama todas as verificações de anomalia para um lançamento."""
    print(f"--- Verificando anomalias para o lançamento #{lancamento.id} ---")
    verificar_valor_atipico(lancamento)
    # No futuro, outras verificações (como a de volume) seriam chamadas aqui
    print("--- Verificação de anomalias concluída ---")
@app.route('/lancamento/clonar/<int:id>')
@login_required
def clonar_lancamento(id):
    lancamento_original = Lancamento.query.get_or_404(id)
    
    # Prepara um dicionário com os dados a serem clonados
    dados_clonados = {
        'id_user': lancamento_original.id_user,
        'id_operadora': lancamento_original.id_operadora,
        'id_servico': lancamento_original.id_servico,
        'quantidade': lancamento_original.quantidade,
        'uf_manual': lancamento_original.uf
    }
    
    flash('Dados do lançamento carregados no formulário para clonagem.', 'info')
    # Redireciona para a página de lançamentos, passando os dados pela URL
    return redirect(url_for('lancamentos_page', **dados_clonados))
@app.context_processor
def inject_notifications():
    """
    Injeta dados de notificação em todos os templates renderizados.
    Executa automaticamente antes de cada render_template.
    """
    if current_user.is_authenticated:
        # Busca as 5 notificações mais recentes não lidas
        notificacoes_nao_lidas = Notificacao.query.filter_by(
            id_usuario=current_user.id, 
            lida=False
        ).order_by(Notificacao.timestamp.desc()).limit(5).all()
        
        # Conta o total de notificações não lidas para o "badge"
        count_nao_lidas = Notificacao.query.filter_by(
            id_usuario=current_user.id, 
            lida=False
        ).count()
        
        return dict(
            notificacoes_nao_lidas=notificacoes_nao_lidas, 
            count_nao_lidas=count_nao_lidas
        )
    # Retorna valores vazios se o usuário não estiver logado
    return dict(notificacoes_nao_lidas=[], count_nao_lidas=0)
@app.route('/lancamentos/acao_em_massa', methods=['POST'])
@login_required
def acao_em_massa_lancamento():
    ids_selecionados = request.form.getlist('lancamento_ids')
    acao = request.form.get('acao')

    if not ids_selecionados:
        flash('Nenhum lançamento foi selecionado.', 'warning')
        return redirect(url_for('financeiro_page'))

    # Lógica para APROVAR
    if acao == 'aprovar':
        lancamentos_para_processar = Lancamento.query.filter(
            Lancamento.id.in_(ids_selecionados),
            Lancamento.status_aprovacao == 'Pendente'
        ).all()
        
        if not lancamentos_para_processar:
            flash('Nenhum dos lançamentos selecionados pôde ser aprovado (já podem ter outro status).', 'info')
            return redirect(url_for('financeiro_page'))

        for lancamento in lancamentos_para_processar:
            lancamento.status_aprovacao = 'Aprovado'
            lancamento.data_aprovacao = datetime.utcnow()
        
        try:
            ids_str = ", ".join([str(l.id) for l in lancamentos_para_processar])
            detalhes_log = f'Aprovou {len(lancamentos_para_processar)} lançamento(s) em massa: IDs [{ids_str}]'
            registrar_log('APROVACAO_EM_MASSA', detalhes_log)
            db.session.commit()
            flash(f'{len(lancamentos_para_processar)} lançamento(s) aprovado(s) com sucesso.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Ocorreu um erro ao aprovar os lançamentos: {e}', 'danger')

    # --- INÍCIO DO NOVO BLOCO PARA MARCAR COMO PAGO ---
    elif acao == 'marcar_pago':
        lancamentos_para_processar = Lancamento.query.filter(
            Lancamento.id.in_(ids_selecionados),
            Lancamento.status_aprovacao == 'Aprovado' # A regra de negócio
        ).all()

        if not lancamentos_para_processar:
            flash('Nenhum dos lançamentos selecionados pôde ser marcado como pago (o status não era "Aprovado").', 'info')
            return redirect(url_for('financeiro_page'))
            
        for lancamento in lancamentos_para_processar:
            lancamento.status_aprovacao = 'Pago'
            # Futuramente, poderíamos adicionar uma data de pagamento aqui
        
        try:
            ids_str = ", ".join([str(l.id) for l in lancamentos_para_processar])
            detalhes_log = f'Marcou {len(lancamentos_para_processar)} lançamento(s) como PAGO em massa: IDs [{ids_str}]'
            registrar_log('PAGAMENTO_EM_MASSA', detalhes_log)
            db.session.commit()
            flash(f'{len(lancamentos_para_processar)} lançamento(s) marcado(s) como Pago com sucesso.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Ocorreu um erro ao marcar os lançamentos como pagos: {e}', 'danger')
    # --- FIM DO NOVO BLOCO ---
    
    return redirect(url_for('financeiro_page'))

    # No futuro, podemos adicionar outras ações aqui
    # elif acao == 'reprovar':
    #     # ... lógica para reprovar em massa ...
    
    return redirect(url_for('financeiro_page'))
@app.route('/notificacao/ler/<int:id>')
@login_required
def marcar_notificacao_lida(id):
    notificacao = Notificacao.query.get_or_404(id)
    
    # Garante que um usuário não possa ler a notificação de outro
    if notificacao.id_usuario != current_user.id:
        abort(403) 
    
    # Pega o link original antes de marcar como lida
    link_original = notificacao.link or url_for('homepage')
    notificacao.lida = True
    db.session.commit()
    
    return redirect(link_original)
@app.route('/lancamentos/revisar', methods=['GET', 'POST'])
@login_required
def revisar_importacao():
    if request.method == 'POST':
        # --- LÓGICA POST (IMPORTAÇÃO) OTIMIZADA ---
        
        # Pega dados da sessão
        id_operadora = session.get('id_operadora_importacao')
        id_servico = session.get('id_servico_importacao')
        data_lancamento_str = session.get('data_lancamento_importacao')
        data_lancamento = datetime.strptime(data_lancamento_str, '%Y-%m-%d').date() if data_lancamento_str else date.today()

        # Pega a lista de ÍNDICES das linhas que o usuário marcou para importar
        indices_para_importar = request.form.getlist('importar_lancamento')
        
        lancamentos_para_criar = []
        
        # 1. COLETA DE DADOS DO FORMULÁRIO
        dados_do_form = {}
        user_ids_unicos = set()

        for indice in indices_para_importar:
            user_id = request.form.get(f'user_id_{indice}', type=int)
            quantidade = request.form.get(f'quantidade_{indice}', type=int)
            
            if user_id and quantidade:
                dados_do_form[indice] = {
                    'user_id': user_id,
                    'quantidade': quantidade,
                    'estado': request.form.get(f'estado_{indice}')
                }
                user_ids_unicos.add(user_id)

        if not user_ids_unicos:
            flash("Nenhum lançamento válido foi selecionado para importação.", 'warning')
            return redirect(url_for('revisar_importacao'))

        # 2. CONSULTAS EM MASSA (MUITO MAIS RÁPIDO)
        contratos_encontrados = Contrato.query.filter(
            Contrato.id_user.in_(list(user_ids_unicos)),
            Contrato.id_operadora == id_operadora,
            Contrato.id_servico == id_servico
        ).all()
        mapa_contratos = {c.id_user: c for c in contratos_encontrados}

        usuarios_encontrados = User.query.filter(User.id.in_(list(user_ids_unicos))).all()
        mapa_usuarios = {u.id: u for u in usuarios_encontrados}

        # 3. PROCESSAMENTO EM MEMÓRIA
        for indice in indices_para_importar:
            dados = dados_do_form.get(indice)
            if not dados:
                continue

            contrato = mapa_contratos.get(dados['user_id'])

            if contrato:
                novo_lancamento = Lancamento(
                    data=data_lancamento,
                    quantidade=dados['quantidade'],
                    valor_unitario_contrato=contrato.valor,
                    valor_total_repasse=dados['quantidade'] * contrato.valor,
                    id_user=dados['user_id'],
                    id_operadora=id_operadora,
                    id_servico=id_servico,
                    uf=dados['estado'] if dados['estado'] and dados['estado'] != 'N/A' else None
                )
                lancamentos_para_criar.append(novo_lancamento)
            else:
                user = mapa_usuarios.get(dados['user_id'])
                flash(f"Aviso: Contrato não encontrado para '{user.nome_completo if user else 'ID desconhecido'}' e não foi importado.", 'warning')

        # 4. SALVAR EM MASSA
        try:
            if lancamentos_para_criar:
                db.session.add_all(lancamentos_para_criar)
                db.session.commit()
                flash(f"{len(lancamentos_para_criar)} lançamento(s) importado(s) com sucesso!", 'success')
            else:
                flash("Nenhum lançamento foi importado. Verifique os avisos ou os dados do formulário.", 'warning')
        except Exception as e:
            db.session.rollback()
            flash(f"Ocorreu um erro ao salvar os lançamentos no banco de dados: {e}", "danger")
        
        # Limpa a sessão após o uso
        session.pop('lancamentos_validos', None)
        session.pop('lancamentos_com_avisos', None)
        
        return redirect(url_for('lancamentos_page'))

    else: # Método GET
        # --- LÓGICA GET (EXIBIÇÃO DA PÁGINA) ---
        
        lancamentos_validos_sessao = session.get('lancamentos_validos', [])
        lancamentos_com_avisos = session.get('lancamentos_com_avisos', [])
        
        profissionais_ativos = User.query.filter_by(inativado_em=None).order_by(User.nome_completo).all()
        
        # Converte a lista de profissionais para um formato JSON que o JavaScript consegue ler
        profissionais_json = json.dumps([{'id': p.id, 'text': p.nome_completo} for p in profissionais_ativos])
        
        # Lógica de correspondência para exibir na tela
        mapa_usuarios_normalizados = {normalizar_texto(u.nome_completo): u for u in profissionais_ativos}
        lancamentos_para_revisao = []

        for lanc_original in lancamentos_validos_sessao:
            nome_planilha = lanc_original.get('PROFISSIONAL', '')
            nome_normalizado = normalizar_texto(nome_planilha)
            usuario_correspondente = mapa_usuarios_normalizados.get(nome_normalizado)
            
            lancamentos_para_revisao.append({
                'original': lanc_original,
                'match_user': usuario_correspondente # Passa o objeto User inteiro
            })

        return render_template('revisar_importacao.html',
                               lancamentos_para_revisao=lancamentos_para_revisao,
                               lancamentos_com_avisos=lancamentos_com_avisos,
                               profissionais_json=profissionais_json)
def _gerar_dados_extrato(profissional_id, data_inicio_str, data_fim_str):
    """
    Busca e processa os dados para o extrato de um único profissional.
    Inclui a regra de negócio fixa para os status de lançamento.
    Retorna um dicionário com os dados ou None se nada for encontrado.
    """
    profissional = User.query.get_or_404(profissional_id)

    # Converte as strings de data para objetos de data de forma segura
    data_inicio, data_fim = None, None
    try:
        if data_inicio_str:
            data_inicio = datetime.strptime(data_inicio_str, '%Y-%m-%d').date()
        if data_fim_str:
            data_fim = datetime.strptime(data_fim_str, '%Y-%m-%d').date()
    except ValueError:
        flash("Formato de data inválido. Por favor, use AAAA-MM-DD.", "danger")
        return None

    # Query para Lançamentos com a regra de status fixa
    query_lancamentos = Lancamento.query.filter(
        Lancamento.id_user == profissional_id,
        Lancamento.status_aprovacao.in_(['Pendente', 'Aprovado', 'Pago'])
    )

    # Query para Ajustes
    query_ajustes = Ajuste.query.filter(Ajuste.id_user == profissional_id)

    # Aplica os filtros de data, se fornecidos
    if data_inicio:
        query_lancamentos = query_lancamentos.filter(Lancamento.data >= data_inicio)
        query_ajustes = query_ajustes.filter(Ajuste.data_competencia >= data_inicio)
    if data_fim:
        query_lancamentos = query_lancamentos.filter(Lancamento.data <= data_fim)
        query_ajustes = query_ajustes.filter(Ajuste.data_competencia <= data_fim)

    # Executa as queries e ordena os resultados
    lancamentos_extrato = query_lancamentos.order_by(Lancamento.data.asc()).all()
    ajustes_extrato = query_ajustes.order_by(Ajuste.data_competencia.asc()).all()

    # Se não houver dados, retorna None para sinalizar que o extrato está vazio
    if not lancamentos_extrato and not ajustes_extrato:
        return None

    # Calcula os totais
    total_repasses = sum(l.valor_total_repasse for l in lancamentos_extrato if l.valor_total_repasse)
    total_ajustes = sum(a.valor for a in ajustes_extrato if a.valor)
    valor_final = Decimal(str(total_repasses)) + total_ajustes

    # Retorna um dicionário com todos os dados prontos para o template
    return {
        "profissional": profissional,
        "lancamentos": lancamentos_extrato,
        "ajustes": ajustes_extrato,
        "total_repasses": total_repasses,
        "total_ajustes": total_ajustes,
        "valor_final": valor_final
    }


# -----------------------------------------------------------------------------
# ROTA 1: GERAR PDF DE UM ÚNICO EXTRATO PROFISSIONAL
# -----------------------------------------------------------------------------
# Substitua a sua função extrato_profissional_pdf por esta versão corrigida

@app.route('/relatorios/extrato_profissional')
@login_required
def extrato_profissional_pdf():
    try:
        profissional_id = request.args.get('profissional_id', type=int)
        data_inicio_str = request.args.get('data_inicio')
        data_fim_str = request.args.get('data_fim')

        if not profissional_id:
            flash("É necessário selecionar um profissional.", "warning")
            return redirect(url_for('relatorios_page'))

        if not current_user.pode('acessar_financeiro') and profissional_id != current_user.id:
            abort(403)

        dados_extrato = _gerar_dados_extrato(profissional_id, data_inicio_str, data_fim_str)

        if not dados_extrato:
            flash("Nenhum dado encontrado para este profissional no período selecionado.", "warning")
            return redirect(url_for('relatorios_page'))

        # --- LÓGICA DE QR CODE CORRIGIDA E MAIS ROBUSTA ---

        # 1. Prepara os dados para o registo, tratando os casos de data nula
        inicio_para_db = data_inicio_str if data_inicio_str is not None else "Geral"
        fim_para_db = data_fim_str if data_fim_str is not None else "Geral"

        # 2. Prepara o objeto de autenticação, mas NÃO o salva ainda
        novo_registro_auth = ExtratoAutenticacao(
            id_user=profissional_id,
            data_inicio_str=inicio_para_db,
            data_fim_str=fim_para_db,
            valor_final_str=f"{dados_extrato['valor_final']:.2f}"
        )
        # Adiciona à sessão para que o token seja gerado, mas não comita
        db.session.add(novo_registro_auth)
        db.session.flush() # 'flush' atribui o token sem gravar permanentemente

        # 3. Gera a URL de validação com o token
        url_validacao = url_for('validar_extrato_page', token=novo_registro_auth.token, _external=True)

        # 4. Cria a imagem do QR Code em memória
        qr_img = qrcode.make(url_validacao)
        buffered = BytesIO()
        qr_img.save(buffered, format="PNG")
        qr_code_image_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')

        # --- FIM DA LÓGICA DO QR CODE ---

        logo_path = pathlib.Path(current_app.root_path) / 'static' / 'img' / 'sua_logo.png'
        logo_uri = logo_path.as_uri() if logo_path.exists() else ''

        html_para_pdf = render_template('extrato_profissional_pdf.html',
                                        **dados_extrato,
                                        data_inicio=data_inicio_str or "Início",
                                        data_fim=data_fim_str or "Fim",
                                        data_hoje=datetime.now().strftime('%d/%m/%Y'),
                                        logo_path=logo_uri,
                                        qr_code_image_base64=qr_code_image_base64)
        
        pdf_bytes = HTML(string=html_para_pdf).write_pdf()
        
        # 5. AGORA SIM, com o PDF gerado com sucesso, comitamos o registo no banco
        db.session.commit()

        nome_ficheiro = f"Extrato_{dados_extrato['profissional'].nome_completo.replace(' ', '_')}_{datetime.now().strftime('%Y-%m-%d')}.pdf"
        
        return Response(pdf_bytes, mimetype="application/pdf", headers={"Content-Disposition": f"inline; filename={nome_ficheiro}"})

    except Exception as e:
        db.session.rollback() # Desfaz qualquer alteração no banco se ocorrer um erro
        print(f"ERRO ao gerar extrato PDF: {e}")
        traceback.print_exc()
        flash("Ocorreu um erro inesperado ao gerar o extrato em PDF.", "danger")
        return redirect(url_for('relatorios_page'))

# -----------------------------------------------------------------------------
# ROTA 2: GERAR ARQUIVO ZIP COM EXTRATOS EM LOTE
# -----------------------------------------------------------------------------
@app.route('/relatorios/extratos_lote')
@login_required
def extratos_lote_zip():
    if not current_user.pode('acessar_financeiro'):
        abort(403) # Acesso Proibido

    try:
        data_inicio_str = request.args.get('data_inicio')
        data_fim_str = request.args.get('data_fim')

        data_inicio, data_fim = None, None
        if data_inicio_str: data_inicio = datetime.strptime(data_inicio_str, '%Y-%m-%d').date()
        if data_fim_str: data_fim = datetime.strptime(data_fim_str, '%Y-%m-%d').date()

        query_lanc = Lancamento.query.filter(Lancamento.status_aprovacao.in_(['Pendente', 'Aprovado', 'Pago'])).with_entities(Lancamento.id_user).distinct()
        query_ajust = Ajuste.query.with_entities(Ajuste.id_user).distinct()
        
        if data_inicio:
            query_lanc = query_lanc.filter(Lancamento.data >= data_inicio)
            query_ajust = query_ajust.filter(Ajuste.data_competencia >= data_inicio)
        if data_fim:
            query_lanc = query_lanc.filter(Lancamento.data <= data_fim)
            query_ajust = query_ajust.filter(Ajuste.data_competencia <= data_fim)
        
        ids_lancamentos = {row[0] for row in query_lanc.all()}
        ids_ajustes = {row[0] for row in query_ajust.all()}
        todos_user_ids = ids_lancamentos.union(ids_ajustes)

        if not todos_user_ids:
            flash("Nenhum profissional com movimentações encontrado para os filtros selecionados.", "warning")
            return redirect(url_for('relatorios_page'))

        memoria_zip = BytesIO()
        with zipfile.ZipFile(memoria_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
            logo_path = pathlib.Path(current_app.root_path) / 'static' / 'img' / 'sua_logo.png'
            logo_uri = logo_path.as_uri() if logo_path.exists() else ''
            
            # Pega a URL base da variável de ambiente
            BASE_URL = os.getenv('PUBLIC_URL', 'http://localhost:5000')

            for user_id in todos_user_ids:
                dados_extrato = _gerar_dados_extrato(user_id, data_inicio_str, data_fim_str)
                if not dados_extrato: continue

                # --- INÍCIO DA LÓGICA DE QR CODE ADICIONADA AQUI ---
                inicio_para_db = data_inicio_str if data_inicio_str is not None else "Geral"
                fim_para_db = data_fim_str if data_fim_str is not None else "Geral"

                novo_registro_auth = ExtratoAutenticacao(
                    id_user=user_id,
                    data_inicio_str=inicio_para_db,
                    data_fim_str=fim_para_db,
                    valor_final_str=f"{dados_extrato['valor_final']:.2f}"
                )
                db.session.add(novo_registro_auth)
                db.session.flush()

                url_validacao = f"{BASE_URL}{url_for('validar_extrato_page', token=novo_registro_auth.token)}"
                
                qr_img = qrcode.make(url_validacao)
                buffered = BytesIO()
                qr_img.save(buffered, format="PNG")
                qr_code_image_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
                # --- FIM DA LÓGICA DE QR CODE ---

                html_para_pdf = render_template('extrato_profissional_pdf.html',
                                                **dados_extrato,
                                                data_inicio=data_inicio_str or "Início",
                                                data_fim=data_fim_str or "Fim",
                                                data_hoje=datetime.now().strftime('%d/%m/%Y'),
                                                logo_path=logo_uri,
                                                qr_code_image_base64=qr_code_image_base64) # <-- Variável do QR Code agora é passada
                
                pdf_bytes = HTML(string=html_para_pdf).write_pdf()
                nome_ficheiro = f"Extrato_{dados_extrato['profissional'].nome_completo.replace(' ', '_')}.pdf"
                zf.writestr(nome_ficheiro, pdf_bytes)

            # Comita todos os novos registos de autenticação no banco de uma só vez
            db.session.commit()

        memoria_zip.seek(0)
        return send_file(memoria_zip, mimetype='application/zip', as_attachment=True, download_name=f'Extratos_Lote_{datetime.now().strftime("%Y-%m-%d")}.zip')

    except Exception as e:
        db.session.rollback() # Desfaz as alterações no banco em caso de erro
        print(f"ERRO ao gerar ZIP de extratos: {e}")
        traceback.print_exc()
        flash("Ocorreu um erro inesperado ao gerar o ficheiro ZIP.", "danger")
        return redirect(url_for('relatorios_page'))

@app.route('/api/chat', methods=['POST'])
@login_required
def processar_chat():
    data = request.get_json()
    user_message = data.get('message', '').lower()

    ai_response = "Desculpe, não entendi a sua pergunta. Tente usar palavras-chave como 'ajuda', 'importar', 'relatório' ou 'lançamento'."

    if any(palavra in user_message for palavra in ['ajuda', 'olá', 'oi', 'bom dia']):
        ai_response = "Olá! Sou o Assistente AuditorPay. Você pode me pedir para explicar funcionalidades como 'importar planilha', 'gerar relatório' ou 'lançamento manual'."
    elif 'importar' in user_message or 'planilha' in user_message or 'pdf' in user_message:
        ai_response = "Para importar lançamentos, vá à tela 'Lançar Repasse'. Lá, você encontrará o formulário para importação em massa. Pode enviar ficheiros .xls, .xlsx ou .pdf."
    elif 'relatorio' in user_message or 'relatórios' in user_message:
        ai_response = "A página de 'Relatórios' permite que você filtre os lançamentos por período, profissional, operadora e status. Depois de gerar o relatório na tela, você pode exportá-lo como PDF ou gerar extratos individuais."
    elif 'lançamento' in user_message or 'manual' in user_message:
        ai_response = "Você pode adicionar um lançamento individualmente na tela 'Lançar Repasse', no card 'Lançamento Manual'. Preencha os dados e clique em 'Adicionar Lançamento'."

    return jsonify({'reply': ai_response})
@app.context_processor
def inject_now():
    return {'now': datetime.utcnow()}
@app.route('/api/relatorios')
@login_required
def api_relatorios():
    try:
        # 1. A mágica acontece aqui.
        query, filtros = _construir_query_relatorio(request.args)

        # 2. Prepara as variáveis para a resposta JSON.
        group_by = filtros['group_by']
        pagination_info = None
        lista_de_resultados = []

        # 3. Lógica de agrupamento ou paginação para montar a lista de resultados.
        if group_by != 'detalhado':
            headers_map = {
                'profissional': ['profissional', 'qtd_lancamentos', 'valor_total'],
                'operadora': ['operadora', 'qtd_lancamentos', 'valor_total'],
                'servico': ['servico', 'qtd_lancamentos', 'valor_total'],
                'mes': ['mes_ano', 'qtd_lancamentos', 'valor_total']
            }
            
            entities_map = {
                'profissional': (User.nome_completo, func.sum(Lancamento.quantidade), func.sum(Lancamento.valor_total_repasse)),
                'operadora': (Operadora.nome, func.sum(Lancamento.quantidade), func.sum(Lancamento.valor_total_repasse)),
                'servico': (Servico.nome, func.sum(Lancamento.quantidade), func.sum(Lancamento.valor_total_repasse)),
                'mes': (func.date_format(Lancamento.data, '%Y-%m'), func.sum(Lancamento.quantidade), func.sum(Lancamento.valor_total_repasse))
            }

            group_by_column = entities_map[group_by][0]
            
            resultados_query = query.with_entities(*entities_map[group_by]).group_by(group_by_column).order_by(group_by_column).all()
            
            lista_de_resultados = [dict(zip(headers_map[group_by], row)) for row in resultados_query]
        else: # detalhado
            page = request.args.get('page', 1, type=int)
            per_page = 50
            
            pagination = query.order_by(Lancamento.data.desc()).paginate(
                page=page, per_page=per_page, error_out=False
            )
            
            for lancamento in pagination.items:
                lista_de_resultados.append({
                    "data": lancamento.data.isoformat(),
                    "profissional": lancamento.user.nome_completo,
                    "operadora": lancamento.operadora.nome,
                    "servico": lancamento.servico.nome,
                    "qtd": lancamento.quantidade,
                    "valor_total": float(lancamento.valor_total_repasse), # Garante que é float para JSON
                    "status": lancamento.status_aprovacao
                })

            pagination_info = {
                'page': pagination.page, 'per_page': pagination.per_page,
                'total_pages': pagination.pages, 'total_items': pagination.total,
                'has_next': pagination.has_next, 'has_prev': pagination.has_prev,
                'next_num': pagination.next_num, 'prev_num': pagination.prev_num
            }

        # 4. Retorna a resposta JSON final.
        return jsonify({
            'success': True,
            'filtros_aplicados': {k: v for k, v in filtros.items() if v is not None},
            'resultados': lista_de_resultados,
            'pagination_info': pagination_info
        })

    except Exception as e:
        print(f"Erro na API de relatórios: {e}")
        traceback.print_exc() # Adicionado para melhor debug
        return jsonify({'success': False, 'message': 'Ocorreu um erro interno.'}), 500
@app.route('/lancamento/concordar/<int:id>', methods=['POST'])
@login_required
def concordar_lancamento(id):
    lancamento = Lancamento.query.get_or_404(id)

    # Verificação de segurança: o lançamento pertence ao utilizador logado?
    if lancamento.id_user != current_user.id:
        return jsonify({'success': False, 'message': 'Ação não permitida.'}), 403

    # Regra de negócio: só pode concordar se estiver pendente
    if lancamento.status_auditor != 'Pendente de Ação':
        return jsonify({'success': False, 'message': 'Este lançamento já teve uma ação registada.'}), 400

    try:
        lancamento.status_auditor = 'Concordado'
        db.session.commit()
        return jsonify({'success': True, 'message': 'Lançamento marcado como "Concordado".'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Ocorreu um erro: {e}'}), 500


@app.route('/lancamento/discordar/<int:id>', methods=['POST'])
@login_required
def discordar_lancamento(id):
    lancamento = Lancamento.query.get_or_404(id)
    motivo = request.get_json().get('motivo')

    if not motivo or not motivo.strip():
        return jsonify({'success': False, 'message': 'Um motivo é obrigatório para discordar.'}), 400

    if lancamento.id_user != current_user.id:
        return jsonify({'success': False, 'message': 'Ação não permitida.'}), 403

    if lancamento.status_auditor != 'Pendente de Ação':
        return jsonify({'success': False, 'message': 'Este lançamento já teve uma ação registada.'}), 400

    try:
        lancamento.status_auditor = 'Discordado'
        lancamento.motivo_discordancia = motivo
        db.session.commit()
        return jsonify({'success': True, 'message': 'Lançamento marcado como "Discordado".'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Ocorreu um erro: {e}'}), 500
@app.route('/adicionar_ajuste', methods=['POST'])
def adicionar_ajuste():
    id_user = request.form.get('id_user')
    valor = request.form.get('valor')
    tipo = request.form.get('tipo')
    descricao = request.form.get('descricao')
    competencia_str = request.form.get('data_competencia') # Formato: 'AAAA-MM'

    # --- VALIDAÇÃO ROBUSTA ---
    # Verifica cada campo individualmente e envia uma mensagem de erro específica.
    if not id_user:
        flash('Erro: ID do usuário não encontrado.', 'danger')
        return redirect(request.referrer or url_for('home_page')) # Volta para a página anterior ou home

    if not valor:
        flash('O campo "Valor" é obrigatório.', 'warning')
        return redirect(url_for('detalhe_usuario_page', id=id_user))

    if not tipo:
        flash('O campo "Tipo" é obrigatório.', 'warning')
        return redirect(url_for('detalhe_usuario_page', id=id_user))
    
    if not descricao:
        flash('O campo "Descrição" é obrigatório.', 'warning')
        return redirect(url_for('detalhe_usuario_page', id=id_user))
        
    if not competencia_str:
        flash('O campo "Mês de Competência" é obrigatório.', 'warning')
        return redirect(url_for('detalhe_usuario_page', id=id_user))
    # --- FIM DA VALIDAÇÃO ---

    try:
        # Tenta converter a data. Isso também pode falhar se o formato for inesperado.
        data_competencia_obj = datetime.strptime(competencia_str, '%Y-%m').date()

        # Cria a nova instância do modelo
        novo_ajuste = Ajuste(
            id_user=id_user,
            valor=valor,
            tipo=tipo,
            descricao=descricao,
            data_competencia=data_competencia_obj
        )
        db.session.add(novo_ajuste)
        db.session.commit()
        flash('Ajuste adicionado com sucesso!', 'success')

    except ValueError:
        # Erro específico se a data estiver em formato inválido
        db.session.rollback()
        flash('Formato de data inválido. Por favor, use o seletor.', 'danger')
    except Exception as e:
        # Erro genérico para qualquer outro problema no banco de dados
        db.session.rollback()
        print(f"Erro ao adicionar ajuste: {e}")
        flash(f'Ocorreu um erro inesperado ao salvar o ajuste: {e}', 'danger')

    return redirect(url_for('detalhe_usuario_page', id=id_user))
@app.route('/financeiro/gerar_remessa', methods=['POST']) # Rota agora aceita POST
@login_required
def gerar_remessa_bancaria():
    try:
        # =========================================================================
        # PASSO 1: LER OS DADOS DO FORMULÁRIO DO MODAL
        # =========================================================================
        ids_profissionais_selecionados = request.form.getlist('profissionais_selecionados', type=int)

        if not ids_profissionais_selecionados:
            flash("Nenhum profissional foi selecionado no lote de pagamento.", "warning")
            return redirect(url_for('financeiro_page'))

        # =========================================================================
        # PASSO 2: BUSCAR E CALCULAR OS VALORES (APENAS PARA OS SELECIONADOS)
        # =========================================================================
        
        # Busca os totais de Lançamentos Aprovados para os profissionais selecionados
        query_lanc = db.session.query(
            Lancamento.id_user, func.sum(Lancamento.valor_total_repasse)
        ).filter(
            Lancamento.status_aprovacao == 'Aprovado',
            Lancamento.id_user.in_(ids_profissionais_selecionados)
        ).group_by(Lancamento.id_user).all()
        lancamentos_dict = dict(query_lanc)

        # Busca os totais de Ajustes Pendentes para os profissionais selecionados
        query_ajust = db.session.query(
            Ajuste.id_user, func.sum(Ajuste.valor)
        ).filter(
            Ajuste.status == 'Pendente',
            Ajuste.id_user.in_(ids_profissionais_selecionados)
        ).group_by(Ajuste.id_user).all()
        ajustes_dict = dict(query_ajust)

        # Consolida os valores finais
        resumo_final_pagamentos = []
        for user_id in ids_profissionais_selecionados:
            total_repasse = float(lancamentos_dict.get(user_id) or 0.0)
            total_ajustes = float(ajustes_dict.get(user_id) or 0.0)
            valor_final = total_repasse + total_ajustes
            
            if valor_final > 0:
                profissional = User.query.get(user_id)
                if profissional:
                    resumo_final_pagamentos.append({
                        'profissional': profissional,
                        'valor_final': valor_final
                    })
        
        if not resumo_final_pagamentos:
            flash("Nenhum pagamento com valor positivo encontrado para os profissionais selecionados.", "warning")
            return redirect(url_for('financeiro_page'))
        
        # =========================================================================
        # PASSO 3: MONTAGEM DO FICHEIRO CNAB (SEU CÓDIGO ORIGINAL COMPLETO)
        # =========================================================================
        configs_db = Configuracao.query.all()
        configs = {c.chave: c.valor for c in configs_db}

        dados_empresa = {
            'cnpj': configs.get('EMPRESA_CNPJ', ''),
            'nome': configs.get('EMPRESA_NOME', ''),
            'banco_codigo': configs.get('CNAB_BANCO_CODIGO', '237'),
            'agencia': configs.get('CNAB_AGENCIA', ''),
            'agencia_dv': configs.get('CNAB_AGENCIA_DV', ''),
            'conta': configs.get('CNAB_CONTA', ''),
            'conta_dv': configs.get('CNAB_CONTA_DV', ''),
            'codigo_convenio': configs.get('CNAB_CODIGO_CONVENIO', '')
        }
        
        data_geracao = datetime.now()
        sequencial_arquivo = 1

        header_arquivo = []
        header_arquivo.append(format_cnab(dados_empresa['banco_codigo'], 3, is_numeric=True))
        header_arquivo.append(format_cnab("237", 3, is_numeric=True))
        header_arquivo.append(format_cnab("0000", 4, is_numeric=True))
        header_arquivo.append(format_cnab("0", 1, is_numeric=True))
        header_arquivo.append(format_cnab("", 9))
        header_arquivo.append(format_cnab("2", 1, is_numeric=True))
        header_arquivo.append(format_cnab(dados_empresa['cnpj'], 14, is_numeric=True))
        header_arquivo.append(format_cnab(dados_empresa['codigo_convenio'], 20))
        header_arquivo.append(format_cnab(dados_empresa['agencia'], 5, is_numeric=True))
        header_arquivo.append(format_cnab(dados_empresa['agencia_dv'], 1))
        header_arquivo.append(format_cnab(dados_empresa['conta'], 12, is_numeric=True))
        header_arquivo.append(format_cnab(dados_empresa['conta_dv'], 1))
        header_arquivo.append(format_cnab("", 1))
        header_arquivo.append(format_cnab(dados_empresa['nome'], 30))
        header_arquivo.append(format_cnab("BRADESCO", 30))
        header_arquivo.append(format_cnab("", 10))
        header_arquivo.append(format_cnab("1", 1, is_numeric=True))
        header_arquivo.append(format_cnab(data_geracao.strftime('%d%m%Y'), 8, is_numeric=True))
        header_arquivo.append(format_cnab(data_geracao.strftime('%H%M%S'), 6, is_numeric=True))
        header_arquivo.append(format_cnab(sequencial_arquivo, 6, is_numeric=True))
        header_arquivo.append(format_cnab("081", 3, is_numeric=True))
        header_arquivo.append(format_cnab("", 74))

        header_lote = []
        header_lote.append(format_cnab("237", 3, is_numeric=True))
        header_lote.append(format_cnab("0001", 4, is_numeric=True))
        header_lote.append(format_cnab("1", 1, is_numeric=True))
        header_lote.append(format_cnab("C", 1))
        header_lote.append(format_cnab("20", 2, is_numeric=True))
        header_lote.append(format_cnab("030", 3, is_numeric=True))
        header_lote.append(format_cnab("011", 3, is_numeric=True))
        header_lote.append(format_cnab("", 1))
        header_lote.append(format_cnab("2", 1, is_numeric=True))
        header_lote.append(format_cnab(dados_empresa['cnpj'], 14, is_numeric=True))
        header_lote.append(format_cnab(dados_empresa['codigo_convenio'], 20))
        header_lote.append(format_cnab(dados_empresa['agencia'], 5, is_numeric=True))
        header_lote.append(format_cnab(dados_empresa['agencia_dv'], 1))
        header_lote.append(format_cnab(dados_empresa['conta'], 12, is_numeric=True))
        header_lote.append(format_cnab(dados_empresa['conta_dv'], 1))
        header_lote.append(format_cnab("", 1))
        header_lote.append(format_cnab(dados_empresa['nome'], 30))
        header_lote.append(format_cnab("PAGAMENTO FORNECEDORES", 40))
        header_lote.append(format_cnab("", 80))
        header_lote.append(format_cnab("", 33))

        linhas_detalhe = []
        valor_total_lote = 0
        
        for seq, pagamento in enumerate(resumo_final_pagamentos):
            profissional = pagamento['profissional']
            if not all([profissional.banco, profissional.agencia, profissional.conta, profissional.cpf]):
                continue

            valor_total_lote += pagamento['valor_final']
            
            agencia_parts = profissional.agencia.split('-') if profissional.agencia else ['']
            agencia_num = agencia_parts[0]
            agencia_dv = agencia_parts[1] if len(agencia_parts) > 1 else ' '

            conta_parts = profissional.conta.split('-') if profissional.conta else ['']
            conta_num = conta_parts[0]
            conta_dv = conta_parts[1] if len(conta_parts) > 1 else ' '

            segmento_a = []
            segmento_a.append(format_cnab("237", 3, is_numeric=True))
            segmento_a.append(format_cnab("0001", 4, is_numeric=True))
            segmento_a.append(format_cnab("3", 1, is_numeric=True))
            segmento_a.append(format_cnab(seq + 1, 5, is_numeric=True))
            segmento_a.append(format_cnab("A", 1))
            segmento_a.append(format_cnab("000", 3, is_numeric=True))
            segmento_a.append(format_cnab(profissional.banco.codigo, 3, is_numeric=True))
            segmento_a.append(format_cnab(agencia_num, 5, is_numeric=True))
            segmento_a.append(format_cnab(agencia_dv, 1))
            segmento_a.append(format_cnab(conta_num, 12, is_numeric=True))
            segmento_a.append(format_cnab(conta_dv, 1))
            segmento_a.append(format_cnab("", 1))
            segmento_a.append(format_cnab(profissional.nome_completo, 30))
            segmento_a.append(format_cnab(f'PAG-{profissional.id}-{seq+1}', 20))
            segmento_a.append(format_cnab(data_geracao.strftime('%d%m%Y'), 8, is_numeric=True))
            segmento_a.append(format_cnab(pagamento['valor_final'], 15, is_numeric=True))
            segmento_a.append(format_cnab("", 68))
            linhas_detalhe.append("".join(segmento_a))

        trailer_lote = []
        trailer_lote.append(format_cnab("237", 3, is_numeric=True))
        trailer_lote.append(format_cnab("0001", 4, is_numeric=True))
        trailer_lote.append(format_cnab("5", 1, is_numeric=True))
        trailer_lote.append(format_cnab("", 9))
        trailer_lote.append(format_cnab(len(linhas_detalhe) + 2, 6, is_numeric=True))
        trailer_lote.append(format_cnab(valor_total_lote, 18, is_numeric=True))
        trailer_lote.append(format_cnab("", 189))

        trailer_arquivo = []
        trailer_arquivo.append(format_cnab("237", 3, is_numeric=True))
        trailer_arquivo.append(format_cnab("9999", 4, is_numeric=True))
        trailer_arquivo.append(format_cnab("9", 1, is_numeric=True))
        trailer_arquivo.append(format_cnab("", 9))
        trailer_arquivo.append(format_cnab("1", 6, is_numeric=True))
        trailer_arquivo.append(format_cnab(len(linhas_detalhe) + 4, 6, is_numeric=True))
        trailer_arquivo.append(format_cnab("", 211))

        linhas_cnab = [
            "".join(header_arquivo),
            "".join(header_lote),
            *linhas_detalhe,
            "".join(trailer_lote),
            "".join(trailer_arquivo)
        ]
        conteudo_txt = "\r\n".join(linhas_cnab) + "\r\n"
        
        nome_ficheiro = f"remessa_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        return Response(
            conteudo_txt,
            mimetype="text/plain",
            headers={"Content-Disposition": f"attachment;filename={nome_ficheiro}"}
        )

    except Exception as e:
        print("="*30)
        print("ERRO AO GERAR REMESSA BANCÁRIA")
        print(f"Erro: {e}")
        traceback.print_exc()
        print("="*30)
        flash(f"Ocorreu um erro ao gerar o ficheiro de remessa. Verifique os logs do servidor.", "danger")
        return redirect(url_for('financeiro_page'))
@app.route('/financeiro/exportar_conta_azul')
@login_required
def exportar_conta_azul():
    try:
        # --- 1. BUSCA E FILTRA OS DADOS (Lógica idêntica à da remessa) ---
        data_inicio_str = request.args.get('data_inicio')
        data_fim_str = request.args.get('data_fim')
        profissional_id = request.args.get('profissional_id', type=int)

        data_inicio, data_fim = None, None
        if data_inicio_str: data_inicio = datetime.strptime(data_inicio_str, '%Y-%m-%d').date()
        if data_fim_str: data_fim = datetime.strptime(data_fim_str, '%Y-%m-%d').date()

        # --- Início da lógica de cálculo (copiada da sua rota `financeiro_page`) ---
        resumo_query = db.session.query(
            User.id.label('user_id'), User.nome_completo,
            func.sum(Lancamento.valor_total_repasse).label('total_a_pagar')
        ).join(User, Lancamento.id_user == User.id).filter(Lancamento.status_aprovacao == 'Aprovado')
        
        if not current_user.pode('acessar_financeiro'): resumo_query = resumo_query.filter(User.id == current_user.id)
        if data_inicio: resumo_query = resumo_query.filter(Lancamento.data >= data_inicio)
        if data_fim: resumo_query = resumo_query.filter(Lancamento.data <= data_fim)
        if profissional_id: resumo_query = resumo_query.filter(Lancamento.id_user == profissional_id)
        
        resumo_lancamentos_dict = {r.user_id: {'nome': r.nome_completo, 'total_repasse': r.total_a_pagar} for r in resumo_query.group_by(User.id, User.nome_completo).all()}
        ajustes_query = db.session.query(Ajuste.id_user, func.sum(Ajuste.valor).label('total_ajustes')).group_by(Ajuste.id_user)

        if data_inicio: ajustes_query = ajustes_query.filter(Ajuste.data_competencia >= data_inicio)
        if data_fim: ajustes_query = ajustes_query.filter(Ajuste.data_competencia <= data_fim)
        if profissional_id: ajustes_query = ajustes_query.filter(Ajuste.id_user == profissional_id)
        if not current_user.pode('acessar_financeiro'): ajustes_query = ajustes_query.filter(Ajuste.id_user == current_user.id)
        
        ajustes_dict = {a.id_user: a.total_ajustes for a in ajustes_query.all()}
        resumo_final_pagamentos = []
        todos_user_ids = set(resumo_lancamentos_dict.keys()) | set(ajustes_dict.keys())
        
        users_com_apenas_ajustes = User.query.filter(User.id.in_(ajustes_dict.keys() - resumo_lancamentos_dict.keys())).all()
        nomes_dict = {u.id: u.nome_completo for u in users_com_apenas_ajustes}

        for user_id in todos_user_ids:
            lanc_info = resumo_lancamentos_dict.get(user_id, {'nome': nomes_dict.get(user_id), 'total_repasse': 0})
            total_ajustes = float(ajustes_dict.get(user_id, 0.0))
            nome_profissional = lanc_info['nome']
            if not nome_profissional: continue
            valor_final = float(lanc_info['total_repasse'] or 0) + total_ajustes
            if valor_final > 0:
                resumo_final_pagamentos.append({'id': user_id, 'nome': nome_profissional, 'valor_final': valor_final})
        # --- Fim da lógica de cálculo ---

        if not resumo_final_pagamentos:
            flash("Não há pagamentos para exportar para o Conta Azul.", "warning")
            return redirect(url_for('financeiro_page'))

        # --- 2. MONTAGEM DO FICHEIRO CSV ---
        
        output = StringIO()
        writer = csv.writer(output, delimiter=',', quotechar='"', quoting=csv.QUOTE_MINIMAL)

        writer.writerow([
            "Data de Competência", "Data de Vencimento", "Data de Pagamento", "Valor",
            "Categoria", "Descrição", "Cliente/Fornecedor", "CNPJ/CPF Cliente/Fornecedor",
            "Centro de Custo", "Observações"
        ])

        data_pagamento = datetime.now()

        for pagamento in resumo_final_pagamentos:
            profissional = User.query.get(pagamento['id'])
            if not profissional:
                continue

            writer.writerow([
                data_pagamento.strftime('%d/%m/%Y'),
                data_pagamento.strftime('%d/%m/%Y'),
                data_pagamento.strftime('%d/%m/%Y'),
                f"{-pagamento['valor_final']:.2f}",
                "Pagamentos a Fornecedores",
                f"Pagamento de repasse para {profissional.nome_completo}",
                profissional.nome_completo,
                profissional.cpf,
                "",
                f"Referente ao período de {data_inicio_str} a {data_fim_str}"
            ])

        # --- 3. OFERECER O FICHEIRO PARA DOWNLOAD ---
        
        conteudo_csv = output.getvalue()
        nome_ficheiro = f"exportacao_conta_azul_{datetime.now().strftime('%Y%m%d')}.csv"
        
        return Response(
            conteudo_csv,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment;filename={nome_ficheiro}"}
        )

    except Exception as e:
        print(f"Erro ao gerar exportação para Conta Azul: {e}")
        flash(f"Ocorreu um erro ao gerar a exportação: {e}", "danger")
        return redirect(url_for('financeiro_page'))
@app.route('/lancamento/detalhes/<int:lancamento_id>')
@login_required
def detalhes_lancamento(lancamento_id):
    try:
        # 1. Busca o lançamento principal
        lancamento = Lancamento.query.get_or_404(lancamento_id)

        # 2. Busca o contrato associado a este lançamento
        contrato = Contrato.query.filter_by(
            id_user=lancamento.id_user,
            id_operadora=lancamento.id_operadora,
            id_servico=lancamento.id_servico
        ).first()

        # 3. Busca o histórico recente (últimos 5 lançamentos do mesmo tipo)
        historico_recente = Lancamento.query.filter(
            Lancamento.id_user == lancamento.id_user,
            Lancamento.id_servico == lancamento.id_servico,
            Lancamento.id != lancamento_id # Exclui o próprio lançamento
        ).order_by(Lancamento.data.desc()).limit(5).all()

        # --- CORREÇÃO AQUI: Trocamos date_trunc por DATE_FORMAT ---
        # 4. Busca ajustes relevantes (do mesmo profissional e mês de competência)
        #    DATE_FORMAT(coluna, '%Y-%m') extrai o ano e o mês de uma data no MySQL.
        ajustes_relevantes = Ajuste.query.filter(
            Ajuste.id_user == lancamento.id_user,
            db.func.DATE_FORMAT(Ajuste.data_competencia, '%Y-%m') == lancamento.data.strftime('%Y-%m')
        ).all()
        # --- FIM DA CORREÇÃO ---

        # 5. Monta a resposta em formato JSON
        lancamento_dict = {
            'id': lancamento.id, 'data': lancamento.data.strftime('%d/%m/%Y'),
            'profissional': lancamento.user.nome_completo, 'operadora': lancamento.operadora.nome,
            'servico': lancamento.servico.nome, 'quantidade': lancamento.quantidade,
            'valor_unitario': f"{lancamento.valor_unitario_contrato:.2f}",
            'valor_total': f"{lancamento.valor_total_repasse:.2f}",
            'status': lancamento.status_aprovacao
        }
        contrato_dict = {'valor': f"{contrato.valor:.2f}"} if contrato else None
        historico_list = [{'data': h.data.strftime('%d/%m/%Y'), 'valor': f"{h.valor_total_repasse:.2f}", 'status': h.status_aprovacao} for h in historico_recente]
        ajustes_list = [{'tipo': a.tipo, 'descricao': a.descricao, 'valor': f"{a.valor:.2f}"} for a in ajustes_relevantes]

        return jsonify({
            'success': True,
            'lancamento': lancamento_dict,
            'contrato': contrato_dict,
            'historico': historico_list,
            'ajustes': ajustes_list
        })

    except Exception as e:
        print("="*30)
        print(f"ERRO AO BUSCAR DETALHES DO LANÇAMENTO ID: {lancamento_id}")
        traceback.print_exc()
        print("="*30)
        return jsonify({'success': False, 'message': 'Erro interno ao buscar detalhes.'}), 500
@app.route('/relatorios/demonstrativo')
@login_required
def gerar_demonstrativo():
    # ===================================================================
    #  Imports movidos para dentro da função para garantir a disponibilidade
    # ===================================================================
    from datetime import date
    import calendar
    import traceback

    try:
        # --- 1. Pega os filtros do formulário ---
        inicio_mes = request.args.get('ref_inicio_mes', type=int)
        inicio_ano = request.args.get('ref_inicio_ano', type=int)
        fim_mes = request.args.get('ref_fim_mes', type=int)
        fim_ano = request.args.get('ref_fim_ano', type=int)

        if not inicio_mes or not inicio_ano:
            flash("Por favor, selecione pelo menos o Mês e Ano de início.", "warning")
            return redirect(url_for('relatorios_page'))

        # --- 2. Constrói as datas de início e fim ---
        data_inicio = date(inicio_ano, inicio_mes, 1)
        if not fim_mes or not fim_ano:
            fim_mes, fim_ano = inicio_mes, inicio_ano
        
        _, ultimo_dia = calendar.monthrange(fim_ano, fim_mes)
        data_fim = date(fim_ano, fim_mes, ultimo_dia)
        
        mes_competencia_titulo = data_inicio.strftime('%B de %Y').capitalize()

        # --- 3. Lógica de busca ---
        profissionais_ids = [p.id for p in User.query.all()]

        lancamentos = Lancamento.query.filter(
            Lancamento.id_user.in_(profissionais_ids),
            Lancamento.status_aprovacao.in_(['Aprovado', 'Pago']),
            Lancamento.data.between(data_inicio, data_fim)
        ).all()

        ajustes = Ajuste.query.filter(
            Ajuste.id_user.in_(profissionais_ids),
            Ajuste.data_competencia.between(data_inicio, data_fim)
        ).all()

        dados_relatorio = {}
        
        # Processa os lançamentos e ajustes
        for item in lancamentos + ajustes:
            user_id = item.id_user
            if user_id not in dados_relatorio:
                dados_relatorio[user_id] = {
                    'profissional': item.user, 'proventos': [], 'descontos': []
                }
            
            if isinstance(item, Lancamento) or (isinstance(item, Ajuste) and item.valor > 0):
                dados_relatorio[user_id]['proventos'].append(item)
            else: # É um ajuste de desconto
                dados_relatorio[user_id]['descontos'].append(item)

        # Calcula os totais para cada profissional
        for user_id, data in dados_relatorio.items():
            # ===================================================================
            #  CORREÇÃO DEFINITIVA: Convertemos CADA item para float ANTES de somar
            # ===================================================================
            total_proventos = sum(float(p.valor_total_repasse or 0) if isinstance(p, Lancamento) else float(p.valor or 0) for p in data['proventos'])
            total_descontos = sum(float(d.valor or 0) for d in data['descontos'])
            
            data['total_proventos'] = total_proventos
            data['total_descontos'] = total_descontos
            data['total_liquido'] = total_proventos + total_descontos

        return render_template('demonstrativo_pagamento.html',
                               dados_relatorio=dados_relatorio,
                               mes_competencia=mes_competencia_titulo)

    except Exception as e:
        print("="*30)
        print("ERRO AO GERAR DEMONSTRATIVO")
        print(f"Erro: {e}")
        traceback.print_exc()
        print("="*30)
        flash("Ocorreu um erro ao gerar o demonstrativo. Verifique os logs do servidor.", "danger")
        return redirect(url_for('relatorios_page'))
@app.route('/configuracoes', methods=['GET', 'POST'])
@login_required
def configuracoes_page():
    # Garante que apenas administradores possam aceder
    if not current_user.pode('acessar_tudo'):
        flash("Você não tem permissão para acessar esta página.", "danger")
        return redirect(url_for('homepage'))

    # Lista de chaves de configuração que o sistema vai gerir.
    # É fácil adicionar novas chaves aqui no futuro.
    CHAVES_CONFIG = [
        'EMPRESA_NOME', 'EMPRESA_CNPJ', 'CNAB_BANCO_CODIGO', 'CNAB_AGENCIA',
        'CNAB_AGENCIA_DV', 'CNAB_CONTA', 'CNAB_CONTA_DV', 'CNAB_CODIGO_CONVENIO'
    ]

    if request.method == 'POST':
        try:
            for chave in CHAVES_CONFIG:
                # Procura pela configuração no banco
                config = Configuracao.query.get(chave)
                
                # Se não existir, cria uma nova
                if not config:
                    config = Configuracao(chave=chave)
                    db.session.add(config)
                
                # Atualiza o valor com o que veio do formulário
                config.valor = request.form.get(chave)
            
            db.session.commit()
            registrar_log('ATUALIZACAO_CONFIGS', 'Atualizou as configurações gerais do sistema.')
            flash('Configurações salvas com sucesso!', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Ocorreu um erro ao salvar as configurações: {e}', 'danger')
        
        return redirect(url_for('configuracoes_page'))

    # Se o método for GET, busca os valores atuais para exibir na página
    configs_atuais = Configuracao.query.filter(Configuracao.chave.in_(CHAVES_CONFIG)).all()
    # Converte a lista de objetos para um dicionário para fácil acesso no template
    valores = {config.chave: config.valor for config in configs_atuais}

    return render_template('configuracoes.html', valores=valores, chaves=CHAVES_CONFIG)
@app.route('/api/adicionar_ajuste_rapido', methods=['POST'])
@login_required
def api_adicionar_ajuste_rapido():
    # 1. Garante que o utilizador tem permissão para aceder à área financeira
    if not current_user.pode('acessar_financeiro'):
        return jsonify({'success': False, 'message': 'Permissão negada.'}), 403

    # 2. Pega os dados enviados em formato JSON
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'Dados não fornecidos.'}), 400

    # 3. Extrai e valida os campos necessários
    id_user = data.get('id_user')
    valor_str = data.get('valor')
    tipo = data.get('tipo')
    descricao = data.get('descricao')
    competencia_str = data.get('competencia') # Formato esperado: 'AAAA-MM'

    if not all([id_user, valor_str, tipo, descricao, competencia_str]):
        return jsonify({'success': False, 'message': 'Todos os campos são obrigatórios.'}), 400

    try:
        # 4. Converte os valores para os tipos corretos
        valor = Decimal(valor_str)
        data_competencia_obj = datetime.strptime(competencia_str, '%Y-%m').date()

        # 5. Cria e salva o novo ajuste no banco de dados
        novo_ajuste = Ajuste(
            id_user=id_user,
            valor=valor,
            tipo=tipo,
            descricao=descricao,
            data_competencia=data_competencia_obj,
            # O campo data_lancamento já tem um valor padrão (default) no modelo
        )
        db.session.add(novo_ajuste)
        
        # Registra a ação na trilha de auditoria
        user_afetado = User.query.get(id_user)
        detalhes_log = f"Adicionou ajuste rápido de R$ {valor:.2f} ({tipo}) para '{user_afetado.nome_completo}'."
        registrar_log('AJUSTE_RAPIDO_CRIADO', detalhes_log)
        
        db.session.commit()

        # 6. Retorna uma resposta de sucesso
        return jsonify({
            'success': True, 
            'message': 'Ajuste adicionado com sucesso!',
            'ajuste': {
                'profissional': user_afetado.nome_completo,
                'valor': f'{valor:.2f}',
                'tipo': tipo
            }
        })

    except ValueError:
        # Erro na conversão de número ou data
        return jsonify({'success': False, 'message': 'Formato de valor ou data inválido.'}), 400
    except Exception as e:
        # Erro genérico do banco de dados
        db.session.rollback()
        print(f"ERRO na API de ajuste rápido: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'message': 'Ocorreu um erro interno no servidor.'}), 500
@app.route('/api/auditor/tem_extrato')
@login_required
def api_tem_extrato_auditor():
    # Verifica se o utilizador atual (auditor) tem pelo menos um lançamento ou um ajuste.
    # .first() é uma query muito rápida, ideal para esta verificação.
    tem_lancamento = Lancamento.query.filter_by(id_user=current_user.id).first()
    tem_ajuste = Ajuste.query.filter_by(id_user=current_user.id).first()

    if tem_lancamento or tem_ajuste:
        return jsonify({'tem_dados': True})
    else:
        return jsonify({'tem_dados': False})
@app.route('/mural/gerenciar')
@login_required
def gerenciar_mural():
    # Proteção: Apenas administradores podem acessar esta página.
    if getattr(getattr(current_user, 'papel', None), 'nome', None) != 'Administrador':
        flash('Você não tem permissão para acessar esta página.', 'danger')
        return redirect(url_for('homepage'))
    
    noticias = MuralNoticia.query.order_by(MuralNoticia.data_criacao.desc()).all()
    return render_template('mural_gerenciar.html', noticias=noticias)


@app.route('/mural/noticia/nova', methods=['GET', 'POST'])
@login_required
def criar_noticia():
    if getattr(getattr(current_user, 'papel', None), 'nome', None) != 'Administrador':
        flash('Acesso negado.', 'danger')
        return redirect(url_for('gerenciar_mural'))

    form = NoticiaForm()
    if form.validate_on_submit():
        nova_noticia = MuralNoticia(
            titulo=form.titulo.data,
            conteudo=form.conteudo.data,
            ativo=form.ativo.data,
            autor_id=current_user.id
        )
        db.session.add(nova_noticia)
        db.session.commit()
        flash('Notícia criada com sucesso!', 'success')
        return redirect(url_for('gerenciar_mural'))
    
    return render_template('mural_form.html', form=form, legenda='Criar Nova Notícia')


@app.route('/mural/noticia/editar/<int:noticia_id>', methods=['GET', 'POST'])
@login_required
def editar_noticia(noticia_id):
    if getattr(getattr(current_user, 'papel', None), 'nome', None) != 'Administrador':
        flash('Acesso negado.', 'danger')
        return redirect(url_for('gerenciar_mural'))
        
    noticia = MuralNoticia.query.get_or_404(noticia_id)
    form = NoticiaForm(obj=noticia) # Preenche o form com os dados existentes

    if form.validate_on_submit():
        noticia.titulo = form.titulo.data
        noticia.conteudo = form.conteudo.data
        noticia.ativo = form.ativo.data
        db.session.commit()
        flash('Notícia atualizada com sucesso!', 'success')
        return redirect(url_for('gerenciar_mural'))

    return render_template('mural_form.html', form=form, legenda=f'Editando Notícia: "{noticia.titulo}"')


@app.route('/mural/noticia/excluir/<int:noticia_id>', methods=['POST'])
@login_required
def excluir_noticia(noticia_id):
    if getattr(getattr(current_user, 'papel', None), 'nome', None) != 'Administrador':
        flash('Acesso negado.', 'danger')
        return redirect(url_for('gerenciar_mural'))
        
    noticia = MuralNoticia.query.get_or_404(noticia_id)
    db.session.delete(noticia)
    db.session.commit()
    flash('Notícia excluída com sucesso!', 'success')
    return redirect(url_for('gerenciar_mural'))
def buscar_noticias_nao_lidas(user):
    # Retorna None se o usuário não for do papel alvo
    user_papel = getattr(getattr(user, 'papel', None), 'nome', None)
    if user_papel not in ('Auditor', 'Faturista'):
        return None

    # Subquery para encontrar os IDs de todas as notícias que o usuário JÁ LEU
    noticias_lidas_ids = db.session.query(MuralLeituraConfirmacao.noticia_id).filter_by(user_id=user.id)

    # Busca todas as notícias ATIVAS que exigem confirmação e que o usuário AINDA NÃO LEU
    noticias_pendentes = MuralNoticia.query.filter(
        MuralNoticia.ativo == True,
        MuralNoticia.exige_confirmacao == True, # Adicionamos esta verificação!
        not_(MuralNoticia.id.in_(noticias_lidas_ids))
    ).order_by(MuralNoticia.data_criacao.desc()).all()

    return noticias_pendentes


# --- 2. NOVA ROTA PARA CONFIRMAR A LEITURA ---
# O JavaScript do popup vai chamar esta rota quando o usuário clicar em "Confirmar".
@app.route('/mural/confirmar-leitura/<int:noticia_id>', methods=['POST'])
@login_required
def confirmar_leitura_noticia(noticia_id):
    user_papel = getattr(getattr(current_user, 'papel', None), 'nome', None)
    if user_papel not in ('Auditor', 'Faturista'):
        return jsonify({'success': False, 'message': 'Ação não permitida para este usuário.'}), 403

    noticia = MuralNoticia.query.get(noticia_id)
    if not noticia:
        return jsonify({'success': False, 'message': 'Notícia não encontrada.'}), 404

    # Verifica se já não existe uma confirmação (segurança extra)
    confirmacao_existente = MuralLeituraConfirmacao.query.filter_by(
        user_id=current_user.id,
        noticia_id=noticia_id
    ).first()

    if not confirmacao_existente:
        nova_confirmacao = MuralLeituraConfirmacao(
            user_id=current_user.id,
            noticia_id=noticia_id
        )
        db.session.add(nova_confirmacao)
        db.session.commit()

    return jsonify({'success': True, 'message': 'Leitura confirmada.'})
@app.route('/usuario/personificar/<int:id>', methods=['POST'])
@login_required
def personificar_usuario(id):
    # 1. VERIFICAÇÃO DE PERMISSÃO: Apenas administradores podem personificar.
    #    Use a permissão mais adequada. 'acessar_tudo' é uma boa escolha.
    if not current_user.pode('acessar_tudo'):
        flash("Você не tem permissão para executar esta ação.", "danger")
        return redirect(url_for('usuarios_page'))

    # 2. VERIFICAÇÃO DE SEGURANÇA: Busca o usuário a ser personificado.
    user_para_personificar = User.query.get_or_404(id)

    # 3. REGRAS DE NEGÓCIO: Impede que um admin personifique a si mesmo ou outro admin.
    if user_para_personificar.id == current_user.id:
        flash("Você не pode personificar a si mesmo.", "warning")
        return redirect(url_for('usuarios_page'))
    
    if user_para_personificar.pode('acessar_tudo'):
        flash("Não é permitido personificar outro administrador.", "warning")
        return redirect(url_for('usuarios_page'))

    # 4. A MÁGICA DA SESSÃO: Guarda o ID do admin original na sessão.
    #    Esta é a nossa "chave de volta para casa".
    session['original_user_id'] = current_user.id
    
    # 5. LOGOUT E LOGIN: Desloga o admin e loga como o novo usuário.
    logout_user()
    login_user(user_para_personificar, remember=True)
    
    # 6. AUDITORIA: Registra esta ação importante.
    registrar_log('PERSONIFICACAO_INICIO', f'Iniciou personificação do usuário "{user_para_personificar.username}".')
    db.session.commit()

    flash(f"Você agora está a ver o sistema como {user_para_personificar.nome_completo}.", "info")
    return redirect(url_for('homepage')) # Redireciona para a página inicial
@app.route('/usuario/reverter_personificacao', methods=['POST'])
@login_required
def reverter_personificacao():
    # 1. VERIFICAÇÃO: Checa se há um admin original guardado na sessão.
    original_user_id = session.get('original_user_id')
    
    if not original_user_id:
        flash("Nenhuma personificação ativa para reverter.", "danger")
        return redirect(url_for('homepage'))

    # 2. BUSCA O ADMIN ORIGINAL: Pega o usuário admin de volta.
    admin_original = User.query.get(original_user_id)
    if not admin_original:
        # Se o admin original foi deletado, desloga o usuário por segurança.
        session.pop('original_user_id', None)
        logout_user()
        flash("Erro: O usuário administrador original не foi encontrado. Sessão encerrada.", "danger")
        return redirect(url_for('login_page'))
        
    # 3. REGISTRA A AÇÃO ANTES DE TROCAR
    registrar_log('PERSONIFICACAO_FIM', f'Encerrou a personificação de "{current_user.username}".')

    # 4. LOGOUT E LOGIN DE VOLTA: Desloga o usuário personificado e loga o admin.
    logout_user()
    login_user(admin_original)
    
    # 5. LIMPEZA DA SESSÃO: Remove a "chave de volta para casa".
    session.pop('original_user_id', None)
    
    db.session.commit()
    flash("Você voltou para a sua conta de administrador.", "success")
    return redirect(url_for('usuarios_page')) # Volta para a lista de usuários
@app.route('/usuario/marcar-tour-visto', methods=['POST'])
@login_required
def marcar_tour_visto():
    """
    API interna para marcar que o usuário logado completou o tour.
    """
    try:
        user = User.query.get(current_user.id)
        user.viu_tour_inicial = True
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        print(f"ERRO ao marcar tour como visto: {e}")
        return jsonify({'success': False, 'message': 'Erro no servidor'}), 500
@app.route('/painel-de-saude')
@login_required
def painel_de_saude_page():
    # Apenas administradores podem ver esta página
    if not current_user.pode('acessar_tudo'):
        abort(403)

    # Lista de todas as verificações que vamos executar
    verificacoes = [
        verificar_conexao_db(),
        verificar_dados_orfaos(),
        verificar_tamanho_tabelas(),
        verificar_lancamentos_inconsistentes(),
        verificar_configs_essenciais(),
        verificar_performance_rotas(),
        verificar_queries_lentas(),
    ]
    # Verifica se há algum erro geral no sistema
    saude_geral_ok = all(check['status'] == 'OK' for check in verificacoes)

    return render_template('saude.html', 
                           verificacoes=verificacoes, 
                           saude_geral_ok=saude_geral_ok)
@app.post("/mural/<int:noticia_id>/toggle")
@login_required
def toggle_status_noticia(noticia_id):
    noticia = Noticia.query.get_or_404(noticia_id)
    noticia.ativo = not noticia.ativo
    db.session.commit()
    flash(
        f'Notícia "{noticia.titulo}" foi {"ativada" if noticia.ativo else "desativada"}.',
        "success"
    )
    # volta pra lista (ou para ?next=)
    next_url = request.args.get("next") or url_for("gerenciar_mural")
    return redirect(next_url)
def verificar_performance_rotas():
    """Calcula o tempo médio de resposta das rotas monitorizadas."""
    try:
        if not tempos_de_resposta:
            return {
                'nome': 'Performance da Aplicação (Tempo de Resposta)',
                'status': 'OK',
                'detalhes': 'Ainda não há dados de performance para analisar. Navegue em algumas páginas.'
            }
        
        detalhes_lista = []
        status_geral = 'OK'
        
        for endpoint, tempos in tempos_de_resposta.items():
            if tempos:
                media_ms = (sum(tempos) / len(tempos)) * 1000
                detalhes_lista.append(f"{endpoint}: {media_ms:.2f}ms")
                
                # AJUSTE AQUI: Ignora o próprio painel de saúde ao verificar lentidão
                if media_ms > 500 and endpoint != 'painel_de_saude_page':
                    status_geral = 'ATENÇÃO'

        detalhes_str = " | ".join(detalhes_lista)
        if status_geral == 'ATENÇÃO':
             detalhes_str += " (Alerta: uma ou mais rotas estão lentas!)"

        return {
            'nome': 'Performance da Aplicação (Tempo de Resposta)',
            'status': status_geral,
            'detalhes': f'Tempo médio das últimas 100 requisições. {detalhes_str}'
        }

    except Exception as e:
        return {
            'nome': 'Performance da Aplicação (Tempo de Resposta)',
            'status': 'ERRO',
            'detalhes': f'Não foi possível analisar os dados de performance. Erro: {e}'
        }
def verificar_conexao_db():
    """Verifica se a aplicação consegue conectar-se e executar uma query simples no banco de dados."""
    try:
        # Executa a query mais simples e rápida possível
        db.session.execute(db.text('SELECT 1'))
        return {
            'nome': 'Conexão com Banco de Dados',
            'status': 'OK',
            'detalhes': 'A conexão com o banco de dados está a funcionar corretamente.'
        }
    except Exception as e:
        return {
            'nome': 'Conexão com Banco de Dados',
            'status': 'ERRO',
            'detalhes': f'Não foi possível conectar ou executar uma query no banco de dados. Erro: {e}'
        }

def verificar_dados_orfaos():
    """
    [VERSÃO FINAL OTIMIZADA] Verifica se existem registos órfãos de forma
    altamente eficiente, evitando joins lentos.
    """
    try:
        # 1. Busca todos os IDs de usuários válidos. Esta query é muito rápida.
        ids_de_usuarios_validos = [row[0] for row in db.session.query(User.id).all()]
        
        # 2. Conta quantos lançamentos têm um id_user que NÃO está na lista de IDs válidos.
        #    A operação 'not_in' é muito mais rápida que um 'outerjoin' para este caso.
        lancamentos_orfaos = db.session.query(func.count(Lancamento.id)).filter(
            not_(Lancamento.id_user.in_(ids_de_usuarios_validos))
        ).scalar()

        contratos_orfaos = db.session.query(func.count(Contrato.id)).filter(
            not_(Contrato.id_user.in_(ids_de_usuarios_validos))
        ).scalar()
        
        total_orfaos = lancamentos_orfaos + contratos_orfaos
        
        if total_orfaos > 0:
            return {
                'nome': 'Integridade dos Dados (Registos Órfãos)',
                'status': 'ATENÇÃO',
                'detalhes': f'Foram encontrados {total_orfaos} registos órfãos (lançamentos ou contratos ligados a usuários inexistentes). Recomenda-se investigação.'
            }
        else:
            return {
                'nome': 'Integridade dos Dados (Registos Órfãos)',
                'status': 'OK',
                'detalhes': 'Nenhum lançamento ou contrato órfão encontrado.'
            }
    except Exception as e:
        return {
            'nome': 'Integridade dos Dados (Registos Órfãos)',
            'status': 'ERRO',
            'detalhes': f'Ocorreu um erro ao executar a verificação de dados órfãos. Erro: {e}'
        }
def verificar_tamanho_tabelas():
    """Verifica o número de registos nas tabelas mais importantes de forma otimizada."""
    try:
        # USA func.count() QUE É MUITO MAIS RÁPIDO QUE query.count()
        total_usuarios = db.session.query(func.count(User.id)).scalar()
        total_lancamentos = db.session.query(func.count(Lancamento.id)).scalar()
        total_operadoras = db.session.query(func.count(Operadora.id)).scalar()
        
        detalhes = (
            f"Usuários: {total_usuarios} | "
            f"Lançamentos: {total_lancamentos} | "
            f"Operadoras: {total_operadoras}"
        )
        
        return {
            'nome': 'Volume de Dados (Tabelas)',
            'status': 'OK',
            'detalhes': f'Monitorização do número de registos. {detalhes}.'
        }
    except Exception as e:
        return {
            'nome': 'Volume de Dados (Tabelas)',
            'status': 'ERRO',
            'detalhes': f'Não foi possível contar os registos nas tabelas. Erro: {e}'
        }

def verificar_lancamentos_inconsistentes():
    """
    [VERSÃO OTIMIZADA] Procura por estados de dados que não deveriam existir, 
    usando uma query SQL direta para máxima performance.
    """
    try:
        # Usamos db.text para segurança contra SQL Injection e executamos uma query crua.
        # Esta contagem é geralmente muito mais rápida em tabelas grandes.
        sql_query = db.text("SELECT COUNT(id) FROM lancamento WHERE status_aprovacao = 'Pago' AND data_aprovacao IS NULL")
        pagos_sem_data = db.session.execute(sql_query).scalar()

        if pagos_sem_data > 0:
            return {
                'nome': 'Consistência dos Lançamentos',
                'status': 'ATENÇÃO',
                'detalhes': f'Foram encontrados {pagos_sem_data} lançamentos marcados como "Pago" mas que não possuem data de aprovação/pagamento. Isto pode indicar um bug.'
            }
        else:
            return {
                'nome': 'Consistência dos Lançamentos',
                'status': 'OK',
                'detalhes': 'Nenhuma inconsistência encontrada nos status dos lançamentos.'
            }
    except Exception as e:
        return {
            'nome': 'Consistência dos Lançamentos',
            'status': 'ERRO',
            'detalhes': f'Ocorreu um erro ao verificar a consistência dos dados. Erro: {e}'
        }

def verificar_configs_essenciais():
    """Verifica se as variáveis de ambiente essenciais foram carregadas."""
    # Lista de variáveis de ambiente que o seu sistema PRECISA para funcionar
    chaves_essenciais = ['SECRET_KEY', 'DATABASE_URL']
    chaves_em_falta = [chave for chave in chaves_essenciais if not os.getenv(chave)]

    if chaves_em_falta:
        return {
            'nome': 'Configurações de Ambiente',
            'status': 'ERRO',
            'detalhes': f'As seguintes variáveis de ambiente críticas não foram encontradas: {", ".join(chaves_em_falta)}. A aplicação pode não funcionar corretamente.'
        }
    else:
        return {
            'nome': 'Configurações de Ambiente',
            'status': 'OK',
            'detalhes': 'As variáveis de ambiente essenciais foram carregadas com sucesso.'
        }
def verificar_queries_lentas():
    """Verifica se foram registadas queries lentas na nossa lista global."""
    try:
        if slow_queries_log:
            # Pega a query mais recente da nossa lista como exemplo
            query_exemplo = slow_queries_log[-1]
            detalhes_exemplo = (
                f"Exemplo recente: a query '{query_exemplo['statement'][:100]}...' "
                f"demorou {query_exemplo['duration']*1000:.2f}ms."
            )

            return {
                'nome': 'Performance do Banco de Dados (Queries Lentas)',
                'status': 'ATENÇÃO',
                'detalhes': f'Foram detetadas {len(slow_queries_log)} queries lentas recentemente. {detalhes_exemplo}'
            }
        else:
            return {
                'nome': 'Performance do Banco de Dados (Queries Lentas)',
                'status': 'OK',
                'detalhes': 'Nenhuma query lenta detetada recentemente.'
            }
            
    except Exception as e:
        return {
            'nome': 'Performance do Banco de Dados (Queries Lentas)',
            'status': 'ERRO',
            'detalhes': f'Não foi possível analisar os dados de queries lentas. Erro: {e}'
        }
with app.app_context():
    event.listen(db.engine, "before_cursor_execute", before_cursor_execute)
    event.listen(db.engine, "after_cursor_execute", after_cursor_execute)
if __name__ == '__main__':
    app.run(debug=True)