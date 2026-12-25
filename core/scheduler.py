import asyncio
from typing import Any, Awaitable, Callable, Dict, List, Optional
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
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


class JobScheduler:
    """
    A persistent task scheduler using APScheduler and SQLAlchemy for job storage.
    """

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.scheduler = AsyncIOScheduler()

        # Use the existing SQLite database for job persistence
        jobstores = {
            'default': SQLAlchemyJobStore(url=f"sqlite:///{str(db_manager.db_path)}")
        }
        self.scheduler.configure(jobstores=jobstores)

    async def start(self):
        """Starts the scheduler."""
        if not self.scheduler.running:
            logger.info("Starting task scheduler...")
            self.scheduler.start()
        else:
            logger.warning("Scheduler is already running.")

    async def stop(self):
        """Stops the scheduler."""
        if self.scheduler.running:
            logger.info("Stopping task scheduler...")
            self.scheduler.shutdown()
        else:
            logger.warning("Scheduler is not running.")

    async def add_job(
        self,
        func: Callable[..., Awaitable[Any]],
        trigger: str,
        seconds: Optional[int] = None,
        hours: Optional[int] = None,
        minutes: Optional[int] = None,
        days: Optional[int] = None,
        week: Optional[int] = None,
        month: Optional[int] = None,
        day_of_week: Optional[str] = None,
        job_id: Optional[str] = None,
        args: Optional[tuple] = None,
        kwargs: Optional[Dict[str, Any]] = None
    ):
        """Adds a new scheduled job."""
        try:
            if trigger == "interval":
                options = dict(seconds=seconds, hours=hours, minutes=minutes, days=days, weeks=week)
            elif trigger == "cron":
                options = dict(second=seconds, hour=hours, minute=minutes, day=days,
                               week=week, month=month, day_of_week=day_of_week)
            elif trigger == "date":
                options = {}
            else:
                raise ValueError(f"Unsupported trigger: {trigger}")
            self.scheduler.add_job(
                func, trigger, id=job_id, args=args, kwargs=kwargs,
                **{key: value for key, value in options.items() if value is not None}
            )
            logger.info(f"Added job: {job_id or 'unnamed'} with trigger: {trigger}")
        except Exception as e:
            logger.error(f"Failed to add job: {e}")
            raise

    async def remove_job(self, job_id: str):
        """Removes a scheduled job."""
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"Removed job: {job_id}")
        except Exception as e:
            logger.error(f"Failed to remove job {job_id}: {e}")

    def get_jobs(self) -> List[Dict[str, Any]]:
        """Returns a list of all currently scheduled jobs."""
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger),
            })
        return jobs
