import asyncio
import threading
import time
from datetime import datetime
from agent_functions import AgentFunctions
from database import DatabaseManager

class TaskQueue:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.running = False
        self.worker_thread = None
        self.task_lock = threading.Lock()
        
    def start_worker(self):
        """Start the background worker to process tasks"""
        if not self.running:
            self.running = True
            self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
            self.worker_thread.start()
    
    def stop_worker(self):
        """Stop the background worker"""
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
    
    def add_task(self, agent_id, user_input):
        """Add a task to the queue"""
        with self.task_lock:
            task_id = self.db_manager.add_task(agent_id, user_input)
            return task_id
    
    def get_queue_status(self, agent_id=None):
        """Get current queue status"""
        pending_tasks = self.db_manager.get_tasks(agent_id=agent_id, status='pending')
        processing_tasks = self.db_manager.get_tasks(agent_id=agent_id, status='processing')
        
        return {
            'pending': len(pending_tasks),
            'processing': len(processing_tasks),
            'pending_tasks': pending_tasks,
            'processing_tasks': processing_tasks
        }
    
    def _worker_loop(self):
        """Main worker loop that processes tasks"""
        while self.running:
            try:
                # Get pending tasks
                pending_tasks = self.db_manager.get_tasks(status='pending')
                
                if pending_tasks:
                    # Process the oldest task
                    task = pending_tasks[-1]  # Get oldest (last in DESC order)
                    asyncio.run(self._process_task(task))
                else:
                    # No tasks, sleep for a bit
                    time.sleep(1)
                    
            except Exception as e:
                print(f"Worker error: {e}")
                time.sleep(5)  # Sleep longer on error
    
    async def _process_task(self, task):
        """Process a single task"""
        task_id = task['id']
        agent_id = task['agent_id']
        user_input = task['user_input']
        
        start_time = time.time()
        
        try:
            # Mark task as processing
            self.db_manager.update_task(task_id, status='processing')
            
            # Get agent details
            agent = self.db_manager.get_agent(agent_id)
            if not agent:
                raise Exception("Agent not found")
            
            # Create agent function handler
            agent_functions = AgentFunctions(
                model_type=agent['model_type'],
                api_key=agent['api_key'],
                model_config=agent['model_config']
            )
            
            # Execute the task
            response = await agent_functions.execute_task(
                agent['functionality'],
                user_input,
                task_id,
                self.db_manager
            )
            
            # Calculate processing time
            processing_time = time.time() - start_time
            
            # Mark task as completed
            self.db_manager.update_task(
                task_id,
                status='completed',
                response=response,
                processing_time=processing_time
            )
            
        except Exception as e:
            # Mark task as failed
            processing_time = time.time() - start_time
            error_response = f"Task failed: {str(e)}"
            
            self.db_manager.update_task(
                task_id,
                status='failed',
                response=error_response,
                processing_time=processing_time
            )
            
            self.db_manager.add_log(task_id, "Task Error", str(e))

class TaskManager:
    """High-level task management interface"""
    
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.task_queue = TaskQueue(db_manager)
        self.task_queue.start_worker()
    
    def submit_task(self, agent_id, user_input):
        """Submit a new task"""
        return self.task_queue.add_task(agent_id, user_input)
    
    def get_task_status(self, task_id):
        """Get status of a specific task"""
        tasks = self.db_manager.get_tasks()
        for task in tasks:
            if task['id'] == task_id:
                return task
        return None
    
    def get_agent_queue(self, agent_id):
        """Get queue status for a specific agent"""
        return self.task_queue.get_queue_status(agent_id)
    
    def get_all_queues(self):
        """Get queue status for all agents"""
        agents = self.db_manager.get_agents()
        queue_status = {}
        
        for agent in agents:
            agent_id = agent['id']
            queue_status[agent_id] = {
                'agent_name': agent['name'],
                'functionality': agent['functionality'],
                'model_type': agent['model_type'],
                **self.task_queue.get_queue_status(agent_id)
            }
        
        return queue_status
    
    def get_task_history(self, agent_id=None, limit=50):
        """Get task history"""
        tasks = self.db_manager.get_tasks(agent_id=agent_id)
        return tasks[:limit]
    
    def get_task_logs(self, task_id):
        """Get logs for a specific task"""
        return self.db_manager.get_logs(task_id)
    
    def cancel_task(self, task_id):
        """Cancel a pending task"""
        task = self.get_task_status(task_id)
        if task and task['status'] == 'pending':
            self.db_manager.update_task(task_id, status='cancelled', response='Task cancelled by user')
            return True
        return False
    
    def retry_task(self, task_id):
        """Retry a failed task"""
        task = self.get_task_status(task_id)
        if task and task['status'] == 'failed':
            # Create a new task with the same input
            return self.submit_task(task['agent_id'], task['user_input'])
        return None
    
    def get_queue_metrics(self):
        """Get overall queue metrics"""
        all_tasks = self.db_manager.get_tasks()
        
        metrics = {
            'total_tasks': len(all_tasks),
            'pending': len([t for t in all_tasks if t['status'] == 'pending']),
            'processing': len([t for t in all_tasks if t['status'] == 'processing']),
            'completed': len([t for t in all_tasks if t['status'] == 'completed']),
            'failed': len([t for t in all_tasks if t['status'] == 'failed']),
            'cancelled': len([t for t in all_tasks if t['status'] == 'cancelled']),
        }
        
        # Calculate completion rate
        if metrics['total_tasks'] > 0:
            metrics['completion_rate'] = (metrics['completed'] / metrics['total_tasks']) * 100
        else:
            metrics['completion_rate'] = 0
            
        # Calculate average processing time for completed tasks
        completed_tasks = [t for t in all_tasks if t['status'] == 'completed' and t['processing_time']]
        if completed_tasks:
            metrics['avg_processing_time'] = sum(t['processing_time'] for t in completed_tasks) / len(completed_tasks)
        else:
            metrics['avg_processing_time'] = 0
        
        return metrics
    
    def cleanup_old_tasks(self, days_old=30):
        """Clean up old completed/failed tasks (placeholder - you'd implement this in DatabaseManager)"""
        # This would be implemented as a database query to delete old tasks
        # For now, just return a count
        return 0
    
    def __del__(self):
        """Cleanup when object is destroyed"""
        if hasattr(self, 'task_queue'):
            self.task_queue.stop_worker()
