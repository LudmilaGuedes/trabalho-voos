FROM python:3.12-slim

WORKDIR /TrabalhoVoos

# COPY requirements.txt  /TrabalhoVoos/

# RUN pip install --no-cache-dir requirements.txt. 

COPY . /TrabalhoVoos

RUN pip install --no-cache-dir flask pandas numpy matplotlib seaborn requests beautifulsoup4 python-dotenv requests-cache retry statsmodels

EXPOSE 8000

CMD ["python", "app.py"]