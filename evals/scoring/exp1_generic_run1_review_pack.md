## PR 94376: feat(upsampling) - Support upsampled error count with performance optimizations

### Reference issues
- **94376-R1** [Low / bug] In _set_sample_rate_from_error_sampling(), the check `if client_sample_rate:` treats 0.0 as falsy, so a sample_rate of 0.0 is silently skipped and never set on normalized_data.
- **94376-R2** [Low / data] Using Python’s built-in hash() to build cache keys is non-deterministic across processes (hash randomization), so keys won’t match across workers and invalidate_upsampling_cache may fail to delete them. Use a deterministic serialization of project_ids for the cache key.
- **94376-R3** [Medium / bug] The upsampling eligibility check passes the outer dataset instead of the actual dataset used by scoped_dataset. In paths where the query ultimately runs against discover (e.g., dashboard split) while the original dataset is metrics, upsampling may be skipped even when all projects are allowlisted.

### Bot findings
- **#1** `src/sentry/api/helpers/error_upsampling.py:38` [other] The allowlist retrieved from options may contain string IDs while `project_ids` are integers. The `project_id in allowlist` check will always be False for mismatched types, causing legitimate projects to be rejected. Convert both sides to the same type or validate the option format.
- **#2** `src/sentry/api/helpers/error_upsampling.py:58` [other] The transformation only replaces the exact string "count()". Queries that contain whitespace variations such as "count ( )" will not be rewritten, leading to inconsistent up‑sampling behavior.
- **#3** `src/sentry/api/helpers/error_upsampling.py:55` [other] `transform_query_columns_for_error_upsampling` forwards any column string that is not exactly "count()" unchanged. If `query_columns` originates from user input, this could allow SQL injection via crafted aggregation expressions. The function should validate or whitelist allowed column expressions before returning them.
- **#4** `src/sentry/testutils/factories.py:344` [type-hint] The function _set_sample_rate_from_error_sampling uses the type hint Any but the name is not imported, causing a NameError at import time.
- **#5** `src/sentry/testutils/factories.py:353` [other] The check "if client_sample_rate:" treats a valid sample rate of 0 (or 0.0) as falsy and skips setting it, potentially dropping legitimate zero‑sample‑rate configurations.
- **#6** `src/sentry/testutils/factories.py:355` [other] The function casts client_sample_rate to float without validating that the resulting value is within the expected 0.0‑1.0 range, which could lead to invalid sample_rate values being stored.

## PR 67876: GitHub OAuth Security Enhancement

### Reference issues
- **67876-R1** [Medium / bug] Null reference if github_authenticated_user state is missing
- **67876-R2** [Medium / security] OAuth state uses pipeline.signature (static) instead of a per-request random value
- **67876-R3** [High / bug] The code attempts to access integration.metadata[sender][login] without checking for the existence of the sender key. This causes a KeyError for integrations where the sender metadata was not set during creation

### Bot findings
- **#7** `src/sentry/integrations/github/integration.py:7` [other] Imported `parse_qsl` from urllib.parse but never used in the module, leading to dead code and unnecessary import overhead.
- **#8** `src/sentry/integrations/github/integration.py:10` [other] `reverse` from django.urls is imported but not referenced anywhere in the file.
- **#9** `src/sentry/integrations/github/integration.py:18` [other] `safe_urlopen` and `safe_urlread` are imported from sentry.http but are not used in this module.
- **#10** `src/sentry/integrations/github/integration.py:42` [other] `absolute_uri` from sentry.utils.http is imported but never used.
- **#11** `src/sentry/integrations/github/integration.py:149` [other] `get_document_origin` returns a string with surrounding double quotes when a custom domain is enabled (`"{url}"`). This may produce malformed JavaScript or HTML attribute values if the caller expects a raw URL without quotes.
- **#12** `src/sentry/integrations/github/integration.py:129` [other] The new `error` helper renders an error page but does not log the failure or capture it in Sentry. Lack of logging makes debugging installation failures harder.
- **#13** `src/sentry/integrations/github/integration.py:344` [other] Changing the pipeline view order to `[OAuthLoginView(), GitHubInstallation()]` may alter the installation flow. If `OAuthLoginView` expects certain request state set by `GitHubInstallation`, this could cause runtime errors.
- **#14** `src/sentry/integrations/github/integration.py:129` [other] The default `error_short` string is not wrapped in gettext (`_()`) for translation, unlike other user‑visible messages in the file.
- **#15** `src/sentry/integrations/github/integration.py:408` [other] Redirect URL is built by string interpolation without URL‑encoding query parameters (client_id, state, redirect_uri). This can lead to open‑redirect or injection vulnerabilities if any of those values contain special characters.
- **#16** `src/sentry/integrations/github/integration.py:417` [other] The code parameter from the OAuth callback is used without checking for its presence. If "code" is missing, the request to GitHub will contain a None value, potentially causing a confusing error response.
- **#17** `src/sentry/integrations/github/integration.py:478` [other] Variable `installation_id` is used but never defined, causing a NameError at runtime.
- **#18** `tests/sentry/integrations/github/test_integration.py:15` [other] Imported `INSTALLATION_EVENT_EXAMPLE` but never used in the test module, leading to an unnecessary import.
- **#19** `tests/sentry/integrations/github/test_integration.py:36` [other] `json` is imported from `sentry.utils` but not referenced anywhere in the file; remove the import to keep the test clean.
- **#20** `tests/sentry/integrations/github/test_integration.py:235` [other] The assertion compares the full query string to an exact literal. If the order of query parameters changes (even though functionally equivalent), the test will fail. Consider parsing the query and asserting on individual parameters instead.

## PR 93824: Span Buffer Multiprocess Enhancement with Health Monitoring

### Reference issues
- **93824-R1** [Medium / bug] In the SpanFlusher flush loop, metric tags inconsistently use 'shard' (e.g., in spans.buffer.flusher.produce and spans.buffer.segment_size_bytes) and 'shards' (in spans.buffer.flusher.wait_produce) for the same shard identifier value. This prevents correct metric aggregation across flush stages — dashboards and alerts filtering by tag 'shard' will miss data tagged as 'shards' and vice versa.
- **93824-R2** [Low / test_gap] The test_basic function in test_consumer.py uses a monkeypatched time.sleep that returns immediately, but then calls time.sleep(0.1) expecting it to actually wait.
- **93824-R3** [High / bug] Because flusher processes are created via multiprocessing.get_context('spawn').Process, they are instances of multiprocessing.context.SpawnProcess, which on POSIX is not a subclass of multiprocessing.Process, so this isinstance check will always be false and hung processes won't be killed here.
- **93824-R4** [Medium / test_gap] Sleep in test_consumer.py won’t actually wait because time.sleep was monkeypatched above; consider restoring sleep or using a different sync to ensure the flusher has time to process.
- **93824-R5** [Medium / concurrency] Breaking out of the loop when the deadline has elapsed can skip terminating remaining flusher processes, potentially leaving them running after shutdown; consider ensuring termination is attempted even if the deadline is exceeded.

### Bot findings
- **#21** `src/sentry/spans/consumers/process/factory.py:41` [other] Added a new positional parameter `flusher_processes` to `__init__` without updating all call sites. Existing code that instantiates this class with positional arguments will now receive mismatched arguments, leading to runtime errors.
- **#22** `src/sentry/spans/consumers/process/factory.py:74` [other] `SpanFlusher` is called with `max_processes=self.flusher_processes` which may be `None` if the option is not provided. If `SpanFlusher` expects an integer, this will raise a TypeError or cause unintended behavior.
- **#23** `src/sentry/consumers/__init__.py:430` [other] A new CLI option `--flusher-processes` is added but there are no corresponding unit tests to verify that the option is parsed correctly and propagated to the factory. Add tests to cover this new flag.
- **#24** `src/sentry/spans/consumers/process/flusher.py:47` [other] Using `max_processes or len(buffer.assigned_shards)` treats a legitimate value of 0 as falsy and falls back to the full shard count, which may unintentionally spawn more processes than requested.
- **#25** `src/sentry/spans/consumers/process/flusher.py:128` [other] `_create_process_for_shard` starts a new process for the shard's process group without terminating the existing process, potentially leading to duplicate processes and resource leaks.
- **#26** `src/sentry/spans/consumers/process/flusher.py:18` [other] Imported `ServiceMemory` but never used, which may indicate dead code or a missing integration.
- **#27** `src/sentry/spans/consumers/process/flusher.py:247` [other] `self.process_restarts` is now expected to be a dict, but the code accesses `self.process_restarts[process_index]` without ensuring the key exists, which can raise a KeyError on first use.
- **#28** `src/sentry/spans/consumers/process/flusher.py:232` [other] `self.process_healthy_since` is accessed with `process_index` without guaranteeing the entry exists, potentially causing a KeyError.
- **#29** `src/sentry/spans/consumers/process/flusher.py:267` [other] Call to undefined method `_ensure_processes_alive()`. The original code used `_ensure_process_alive()`. If the new method is not implemented, this will raise an AttributeError at runtime.
- **#30** `src/sentry/spans/consumers/process/flusher.py:269` [other] Iterating over `self.buffers` but the original implementation referenced `self.buffer`. If `self.buffers` is not defined on the class, this will cause an AttributeError.
- **#31** `src/sentry/spans/consumers/process/flusher.py:277` [other] The new back‑pressure loop accesses `self.process_backpressure_since`. This attribute does not exist in the original code and may be undefined, leading to an AttributeError.
- **#32** `src/sentry/spans/consumers/process/flusher.py:299` [other] Replaced `memory_infos = list(self.buffer.get_memory_info())` with a loop over `self.buffers`. If `self.buffers` is not defined, this will raise an AttributeError and break memory‑usage checks.
- **#33** `src/sentry/spans/consumers/process/flusher.py:337` [other] The `join` method now iterates over `self.processes`. If the class does not define a `processes` attribute (it previously used `self.process`), this will cause an AttributeError and prevent proper shutdown of background workers.
- **#34** `tests/sentry/spans/consumers/process/test_consumer.py:88` [other] The test monkey‑patches time.sleep to a no‑op (line 88) and then later calls time.sleep(0.1) expecting a real delay (lines 62‑63). Because of the monkey‑patch, the sleep does nothing, so the comment “Give flusher threads time to process after drift change” is ineffective and the test may become flaky or miss timing‑related bugs.

## PR 77754: feat(ecosystem): Implement cross-system issue synchronization

### Reference issues
- **77754-R1** [Medium / concurrency] The AssignmentSource dataclass uses queued: datetime = timezone.now() as a default field value, which evaluates timezone.now() once at class definition time and shares that single datetime instance across all objects.
- **77754-R2** [Low / style] The method name has a typo: test_from_dict_inalid_data should be test_from_dict_invalid_data.
- **77754-R3** [Low / style] Method name says 'empty_array' but tests empty dict - consider renaming to 'test_from_dict_empty_dict' for clarity.
- **77754-R4** [Medium / bug] to_dict() returns a datetime for queued; if this dict is passed in task kwargs (e.g., via apply_async), JSON serialization may fail depending on the serializer, which can cause enqueue errors.

### Bot findings
- **#35** `src/sentry/integrations/services/assignment_source.py:18` [other] The default value for the 'queued' field is set to timezone.now() at import time, causing all AssignmentSource instances to share the same timestamp. Use default_factory to capture the current time per instance.
- **#36** `src/sentry/integrations/utils/sync.py:141` [signature-compat] The async task `sync_assignee_outbound` is invoked with a new keyword argument `assignment_source_dict`, but the task's signature is not updated to accept this argument. This will raise a TypeError at runtime, breaking outbound sync functionality.
- **#37** `src/sentry/models/groupassignee.py:138` [other] The new `assignment_source` parameter is added to `assign` and `deassign` methods, but existing call sites throughout the codebase (outside this diff) may not pass this argument, potentially leading to inconsistent assignment source tracking. Consider adding tests to verify default behavior and propagation of the new parameter.
- **#38** `tests/sentry/models/test_groupassignee.py:172` [other] ActivityType is used in the test (ActivityType.ASSIGNED.value) but not imported, which will raise a NameError when the test runs.

## PR 80528: ref(crons): Reorganize incident creation / issue occurrence logic

### Reference issues
- **80528-R1** [High / bug] The function modifies the config variable to include display values but then returns the original monitor.config instead of the modified version.
- **80528-R2** [Low / perf] The code fetches MonitorCheckIn objects by ID when the required data already exists in previous_checkins. This creates an unnecessary database query.

### Bot findings
- **#39** `src/sentry/monitors/logic/incident_occurrence.py:140` [other] The code accesses `checkin["status"]` assuming `SimpleCheckIn` is a mapping, but `SimpleCheckIn` is likely a dataclass or object with a `.status` attribute. This can raise a `KeyError` or `TypeError` at runtime.
- **#40** `src/sentry/monitors/logic/incident_occurrence.py:159` [other] `get_monitor_environment_context` creates a copy of the monitor config but never returns it, so the function returns `None`. The caller expects a dictionary for the "monitor" context, which will lead to malformed event data or runtime errors.
- **#41** `src/sentry/monitors/logic/incident_occurrence.py:145` [other] When `failed_checkins` is empty, `status_counts` is empty, `human_status` becomes an empty string, and the final message becomes " check-ins detected". Consider handling the empty case explicitly.
- **#42** `src/sentry/monitors/logic/incidents.py:59` [other] possible IndexError: 'previous_checkins' may be empty when the slice returns no items (e.g., not enough check-ins for the given failure_issue_threshold), leading to runtime crash at 'starting_checkin = previous_checkins[0]'
- **#43** `src/sentry/monitors/logic/mark_failed.py:4` [other] The original code imported `datetime, timezone` but the updated import only brings in `datetime`. If the function later uses `timezone` (e.g., `datetime.now(timezone.utc)`), this will raise a NameError at runtime.
- **#44** `src/sentry/monitors/logic/mark_failed.py:9` [other] `MonitorStatus`, `MonitorIncident`, and other types were removed from the imports but are still referenced later in the file. This will cause ImportError/NameError when the function executes.
- **#45** `src/sentry/monitors/logic/mark_failed.py:79` [other] The function `try_incident_threshold` is called but not imported in this module, which will raise a NameError at runtime.
- **#46** `src/sentry/monitors/logic/mark_failed.py:79` [type-hint] `SimpleCheckIn` is used as a type hint in `get_failure_reason` but the module does not import it from `sentry.monitors.types`, leading to a potential NameError during type checking or runtime.

## PR 95633: feat(uptime): Add ability to use queues to manage parallelism

### Reference issues
- **95633-R1** [Low / style] The magic number 50 for max_wait is used repeatedly throughout the tests. Consider extracting this as a named constant to improve maintainability.
- **95633-R2** [Low / doc_defect] The test test_thread_queue_parallel_error_handling has a docstring that doesn't match the test implementation.

### Bot findings
- **#47** `src/sentry/consumers/__init__.py:121` [other] A new click choice "thread-queue-parallel" was added to the --mode option, but there is no visible handling for this mode in the codebase. If the rest of the application does not implement this mode, selecting it will raise a runtime error or result in undefined behavior.
- **#48** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:132` [other] The code catches `queue.ShutDown`, but the `queue` module does not define a `ShutDown` exception. This will raise an AttributeError at runtime and cause the worker thread to crash when an exception is raised.
- **#49** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:54` [other] `_get_partition_lock` checks for an existing lock and then creates one with `setdefault`. Between the check and the creation another thread could create a different lock, leading to inconsistent locking for the same partition.
- **#50** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:105` [other] `mark_committed` removes committed offsets from `all_offsets` but does not clean the corresponding entries from `outstanding`. This can cause stale offsets to remain in `outstanding`, leading to memory leaks and potentially incorrect committable offset calculations.
- **#51** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:238` [other] Calling q.shutdown on a standard queue.Queue object. queue.Queue does not implement a shutdown method, so this will raise an AttributeError during shutdown, preventing graceful termination of the pool.
- **#52** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:234` [other] Setting worker.shutdown = True assumes the worker checks this attribute for termination. If OrderedQueueWorker expects a method call (e.g., worker.shutdown()), the worker may never stop, leading to leaked threads.
- **#53** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:317` [bare-except] Catching a broad Exception and not re‑raising it can mask underlying bugs and make troubleshooting difficult.
- **#54** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:319` [other] The except block accesses `message.value` without guaranteeing that `message` was successfully assigned before the exception, risking an UnboundLocalError and hiding the original error.
- **#55** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:344` [signature-compat] The `join` method accepts a `timeout` argument but never uses it, which may mislead callers expecting the timeout to affect the shutdown behavior.
- **#56** `src/sentry/remote_subscriptions/consumers/queue_consumer.py:340` [other] `terminate` sets the shutdown event and shuts down the queue pool but does not join the `commit_thread`, potentially leaving a background thread running and causing resource leaks.
- **#57** `src/sentry/remote_subscriptions/consumers/result_consumer.py:22` [other] Importing `FixedQueuePool` and `SimpleQueueProcessingStrategy` from `queue_consumer` may introduce a circular import if `queue_consumer` also imports this module, leading to runtime ImportError.
- **#58** `src/sentry/remote_subscriptions/consumers/result_consumer.py:96` [other] `thread_queue_parallel` is declared as a class attribute without a type annotation, which reduces static type checking clarity.
- **#59** `src/sentry/remote_subscriptions/consumers/result_consumer.py:108` [signature-compat] The new mode string `"thread-queue-parallel"` is added to the `mode` Literal, but there is no explicit validation that an unsupported mode raises an error; callers could pass an invalid string and the object would silently default to serial processing.
- **#60** `src/sentry/remote_subscriptions/consumers/result_consumer.py:118` [other] `self.result_processor` is instantiated unconditionally for every mode, even when the processor is only needed for the `thread-queue-parallel` mode, incurring unnecessary object creation overhead.
- **#61** `src/sentry/remote_subscriptions/consumers/result_consumer.py:183` [other] `shutdown` method attempts to shut down `self.queue_pool` without first checking if the pool was ever created; while the `if self.queue_pool:` guard prevents errors, the subsequent assignment `self.queue_pool = None` could mask bugs where the pool should remain accessible after shutdown.
- **#62** `tests/sentry/remote_subscriptions/consumers/test_queue_consumer.py:145` [other] The test `test_concurrent_processing_across_groups` creates work items but never submits them to the pool, nor includes any assertions or synchronization to verify concurrent processing. This makes the test ineffective and likely incomplete.
- **#63** `tests/sentry/remote_subscriptions/consumers/test_queue_consumer.py:340` [other] The test uses `datetime.now()` but does not import `datetime` from the `datetime` module, which will raise a `NameError` at runtime.
- **#64** `tests/sentry/remote_subscriptions/consumers/test_queue_consumer.py:388` [other] `mock.Mock()` is referenced without importing the `mock` module (e.g., `from unittest import mock`). This will cause a `NameError` when the test runs.
- **#65** `tests/sentry/remote_subscriptions/consumers/test_queue_consumer.py:413` [other] The test creates `commit = mock.Mock()` but the `mock` module is not imported, leading to a `NameError`.
- **#66** `tests/sentry/remote_subscriptions/consumers/test_queue_consumer.py:417` [other] `SimpleQueueProcessingStrategy` is referenced in an `isinstance` check without being imported, which will raise a `NameError` during test execution.
- **#67** `tests/sentry/uptime/consumers/test_results_consumer.py:2` [other] `import time` is added but not used anywhere in the test file, leading to an unnecessary import.
- **#68** `tests/sentry/uptime/consumers/test_results_consumer.py:4` [other] `from collections.abc import Mapping` is imported but never referenced, adding dead code.
- **#69** `tests/sentry/uptime/consumers/test_results_consumer.py:13` [other] `KafkaConsumer`, `build_kafka_consumer_configuration` are imported but not used in the test, increasing import surface and potential runtime dependencies.
- **#70** `tests/sentry/uptime/consumers/test_results_consumer.py:14` [other] `ONCE_PER_SECOND` is imported but never referenced, which may indicate leftover code or a missing usage.
- **#71** `tests/sentry/uptime/consumers/test_results_consumer.py:15` [other] `StreamProcessor` is imported but not used, adding unnecessary dependency on the Arroyo processing module.
- **#72** `tests/sentry/uptime/consumers/test_results_consumer.py:18` [other] `Consumer`, `Producer`, `TopicPartition` from `confluent_kafka` are imported but not used, which may cause the test suite to require the `confluent_kafka` library unnecessarily.
- **#73** `tests/sentry/uptime/consumers/test_results_consumer.py:19` [other] `AdminClient` from `confluent_kafka.admin` is imported but never used, adding an unused heavy dependency.
- **#74** `tests/sentry/uptime/consumers/test_results_consumer.py:20` [other] `settings` from `django.conf` is imported but not referenced in the test file.
- **#75** `tests/sentry/uptime/consumers/test_results_consumer.py:37` [other] `UptimeTestCase` is imported but not used; consider removing or using it to avoid dead code.
- **#76** `tests/sentry/uptime/consumers/test_results_consumer.py:40` [other] `requires_kafka` decorator is imported but not applied to any test, potentially indicating a missing test requirement annotation.
- **#77** `tests/sentry/uptime/consumers/test_results_consumer.py:64` [other] `create_topics` and `wait_for_topics` are imported but not used, which may lead to unnecessary Kafka admin calls if later added incorrectly.
- **#78** `tests/sentry/uptime/consumers/test_results_consumer.py:65` [other] `get_kafka_admin_cluster_options` is imported but never referenced, adding unused configuration code.
- **#79** `tests/sentry/uptime/consumers/test_results_consumer.py:1728` [other] NameError risk: `call` is used in `mock_processor_call.assert_has_calls([call(...), ...])` but `call` is not imported in this test file. Add `from unittest.mock import call` or reference `mock.call`.
- **#80** `tests/sentry/uptime/consumers/test_results_consumer.py:1926` [other] The test `test_thread_queue_parallel_offset_gaps` does not contain any assertions or checks, so it does not verify the intended behavior about offset gaps. Add appropriate assertions to validate that commits stop at the gap.
- **#81** `tests/sentry/uptime/consumers/test_results_consumer.py:2066` [other] The test tracks commit_count and commits_made but never asserts on them, so it does not actually verify that offsets were committed to Kafka.
- **#82** `tests/sentry/uptime/consumers/test_results_consumer.py:2039` [other] Kafka topics are created for the test but never cleaned up (deleted) after the test finishes, which can leave stray topics and affect other tests or environments.
- **#83** `tests/sentry/uptime/consumers/test_results_consumer.py:2070` [signature-compat] The wrapper function `create_with_partitions_tracking` replaces `factory.create_with_partitions` with a signature `(commit, partitions)`, but the original method is expected to be called with `(consumer, partitions)`. This mismatch will raise a TypeError when the factory is used elsewhere in the test.

## PR 80168: feat(workflow_engine): Add in hook for producing occurrences from the stateful detector

### Reference issues
- **80168-R1** [High / api] MetricAlertDetectorHandler inherits from StatefulDetectorHandler but only contains pass, failing to implement its required abstract methods: counter_names (property), get_dedupe_value(), get_group_key_values(), and build_occurrence_and_event_data(). This will cause a TypeError at runtime when the class is instantiated.
- **80168-R2** [Low / doc_defect] Docstring says this returns a list of DetectorEvaluationResult, but the method now returns a dict keyed by DetectorGroupKey. Consider updating the docstring to match the new return type.
- **80168-R3** [Medium / test_gap] Wrong value `6` passed for `group_2` occurrence — the data packet specifies `"group_2": 10`. Should be `10` to accurately reflect the test scenario, which will ensure the test produces the correct occurrence data.

### Bot findings
- **#84** `src/sentry/incidents/grouptype.py:11` [other] MetricAlertDetectorHandler now inherits from StatefulDetectorHandler but does not implement any required abstract methods (e.g., evaluate). Instantiating this class will raise a TypeError.
- **#85** `src/sentry/incidents/grouptype.py:11` [other] The class references the generic type QuerySubscriptionUpdate, but there is no import for QuerySubscriptionUpdate in this file. This will cause a NameError at import time unless it is imported elsewhere in the module.
- **#86** `src/sentry/workflow_engine/processors/detector.py:166` [other] Added an abstract method `build_occurrence_and_event_data` but existing concrete Detector subclasses are not shown to implement it. Instantiating those subclasses will raise a TypeError, breaking runtime behavior.
- **#87** `src/sentry/workflow_engine/processors/detector.py:289` [other] `event_data` is set to `None` for the OK path and later populated only in the non‑OK branch, but it is never passed to `DetectorEvaluationResult`. This likely drops valuable event information for resolved issues.
- **#88** `src/sentry/workflow_engine/processors/detector.py:237` [signature-compat] The `process_detectors` function now expects each detector to return a `dict[DetectorGroupKey, DetectorEvaluationResult]` instead of a list. Callers elsewhere in the codebase may still assume a list, which could cause subtle bugs. Add or update tests to cover this changed contract.
- **#89** `tests/sentry/workflow_engine/processors/test_detector.py:27` [other] StatefulDetectorHandler is referenced but not imported, causing a NameError when the test module is loaded.
- **#90** `tests/sentry/workflow_engine/processors/test_detector.py:48` [other] status_change_comparator is used in the mock patch but not imported, leading to a NameError at runtime.
- **#91** `tests/sentry/workflow_engine/processors/test_detector.py:191` [other] The test builds a mock occurrence for group "group_2" using a value of 6, but the DataPacket defined on line 177 sets "group_2" to 10. This mismatch will cause the test to compare against incorrect mock data and likely fail.
- **#92** `tests/sentry/workflow_engine/processors/test_detector.py:208` [other] The test uses the name `call` in `mock_produce_occurrence_to_kafka.assert_has_calls([...])` without an explicit import. If `call` is not imported elsewhere in the file, this will raise a NameError at runtime.
- **#93** `tests/sentry/workflow_engine/processors/test_detector.py:250` [other] Missing import for `datetime` and `timezone`. The code uses `datetime.now(timezone.utc)` but does not import `datetime` or `timezone`, which will raise a NameError at runtime.
- **#94** `tests/sentry/workflow_engine/processors/test_detector.py:249` [type-hint] `Any` is used in the type hint `dict[str, Any]` without importing it from `typing`. This will cause a NameError during type checking or at runtime in some environments.
- **#95** `tests/sentry/workflow_engine/processors/test_detector.py:422` [other] Changed the test class to inherit from `BaseDetectorHandlerTest` instead of `StatefulDetectorHandlerTestMixin`. If `BaseDetectorHandlerTest` does not provide the mixin's helper methods (e.g., `assert_updates`), the test will raise an AttributeError at runtime.
- **#96** `tests/sentry/workflow_engine/processors/test_detector.py:426` [other] The test now asserts that `handler.evaluate` returns an empty dict `{}` instead of the original empty list `[]`. If the `evaluate` implementation still returns a list, this assertion will always fail, indicating a mismatch between test expectations and production code.
- **#97** `tests/sentry/workflow_engine/processors/test_detector.py:427` [other] `build_mock_occurrence_and_event` is used without an explicit import in this file. If it is not imported elsewhere in the test module, this will cause a NameError.
- **#98** `tests/sentry/workflow_engine/processors/test_detector.py:443` [other] Similar to line 426, the test now expects a dict `{}` for a non‑triggering evaluation. If `handler.evaluate` still returns a list, the test will fail.
- **#99** `tests/sentry/workflow_engine/processors/test_detector.py:458` [other] Again, the test asserts an empty dict `{}` for a later evaluation. This creates a consistent mismatch if the underlying method returns a list.
- **#100** `tests/sentry/workflow_engine/processors/test_detector.py:479` [other] The test now expects `{}` for a case with an invalid condition group. If the `evaluate` method still returns a list, this assertion will be incorrect.
- **#101** `tests/sentry/workflow_engine/processors/test_detector.py:531` [other] The @freeze_time() decorator is used without importing it (e.g., from freezegun import freeze_time), which will raise a NameError when the test module is imported.
- **#102** `tests/sentry/workflow_engine/processors/test_detector.py:532` [other] The test class now inherits from BaseDetectorHandlerTest, but there is no import for BaseDetectorHandlerTest in this file. If the symbol is not available in the module's namespace, this will cause an ImportError at runtime.
- **#103** `tests/sentry/workflow_engine/processors/test_detector.py:536` [other] The helper function build_mock_occurrence_and_event is called but not imported in this test module, leading to a NameError when the test runs.
- **#104** `tests/sentry/workflow_engine/processors/test_detector.py:490` [other] The test uses PriorityLevel.HIGH while the expected DetectorEvaluationResult uses DetectorPriorityLevel.HIGH. If these enums differ, the test may compare mismatched values, potentially causing false failures.

