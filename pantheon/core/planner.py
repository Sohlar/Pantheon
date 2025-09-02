"""Task planning and orchestration system for the Pantheon framework."""

import asyncio
import logging
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable
from datetime import datetime, timedelta

from .task import Task, TaskStatus, TaskPriority


class PlanningStrategy(Enum):
    """Different planning strategies for task execution."""
    FIFO = "fifo"  # First In, First Out
    PRIORITY = "priority"  # Priority-based
    DEPENDENCY = "dependency"  # Dependency-aware
    LOAD_BALANCED = "load_balanced"  # Consider agent load


@dataclass
class PlanStep:
    """Represents a step in an execution plan."""
    task_id: str
    agent_requirements: List[str]
    estimated_duration: Optional[float] = None
    parallel_group: int = 0  # Tasks with same group can run in parallel


@dataclass
class ExecutionPlan:
    """A plan for executing a set of tasks."""
    plan_id: str
    steps: List[PlanStep]
    estimated_total_time: Optional[float] = None
    created_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()


class TaskQueue:
    """Priority-aware task queue with dependency management."""
    
    def __init__(self):
        self._tasks: Dict[str, Task] = {}
        self._pending_queue = deque()
        self._in_progress: Set[str] = set()
        self._completed: Set[str] = set()
        self._failed: Set[str] = set()
        
    def add_task(self, task: Task) -> None:
        """Add a task to the queue."""
        self._tasks[task.task_id] = task
        if task.status == TaskStatus.PENDING:
            self._pending_queue.append(task.task_id)
            
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        return self._tasks.get(task_id)
        
    def remove_task(self, task_id: str) -> Optional[Task]:
        """Remove a task from the queue."""
        task = self._tasks.pop(task_id, None)
        if task:
            # Remove from all tracking sets
            self._pending_queue = deque(tid for tid in self._pending_queue if tid != task_id)
            self._in_progress.discard(task_id)
            self._completed.discard(task_id)
            self._failed.discard(task_id)
        return task
        
    def get_next_executable_task(self, strategy: PlanningStrategy = PlanningStrategy.PRIORITY) -> Optional[Task]:
        """Get the next task that can be executed."""
        executable_tasks = []
        
        for task_id in list(self._pending_queue):
            task = self._tasks.get(task_id)
            if task and task.can_execute(self._completed):
                executable_tasks.append(task)
                
        if not executable_tasks:
            return None
            
        # Apply strategy
        if strategy == PlanningStrategy.FIFO:
            return executable_tasks[0]
        elif strategy == PlanningStrategy.PRIORITY:
            return max(executable_tasks, key=lambda t: t.priority.value)
        elif strategy == PlanningStrategy.DEPENDENCY:
            # Prefer tasks with fewer dependencies
            return min(executable_tasks, key=lambda t: len(t.dependencies))
            
        return executable_tasks[0]
        
    def mark_in_progress(self, task_id: str) -> None:
        """Mark a task as in progress."""
        if task_id in self._pending_queue:
            self._pending_queue.remove(task_id)
        self._in_progress.add(task_id)
        
    def mark_completed(self, task_id: str) -> None:
        """Mark a task as completed."""
        self._in_progress.discard(task_id)
        self._completed.add(task_id)
        
    def mark_failed(self, task_id: str) -> None:
        """Mark a task as failed."""
        self._in_progress.discard(task_id)
        self._failed.add(task_id)
        
    def get_stats(self) -> Dict[str, int]:
        """Get queue statistics."""
        return {
            "total": len(self._tasks),
            "pending": len(self._pending_queue),
            "in_progress": len(self._in_progress),
            "completed": len(self._completed),
            "failed": len(self._failed),
        }


class PlanningEngine(ABC):
    """Abstract base class for planning engines."""
    
    @abstractmethod
    def create_plan(self, tasks: List[Task]) -> ExecutionPlan:
        """Create an execution plan for a set of tasks."""
        pass


class BasicPlanningEngine(PlanningEngine):
    """Basic planning engine with dependency resolution."""
    
    def create_plan(self, tasks: List[Task]) -> ExecutionPlan:
        """Create a dependency-aware execution plan."""
        task_map = {task.task_id: task for task in tasks}
        steps = []
        processed = set()
        parallel_group = 0
        
        # Topological sort with parallel group assignment
        while len(processed) < len(tasks):
            ready_tasks = []
            
            for task in tasks:
                if task.task_id in processed:
                    continue
                    
                # Check if all dependencies are processed
                deps = task.get_dependencies("requires")
                if all(dep_id in processed for dep_id in deps):
                    ready_tasks.append(task)
                    
            if not ready_tasks:
                # Circular dependency or other issue
                remaining = [t for t in tasks if t.task_id not in processed]
                for task in remaining:
                    steps.append(PlanStep(
                        task_id=task.task_id,
                        agent_requirements=task.required_capabilities,
                        parallel_group=parallel_group
                    ))
                    processed.add(task.task_id)
                break
                
            # Add ready tasks to the same parallel group
            for task in ready_tasks:
                steps.append(PlanStep(
                    task_id=task.task_id,
                    agent_requirements=task.required_capabilities,
                    parallel_group=parallel_group
                ))
                processed.add(task.task_id)
                
            parallel_group += 1
            
        return ExecutionPlan(
            plan_id=f"plan-{datetime.now().strftime('%Y%m%d-%H%M%S')}",
            steps=steps
        )


class Planner:
    """
    Main planning component that orchestrates task execution.
    
    Handles task queuing, dependency resolution, and execution planning.
    """
    
    def __init__(
        self, 
        strategy: PlanningStrategy = PlanningStrategy.PRIORITY,
        planning_engine: Optional[PlanningEngine] = None
    ):
        self.strategy = strategy
        self.planning_engine = planning_engine or BasicPlanningEngine()
        self.queue = TaskQueue()
        self.logger = logging.getLogger("pantheon.planner")
        
        # Execution tracking
        self.active_plans: Dict[str, ExecutionPlan] = {}
        self._task_callbacks: Dict[str, List[Callable[[Task], None]]] = {}
        
    def add_task(self, task: Task) -> None:
        """Add a task to the planning system."""
        self.queue.add_task(task)
        self.logger.info(f"Added task: {task.task_id} ({task.task_type})")
        
    def add_tasks(self, tasks: List[Task]) -> str:
        """Add multiple tasks and create an execution plan."""
        for task in tasks:
            self.queue.add_task(task)
            
        plan = self.planning_engine.create_plan(tasks)
        self.active_plans[plan.plan_id] = plan
        
        self.logger.info(f"Created execution plan {plan.plan_id} with {len(plan.steps)} steps")
        return plan.plan_id
        
    def get_next_task(self) -> Optional[Task]:
        """Get the next task to execute."""
        return self.queue.get_next_executable_task(self.strategy)
        
    def assign_task(self, task_id: str, agent_id: str) -> bool:
        """Assign a task to an agent."""
        task = self.queue.get_task(task_id)
        if not task:
            return False
            
        task.assign_agent(agent_id)
        self.queue.mark_in_progress(task_id)
        self.logger.info(f"Assigned task {task_id} to agent {agent_id}")
        return True
        
    def complete_task(self, task_id: str, success: bool, result_data: Any = None, error: str = None) -> None:
        """Mark a task as completed."""
        task = self.queue.get_task(task_id)
        if not task:
            return
            
        from .task import TaskResult
        result = TaskResult(
            success=success,
            data=result_data,
            error=error,
            execution_time=task.get_execution_time() or 0.0
        )
        
        task.complete(result)
        
        if success:
            self.queue.mark_completed(task_id)
            self.logger.info(f"Task completed successfully: {task_id}")
        else:
            if task.should_retry():
                task.retry()
                self.queue.add_task(task)  # Re-add to queue
                self.logger.info(f"Task {task_id} will be retried (attempt {task.retry_count})")
            else:
                self.queue.mark_failed(task_id)
                self.logger.error(f"Task failed: {task_id} - {error}")
                
        # Execute callbacks
        if task_id in self._task_callbacks:
            for callback in self._task_callbacks[task_id]:
                try:
                    callback(task)
                except Exception as e:
                    self.logger.error(f"Error in task callback: {e}")
                    
    def cancel_task(self, task_id: str) -> bool:
        """Cancel a task."""
        task = self.queue.get_task(task_id)
        if not task:
            return False
            
        if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            return False
            
        task.cancel()
        self.queue.remove_task(task_id)
        self.logger.info(f"Task cancelled: {task_id}")
        return True
        
    def get_plan(self, plan_id: str) -> Optional[ExecutionPlan]:
        """Get an execution plan by ID."""
        return self.active_plans.get(plan_id)
        
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        return self.queue.get_task(task_id)
        
    def add_task_callback(self, task_id: str, callback: Callable[[Task], None]) -> None:
        """Add a callback to be executed when a task completes."""
        if task_id not in self._task_callbacks:
            self._task_callbacks[task_id] = []
        self._task_callbacks[task_id].append(callback)
        
    def get_queue_status(self) -> Dict[str, Any]:
        """Get current queue status."""
        stats = self.queue.get_stats()
        return {
            **stats,
            "strategy": self.strategy.value,
            "active_plans": len(self.active_plans),
            "timestamp": datetime.now().isoformat(),
        }