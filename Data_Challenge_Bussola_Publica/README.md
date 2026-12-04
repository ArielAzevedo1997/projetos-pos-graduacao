# Bússola Pública

Pipeline de dados que coleta, organiza e classifica por tema a atividade
da Câmara dos Deputados, para que qualquer cidadão consiga acompanhar
o que está sendo discutido no Congresso.

## Visão geral

**O problema:** 

A Bússola Pública é uma consultoria fictícia que vende inteligência legislativa
para clientes corporativos: escritórios de advocacia, áreas de Relações
Governamentais e associações setoriais. Hoje, dois analistas leem o site da Câmara
o dia inteiro para montar um relatório semanal vendido a R$ 15 mil por mês por
cliente. **Esse modelo não escala.**

Os dados existem: votos, proposições e despesas da cota parlamentar são públicos
e atualizados diariamente por uma API aberta. **O problema não é falta de dado,
é falta de engenharia de dados.**

**O que este projeto entrega:**

- Ingestão diária, às 6h, dos dados abertos da Câmara (votações, deputados,
  proposições, partidos e despesas), organizada em camadas Bronze, Silver e Ouro
- Classificação automática das proposições em 13 temas, usando embeddings da OpenAI
- Um e-mail semanal com as 5 proposições mais relevantes da semana
- Tudo orquestrado pelo n8n, rodando em Docker, com os dados no Supabase (PostgreSQL)

## Como o projeto resolve cada gargalo

| Gargalo | Solução |
|---|---|
| Não existe base de dados; os analistas usam planilhas pessoais | Banco PostgreSQL (Supabase) com camadas Bronze, Silver e Ouro, alimentado automaticamente todo dia às 6h |
| Não há histórico organizado | A camada Ouro faz *upsert*: atualiza o que mudou e nunca apaga o que já foi carregado, então o histórico só cresce |
| A classificação por tema é inconsistente: cada analista chama do que quer | Classificação automática em 13 temas fixos, com o mesmo critério para todas as proposições: embeddings da OpenAI + uma regra de texto para homenagens |
| Os alertas dependem da memória do analista | E-mail automático toda segunda-feira com as 5 proposições mais relevantes da semana |
| Nenhum indicador é medido | Tabelas fato e dimensão modeladas para consulta direta: proposições por tema, votações, votos por deputado e despesas da cota parlamentar |

## Arquitetura

```mermaid
flowchart LR
    subgraph FONTES["Fontes de dados"]
        API["API Dados Abertos da Câmara<br/>(janela de 30 dias)"]
        ARQ["Arquivos anuais<br/>(despesas e votos)"]
    end

    subgraph N8N["n8n no Docker · todo dia às 6h"]
        BR["Camada Bronze<br/>JSON brutos em disco<br/>(guarda os últimos 7)"]
        SI["Camada Silver<br/>limpeza e tipagem"]
        OU["Camada Ouro<br/>upsert em dimensões e fatos"]
        LB["Limpeza Bronze"]
        IA["Camada IA<br/>embeddings + regra de homenagens"]
    end

    subgraph SUPA["Supabase · PostgreSQL"]
        SS[("schema silver")]
        SO[("schema ouro")]
    end

    OPENAI["OpenAI<br/>text-embedding-3-small"]

    subgraph EMAIL["n8n · toda segunda às 8h"]
        TOP["Top 5 da semana"]
        GM["E-mail via Gmail"]
    end

    API --> BR
    ARQ --> BR
    BR --> SI --> OU --> LB --> IA
    SI -. substitui .-> SS
    OU -. upsert .-> SO
    IA -. gera embeddings .-> OPENAI
    IA -. grava tema .-> SO
    SO --> TOP --> GM
```

## Modelo de dados

As tabelas finais ficam no schema `ouro`, no formato dimensões e fatos.
O schema `silver` funciona como área de preparação (staging): é substituído
a cada execução, e só a `ouro` guarda histórico.

```mermaid
erDiagram
    dim_partidos ||--o{ dim_deputados : "tem"
    dim_deputados ||--o{ fato_votacoes : "vota em"
    dim_deputados ||--o{ fato_despesas : "gasta"
    fato_proposicoes ||--o{ fato_votacoes : "é votada em"

    dim_partidos {
        varchar id_partido PK
        varchar sigla_partido
        varchar nome_partido
    }
    dim_deputados {
        varchar id_deputado PK
        varchar nome_deputado
        varchar id_partido FK
        varchar siglaUf
    }
    fato_proposicoes {
        varchar id_proposicao PK
        varchar tipo_sigla
        text ementa
        timestamp data_apresentacao
        varchar tema
        numeric similaridade_tema
    }
    fato_votacoes {
        varchar id_votacao PK
        varchar id_deputado PK
        varchar id_proposicao
        timestamp dataHoraRegistro
        varchar voto
    }
    fato_despesas {
        varchar id_documento PK
        varchar id_deputado
        timestamp data_emissao
        text descricao_despesa
        numeric valor_liquido
    }
```

| Tabela | Uma linha representa | Observação |
|---|---|---|
| `dim_partidos` | um partido | |
| `dim_deputados` | um deputado | chave estrangeira para `dim_partidos` |
| `fato_proposicoes` | uma proposição | `tema` e `similaridade_tema` são preenchidos pela Camada IA |
| `fato_votacoes` | o voto de um deputado em uma votação | chave composta: `id_votacao` + `id_deputado`; só entram votações nominais |
| `fato_despesas` | um documento de despesa da cota parlamentar | |

Somente `dim_deputados → dim_partidos` tem chave estrangeira no banco.
As demais ligações são lógicas (feitas por `join`), sem constraint.