"""
Prometheus ContextBus — Agent间通信总线
===============================================
Named Pipe + 内存队列双重通信机制
支持: 广播、点对点、发布订阅、类型过滤
"""
import time
import queue
import threading
import uuid
from enum import Enum
from typing import Dict, List, Any, Optional, Callable, Set
from dataclasses import dataclass, field
from collections import defaultdict


class MessageType(Enum):
    """消息类型"""
    # 分析流水线消息
    ENGINE_DETECTED = "engine_detected"
    ENCRYPTION_FOUND = "encryption_found"
    FIELD_INFERRED = "field_inferred"
    SCHEMA_BUILT = "schema_built"

    # 结构发现消息
    FIELD_BOUNDARY = "field_boundary"
    TYPE_HINT = "type_hint"
    ARRAY_DETECTED = "array_detected"
    NESTED_STRUCT = "nested_struct"

    # 加密相关
    XOR_KEY_FOUND = "xor_key_found"
    AES_KEY_CANDIDATE = "aes_key_candidate"
    COMPRESSION_DETECTED = "compression_detected"
    CHECKSUM_FOUND = "checksum_found"

    # 语义推断
    SEMANTIC_MATCH = "semantic_match"
    VALUE_RANGE = "value_range"
    CORRELATION_FOUND = "correlation_found"

    # 系统消息
    PROGRESS = "progress"
    WARNING = "warning"
    ERROR = "error"
    LOG = "log"

    # 编辑器生成
    EDITOR_TEMPLATE = "editor_template"
    UI_COMPONENT = "ui_component"


@dataclass
class Message:
    """上下文消息"""
    msg_type: MessageType
    sender: str  # agent_id
    msg_id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])
    payload: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    correlation_id: Optional[str] = None  # 关联ID，用于追踪请求-响应
    priority: int = 0  # 0=normal, 1=high, 2=critical
    ttl: int = 0  # 消息存活时间(秒), 0=永不过期
    tags: List[str] = field(default_factory=list)

    def is_expired(self) -> bool:
        """检查消息是否过期"""
        if self.ttl <= 0:
            return False
        return (time.time() - self.timestamp) > self.ttl

    def to_dict(self) -> Dict[str, Any]:
        """序列化"""
        return {
            "msg_id": self.msg_id,
            "msg_type": self.msg_type.value,
            "sender": self.sender,
            "payload": self.payload,
            "timestamp": self.timestamp,
            "correlation_id": self.correlation_id,
        }


class ContextBus:
    """
    Agent间上下文通信总线

    功能:
      - 发布/订阅模式
      - 消息类型过滤
      - 优先级队列
      - 历史消息回溯
      - 自动过期清理
    """

    def __init__(self, max_history: int = 1000):
        self._subscribers: Dict[str, Dict[MessageType, List[Callable]]] = defaultdict(
            lambda: defaultdict(list)
        )
        self._message_queue: queue.PriorityQueue = queue.PriorityQueue()
        self._history: List[Message] = []
        self._max_history = max_history
        self._lock = threading.RLock()
        self._running = True
        self._dispatch_thread: Optional[threading.Thread] = None

    def start(self):
        """启动消息分发线程"""
        self._running = True
        self._dispatch_thread = threading.Thread(
            target=self._dispatch_loop, daemon=True, name="ContextBus-Dispatcher"
        )
        self._dispatch_thread.start()

    def stop(self):
        """停止消息分发"""
        self._running = False
        if self._dispatch_thread:
            self._dispatch_thread.join(timeout=5)

    def subscribe(self, agent_id: str, msg_type: MessageType, callback: Callable[[Message], None]):
        """
        订阅消息

        Args:
            agent_id: 订阅者ID
            msg_type: 感兴趣的消息类型
            callback: 消息处理回调
        """
        with self._lock:
            self._subscribers[agent_id][msg_type].append(callback)

    def unsubscribe(self, agent_id: str, msg_type: Optional[MessageType] = None):
        """取消订阅"""
        with self._lock:
            if msg_type:
                self._subscribers[agent_id].pop(msg_type, None)
            else:
                self._subscribers.pop(agent_id, None)

    def publish(self, message: Message):
        """
        发布消息

        Args:
            message: 要发布的消息
        """
        with self._lock:
            # 存入历史
            self._history.append(message)
            if len(self._history) > self._max_history:
                self._history = self._history[-self._max_history:]

        # 加入分发队列（优先级取反，因为PriorityQueue是小顶堆）
        self._message_queue.put((-message.priority, time.time(), message))

    def send_direct(self, target_agent: str, message: Message) -> bool:
        """
        点对点发送消息（立即执行回调）

        Args:
            target_agent: 目标Agent ID
            message: 消息内容

        Returns:
            bool: 是否成功发送
        """
        with self._lock:
            if target_agent not in self._subscribers:
                return False
            callbacks = self._subscribers[target_agent].get(message.msg_type, [])
            if not callbacks:
                return False

        # 在锁外执行回调
        for cb in callbacks:
            try:
                cb(message)
            except Exception:
                pass
        return True

    def broadcast(self, message: Message):
        """广播消息给所有订阅者"""
        with self._lock:
            all_callbacks = []
            for agent_subs in self._subscribers.values():
                all_callbacks.extend(agent_subs.get(message.msg_type, []))

        for cb in all_callbacks:
            try:
                cb(message)
            except Exception:
                pass

    def query_history(
        self,
        msg_type: Optional[MessageType] = None,
        sender: Optional[str] = None,
        limit: int = 50,
        since: Optional[float] = None,
    ) -> List[Message]:
        """
        查询历史消息

        Args:
            msg_type: 按类型过滤
            sender: 按发送者过滤
            limit: 返回数量
            since: 时间戳下限

        Returns:
            List[Message]: 匹配的历史消息
        """
        with self._lock:
            results = []
            for msg in reversed(self._history):
                if msg.is_expired():
                    continue
                if msg_type and msg.msg_type != msg_type:
                    continue
                if sender and msg.sender != sender:
                    continue
                if since and msg.timestamp < since:
                    continue
                results.append(msg)
                if len(results) >= limit:
                    break
            return results

    def get_context_snapshot(self, agent_id: str) -> Dict[str, Any]:
        """
        获取Agent的上下文快照
        收集该Agent相关的所有最近消息

        Args:
            agent_id: Agent ID

        Returns:
            Dict: 上下文快照
        """
        with self._lock:
            recent = self._history[-100:]
            relevant = []
            for msg in recent:
                if msg.sender == agent_id or msg.is_expired():
                    continue
                relevant.append({
                    "type": msg.msg_type.value,
                    "sender": msg.sender,
                    "payload": msg.payload,
                    "timestamp": msg.timestamp,
                })

        return {
            "agent_id": agent_id,
            "total_messages": len(relevant),
            "messages": relevant,
            "snapshot_time": time.time(),
        }

    def _dispatch_loop(self):
        """消息分发主循环"""
        while self._running:
            try:
                priority_neg, _, message = self._message_queue.get(timeout=1.0)
            except queue.Empty:
                continue

            if message.is_expired():
                continue

            # 分发给匹配的订阅者
            with self._lock:
                target_callbacks = []
                for agent_id, type_subs in self._subscribers.items():
                    if agent_id == message.sender:
                        continue  # 不发给发送者自己
                    callbacks = type_subs.get(message.msg_type, [])
                    target_callbacks.extend(callbacks)

            for cb in target_callbacks:
                try:
                    cb(message)
                except Exception:
                    pass

    def clear_history(self):
        """清空历史消息"""
        with self._lock:
            self._history.clear()

    def get_stats(self) -> Dict[str, Any]:
        """获取总线统计"""
        with self._lock:
            return {
                "subscribers": len(self._subscribers),
                "queue_size": self._message_queue.qsize(),
                "history_size": len(self._history),
                "running": self._running,
            }
