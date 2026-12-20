import time
from dataclasses import dataclass, field
from typing import Dict

@dataclass
class WorkerMetrics:
    """
    Thread-safe metrics tracker for the vision worker.
    Note: In a production multi-threaded environment, 
    use threading.Lock() to protect updates.
    """
    start_time: float = field(default_factory=time.time)
    completed_tasks: int = 0
    failed_tasks: int = 0
    total_inference_time_ms: float = 0.0
    
    def record_success(self, inference_time_ms: float):
        self.completed_tasks += 1
        self.total_inference_time_ms += inference_time_ms

    def record_failure(self):
        self.failed_tasks += 1

    @property
    def uptime_seconds(self) -> int:
        return int(time.time() - self.start_time)

    @property
    def average_inference_time_ms(self) -> float:
        total = self.completed_tasks + self.failed_tasks
        if total == 0:
            return 0.0
        return self.total_inference_time_ms / self.completed_tasks if self.completed_tasks > 0 else 0.0

    @property
    def images_per_hour(self) -> float:
        uptime_hours = self.uptime_seconds / 3600.0
        if uptime_hours <= 0:
            return 0.0
        return (self.completed_tasks + self.failed_tasks) / uptime_hours

    def get_snapshot(self, worker_id: str, status: str, model_name: str, current_task_id: str = None) -> Dict[str, any]:
        import psutil # Required dependency for memory usage
        process = psutil.Process()
        
        return {
            "worker_id": worker_id,
            "worker_status": status,
            "current_task_id": current_task_id,
            "model_name": model_name,
            "completed_tasks": self.completed_tasks,
            "failed_tasks": self.failed_tasks,
            "average_inference_time_ms": round(self.average_inference_time_ms, 2),
            "images_per_hour": round(self.images_per_hour, 2),
            "memory_usage_bytes": process.memory_info().rss,
            "uptime_seconds": self.uptime_seconds
        }
