import sqlalchemy
from conexao_banco import conexao

engine = conexao.funcao_conectar_banco()

queries = {
  
  "dim_partido": """
                  INSERT INTO ouro.dim_partidos as atual (id_partido, nome_partido, sigla_partido, dataCarga)
                  select 
                    * 
                  from 
                    silver.partidos
                  ON CONFLICT (id_partido) DO UPDATE 
                  SET nome_partido=excluded.nome_partido, 
                      sigla_partido=excluded.sigla_partido, 
                      dataCarga=excluded.dataCarga
                  where (atual.nome_partido, atual.sigla_partido)
                  is distinct from 
                  (excluded.nome_partido, excluded.sigla_partido)
  """,
  "dim_deputado": """ 
                  INSERT into ouro.dim_deputados as atual (id_deputado, nome_deputado, siglaPartido, id_partido, siglaUf, idLegislatura, email_deputado, dataCarga)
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
                      dataCarga = excluded.dataCarga
                  where (atual.nome_deputado, atual.siglaPartido, atual.id_partido, atual.siglaUf, atual.idLegislatura, atual.email_deputado)
                  is distinct from 
                  (excluded.nome_deputado, excluded.siglaPartido, excluded.id_partido, excluded.siglaUf, excluded.idLegislatura, excluded.email_deputado)
  """,
  "fato_despesa": """
                  insert into ouro.fato_despesas as atual (ano, mes, data_emissao, id_documento, id_deputado, numero_carteira_parlamentar, numero_sub_cota,                            
                  descricao_despesa, especificacao_despesa, fornecedor, cnpj_cpf_fornecedor, numero, tipo_documento, valor_documento, valor_glosa, valor_liquido, dataCarga)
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
                    dataCarga=excluded.dataCarga
                  Where (atual.ano, atual.mes, atual.data_emissao, atual.id_deputado, atual.numero_carteira_parlamentar, atual.numero_sub_cota, atual.descricao_despesa, 
                  atual.especificacao_despesa, atual.fornecedor, 
                  atual.cnpj_cpf_fornecedor, atual.numero, atual.tipo_documento, atual.valor_documento, atual.valor_glosa, atual.valor_liquido)
                  is distinct from 
                  (excluded.ano, excluded.mes, excluded.data_emissao, excluded.id_deputado, excluded.numero_carteira_parlamentar, excluded.numero_sub_cota, excluded.descricao_despesa, 
                  excluded.especificacao_despesa, excluded.fornecedor, excluded.cnpj_cpf_fornecedor, excluded.numero, excluded.tipo_documento, excluded.valor_documento,
                  excluded.valor_glosa, excluded.valor_liquido)
  """,
  "fato_votacoes": """
                    insert into ouro.fato_votacoes as atual (ano, mes, dataHoraRegistro, id_votacao, id_deputado, id_orgao, siglaOrgao, 
                    id_proposicao, id_evento, aprovacao, descricao, voto, dataCarga)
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
                      id_orgao=excluded.id_orgao,                           
                      siglaOrgao=excluded.siglaOrgao,                              
                      id_proposicao=excluded.id_proposicao,                           
                      id_evento=excluded.id_evento,                           
                      aprovacao=excluded.aprovacao,                              
                      descricao=excluded.descricao,
                      voto=excluded.voto,                       
                      dataCarga=excluded.dataCarga
                    where (atual.ano, atual.mes, atual.dataHoraRegistro, atual.id_orgao, atual.siglaOrgao,                              
                      atual.id_proposicao, atual.id_evento, atual.aprovacao, atual.descricao, atual.voto)
                    is distinct from 
                    (excluded.ano, excluded.mes, excluded.dataHoraRegistro, excluded.id_orgao, excluded.siglaOrgao, excluded.id_proposicao,
                    excluded.id_evento, excluded.aprovacao, excluded.descricao, excluded.voto)
    """,
    "fato_proposicoes": """
                        insert into ouro.fato_proposicoes as atual (ano, mes, data_apresentacao, id_proposicao, tipo_sigla, tipo_codigo, ementa, dataCarga) 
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
                          tipo_sigla=excluded.tipo_sigla,                              
                          tipo_codigo=excluded.tipo_codigo,                                                   
                          ementa=excluded.ementa,           
                          dataCarga=excluded.dataCarga   
                        where (atual.ano, atual.mes, atual.data_apresentacao, atual.tipo_sigla, atual.tipo_codigo, atual.ementa) 
                        is distinct from 
                        (excluded.ano, excluded.mes, excluded.data_apresentacao, excluded.tipo_sigla, excluded.tipo_codigo, excluded.ementa)
  """}


with engine.begin() as conn:
    
    for nome, querie in queries.items():
      try:
        conn.execute(sqlalchemy.text(querie))
      except Exception as e:
        print(f"Não foi possível inserir {nome}: {e}")
        raise