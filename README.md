🏦 Desafio Técnico: Agente Bancário Inteligente - Banco Ágil
Este projeto é uma solução para o desafio de desenvolvimento de um sistema de atendimento ao cliente multiagente para o banco digital fictício, "Banco Ágil".

1. Visão Geral
O projeto consiste em um chatbot de atendimento ao cliente construído em Python, utilizando LangGraph para a orquestração de agentes e Streamlit para a interface do usuário.

O sistema gerencia um fluxo de conversa complexo, onde diferentes "agentes" (módulos de software) assumem o controle da conversa de forma implícita para o usuário, lidando com autenticação, consultas de câmbio, e um fluxo completo de solicitação e reavaliação de crédito.

2. Arquitetura do Sistema
A arquitetura é baseada em um Grafo de Estados (StateGraph) do LangGraph, que funciona como uma máquina de estados finitos.

Estado Central (AgentState): Um único dicionário TypedDict que armazena toda a "memória" da conversa, incluindo dados do cliente, status de autenticação e em qual etapa de um fluxo específico (como crédito ou entrevista) o usuário está.

Nós (Agentes): Cada agente é um "nó" no grafo, implementado como uma função Python:

Agente de Triagem: Valida o CPF e a data de nascimento (lendo clientes.csv) e gerencia o menu principal.

Agente de Câmbio: Busca cotações de moedas usando uma API externa (api.exchangerate-api.com).

Agente de Crédito: Verifica o limite atual, processa solicitações de aumento (lendo score_limite.csv), e registra o pedido (escrevendo em solicitacoes_aumento_limite.csv).

Agente de Entrevista de Crédito: Conduz uma entrevista de 5 perguntas, calcula um novo score e atualiza o clientes.csv com o novo valor.

Fluxo (Arestas):

Um master_router central atua como ponto de entrada (START). Ele lê o AgentState a cada nova mensagem do usuário e decide qual nó (agente) deve ser executado.

Após a execução de qualquer nó, o grafo termina (END), o Streamlit exibe a resposta e o sistema aguarda o próximo input do usuário. Isso resolveu o desafio de loops infinitos e permitiu um fluxo de chat funcional.

3. Funcionalidades Implementadas
[x] Autenticação Segura: Limite de 3 tentativas de login (lendo clientes.csv).

[x] Roteamento de Intenção: O sistema identifica se o usuário deseja "crédito" ou "câmbio" e direciona para o agente correto.

[x] Consulta de Câmbio: Conexão com API externa para cotações em tempo real.

[x] Fluxo de Crédito ( ponta a ponta):

Consulta de limite atual.

Lógica de aprovação/rejeição automática baseada no score (cruzando com score_limite.csv).

Registro de todas as solicitações (aprovadas ou rejeitadas) no arquivo solicitacoes_aumento_limite.csv.

[x] Fluxo de Entrevista (Completo):

Oferece a entrevista em caso de rejeição.

Conduz uma entrevista estruturada de 5 perguntas.

Calcula o novo score do cliente usando a fórmula ponderada fornecida.

Atualiza o clientes.csv com o novo score do cliente.

[x] Redirecionamento Automático: Após a entrevista, o sistema automaticamente redireciona o cliente de volta ao Agente de Crédito para reavaliar o pedido original com o novo score.

[x] Interface de Usuário: Um chat funcional e interativo construído com Streamlit.

4. Desafios Enfrentados e Soluções
Desafio: Ambiente de Desenvolvimento

Problema: A instalação de bibliotecas como langchain falhou devido a erros de compilação do pyarrow (cmake failed).

Solução: O problema foi diagnosticado como o uso de uma versão muito nova e instável do Python (3.14). A solução foi padronizar o ambiente usando uma versão estável (Python 3.11), o que permitiu a instalação correta das dependências.

Desafio: Gerenciamento de Estado do Chat

Problema: O grafo entrava em loops infinitos (GraphRecursionError) ou quebrava (KeyError), pois o agente não "parava" para esperar a resposta do usuário (ex: pedia o CPF e tentava validar a própria pergunta como se fosse o CPF).

Solução: A arquitetura do grafo foi redesenhada. Em vez de os nós se conectarem em loop, um master_router foi definido como ponto de entrada (START). Cada nó de agente (Triagem, Crédito, etc.) agora termina em END. Isso força o grafo a parar após cada resposta, aguardando o próximo input do usuário via Streamlit.

Desafio: Atualização de Dados (CSV)

Problema: O clientes.csv precisava ser modificado em tempo real (para atualizar o score) sem corromper o arquivo.

Solução: Foi implementada a função update_client_score. Ela lê o CSV inteiro para a memória (uma lista de listas), encontra a linha do cliente e a coluna "score", atualiza esse valor, e então reescreve o arquivo clientes.csv inteiro com os dados atualizados.

5. Escolhas Técnicas e Justificativas
LangGraph: Escolhido pela sua capacidade explícita de gerenciar estado (StateGraph) e fluxos cíclicos (ex: Crédito -> Entrevista -> Crédito), o que era uma necessidade central do desafio.

Streamlit: Utilizado conforme a especificação, provando ser uma ferramenta extremamente rápida para prototipar a interface de chat.

Lógica Pura em Python: Funções críticas como a autenticação, o cálculo de score e a validação de limite foram feitas em Python puro, sem depender de um LLM. Isso garante que a lógica de negócios seja 100% determinística, segura, instantânea e sem custos de API.

Manipulação de CSV Nativa: A biblioteca csv do Python foi usada para toda a manipulação de arquivos, por ser leve e perfeitamente adequada para as operações de leitura (DictReader) e escrita/apêndice (csv.writer, DictWriter).

6. Tutorial de Execução e Testes
Pré-requisitos
Python 3.11 (ou 3.10 / 3.12)

Acesso ao terminal (Prompt de Comando)

Passo 1: Obter os arquivos
Faça o download ou clone este repositório para uma pasta em seu computador.

Passo 2: Navegar até a Pasta
Abra seu terminal e use o comando cd para navegar até a pasta do projeto.

Bash

cd caminho/para/a/pasta/Futuro20
Passo 3: Instalar as Dependências
Execute o comando abaixo para instalar as bibliotecas necessárias.

Bash

pip install streamlit langgraph requests
Passo 4: Executar a Aplicação
Com o terminal na pasta correta, execute o Streamlit.

Bash

streamlit run app.py
O Streamlit abrirá o chat automaticamente no seu navegador (http://localhost:8501).

Fluxos de Teste Sugeridos
Teste de Autenticação (Falha):

Tente logar 3x com dados incorretos. O agente deve encerrar o atendimento.

Teste de Câmbio (Ana Silva):

Login: 111.222.333-44 / 10/05/1990

Ação: Peça cotação do dólar.

Resultado: O agente deve retornar a cotação (ou um erro de conexão, se a API falhar).

Teste de Rejeição (Bruno Costa):

Login: 222.333.444-55 / 15/08/1985

Ação: Peça limite de crédito.

Ação: Peça um valor acima do teto dele (Score 450 = teto de R$ 2000), por exemplo: 3000.

Resultado: O pedido será rejeitado e a entrevista será oferecida.

Ação: Responda não.

Resultado: O agente cancela a entrevista e volta ao menu principal.

Teste de Fluxo Completo (Bruno Costa):

Siga o "Teste de Rejeição" acima.

Quando a entrevista for oferecida, responda sim.

Responda a entrevista:

Renda: 5000

Emprego: formal

Despesas: 2000

Dependentes: 1

Dívidas: não

Resultado: O agente calculará o novo score (554), informará o cliente e o redirecionará.

Resultado Automático: O Agente de Crédito reavaliará o pedido de 3000. Como o novo teto (Score 554) ainda é R$ 2000, o pedido será rejeitado novamente, provando que o fluxo de re-análise funcionou.