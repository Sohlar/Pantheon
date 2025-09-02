"""Main framework class that ties all components together."""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Type

from .core.agent import Agent, AgentCapability
from .core.agent_manager import AgentManager
from .core.communication import MessageBus
from .core.memory import Memory, InMemoryStore
from .core.planner import Planner, PlanningStrategy
from .core.task import Task, TaskPriority


class PantheonFramework:
    """
    Main framework class that provides a unified interface for building agentic systems.
    
    This class orchestrates all the core components and provides a simple API
    for indie developers to build sophisticated multi-agent applications.
    """
    
    def __init__(
        self,
        planning_strategy: PlanningStrategy = PlanningStrategy.PRIORITY,
        memory_namespace: str = "pantheon",
        log_level: int = logging.INFO
    ):
        # Set up logging
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger("pantheon.framework")
        
        # Initialize core components
        self.agent_manager = AgentManager()
        self.message_bus = MessageBus()
        self.planner = Planner(strategy=planning_strategy)
        self.memory = Memory(namespace=memory_namespace)
        
        # Framework state
        self._running = False
        self._background_tasks: List[asyncio.Task] = []
        
        self.logger.info("Pantheon Framework initialized")
        
    async def start(self) -> None:
        """Start the framework and all its components."""
        if self._running:
            self.logger.warning("Framework is already running")
            return
            
        self.logger.info("Starting Pantheon Framework")
        
        try:
            # Start core components
            await self.agent_manager.start()
            await self.message_bus.start()
            
            # Start background processing
            self._background_tasks = [
                asyncio.create_task(self._task_processor()),
                asyncio.create_task(self._system_monitor()),
            ]
            
            self._running = True
            self.logger.info("Pantheon Framework started successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to start framework: {e}")
            await self.stop()
            raise
            
    async def stop(self) -> None:
        """Stop the framework and cleanup resources."""
        if not self._running:
            return
            
        self.logger.info("Stopping Pantheon Framework")
        self._running = False
        
        # Cancel background tasks
        for task in self._background_tasks:
            task.cancel()
            
        await asyncio.gather(*self._background_tasks, return_exceptions=True)
        self._background_tasks.clear()
        
        # Stop core components
        await self.message_bus.stop()
        await self.agent_manager.stop()
        
        self.logger.info("Pantheon Framework stopped")
        
    def register_agent_type(self, agent_type: Type[Agent], type_name: str) -> None:
        """Register a new agent type that can be created."""
        self.agent_manager.register_agent_type(agent_type, type_name)
        
    async def create_agent(
        self, 
        type_name: str,
        agent_id: Optional[str] = None,
        name: Optional[str] = None,
        capabilities: Optional[List[AgentCapability]] = None,
        config: Optional[Dict[str, Any]] = None
    ) -> Optional[Agent]:
        """Create and register a new agent."""
        agent = await self.agent_manager.create_agent(
            type_name=type_name,
            agent_id=agent_id,
            name=name,
            capabilities=capabilities,
            config=config
        )
        
        if agent:
            # Register with message bus
            self.message_bus.register_agent(agent.agent_id)
            
            # Give agent access to framework components
            agent._message_bus = self.message_bus
            agent._memory = Memory(namespace=f"{self.memory.namespace}.{agent.agent_id}")
            
        return agent
        
    async def start_agent(self, agent_id: str) -> bool:
        """Start a specific agent."""
        return await self.agent_manager.start_agent(agent_id)
        
    async def stop_agent(self, agent_id: str) -> bool:
        """Stop a specific agent."""
        return await self.agent_manager.stop_agent(agent_id)
        
    def add_task(
        self,
        task_type: str,
        parameters: Optional[Dict[str, Any]] = None,
        priority: TaskPriority = TaskPriority.NORMAL,
        required_capabilities: Optional[List[str]] = None,
        timeout: Optional[float] = None,
        max_retries: int = 0
    ) -> str:
        """Add a task to the planning system."""
        task = Task(
            task_type=task_type,
            parameters=parameters,
            priority=priority,
            required_capabilities=required_capabilities,
            timeout=timeout,
            max_retries=max_retries
        )
        
        self.planner.add_task(task)
        return task.task_id
        
    def add_tasks(self, tasks: List[Task]) -> str:
        """Add multiple tasks and create an execution plan."""
        return self.planner.add_tasks(tasks)
        
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        return self.planner.get_task(task_id)
        
    def cancel_task(self, task_id: str) -> bool:
        """Cancel a task."""
        return self.planner.cancel_task(task_id)
        
    def get_agent(self, agent_id: str) -> Optional[Agent]:
        """Get an agent by ID."""
        return self.agent_manager.get_agent(agent_id)
        
    def find_agents_by_capability(self, capability_name: str) -> List[Agent]:
        """Find agents with a specific capability."""
        return self.agent_manager.find_agents_by_capability(capability_name)
        
    async def send_message(self, sender_id: str, recipient_id: str, content: Any) -> bool:
        """Send a message between agents."""
        from .core.communication import Message, MessageType
        import uuid
        
        message = Message(
            message_id=str(uuid.uuid4()),
            sender_id=sender_id,
            recipient_id=recipient_id,
            message_type=MessageType.NOTIFICATION,
            content=content
        )
        
        return await self.message_bus.send_message(message)
        
    async def broadcast(self, topic: str, content: Any, sender_id: str) -> int:
        """Broadcast a message to all subscribers of a topic."""
        return await self.message_bus.publish(topic, content, sender_id)
        
    def subscribe(self, agent_id: str, topic: str) -> None:
        """Subscribe an agent to a topic."""
        self.message_bus.subscribe(agent_id, topic)
        
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status."""
        return {
            "framework": {
                "running": self._running,
                "background_tasks": len(self._background_tasks),
            },
            "agent_manager": self.agent_manager.get_system_status(),
            "message_bus": self.message_bus.get_stats(),
            "planner": self.planner.get_queue_status(),
            "memory": self.memory.get_stats(),
        }
        
    async def _task_processor(self) -> None:
        """Background task to process the task queue."""
        self.logger.info("Task processor started")
        
        while self._running:
            try:
                # Get next executable task
                task = self.planner.get_next_task()
                if not task:
                    await asyncio.sleep(1.0)  # No tasks available
                    continue
                    
                # Find suitable agent
                if task.required_capabilities:
                    # Find agent with required capabilities
                    suitable_agents = []
                    for capability in task.required_capabilities:
                        agents = self.agent_manager.find_agents_by_capability(capability)
                        suitable_agents.extend(agents)
                        
                    # Remove duplicates and filter by availability
                    from .core.agent import AgentState
                    available_agents = list(set(
                        agent for agent in suitable_agents 
                        if agent.state == AgentState.ACTIVE
                    ))
                else:
                    # Any available agent
                    from .core.agent import AgentState
                    available_agents = self.agent_manager.registry.get_agents_by_state(AgentState.ACTIVE)
                    
                if not available_agents:
                    await asyncio.sleep(1.0)  # No agents available
                    continue
                    
                # Select agent (simple load balancing)
                selected_agent = min(available_agents, key=lambda a: a.metrics.tasks_completed)
                
                # Assign task to agent
                if self.planner.assign_task(task.task_id, selected_agent.agent_id):
                    self.logger.info(f"Assigned task {task.task_id} to agent {selected_agent.name}")
                    
                    # Execute task asynchronously
                    asyncio.create_task(self._execute_task(task, selected_agent))
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in task processor: {e}")
                await asyncio.sleep(1.0)
                
        self.logger.info("Task processor stopped")
        
    async def _execute_task(self, task: Task, agent: Agent) -> None:
        """Execute a task with an agent."""
        try:
            from .core.agent import AgentState
            agent.set_state(AgentState.BUSY)
            agent._current_task = task
            
            # Execute the task
            result = await agent.execute_task(task)
            
            # Complete the task
            self.planner.complete_task(task.task_id, True, result)
            agent.metrics.tasks_completed += 1
            agent.metrics.total_execution_time += task.get_execution_time() or 0.0
            
            self.logger.info(f"Task {task.task_id} completed successfully by agent {agent.name}")
            
        except Exception as e:
            # Task failed
            self.planner.complete_task(task.task_id, False, error=str(e))
            agent.metrics.tasks_failed += 1
            await agent.handle_error(e)
            
            self.logger.error(f"Task {task.task_id} failed: {e}")
            
        finally:
            from .core.agent import AgentState
            agent.set_state(AgentState.ACTIVE)
            agent._current_task = None
            
    async def _system_monitor(self) -> None:
        """Background task to monitor system health."""
        self.logger.info("System monitor started")
        
        while self._running:
            try:
                await asyncio.sleep(60.0)  # Check every minute
                
                if not self._running:
                    break
                    
                # Log system status periodically
                status = self.get_system_status()
                self.logger.info(f"System status: {status['agent_manager']['total_agents']} agents, "
                               f"{status['planner']['pending']} pending tasks, "
                               f"{status['message_bus']['messages_sent']} messages sent")
                               
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in system monitor: {e}")
                
        self.logger.info("System monitor stopped")
        
    async def __aenter__(self):
        """Async context manager entry."""
        await self.start()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.stop()