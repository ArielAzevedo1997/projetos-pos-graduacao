import pandas as pd
from pathlib import Path
import os
import sqlalchemy
import conexao_banco.conexao as conexao
from parametros import obter_data_fim


# chamar a função para conectar no banco
engine = conexao.funcao_conectar_banco()

###########################################################################################################

# determinando a data_fim para requisição API
data_fim=obter_data_fim()
data_fim=data_fim.strftime("%Y-%m-%d")

###########################################################################################################

# criando as pastas necessárias para o projeto
raiz = Path(__file__).resolve().parent # acha o caminho do projeto

pasta_json = raiz / "json_backups" # acha o caminho da pasta_json

###########################################################################################################

# lendo o json votações
votacoes = pd.read_json(pasta_json / f"votacoes/votacoes_{data_fim}.json")

if votacoes.empty:
    print("votações: sem dados na janela, silver não foi atualizada")
    
else:
    # analisando as colunas antes das transformações
    print(votacoes.info())
    print(votacoes.head(3))

    # fazendo as transformações
    votacoes = votacoes.drop_duplicates(subset=['id'])
    votacoes['id_proposicao']=votacoes['id'].str.split("-").str[0]
    votacoes['dataHoraRegistro']=pd.to_datetime(votacoes['dataHoraRegistro'], utc=True).dt.tz_convert('America/Sao_Paulo')
    votacoes['id_orgao']=votacoes['uriOrgao'].str.split("orgaos/").str[1]
    votacoes['id_evento']=votacoes['uriEvento'].str.split("eventos/").str[1]
    votacoes.loc[votacoes['aprovacao'].isna(), 'aprovacao']=0
    votacoes['aprovacao']=votacoes['aprovacao'].astype('str').replace("1.0", "sim").replace("0.0", "não")
    votacoes['dataCarga']=pd.to_datetime(votacoes['dataCarga'])
    votacoes = votacoes[['id', 'dataHoraRegistro', 'id_orgao', 'siglaOrgao', 'id_proposicao', 'id_evento', 'aprovacao', 'descricao', 'dataCarga']]

    # analisando as colunas depois das transformações
    print(votacoes.info())
    print(votacoes.head(3))

    # carregando a silver no postgres
    votacoes.to_sql(f"votacoes", engine, schema="silver", if_exists="replace", index=False)


###########################################################################################################

# lendo o json deputados
deputados = pd.read_json(pasta_json / f"deputados/deputados_{data_fim}.json")

if deputados.empty:
    print("deputados: sem dados na janela, silver não foi atualizada")
    
else:
    # analisando as colunas antes das transformações
    print(deputados.info())
    print(deputados.head(3))

    # fazendo as transformações
    deputados = deputados.drop_duplicates(subset=['id'])
    deputados['id_partido']=deputados['uriPartido'].str.split("partidos/").str[1]
    deputados['id']=deputados['id'].astype('str')
    deputados['idLegislatura']=deputados['idLegislatura'].astype('str')
    deputados['dataCarga']=pd.to_datetime(deputados['dataCarga'])
    deputados = deputados[['id', 'nome', 'siglaPartido', 'id_partido', 'siglaUf', 'idLegislatura', 'email', 'dataCarga']]

    # analisando as colunas depois das transformações
    print(deputados.info())
    print(deputados.head(3))

    # carregando a silver no postgres
    deputados.to_sql(f"deputados", engine, schema="silver", if_exists="replace", index=False)


###########################################################################################################

## lendo o json partidos
partidos = pd.read_json(pasta_json / f"partidos/partidos_{data_fim}.json")

if partidos.empty:
    print("partidos: sem dados na janela, silver não foi atualizada")
    
else:
    # analisando as colunas antes das transformações
    print(partidos.info())
    print(partidos.head(3))

    # fazendo as transformações
    partidos = partidos.drop_duplicates(subset=['id'])
    partidos['id']=partidos['id'].astype('str')
    partidos['dataCarga']=pd.to_datetime(partidos['dataCarga'])
    partidos = partidos[['id', 'nome', 'sigla', 'dataCarga']]

    # analisando as colunas depois das transformações
    print(partidos.info())
    print(partidos.head(3))

    # carregando a silver no postgres
    partidos.to_sql(f"partidos", engine, schema="silver", if_exists="replace", index=False)


###########################################################################################################

# lendo o json proposições
proposicoes = pd.read_json(pasta_json / f"proposicoes/proposicoes_{data_fim}.json")

if proposicoes.empty:
    print("proposicoes: sem dados na janela, silver não foi atualizada")
    
else:
    # analisando as colunas antes das transformações
    print(proposicoes.info())
    print(proposicoes.head(3))

    # fazendo as transformações
    proposicoes = proposicoes.drop_duplicates(subset=['id'])
    proposicoes['id']=proposicoes['id'].astype('str')
    proposicoes['codTipo']=proposicoes['codTipo'].astype('str')
    proposicoes['dataApresentacao']=pd.to_datetime(proposicoes['dataApresentacao'], utc=True).dt.tz_convert('America/Sao_Paulo')
    proposicoes['dataCarga']=pd.to_datetime(proposicoes['dataCarga'])
    proposicoes = proposicoes[['id', 'siglaTipo', 'codTipo', 'ano', 'ementa', 'dataApresentacao', 'dataCarga']]

    # analisando as colunas depois das transformações
    print(proposicoes.info())
    print(proposicoes.head(3))

    # carregando a silver no postgres
    proposicoes.to_sql(f"proposicoes", engine, schema="silver", if_exists="replace", index=False)


###########################################################################################################

# lendo o json despesas
despesas = pd.read_json(pasta_json / f"despesas/despesas_{data_fim}.json")

if despesas.empty:
    print("despesas: sem dados na janela, silver não foi atualizada")
    
else:
    # analisando as colunas antes das transformações
    print(despesas.info())
    print(despesas.head(3))

    # fazendo as transformações
    despesas = despesas.drop_duplicates(subset=['idDocumento'])
    despesas = despesas.loc[despesas['idDeputado'].isna()==False,:]
    despesas = despesas.loc[despesas['idDocumento'].isna()==False,:]
    despesas['codigoLegislatura'] = despesas['codigoLegislatura'].astype('str')
    despesas['tipoDocumento'] = despesas['tipoDocumento'].astype('str')
    despesas.loc[despesas['valorGlosa'].isna(), 'valorGlosa'] = 0
    despesas['numeroDeputadoID'] = despesas['numeroDeputadoID'].astype('str')
    despesas['idDocumento'] = despesas['idDocumento'].astype('str')
    despesas['idDeputado'] = despesas['idDeputado'].astype('str')
    despesas['dataEmissao']=pd.to_datetime(despesas['dataEmissao'], utc=True).dt.tz_convert('America/Sao_Paulo')
    despesas['dataCarga']=pd.to_datetime(despesas['dataCarga'])
    despesas.drop(columns=["parcela", "passageiro", "trecho", "lote", "ressarcimento", "datPagamentoRestituicao", "restituicao"], inplace=True)

    # analisando as colunas depois das transformações
    print(despesas.info())
    print(despesas.head(3))

    # carregando a silver no postgres
    despesas.to_sql(f"despesas", engine, schema="silver", if_exists="replace", index=False)


###########################################################################################################

# lendo o json votações por deputado
votosdeputados = pd.read_json(pasta_json / f"votosDeputados/votosDeputados_{data_fim}.json")

if votosdeputados.empty:
    print("votosdeputados: sem dados na janela, silver não foi atualizada")
    
else:
    # analisando as colunas antes das transformações
    print(votosdeputados.info())
    print(votosdeputados.head(3))

    # fazendo as transformações
    votosdeputados_normalized=pd.json_normalize(votosdeputados['deputado_'])
    votosdeputados = pd.concat([votosdeputados, votosdeputados_normalized], axis=1)
    votosdeputados = votosdeputados.drop_duplicates(subset=['idVotacao', 'id'])
    votosdeputados['dataHoraVoto']=pd.to_datetime(votosdeputados['dataHoraVoto'])
    votosdeputados['dataCarga']=pd.to_datetime(votosdeputados['dataCarga'])

    print(votosdeputados.info())
    print(votosdeputados.head(3))

    # carregando a silver no postgres
    votosdeputados.to_sql(f"votosdeputados", engine, schema="silver", if_exists="replace", dtype={"deputado_": sqlalchemy.types.JSON}, index=False)




