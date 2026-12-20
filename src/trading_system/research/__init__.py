"""Local research studies: download real data, train walk-forward, export results.

Designed to run on the user's own machine (``omega study``) and produce a
shareable archive of DERIVED results (no raw prices) that can be sent back for
analysis (``omega ingest-study``).
"""

from trading_system.research.study import StudyConfig, ingest_study, load_study_config, run_study

__all__ = ["StudyConfig", "ingest_study", "load_study_config", "run_study"]
