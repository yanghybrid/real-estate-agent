import asyncio
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from core.logger import logger
from core.database.manager import DatabaseManager

class AgentScheduler:
    """
    Manages persistent background tasks for the Real Estate AI Agent.
    """

    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.scheduler = AsyncIOScheduler()
        self._is_running = False

    async def start(self):
        """Starts the scheduler."""
        if self._is_running:
            return
        
        logger.info("Starting Agent Scheduler...")
        self.scheduler.start()
        self._is_running = True
        logger.info("Scheduler is running.")

    async def stop(self):
        """Stops the scheduler."""
        if not self._is_running:
            return
        
        logger.info("Stopping Agent Scheduler...")
        self.scheduler.shutdown()
        self._is_running = False
        logger.info("Scheduler stopped.")

    def add_job(self, job_id: str, func, trigger: str, **kwargs):
        """Adds a new scheduled task."""
        self.scheduler.add_job(
            func, 
            trigger, 
            id=job_id, 
            replace_existing=True, 
            **kwargs
        )
        logger.info(f"Job '{job_id}' added with trigger '{trigger}'")

    def pause_job(self, job_id: str):
        if self.scheduler.get_job(job_id):
            self.scheduler.pause_job(job_id)
            logger.info(f"Job '{job_id}' paused.")

    def resume_job(self, job_id: str):
        if self.scheduler.get_job(job_id):
            self.scheduler.resume_job(job_id)
            logger.info(f"Job '{job_id}' resumed.")

    def remove_job(self, job_id: str):
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
            logger.info(f"Job '{job_id}' removed.")

    async def run_until_interrupted(self):
        """Main loop to keep the service alive."""
        try:
            while self._is_running:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            await self.stop()
