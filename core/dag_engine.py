"""
Prometheus DAG引擎 — Kahn拓扑排序并行任务编排
=======================================================
支持：
  - 基于Kahn算法的拓扑排序确定执行顺序
  - 同层并行执行（最大化吞吐）
  - 超时熔断 + 自动重试
  - ContextBus跨任务上下文传递
  - 实时进度追踪
"""
import time
import threading
import uuid
from enum import Enum
from typing import Dict, List, Any, Optional, Callable, Set, Tuple
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, Future, TimeoutError as FutureTimeoutError
from collections import deque
import traceback

from .config import get_config
from .error_handler import ErrorHandler, RetryPolicy, TaskError


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"


@dataclass
class TaskNode:
    """DAG任务节点"""
    task_id: str
    name: str
    layer: int  # DAG层级 (0-based)
    handler: Callable  # 任务执行函数 async def handler(context: Dict) -> Dict
    dependencies: List[str] = field(default_factory=list)  # 依赖的task_id列表
    dependents: List[str] = field(default_factory=list)  # 依赖此任务的其他task_id
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    retry_count: int = 0
    max_retries: int = 3
    timeout: int = 300  # 超时秒数
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> float:
        """任务执行耗时"""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return 0.0

    def mark_running(self):
        """标记为运行中"""
        self.status = TaskStatus.RUNNING
        self.start_time = time.time()

    def mark_completed(self, result: Dict[str, Any]):
        """标记为完成"""
        self.status = TaskStatus.COMPLETED
        self.result = result
        self.end_time = time.time()

    def mark_failed(self, error: str):
        """标记为失败"""
        self.status = TaskStatus.FAILED
        self.error = error
        self.end_time = time.time()

    def mark_cancelled(self):
        """标记为取消"""
        self.status = TaskStatus.CANCELLED
        self.end_time = time.time()


@dataclass
class PipelineResult:
    """流水线执行结果"""
    pipeline_id: str
    success: bool
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    cancelled_tasks: int
    total_duration: float
    task_results: Dict[str, Dict[str, Any]]
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    @property
    def completion_rate(self) -> float:
        """完成率"""
        if self.total_tasks == 0:
            return 1.0
        return self.completed_tasks / self.total_tasks


class DAGEngine:
    """
    DAG任务编排引擎

    使用Kahn算法进行拓扑排序，同层任务并行执行。
    支持超时熔断、自动重试、错误恢复和实时进度回调。
    """

    def __init__(self, max_workers: int = None):
        cfg = get_config()
        self.max_workers = max_workers or cfg.dag_max_workers
        self.nodes: Dict[str, TaskNode] = {}
        self.layers: Dict[int, List[str]] = {}  # layer -> [task_ids]
        self.error_handler = ErrorHandler()
        self._executor: Optional[ThreadPoolExecutor] = None
        self._lock = threading.Lock()
        self._progress_callback: Optional[Callable] = None
        self._cancel_flag = threading.Event()

    def add_node(self, node: TaskNode) -> "DAGEngine":
        """添加任务节点"""
        with self._lock:
            self.nodes[node.task_id] = node
            if node.layer not in self.layers:
                self.layers[node.layer] = []
            self.layers[node.layer].append(node.task_id)
        return self

    def add_nodes(self, nodes: List[TaskNode]) -> "DAGEngine":
        """批量添加任务节点"""
        for node in nodes:
            self.add_node(node)
        return self

    def on_progress(self, callback: Callable[[str, TaskStatus, float], None]) -> "DAGEngine":
        """设置进度回调"""
        self._progress_callback = callback
        return self

    def cancel(self):
        """取消所有运行中的任务"""
        self._cancel_flag.set()

    def validate(self) -> Tuple[bool, List[str]]:
        """
        验证DAG的有效性
        检查: 循环依赖、缺失依赖、层级一致性
        """
        errors = []

        # 检查所有依赖是否存在
        for node in self.nodes.values():
            for dep_id in node.dependencies:
                if dep_id not in self.nodes:
                    errors.append(f"任务 '{node.task_id}' 依赖不存在的任务 '{dep_id}'")

        # 检查循环依赖 (DFS + 染色法)
        WHITE, GRAY, BLACK = 0, 1, 2
        color: Dict[str, int] = {tid: WHITE for tid in self.nodes}

        def dfs_cycle(tid: str, path: List[str]) -> bool:
            color[tid] = GRAY
            path.append(tid)
            for dep_id in self.nodes[tid].dependencies:
                if color[dep_id] == GRAY:
                    cycle = " → ".join(path[path.index(dep_id):] + [dep_id])
                    errors.append(f"检测到循环依赖: {cycle}")
                    return True
                if color[dep_id] == WHITE:
                    if dfs_cycle(dep_id, path):
                        return True
            path.pop()
            color[tid] = BLACK
            return False

        for tid in self.nodes:
            if color[tid] == WHITE:
                dfs_cycle(tid, [])

        # 检查依赖的layer是否严格小于当前layer
        for node in self.nodes.values():
            for dep_id in node.dependencies:
                dep_layer = self.nodes[dep_id].layer
                if dep_layer >= node.layer:
                    errors.append(
                        f"任务 '{node.task_id}' (layer={node.layer}) "
                        f"依赖 '{dep_id}' (layer={dep_layer}), "
                        f"但依赖必须在更低的层级"
                    )

        return len(errors) == 0, errors

    def topological_sort(self) -> List[List[str]]:
        """
        Kahn算法拓扑排序
        返回: [[layer0_task_ids], [layer1_task_ids], ...]
        """
        in_degree: Dict[str, int] = {tid: 0 for tid in self.nodes}
        adj: Dict[str, List[str]] = {tid: [] for tid in self.nodes}

        for node in self.nodes.values():
            for dep_id in node.dependencies:
                adj[dep_id].append(node.task_id)
                in_degree[node.task_id] += 1

        # 按layer分组排序
        # 首先按拓扑顺序排列所有任务
        queue = deque([tid for tid, deg in in_degree.items() if deg == 0])

        # 按layer排序初始队列
        queue = deque(sorted(queue, key=lambda tid: self.nodes[tid].layer))

        layers: List[List[str]] = []
        processed = 0

        while queue:
            # 收集当前所有ready的任务，按layer分组
            current_layer: Dict[int, List[str]] = {}
            for _ in range(len(queue)):
                tid = queue.popleft()
                layer = self.nodes[tid].layer
                if layer not in current_layer:
                    current_layer[layer] = []
                current_layer[layer].append(tid)
                processed += 1

                for neighbor in adj[tid]:
                    in_degree[neighbor] -= 1
                    if in_degree[neighbor] == 0:
                        queue.append(neighbor)

            # 按layer排序，低层级优先
            for layer in sorted(current_layer.keys()):
                layers.append(current_layer[layer])

        if processed != len(self.nodes):
            raise RuntimeError(f"拓扑排序失败: 可能存在未解决的依赖 (processed={processed}, total={len(self.nodes)})")

        return layers

    def execute(self, context: Optional[Dict[str, Any]] = None) -> PipelineResult:
        """
        执行DAG流水线

        Args:
            context: 初始上下文数据

        Returns:
            PipelineResult: 执行结果
        """
        # 验证DAG
        valid, errors = self.validate()
        if not valid:
            return PipelineResult(
                pipeline_id=str(uuid.uuid4())[:8],
                success=False,
                total_tasks=len(self.nodes),
                completed_tasks=0,
                failed_tasks=0,
                cancelled_tasks=0,
                total_duration=0.0,
                task_results={},
                errors=errors,
            )

        # 重置状态
        self._cancel_flag.clear()
        for node in self.nodes.values():
            node.status = TaskStatus.PENDING
            node.result = None
            node.error = None
            node.start_time = None
            node.end_time = None
            node.retry_count = 0

        pipeline_id = str(uuid.uuid4())[:8]
        shared_context = context or {}
        total_start = time.time()

        # 拓扑排序获取执行计划
        layers = self.topological_sort()

        self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
        task_results: Dict[str, Dict[str, Any]] = {}

        try:
            for layer_idx, layer_task_ids in enumerate(layers):
                if self._cancel_flag.is_set():
                    # 取消所有pending任务
                    self._cancel_all_pending()
                    break

                # 检查哪些任务已就绪（依赖都已满足）
                ready_tasks = self._get_ready_tasks(layer_task_ids)

                if not ready_tasks:
                    continue

                # 并行执行当前层所有就绪任务
                futures: Dict[Future, str] = {}
                for task_id in ready_tasks:
                    node = self.nodes[task_id]
                    node.mark_running()
                    future = self._executor.submit(
                        self._execute_single_task, node, shared_context
                    )
                    futures[future] = task_id

                # 等待所有任务完成
                for future, task_id in futures.items():
                    if self._cancel_flag.is_set():
                        future.cancel()
                        self.nodes[task_id].mark_cancelled()
                        continue

                    try:
                        result = future.result(timeout=self.nodes[task_id].timeout)
                        self.nodes[task_id].mark_completed(result)
                        task_results[task_id] = result
                        # 将结果合并到共享上下文
                        shared_context[task_id] = result

                    except FutureTimeoutError:
                        self._handle_task_failure(
                            self.nodes[task_id], shared_context,
                            f"任务超时 ({self.nodes[task_id].timeout}s)"
                        )

                    except Exception as e:
                        self._handle_task_failure(
                            self.nodes[task_id], shared_context,
                            str(e)
                        )

                # 检查是否有致命失败（依赖失败导致后续无法执行）
                for task_id in layer_task_ids:
                    node = self.nodes[task_id]
                    if node.status == TaskStatus.FAILED:
                        self._cancel_dependents(task_id)

        finally:
            if self._executor:
                self._executor.shutdown(wait=True)
                self._executor = None

        total_end = time.time()

        # 汇总结果
        completed = sum(1 for n in self.nodes.values() if n.status == TaskStatus.COMPLETED)
        failed = sum(1 for n in self.nodes.values() if n.status == TaskStatus.FAILED)
        cancelled = sum(1 for n in self.nodes.values() if n.status == TaskStatus.CANCELLED)

        all_errors = [n.error for n in self.nodes.values() if n.error]

        return PipelineResult(
            pipeline_id=pipeline_id,
            success=(failed == 0 and cancelled == 0),
            total_tasks=len(self.nodes),
            completed_tasks=completed,
            failed_tasks=failed,
            cancelled_tasks=cancelled,
            total_duration=total_end - total_start,
            task_results=task_results,
            errors=all_errors,
        )

    def _get_ready_tasks(self, task_ids: List[str]) -> List[str]:
        """获取就绪的任务（所有依赖已完成）"""
        ready = []
        for task_id in task_ids:
            node = self.nodes[task_id]
            if node.status != TaskStatus.PENDING:
                continue
            deps_ready = all(
                self.nodes[dep_id].status == TaskStatus.COMPLETED
                for dep_id in node.dependencies
            )
            if deps_ready:
                ready.append(task_id)
        return ready

    def _execute_single_task(self, node: TaskNode, context: Dict[str, Any]) -> Dict[str, Any]:
        """执行单个任务（支持重试）"""
        last_error = None
        for attempt in range(node.max_retries + 1):
            try:
                if self._cancel_flag.is_set():
                    raise InterruptedError("流水线已取消")

                result = node.handler(context)
                return result

            except Exception as e:
                last_error = e
                node.retry_count = attempt + 1
                if attempt < node.max_retries:
                    retry_policy = RetryPolicy(
                        max_retries=node.max_retries,
                        delay=2 ** attempt,  # 指数退避
                        backoff=2.0,
                    )
                    if self.error_handler.should_retry(e, retry_policy, attempt):
                        time.sleep(retry_policy.delay)
                        continue
                break

        raise last_error or RuntimeError(f"任务 {node.task_id} 执行失败")

    def _handle_task_failure(self, node: TaskNode, context: Dict, error_msg: str):
        """处理任务失败"""
        node.mark_failed(error_msg)
        self._cancel_dependents(node.task_id)

    def _cancel_dependents(self, failed_task_id: str):
        """取消依赖失败任务的所有后续任务"""
        to_cancel = set()
        queue = deque([failed_task_id])
        while queue:
            tid = queue.popleft()
            for node in self.nodes.values():
                if tid in node.dependencies and node.status == TaskStatus.PENDING:
                    to_cancel.add(node.task_id)
                    queue.append(node.task_id)

        for tid in to_cancel:
            self.nodes[tid].mark_cancelled()

    def _cancel_all_pending(self):
        """取消所有pending任务"""
        for node in self.nodes.values():
            if node.status in (TaskStatus.PENDING, TaskStatus.READY):
                node.mark_cancelled()

    def get_execution_summary(self) -> str:
        """获取执行摘要"""
        lines = []
        lines.append("=" * 70)
        lines.append("DAG 执行摘要")
        lines.append("=" * 70)
        for layer in sorted(self.layers.keys()):
            lines.append(f"\n[Layer {layer}]")
            for task_id in self.layers[layer]:
                node = self.nodes[task_id]
                status_icon = {
                    TaskStatus.COMPLETED: "✅",
                    TaskStatus.FAILED: "❌",
                    TaskStatus.CANCELLED: "🚫",
                    TaskStatus.PENDING: "⏳",
                    TaskStatus.RUNNING: "🔄",
                }.get(node.status, "❓")
                duration = f" ({node.duration:.2f}s)" if node.duration else ""
                lines.append(f"  {status_icon} {node.name} [{task_id}]{duration}")
                if node.error:
                    lines.append(f"     错误: {node.error[:100]}")
        return "\n".join(lines)

    def to_mermaid(self) -> str:
        """生成Mermaid流程图"""
        lines = ["```mermaid", "graph TD"]
        for node in self.nodes.values():
            safe_name = node.name.replace(" ", "_")
            lines.append(f"    {node.task_id}[{safe_name}]")
            for dep_id in node.dependencies:
                lines.append(f"    {dep_id} --> {node.task_id}")
        lines.append("```")
        return "\n".join(lines)
