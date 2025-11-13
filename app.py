import csv
import requests
import json
from datetime import datetime 
from typing import List, Dict, Any, TypedDict, Optional

from langgraph.graph import END, StateGraph, START 
import streamlit as st
import time

# --- 1. Definição do Estado (COM CAMPOS DA ENTREVISTA) ---

class AgentState(TypedDict):
    messages: List[str]                  
    is_authenticated: bool               
    auth_attempts: int                   
    client_data: Optional[Dict[str, Any]] 
    
    collected_cpf: Optional[str]
    collected_dob: Optional[str]

    # Campos do fluxo de Crédito
    credit_flow_step: Optional[str] 
    desired_limit: Optional[float]

    # --- NOVO: Campos do fluxo de Entrevista ---
    interview_flow_step: Optional[str] # Ex: 'awaiting_income', 'awaiting_job_type'
    interview_data: Optional[Dict[str, Any]] # Armazena as respostas
    
    # --- NOVO: Campo para forçar redirecionamento ---
    next_node_override: Optional[str]

# --- 2. Ferramentas / Helpers (COM NOVAS FUNÇÕES) ---

def validate_client(cpf: str, dob: str) -> Optional[Dict[str, Any]]:
    """Valida o cliente contra o clientes.csv"""
    try:
        with open('clientes.csv', mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['cpf'] == cpf and row['data_nascimento'] == dob:
                    row['limite_atual'] = float(row['limite_atual'])
                    row['score'] = int(row['score'])
                    return row
    except FileNotFoundError:
        print("ERRO: Arquivo 'clientes.csv' não encontrado.")
        return None
    return None


def get_exchange_rate_tool(base_currency: str = "USD") -> Dict[str, Any]:
    """Busca a cotação de moedas (Agente de Câmbio)"""
    try:
        url = f"https://api.exchangerate-api.com/v4/latest/{base_currency}"
        response = requests.get(url)
        response.raise_for_status() 
        data = response.json()
        if data.get("result") == "success": return data
        else: return {"error": "Não foi possível obter a cotação."}
    except requests.exceptions.RequestException as e:
        print(f"ERRO de API de Câmbio: {e}")
        return {"error": f"Não foi possível conectar à API de cotação: {e}"}


def check_approval_logic(client_score: int, desired_limit: float) -> bool:
    """Verifica a lógica de aprovação no score_limite.csv"""
    try:
        with open('score_limite.csv', mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                score_min = int(row['score_min'])
                score_max = int(row['score_max'])
                limite_maximo_aprovado = float(row['limite_maximo_aprovado'])
                
                if score_min <= client_score <= score_max:
                    return desired_limit <= limite_maximo_aprovado
    except FileNotFoundError:
        print("ERRO: Arquivo 'score_limite.csv' não encontrado.")
        return False 
    return False 

def register_limit_request(cpf: str, current_limit: float, desired_limit: float, status: str):
    """Registra a solicitação no solicitacoes_aumento_limite.csv"""
    header = ['cpf_cliente', 'data_hora_solicitacao', 'limite_atual', 'novo_limite_solicitado', 'status_pedido']
    new_request = {
        'cpf_cliente': cpf,
        'data_hora_solicitacao': datetime.now().isoformat(),
        'limite_atual': current_limit,
        'novo_limite_solicitado': desired_limit,
        'status_pedido': status
    }
    
    try:
        file_exists = False
        try:
            with open('solicitacoes_aumento_limite.csv', 'r') as f:
                file_exists = True
        except FileNotFoundError:
            file_exists = False
            
        with open('solicitacoes_aumento_limite.csv', mode='a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=header)
            if not file_exists:
                writer.writeheader() 
            writer.writerow(new_request) 
            
    except Exception as e:
        print(f"ERRO CRÍTICO ao salvar solicitação: {e}")

# --- NOVO: Funções da Entrevista ---

def calculate_new_score(data: Dict[str, Any]) -> int:
    """Calcula o novo score com base nas respostas."""
    try:
        # Pesos (conforme o desafio)
        peso_renda = 30
        peso_emprego = {"formal": 300, "autônomo": 200, "desempregado": 0}
        peso_dependentes = {0: 100, 1: 80, 2: 60, "3+": 30}
        peso_dividas = {"sim": -100, "não": 100}

        # Valores (com tratamento de erro)
        renda = data.get('renda_mensal', 0)
        despesas = data.get('despesas', 0)
        tipo_emprego = data.get('tipo_emprego', 'desempregado')
        num_dependentes = data.get('num_dependentes', 0)
        tem_dividas = data.get('tem_dividas', 'sim')

        # Lógica de cálculo
        score = (
            ((renda / (despesas + 1)) * peso_renda) +
            peso_emprego.get(tipo_emprego, 0) +
            peso_dependentes.get(num_dependentes, 30) +
            peso_dividas.get(tem_dividas, -100)
        )
        
        # Garante que o score esteja entre 0 e 1000
        return max(0, min(1000, int(score)))
        
    except Exception as e:
        print(f"ERRO ao calcular score: {e}")
        return 0 # Retorna 0 em caso de erro

def update_client_score(cpf: str, new_score: int) -> bool:
    """
    Atualiza o score do cliente no arquivo clientes.csv.
    Esta função lê o arquivo todo, atualiza em memória e reescreve o arquivo.
    """
    rows = []
    header = []
    client_found = False
    
    try:
        # 1. Lê todos os dados para a memória
        with open('clientes.csv', mode='r', encoding='utf-8', newline='') as f:
            reader = csv.reader(f)
            header = next(reader) # Pega o cabeçalho
            
            # Descobre os índices das colunas
            try:
                score_index = header.index('score')
                cpf_index = header.index('cpf')
            except ValueError as e:
                print(f"ERRO: Coluna '{e}' não encontrada no clientes.csv")
                return False

            rows.append(header) # Adiciona o cabeçalho à lista
            
            # Itera pelas linhas de dados
            for row in reader:
                if row[cpf_index] == cpf:
                    print(f"DEBUG: Cliente {cpf} encontrado. Score antigo: {row[score_index]}. Novo score: {new_score}")
                    row[score_index] = str(new_score) # Atualiza o score
                    client_found = True
                rows.append(row) # Adiciona a linha (atualizada ou não)
        
        if not client_found:
            print(f"ERRO: Cliente {cpf} não encontrado para atualização.")
            return False

        # 2. Reescreve o arquivo clientes.csv com os dados atualizados
        with open('clientes.csv', mode='w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerows(rows)
            
        print("DEBUG: clientes.csv atualizado com sucesso.")
        return True
        
    except Exception as e:
        print(f"ERRO CRÍTICO ao reescrever clientes.csv: {e}")
        return False


# --- 3. Nós dos Agentes (ENTREVISTA IMPLEMENTADO) ---

def triage_node(state: AgentState) -> AgentState:
    """Nó de autenticação e solicitação de intenção."""
    if state.get('is_authenticated'):
        state['messages'].append("Agente [Triagem]: Em que mais posso ajudar? (Ex: Crédito, Câmbio)")
        return state

    auth_attempts = state.get('auth_attempts', 0)
    last_user_message = state['messages'][-1] if state['messages'] else ""

    if not state.get('collected_cpf'):
        if not last_user_message: 
            state['messages'].append("Agente [Triagem]: Olá! Bem-vindo ao Banco Ágil. Para começar, por favor, digite seu CPF:")
            return state
        state['collected_cpf'] = last_user_message.strip()
        state['messages'].append("Agente [Triagem]: Entendido. Agora, por favor, digite sua data de nascimento (DD/MM/AAAA):")
        return state

    if not state.get('collected_dob'):
        state['collected_dob'] = last_user_message.strip()
        cpf = state['collected_cpf']
        dob = state['collected_dob']
        client_data = validate_client(cpf, dob)
        
        if client_data:
            state['is_authenticated'] = True
            state['client_data'] = client_data
            state['auth_attempts'] = 0
            state['messages'].append(f"Agente [Triagem]: Olá, {client_data['nome']}. Autenticação realizada! Como posso te ajudar hoje? (Ex: limite de crédito, cotação de câmbio)")
        else:
            auth_attempts += 1
            state['auth_attempts'] = auth_attempts
            state['collected_cpf'] = None 
            state['collected_dob'] = None
            
            if auth_attempts >= 3:
                state['messages'].append("Agente [Triagem]: Não foi possível verificar seus dados. Por segurança, estamos encerrando o atendimento.")
            else:
                state['messages'].append(f"Agente [Triagem]: Dados incorretos. (Tentativa {auth_attempts} de 3). Vamos tentar novamente. Por favor, digite seu CPF:")
        return state
    return state 


def agente_cambio_node(state: AgentState) -> AgentState:
    """Nó que lida com a cotação de moedas."""
    print("--- Entrou no Agente de Câmbio ---")
    state['messages'].append("Agente [Câmbio]: Certo, vou verificar a cotação do Dólar (USD) para o Real (BRL) agora mesmo...")
    api_data = get_exchange_rate_tool("USD")
    
    if "error" in api_data:
        state['messages'].append(f"Agente [Câmbio]: Desculpe, estou com problemas para acessar o sistema de cotação. Tente novamente em alguns minutos.")
    else:
        cotacao_brl = api_data.get("rates", {}).get("BRL")
        if cotacao_brl:
            data_atualizacao = api_data.get("time_last_update_utc", "data desconhecida")
            state['messages'].append(f"Agente [Câmbio]: A cotação atual (USD -> BRL) é de R$ {cotacao_brl:.4f}. (Atualizado em: {data_atualizacao})")
        else:
            state['messages'].append("Agente [Câmbio]: Consegui acessar o sistema, mas não encontrei a cotação específica para o Real (BRL).")
    return state


def agente_credito_node(state: AgentState) -> AgentState:
    """Nó que gerencia o fluxo de solicitação de crédito."""
    print("--- Entrou no Agente de Crédito ---")
    
    client_data = state['client_data']
    current_limit = client_data['limite_atual']
    
    step = state.get('credit_flow_step')
    if not step:
        step = 'start'
    
    if step == 'start':
        print(f"DEBUG: Fluxo de crédito iniciado. Limite atual: {current_limit}")
        state['messages'].append(f"Agente [Crédito]: Seu limite de crédito atual é de R$ {current_limit:.2f}.")
        state['messages'].append("Você gostaria de solicitar um aumento? Se sim, por favor, digite o NOVO valor total que você deseja (ex: 3000.00).")
        state['credit_flow_step'] = 'awaiting_desired_limit'
        return state 
        
    if step == 'awaiting_desired_limit':
        print("DEBUG: Aguardando limite desejado.")
        last_message = state['messages'][-1]
        
        if "não" in last_message.lower() or "cancelar" in last_message.lower():
            state['messages'].append("Agente [Crédito]: Entendido. Sua solicitação de aumento foi cancelada.")
            state['credit_flow_step'] = None 
            return state 

        try:
            desired_limit = float(last_message.strip())
            state['desired_limit'] = desired_limit
        except ValueError:
            state['messages'].append("Agente [Crédito]: Desculpe, não entendi o valor. Por favor, digite apenas números para o novo limite (ex: 3000.00).")
            return state 

        if desired_limit <= current_limit:
            state['messages'].append(f"Agente [Crédito]: O valor solicitado (R$ {desired_limit:.2f}) é menor ou igual ao seu limite atual (R$ {current_limit:.2f}). Vamos cancelar a solicitação.")
            state['credit_flow_step'] = None 
            return state

        client_score = client_data['score']
        print(f"DEBUG: Processando pedido. Score: {client_score}, Limite Desejado: {desired_limit}")
        
        is_approved = check_approval_logic(client_score, desired_limit)
        status = 'aprovado' if is_approved else 'rejeitado'
        
        register_limit_request(
            cpf=client_data['cpf'],
            current_limit=current_limit,
            desired_limit=desired_limit,
            status=status
        )
        
        if is_approved:
            state['messages'].append(f"Agente [Crédito]: Parabéns! Sua solicitação de aumento para R$ {desired_limit:.2f} foi **aprovada**.")
            state['client_data']['limite_atual'] = desired_limit 
            state['credit_flow_step'] = None 
        else:
            state['messages'].append(f"Agente [Crédito]: Sua solicitação de aumento para R$ {desired_limit:.2f} foi **rejeitada**, pois não é compatível com seu score de crédito atual.")
            state['messages'].append("Gostaria de realizar uma breve entrevista financeira para tentar reajustar seu score? (sim/não)")
            state['credit_flow_step'] = 'awaiting_interview_decision' 
        
        return state
                
    print(f"DEBUG: Fluxo de crédito em estado inesperado: {step}")
    return state 


# --- NOVO: Agente de Entrevista (Implementado) ---
def agente_entrevista_node(state: AgentState) -> AgentState:
    """Nó que gerencia a entrevista para reajuste de score."""
    print("--- Entrou no Agente de Entrevista ---")
    
    step = state.get('interview_flow_step')
    last_message = state['messages'][-1].strip()
    
    if not step:
        # Início da entrevista
        state['messages'].append("Agente [Entrevista]: Certo, vamos começar a entrevista para reajustar seu score.")
        state['messages'].append("Por favor, responda com atenção.")
        state['messages'].append("1. Qual sua renda mensal? (ex: 3500.00)")
        state['interview_flow_step'] = 'awaiting_income'
        state['interview_data'] = {} # Inicializa o dict de respostas
        return state

    # --- Coleta de Respostas ---
    
    if step == 'awaiting_income':
        try:
            state['interview_data']['renda_mensal'] = float(last_message)
            state['messages'].append("2. Qual seu tipo de emprego? (Responda: formal, autônomo, ou desempregado)")
            state['interview_flow_step'] = 'awaiting_job_type'
        except ValueError:
            state['messages'].append("Valor inválido. Por favor, digite apenas números (ex: 3500.00)")
        return state

    if step == 'awaiting_job_type':
        tipo_emprego = last_message.lower()
        if tipo_emprego not in ['formal', 'autônomo', 'desempregado']:
            state['messages'].append("Resposta inválida. Por favor, responda apenas: formal, autônomo, ou desempregado.")
            return state
        
        state['interview_data']['tipo_emprego'] = tipo_emprego
        state['messages'].append("3. Quais suas despesas fixas mensais? (ex: 1500.00)")
        state['interview_flow_step'] = 'awaiting_expenses'
        return state

    if step == 'awaiting_expenses':
        try:
            state['interview_data']['despesas'] = float(last_message)
            state['messages'].append("4. Quantos dependentes você tem? (Responda: 0, 1, 2, ou 3+)")
            state['interview_flow_step'] = 'awaiting_dependents'
        except ValueError:
            state['messages'].append("Valor inválido. Por favor, digite apenas números (ex: 1500.00)")
        return state

    if step == 'awaiting_dependents':
        dependentes = last_message
        if dependentes not in ['0', '1', '2', '3+']:
            state['messages'].append("Resposta inválida. Por favor, responda apenas: 0, 1, 2, ou 3+.")
            return state
        
        # Converte para o formato da fórmula
        state['interview_data']['num_dependentes'] = int(dependentes) if dependentes != '3+' else '3+'
        state['messages'].append("5. Você possui dívidas ativas? (Responda: sim ou não)")
        state['interview_flow_step'] = 'awaiting_debts'
        return state

    if step == 'awaiting_debts':
        dividas = last_message.lower()
        if dividas not in ['sim', 'não']:
            state['messages'].append("Resposta inválida. Por favor, responda apenas: sim ou não.")
            return state
        
        state['interview_data']['tem_dividas'] = dividas
        state['messages'].append("Agente [Entrevista]: Obrigado. Processando seus dados para calcular o novo score...")
        
        # --- Cálculo e Atualização ---
        new_score = calculate_new_score(state['interview_data'])
        
        # Atualiza o arquivo clientes.csv
        cpf = state['client_data']['cpf']
        success = update_client_score(cpf, new_score)
        
        if success:
            # Atualiza o score no estado da sessão
            state['client_data']['score'] = new_score
            state['messages'].append(f"Parabéns! Seu novo score de crédito é: **{new_score}**.")
            state['messages'].append("Estou te redirecionando ao Agente de Crédito para reavaliar sua solicitação anterior.")
            
            # Força o redirecionamento de volta ao Agente de Crédito
            state['next_node_override'] = 'agente_credito'
            # Reseta o fluxo de crédito para ele re-processar a solicitação
            state['credit_flow_step'] = 'awaiting_desired_limit' 
        else:
            state['messages'].append("Agente [Entrevista]: Desculpe, tive um problema ao salvar seu novo score. Por favor, tente novamente mais tarde.")
            
        # Limpa os estados da entrevista
        state['interview_flow_step'] = None
        state['interview_data'] = None
        return state
                
    return state 

# --- 4. Roteador Mestre (ATUALIZADO) ---

def master_router(state: AgentState) -> str:
    """
    Função de roteamento principal. Decide qual nó executar.
    """
    # 1. Verifica se há um redirecionamento forçado
    if state.get('next_node_override'):
        node = state['next_node_override']
        state['next_node_override'] = None # Limpa o override
        print(f"DEBUG: Redirecionamento forçado para: {node}")
        return node

    # 2. Verifica se deve encerrar (3 falhas)
    if state.get('auth_attempts', 0) >= 3:
        return END

    # 3. Verifica se está autenticado
    if not state.get('is_authenticated'):
        return "triagem"
    
    # 4. --- NOVO: Verifica se está no meio da entrevista ---
    if state.get('interview_flow_step'):
        return "agente_entrevista"

    # 5. Verifica se está no fluxo de crédito
    credit_step = state.get('credit_flow_step')
    if credit_step:
        # Se está esperando a decisão da entrevista
        if credit_step == 'awaiting_interview_decision':
            last_message = state['messages'][-1].lower()
            if 'sim' in last_message or 'gostaria' in last_message:
                # Inicia o fluxo de entrevista
                state['credit_flow_step'] = None # Sai do fluxo de crédito
                return "agente_entrevista"
            else:
                # Usuário disse "não"
                state['messages'].append("Agente [Crédito]: Entendido. A entrevista foi cancelada.")
                state['credit_flow_step'] = None 
                return "triagem" 
        
        # Se está em qualquer outra etapa do fluxo de crédito
        return "agente_credito"
    
    # 6. Se não está em nenhum fluxo, analisa a intenção
    last_message = state['messages'][-1].lower() if state['messages'] else ""
    
    if "crédito" in last_message or "limite" in last_message:
        return "agente_credito"
    if "câmbio" in last_message or "cotação" in last_message or "dólar" in last_message:
        return "agente_cambio"
    
    # 7. Se autenticado, mas intenção não é clara, volta para triagem
    return "triagem"


# --- 5. Definição do Grafo (Sem alterações) ---

workflow = StateGraph(AgentState)

workflow.add_node("triagem", triage_node)
workflow.add_node("agente_credito", agente_credito_node)
workflow.add_node("agente_cambio", agente_cambio_node) 
workflow.add_node("agente_entrevista", agente_entrevista_node) 

workflow.add_conditional_edges(
    START, 
    master_router, 
    {
        "triagem": "triagem",
        "agente_credito": "agente_credito",
        "agente_cambio": "agente_cambio",
        "agente_entrevista": "agente_entrevista", 
        END: END
    }
)

workflow.add_edge("triagem", END)
workflow.add_edge("agente_credito", END)
workflow.add_edge("agente_cambio", END)
workflow.add_edge("agente_entrevista", END) 

app = workflow.compile()


# ----------------------------------------------------
# --- PASSO 6: INTERFACE COM STREAMLIT (ATUALIZADA) ---
# ----------------------------------------------------

st.set_page_config(page_title="Banco Ágil - Atendimento", page_icon="🏦")
st.title("🏦 Atendimento - Banco Ágil")

# --- LÓGICA DE INICIALIZAÇÃO (ATUALIZADA) ---
if "graph_state" not in st.session_state:
    st.session_state.graph_state = {
        "messages": [], 
        "is_authenticated": False,
        "auth_attempts": 0,
        "client_data": None,
        "collected_cpf": None,
        "collected_dob": None,
        "credit_flow_step": None,
        "desired_limit": None,
        # NOVO: Inicializa campos da entrevista
        "interview_flow_step": None,
        "interview_data": None,
        "next_node_override": None
    }
    initial_run_state = app.invoke(st.session_state.graph_state)
    st.session_state.graph_state = initial_run_state

# Exibe o histórico de mensagens
for msg in st.session_state.graph_state['messages']:
    if msg.startswith("Agente ["):
        with st.chat_message("assistant", avatar="🤖"):
            st.write(msg)
    else:
        with st.chat_message("user", avatar="👤"):
            st.write(msg)

# Caixa de entrada de texto do usuário
if prompt := st.chat_input("Digite sua mensagem..."):
    
    with st.chat_message("user", avatar="👤"):
        st.write(prompt)
    
    current_state = st.session_state.graph_state
    current_state['messages'].append(prompt)
    
    new_state = app.invoke(current_state) 
    
    st.session_state.graph_state = new_state
    
    st.rerun()