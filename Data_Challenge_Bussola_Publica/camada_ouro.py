import sqlalchemy
from conexao_banco import conexao

engine = conexao.funcao_conectar_banco()

queries = [
    {"dim_partido": """
    INSERT INTO ouro.dim_partidos (id_partido, nome_partido, sigla_partido, dataCarga)
    select 
    * 
    from 
    silver.partidos
    ON CONFLICT (id_partido) DO UPDATE 
    SET nome_partido=excluded.nome_partido, 
        sigla_partido=excluded.sigla_partido, 
        dataCarga=excluded.dataCarga"""},
    {"dim_deputado": """ 
    INSERT into ouro.dim_deputados (id_deputado, nome_deputado, siglaPartido, id_partido, siglaUf, idLegislatura, email_deputado, dataCarga)
    select 
    * 
    from 
    silver.deputados
    on conflict (id_deputado) do update
    set nome_deputado = excluded.nome_deputado,
        siglaPartido = excluded.siglaPartido,
        id_partido = excluded.id_partido, 
        siglaUf = excluded.siglaUf, 
        idLegislatura = excluded.idLegislatura, 
        email_deputado = excluded.email_deputado, 
        dataCarga = excluded.dataCarga"""},
    {"fato_despesa": """
insert into ouro.fato_despesas (
  ano, mes, data_emissao, id_documento, id_deputado, numero_carteira_parlamentar, numero_sub_cota,                            
  descricao_despesa, especificacao_despesa, fornecedor, cnpj_cpf_fornecedor, numero, tipo_documento,                              
  valor_documento, valor_glosa, valor_liquido, dataCarga
)
Select 
  ano,
  mes,
  "dataEmissao",
  "idDocumento",
  "idDeputado",
  "numeroCarteiraParlamentar",
  "numeroSubCota",
  descricao,
  "descricaoEspecificacao",
  fornecedor,
  "cnpjCPF",
  numero,
  "tipoDocumento",
  "valorDocumento",
  "valorGlosa",
  "valorLiquido",
  "dataCarga"
from 
  silver.despesas
on conflict (id_documento) do update
set 
  ano=excluded.ano,
  mes=excluded.mes, 
  data_emissao=excluded.data_emissao, 
  id_deputado=excluded.id_deputado, 
  numero_carteira_parlamentar=excluded.numero_carteira_parlamentar, 
  numero_sub_cota=excluded.numero_sub_cota,                            
  descricao_despesa=excluded.descricao_despesa, 
  especificacao_despesa=excluded.especificacao_despesa, 
  fornecedor=excluded.fornecedor, 
  cnpj_cpf_fornecedor=excluded.cnpj_cpf_fornecedor, 
  numero=excluded.numero, 
  tipo_documento=excluded.tipo_documento,                              
  valor_documento=excluded.valor_documento, 
  valor_glosa=excluded.valor_glosa, 
  valor_liquido=excluded.valor_liquido, 
  dataCarga=excluded.dataCarga"""},
    {"fato_votacoes": """
    insert into ouro.fato_votacoes (
    ano,
    mes, 
    dataHoraRegistro,
    id_votacao,         
    id_deputado,                    
    id_orgao,                           
    siglaOrgao,                              
    id_proposicao,                           
    id_evento,                           
    aprovacao,                              
    descricao,
    voto,                       
    dataCarga
    )
    select 
    extract(year from v."dataHoraRegistro") ano,
    extract(month from v."dataHoraRegistro") mes,
    v."dataHoraRegistro",
    v.id as id_votacao,
    vd.id as id_deputado,
    v.id_orgao,
    v."siglaOrgao",                              
    v.id_proposicao,                           
    v.id_evento,                           
    v.aprovacao,                              
    v.descricao,
    vd.voto,
    v."dataCarga"
    from 
    silver.votacoes v
    inner join silver.votosdeputados vd on ltrim(rtrim(v.id))=ltrim(rtrim(vd."idVotacao"))
    on conflict (id_votacao, id_deputado) do update
    set   
    ano=excluded.ano,
    mes=excluded.mes, 
    dataHoraRegistro=excluded.dataHoraRegistro,
    id_votacao=excluded.id_votacao,         
    id_deputado=excluded.id_deputado,                    
    id_orgao=excluded.id_orgao,                           
    siglaOrgao=excluded.siglaOrgao,                              
    id_proposicao=excluded.id_proposicao,                           
    id_evento=excluded.id_evento,                           
    aprovacao=excluded.aprovacao,                              
    descricao=excluded.descricao,
    voto=excluded.voto,                       
    dataCarga=excluded.dataCarga"""},
    {"fato_proposicoes": """
insert into ouro.fato_proposicoes (
  ano,
  mes, 
  data_apresentacao, 
  id_proposicao,                             
  tipo_sigla,                              
  tipo_codigo,                                                   
  ementa,           
  dataCarga            
) 
select
  ano,
  extract(month from "dataApresentacao") as mes,
  "dataApresentacao",
  id, 
  "siglaTipo",
  "codTipo",
  ementa,
  "dataCarga"
 from silver.proposicoes
on conflict (id_proposicao) do update
set
  ano=excluded.ano,
  mes=excluded.mes, 
  data_apresentacao=excluded.data_apresentacao, 
  id_proposicao=excluded.id_proposicao,                             
  tipo_sigla=excluded.tipo_sigla,                              
  tipo_codigo=excluded.tipo_codigo,                                                   
  ementa=excluded.ementa,           
  dataCarga=excluded.dataCarga"""}
]

with engine.begin() as conn:
    
    for querie in queries:
      for chave in querie.keys():
        try:
          conn.execute(sqlalchemy.text(querie[chave]))
        except:
          print(f"Não foi possível inserir {chave}")