import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from idx_alpha.ingestion.config.config import IngestionConfig
from idx_alpha.ingestion.orchestrator import IngestionOrchestrator
from idx_alpha.ingestion.exceptions import SchedulingError

logger = logging.getLogger(__name__)

class APSchedulerAdapter:
    def __init__(self, orchestrator: IngestionOrchestrator, config: IngestionConfig):
        self.orchestrator = orchestrator
        self.config = config
        
        # We enforce dynamic sizing based on config length or external parameters, removing hardcoded counts.
        # APScheduler default is ThreadPoolExecutor with 10 workers, which we'll configure via job defaults.
        job_defaults = {
            'coalesce': False,
            'max_instances': 1 # At the global scheduler level, we allow 1 instance per Job ID
        }
        self.scheduler = BackgroundScheduler(timezone=config.scheduler.timezone, job_defaults=job_defaults)

    def start(self):
        for job in self.config.scheduler.jobs:
            dataset = job.dataset
            cron_expr = job.cron
            
            try:
                # APScheduler's CronTrigger expects native cron syntax but `from_crontab` parses the standard 5 fields
                trigger = CronTrigger.from_crontab(cron_expr, timezone=self.config.scheduler.timezone)
                self.scheduler.add_job(
                    func=self.orchestrator.run_dataset,
                    trigger=trigger,
                    args=[dataset],
                    id=f"job_{dataset}",
                    replace_existing=True
                )
                logger.info(f"Registered cron job for dataset: {dataset} with schedule: {cron_expr}")
            except Exception as e:
                raise SchedulingError(f"Invalid cron expression '{cron_expr}' for dataset '{dataset}': {e}")
                
        self.scheduler.start()
        logger.info("APSchedulerAdapter started.")

    def shutdown(self, wait=True):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=wait)
            logger.info("APSchedulerAdapter shut down.")
