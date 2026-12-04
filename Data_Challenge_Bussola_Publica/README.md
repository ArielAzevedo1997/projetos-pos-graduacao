# Bússola Pública

Pipeline de dados que coleta, organiza e classifica por tema, com IA, a atividade
da Câmara dos Deputados, transformando dados públicos em inteligência legislativa
pronta para virar produto.

## Visão geral

## O problema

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


## Camada de IA: classificação por tema

### Como funciona

Logo depois da camada Ouro, o n8n:

1. Busca até 500 proposições ainda sem tema (`tema is null`), apenas dos tipos que
   criam ou alteram normas: PL, PDL, PLP, MPV, PLN e PEC. Pareceres, emendas,
   requerimentos e atas ficam de fora, porque a ementa deles descreve o trâmite,
   não o assunto.
2. Gera embeddings (vetores de 1.536 números que representam o significado do
   texto) das ementas e das descrições dos temas, com o modelo
   `text-embedding-3-small` da OpenAI, em uma única chamada por lote.
3. Calcula a similaridade de cosseno entre cada ementa e cada tema, e escolhe o
   tema de maior similaridade.
4. Grava `tema` e `similaridade_tema` em `ouro.fato_proposicoes`.

Por usar `tema is null`, o processo é incremental: cada execução só classifica o
que ainda falta.

### Os "prompts": descrição dos temas

Como a classificação é por embeddings, e não por um modelo de chat, o "prompt" é
o texto que descreve cada tema. A ementa é comparada com essas descrições:

| Tema | Descrição usada no embedding |
|---|---|
| Saúde | SUS, hospitais, atendimento médico, medicamentos, vacinação, doenças, saúde mental, planos de saúde, profissionais de saúde |
| Educação | escolas, universidades, ensino básico e superior, professores, alunos, bolsas de estudo, alfabetização, merenda escolar |
| Tributação e Finanças Públicas | impostos, contribuições, isenções e benefícios fiscais, Imposto de Renda, reforma tributária, orçamento público, dívida pública |
| Economia e Consumidor | comércio, indústria, empresas, bancos, crédito, juros, defesa do consumidor, concorrência, empreendedorismo |
| Trabalho e Previdência | emprego, salário, CLT, direitos trabalhistas, sindicatos, aposentadoria, INSS, previdência social |
| Tecnologia e Comunicação | internet, dados pessoais, inteligência artificial, telecomunicações, inovação, ciência, mídia, radiodifusão, crimes cibernéticos |
| Meio Ambiente | desmatamento, florestas, clima, poluição, recursos hídricos, saneamento, resíduos sólidos, proteção animal, unidades de conservação |
| Segurança Pública e Justiça | crimes, penas, Código Penal, polícia, sistema prisional, violência, armas, drogas, processo judicial, tribunais |
| Agropecuária | agricultura, pecuária, produtores rurais, agronegócio, agricultura familiar, defensivos agrícolas, reforma agrária, pesca |
| Infraestrutura, Transporte e Energia | rodovias, ferrovias, portos, aeroportos, trânsito, mobilidade urbana, energia elétrica, combustíveis, petróleo, gás natural, pré-sal, mineração, obras públicas, habitação popular, moradia |
| Direitos Humanos e Assistência Social | mulheres, crianças e adolescentes, idosos, pessoas com deficiência, igualdade racial, povos indígenas, família, programas sociais, combate à fome |
| Administração Pública e Sistema Político | servidores públicos, cargos e carreiras do Estado, órgãos e estrutura do governo, licitações e contratos públicos, transparência, combate à corrupção, eleições, partidos políticos, mandatos, transição de governo |

O 13º tema, **Homenagens e Datas Comemorativas**, não usa embedding. É atribuído por
uma regra de texto, aplicada antes da comparação:

```javascript
/Dia Nacional|Semana Nacional|Mês Nacional|Capital Nacional|Livro dos Heróis|patron[oa]|^Denomina|homenage/i
```

Nesses casos, `similaridade_tema` fica `null`, indicando que a classificação veio
da regra e não da similaridade.

### Como os temas foram calibrados

A lista foi ajustada avaliando manualmente uma amostra de 100 proposições:

| Rodada | O que mudou | Classificações aceitáveis |
|---|---|---|
| 1 | 12 temas iniciais | ~75% |
| 2 | Novo tema "Administração Pública e Sistema Político"; petróleo e habitação incluídos em Infraestrutura | melhorou, mas Homenagens continuou recebendo ementas de outros assuntos |
| 3 | Homenagens sai dos embeddings e passa a ser identificada por regra | ~88–90% |

O tema Homenagens funcionava como um "ímã": ele descreve um **tipo de ato** (dar
nome, criar data), não um **assunto**, então qualquer palavra na descrição dele
puxava ementas daquele assunto. Como essas ementas seguem fórmulas fixas
("Institui o Dia Nacional…", "Confere o título de Capital Nacional…"), uma regra
de texto resolve melhor que IA. O resultado é uma abordagem **híbrida**: regra onde
o padrão é previsível, embeddings onde é preciso entender o significado.

### Resultado

(docs/imagens/05_distribuicao_temas.png)

- **6.285 proposições** classificadas
- **Tecnologia e Comunicação** lidera porque 717 proposições (11% do total) são
  renovações de concessão de rádio e TV, que precisam de aprovação do Congresso
  por decreto legislativo

### Limitações

- **Ementas sem conteúdo**, como "Altera a Lei nº 9.605, de 12 de fevereiro de 1998.",
  recebem um tema praticamente aleatório: o modelo não sabe qual é o assunto
  daquela lei.
- **Ementas com vários assuntos** podem cair no tema secundário. Por exemplo, um
  crédito extraordinário para ministérios foi para Direitos Humanos, mas seria
  Finanças Públicas.
- **Não foi aplicado um corte mínimo de similaridade**: na amostra, as notas dos
  erros (0,29 a 0,34) se sobrepõem às dos acertos com nota baixa (0,27 a 0,34).
  A nota fica gravada para que quem consome os dados possa filtrar as
  classificações menos confiáveis.