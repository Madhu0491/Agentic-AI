# AI Agent Management System

This project is a web-based platform for managing, configuring, and monitoring AI agents. It provides a user-friendly interface to create agents, configure models, interact with agents, and track their performance.

## Features
- Dashboard with system metrics and recent activity
- Model configuration (local models-Ollama,OpenAI or Deepseek)
- Agent creation and management (Q&A, code generation, summarization)
- Chat interface to interact with agents
- Task queue management and monitoring
- Performance analytics and system logs

## Getting Started
1. **Install dependencies:**
   - `pip install -r requirements.txt`
2. **Start the application:**
   - Run `start_app.bat` or use `streamlit run app.py`
3. **Access the app:**
   - Open your browser at [http://localhost:8501](http://localhost:8501)

## Requirements
- Python 3.8+
- PostgreSQL (for database)

## File Overview
- `app.py` - Main Streamlit application
- `agent_functions.py` - Core agent logic and integrations
- `database.py` - Database management and queries
- `task_queue.py` - Task queue and background processing
- `requirements.txt` - Python dependencies
- `start_app.bat` - Batch script to launch the app

## Architecture Overview

**1. User Interface (Streamlit)**
- Provides dashboards, forms, and analytics for users to interact with agents, configure models, and monitor tasks.

**2. Agent Layer**
- `agent_functions.py`: Defines agent logic, conversational patterns, and integrates with AI models (OpenAI, DeepSeek, local).
- Each agent is configured with a model and functionality (Q&A, code generation, summarization).

**3. Task Queue**
- `task_queue.py`: Manages incoming user requests as tasks.
- Handles asynchronous/background processing of tasks, updates status, and stores results.

**4. Database Layer**
- `database.py`: Manages persistent storage of agents, models, tasks, and logs using PostgreSQL.
- Handles queries and updates for all system entities.

**5. Application Orchestration**
- `app.py`: Ties together UI, agent logic, task queue, and database.
- Manages session state, navigation, and real-time updates.

**6. Startup & Environment**
- `start_app.bat`: Activates environment, checks database, and launches the app.
- `requirements.txt`: Lists all dependencies.

**Data Flow:**
User → Streamlit UI → Task Queue → Agent Logic → Model/API → Database → UI (results/analytics)

## License
This project is for educational and research purposes.
