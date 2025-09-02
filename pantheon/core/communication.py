"""Communication system for inter-agent messaging in the Pantheon framework."""

import asyncio
import json
import logging
import uuid
from abc import ABC, abstractmethod
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set
from weakref import WeakSet
import threading


class MessageType(Enum):
    """Types of messages that can be sent between agents."""
    REQUEST = "request"
    RESPONSE = "response"
    NOTIFICATION = "notification"
    BROADCAST = "broadcast"
    ERROR = "error"


class MessagePriority(Enum):
    """Message priority levels."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


@dataclass
class Message:
    """Represents a message in the communication system."""
    message_id: str
    sender_id: str
    recipient_id: Optional[str]  # None for broadcast messages
    message_type: MessageType
    content: Any
    priority: MessagePriority = MessagePriority.NORMAL
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: Optional[str] = None  # For request-response correlation
    metadata: Dict[str, Any] = field(default_factory=dict)
    expires_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary for serialization."""
        return {
            "message_id": self.message_id,
            "sender_id": self.sender_id,
            "recipient_id": self.recipient_id,
            "message_type": self.message_type.value,
            "content": self.content,
            "priority": self.priority.value,
            "timestamp": self.timestamp.isoformat(),
            "correlation_id": self.correlation_id,
            "metadata": self.metadata,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Message":
        """Create message from dictionary."""
        return cls(
            message_id=data["message_id"],
            sender_id=data["sender_id"],
            recipient_id=data.get("recipient_id"),
            message_type=MessageType(data["message_type"]),
            content=data["content"],
            priority=MessagePriority(data.get("priority", MessagePriority.NORMAL.value)),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            correlation_id=data.get("correlation_id"),
            metadata=data.get("metadata", {}),
            expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None,
        )
        
    def is_expired(self) -> bool:
        """Check if message has expired."""
        return self.expires_at is not None and datetime.now() > self.expires_at
        
    def create_response(self, sender_id: str, content: Any, message_type: MessageType = MessageType.RESPONSE) -> "Message":
        """Create a response message to this message."""
        return Message(
            message_id=str(uuid.uuid4()),
            sender_id=sender_id,
            recipient_id=self.sender_id,
            message_type=message_type,
            content=content,
            correlation_id=self.message_id,
            priority=self.priority,
        )


class MessageHandler(ABC):
    """Abstract base class for message handlers."""
    
    @abstractmethod
    async def handle_message(self, message: Message) -> Optional[Message]:
        """Handle a message and optionally return a response."""
        pass
        
    @abstractmethod
    def can_handle(self, message: Message) -> bool:
        """Check if this handler can process the given message."""
        pass


class MessageQueue:
    """Thread-safe message queue with priority support."""
    
    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self._queues: Dict[MessagePriority, deque] = {
            priority: deque() for priority in MessagePriority
        }
        self._condition = threading.Condition()
        self._size = 0
        
    def put(self, message: Message) -> bool:
        """Add a message to the queue."""
        if message.is_expired():
            return False
            
        with self._condition:
            if self._size >= self.max_size:
                # Remove oldest low priority message if possible
                if self._queues[MessagePriority.LOW]:
                    self._queues[MessagePriority.LOW].popleft()
                    self._size -= 1
                else:
                    return False  # Queue full
                    
            self._queues[message.priority].append(message)
            self._size += 1
            self._condition.notify()
            return True
            
    def get(self, timeout: Optional[float] = None) -> Optional[Message]:
        """Get the next message from the queue (highest priority first)."""
        with self._condition:
            end_time = None
            if timeout is not None:
                end_time = datetime.now().timestamp() + timeout
                
            while self._size == 0:
                if end_time is not None:
                    remaining = end_time - datetime.now().timestamp()
                    if remaining <= 0:
                        return None
                    self._condition.wait(remaining)
                else:
                    self._condition.wait()
                    
            # Get highest priority message
            for priority in reversed(list(MessagePriority)):
                if self._queues[priority]:
                    message = self._queues[priority].popleft()
                    self._size -= 1
                    
                    # Check if expired
                    if message.is_expired():
                        continue
                        
                    return message
                    
            return None
            
    def size(self) -> int:
        """Get current queue size."""
        with self._condition:
            return self._size
            
    def clear(self) -> None:
        """Clear all messages from the queue."""
        with self._condition:
            for queue in self._queues.values():
                queue.clear()
            self._size = 0


class MessageRouter:
    """Routes messages to appropriate handlers based on patterns."""
    
    def __init__(self):
        self._handlers: List[MessageHandler] = []
        self._topic_handlers: Dict[str, List[MessageHandler]] = defaultdict(list)
        self._type_handlers: Dict[MessageType, List[MessageHandler]] = defaultdict(list)
        self.logger = logging.getLogger("pantheon.message_router")
        
    def register_handler(
        self, 
        handler: MessageHandler,
        message_types: Optional[List[MessageType]] = None,
        topics: Optional[List[str]] = None
    ) -> None:
        """Register a message handler."""
        self._handlers.append(handler)
        
        if message_types:
            for msg_type in message_types:
                self._type_handlers[msg_type].append(handler)
                
        if topics:
            for topic in topics:
                self._topic_handlers[topic].append(handler)
                
        self.logger.info(f"Registered message handler: {handler.__class__.__name__}")
        
    def unregister_handler(self, handler: MessageHandler) -> None:
        """Unregister a message handler."""
        if handler in self._handlers:
            self._handlers.remove(handler)
            
        # Remove from type handlers
        for handlers in self._type_handlers.values():
            if handler in handlers:
                handlers.remove(handler)
                
        # Remove from topic handlers
        for handlers in self._topic_handlers.values():
            if handler in handlers:
                handlers.remove(handler)
                
        self.logger.info(f"Unregistered message handler: {handler.__class__.__name__}")
        
    async def route_message(self, message: Message) -> List[Message]:
        """Route a message to appropriate handlers and collect responses."""
        responses = []
        
        # Find handlers for this message
        handlers = set()
        
        # Check type-specific handlers
        handlers.update(self._type_handlers.get(message.message_type, []))
        
        # Check topic handlers (topics stored in metadata)
        topics = message.metadata.get("topics", [])
        for topic in topics:
            handlers.update(self._topic_handlers.get(topic, []))
            
        # Check general handlers
        for handler in self._handlers:
            if handler.can_handle(message):
                handlers.add(handler)
                
        # Process message with all matching handlers
        for handler in handlers:
            try:
                response = await handler.handle_message(message)
                if response:
                    responses.append(response)
            except Exception as e:
                self.logger.error(f"Error in handler {handler.__class__.__name__}: {e}")
                
                # Create error response
                error_response = message.create_response(
                    sender_id="system",
                    content={"error": str(e)},
                    message_type=MessageType.ERROR
                )
                responses.append(error_response)
                
        return responses


class MessageBus:
    """
    Central communication hub for the Pantheon framework.
    
    Provides publish-subscribe messaging, request-response patterns,
    and reliable message delivery between agents.
    """
    
    def __init__(self):
        self.router = MessageRouter()
        self._agent_queues: Dict[str, MessageQueue] = {}
        self._subscribers: Dict[str, Set[str]] = defaultdict(set)  # topic -> agent_ids
        self._request_waiters: Dict[str, asyncio.Future] = {}  # correlation_id -> future
        self._running = False
        self._dispatch_task: Optional[asyncio.Task] = None
        self.logger = logging.getLogger("pantheon.message_bus")
        self._lock = threading.RLock()
        
        # Statistics
        self._stats = {
            "messages_sent": 0,
            "messages_delivered": 0,
            "messages_failed": 0,
            "active_subscriptions": 0,
        }
        
    async def start(self) -> None:
        """Start the message bus."""
        if self._running:
            return
            
        self._running = True
        self.logger.info("Starting Message Bus")
        
        # Start message dispatcher
        self._dispatch_task = asyncio.create_task(self._message_dispatcher())
        
    async def stop(self) -> None:
        """Stop the message bus."""
        if not self._running:
            return
            
        self.logger.info("Stopping Message Bus")
        self._running = False
        
        # Cancel dispatcher
        if self._dispatch_task:
            self._dispatch_task.cancel()
            try:
                await self._dispatch_task
            except asyncio.CancelledError:
                pass
                
        # Cancel pending requests
        for future in self._request_waiters.values():
            if not future.done():
                future.cancel()
        self._request_waiters.clear()
        
    def register_agent(self, agent_id: str) -> None:
        """Register an agent with the message bus."""
        with self._lock:
            if agent_id not in self._agent_queues:
                self._agent_queues[agent_id] = MessageQueue()
                self.logger.info(f"Registered agent: {agent_id}")
                
    def unregister_agent(self, agent_id: str) -> None:
        """Unregister an agent from the message bus."""
        with self._lock:
            if agent_id in self._agent_queues:
                del self._agent_queues[agent_id]
                
                # Remove from all subscriptions
                for topic, subscribers in self._subscribers.items():
                    subscribers.discard(agent_id)
                    
                self.logger.info(f"Unregistered agent: {agent_id}")
                
    def subscribe(self, agent_id: str, topic: str) -> None:
        """Subscribe an agent to a topic."""
        with self._lock:
            self._subscribers[topic].add(agent_id)
            self._stats["active_subscriptions"] = sum(len(subs) for subs in self._subscribers.values())
            self.logger.debug(f"Agent {agent_id} subscribed to topic: {topic}")
            
    def unsubscribe(self, agent_id: str, topic: str) -> None:
        """Unsubscribe an agent from a topic."""
        with self._lock:
            self._subscribers[topic].discard(agent_id)
            self._stats["active_subscriptions"] = sum(len(subs) for subs in self._subscribers.values())
            self.logger.debug(f"Agent {agent_id} unsubscribed from topic: {topic}")
            
    async def send_message(self, message: Message) -> bool:
        """Send a message to a specific recipient."""
        if not self._running:
            return False
            
        if message.recipient_id is None:
            return False
            
        with self._lock:
            queue = self._agent_queues.get(message.recipient_id)
            if queue:
                success = queue.put(message)
                if success:
                    self._stats["messages_sent"] += 1
                    self.logger.debug(f"Sent message {message.message_id} to {message.recipient_id}")
                else:
                    self._stats["messages_failed"] += 1
                return success
            else:
                self._stats["messages_failed"] += 1
                self.logger.warning(f"Agent not found: {message.recipient_id}")
                return False
                
    async def publish(self, topic: str, content: Any, sender_id: str, priority: MessagePriority = MessagePriority.NORMAL) -> int:
        """Publish a message to all subscribers of a topic."""
        if not self._running:
            return 0
            
        with self._lock:
            subscribers = self._subscribers.get(topic, set()).copy()
            
        if not subscribers:
            return 0
            
        message = Message(
            message_id=str(uuid.uuid4()),
            sender_id=sender_id,
            recipient_id=None,  # Broadcast
            message_type=MessageType.BROADCAST,
            content=content,
            priority=priority,
            metadata={"topics": [topic]}
        )
        
        sent_count = 0
        for agent_id in subscribers:
            message_copy = Message(
                message_id=str(uuid.uuid4()),
                sender_id=message.sender_id,
                recipient_id=agent_id,
                message_type=message.message_type,
                content=message.content,
                priority=message.priority,
                timestamp=message.timestamp,
                metadata=message.metadata.copy()
            )
            
            if await self.send_message(message_copy):
                sent_count += 1
                
        self.logger.info(f"Published message to topic '{topic}': {sent_count}/{len(subscribers)} delivered")
        return sent_count
        
    async def request(self, recipient_id: str, content: Any, sender_id: str, timeout: float = 30.0) -> Optional[Message]:
        """Send a request and wait for a response."""
        correlation_id = str(uuid.uuid4())
        
        request = Message(
            message_id=str(uuid.uuid4()),
            sender_id=sender_id,
            recipient_id=recipient_id,
            message_type=MessageType.REQUEST,
            content=content,
            correlation_id=correlation_id
        )
        
        # Set up response waiter
        future = asyncio.Future()
        self._request_waiters[correlation_id] = future
        
        try:
            if await self.send_message(request):
                return await asyncio.wait_for(future, timeout=timeout)
            else:
                return None
        except asyncio.TimeoutError:
            self.logger.warning(f"Request {correlation_id} timed out")
            return None
        finally:
            self._request_waiters.pop(correlation_id, None)
            
    async def get_messages(self, agent_id: str, timeout: Optional[float] = None) -> Optional[Message]:
        """Get the next message for an agent."""
        with self._lock:
            queue = self._agent_queues.get(agent_id)
            
        if not queue:
            return None
            
        # Convert to async operation
        loop = asyncio.get_event_loop()
        message = await loop.run_in_executor(None, queue.get, timeout)
        
        if message:
            self._stats["messages_delivered"] += 1
            
            # Handle response messages for pending requests
            if message.message_type == MessageType.RESPONSE and message.correlation_id:
                future = self._request_waiters.get(message.correlation_id)
                if future and not future.done():
                    future.set_result(message)
                    return None  # Don't deliver to agent, handled by request
                    
        return message
        
    def get_queue_size(self, agent_id: str) -> int:
        """Get the current queue size for an agent."""
        with self._lock:
            queue = self._agent_queues.get(agent_id)
            return queue.size() if queue else 0
            
    def get_stats(self) -> Dict[str, Any]:
        """Get message bus statistics."""
        with self._lock:
            return {
                **self._stats,
                "registered_agents": len(self._agent_queues),
                "active_topics": len(self._subscribers),
                "pending_requests": len(self._request_waiters),
                "timestamp": datetime.now().isoformat(),
            }
            
    async def _message_dispatcher(self) -> None:
        """Background task to process messages through the router."""
        while self._running:
            try:
                await asyncio.sleep(0.1)  # Process every 100ms
                
                # Process messages from all queues through the router
                with self._lock:
                    agent_ids = list(self._agent_queues.keys())
                    
                for agent_id in agent_ids:
                    message = await self.get_messages(agent_id, timeout=0.001)
                    if message:
                        responses = await self.router.route_message(message)
                        
                        # Send responses
                        for response in responses:
                            if response.recipient_id:
                                await self.send_message(response)
                                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in message dispatcher: {e}")
                
        self.logger.info("Message dispatcher stopped")