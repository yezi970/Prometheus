"""
Prometheus 错误处理器 — 自动重试与熔断恢复
===============================================
支持: 指数退避重试、熔断器、错误分类、恢复策略
"""
import time
import threading
from enum import Enum
from typing import Dict, Any, Optional, Callable, Type
from dataclasses import dataclass, field


class ErrorCategory(Enum):
    """错误分类"""
    TRANSIENT = "transient"        # 临时性错误(可重试): 网络超时、API限流
    PERMANENT = "permanent"        # 永久性错误(不重试): 参数错误、权限不足
    RESOURCE = "resource"          # 资源错误: 内存不足、磁盘满
    DEPENDENCY = "dependency"      # 依赖错误: 上游任务失败
    TIMEOUT = "timeout"            # 超时错误
    ENCRYPTION = "encryption"      # 加密相关错误
    PARSE = "parse"                # 解析错误
    UNKNOWN = "unknown"            # 未知错误


@dataclass
class RetryPolicy:
    """重试策略"""
    max_retries: int = 3
    delay: float = 1.0            # 初始延迟(秒)
    backoff: float = 2.0          # 退避倍数
    max_delay: float = 60.0       # 最大延迟
    jitter: bool = True           # 是否添加随机抖动
    retryable_categories: list = field(default_factory=lambda: [
        ErrorCategory.TRANSIENT,
        ErrorCategory.TIMEOUT,
    ])


@dataclass
class CircuitBreaker:
    """熔断器"""
    failure_threshold: int = 5         # 连续失败次数阈值
    recovery_timeout: float = 30.0     # 恢复超时(秒)
    half_open_max_requests: int = 1    # 半开状态最大请求数
    state: str = "closed"              # closed, open, half_open
    failure_count: int = 0
    last_failure_time: float = 0.0
    success_count: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def call(self, func: Callable, *args, **kwargs) -> Any:
        """通过熔断器调用函数"""
        with self._lock:
            if self.state == "open":
                if time.time() - self.last_failure_time >= self.recovery_timeout:
                    self.state = "half_open"
                    self.success_count = 0
                else:
                    raise TaskError(
                        "熔断器已打开",
                        category=ErrorCategory.DEPENDENCY,
                        recoverable=True,
                    )

            if self.state == "half_open":
                if self.success_count >= self.half_open_max_requests:
                    raise TaskError(
                        "熔断器半开状态已达最大请求数",
                        category=ErrorCategory.DEPENDENCY,
                        recoverable=True,
                    )

        try:
            result = func(*args, **kwargs)
            with self._lock:
                self._on_success()
            return result
        except Exception as e:
            with self._lock:
                self._on_failure()
            raise e

    def _on_success(self):
        """成功回调"""
        self.failure_count = 0
        if self.state == "half_open":
            self.success_count += 1
            if self.success_count >= self.half_open_max_requests:
                self.state = "closed"

    def _on_failure(self):
        """失败回调"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.state == "half_open" or (
            self.state == "closed" and self.failure_count >= self.failure_threshold
        ):
            self.state = "open"


class TaskError(Exception):
    """任务执行错误"""

    def __init__(
        self,
        message: str,
        category: ErrorCategory = ErrorCategory.UNKNOWN,
        recoverable: bool = False,
        original_error: Optional[Exception] = None,
        context: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.category = category
        self.recoverable = recoverable
        self.original_error = original_error
        self.context = context or {}


class ErrorHandler:
    """错误处理器"""

    def __init__(self):
        self._circuit_breakers: Dict[str, CircuitBreaker] = {}
        self._error_counts: Dict[str, int] = {}
        self._lock = threading.Lock()

    def classify_error(self, error: Exception) -> ErrorCategory:
        """分类错误类型"""
        error_str = str(error).lower()
        error_type = type(error).__name__

        # 超时错误
        if "timeout" in error_str or "timed out" in error_str:
            return ErrorCategory.TIMEOUT

        # 网络错误
        if any(kw in error_str for kw in ["connection", "network", "refused", "reset"]):
            return ErrorCategory.TRANSIENT

        # API限流
        if any(kw in error_str for kw in ["rate limit", "too many requests", "429"]):
            return ErrorCategory.TRANSIENT

        # 资源错误
        if any(kw in error_str for kw in ["memory", "disk full", "no space"]):
            return ErrorCategory.RESOURCE

        # 权限错误
        if "permission" in error_str or "unauthorized" in error_str:
            return ErrorCategory.PERMANENT

        # 解析错误
        if any(kw in error_str for kw in ["parse", "decode", "unpack", "invalid format"]):
            return ErrorCategory.PARSE

        # 加密错误
        if any(kw in error_str for kw in ["encrypt", "decrypt", "cipher", "key"]):
            return ErrorCategory.ENCRYPTION

        return ErrorCategory.UNKNOWN

    def should_retry(self, error: Exception, policy: RetryPolicy, attempt: int) -> bool:
        """判断是否应该重试"""
        if attempt >= policy.max_retries:
            return False

        if isinstance(error, TaskError):
            if not error.recoverable:
                return False
            if error.category not in policy.retryable_categories:
                return False
            return True

        # 通用错误：检查是否可重试
        category = self.classify_error(error)
        return category in policy.retryable_categories

    def get_circuit_breaker(self, name: str) -> CircuitBreaker:
        """获取或创建熔断器"""
        with self._lock:
            if name not in self._circuit_breakers:
                self._circuit_breakers[name] = CircuitBreaker()
            return self._circuit_breakers[name]

    def record_error(self, task_id: str) -> int:
        """记录错误计数"""
        with self._lock:
            self._error_counts[task_id] = self._error_counts.get(task_id, 0) + 1
            return self._error_counts[task_id]

    def reset_error_count(self, task_id: str):
        """重置错误计数"""
        with self._lock:
            self._error_counts.pop(task_id, None)

    def wrap(self, func: Callable, policy: Optional[RetryPolicy] = None) -> Callable:
        """
        包装函数，添加自动重试

        Args:
            func: 要包装的函数
            policy: 重试策略

        Returns:
            Callable: 带重试的包装函数
        """
        if policy is None:
            policy = RetryPolicy()

        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(policy.max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if not self.should_retry(e, policy, attempt):
                        raise
                    delay = policy.delay * (policy.backoff ** attempt)
                    if policy.max_delay:
                        delay = min(delay, policy.max_delay)
                    if policy.jitter:
                        import random
                        delay *= 0.5 + random.random()
                    time.sleep(delay)
            raise last_error  # type: ignore

        return wrapper
