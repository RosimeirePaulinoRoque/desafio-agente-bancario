🏦 Banco Ágil – Agente Bancário Inteligente

Chatbot multiagente com LangGraph + Streamlit

Este repositório contém a solução completa para o desafio técnico de construir um sistema de atendimento bancário inteligente para o banco digital fictício Banco Ágil.
A aplicação implementa um chatbot multiagente, com fluxo conversacional complexo, totalmente determinístico, utilizando:

Python 3.11

LangGraph (orquestração de agentes)

Streamlit (interface de usuário)

CSV como base de dados local

API externa de câmbio

📌 1. Visão Geral

O sistema implementa um fluxo de atendimento completo, onde diferentes agentes assumem a conversa de acordo com a intenção do usuário:

Autenticação segura

Consulta de câmbio (API externa)

Solicitação de aumento de crédito

Entrevista financeira para recálculo de score

Reavaliação automática do pedido após o novo score

Toda a orquestração é feita através de um StateGraph (LangGraph), que atua como uma máquina de estados finitos.

⚙️ 2. Arquitetura do Sistema
🧠 AgentState (Estado Global)

Um único TypedDict mantém toda a memória da conversa:

Autenticação

Dados do cliente

Etapas dos fluxos de crédito e entrevista

Última mensagem do usuário

Sinalizadores internos (next_node_override)

🕹️ Agentes (Nós do Grafo)
Agente	Função
Triagem	Login, validação de CPF e data de nascimento, menu principal
Câmbio	Consulta cotação em tempo real (API ExchangeRate)
Crédito	Consulta limite, avalia solicitação, registra pedidos
Entrevista	Perguntas estruturadas, novo score, atualização do CSV
Finalização	Encerra chat e reseta estado
🔀 Fluxo (Arestas)

O sistema usa um master_router:

Sempre recebe a nova mensagem do usuário.

Lê o estado.

Decide qual agente executar.

O agente roda uma única vez.

O grafo termina em END.

O Streamlit exibe a resposta e aguarda o próximo input.

Resultado:
✔ Sem loops infinitos
✔ Controle total do fluxo
✔ Chat funcional e determinístico

✅ 3. Funcionalidades Implementadas
🔐 Autenticação

Validação via clientes.csv

Máximo de 3 tentativas

Reinício automático em caso de falha

💱 Câmbio

Integração com API pública

Consulta USD → BRL

💳 Fluxo Completo de Crédito

Informa limite atual

Usuário solicita novo limite

Aprovação automática baseada no score_limite.csv

Registro da solicitação no solicitacoes_aumento_limite.csv

📝 Entrevista Financeira

5 perguntas estruturadas:

renda mensal

tipo de emprego

despesas

dependentes

dívidas

Cálculo ponderado do novo score

Atualização do clientes.csv

Redirecionamento automático para reavaliação

💬 Interface de Chat

Desenvolvida com Streamlit

🧩 4. Desafios e Soluções
🐍 Ambiente Python

Problema: Instalação do langchain falhando devido ao pyarrow com Python 3.14
Solução: Trocar para Python 3.11 → dependências instalaram corretamente.

🔁 Loops Infinitos no Grafo

Problema: Os agentes se chamavam em loop (GraphRecursionError).
Solução:

Implementar master_router como ponto único de decisão

Todos os agentes terminam sempre em END

Isso garantiu que o grafo sempre pare após cada resposta.

📄 Atualização de CSV

Problema: Atualizar clientes.csv sem corromper o arquivo.
Solução:
Implementação de update_client_score:

Lê o CSV inteiro para memória

Atualiza apenas a linha do cliente

Reescreve o CSV completo

100% seguro e consistente.

🛠️ 5. Tecnologias e Justificativas

LangGraph
Perfeito para fluxos cíclicos e baseados em estado.

Streamlit
Interface rápida, fácil e ideal para chatbots.

Python puro (sem LLM)
Lógica determinística, segura e sem custo.

CSV
Leve, simples e adequado para o desafio.

▶️ 6. Como Executar
📌 Pré-requisitos

Python 3.11

Terminal / Prompt

📁 Passo 1 — Baixar o projeto
git clone <seu-repositorio>
cd Banco-Agil

📦 Passo 2 — Instalar dependências
pip install streamlit langgraph requests

▶️ Passo 3 — Rodar o sistema
streamlit run app.py


O navegador abrirá automaticamente:
📍 http://localhost:8501

🧪 7. Testes Recomendados
🔐 1. Falha de Autenticação

Tente logar 3x com dados inválidos → atendimento é encerrado.

💱 2. Teste de Câmbio

Cliente: Ana Silva
CPF: 111.222.333-44
Nascimento: 10/05/1990
Ação: “cotação do dólar”

Retorna cotação USD → BRL.

❌ 3. Rejeição de Crédito

Cliente: Bruno Costa
CPF: 222.333.444-55
Nascimento: 15/08/1985
Score: 450 → teto = R$ 2000

Peça: 3000
→ Pedido rejeitado
→ Entrevista oferecida
→ Responda não

🔄 4. Fluxo Completo de Reavaliação

Com o mesmo cliente:

Solicite 3000 (será rejeitado)

Aceite entrevista

Responda:

renda → 5000

emprego → formal

despesas → 2000

dependentes → 1

dívidas → não

Novo score: 554
Reavaliação automática → ainda rejeitado (teto = 2000)

Prova do funcionamento completo do fluxo.

🧾 8. Código-fonte

O arquivo app.py contém:

Definição do estado (AgentState)

Todas as funções de agentes

Funções utilitárias (CSV, API)

Roteador mestre

Montagem do grafo LangGraph

Integração com Streamlit

🏁 9. Conclusão

Este projeto demonstra:

Arquitetura robusta baseada em estado

Uso eficaz do LangGraph

Fluxo de chat controlado, sem LLMs

Persistência de dados real

Integração com API externa

Solução completa ponta a ponta
