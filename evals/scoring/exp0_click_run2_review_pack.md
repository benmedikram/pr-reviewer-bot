## PR 94376: feat(upsampling) - Support upsampled error count with performance optimizations

### Reference issues
- **94376-R1** [Low / bug] In _set_sample_rate_from_error_sampling(), the check `if client_sample_rate:` treats 0.0 as falsy, so a sample_rate of 0.0 is silently skipped and never set on normalized_data.
- **94376-R2** [Low / data] Using Python’s built-in hash() to build cache keys is non-deterministic across processes (hash randomization), so keys won’t match across workers and invalidate_upsampling_cache may fail to delete them. Use a deterministic serialization of project_ids for the cache key.
- **94376-R3** [Medium / bug] The upsampling eligibility check passes the outer dataset instead of the actual dataset used by scoped_dataset. In paths where the query ultimately runs against discover (e.g., dashboard split) while the original dataset is metrics, upsampling may be skipped even when all projects are allowlisted.

### Bot findings
- **#1** `src/sentry/api/endpoints/organization_events_stats.py:124` [changelog] User-visible error message changed without corresponding entry in CHANGES.md.
- **#2** `src/sentry/api/helpers/error_upsampling.py:12` [changelog] Missing CHANGES.md entry for new public helper functions related to error upsampling.
- **#3** `src/sentry/search/events/datasets/discover.py:1041` [changelog] Missing CHANGES.md entry and documentation update for new aggregation function 'upsampled_count'.
- **#4** `src/sentry/testutils/factories.py:351` [other] Broad except catches all exceptions and silently ignores them, potentially hiding errors.
- **#5** `src/sentry/testutils/factories.py:356` [other] Broad except catches all exceptions and silently ignores them, potentially hiding errors.
- **#6** `src/sentry/testutils/factories.py:353` [other] Nit: Condition 'if client_sample_rate:' skips zero values, ignoring a valid sample_rate of 0.
- **#7** `tests/snuba/api/endpoints/test_organization_events_stats.py:3559` [other] self.user is used before being assigned in setUp, which can cause an AttributeError or incorrect authentication for the test suite.

## PR 67876: GitHub OAuth Security Enhancement

### Reference issues
- **67876-R1** [Medium / bug] Null reference if github_authenticated_user state is missing
- **67876-R2** [Medium / security] OAuth state uses pipeline.signature (static) instead of a per-request random value
- **67876-R3** [High / bug] The code attempts to access integration.metadata[sender][login] without checking for the existence of the sender key. This causes a KeyError for integrations where the sender metadata was not set during creation

### Bot findings
- **#8** `src/sentry/integrations/github/integration.py:344` [changelog] User-visible behavior change (added OAuthLoginView to pipeline views) without a corresponding entry in CHANGES.md.
- **#9** `src/sentry/integrations/github/integration.py:428` [other] Broad `except Exception:` catches all errors and silently discards them, potentially hiding failures.
- **#10** `src/sentry/integrations/github/integration.py:389` [changelog] Adds new public OAuthLoginView class introducing user-visible behavior but no entry added to CHANGES.md.
- **#11** `tests/sentry/integrations/github/test_integration.py:116` [secret] Hard-coded secret token in test code.

## PR 93824: Span Buffer Multiprocess Enhancement with Health Monitoring

### Reference issues
- **93824-R1** [Medium / bug] In the SpanFlusher flush loop, metric tags inconsistently use 'shard' (e.g., in spans.buffer.flusher.produce and spans.buffer.segment_size_bytes) and 'shards' (in spans.buffer.flusher.wait_produce) for the same shard identifier value. This prevents correct metric aggregation across flush stages — dashboards and alerts filtering by tag 'shard' will miss data tagged as 'shards' and vice versa.
- **93824-R2** [Low / test_gap] The test_basic function in test_consumer.py uses a monkeypatched time.sleep that returns immediately, but then calls time.sleep(0.1) expecting it to actually wait.
- **93824-R3** [High / bug] Because flusher processes are created via multiprocessing.get_context('spawn').Process, they are instances of multiprocessing.context.SpawnProcess, which on POSIX is not a subclass of multiprocessing.Process, so this isinstance check will always be false and hung processes won't be killed here.
- **93824-R4** [Medium / test_gap] Sleep in test_consumer.py won’t actually wait because time.sleep was monkeypatched above; consider restoring sleep or using a different sync to ensure the flusher has time to process.
- **93824-R5** [Medium / concurrency] Breaking out of the loop when the deadline has elapsed can skip terminating remaining flusher processes, potentially leaving them running after shutdown; consider ensuring termination is attempted even if the deadline is exceeded.

### Bot findings
- **#12** `src/sentry/spans/consumers/process/factory.py:74` [other] Potential unhandled None value for max_processes when flusher_processes is omitted; SpanFlusher may expect an int and could raise an error.
- **#13** `src/sentry/spans/consumers/process/flusher.py:65` [other] Potential division by zero when max_processes or assigned_shards is zero; process_index = i % self.num_processes will raise ZeroDivisionError.
- **#14** `src/sentry/spans/consumers/process/flusher.py:247` [other] Potential type error: self.process_restarts was previously an integer counter but is now accessed as a dict with a process_index key, which may raise TypeError or KeyError if not initialized as a dict.
- **#15** `src/sentry/spans/consumers/process/flusher.py:251` [other] Potential type error: incrementing self.process_restarts[process_index] assumes self.process_restarts is a dict, but earlier code treated it as an int counter; this mismatch could cause runtime errors.
- **#16** `src/sentry/spans/consumers/process/flusher.py:267` [other] Potential AttributeError: the renamed call to self._ensure_processes_alive() may not correspond to an existing method (original was self._ensure_process_alive()). This looks like a typo that would raise at runtime.

## PR 77754: feat(ecosystem): Implement cross-system issue synchronization

### Reference issues
- **77754-R1** [Medium / concurrency] The AssignmentSource dataclass uses queued: datetime = timezone.now() as a default field value, which evaluates timezone.now() once at class definition time and shares that single datetime instance across all objects.
- **77754-R2** [Low / style] The method name has a typo: test_from_dict_inalid_data should be test_from_dict_invalid_data.
- **77754-R3** [Low / style] Method name says 'empty_array' but tests empty dict - consider renaming to 'test_from_dict_empty_dict' for clarity.
- **77754-R4** [Medium / bug] to_dict() returns a datetime for queued; if this dict is passed in task kwargs (e.g., via apply_async), JSON serialization may fail depending on the serializer, which can cause enqueue errors.

### Bot findings

## PR 80528: ref(crons): Reorganize incident creation / issue occurrence logic

### Reference issues
- **80528-R1** [High / bug] The function modifies the config variable to include display values but then returns the original monitor.config instead of the modified version.
- **80528-R2** [Low / perf] The code fetches MonitorCheckIn objects by ID when the required data already exists in previous_checkins. This creates an unnecessary database query.

### Bot findings
- **#17** `src/sentry/monitors/logic/incident_occurrence.py:148` [other] Potential unhandled edge case: get_text_list is called with an empty list when failed_checkins contains no recognized statuses, which may produce an empty string or error.
- **#18** `src/sentry/monitors/logic/incidents.py:59` [other] Potential IndexError if failure_issue_threshold is zero or no previous checkins are found; validate threshold > 0 before accessing previous_checkins[0].
- **#19** `src/sentry/monitors/logic/mark_failed.py:4` [other] Removed import of `timezone`; subsequent code may reference `timezone` and raise a NameError at runtime.
- **#20** `src/sentry/monitors/types.py:105` [other] Missing import for `TypedDict` and `datetime` used in `SimpleCheckIn` definition, which will raise NameError at import time.
- **#21** `src/sentry/monitors/logic/mark_failed.py:79` [other] `try_incident_threshold` is called but not imported or defined in this module, which may cause a NameError at runtime.

## PR 95633: feat(uptime): Add ability to use queues to manage parallelism

### Reference issues
- **95633-R1** [Low / style] The magic number 50 for max_wait is used repeatedly throughout the tests. Consider extracting this as a named constant to improve maintainability.
- **95633-R2** [Low / doc_defect] The test test_thread_queue_parallel_error_handling has a docstring that doesn't match the test implementation.

### Bot findings
- **#22** `src/sentry/consumers/__init__.py:121` [changelog] User-visible behavior change: added new mode 'thread-queue-parallel' to click.Choice without a corresponding entry in CHANGES.md.
- **#23** `src/sentry/consumers/__init__.py:141` [changelog] Help text for '--max-workers' option changed without updating documentation or CHANGES.md, introducing a user-visible behavior change.
- **#24** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:132` [other] Exception class 'queue.ShutDown' does not exist in the standard library; this will raise an AttributeError at runtime.
- **#25** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:142` [other] Exception class 'queue.ShutDown' does not exist in the standard library; this will raise an AttributeError at runtime.
- **#26** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:144` [other] Catching broad 'Exception' may hide errors; consider catching specific exception types instead.
- **#27** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:238` [other] Calling shutdown on queue.Queue which does not exist in the Python 3.10 standard library; this may raise AttributeError at runtime.
- **#28** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:239` [other] Broad except Exception hides errors; consider catching specific exceptions or re‑raising after logging.
- **#29** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:290` [other] Broad except Exception hides errors; consider catching specific exceptions or re‑raising after logging.
- **#30** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:317` [other] Generic `except Exception:` hides specific errors; consider catching specific exception types instead.
- **#31** `src/sentry/remote_subscriptions/consumers/result_consumer.py:254` [other] Missing import for 'partial' from functools; this will raise a NameError at runtime.
- **#32** `src/sentry/remote_subscriptions/consumers/result_consumer.py:96` [type-hint] Nit: Attribute 'thread_queue_parallel' lacks a type hint; add ': bool' for static type checking.
- **#33** `src/sentry/remote_subscriptions/consumers/result_consumer.py:108` [changelog] User-visible mode 'thread-queue-parallel' added without a corresponding entry in CHANGES.md.
- **#34** `src/sentry/remote_subscriptions/consumers/result_consumer.py:108` [docs] User-visible behavior change not reflected in documentation; update docs accordingly.
- **#35** `src/sentry/remote_subscriptions/consumers/result_consumer.py:108` [signature-compat] Does the addition of the 'thread-queue-parallel' mode maintain backward compatibility and is the old behavior deprecated as per project policy?
- **#36** `tests/sentry/remote_subscriptions/consumers/test_queue_consumer.py:302` [other] Test 'test_preserves_order_within_group' has no assertions or implementation, so it cannot fail.
- **#37** `tests/sentry/uptime/consumers/test_results_consumer.py:1748` [other] Shared mutable list `processed_guids` is appended from multiple threads without synchronization, risking race conditions and flaky test results.
- **#38** `tests/sentry/uptime/consumers/test_results_consumer.py:1960` [other] Test may not fail: no assertions verifying behavior.
- **#39** `tests/sentry/uptime/consumers/test_results_consumer.py:2005` [other] Nit: test_thread_queue_parallel_graceful_shutdown only asserts that queue_pool is None after shutdown, which may always be true and does not verify that processing completed correctly.
- **#40** `tests/sentry/uptime/consumers/test_results_consumer.py:2145` [other] Bare 'except Exception:' hides errors; consider catching specific exceptions or re‑raising them.

## PR 80168: feat(workflow_engine): Add in hook for producing occurrences from the stateful detector

### Reference issues
- **80168-R1** [High / api] MetricAlertDetectorHandler inherits from StatefulDetectorHandler but only contains pass, failing to implement its required abstract methods: counter_names (property), get_dedupe_value(), get_group_key_values(), and build_occurrence_and_event_data(). This will cause a TypeError at runtime when the class is instantiated.
- **80168-R2** [Low / doc_defect] Docstring says this returns a list of DetectorEvaluationResult, but the method now returns a dict keyed by DetectorGroupKey. Consider updating the docstring to match the new return type.
- **80168-R3** [Medium / test_gap] Wrong value `6` passed for `group_2` occurrence — the data packet specifies `"group_2": 10`. Should be `10` to accurately reflect the test scenario, which will ensure the test produces the correct occurrence data.

### Bot findings
- **#41** `src/sentry/workflow_engine/processors/detector.py:49` [signature-compat] The public signature of `process_detectors` now returns a dict instead of a list. Ask whether backwards compatibility is handled and if the old behavior is deprecated.
- **#42** `src/sentry/workflow_engine/processors/detector.py:166` [other] Missing imports for `IssueOccurrence` and `Any` used in the return type of `build_occurrence_and_event_data`; this will raise a NameError at runtime.
- **#43** `tests/sentry/workflow_engine/processors/test_detector.py:47` [other] Test leaves a mock patch active without cleanup, causing shared mutable state across tests (patcher __enter__ called but never __exit__).
- **#44** `tests/sentry/workflow_engine/processors/test_detector.py:191` [other] The test passes a hard‑coded value of 6 for group_2 while the data packet defines group_vals for "group_2" as 10; this likely a bug causing the test to validate incorrect behavior.
- **#45** `tests/sentry/workflow_engine/processors/test_detector.py:208` [other] `call` is used in the mock assertion but not imported; this will raise a NameError when the test runs.

