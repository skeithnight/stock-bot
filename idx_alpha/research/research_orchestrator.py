import datetime
from typing import Dict, Any

from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.config import ResearchConfig
from idx_alpha.research.models import ResearchManifest, ResearchResult
from idx_alpha.research.exceptions import ResearchReplayError, ResearchStateError

class ResearchOrchestrator:
    def __init__(self, store: ResearchStore):
        self.store = store

    def convert_abandoned(self) -> None:
        """Converts any RUNNING experiments into FAILED (AbandonedExperiment)."""
        for exp_id in self.store.list_experiments():
            result = self.store.load_experiment(exp_id)
            if result and result.manifest.status == "RUNNING":
                manifest = ResearchManifest(
                    experiment_id=result.manifest.experiment_id,
                    experiment_hash=result.manifest.experiment_hash,
                    status="FAILED",
                    start_date=result.manifest.start_date,
                    end_date=result.manifest.end_date,
                    execution_timestamp=result.manifest.execution_timestamp,
                    completion_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    error_type="AbandonedExperiment",
                    error_message="Experiment orphaned in RUNNING state"
                )
                self.store.save_experiment(ResearchResult(manifest))

    def run_experiment(
        self,
        experiment_id: str,
        config: ResearchConfig,
        start_date: str,
        end_date: str,
        execution_orch: Any, execution_store: Any, execution_kwargs: Dict[str, Any],
        analytics_orch: Any, analytics_store: Any, analytics_kwargs: Dict[str, Any],
        benchmark_orch: Any, benchmark_store: Any, benchmark_kwargs: Dict[str, Any],
        risk_orch: Any, risk_store: Any, risk_kwargs: Dict[str, Any]
    ) -> None:
        
        # 1. Validate hash & state
        existing = self.store.load_experiment(experiment_id)
        if existing:
            if existing.manifest.status == "RUNNING":
                raise ResearchStateError("Experiment already running")
            if existing.manifest.experiment_hash != config.generate_hash():
                raise ResearchReplayError("Configuration drift detected")

        # 2. PENDING -> RUNNING
        exec_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        manifest = ResearchManifest(
            experiment_id=experiment_id,
            experiment_hash=config.generate_hash(),
            status="RUNNING",
            start_date=start_date,
            end_date=end_date,
            execution_timestamp=exec_ts
        )
        self.store.save_experiment(ResearchResult(manifest))

        # 3. Rebuilds
        try:
            # Execution
            # Execution domain uses datetime.date
            start_d = datetime.date.fromisoformat(start_date)
            end_d = datetime.date.fromisoformat(end_date)
            
            exec_res = execution_orch.rebuild(start_date=start_d, end_date=end_d, **execution_kwargs)
            if exec_res is False:
                # PortfolioOrchestrator returns False on domain failure. We don't have the exact exception
                # bubble up, but we can propagate a generic failure to let validation catch it,
                # or just raise to be caught by the Exception block.
                raise RuntimeError("ExecutionOrchestrator failed internally")

            # Analytics
            analytics_orch.rebuild(start_date=start_date, end_date=end_date, **analytics_kwargs)
            
            # Benchmark
            benchmark_orch.rebuild(start_date=start_date, end_date=end_date, **benchmark_kwargs)
            
            # Risk
            risk_orch.rebuild(start_date=start_date, end_date=end_date, **risk_kwargs)

        except Exception as e:
            # Propagate original domain failures without wrapping
            error_type = type(e).__name__
            error_msg = str(e)
            
            failed_manifest = ResearchManifest(
                experiment_id=experiment_id,
                experiment_hash=config.generate_hash(),
                status="FAILED",
                start_date=start_date,
                end_date=end_date,
                execution_timestamp=exec_ts,
                completion_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                error_type=error_type,
                error_message=error_msg
            )
            self.store.save_experiment(ResearchResult(failed_manifest))
            return

        # 4. Terminal Completion Validation
        def check_success(res, is_execution=False) -> bool:
            if res is None:
                return False
            if is_execution:
                return res[1].get("status") == "SUCCESS"
            return res.manifest.status == "SUCCESS"

        exec_res_final = execution_store.load_execution(end_d)
        analytics_res_final = analytics_store.load_analytics(end_date)
        benchmark_res_final = benchmark_store.load_benchmark(end_date)
        risk_res_final = risk_store.load_risk(end_date)

        success = True
        failing_domain = ""

        if not check_success(exec_res_final, True):
            success = False
            failing_domain = "Execution"
        elif not check_success(analytics_res_final):
            success = False
            failing_domain = "Analytics"
        elif not check_success(benchmark_res_final):
            success = False
            failing_domain = "Benchmark"
        elif not check_success(risk_res_final):
            success = False
            failing_domain = "Risk"

        if not success:
            failed_manifest = ResearchManifest(
                experiment_id=experiment_id,
                experiment_hash=config.generate_hash(),
                status="FAILED",
                start_date=start_date,
                end_date=end_date,
                execution_timestamp=exec_ts,
                completion_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                error_type="IncompleteRebuild",
                error_message=f"{failing_domain} silently aborted before reaching end_date."
            )
            self.store.save_experiment(ResearchResult(failed_manifest))
            return

        # 5. RUNNING -> SUCCESS
        success_manifest = ResearchManifest(
            experiment_id=experiment_id,
            experiment_hash=config.generate_hash(),
            status="SUCCESS",
            start_date=start_date,
            end_date=end_date,
            execution_timestamp=exec_ts,
            completion_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
        )
        self.store.save_experiment(ResearchResult(success_manifest))
