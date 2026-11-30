import requests
from time import sleep
import json
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd
import zipfile
from io import BytesIO
import sqlalchemy
from conexao_banco import conexao


# criando as pastas necessárias para o projeto
raiz = Path(__file__).resolve().parent # acha o caminho do projeto

pasta_json = raiz / "json_backups" # acha o caminho da pasta_json
pasta_json.mkdir(exist_ok=True) # cria a pasta se não existir

pasta_zip = raiz / "zip_json" # acha o caminho da zip_json
pasta_zip.mkdir(exist_ok=True) # cria a pasta se não existir

###########################################################################################################

# chamar a função para conectar no banco
engine = conexao.funcao_conectar_banco()

###########################################################################################################

# função para chamar a API e buscar as informações
def requisicao_pagina(nome_pagina, data_fim, pagina=1):
    
    data_inicio = data_fim - timedelta(days=30)
    data_inicio = data_inicio.strftime("%Y-%m-%d")
        
    params = {
        "votacoes": {"pagina": pagina, "itens": 100, "dataInicio": data_inicio, "dataFim": data_fim.strftime("%Y-%m-%d"), "ordem": "DESC", "ordenarPor": "dataHoraRegistro"},
        "deputados": {"pagina": pagina, "itens": 1000, "dataInicio": data_inicio, "dataFim": data_fim.strftime("%Y-%m-%d"), "ordem": "ASC", "ordenarPor": "nome"},
        "proposicoes": {"pagina": pagina, "itens": 100, "dataInicio": data_inicio, "dataFim": data_fim.strftime("%Y-%m-%d"), "ordem": "ASC", "ordenarPor": "id"},
        "partidos": {"pagina": pagina, "itens": 15, "dataInicio": data_inicio, "dataFim": data_fim.strftime("%Y-%m-%d"), "ordem": "ASC", "ordenarPor": "sigla"}
    }
    
    resposta = requests.get(urls[f"{nome_pagina}"], params=params[f"{nome_pagina}"])
    if resposta.status_code == 200:
        resposta = resposta.json()
    else:
        resposta = "API indisponível/erro"
        
    return resposta
            
###########################################################################################################

# endpoint das urls da API
urls = {
    "votacoes": "https://dadosabertos.camara.leg.br/api/v2/votacoes",
    "deputados": "https://dadosabertos.camara.leg.br/api/v2/deputados",
    "proposicoes": "https://dadosabertos.camara.leg.br/api/v2/proposicoes",
    "partidos": "https://dadosabertos.camara.leg.br/api/v2/partidos"
}

###########################################################################################################

for chave in urls.keys():
    print(chave)

    horario_carga = datetime.now()
    #data_fim = datetime.now().strftime("%Y-%m-%d")
    print(horario_carga)
        
    # descobre a quantidade de páginas que o endpoint tem para poder configurar o loop
    ultima_pagina = 0
    while ultima_pagina == 0:
        paginas = requisicao_pagina(chave, horario_carga)
        try:
            for i in paginas.get("links"):
                pagina = i['rel']
                if pagina == 'last': 
                    url = i['href']
                    localizacao_pagina = url.find('pagina=')+7
                    localizacao_itens = url.find('itens=')-1
                    ultima_pagina=int(url[localizacao_pagina:localizacao_itens])
                    print(ultima_pagina)
        except:
            print(paginas)
            print(ultima_pagina, "buscando novamente...")
            sleep(30)

    
    # trazendo todos os dados necessários
    numero_pagina = 1
    lista_dados = []
    while numero_pagina <= ultima_pagina:
        #print(numero_pagina)
        
        paginas = requisicao_pagina(chave, horario_carga, pagina=numero_pagina)
        try:
            #print(paginas.get("dados"))
            for i in paginas.get("dados"):
                i['dataCarga']=horario_carga.strftime("%Y-%m-%d %H:%M:%S")
                lista_dados.append(i)
            numero_pagina = numero_pagina + 1
        
        except:
            print(paginas)
            sleep(30)
            
    #print(lista_dados)
            
    # salvando os dados raw na pasta para backup
    caminho = pasta_json / f"json_{chave}_bronze.json"
    
    with open(caminho, "w") as file:
        json.dump(lista_dados, file, indent=2)
    
    # chamar a função para conectar no banco
    #engine = conexao.funcao_conectar_banco()
    
    # carregando a bronze no postgres
    df = pd.read_json(caminho)
    #print(df.head(3))
    df.to_sql(f"{chave}", engine, schema="bronze", if_exists="replace", index=False)
    #"append" falta ver como fazer o upsert
    #break
    
    
###########################################################################################################

# despesas deputados
print("despesas")

# url da pasta que contem os arquivos json
url = "http://www.camara.leg.br/cotas/Ano-2026.json.zip"

# extraindo e salvando a pasta zipada
filebytes = BytesIO(
    requests.get(url).content
)

myzip = zipfile.ZipFile(filebytes)
myzip.extractall(pasta_zip)

# descobrindo o ano da busca
ano = datetime.today().strftime("%Y")

# lendo o arquivo json dentro da pasta zipada
with open(pasta_zip / f"Ano-{ano}.json", mode="r", encoding="utf-8") as file:
    dados = json.load(file)
    
# extraindo os dados de dentro da chave dados
dados = dados['dados']

# incluindo a horário da carga para controle
horario_carga = datetime.now()
for dado in dados:
    dado['dataCarga']=horario_carga.strftime("%Y-%m-%d %H:%M:%S")
    #print(dado)

# salvando os dados raw na pasta para backup
caminho = pasta_json / "json_despesas_bronze.json"
with open(caminho, "w") as file:
    json.dump(dados, file, indent=2)
    
# chamar a função para conectar no banco
#engine = conexao.funcao_conectar_banco()

# carregando a bronze no postgres
df = pd.read_json(caminho)
#print(df)
df.to_sql(f"despesas", engine, schema="bronze", if_exists="replace", index=False)
#"append" falta ver como fazer o upsert


###########################################################################################################

# votações deputados
print("votações deputados")

# descobrindo o ano da busca
ano = datetime.today().strftime("%Y")

# url do arquivo json
url = f"https://dadosabertos.camara.leg.br/arquivos/votacoesVotos/json/votacoesVotos-{ano}.json"

source = requests.get(url).json()
source = source.get('dados')
#print(source)

# incluindo a horário da carga para controle
horario_carga = datetime.now()
for dado in source:
    dado['dataCarga']=horario_carga.strftime("%Y-%m-%d %H:%M:%S")
    #print(dado)
    
# salvando os dados raw na pasta para backup
caminho = pasta_json / "json_votosDeputados_bronze.json"
with open(caminho, "w") as file:
    json.dump(source, file, indent=2)

# chamar a função para conectar no banco
#engine = conexao.funcao_conectar_banco()

# carregando a bronze no postgres
df = pd.read_json(caminho)
#print(df)
df.to_sql(f"votosDeputados", engine, schema="bronze", if_exists="replace", dtype={"deputado_": sqlalchemy.types.JSON}, index=False)
#"append" falta ver como fazer o upsert

    
    




