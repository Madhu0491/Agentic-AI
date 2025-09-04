import psycopg2
from psycopg2.extras import RealDictCursor
import json
from datetime import datetime
import uuid

class DatabaseManager:
    def __init__(self, 
                 host="localhost",
                 database="agent_system",
                 user="testuser",
                 password="test123",
                 port=5432):
        self.connection_params = {
            'host': host,
            'database': database,
            'user': user,
            'password': password,
            'port': port
        }
        self.init_database()
    
    def get_connection(self):
        """Get database connection"""
        return psycopg2.connect(**self.connection_params)
    
    def init_database(self):
        """Initialize the database with required tables"""
        # First, create the database if it doesn't exist
        try:
            # Connect to default postgres database to create our database
            temp_params = self.connection_params.copy()
            temp_params['database'] = 'postgres'
            temp_conn = psycopg2.connect(**temp_params)
            temp_conn.autocommit = True
            temp_cursor = temp_conn.cursor()
            
            # Check if database exists
            temp_cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (self.connection_params['database'],))
            if not temp_cursor.fetchone():
                temp_cursor.execute(f"CREATE DATABASE {self.connection_params['database']}")
            
            temp_cursor.close()
            temp_conn.close()
        except Exception as e:
            print(f"Database creation note: {e}")
        
        # Now create tables in our database
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Models table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS models (
                id VARCHAR(36) PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                type VARCHAR(50) NOT NULL,
                config TEXT NOT NULL,
                api_key TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT TRUE
            )
        ''')
        
        # Agents table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS agents (
                id VARCHAR(36) PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                functionality VARCHAR(50) NOT NULL,
                model_id VARCHAR(36) NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT TRUE,
                FOREIGN KEY (model_id) REFERENCES models (id)
            )
        ''')
        
        # Tasks table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id VARCHAR(36) PRIMARY KEY,
                agent_id VARCHAR(36) NOT NULL,
                user_input TEXT NOT NULL,
                response TEXT,
                status VARCHAR(20) DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                processing_time REAL,
                FOREIGN KEY (agent_id) REFERENCES agents (id)
            )
        ''')
        
        # Logs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS logs (
                id VARCHAR(36) PRIMARY KEY,
                task_id VARCHAR(36) NOT NULL,
                step_name VARCHAR(255) NOT NULL,
                step_details TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (task_id) REFERENCES tasks (id)
            )
        ''')
        
        conn.commit()
        cursor.close()
        conn.close()
    
    def add_model(self, name, model_type, config, api_key=None):
        """Add a new model configuration"""
        model_id = str(uuid.uuid4())
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO models (id, name, type, config, api_key)
            VALUES (%s, %s, %s, %s, %s)
        ''', (model_id, name, model_type, json.dumps(config), api_key))
        
        conn.commit()
        cursor.close()
        conn.close()
        return model_id
    
    def get_models(self, active_only=True):
        """Get all model configurations"""
        conn = self.get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        query = "SELECT * FROM models"
        if active_only:
            query += " WHERE is_active = TRUE"
        query += " ORDER BY created_at DESC"
        
        cursor.execute(query)
        models = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return [dict(model) for model in models]
    
    def add_agent(self, name, functionality, model_id, description=""):
        """Add a new agent"""
        agent_id = str(uuid.uuid4())
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO agents (id, name, functionality, model_id, description)
            VALUES (%s, %s, %s, %s, %s)
        ''', (agent_id, name, functionality, model_id, description))
        
        conn.commit()
        cursor.close()
        conn.close()
        return agent_id
    
    def get_agents(self, active_only=True):
        """Get all agents with their model information"""
        conn = self.get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        query = '''
            SELECT a.*, m.name as model_name, m.type as model_type
            FROM agents a
            JOIN models m ON a.model_id = m.id
        '''
        if active_only:
            query += " WHERE a.is_active = TRUE"
        query += " ORDER BY a.created_at DESC"
        
        cursor.execute(query)
        agents = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return [dict(agent) for agent in agents]
    
    def get_agent(self, agent_id):
        """Get a specific agent with its model information"""
        conn = self.get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute('''
            SELECT a.*, m.name as model_name, m.type as model_type, m.config as model_config, m.api_key
            FROM agents a
            JOIN models m ON a.model_id = m.id
            WHERE a.id = %s
        ''', (agent_id,))
        
        agent = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if agent:
            return dict(agent)
        return None
    
    def add_task(self, agent_id, user_input):
        """Add a new task to the queue"""
        task_id = str(uuid.uuid4())
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO tasks (id, agent_id, user_input)
            VALUES (%s, %s, %s)
        ''', (task_id, agent_id, user_input))
        
        conn.commit()
        cursor.close()
        conn.close()
        return task_id
    
    def update_task(self, task_id, status=None, response=None, processing_time=None):
        """Update task status and response"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        updates = []
        values = []
        
        if status:
            updates.append("status = %s")
            values.append(status)
            if status == 'completed':
                updates.append("completed_at = CURRENT_TIMESTAMP")
        
        if response:
            updates.append("response = %s")
            values.append(response)
        
        if processing_time:
            updates.append("processing_time = %s")
            values.append(processing_time)
        
        if updates:
            values.append(task_id)
            cursor.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE id = %s", values)
        
        conn.commit()
        cursor.close()
        conn.close()
    
    def get_tasks(self, agent_id=None, status=None):
        """Get tasks, optionally filtered by agent_id and status"""
        conn = self.get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        query = "SELECT * FROM tasks"
        conditions = []
        values = []
        
        if agent_id:
            conditions.append("agent_id = %s")
            values.append(agent_id)
        
        if status:
            conditions.append("status = %s")
            values.append(status)
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " ORDER BY created_at DESC"
        
        cursor.execute(query, values)
        tasks = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return [dict(task) for task in tasks]
    
    def add_log(self, task_id, step_name, step_details):
        """Add a log entry for a task step"""
        log_id = str(uuid.uuid4())
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO logs (id, task_id, step_name, step_details)
            VALUES (%s, %s, %s, %s)
        ''', (log_id, task_id, step_name, step_details))
        
        conn.commit()
        cursor.close()
        conn.close()
        return log_id
    
    def get_logs(self, task_id):
        """Get all logs for a specific task"""
        conn = self.get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute('''
            SELECT * FROM logs WHERE task_id = %s ORDER BY timestamp ASC
        ''', (task_id,))
        
        logs = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return [dict(log) for log in logs]
    
    def get_agent_performance(self, agent_id=None, days=30):
        """Get agent performance metrics"""
        conn = self.get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        base_query = '''
            SELECT 
                COUNT(*) as total_tasks,
                COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_tasks,
                COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed_tasks,
                AVG(processing_time) as avg_processing_time,
                DATE(created_at) as date
            FROM tasks
            WHERE created_at >= CURRENT_DATE - INTERVAL '%s days'
        '''
        
        if agent_id:
            base_query += " AND agent_id = %s"
            values = (days, agent_id)
        else:
            values = (days,)
        
        base_query += " GROUP BY DATE(created_at) ORDER BY date DESC"
        
        cursor.execute(base_query, values)
        performance = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return [dict(perf) for perf in performance]
