# DataPilot · vendas com dados e IA

Aplicação de portfólio para o desafio da DIO: prepara um CSV de vendas, audita a qualidade dos dados, exibe indicadores em Streamlit e responde perguntas em português por meio de ferramentas chamadas pelo OpenRouter. **Os valores são calculados em Python; o modelo apenas escolhe ferramentas e explica seus resultados.**

## O que existe no projeto

| Caminho | Função |
| --- | --- |
| `data/vendas.csv` | Base original fornecida no desafio, preservada para auditoria |
| `src/datapilot/preprocess.py` | Contrato de colunas, limpeza, validação e relatório de qualidade |
| `src/datapilot/metrics.py` | Funções de indicadores e seleção por período |
| `src/datapilot/llm.py` | SDK OpenRouter, ferramentas permitidas e ciclo de chamadas |
| `src/datapilot/app.py` | Painel, filtros, gráficos e conversa Streamlit |
| `main.py` | Ponto de entrada da interface |
| `scripts/prepare_data.py` | Gera os arquivos processados a partir do dado original |
| `data_processed/vendas_clean.csv` | Base original acrescida somente de `mes` e `receita` |
| `data_processed/audit.json` | Quantidade de problemas e regras aplicadas |
| `tests/` | Testes de limpeza, métricas, filtro, período e chamada de ferramenta |
| `docs/ARCHITECTURE.md` | Fluxo, regras e limites do escopo |

## Instalação e execução

Requer Python 3.11, 3.12 ou 3.13; recomendamos **Python 3.12** para reproduzir os testes. Python 3.15 não foi testado com as dependências fixadas neste projeto. No PowerShell, confira as instalações com `py -0p`. Na raiz do projeto, crie um ambiente novo com 3.12:

```bash
py -3.12 -m venv .venv312
```

No PowerShell, use diretamente o Python do novo ambiente, sem precisar ativá-lo:

```bash
.\.venv312\Scripts\python.exe -m pip install --upgrade pip
.\.venv312\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv312\Scripts\python.exe scripts/prepare_data.py
.\.venv312\Scripts\python.exe -m pytest -q
.\.venv312\Scripts\python.exe -m streamlit run main.py
```

O painel funciona sem chave de API. Para ativar o chat, copie `.env.example` para `.env` e preencha `OPENROUTER_API_KEY` com sua chave pessoal. Mantenha `OPENROUTER_MODEL=openrouter/free`. O `.env` está no `.gitignore` e não deve ser publicado. Modelos alternativos só são aceitos quando o identificador termina em `:free`; verifique o suporte a ferramentas antes de trocar o modelo.

No `.env` da raiz, os nomes das variáveis devem ser exatamente `OPENROUTER_API_KEY` e `OPENROUTER_MODEL` (não `ROUTER_MODEL`). Salve o arquivo e reinicie o Streamlit após mudar a chave. A aplicação lê esse `.env` explicitamente e substitui eventuais valores antigos herdados do terminal. Não compartilhe capturas que mostrem a chave.

Execute **um comando por vez** e espere o prompt `PS ...>` retornar. Se `py -3.12` não estiver instalado, instale Python 3.12 pelo site oficial e abra um terminal novo. No VS Code, selecione o interpretador `.venv312\Scripts\python.exe` em **Python: Select Interpreter**.

Ao abrir, a aplicação busca **os dois CSVs públicos diretamente no GitHub** (`data/vendas.csv` e `data_processed/vendas_clean.csv` no ramo `main`). Confere se todas as células originais foram preservadas e se `mes` e `receita` correspondem aos valores calculados. Se os arquivos estiverem inacessíveis ou divergirem, mostra um erro; a leitura é atualizada em até cinco minutos. A conexão com a internet é necessária para o painel.

## Indicadores e filtros

O menu **Painel** mostra receita total, pedidos concluídos, ticket médio, receita média por cliente, gráfico mensal e cinco cidades com maior receita. Um filtro de categorias na barra lateral afeta **o painel e o chat**. Sem categoria marcada, todas são consideradas.

- Receita: soma de `quantidade × preco_unitario` somente nos pedidos concluídos.
- Pedidos: número de IDs distintos de pedidos concluídos.
- Ticket médio: receita ÷ número de pedidos concluídos.
- Receita por cliente (**métrica nova**): receita ÷ número de clientes distintos em pedidos concluídos.
- Taxa de cancelamento: IDs distintos cancelados ÷ IDs distintos totais × 100; inclui pedidos com data inválida.
- Gráfico mensal: apenas pedidos concluídos com data válida; o **top 5 cidades** é o gráfico novo.
- Recorte por período: datas inicial e final inclusivas; pedidos com data inválida não integram esse recorte.

## Converse com os dados

O modelo seleciona uma das funções permitidas: `sales_summary`, `monthly_revenue`, `monthly_orders` (pedidos por mês), `cancellation_rate`, `top_cities` (receita), `top_cities_by_orders` (número de pedidos), `top_products` (unidades), `products_by_city` (produto × cidade), `products_by_month` (produto × mês), `audience_summary` (clientes por cidade, categoria e canal) e `period_summary(start, end)` (**nova intenção com parâmetros**). Pode chamar mais de uma para perguntas compostas. Perguntas úteis:

1. “Qual é a receita total e o ticket médio?”
2. “Qual foi a taxa de cancelamento?”
3. “Quais são as cinco cidades com maior receita?”
4. “Quanto vendemos entre 2025-02-01 e 2025-02-28?”
5. “Qual cidade teve mais pedidos e qual produto vendeu mais unidades?”
6. “Como se distribuem os clientes e pedidos por canal e categoria?”
7. “Qual mês teve mais pedidos concluídos?”
8. “Qual produto vendeu mais unidades em cada cidade?”
9. “Qual mês teve mais vendas por produto?”

“Público” aqui significa somente os recortes observados de clientes e vendas. A base não contém idade, gênero ou perfil comportamental. A cidade com mais pedidos pode ser diferente da cidade com maior receita; o chat usa ferramentas distintas para essas perguntas.

Unidades vendidas não medem aceitação do público nem escalabilidade operacional. Sem custo e despesas não se calcula lucratividade. Com apenas 30 pedidos de um ano, o app informa histórico observado e não divulga uma previsão numérica para o próximo ano como se fosse confiável. O chat evita refazer chamadas idênticas e, ao atingir o limite de etapas, solicita uma resposta final com os dados já calculados.

Não há chave nem conexão externa nos testes. Chamadas gratuitas podem ser lentas ou falhar por limite do provedor; nesse caso, o painel permanece disponível. O histórico de conversa fica somente na sessão atual do Streamlit.

## Dados e auditoria

A base contém 30 linhas e uma data inválida (`PED-0017`, cancelado). Essa linha continua na contagem de cancelamentos, mas não ganha um mês inventado. O CSV com duas colunas adicionais **preserva os dez campos originais exatamente**; a limpeza de espaços, status e tipos acontece em memória para os cálculos. Apenas duplicatas exatas são removidas, e registros sem ID, status conhecido, quantidade positiva ou preço não negativo são rejeitados com contagem auditável. Consulte `data_processed/audit.json` para os totais verificados. O CSV original nunca é sobrescrito.

O CSV com as colunas adicionais é uma **saída gerada**: a aplicação confere os dois arquivos no GitHub e executa a limpeza sobre o original em memória. Para repetir a exportação local antes de atualizar o GitHub, rode `.\.venv312\Scripts\python.exe scripts/prepare_data.py`.

## Evidências para a DIO

Depois de executar o aplicativo com sua chave, capture o Painel e uma conversa real com resposta baseada em ferramenta. Salve as imagens em `docs/` e inclua os links aqui antes de submeter o repositório. Este projeto não apresenta capturas simuladas como evidência de execução da API.

## Segurança e escopo

Não há treinamento de modelos preditivos neste desafio: divisão estratificada, imputação de treino e prevenção de *data leakage* não se aplicam ao cálculo descritivo do CSV. Campos inválidos são auditados em vez de imputados. O chat só pode executar funções locais da lista permitida; não recebe código para executar nem acesso ao arquivo completo. A chave permanece no ambiente, e os logs técnicos ficam no terminal, sem despejar segredos na interface.
