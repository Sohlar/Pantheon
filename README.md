# 🏛️ Pantheon: Foundational Agentic Framework

**A robust, scalable, and developer-friendly framework for building multi-agent systems.**

Pantheon provides indie developers with the essential infrastructure components needed to create sophisticated agentic platforms without the complexity of enterprise-grade solutions like AutoGen or CrewAI.

## ✨ Features

### Core Infrastructure Components

- **🤖 Agent Management System**: Lifecycle management, health monitoring, and capability-based discovery
- **📋 Task & Planning Layer**: Intelligent task decomposition, dependency resolution, and execution planning
- **🧠 Memory & State Management**: Hierarchical memory (working, episodic, semantic) with persistence
- **💬 Communication Hub**: Pub/sub messaging, request-response patterns, and reliable message delivery

### Developer Experience

- **🚀 Simple API**: Start building agents in minutes, not hours
- **🔧 Extensible Architecture**: Easy to customize and extend for specific use cases  
- **📊 Built-in Observability**: Comprehensive logging, metrics, and system monitoring
- **🏗️ Production Ready**: Async/await patterns, thread safety, and error handling

## 🚀 Quick Start

### Installation

```bash
pip install -e .
```

### Basic Usage

```python
import asyncio
from pantheon import Agent, AgentCapability, PantheonFramework

class MyAgent(Agent):
    async def initialize(self):
        self.add_capability(AgentCapability("calculate", "Basic math operations"))
    
    async def execute_task(self, task):
        if task.task_type == "add":
            nums = task.parameters["numbers"]
            return sum(nums)
        
    async def cleanup(self):
        pass

async def main():
    async with PantheonFramework() as framework:
        # Register your agent type
        framework.register_agent_type(MyAgent, "calculator")
        
        # Create and start an agent
        agent = await framework.create_agent("calculator", name="Math-Bot")
        await framework.start_agent(agent.agent_id)
        
        # Add a task
        task_id = framework.add_task(
            task_type="add",
            parameters={"numbers": [1, 2, 3, 4, 5]},
            required_capabilities=["calculate"]
        )
        
        # Wait for completion
        await asyncio.sleep(2)
        
        # Check result
        task = framework.get_task(task_id)
        print(f"Result: {task.result.data}")  # Output: Result: 15

if __name__ == "__main__":
    asyncio.run(main())
```

## 📖 Examples

### Simple Agent
See `examples/simple_agent.py` for a complete example of an agent with multiple capabilities:

```bash
python examples/simple_agent.py
```

### Collaborative Agents  
See `examples/collaborative_agents.py` for agents that communicate and coordinate:

```bash
python examples/collaborative_agents.py
```

## 🏗️ Architecture

Pantheon is built around four core components:

### 1. Agent Management System
- **Agent Registry**: Type registration and instance management
- **Lifecycle Management**: Start, stop, restart agents with health monitoring
- **Capability Discovery**: Find agents by their abilities
- **Load Balancing**: Automatic task distribution

### 2. Task & Planning Layer
- **Task Queue**: Priority-based task queuing with dependency support
- **Planning Engine**: Intelligent task decomposition and execution planning
- **Retry Logic**: Configurable retry mechanisms for failed tasks
- **Progress Tracking**: Real-time task status and metrics

### 3. Memory & State Management  
- **Working Memory**: Short-term, task-specific data with TTL
- **Episodic Memory**: Experience and event storage
- **Semantic Memory**: Long-term knowledge and facts
- **Memory Stores**: Pluggable storage backends (in-memory, Redis, etc.)

### 4. Communication Hub
- **Message Bus**: Reliable message delivery between agents
- **Pub/Sub**: Topic-based broadcasting and subscriptions  
- **Request/Response**: Synchronous communication patterns
- **Message Routing**: Intelligent message routing and handling

## 🔧 Advanced Usage

### Custom Memory Store

```python
from pantheon.core.memory import MemoryStore, MemoryEntry

class RedisMemoryStore(MemoryStore):
    def __init__(self, redis_url):
        self.redis = redis.from_url(redis_url)
    
    def get(self, key):
        # Implementation
        pass
        
    # ... other methods

# Use custom store
framework = PantheonFramework()
framework.memory.store = RedisMemoryStore("redis://localhost:6379")
```

### Message Handlers

```python
from pantheon.core.communication import MessageHandler, Message

class CustomMessageHandler(MessageHandler):
    async def handle_message(self, message):
        if message.content.get("type") == "custom_request":
            return message.create_response(
                sender_id="system",
                content={"status": "processed"}
            )
    
    def can_handle(self, message):
        return message.message_type == MessageType.REQUEST

# Register handler
framework.message_bus.router.register_handler(CustomMessageHandler())
```

### Planning Strategies

```python
from pantheon.core.planner import PlanningStrategy

# Different planning approaches
framework = PantheonFramework(
    planning_strategy=PlanningStrategy.DEPENDENCY  # or PRIORITY, FIFO, LOAD_BALANCED
)
```

## 📊 Monitoring & Observability

Get comprehensive system status:

```python
status = framework.get_system_status()
print(f"Active agents: {status['agent_manager']['total_agents']}")
print(f"Pending tasks: {status['planner']['pending']}")  
print(f"Success rate: {status['agent_manager']['success_rate']:.2%}")
```

## 🎯 Comparison with Other Frameworks

| Feature | Pantheon | AutoGen | CrewAI | LangGraph |
|---------|----------|---------|---------|-----------|
| **Complexity** | Low | High | Medium | Medium |
| **Setup Time** | Minutes | Hours | Hours | Hours |
| **Enterprise Features** | Core only | Full | Full | Full |
| **Customizability** | High | Medium | Low | High |
| **Learning Curve** | Gentle | Steep | Medium | Steep |
| **Target Audience** | Indie devs | Enterprises | Teams | Advanced devs |

## 🛠️ Development

### Running Tests

```bash
pip install -e ".[dev]"
pytest
```

### Code Quality

```bash
black pantheon/
isort pantheon/
mypy pantheon/
flake8 pantheon/
```

## 🤝 Contributing

We welcome contributions! Please see our contributing guidelines for details.

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

## 🙏 Acknowledgments

Inspired by the architecture patterns found in:
- [DeepResearchAgent](https://github.com/SkyworkAI/DeepResearchAgent) - Hierarchical agent systems
- [Co-Sight](https://github.com/ZTE-AICloud/Co-Sight) - Modular AI research platforms  
- [AWorld](https://github.com/inclusionAI/AWorld) - Agent development frameworks

---

**Built for indie developers who want to focus on building great agents, not infrastructure.**