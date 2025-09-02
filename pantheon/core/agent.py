"""Core Agent implementation for the Pantheon framework."""

import asyncio
import logging
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from datetime import datetime


class AgentState(Enum):
    """Possible states of an agent."""
    INACTIVE = "inactive"
    ACTIVE = "active"  
    BUSY = "busy"
    ERROR = "error"
    TERMINATED = "terminated"


@dataclass
class AgentCapability:
    """Defines a capability that an agent can perform."""
    name: str
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    

@dataclass
class AgentMetrics:
    """Tracks performance metrics for an agent."""
    tasks_completed: int = 0
    tasks_failed: int = 0
    total_execution_time: float = 0.0
    last_activity: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)


class Agent(ABC):
    """
    Base class for all agents in the Pantheon framework.
    
    Provides core functionality for agent lifecycle, state management,
    and communication with the agent management system.
    """
    
    def __init__(
        self, 
        agent_id: Optional[str] = None,
        name: Optional[str] = None,
        capabilities: Optional[List[AgentCapability]] = None,
        config: Optional[Dict[str, Any]] = None
    ):
        self.agent_id = agent_id or str(uuid.uuid4())
        self.name = name or f"Agent-{self.agent_id[:8]}"
        self.capabilities = capabilities or []
        self.config = config or {}
        self.state = AgentState.INACTIVE
        self.metrics = AgentMetrics()
        self.logger = logging.getLogger(f"pantheon.agent.{self.name}")
        
        # Internal state
        self._current_task = None
        self._message_bus = None
        self._memory = None
        self._shutdown_event = asyncio.Event()
        
    @abstractmethod
    async def execute_task(self, task: Any) -> Any:
        """Execute a specific task. Must be implemented by subclasses."""
        pass
    
    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the agent. Called when agent is registered."""
        pass
        
    @abstractmethod
    async def cleanup(self) -> None:
        """Cleanup resources. Called when agent is terminated."""
        pass
    
    async def start(self) -> None:
        """Start the agent and begin processing tasks."""
        if self.state != AgentState.INACTIVE:
            raise RuntimeError(f"Agent {self.name} is not in inactive state")
            
        self.logger.info(f"Starting agent {self.name}")
        self.state = AgentState.ACTIVE
        await self.initialize()
        
    async def stop(self) -> None:
        """Stop the agent gracefully."""
        self.logger.info(f"Stopping agent {self.name}")
        self.state = AgentState.TERMINATED
        self._shutdown_event.set()
        await self.cleanup()
        
    async def handle_error(self, error: Exception) -> None:
        """Handle errors that occur during task execution."""
        self.logger.error(f"Agent {self.name} encountered error: {error}")
        self.state = AgentState.ERROR
        self.metrics.tasks_failed += 1
        
    def set_state(self, state: AgentState) -> None:
        """Update the agent's state."""
        old_state = self.state
        self.state = state
        self.logger.debug(f"Agent {self.name} state changed: {old_state} -> {state}")
        
    def add_capability(self, capability: AgentCapability) -> None:
        """Add a new capability to this agent."""
        self.capabilities.append(capability)
        self.logger.info(f"Added capability {capability.name} to agent {self.name}")
        
    def has_capability(self, capability_name: str) -> bool:
        """Check if agent has a specific capability."""
        return any(cap.name == capability_name for cap in self.capabilities)
        
    def get_capability(self, capability_name: str) -> Optional[AgentCapability]:
        """Get a specific capability by name."""
        return next((cap for cap in self.capabilities if cap.name == capability_name), None)
        
    def update_config(self, new_config: Dict[str, Any]) -> None:
        """Update agent configuration."""
        self.config.update(new_config)
        self.logger.info(f"Updated configuration for agent {self.name}")
        
    def get_status(self) -> Dict[str, Any]:
        """Get current agent status and metrics."""
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "state": self.state.value,
            "capabilities": [cap.name for cap in self.capabilities],
            "metrics": {
                "tasks_completed": self.metrics.tasks_completed,
                "tasks_failed": self.metrics.tasks_failed,
                "total_execution_time": self.metrics.total_execution_time,
                "last_activity": self.metrics.last_activity,
                "created_at": self.metrics.created_at,
            },
            "current_task": self._current_task.task_id if self._current_task else None,
        }
        
    def __str__(self) -> str:
        return f"Agent({self.name}, {self.state.value}, {len(self.capabilities)} capabilities)"
        
    def __repr__(self) -> str:
        return f"Agent(agent_id='{self.agent_id}', name='{self.name}', state={self.state})"