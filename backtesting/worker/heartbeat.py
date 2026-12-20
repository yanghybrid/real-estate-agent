import asyncio
import logging
from typing import Dict, Any, Optional
from worker.metrics import WorkerMetrics
from worker.producer import KafkaProducerWrapper

logger = logging.getLogger(__name__)

class HeartbeatManager:
    """
    Manages the background task of publishing worker health metrics.
    """
    def __init__(
        self, 
        producer: KafkaProducerWrapper, 
        metrics: WorkerMetrics,
        heartbeat_topic: str,
        interval_seconds: int = 30
    ):
        self.producer = producer
        self.metrics = metrics
        self.heartbeat_topic = heartbeat_topic
        self.interval_seconds = interval_seconds
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self, worker_id: str, model_name: str):
        """Starts the heartbeat loop."""
        if self._running:
            return
        
        self._running = True
        logger.info("Starting heartbeat manager", interval=self.interval_seconds)
        self._task = asyncio.create_task(self._run_loop(worker_id, model_name))

    async def stop(self):
        """Stops the heartbeat loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Heartbeat manager stopped")

    async def _run_loop(self, worker_id: str, model_name: str):
        """The actual loop that publishes metrics."""
        while self._running:
            try:
                # Get current status from metrics (this would be updated by the main loop)
                # For now, we assume 'idle' unless told otherwise. 
                # In a full implementation, the main loop would update a shared state.
                snapshot = self.metrics.get_snapshot(
                    worker_id=worker_id,
                    status="running", # Simplified for this stage
                    model_name=model_name,
                    current_task_id=None 
                )
                
                self.producer.publish_heartbeat(self.heartbeat_topic, snapshot)
                # Ensure the producer sends it immediately
                self.producer.poll(0)
                
                await asyncio.sleep(self.interval_seconds)
            except Exception as e:
                logger.error("Error in heartbeat loop", error=str(e))
                await asyncio.sleep(5) # Wait a bit before retrying on error
