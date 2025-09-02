"""Task management system for the Pantheon framework."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Callable


class TaskStatus(Enum):
    """Possible states of a task."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(Enum):
    """Task priority levels."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class TaskResult:
    """Result of task execution."""
    success: bool
    data: Any = None
    error: Optional[str] = None
    execution_time: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskDependency:
    """Represents a dependency between tasks."""
    task_id: str
    dependency_type: str = "requires"  # requires, blocks, triggers


class Task:
    """
    Represents a unit of work to be executed by an agent.
    
    Tasks can have dependencies, priorities, and constraints that affect
    how and when they are executed.
    """
    
    def __init__(
        self,
        task_type: str,
        parameters: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
        priority: TaskPriority = TaskPriority.NORMAL,
        required_capabilities: Optional[List[str]] = None,
        timeout: Optional[float] = None,
        max_retries: int = 0,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.task_id = task_id or str(uuid.uuid4())
        self.task_type = task_type
        self.parameters = parameters or {}
        self.priority = priority
        self.required_capabilities = required_capabilities or []
        self.timeout = timeout
        self.max_retries = max_retries
        self.metadata = metadata or {}
        
        # State tracking
        self.status = TaskStatus.PENDING
        self.assigned_agent_id: Optional[str] = None
        self.result: Optional[TaskResult] = None
        self.retry_count = 0
        self.dependencies: List[TaskDependency] = []
        
        # Timestamps
        self.created_at = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        
        # Callbacks
        self.on_complete: Optional[Callable[[Task], None]] = None
        self.on_fail: Optional[Callable[[Task], None]] = None
        
    def add_dependency(self, task_id: str, dependency_type: str = "requires") -> None:
        """Add a dependency to this task."""
        dependency = TaskDependency(task_id, dependency_type)
        self.dependencies.append(dependency)
        
    def remove_dependency(self, task_id: str) -> bool:
        """Remove a dependency from this task."""
        original_count = len(self.dependencies)
        self.dependencies = [d for d in self.dependencies if d.task_id != task_id]
        return len(self.dependencies) < original_count
        
    def has_dependency(self, task_id: str) -> bool:
        """Check if this task depends on another task."""
        return any(d.task_id == task_id for d in self.dependencies)
        
    def get_dependencies(self, dependency_type: Optional[str] = None) -> List[str]:
        """Get task IDs that this task depends on."""
        if dependency_type:
            return [d.task_id for d in self.dependencies if d.dependency_type == dependency_type]
        return [d.task_id for d in self.dependencies]
        
    def can_execute(self, completed_tasks: set[str]) -> bool:
        """Check if this task can be executed given completed tasks."""
        if self.status != TaskStatus.PENDING:
            return False
            
        required_deps = [d.task_id for d in self.dependencies if d.dependency_type == "requires"]
        return all(dep_id in completed_tasks for dep_id in required_deps)
        
    def assign_agent(self, agent_id: str) -> None:
        """Assign this task to an agent."""
        self.assigned_agent_id = agent_id
        self.status = TaskStatus.IN_PROGRESS
        self.started_at = datetime.now()
        
    def complete(self, result: TaskResult) -> None:
        """Mark the task as completed."""
        self.status = TaskStatus.COMPLETED if result.success else TaskStatus.FAILED
        self.result = result
        self.completed_at = datetime.now()
        
        if result.success and self.on_complete:
            self.on_complete(self)
        elif not result.success and self.on_fail:
            self.on_fail(self)
            
    def cancel(self) -> None:
        """Cancel the task."""
        self.status = TaskStatus.CANCELLED
        self.completed_at = datetime.now()
        
    def should_retry(self) -> bool:
        """Check if the task should be retried."""
        return (
            self.status == TaskStatus.FAILED and
            self.retry_count < self.max_retries
        )
        
    def retry(self) -> None:
        """Reset the task for retry."""
        if not self.should_retry():
            raise ValueError("Task cannot be retried")
            
        self.retry_count += 1
        self.status = TaskStatus.PENDING
        self.assigned_agent_id = None
        self.started_at = None
        self.completed_at = None
        
    def get_execution_time(self) -> Optional[float]:
        """Get the execution time in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert task to dictionary representation."""
        return {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "parameters": self.parameters,
            "priority": self.priority.value,
            "required_capabilities": self.required_capabilities,
            "timeout": self.timeout,
            "max_retries": self.max_retries,
            "metadata": self.metadata,
            "status": self.status.value,
            "assigned_agent_id": self.assigned_agent_id,
            "retry_count": self.retry_count,
            "dependencies": [
                {"task_id": d.task_id, "type": d.dependency_type}
                for d in self.dependencies
            ],
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "execution_time": self.get_execution_time(),
            "result": {
                "success": self.result.success,
                "data": self.result.data,
                "error": self.result.error,
                "execution_time": self.result.execution_time,
                "metadata": self.result.metadata,
            } if self.result else None,
        }
        
    def __str__(self) -> str:
        return f"Task({self.task_type}, {self.status.value}, priority={self.priority.value})"
        
    def __repr__(self) -> str:
        return f"Task(task_id='{self.task_id}', task_type='{self.task_type}', status={self.status})"