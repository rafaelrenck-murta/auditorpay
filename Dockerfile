# Usa uma imagem oficial do Python como base. A versão 'slim' é mais leve.
FROM python:3.10-slim

# Define o diretório de trabalho dentro do contentor
WORKDIR /app

# Atualiza os pacotes do sistema e instala as dependências do WeasyPrint
# Isto resolve o problema de ter de instalar coisas manualmente no servidor!
RUN apt-get update && apt-get install -y \
    build-essential \
    libpango-1.0-0 \
    libcairo2 \
    libgdk-pixbuf2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Copia o ficheiro de dependências do Python para dentro do contentor
COPY requirements.txt .

# Instala as dependências do Python. Adicionamos Gunicorn para rodar em produção.
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# Copia todo o resto do seu código para dentro do contentor
COPY . .

# Expõe a porta que o Gunicorn irá usar dentro do contentor
EXPOSE 5000

# O comando para iniciar a sua aplicação quando o contentor arrancar
# Usa Gunicorn, um servidor de produção, em vez do servidor de desenvolvimento do Flask.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app:app"]