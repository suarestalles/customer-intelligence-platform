# Customer Clustering — Olist Marketing Analytics

## 1. Objetivo

Investigar se técnicas de aprendizado não supervisionado conseguem identificar grupos de clientes com comportamentos semelhantes de compra, utilizando dados históricos do dataset Olist.

A análise busca complementar a segmentação RFM já desenvolvida no projeto, identificando padrões que possam apoiar estratégias de Marketing, retenção e relacionamento com clientes.

**Pergunta de negócio:**

> É possível identificar grupos de clientes com comportamentos de compra semelhantes que apresentem diferenças relevantes de recência, frequência e valor histórico?

O experimento utiliza K-Means e compara diferentes quantidades de clusters, avaliando qualidade estatística, estabilidade e relevância comercial.

## 2. Fonte de dados e população

Fonte: modelo `dbt_dev.customer_features`, no Data Warehouse DuckDB.

População analisada:

- 93.358 clientes.
- Apenas clientes elegíveis presentes no modelo de características de clientes.
- Métricas construídas a partir de pedidos entregues.
- Valores monetários representam o valor histórico dos produtos, em reais (R$).

### Diagnóstico das variáveis

| Variável | Média | Mediana | Mínimo | Máximo |
|---|---:|---:|---:|---:|
| Recency (dias) | 237,48 | 218 | 0 | 713 |
| Frequency (pedidos) | 1,03 | 1 | 1 | 15 |
| Monetary (R$) | 165,20 | 107,78 | 0 | 13.664,08 |

A distribuição apresenta forte concentração de clientes com apenas uma compra:

- 90.557 clientes fizeram uma única compra.
- 2.801 clientes fizeram compras recorrentes.
- Aproximadamente 97% dos clientes são compradores de uma única compra.

Frequency e Monetary apresentam forte assimetria positiva, justificando a avaliação de transformações antes da aplicação do algoritmo.

## 3. Seleção e preparação das variáveis

Foram utilizadas três variáveis:

- `recency`: dias desde a última compra entregue até a data de referência.
- `frequency`: quantidade de pedidos entregues.
- `monetary`: valor histórico dos produtos comprados.

### Variáveis excluídas

| Variável | Justificativa |
|---|---|
| `total_orders` | Redundante com `frequency` |
| `total_spent` | Redundante com `monetary` |
| `average_order_value` | Forte correlação com `monetary` (aproximadamente 0,983) |
| `total_items` | Correlação moderada com `frequency` (aproximadamente 0,437) |
| Scores RFM | Derivados das próprias variáveis e das regras de segmentação existentes |
| Segmento RFM | Não utilizado como variável de treinamento |

A exclusão dos scores e segmentos RFM evita que as regras da segmentação anterior influenciem diretamente a formação dos clusters.

### Transformações

Foram aplicadas:

1. `log1p` em `frequency` e `monetary`.
2. `StandardScaler` nas três variáveis.

A transformação logarítmica reduz a influência das caudas longas das distribuições e permite manter valores monetários iguais a zero.

A padronização coloca as variáveis em escalas comparáveis, importante porque K-Means utiliza distâncias para atribuir clientes aos grupos.

Nenhum cliente foi removido automaticamente como outlier.

## 4. Algoritmo e avaliação

Algoritmo: K-Means.

Configuração:

- `random_state=42`
- `n_init=20`
- Quantidade de clusters avaliada: K=2 até K=8.
- Silhouette calculado com amostra de até 10.000 clientes.

### Métricas

- **Inertia:** soma das distâncias quadráticas dos pontos aos seus respectivos centros. Valores menores indicam clusters mais compactos, mas tendem a diminuir quando K aumenta.
- **Silhouette:** avalia coesão interna e separação entre grupos. Valores maiores são preferíveis.
- **Calinski-Harabasz:** compara dispersão entre e dentro dos clusters. Valores maiores são preferíveis.
- **Davies-Bouldin:** avalia similaridade entre clusters. Valores menores são preferíveis.

### Resultados

| K | Inertia | Silhouette | Calinski-Harabasz | Davies-Bouldin |
|---:|---:|---:|---:|---:|
| 2 | 190.196,86 | 0,7070 | 44.115,19 | 0,4757 |
| 3 | 126.271,34 | 0,3597 | 56.855,29 | 0,9189 |
| 4 | 85.782,58 | 0,3709 | 70.480,82 | 0,7860 |
| 5 | 70.388,64 | 0,3566 | 69.524,93 | 0,8398 |
| 6 | 59.335,19 | 0,3453 | 69.458,98 | 0,8633 |
| 7 | 50.742,63 | 0,3573 | 70.317,67 | 0,7687 |
| 8 | 45.167,27 | 0,3438 | 69.357,95 | 0,7935 |

K=2 apresentou a melhor Silhouette e o menor Davies-Bouldin. Entretanto, separa essencialmente clientes recorrentes dos clientes de uma única compra.

K=4 apresentou o melhor Calinski-Harabasz e uma divisão mais detalhada dos compradores de uma única compra.

Nenhuma métrica isolada foi utilizada para determinar a configuração final.

## 5. Perfil dos clusters

### K=2

| Cluster | Clientes | % da base | Recency mediana | Frequency mediana | Monetary mediana |
|---|---:|---:|---:|---:|---:|
| 0 | 2.801 | 3,00% | 199 | 2 | R$ 225,55 |
| 1 | 90.557 | 97,00% | 219 | 1 | R$ 105,39 |

O modelo separou exatamente os clientes recorrentes dos clientes com uma única compra.

Embora estatisticamente bem separado, esse resultado acrescenta pouca informação em relação às análises de frequência já realizadas.

### K=4 — configuração principal

| Cluster | Clientes | % da base | Recency mediana | Frequency mediana | Monetary mediana |
|---|---:|---:|---:|---:|---:|
| 0 | 27.733 | 29,71% | 170 | 1 | R$ 211,89 |
| 1 | 2.801 | 3,00% | 199 | 2 | R$ 225,55 |
| 2 | 35.970 | 38,53% | 146 | 1 | R$ 66,50 |
| 3 | 26.854 | 28,76% | 418 | 1 | R$ 97,79 |

Interpretação:

- **Cluster 0:** compradores de uma única compra, com maior valor histórico.
- **Cluster 1:** clientes recorrentes.
- **Cluster 2:** compradores de uma única compra, com menor valor histórico e recência relativamente recente.
- **Cluster 3:** compradores de uma única compra, com maior tempo desde a última compra.

Essas descrições são interpretações dos perfis observados, não nomes ou classificações produzidos pelo algoritmo.

### K=7 — configuração complementar

| Cluster | Clientes | % da base | Recency mediana | Frequency mediana | Monetary mediana |
|---|---:|---:|---:|---:|---:|
| 0 | 20.027 | 21,45% | 143 | 1 | R$ 49,03 |
| 1 | 2.801 | 3,00% | 199 | 2 | R$ 225,55 |
| 2 | 19.123 | 20,48% | 265 | 1 | R$ 119,56 |
| 3 | 19.224 | 20,59% | 82 | 1 | R$ 141,55 |
| 4 | 13.326 | 14,27% | 416 | 1 | R$ 57,09 |
| 5 | 10.465 | 11,21% | 458 | 1 | R$ 177,48 |
| 6 | 8.392 | 8,99% | 187 | 1 | R$ 429,09 |

K=7 subdivide os clientes em grupos mais específicos.

Destaques:

- Cluster 6: 8,99% dos clientes e gasto mediano de R$ 429,09.
- Cluster 5: clientes com maior tempo desde a última compra e valor histórico relativamente alto.
- Cluster 4: clientes inativos com baixo valor histórico.
- Cluster 3: clientes com menor recência mediana.

A maior granularidade permite análises mais específicas, mas também aumenta a complexidade de interpretação.

## 6. Estabilidade dos clusters

Foram realizados dois experimentos de estabilidade utilizando Adjusted Rand Index (ARI).

O ARI compara a concordância entre agrupamentos sem depender dos números atribuídos aos rótulos dos clusters.

Valores próximos de 1 indicam alta concordância entre as partições.

### 6.1 Estabilidade por inicialização

Cinco valores de `random_state` foram utilizados para cada configuração, produzindo dez comparações por K.

| K | Comparações | ARI médio | ARI mínimo | ARI máximo |
|---:|---:|---:|---:|---:|
| 4 | 10 | 0,9888 | 0,9803 | 0,9962 |
| 7 | 10 | 0,9723 | 0,9540 | 0,9980 |

Ambas as configurações apresentaram alta concordância. K=4 foi ligeiramente mais estável.

### 6.2 Estabilidade por amostragem

O segundo experimento treinou cada modelo com 80% dos clientes, recalculando o pré-processamento em cada amostra.

Depois, cada modelo classificou a população completa, permitindo comparar as partições.

| K | Fração de treinamento | Comparações | ARI médio | ARI mínimo | ARI máximo |
|---:|---:|---:|---:|---:|---:|
| 4 | 80% | 10 | 0,9943 | 0,9905 | 0,9974 |
| 7 | 80% | 10 | 0,9552 | 0,9257 | 0,9871 |

K=4 apresentou estabilidade muito alta diante das mudanças na amostra.

K=7 também apresentou boa estabilidade, mas com maior sensibilidade à composição dos clientes.

Esses experimentos avaliam estabilidade diante de inicializações e amostras específicas. Não demonstram estabilidade temporal ou generalização para outros períodos e populações.

## 7. Comparação com a segmentação RFM

O K-Means foi comparado com a segmentação RFM de sete grupos desenvolvida anteriormente.

A comparação foi realizada por tabelas cruzadas, analisando a composição RFM de cada cluster.

### K=4

Principais relações observadas:

- Cluster 0: 76,14% High Value One-Time.
- Cluster 1: 51,87% Loyal High Value.
- Cluster 2: 59,77% Recent One-Time Buyers.
- Cluster 3: 69,92% Low Value Inactive.

O K-Means reuniu segmentos RFM diferentes quando os clientes apresentavam características contínuas semelhantes.

### K=7

A configuração mais granular permitiu observar relações adicionais:

- Cluster 3: 56,32% High Value One-Time e 43,68% Recent One-Time Buyers.
- Cluster 4: 100% Low Value Inactive.
- Cluster 5: 75,77% At Risk High Value.
- Cluster 6: 73,68% High Value One-Time.

A comparação demonstra que as duas abordagens organizam os clientes de maneiras diferentes.

O RFM utiliza pontuações discretas e regras de negócio. O K-Means utiliza distâncias entre variáveis contínuas.

A segmentação RFM não é um rótulo de referência independente, pois foi construída a partir das mesmas características comportamentais. Portanto, essa comparação serve para interpretação, não para afirmar superioridade estatística de um método sobre o outro.

## 8. Análise de valor histórico

O valor histórico foi calculado pela soma de `monetary` dentro de cada cluster.

### K=4

| Cluster | Clientes | % dos clientes | Valor histórico | % do valor histórico |
|---|---:|---:|---:|---:|
| 0 | 27.733 | 29,71% | R$ 8.868.503,37 | 57,50% |
| 1 | 2.801 | 3,00% | R$ 864.357,21 | 5,60% |
| 2 | 35.970 | 38,53% | R$ 2.503.292,95 | 16,23% |
| 3 | 26.854 | 28,76% | R$ 3.186.308,24 | 20,66% |

O Cluster 0 representa aproximadamente 30% dos clientes e concentra 57,50% do valor histórico.

Isso indica um grupo de grande relevância econômica, embora a frequência mediana seja de apenas uma compra.

### K=7

| Cluster | Clientes | % dos clientes | Valor histórico | % do valor histórico |
|---|---:|---:|---:|---:|
| 0 | 20.027 | 21,45% | R$ 998.299,31 | 6,47% |
| 1 | 2.801 | 3,00% | R$ 864.357,21 | 5,60% |
| 2 | 19.123 | 20,48% | R$ 2.489.834,44 | 16,14% |
| 3 | 19.224 | 20,59% | R$ 2.936.376,63 | 19,04% |
| 4 | 13.326 | 14,27% | R$ 774.436,12 | 5,02% |
| 5 | 10.465 | 11,21% | R$ 2.330.105,20 | 15,11% |
| 6 | 8.392 | 8,99% | R$ 5.029.052,86 | 32,61% |

O Cluster 6 concentra 32,61% do valor histórico, apesar de representar apenas 8,99% dos clientes.

Essa concentração reforça a utilidade exploratória da configuração K=7 para identificar clientes de alto valor.

**Limitação:** valor histórico não equivale a lucro ou margem de contribuição. O dataset não oferece todos os custos necessários para calcular rentabilidade por cluster.

## 9. Implicações para Marketing

Os resultados permitem formular hipóteses de estratégias diferentes:

| Perfil observado | Possível estratégia |
|---|---|
| Compradores de alto valor e uma compra | Incentivar uma segunda compra |
| Compradores de alto valor e inativos | Campanhas de recuperação personalizadas |
| Compradores recentes e de menor valor | Nutrição e recomendações |
| Compradores inativos e de baixo valor | Reativação com baixo custo |
| Compradores recorrentes | Fidelização e benefícios |

Essas estratégias são hipóteses baseadas nos perfis observados. Não há evidência experimental de que as campanhas propostas aumentariam vendas ou lucro.

Para validar o impacto, seriam necessários experimentos controlados, como testes A/B, com indicadores de conversão, receita incremental e margem.

## 10. Decisão final

A configuração **K=4 foi escolhida como principal resultado do experimento**.

Justificativas:

1. Apresentou alta estabilidade por inicialização e amostragem.
2. Produziu quatro grupos relativamente grandes e interpretáveis.
3. Permitiu identificar diferenças relevantes de recência e valor histórico.
4. Apresentou menor complexidade operacional e de comunicação que K=7.

K=7 permanece como análise complementar, pois identifica subdivisões econômicas relevantes, especialmente clientes de alto valor.

A segmentação RFM permanece como método principal baseado em regras de negócio. O K-Means não a substitui, mas complementa a análise exploratória.

Nenhum modelo de clustering será integrado a um processo de produção ou campanha automatizada nesta etapa.

## 11. Limitações

- A população apresenta forte concentração de compradores de uma única compra.
- A base representa dados históricos, encerrados em 2018.
- A recência depende da data de referência utilizada na construção das métricas.
- O K-Means pressupõe grupos representáveis por distâncias em espaço numérico.
- A transformação logarítmica e a padronização influenciam a geometria dos agrupamentos.
- O teste de estabilidade não avalia mudanças temporais ou dados de outras populações.
- Os clusters não demonstram causalidade nem garantem resposta a campanhas.
- Não existem dados suficientes para avaliar lucro ou margem por grupo.

## 12. Conclusão

O experimento demonstrou que K-Means consegue produzir grupos de clientes estáveis e interpretáveis a partir das variáveis de recência, frequência e valor monetário.

K=4 oferece uma segmentação compacta e consistente, enquanto K=7 permite uma exploração mais granular da concentração de valor histórico.

A principal contribuição não foi simplesmente encontrar quatro ou sete grupos, mas demonstrar como diferentes métodos de segmentação podem complementar a análise de Marketing.

O resultado será mantido como análise exploratória do projeto Olist Marketing Analytics, sem implantação de campanhas ou previsões automatizadas baseadas nos clusters.
