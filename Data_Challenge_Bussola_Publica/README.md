# Bússola Pública

Pipeline de dados que coleta, organiza, classifica por tema e resume com IA a atividade
da Câmara dos Deputados, transformando dados públicos em inteligência legislativa
pronta para virar produto.

> **Painel Executivo ao Vivo (Explorador Web):** [https://ludnoe.github.io/bussola-publica-dash/](https://ludnoe.github.io/bussola-publica-dash/)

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
- Resumo executivo em 3 linhas (`resumo_ia`) com `gpt-4o-mini` e prompt anti-alucinação para `PL`, `PLP`, `PEC` e `MPV` relevantes
- Alertas semanais com as 5 proposições mais relevantes via **E-mail** e **Telegram**
- **Explorador Executivo ao Vivo** publicado no GitHub Pages e conectado à Data API somente leitura (RLS) do Supabase
- Tudo orquestrado pelo n8n, rodando em Docker, com os dados no Supabase (PostgreSQL)

## Como o projeto resolve cada gargalo

| Gargalo | Solução |
|---|---|
| Não existe base de dados; os analistas usam planilhas pessoais | Banco PostgreSQL (Supabase) com camadas Bronze, Silver e Ouro, alimentado automaticamente todo dia às 6h |
| Não há histórico organizado | A camada Ouro faz *upsert*: atualiza o que mudou e nunca apaga o que já foi carregado, então o histórico só cresce |
| A classificação por tema é inconsistente: cada analista chama do que quer | Classificação automática em 13 temas fixos, com o mesmo critério para todas as proposições: embeddings da OpenAI + uma regra de texto para homenagens |
| Ementas técnicas são longas e difíceis de ler rápido | Camada generativa (`gpt-4o-mini`) gera resumos em 3 linhas restritos exclusivamente aos fatos da ementa |
| Os alertas dependem da memória do analista | Envio automático semanal (E-mail e Telegram) com as 5 proposições mais relevantes e seus resumos |
| Nenhum indicador é medido | Tabelas fato e dimensão modeladas + Painel Web ao vivo com proposições por tema, votos nominais por partido e cota parlamentar |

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
        IA["Camada IA 1<br/>embeddings + regra de homenagens"]
        RES["Camada IA 2<br/>resumo 3 linhas (gpt-4o-mini)"]
    end

    subgraph SUPA["Supabase · PostgreSQL"]
        SS[("schema silver")]
        SO[("schema ouro")]
        REST["Data API Somente Leitura (RLS)"]
    end

    OPENAI["OpenAI<br/>text-embedding-3-small + gpt-4o-mini"]
    DASH["Explorador Web<br/>GitHub Pages"]

    subgraph ALERTAS["n8n · alerta semanal"]
        TOP["Top 5 da semana"]
        GM["E-mail via Gmail"]
        TG["Bot no Telegram"]
    end

    API --> BR
    ARQ --> BR
    BR --> SI --> OU --> LB --> IA --> RES
    SI -. substitui .-> SS
    OU -. upsert .-> SO
    IA -. gera embeddings .-> OPENAI
    IA -. grava tema .-> SO
    RES -. gera resumo .-> OPENAI
    RES -. grava resumo_ia .-> SO
    SO --> TOP
    TOP --> GM
    TOP --> TG
    SO --> REST --> DASH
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
        text resumo_ia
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
| `fato_proposicoes` | uma proposição | `tema`, `similaridade_tema` e `resumo_ia` são preenchidos pela Camada IA |
| `fato_votacoes` | o voto de um deputado em uma votação | chave composta: `id_votacao` + `id_deputado`; só entram votações nominais |
| `fato_despesas` | um documento de despesa da cota parlamentar | |

Somente `dim_deputados → dim_partidos` tem chave estrangeira no banco.
As demais ligações são lógicas (feitas por `join`), sem constraint.


## Camada de IA: classificação por tema e resumo executivo

### Como funciona a classificação por tema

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

### Resumo executivo em 3 linhas (`resumo_ia`)

Na sequência da classificação, o fluxo seleciona em lotes controlados (nó `Limit 1` + `Execute Once`) até 25 proposições com `resumo_ia IS NULL` priorizando `PEC`, `MPV`, `PLP` e `PL` (excluindo homenagens por FinOps) e chama o modelo `gpt-4o-mini` com prompt anti-alucinação:

- Estruturado em 3 linhas curtas (o que propõe, público/setor e escopo/restrição)
- Travado exclusivamente aos fatos presentes na ementa oficial (quando uma informação não existe na ementa, o modelo explicita `"Não especificado na ementa"`)
- Exibido diretamente no **Explorador Web**, no **E-mail semanal** e nos alertas do **Telegram**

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

![Distribuição das proposições por tema](docs/imagens/05_distribuicao_temas.png)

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


## Decisões técnicas

### Dados e armazenamento

| Decisão | Por quê |
|---|---|
| Arquitetura em camadas Bronze, Silver e Ouro | Separa o dado bruto (que permite reprocessar), a preparação e o dado modelado para consumo. Um erro de transformação não exige baixar tudo da API de novo. |
| Bronze em arquivos JSON no disco, e não no banco | O Supabase gratuito tem limite de 500 MB. Tirar a camada Bronze do banco reduziu o uso de 268 MB para 177 MB. |
| Bronze guarda só os últimos 7 arquivos por endpoint | O suficiente para reprocessar uma semana, sem acumular arquivos indefinidamente. |
| Silver é substituída a cada execução; Ouro faz *upsert* | A Silver é só área de preparação. A Ouro guarda o histórico: atualiza o que mudou e nunca apaga o que já existe. |
| *Upsert* com `WHERE ... IS DISTINCT FROM` | Só reescreve linhas que realmente mudaram. No plano Nano do Supabase, reescrever centenas de milhares de linhas iguais todo dia esgotava o orçamento de Disk IO e deixava o banco instável. |
| Janela diária de 30 dias, e não carga do ano inteiro | Garante os 30 dias exigidos e capta atualizações tardias da API. Como o *upsert* é idempotente, a sobreposição entre dias não duplica dados. |
| Colunas de texto livre como `text`, e não `varchar(n)` | Descrições de votações e despesas ultrapassavam o tamanho fixo e quebravam a carga. |
| Exposição Data API com RLS `SELECT` apenas no schema `ouro` | Permite que o Explorador Web consulte os indicadores em tempo real direto no navegador sem expor chaves administrativas nem os schemas `silver`/`bronze`. |

### Orquestração e confiabilidade

| Decisão | Por quê |
|---|---|
| n8n self-hosted em Docker, e não n8n Cloud | O pipeline executa scripts Python, e o n8n Cloud não permite rodar comandos. A imagem oficial do n8n foi estendida com o `uv` para instalar as dependências Python. |
| `uv` com `uv.lock` | Ambiente reprodutível: o container instala exatamente as mesmas versões de bibliotecas usadas no desenvolvimento. |
| Data de referência (`data_fim`) definida no n8n e passada aos scripts por parâmetro | Todas as camadas processam a mesma data, e é possível reprocessar um dia passado só mudando o parâmetro. |
| Erros falham de forma explícita | Requisições à API têm até 5 tentativas com espera e, se todas falharem, o script encerra com erro em vez de seguir com dados vazios. A carga da Ouro roda em uma transação: ou grava tudo, ou nada. |
| Camada de IA encadeada logo após o pipeline | Garante que a classificação sempre rode depois da chegada dos dados novos. Se a OpenAI falhar, os dados da Ouro já estão salvos, e a execução do dia seguinte classifica o que ficou pendente (`tema is null`). |
| *Retry On Fail* nos nós da OpenAI e do e-mail | Instabilidades momentâneas são resolvidas com novas tentativas na própria chamada, sem lógica extra no fluxo. |

### Camada de IA

| Decisão | Por quê |
|---|---|
| Embeddings + similaridade para classificação e `gpt-4o-mini` para resumo | Embeddings são determinísticos e muito baratos (~1 centavo de dólar para 6 mil textos); o `gpt-4o-mini` atua apenas nos resumos executivos de 3 linhas. |
| Embeddings não são salvos no banco | Cada vetor ocupa cerca de 6 KB por linha. Com o limite de 500 MB, só o tema e a nota de similaridade são gravados. |
| Processamento em lotes de 500 (temas) e 25 (resumos com `Limit 1`) | Controla memória/custos e impede loops multiplicados entre nós no n8n. |
| Classificar apenas atos substantivos e resumir `PL`, `PLP`, `PEC` e `MPV` fora de Homenagens | Evita gastar tokens em requerimentos burocráticos e homenagens, direcionando a camada generativa para proposições de maior impacto (FinOps). |
| Regra de texto para Homenagens | Ver a seção Camada de IA: o tema descreve um tipo de ato, não um assunto, e confundia o embedding. |

### Alertas semanais (E-mail e Telegram)

| Decisão | Por quê |
|---|---|
| Relevância por pontuação: 10 por votação na semana + peso do tipo (PEC 5, MPV 4, PLP 3, PL 2, demais 1) | Usar só votações deixava o relatório com menos de 5 itens em semanas de pouca votação. A pontuação prioriza as proposições votadas e completa com as recém-apresentadas de maior peso. |
| Renovações de concessão de rádio e TV excluídas do Top 5 | São atos burocráticos e numerosos; não devem ocupar o lugar das proposições relevantes. |
| Envio paralelo em E-mail HTML e Telegram com `resumo_ia` e link oficial | O e-mail traz a ementa + bloco de resumo executivo; o Telegram prioriza o resumo em 3 linhas para leitura rápida no celular. |


## Como rodar

### Pré-requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- Um banco PostgreSQL (o projeto usa o [Supabase](https://supabase.com), plano gratuito)
- Uma chave de API da [OpenAI](https://platform.openai.com) (para a camada de IA)
- Uma conta Gmail com [senha de app](https://myaccount.google.com/apppasswords) (para o e-mail semanal)
- Um bot no Telegram criado via `@BotFather` e seu `Chat ID` (para os alertas no Telegram)

### 1. Clonar o repositório

```bash
git clone https://github.com/ArielAzevedo1997/projetos-pos-graduacao.git
cd projetos-pos-graduacao/Data_Challenge_Bussola_Publica
```

### 2. Criar as tabelas e liberar leitura para o Dash

No SQL Editor do banco, execute o conteúdo de `DDLs/ddls_criacao`. Ele cria os
schemas `silver` e `ouro`, adiciona a coluna `resumo_ia` e configura as políticas RLS de leitura (`SELECT`) no schema `ouro`.
Em **Project Settings → Data API → Exposed schemas** no Supabase, inclua o schema `ouro` caso utilize o Explorador Web.

### 3. Configurar a conexão com o banco

Crie um arquivo `.env` na pasta `Data_Challenge_Bussola_Publica`:

```
user=seu_usuario
password=sua_senha
host=seu_host
port=5432
dbname=postgres
```

O `.env` está no `.gitignore` e nunca deve ser enviado ao GitHub.

### 4. Subir o n8n

```bash
docker compose up -d --build
```

A imagem é a oficial do n8n com o `uv` adicionado. A pasta do projeto é montada no
container em `/projeto`, e os scripts Python são executados pelo nó *Execute Command*.
Na primeira execução, o `uv` instala as dependências automaticamente.

Acesse `http://localhost:5678` e crie o usuário do n8n.

### 5. Importar o workflow e criar as credenciais

1. No n8n, crie um workflow vazio, abra o menu **⋯** e use **Import from File**
   com o arquivo `n8n/pipeline_bussola_publica.json`.
2. Crie as quatro credenciais e associe aos nós que as usam:
   - **Postgres**: os mesmos dados do `.env`. No Supabase, ative *Ignore SSL Issues*.
   - **OpenAI**: sua chave de API (usada nos nós de Embeddings e em *Gerar Resumo IA*).
   - **SMTP**: host `smtp.gmail.com`, porta `465`, SSL ligado, seu Gmail e a senha de app.
   - **Telegram API**: o token do seu bot gerado no `@BotFather` e o `Chat ID` no nó *Enviar Telegram*.
3. No nó **Enviar E-mail**, troque os campos *From Email* e *To Email*.
4. Clique em **Publish**. Os agendamentos só disparam com o workflow publicado,
   e com o container em execução nos horários agendados.

### Rodar sem o n8n (opcional)

Para executar as camadas manualmente, com Python 3.14:

```bash
uv sync
uv run camada_bronze.py --data_fim 2026-12-01
uv run camada_silver.py --data_fim 2026-12-01
uv run camada_ouro.py
```

Sem o `uv`: `pip install -r requirements.txt` e troque `uv run` por `python`.

## Resultados

**Explorador Executivo ao Vivo (Dashboard Web):**
- Acesse em produção: **[https://ludnoe.github.io/bussola-publica-dash/](https://ludnoe.github.io/bussola-publica-dash/)**

**Workflow no n8n**, com os três fluxos: pipeline diário, classificação/resumo por IA e alertas semanais (E-mail + Telegram):

![Workflow do n8n](docs/imagens/01_workflow_n8n.png)

**Execução agendada concluída com sucesso** (11/12, antes da inclusão da camada de resumo e do Telegram):

![Execução bem-sucedida no n8n](docs/imagens/02_execucao_sucesso_n8n.png)

**E-mail semanal** com as 5 proposições mais relevantes:

![E-mail semanal](docs/imagens/03_email_semanal.png)

**Alerta semanal com resumo por IA**, no e-mail (à esquerda) e no grupo do Telegram (à direita). Quando a ementa não traz uma informação, o resumo diz "Não especificado na ementa" em vez de inventar:

![Alerta semanal no e-mail e no Telegram](docs/imagens/07_alertas_email_telegram.png)

**Cobertura de 30 dias** de dados no banco:

![Cobertura de 30 dias](docs/imagens/04_banco_30_dias.png)

## Acesso ao banco (somente leitura)

O banco pode ser consultado com um usuário que só tem permissão de leitura no
schema `ouro`:

| Campo | Valor |
|---|---|
| Host | `aws-1-us-west-2.pooler.supabase.com` |
| Porta | `5432` |
| Banco | `postgres` |
| Usuário | `leitor_bussola.bxbevbngfrhcembzisqo` |
| Senha | `LEITOR_BUSSOLA_SUPABASE` |

Exemplo de consulta:

```sql
select tema, count(*) from ouro.fato_proposicoes group by tema order by 2 desc;
```

## Evoluções entregues & Próximos passos

### Já implementado nesta entrega unificada
- ✅ **Dashboard sobre a camada Ouro (Explorador Web):** publicado no GitHub Pages (`https://ludnoe.github.io/bussola-publica-dash/`) com indicadores por tema, votos nominais por partido, cota parlamentar e busca com resumos IA
- ✅ **Alertas pelo Telegram:** nó integrado em paralelo ao e-mail semanal no n8n
- ✅ **Resumos executivos em 3 linhas (`resumo_ia`):** gerados via `gpt-4o-mini` com prompt anti-alucinação e filtro FinOps

### Próximos passos futuros
- **E-mail personalizado por cliente**, filtrando os temas de interesse de cada um
- **Melhorar a classificação** de ementas pouco informativas, usando o texto
  integral da proposição, e medir a qualidade com uma amostra rotulada maior
- **Incluir votações simbólicas**, que hoje ficam de fora por não terem votos individuais
- **Hospedar o n8n em um servidor na nuvem**, para não depender de um computador
  ligado no horário do agendamento

## Apresentação

Apresentação executiva em 6 slides: o problema, como o pipeline resolve, a camada de IA, o resultado e os próximos passos.

- [PowerPoint](docs/apresentacao/apresentacao_bussola_publica.pptx), com roteiro de fala nas anotações de cada slide
- [HTML](docs/apresentacao/apresentacao_bussola_publica.html): baixe o arquivo e abra no navegador (setas para navegar, `F` para tela cheia)

## Autoria (Dupla)
- **Ariel Azevedo** (`@ArielAzevedo1997`) — Engenharia de Dados em Camadas (Bronze/Silver/Ouro), Docker + n8n, Classificação Híbrida (Embeddings + Regex) e E-mail Semanal
- **Danilo Sabino** (`@ludnoe`) — Camada Generativa (`resumo_ia` anti-alucinação), Alertas no Telegram, Exposição Data API (RLS) e Explorador Web (`bussola-publica-dash`)
