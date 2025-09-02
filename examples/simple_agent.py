"""Example of a simple agent implementation using the Pantheon framework."""

import asyncio
import logging
from typing import Any, Dict

from pantheon import Agent, AgentCapability, PantheonFramework, TaskPriority


class SimpleAgent(Agent):
    """A simple example agent that can perform basic calculations and text processing."""
    
    async def initialize(self) -> None:
        """Initialize the agent with its capabilities."""
        # Add capabilities this agent can perform
        self.add_capability(AgentCapability(
            name="calculate",
            description="Perform basic mathematical calculations",
            parameters={"operation": "str", "operands": "list"}
        ))
        
        self.add_capability(AgentCapability(
            name="text_process",
            description="Process text (uppercase, lowercase, count words)",
            parameters={"text": "str", "operation": "str"}
        ))
        
        self.logger.info(f"Simple agent {self.name} initialized with {len(self.capabilities)} capabilities")
        
    async def execute_task(self, task: Any) -> Any:
        """Execute a task based on its type."""
        task_type = task.task_type
        parameters = task.parameters or {}
        
        self.logger.info(f"Executing task: {task_type} with parameters: {parameters}")
        
        if task_type == "calculate":
            return await self._calculate(parameters)
        elif task_type == "text_process":
            return await self._process_text(parameters)
        elif task_type == "sleep":
            # Simple delay task for testing
            duration = parameters.get("duration", 1.0)
            await asyncio.sleep(duration)
            return f"Slept for {duration} seconds"
        else:
            raise ValueError(f"Unknown task type: {task_type}")
            
    async def cleanup(self) -> None:
        """Cleanup when agent is terminated."""
        self.logger.info(f"Simple agent {self.name} is cleaning up")
        
    async def _calculate(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Perform mathematical calculations."""
        operation = parameters.get("operation", "add")
        operands = parameters.get("operands", [])
        
        if not operands:
            raise ValueError("No operands provided for calculation")
            
        if operation == "add":
            result = sum(operands)
        elif operation == "multiply":
            result = 1
            for operand in operands:
                result *= operand
        elif operation == "subtract":
            if len(operands) < 2:
                raise ValueError("Subtraction requires at least 2 operands")
            result = operands[0]
            for operand in operands[1:]:
                result -= operand
        elif operation == "divide":
            if len(operands) < 2:
                raise ValueError("Division requires at least 2 operands")
            result = operands[0]
            for operand in operands[1:]:
                if operand == 0:
                    raise ValueError("Division by zero")
                result /= operand
        else:
            raise ValueError(f"Unknown operation: {operation}")
            
        return {
            "operation": operation,
            "operands": operands,
            "result": result
        }
        
    async def _process_text(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Process text based on the specified operation."""
        text = parameters.get("text", "")
        operation = parameters.get("operation", "uppercase")
        
        if operation == "uppercase":
            result = text.upper()
        elif operation == "lowercase":
            result = text.lower()
        elif operation == "word_count":
            result = len(text.split())
        elif operation == "char_count":
            result = len(text)
        elif operation == "reverse":
            result = text[::-1]
        else:
            raise ValueError(f"Unknown text operation: {operation}")
            
        return {
            "original_text": text,
            "operation": operation,
            "result": result
        }


async def main():
    """Example usage of the SimpleAgent with Pantheon framework."""
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Create and start the framework
    async with PantheonFramework() as framework:
        print("🏛️  Pantheon Framework Example")
        print("=" * 50)
        
        # Register the SimpleAgent type
        framework.register_agent_type(SimpleAgent, "simple_agent")
        
        # Create some agents
        agent1 = await framework.create_agent(
            type_name="simple_agent",
            name="Calculator-Agent"
        )
        
        agent2 = await framework.create_agent(
            type_name="simple_agent", 
            name="Text-Agent"
        )
        
        if not agent1 or not agent2:
            print("❌ Failed to create agents")
            return
            
        # Start the agents
        await framework.start_agent(agent1.agent_id)
        await framework.start_agent(agent2.agent_id)
        
        print(f"✅ Created and started agents: {agent1.name}, {agent2.name}")
        
        # Add some tasks
        print("\n📝 Adding tasks...")
        
        # Math tasks
        task1_id = framework.add_task(
            task_type="calculate",
            parameters={
                "operation": "add",
                "operands": [10, 20, 30]
            },
            required_capabilities=["calculate"],
            priority=TaskPriority.HIGH
        )
        
        task2_id = framework.add_task(
            task_type="calculate", 
            parameters={
                "operation": "multiply",
                "operands": [5, 4, 3]
            },
            required_capabilities=["calculate"]
        )
        
        # Text processing tasks
        task3_id = framework.add_task(
            task_type="text_process",
            parameters={
                "text": "Hello Pantheon Framework!",
                "operation": "uppercase"
            },
            required_capabilities=["text_process"]
        )
        
        task4_id = framework.add_task(
            task_type="text_process",
            parameters={
                "text": "The quick brown fox jumps over the lazy dog",
                "operation": "word_count"
            },
            required_capabilities=["text_process"]
        )
        
        # Simple delay task (any agent can handle)
        task5_id = framework.add_task(
            task_type="sleep",
            parameters={"duration": 2.0}
        )
        
        print(f"Added tasks: {task1_id[:8]}, {task2_id[:8]}, {task3_id[:8]}, {task4_id[:8]}, {task5_id[:8]}")
        
        # Wait for tasks to complete
        print("\n⏳ Waiting for tasks to complete...")
        
        # Check task completion
        max_wait = 15  # seconds
        elapsed = 0
        
        while elapsed < max_wait:
            await asyncio.sleep(1)
            elapsed += 1
            
            # Check if all tasks are done
            tasks = [
                framework.get_task(task1_id),
                framework.get_task(task2_id), 
                framework.get_task(task3_id),
                framework.get_task(task4_id),
                framework.get_task(task5_id)
            ]
            
            completed_tasks = [t for t in tasks if t and t.status.value in ["completed", "failed"]]
            
            if len(completed_tasks) == len(tasks):
                break
                
            if elapsed % 3 == 0:  # Print status every 3 seconds
                status = framework.get_system_status()
                pending = status["planner"]["pending"]
                in_progress = status["planner"]["in_progress"]
                print(f"   Status: {pending} pending, {in_progress} in progress")
        
        # Show results
        print("\n📊 Task Results:")
        print("-" * 30)
        
        for i, task_id in enumerate([task1_id, task2_id, task3_id, task4_id, task5_id], 1):
            task = framework.get_task(task_id)
            if task:
                if task.result and task.result.success:
                    print(f"Task {i}: ✅ {task.result.data}")
                elif task.result:
                    print(f"Task {i}: ❌ Error: {task.result.error}")
                else:
                    print(f"Task {i}: ⏳ {task.status.value}")
            else:
                print(f"Task {i}: ❓ Not found")
                
        # Show system status
        print("\n📈 System Status:")
        print("-" * 20)
        status = framework.get_system_status()
        print(f"Agents: {status['agent_manager']['total_agents']}")
        print(f"Tasks completed: {status['agent_manager']['total_tasks_completed']}")
        print(f"Success rate: {status['agent_manager']['success_rate']:.2%}")
        print(f"Messages sent: {status['message_bus']['messages_sent']}")
        
        print("\n🎉 Example completed!")


if __name__ == "__main__":
    asyncio.run(main())