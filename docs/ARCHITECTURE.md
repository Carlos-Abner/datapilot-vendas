# Arquitetura e decisões

```mermaid
flowchart TD
    CSV["CSV original"] --> PRE["Pandas: validar e limpar"]
    PRE --> AUD["CSV tratado e auditoria"]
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

## Qualidade e segurança

O CSV é validado antes de chegar às métricas. Datas inválidas tornam-se ausentes na base tratada e são registradas na auditoria, sem preenchimento artificial. Linhas financeiramente inválidas são excluídas com contagem auditável. O arquivo original permite reproduzir e revisar decisões. O menu de auditoria apresenta apenas totais e regras; os logs técnicos ficam no terminal. O modelo recebe somente resultados das ferramentas escolhidas, e os argumentos de ferramentas são validados antes da execução.

## Integração e limites

O identificador padrão `openrouter/free` restringe o roteamento a modelos gratuitos com os recursos exigidos pela requisição. Apenas esse roteador ou IDs terminados em `:free` são aceitos. O ciclo limita a três rodadas e cinco chamadas por rodada; uma indisponibilidade da API resulta em mensagem compreensível. Não há previsão, classificação ou treinamento de ML; criar cinco módulos preditivos ou divisão estratificada para esta base descritiva não atenderia ao objetivo do exercício.

## Execução e memória

O CSV pequeno é mantido em cache pelo Streamlit e invalidado quando o arquivo muda. A aplicação não cria cópias grandes por pergunta. O SDK é aberto por gerenciador de contexto para liberar recursos de rede ao final da chamada. O processo do Streamlit gerencia memória e encerra ao interromper `streamlit run main.py`.
