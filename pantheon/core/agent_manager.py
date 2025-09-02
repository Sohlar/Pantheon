"""Agent Management System for the Pantheon framework."""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Set, Type
from collections import defaultdict
from datetime import datetime

from .agent import Agent, AgentState, AgentCapability


class AgentRegistry:
    """Registry for managing agent types and instances."""
    
    def __init__(self):
        self._agent_types: Dict[str, Type[Agent]] = {}
        self._agents: Dict[str, Agent] = {}
        self._agents_by_capability: Dict[str, Set[str]] = defaultdict(set)
        
    def register_agent_type(self, agent_type: Type[Agent], type_name: str) -> None:
        """Register a new agent type."""
        self._agent_types[type_name] = agent_type
        
    def get_agent_type(self, type_name: str) -> Optional[Type[Agent]]:
        """Get an agent type by name."""
        return self._agent_types.get(type_name)
        
    def register_agent(self, agent: Agent) -> None:
        """Register an agent instance."""
        self._agents[agent.agent_id] = agent
        
        # Index by capabilities
        for capability in agent.capabilities:
            self._agents_by_capability[capability.name].add(agent.agent_id)
            
    def unregister_agent(self, agent_id: str) -> None:
        """Unregister an agent instance."""
        agent = self._agents.get(agent_id)
        if agent:
            # Remove from capability index
            for capability in agent.capabilities:
                self._agents_by_capability[capability.name].discard(agent_id)
            
            del self._agents[agent_id]
            
    def get_agent(self, agent_id: str) -> Optional[Agent]:
        """Get an agent by ID."""
        return self._agents.get(agent_id)
        
    def get_agents_by_capability(self, capability_name: str) -> List[Agent]:
        """Get all agents that have a specific capability."""
        agent_ids = self._agents_by_capability.get(capability_name, set())
        return [self._agents[agent_id] for agent_id in agent_ids if agent_id in self._agents]
        
    def get_all_agents(self) -> List[Agent]:
        """Get all registered agents."""
        return list(self._agents.values())
        
    def get_agents_by_state(self, state: AgentState) -> List[Agent]:
        """Get all agents in a specific state."""
        return [agent for agent in self._agents.values() if agent.state == state]


class AgentManager:
    """
    Manages the lifecycle and coordination of agents in the system.
    
    Provides functionality for:
    - Agent registration and discovery
    - Lifecycle management (start/stop/restart)
    - Health monitoring and recovery
    - Load balancing and task assignment
    """
    
    def __init__(self):
        self.registry = AgentRegistry()
        self.logger = logging.getLogger("pantheon.agent_manager")
        self._running = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._health_check_interval = 30.0  # seconds
        
    async def start(self) -> None:
        """Start the agent manager."""
        if self._running:
            return
            
        self._running = True
        self.logger.info("Starting Agent Manager")
        
        # Start health monitoring
        self._monitor_task = asyncio.create_task(self._health_monitor())
        
    async def stop(self) -> None:
        """Stop the agent manager and all agents."""
        if not self._running:
            return
            
        self.logger.info("Stopping Agent Manager")
        self._running = False
        
        # Cancel monitoring
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
                
        # Stop all agents
        agents = self.registry.get_all_agents()
        await asyncio.gather(*[agent.stop() for agent in agents], return_exceptions=True)
        
    def register_agent_type(self, agent_type: Type[Agent], type_name: str) -> None:
        """Register a new agent type."""
        self.registry.register_agent_type(agent_type, type_name)
        self.logger.info(f"Registered agent type: {type_name}")
        
    async def create_agent(
        self, 
        type_name: str, 
        agent_id: Optional[str] = None,
        name: Optional[str] = None,
        capabilities: Optional[List[AgentCapability]] = None,
        config: Optional[Dict[str, Any]] = None
    ) -> Optional[Agent]:
        """Create and register a new agent instance."""
        agent_type = self.registry.get_agent_type(type_name)
        if not agent_type:
            self.logger.error(f"Unknown agent type: {type_name}")
            return None
            
        try:
            agent = agent_type(
                agent_id=agent_id,
                name=name,
                capabilities=capabilities,
                config=config
            )
            
            self.registry.register_agent(agent)
            self.logger.info(f"Created agent: {agent.name} ({agent.agent_id})")
            
            return agent
            
        except Exception as e:
            self.logger.error(f"Failed to create agent of type {type_name}: {e}")
            return None
            
    async def start_agent(self, agent_id: str) -> bool:
        """Start a specific agent."""
        agent = self.registry.get_agent(agent_id)
        if not agent:
            self.logger.error(f"Agent not found: {agent_id}")
            return False
            
        try:
            await agent.start()
            self.logger.info(f"Started agent: {agent.name}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to start agent {agent.name}: {e}")
            return False
            
    async def stop_agent(self, agent_id: str) -> bool:
        """Stop a specific agent."""
        agent = self.registry.get_agent(agent_id)
        if not agent:
            self.logger.error(f"Agent not found: {agent_id}")
            return False
            
        try:
            await agent.stop()
            self.logger.info(f"Stopped agent: {agent.name}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to stop agent {agent.name}: {e}")
            return False
            
    async def restart_agent(self, agent_id: str) -> bool:
        """Restart a specific agent."""
        if await self.stop_agent(agent_id):
            # Wait a moment before restarting
            await asyncio.sleep(1.0)
            return await self.start_agent(agent_id)
        return False
        
    def remove_agent(self, agent_id: str) -> bool:
        """Remove an agent from the system."""
        agent = self.registry.get_agent(agent_id)
        if not agent:
            return False
            
        if agent.state not in [AgentState.INACTIVE, AgentState.TERMINATED]:
            self.logger.error(f"Cannot remove active agent: {agent.name}")
            return False
            
        self.registry.unregister_agent(agent_id)
        self.logger.info(f"Removed agent: {agent.name}")
        return True
        
    def get_agent(self, agent_id: str) -> Optional[Agent]:
        """Get an agent by ID."""
        return self.registry.get_agent(agent_id)
        
    def find_agents_by_capability(self, capability_name: str) -> List[Agent]:
        """Find all agents that have a specific capability."""
        return self.registry.get_agents_by_capability(capability_name)
        
    def find_available_agent(self, capability_name: str) -> Optional[Agent]:
        """Find an available agent with a specific capability."""
        agents = self.find_agents_by_capability(capability_name)
        available_agents = [a for a in agents if a.state == AgentState.ACTIVE]
        
        if not available_agents:
            return None
            
        # Simple load balancing - return agent with fewest completed tasks
        return min(available_agents, key=lambda a: a.metrics.tasks_completed)
        
    def get_system_status(self) -> Dict[str, Any]:
        """Get overall system status."""
        agents = self.registry.get_all_agents()
        state_counts = defaultdict(int)
        
        for agent in agents:
            state_counts[agent.state.value] += 1
            
        total_tasks_completed = sum(a.metrics.tasks_completed for a in agents)
        total_tasks_failed = sum(a.metrics.tasks_failed for a in agents)
        
        return {
            "total_agents": len(agents),
            "agents_by_state": dict(state_counts),
            "total_tasks_completed": total_tasks_completed,
            "total_tasks_failed": total_tasks_failed,
            "success_rate": (
                total_tasks_completed / (total_tasks_completed + total_tasks_failed)
                if (total_tasks_completed + total_tasks_failed) > 0
                else 0.0
            ),
            "timestamp": datetime.now().isoformat(),
        }
        
    async def _health_monitor(self) -> None:
        """Background task to monitor agent health."""
        while self._running:
            try:
                await asyncio.sleep(self._health_check_interval)
                
                if not self._running:
                    break
                    
                # Check for agents in error state and attempt recovery
                error_agents = self.registry.get_agents_by_state(AgentState.ERROR)
                for agent in error_agents:
                    self.logger.warning(f"Attempting to restart failed agent: {agent.name}")
                    await self.restart_agent(agent.agent_id)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in health monitor: {e}")
                
        self.logger.info("Health monitor stopped")