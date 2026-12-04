"""Engine configuration defaults.

PROVISIONAL: every numeric limit below is a configuration default pending Feasibility_Gate_B
(Requirement 19.9). None of them is a measured or validated value. Task 17.3 replaces them with
human-approved measured values."""

ENGINE_VERSION = "0.1.0"
SCHEMA_VERSION = "1.0.0"

EXECUTION_TIMEOUT_S = 30        # provisional
RUN_DEADLINE_S = 600            # provisional upper bound
BASELINE_SAMPLE_COUNT = 2       # fixed by Requirement 7 (glossary)
OUTPUT_CAP_BYTES = 64 * 1024    # provisional, per stream
RECORD_CAP_BYTES = 2 * 1024 * 1024   # provisional
DIAGNOSTIC_CAP_BYTES = 4 * 1024      # provisional
REPORT_CAP_BYTES = 5 * 1024 * 1024   # provisional
SIGTERM_GRACE_S = 2.0
REAP_WAIT_S = 5.0
CLEANUP_RETRY_DELAY_S = 0.5
