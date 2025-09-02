"""Example of collaborative agents using messaging and coordination."""

import asyncio
import logging
from typing import Any, Dict

from pantheon import Agent, AgentCapability, PantheonFramework, TaskPriority
from pantheon.core.communication import Message, MessageType, MessageHandler


class ResearchAgent(Agent):
    """Agent that specializes in gathering and analyzing information."""
    
    async def initialize(self) -> None:
        """Initialize research capabilities."""
        self.add_capability(AgentCapability(
            name="research",
            description="Research topics and gather information",
            parameters={"topic": "str", "depth": "str"}
        ))
        
        self.add_capability(AgentCapability(
            name="analyze",
            description="Analyze data and extract insights",
            parameters={"data": "any", "analysis_type": "str"}
        ))
        
        # Subscribe to collaboration topics
        if self._message_bus:
            self._message_bus.subscribe(self.agent_id, "research_requests")
            self._message_bus.subscribe(self.agent_id, "analysis_requests")
            
        # Store research data in memory
        if self._memory:
            self._memory.store_semantic("specialization", "research_and_analysis", 
                                       tags={"agent_info", "capabilities"})
                                       
        self.logger.info(f"Research agent {self.name} initialized")
        
    async def execute_task(self, task: Any) -> Any:
        """Execute research or analysis tasks."""
        task_type = task.task_type
        parameters = task.parameters or {}
        
        if task_type == "research":
            return await self._research_topic(parameters)
        elif task_type == "analyze":
            return await self._analyze_data(parameters)
        elif task_type == "collaborative_research":
            return await self._collaborative_research(parameters)
        else:
            raise ValueError(f"Unknown task type: {task_type}")
            
    async def cleanup(self) -> None:
        """Cleanup research agent."""
        self.logger.info(f"Research agent {self.name} cleaning up")
        
    async def _research_topic(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate researching a topic."""
        topic = parameters.get("topic", "")
        depth = parameters.get("depth", "basic")
        
        # Simulate research time
        research_time = 2.0 if depth == "deep" else 1.0
        await asyncio.sleep(research_time)
        
        # Mock research results
        research_data = {
            "topic": topic,
            "findings": [
                f"Key insight about {topic}",
                f"Important fact regarding {topic}",
                f"Statistical data on {topic}"
            ],
            "sources": ["source1.com", "source2.org", "source3.edu"],
            "confidence": 0.85,
            "depth": depth
        }
        
        # Store in episodic memory
        if self._memory:
            self._memory.store_episodic(f"research_{topic}", research_data,
                                       tags={"research", "findings"})
            
        self.logger.info(f"Completed research on: {topic}")
        return research_data
        
    async def _analyze_data(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze provided data."""
        data = parameters.get("data", {})
        analysis_type = parameters.get("analysis_type", "summary")
        
        await asyncio.sleep(1.5)  # Simulate analysis time
        
        analysis = {
            "analysis_type": analysis_type,
            "input_data_size": len(str(data)),
            "key_patterns": ["Pattern A", "Pattern B"],
            "recommendations": [
                "Consider exploring Pattern A further",
                "Pattern B shows promising results"
            ],
            "confidence": 0.78
        }
        
        return analysis
        
    async def _collaborative_research(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Coordinate with other agents for comprehensive research."""
        topic = parameters.get("topic", "")
        
        # First, do our own research
        research_data = await self._research_topic({"topic": topic, "depth": "deep"})
        
        # Request additional perspectives from writing agents
        if self._message_bus:
            await self._message_bus.publish(
                topic="writing_requests",
                content={
                    "request_type": "summary",
                    "topic": topic,
                    "research_data": research_data,
                    "requestor": self.agent_id
                },
                sender_id=self.agent_id
            )
            
        return research_data


class WritingAgent(Agent):
    """Agent that specializes in content creation and documentation."""
    
    async def initialize(self) -> None:
        """Initialize writing capabilities."""
        self.add_capability(AgentCapability(
            name="write",
            description="Create written content",
            parameters={"content_type": "str", "topic": "str", "style": "str"}
        ))
        
        self.add_capability(AgentCapability(
            name="summarize",
            description="Summarize information into concise content",
            parameters={"data": "any", "format": "str"}
        ))
        
        # Subscribe to collaboration topics
        if self._message_bus:
            self._message_bus.subscribe(self.agent_id, "writing_requests")
            
        # Store specialization info
        if self._memory:
            self._memory.store_semantic("specialization", "content_creation", 
                                       tags={"agent_info", "capabilities"})
                                       
        self.logger.info(f"Writing agent {self.name} initialized")
        
    async def execute_task(self, task: Any) -> Any:
        """Execute writing tasks."""
        task_type = task.task_type
        parameters = task.parameters or {}
        
        if task_type == "write":
            return await self._create_content(parameters)
        elif task_type == "summarize":
            return await self._summarize_content(parameters)
        elif task_type == "collaborative_write":
            return await self._collaborative_write(parameters)
        else:
            raise ValueError(f"Unknown task type: {task_type}")
            
    async def cleanup(self) -> None:
        """Cleanup writing agent."""
        self.logger.info(f"Writing agent {self.name} cleaning up")
        
    async def _create_content(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Create written content."""
        content_type = parameters.get("content_type", "article")
        topic = parameters.get("topic", "")
        style = parameters.get("style", "professional")
        
        await asyncio.sleep(2.0)  # Simulate writing time
        
        # Mock content creation
        content = {
            "content_type": content_type,
            "topic": topic,
            "style": style,
            "content": f"This is a {style} {content_type} about {topic}. " +
                      f"It covers the main aspects and provides valuable insights. " +
                      f"The content is tailored for the intended audience.",
            "word_count": 150,
            "readability_score": 8.5
        }
        
        # Store in episodic memory
        if self._memory:
            self._memory.store_episodic(f"content_{topic}", content,
                                       tags={"content", "writing"})
            
        self.logger.info(f"Created {content_type} about: {topic}")
        return content
        
    async def _summarize_content(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Summarize provided data."""
        data = parameters.get("data", {})
        format_type = parameters.get("format", "bullet_points")
        
        await asyncio.sleep(1.0)  # Simulate summarization time
        
        summary = {
            "format": format_type,
            "original_size": len(str(data)),
            "summary": "Key points extracted from the provided data",
            "main_topics": ["Topic 1", "Topic 2", "Topic 3"],
            "compression_ratio": 0.3
        }
        
        return summary
        
    async def _collaborative_write(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Create content based on research from other agents."""
        topic = parameters.get("topic", "")
        
        # Request research data from research agents
        if self._message_bus:
            response = await self._message_bus.request(
                recipient_id=parameters.get("research_agent_id"),
                content={"task": "research", "topic": topic},
                sender_id=self.agent_id,
                timeout=10.0
            )
            
            if response:
                research_data = response.content
                # Create content based on research
                return await self._create_content({
                    "content_type": "report",
                    "topic": topic,
                    "style": "analytical",
                    "research_data": research_data
                })
                
        # Fallback to basic content creation
        return await self._create_content({
            "content_type": "article",
            "topic": topic
        })


class CollaborationHandler(MessageHandler):
    """Handles inter-agent collaboration messages."""
    
    def __init__(self, agent: Agent):
        self.agent = agent
        
    async def handle_message(self, message: Message) -> Optional[Message]:
        """Handle collaboration messages."""
        if message.message_type == MessageType.REQUEST:
            # Handle requests from other agents
            content = message.content
            
            if content.get("task") == "research":
                # Execute research task
                result = await self.agent.execute_task(type('Task', (), {
                    'task_type': 'research',
                    'parameters': {'topic': content.get('topic'), 'depth': 'basic'}
                })())
                
                return message.create_response(
                    sender_id=self.agent.agent_id,
                    content=result
                )
                
        elif message.message_type == MessageType.BROADCAST:
            # Handle broadcast messages
            topics = message.metadata.get("topics", [])
            
            if "writing_requests" in topics:
                content = message.content
                if content.get("request_type") == "summary":
                    # Create a summary based on the research data
                    summary_result = await self.agent._summarize_content({
                        "data": content.get("research_data"),
                        "format": "executive_summary"
                    })
                    
                    # Send response back to requestor
                    return Message(
                        message_id=str(__import__('uuid').uuid4()),
                        sender_id=self.agent.agent_id,
                        recipient_id=content.get("requestor"),
                        message_type=MessageType.NOTIFICATION,
                        content={
                            "summary": summary_result,
                            "collaboration_type": "research_summary"
                        }
                    )
                    
        return None
        
    def can_handle(self, message: Message) -> bool:
        """Check if this handler can process the message."""
        return (
            message.message_type in [MessageType.REQUEST, MessageType.BROADCAST] and
            message.recipient_id == self.agent.agent_id
        )


async def main():
    """Demonstrate collaborative agents working together."""
    logging.basicConfig(level=logging.INFO)
    
    async with PantheonFramework() as framework:
        print("🤝 Collaborative Agents Example")
        print("=" * 50)
        
        # Register agent types
        framework.register_agent_type(ResearchAgent, "research_agent")
        framework.register_agent_type(WritingAgent, "writing_agent")
        
        # Create agents
        researcher = await framework.create_agent(
            type_name="research_agent",
            name="Senior-Researcher"
        )
        
        writer = await framework.create_agent(
            type_name="writing_agent",
            name="Content-Writer"
        )
        
        if not researcher or not writer:
            print("❌ Failed to create agents")
            return
            
        # Set up collaboration handlers
        research_handler = CollaborationHandler(researcher)
        writing_handler = CollaborationHandler(writer)
        
        framework.message_bus.router.register_handler(research_handler)
        framework.message_bus.router.register_handler(writing_handler)
        
        # Start agents
        await framework.start_agent(researcher.agent_id)
        await framework.start_agent(writer.agent_id)
        
        print(f"✅ Started collaborative agents: {researcher.name}, {writer.name}")
        
        # Add collaborative tasks
        print("\n📋 Adding collaborative tasks...")
        
        # Independent tasks
        research_task = framework.add_task(
            task_type="research",
            parameters={
                "topic": "Artificial Intelligence in Healthcare",
                "depth": "deep"
            },
            required_capabilities=["research"],
            priority=TaskPriority.HIGH
        )
        
        writing_task = framework.add_task(
            task_type="write",
            parameters={
                "content_type": "blog_post",
                "topic": "Future of Remote Work",
                "style": "conversational"
            },
            required_capabilities=["write"]
        )
        
        # Collaborative task
        collab_task = framework.add_task(
            task_type="collaborative_research",
            parameters={"topic": "Sustainable Technology Trends"},
            required_capabilities=["research"]
        )
        
        print(f"Added tasks: {research_task[:8]}, {writing_task[:8]}, {collab_task[:8]}")
        
        # Wait for completion
        print("\n⏳ Processing tasks and collaboration...")
        
        await asyncio.sleep(8)  # Give time for tasks and collaboration
        
        # Show results
        print("\n📊 Results:")
        print("-" * 30)
        
        for task_id, name in [(research_task, "Research"), (writing_task, "Writing"), (collab_task, "Collaborative")]:
            task = framework.get_task(task_id)
            if task and task.result and task.result.success:
                result = task.result.data
                if isinstance(result, dict):
                    if "topic" in result:
                        print(f"{name}: ✅ Completed '{result['topic']}'")
                    elif "content_type" in result:
                        print(f"{name}: ✅ Created {result['content_type']} ({result.get('word_count', 0)} words)")
                    else:
                        print(f"{name}: ✅ Completed successfully")
                else:
                    print(f"{name}: ✅ {result}")
            elif task:
                print(f"{name}: ❌ {task.status.value}")
            else:
                print(f"{name}: ❓ Not found")
                
        # Show agent memories
        print("\n🧠 Agent Memories:")
        print("-" * 20)
        
        research_memories = researcher._memory.get_stats() if researcher._memory else {}
        writing_memories = writer._memory.get_stats() if writer._memory else {}
        
        print(f"Researcher memory: {research_memories.get('episodic_memory', 0)} episodes, {research_memories.get('semantic_memory', 0)} facts")
        print(f"Writer memory: {writing_memories.get('episodic_memory', 0)} episodes, {writing_memories.get('semantic_memory', 0)} facts")
        
        # Show system status
        status = framework.get_system_status()
        print(f"\n📈 Collaboration Stats:")
        print(f"Messages sent: {status['message_bus']['messages_sent']}")
        print(f"Active subscriptions: {status['message_bus']['active_subscriptions']}")
        
        print("\n🎉 Collaborative example completed!")


if __name__ == "__main__":
    asyncio.run(main())