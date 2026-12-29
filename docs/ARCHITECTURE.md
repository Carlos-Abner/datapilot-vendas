# Arquitetura e decisões

```mermaid
flowchart TD
    CSV["Dois CSVs públicos no GitHub"] --> PRE["Conferir colunas e valores"]
    PRE --> AUD["Pandas: limpar e auditar"]
    PRE --> MET["Funções de métricas"]
    MET --> UI["Streamlit: painel e filtros"]
    UI --> CHAT["Pergunta no chat"]
    CHAT --> LLM["OpenRouter: seleciona ferramenta"]
    LLM --> MET
    MET --> LLM
    LLM --> CHAT
```

## Fundamentos e modelagem

Uma linha representa um item vendido; `pedido_id` identifica o pedido. Por isso duplicatas exatas são removidas, mas linhas diferentes com mesmo ID podem coexistir. `receita` é calculada por linha; a receita de vendas soma somente linhas concluídas. Contagens de pedidos e clientes usam IDs distintos. A taxa de cancelamento usa como denominador todos os pedidos válidos, independentemente da data.

Produto mais vendido usa soma de `quantidade` nos pedidos concluídos; cidade com maior número de vendas usa contagem distinta de `pedido_id`, diferente do ranking por receita. O público é descrito apenas por cidade, categoria e canal, sem inferências demográficas. Períodos têm limites inclusivos e excluem datas inválidas.

Pedidos mensais contam IDs distintos de pedidos concluídos com data válida. O cruzamento produto × cidade agrega unidades, pedidos e receita; só descreve histórico, sem medir aceitação ou escalabilidade. O agente memoriza os resultados de ferramentas repetidas durante uma consulta, limita chamadas e encerra com uma rodada de síntese sem ferramentas.

O cruzamento produto × mês usa as mesmas linhas concluídas com data válida do gráfico mensal. Permite comparar unidades, pedidos distintos e receita por produto em cada mês sem inferir dados inexistentes.

## Qualidade e segurança

Os dois CSVs são baixados do repositório público e comparados antes das métricas. O segundo preserva todas as células do primeiro e acrescenta apenas mês e receita. Datas inválidas ficam ausentes na tabela em memória e são registradas na auditoria, sem preenchimento artificial. Linhas financeiramente inválidas são excluídas com contagem auditável. O arquivo original permite reproduzir e revisar decisões. O menu de auditoria apresenta apenas totais e regras; os logs técnicos ficam no terminal. O modelo recebe somente resultados das ferramentas escolhidas, e os argumentos de ferramentas são validados antes da execução.

## Integração e limites

O identificador padrão `openrouter/free` restringe o roteamento a modelos gratuitos com os recursos exigidos pela requisição. Apenas esse roteador ou IDs terminados em `:free` são aceitos. O ciclo limita a três rodadas e cinco chamadas por rodada; uma indisponibilidade da API resulta em mensagem compreensível. Não há previsão, classificação ou treinamento de ML; criar cinco módulos preditivos ou divisão estratificada para esta base descritiva não atenderia ao objetivo do exercício.

## Execução e memória

Os dois CSVs pequenos são mantidos em cache pelo Streamlit por até cinco minutos. A aplicação não cria cópias grandes por pergunta. O SDK é aberto por gerenciador de contexto para liberar recursos de rede ao final da chamada. O processo do Streamlit gerencia memória e encerra ao interromper `streamlit run main.py`.
