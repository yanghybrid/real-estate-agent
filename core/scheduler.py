import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Callable, Awaitable
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from core.database.manager import DatabaseManager
from core.logger import logger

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
            if trigger == 'interval':
                self.scheduler.add_job(
                    func, 
                    'interval', 
                    seconds=seconds, 
                    hours=hours, 
                    minutes=minutes, 
                    days=days, 
                    week=week, 
                    month=month, 
                    day_of_week=day_of_week,
                    id=job_id, 
                    args=args, 
                    kwargs=kwargs
                )
            elif trigger == 'cron':
                self.scheduler.add_job(
                    func, 
                    'cron', 
                    hour=hours, 
                    minute=minutes, 
                    day=days, 
                    month=month, 
                    day_of_week=day_of_week,
                    id=job_id, 
                    args=args, 
                    kwargs=kwargs
                )
            elif trigger == 'date':
                # For one-off jobs
                pass # Implementation for date trigger if needed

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
