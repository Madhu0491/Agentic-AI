import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json
import time
from datetime import datetime, timedelta
from database import DatabaseManager
from task_queue import TaskManager

# Page configuration
st.set_page_config(
    page_title="AI Agent Management System",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'db_manager' not in st.session_state:
    st.session_state.db_manager = DatabaseManager()

if 'task_manager' not in st.session_state:
    st.session_state.task_manager = TaskManager(st.session_state.db_manager)

if 'selected_agent' not in st.session_state:
    st.session_state.selected_agent = None

if 'chat_history' not in st.session_state:
    st.session_state.chat_history = {}

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        text-align: center;
        margin-bottom: 2rem;
        color: #1f77b4;
    }
    .agent-card {
        border: 1px solid #ddd;
        border-radius: 10px;
        padding: 1rem;
        margin: 1rem 0;
        background-color: #f9f9f9;
    }
    .metric-card {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        text-align: center;
        margin: 0.5rem;
    }
    .status-pending { color: #ffa500; }
    .status-processing { color: #007bff; }
    .status-completed { color: #28a745; }
    .status-failed { color: #dc3545; }
</style>
""", unsafe_allow_html=True)

# Sidebar navigation
st.sidebar.title(" Agent System")
page = st.sidebar.selectbox(
    "Navigate",
    [" Dashboard", " Model Configuration", " Agent Management", " Agent Chat", " Performance Analytics", " Task Queue", " Logs"]
)

# Main content based on selected page
if page == " Dashboard":
    st.markdown('<div class="main-header"> AI Agent Management Dashboard</div>', unsafe_allow_html=True)
    
    # Overview metrics
    col1, col2, col3, col4 = st.columns(4)
    
    agents = st.session_state.db_manager.get_agents()
    models = st.session_state.db_manager.get_models()
    queue_metrics = st.session_state.task_manager.get_queue_metrics()
    
    with col1:
        st.metric("Total Agents", len(agents))
    with col2:
        st.metric("Configured Models", len(models))
    with col3:
        st.metric("Total Tasks", queue_metrics['total_tasks'])
    with col4:
        st.metric("Completion Rate", f"{queue_metrics['completion_rate']:.1f}%")
    
    # Quick stats
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📈 Task Status Distribution")
        if queue_metrics['total_tasks'] > 0:
            fig = px.pie(
                values=[queue_metrics['completed'], queue_metrics['failed'], queue_metrics['pending'], queue_metrics['processing']],
                names=['Completed', 'Failed', 'Pending', 'Processing'],
                color_discrete_sequence=['#28a745', '#dc3545', '#ffa500', '#007bff']
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No tasks yet. Create agents and start processing tasks!")
    
    with col2:
        st.subheader(" Agents by Functionality")
        if agents:
            func_counts = {}
            for agent in agents:
                func = agent['functionality']
                func_counts[func] = func_counts.get(func, 0) + 1
            
            fig = px.bar(
                x=list(func_counts.keys()),
                y=list(func_counts.values()),
                color=list(func_counts.keys()),
                color_discrete_sequence=[' #ff7f0e',' #2ca02c',' #d62728']
            )
            fig.update_layout(showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No agents created yet. Go to Agent Management to create your first agent!")
    
    # Recent activity
    st.subheader(" Recent Activity")
    recent_tasks = st.session_state.task_manager.get_task_history(limit=10)
    
    if recent_tasks:
        df = pd.DataFrame(recent_tasks)
        df['created_at'] = pd.to_datetime(df['created_at'])
        df = df[['created_at', 'user_input', 'status', 'processing_time']]
        df.columns = ['Created', 'Task', 'Status', 'Processing Time']
        df['Task'] = df['Task'].str[:50] + '...'
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No recent tasks to display.")

elif page == " Model Configuration":
    st.markdown('<div class="main-header"> Model Configuration</div>', unsafe_allow_html=True)
    
    tab1, tab2 = st.tabs([" Add Model", " Manage Models"])
    
    with tab1:
        st.subheader("Configure New Model")
        
        col1, col2 = st.columns(2)
        
        with col1:
            model_name = st.text_input("Model Name", placeholder="e.g., GPT-4 Turbo")
            model_type = st.selectbox("Model Type", ["openai", "deepseek", "local"])
        
        with col2:
            if model_type in ["openai", "deepseek"]:
                api_key = st.text_input("API Key", type="password", placeholder="Enter your API key")
            else:
                api_key = None
                st.info("Local model selected - no API key required")
        
        # Model-specific configuration
        st.subheader("Model Configuration")
        
        if model_type == "openai":
            model_config = {
                "model": st.selectbox("OpenAI Model", ["gpt-3.5-turbo", "gpt-4", "gpt-4-turbo-preview"]),
                "max_tokens": st.slider("Max Tokens", 100, 4000, 1000),
                "temperature": st.slider("Temperature", 0.0, 2.0, 0.7)
            }
        elif model_type == "deepseek":
            model_config = {
                "model": st.text_input("Model Name", value="deepseek-chat"),
                "max_tokens": st.slider("Max Tokens", 100, 4000, 1000),
                "temperature": st.slider("Temperature", 0.0, 2.0, 0.7)
            }
        else:  # local
            st.info(" For Ollama: Use model names like 'llama3.2:1b', 'llama3.2', 'codellama', etc.")
            model_config = {
                "endpoint": st.text_input("Local Endpoint", value="http://localhost:11434/api/generate", placeholder="http://localhost:11434/api/generate"),
                "model": st.text_input("Model Name", value="llama3.2:1b", placeholder="llama3.2:1b"),
                "max_tokens": st.slider("Max Tokens", 100, 4000, 1000),
                "temperature": st.slider("Temperature", 0.0, 2.0, 0.7)
            }
        
        if st.button(" Save Model Configuration"):
            if model_name and (api_key if model_type in ["openai", "deepseek"] else True):
                try:
                    model_id = st.session_state.db_manager.add_model(
                        model_name, model_type, model_config, api_key
                    )
                    st.success(f" Model '{model_name}' configured successfully!")
                    st.rerun()
                except Exception as e:
                    st.error(f" Error configuring model: {e}")
            else:
                st.warning(" Please fill in all required fields.")
    
    with tab2:
        st.subheader("Existing Models")
        
        models = st.session_state.db_manager.get_models()
        
        if models:
            for model in models:
                with st.expander(f" {model['name']} ({model['type']})"):
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.write(f"**Type:** {model['type']}")
                        st.write(f"**Created:** {model['created_at']}")
                    
                    with col2:
                        config = json.loads(model['config'])
                        st.write("**Configuration:**")
                        st.json(config)
                    
                    with col3:
                        if model['api_key']:
                            st.write("**API Key:** ●●●●●●●●")
                        else:
                            st.write("**API Key:** Not required")
                        
                        if st.button(f" Delete", key=f"delete_{model['id']}"):
                            st.warning("Delete functionality not implemented yet")
        else:
            st.info("No models configured yet. Add your first model above!")

elif page == " Agent Management":
    st.markdown('<div class="main-header"> Agent Management</div>', unsafe_allow_html=True)
    
    tab1, tab2 = st.tabs([" Create Agent", " Manage Agents"])
    
    with tab1:
        st.subheader("Create New Agent")
        
        models = st.session_state.db_manager.get_models()
        
        if not models:
            st.warning(" No models configured yet. Please configure a model first in the Model Configuration section.")
        else:
            col1, col2 = st.columns(2)
            
            with col1:
                agent_name = st.text_input("Agent Name", placeholder="e.g., Research Assistant")
                functionality = st.selectbox("Functionality", 
                    ["qa", "codebase", "summarizer"],
                    format_func=lambda x: {"qa": " Q&A (Web Search)", "codebase": " Codebase (Script Generation)", "summarizer": " Summarizer"}[x]
                )
            
            with col2:
                model_options = {f"{m['name']} ({m['type']})": m['id'] for m in models}
                selected_model = st.selectbox("Select Model", list(model_options.keys()))
                description = st.text_area("Description (Optional)", placeholder="Describe what this agent does...")
            
            # Functionality description
            func_descriptions = {
                "qa": " **Q&A Agent**: Searches the web for information and provides comprehensive answers to user questions.",
                "codebase": " **Codebase Agent**: Generates scripts and code based on user requirements. Supports multiple programming languages.",
                "summarizer": " **Summarizer Agent**: Analyzes and summarizes long text content into concise, key-point focused summaries."
            }
            
            st.info(func_descriptions[functionality])
            
            if st.button(" Create Agent"):
                if agent_name and selected_model:
                    try:
                        model_id = model_options[selected_model]
                        agent_id = st.session_state.db_manager.add_agent(
                            agent_name, functionality, model_id, description
                        )
                        st.success(f"Agent '{agent_name}' created successfully!")
                        st.rerun()
                    except Exception as e:
                        st.error(f" Error creating agent: {e}")
                else:
                    st.warning(" Please fill in all required fields.")
    
    with tab2:
        st.subheader("Existing Agents")
        
        agents = st.session_state.db_manager.get_agents()
        
        if agents:
            for agent in agents:
                with st.expander(f" {agent['name']} ({agent['functionality']})"):
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.write(f"**Functionality:** {agent['functionality']}")
                        st.write(f"**Model:** {agent['model_name']} ({agent['model_type']})")
                        st.write(f"**Created:** {agent['created_at']}")
                    
                    with col2:
                        if agent['description']:
                            st.write(f"**Description:** {agent['description']}")
                        
                        # Agent stats
                        agent_tasks = st.session_state.task_manager.get_task_history(agent['id'], limit=100)
                        st.write(f"**Total Tasks:** {len(agent_tasks)}")
                        
                        if agent_tasks:
                            completed = len([t for t in agent_tasks if t['status'] == 'completed'])
                            st.write(f"**Completed:** {completed}/{len(agent_tasks)}")
                    
                    with col3:
                        queue_status = st.session_state.task_manager.get_agent_queue(agent['id'])
                        st.write(f"**Queue Status:**")
                        st.write(f"- Pending: {queue_status['pending']}")
                        st.write(f"- Processing: {queue_status['processing']}")
                        
                        if st.button(f" Chat with Agent", key=f"chat_{agent['id']}"):
                            st.session_state.selected_agent = agent['id']
                            st.switch_page("agent_chat.py")
        else:
            st.info("No agents created yet. Create your first agent above!")

elif page == " Agent Chat":
    st.markdown('<div class="main-header"> Agent Chat Interface</div>', unsafe_allow_html=True)
    
    agents = st.session_state.db_manager.get_agents()
    
    if not agents:
        st.warning(" No agents available. Please create an agent first.")
    else:
        # Agent selection
        col1, col2 = st.columns([1, 3])
        
        with col1:
            agent_options = {f"{a['name']} ({a['functionality']})": a['id'] for a in agents}
            selected_agent_key = st.selectbox("Select Agent", list(agent_options.keys()))
            selected_agent_id = agent_options[selected_agent_key]
            
            # Get agent details
            selected_agent = st.session_state.db_manager.get_agent(selected_agent_id)
            
            st.write(f"**Agent:** {selected_agent['name']}")
            st.write(f"**Type:** {selected_agent['functionality']}")
            st.write(f"**Model:** {selected_agent['model_name']}")
            
            # Queue status
            queue_status = st.session_state.task_manager.get_agent_queue(selected_agent_id)
            st.write(f"**Queue:** {queue_status['pending']} pending, {queue_status['processing']} processing")
        
        with col2:
            # Chat interface
            if selected_agent_id not in st.session_state.chat_history:
                st.session_state.chat_history[selected_agent_id] = []
            
            # Display chat history
            chat_container = st.container()
            
            with chat_container:
                for i, (user_msg, task_id, status, response) in enumerate(st.session_state.chat_history[selected_agent_id]):
                    # User message
                    st.chat_message("user").write(user_msg)
                    
                    # Agent response based on status
                    if status == 'pending':
                        st.chat_message("assistant").write(" Task queued for processing...")
                    elif status == 'processing':
                        st.chat_message("assistant").write(" Processing your request...")
                    elif status == 'completed':
                        st.chat_message("assistant").write(response)
                    elif status == 'failed':
                        st.chat_message("assistant").write(f" Task failed: {response}")
            
            # Input area
            with st.form("chat_form", clear_on_submit=True):
                user_input = st.text_area("Enter your message:", placeholder="Type your message here...")
                submit_button = st.form_submit_button("Send ")
                
                if submit_button and user_input.strip():
                    # Submit task
                    task_id = st.session_state.task_manager.submit_task(selected_agent_id, user_input.strip())
                    
                    # Add to chat history
                    st.session_state.chat_history[selected_agent_id].append([
                        user_input.strip(), task_id, 'pending', None
                    ])
                    
                    st.rerun()
            
            # Auto-refresh to update task status
            if st.session_state.chat_history.get(selected_agent_id):
                time.sleep(0.1)  # Small delay to prevent too frequent updates
                
                # Check for status updates
                updated = False
                for i, (user_msg, task_id, status, response) in enumerate(st.session_state.chat_history[selected_agent_id]):
                    if status in ['pending', 'processing']:
                        current_task = st.session_state.task_manager.get_task_status(task_id)
                        if current_task and current_task['status'] != status:
                            st.session_state.chat_history[selected_agent_id][i] = [
                                user_msg, task_id, current_task['status'], current_task['response']
                            ]
                            updated = True
                
                if updated:
                    st.rerun()

elif page == " Performance Analytics":
    st.markdown('<div class="main-header"> Performance Analytics Dashboard</div>', unsafe_allow_html=True)
    
    # Overall metrics
    queue_metrics = st.session_state.task_manager.get_queue_metrics()
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Tasks", queue_metrics['total_tasks'])
    with col2:
        st.metric("Success Rate", f"{queue_metrics['completion_rate']:.1f}%")
    with col3:
        st.metric("Avg Processing Time", f"{queue_metrics['avg_processing_time']:.2f}s")
    with col4:
        st.metric("Active Tasks", queue_metrics['pending'] + queue_metrics['processing'])
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Task Completion Over Time")
        
        # Get performance data
        performance_data = st.session_state.db_manager.get_agent_performance(days=30)
        
        if performance_data:
            df = pd.DataFrame(performance_data)
            df['date'] = pd.to_datetime(df['date'])
            
            fig = px.line(df, x='date', y='completed_tasks', title='Completed Tasks per Day')
            fig.update_traces(line_color='#28a745')
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No performance data available yet.")
    
    with col2:
        st.subheader(" Processing Time Analysis")
        
        # Get recent tasks with processing times
        recent_tasks = st.session_state.task_manager.get_task_history(limit=100)
        completed_tasks = [t for t in recent_tasks if t['status'] == 'completed' and t['processing_time']]
        
        if completed_tasks:
            times = [t['processing_time'] for t in completed_tasks]
            
            fig = go.Figure()
            fig.add_trace(go.Histogram(x=times, nbinsx=20, name='Processing Times'))
            fig.update_layout(
                title='Processing Time Distribution',
                xaxis_title='Time (seconds)',
                yaxis_title='Frequency'
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No completed tasks with processing times yet.")
    
    # Agent-specific performance
    st.subheader(" Agent Performance Comparison")
    
    agents = st.session_state.db_manager.get_agents()
    if agents:
        agent_metrics = []
        
        for agent in agents:
            agent_tasks = st.session_state.task_manager.get_task_history(agent['id'])
            completed = len([t for t in agent_tasks if t['status'] == 'completed'])
            failed = len([t for t in agent_tasks if t['status'] == 'failed'])
            total = len(agent_tasks)
            
            agent_metrics.append({
                'Agent': agent['name'],
                'Functionality': agent['functionality'],
                'Total Tasks': total,
                'Completed': completed,
                'Failed': failed,
                'Success Rate': (completed / total * 100) if total > 0 else 0
            })
        
        df = pd.DataFrame(agent_metrics)
        st.dataframe(df, use_container_width=True)
        
        if len(df) > 0:
            fig = px.bar(df, x='Agent', y='Success Rate', color='Functionality',
                        title='Agent Success Rates')
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No agents to analyze.")

elif page == " Task Queue":
    st.markdown('<div class="main-header"> Task Queue Management</div>', unsafe_allow_html=True)
    
    # Queue overview
    queue_metrics = st.session_state.task_manager.get_queue_metrics()
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Pending", queue_metrics['pending'], delta=None)
    with col2:
        st.metric("Processing", queue_metrics['processing'], delta=None)
    with col3:
        st.metric("Completed", queue_metrics['completed'], delta=None)
    with col4:
        st.metric("Failed", queue_metrics['failed'], delta=None)
    
    # Queue details by agent
    st.subheader(" Queue Status by Agent")
    
    all_queues = st.session_state.task_manager.get_all_queues()
    
    if all_queues:
        for agent_id, queue_info in all_queues.items():
            with st.expander(f" {queue_info['agent_name']} - {queue_info['functionality']}"):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write(f"**Pending Tasks:** {queue_info['pending']}")
                    st.write(f"**Processing Tasks:** {queue_info['processing']}")
                    st.write(f"**Model Type:** {queue_info['model_type']}")
                
                with col2:
                    # Show pending tasks
                    if queue_info['pending_tasks']:
                        st.write("**Pending Tasks:**")
                        for task in queue_info['pending_tasks'][:5]:  # Show first 5
                            st.write(f"- {task['user_input'][:50]}...")
                    
                    if queue_info['processing_tasks']:
                        st.write("**Currently Processing:**")
                        for task in queue_info['processing_tasks']:
                            st.write(f"- {task['user_input'][:50]}...")
    else:
        st.info("No active queues.")
    
    # Recent tasks
    st.subheader(" Recent Tasks")
    
    # Filter options
    col1, col2 = st.columns(2)
    with col1:
        status_filter = st.selectbox("Filter by Status", 
                                   ["All", "pending", "processing", "completed", "failed"])
    with col2:
        agents = st.session_state.db_manager.get_agents()
        agent_options = ["All"] + [f"{a['name']}" for a in agents]
        agent_filter = st.selectbox("Filter by Agent", agent_options)
    
    # Get filtered tasks
    agent_id_filter = None
    if agent_filter != "All":
        agent_id_filter = next((a['id'] for a in agents if a['name'] == agent_filter), None)
    
    status_filter_val = None if status_filter == "All" else status_filter
    
    filtered_tasks = st.session_state.task_manager.get_task_history(agent_id_filter, limit=100)
    if status_filter_val:
        filtered_tasks = [t for t in filtered_tasks if t['status'] == status_filter_val]
    
    if filtered_tasks:
        # Display tasks
        for task in filtered_tasks[:20]:  # Show first 20
            status_class = f"status-{task['status']}"
            
            with st.container():
                col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
                
                with col1:
                    st.write(f"{task['user_input'][:100]}...")
                
                with col2:
                    st.markdown(f'<span class="{status_class}">●</span> {task["status"]}', 
                              unsafe_allow_html=True)
                
                with col3:
                    st.write(f"{task['created_at']}")
                
                with col4:
                    if task['processing_time']:
                        st.write(f"{task['processing_time']:.2f}s")
                    
                    if st.button(" View Logs", key=f"logs_{task['id']}"):
                        logs = st.session_state.task_manager.get_task_logs(task['id'])
                        
                        with st.expander(f"Logs for Task {task['id'][:8]}..."):
                            for log in logs:
                                st.write(f"**{log['timestamp']}** - {log['step_name']}: {log['step_details']}")
    else:
        st.info("No tasks match the current filters.")

elif page == " Logs":
    st.markdown('<div class="main-header"> System Logs</div>', unsafe_allow_html=True)
    
    # Get all tasks for log viewing
    all_tasks = st.session_state.task_manager.get_task_history(limit=50)
    
    if all_tasks:
        # Task selector
        task_options = {f"{t['user_input'][:50]}... ({t['status']})": t['id'] for t in all_tasks}
        selected_task_display = st.selectbox("Select Task to View Logs", list(task_options.keys()))
        selected_task_id = task_options[selected_task_display]
        
        # Get task details
        selected_task = next(t for t in all_tasks if t['id'] == selected_task_id)
        
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Task ID:** {selected_task['id']}")
            st.write(f"**Status:** {selected_task['status']}")
            st.write(f"**Created:** {selected_task['created_at']}")
        
        with col2:
            if selected_task['processing_time']:
                st.write(f"**Processing Time:** {selected_task['processing_time']:.2f}s")
            if selected_task['completed_at']:
                st.write(f"**Completed:** {selected_task['completed_at']}")
        
        st.write(f"**User Input:** {selected_task['user_input']}")
        
        if selected_task['response']:
            with st.expander("View Response"):
                st.write(selected_task['response'])
        
        # Display logs
        st.subheader(" Detailed Logs")
        
        logs = st.session_state.task_manager.get_task_logs(selected_task_id)
        
        if logs:
            for log in logs:
                with st.container():
                    col1, col2, col3 = st.columns([2, 3, 5])
                    
                    with col1:
                        st.write(f"**{log['timestamp']}**")
                    
                    with col2:
                        st.write(f"**{log['step_name']}**")
                    
                    with col3:
                        st.write(log['step_details'])
                    
                    st.divider()
        else:
            st.info("No logs available for this task.")
    else:
        st.info("No tasks available to view logs.")

# Auto-refresh for real-time updates
if page in [" Agent Chat", " Task Queue"]:
    time.sleep(2)
    st.rerun()
