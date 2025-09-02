"""
Pantheon: A foundational agentic framework for indie developers.

This package provides the core infrastructure components needed to build
sophisticated multi-agent systems.
"""

from .core.agent import Agent, AgentState
from .core.agent_manager import AgentManager
from .core.task import Task, TaskStatus, TaskPriority
from .core.planner import Planner, PlanningStrategy
from .core.memory import Memory, MemoryStore
from .core.communication import MessageBus, Message
from .framework import PantheonFramework

__version__ = "0.1.0"
__all__ = [
    "Agent",
    "AgentState", 
    "AgentManager",
    "Task",
    "TaskStatus",
    "TaskPriority",
    "Planner",
    "PlanningStrategy",
    "Memory",
    "MemoryStore",
    "MessageBus",
    "Message",
    "PantheonFramework",
]