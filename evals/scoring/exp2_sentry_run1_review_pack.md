## PR 94376: feat(upsampling) - Support upsampled error count with performance optimizations

### Reference issues
- **94376-R1** [Low / bug] In _set_sample_rate_from_error_sampling(), the check `if client_sample_rate:` treats 0.0 as falsy, so a sample_rate of 0.0 is silently skipped and never set on normalized_data.
- **94376-R2** [Low / data] Using Python’s built-in hash() to build cache keys is non-deterministic across processes (hash randomization), so keys won’t match across workers and invalidate_upsampling_cache may fail to delete them. Use a deterministic serialization of project_ids for the cache key.
- **94376-R3** [Medium / bug] The upsampling eligibility check passes the outer dataset instead of the actual dataset used by scoped_dataset. In paths where the query ultimately runs against discover (e.g., dashboard split) while the original dataset is metrics, upsampling may be skipped even when all projects are allowlisted.

### Bot findings
- **#1** `src/sentry/api/helpers/error_upsampling.py:74` [other] Import inside function body; imports should be at module level unless required to avoid a circular import.
- **#2** `tests/sentry/api/helpers/test_error_upsampling.py:21` [other] Test creates Organization model directly via Organization.objects.create; tests should use fixtures or factory methods per testing guidelines.
- **#3** `tests/snuba/api/endpoints/test_organization_events_stats.py:3578` [other] Test includes a real customer identifier (user email) in event tags, which should be avoided per AGENTS.md rule 4.
- **#4** `tests/snuba/api/endpoints/test_organization_events_stats.py:3601` [other] Test uses a real organization slug in request parameters, which should be avoided per AGENTS.md rule 4.

## PR 67876: GitHub OAuth Security Enhancement

### Reference issues
- **67876-R1** [Medium / bug] Null reference if github_authenticated_user state is missing
- **67876-R2** [Medium / security] OAuth state uses pipeline.signature (static) instead of a per-request random value
- **67876-R3** [High / bug] The code attempts to access integration.metadata[sender][login] without checking for the existence of the sender key. This causes a KeyError for integrations where the sender metadata was not set during creation

### Bot findings
- **#25** `src/sentry/integrations/github/integration.py:423` [other] External network call (safe_urlopen) performed synchronously in request handling; should be moved to a background task to avoid blocking the request.
- **#26** `tests/sentry/integrations/github/test_integration.py:451` [other] Uses unittest-style assertion self.assertTemplateUsed; pytest style assertions are preferred.
- **#27** `tests/sentry/integrations/github/test_integration.py:429` [other] Hard‑coded real email address in test code; real customer identifiers should not appear in code, tests, or fixtures.
- **#28** `tests/sentry/integrations/github/test_integration.py:430` [other] Hard‑coded real organization name in test code; real customer identifiers should not appear in code, tests, or fixtures.

## PR 93824: Span Buffer Multiprocess Enhancement with Health Monitoring

### Reference issues
- **93824-R1** [Medium / bug] In the SpanFlusher flush loop, metric tags inconsistently use 'shard' (e.g., in spans.buffer.flusher.produce and spans.buffer.segment_size_bytes) and 'shards' (in spans.buffer.flusher.wait_produce) for the same shard identifier value. This prevents correct metric aggregation across flush stages — dashboards and alerts filtering by tag 'shard' will miss data tagged as 'shards' and vice versa.
- **93824-R2** [Low / test_gap] The test_basic function in test_consumer.py uses a monkeypatched time.sleep that returns immediately, but then calls time.sleep(0.1) expecting it to actually wait.
- **93824-R3** [High / bug] Because flusher processes are created via multiprocessing.get_context('spawn').Process, they are instances of multiprocessing.context.SpawnProcess, which on POSIX is not a subclass of multiprocessing.Process, so this isinstance check will always be false and hung processes won't be killed here.
- **93824-R4** [Medium / test_gap] Sleep in test_consumer.py won’t actually wait because time.sleep was monkeypatched above; consider restoring sleep or using a different sync to ensure the flusher has time to process.
- **93824-R5** [Medium / concurrency] Breaking out of the loop when the deadline has elapsed can skip terminating remaining flusher processes, potentially leaving them running after shutdown; consider ensuring termination is attempted even if the deadline is exceeded.

### Bot findings
- **#5** `CLAUDE.md:451` [other] Use of hasattr() to narrow a union type; should use isinstance()
- **#6** `src/sentry/spans/consumers/process/flusher.py:86` [other] Concrete type 'list[int]' used for input parameter 'shards'; abstract type like 'Sequence[int]' is preferred per typing guidelines.
- **#7** `src/sentry/spans/consumers/process/flusher.py:137` [other] Concrete type 'list[int]' used for input parameter 'shards' in staticmethod; abstract type like 'Sequence[int]' is preferred per typing guidelines.

## PR 77754: feat(ecosystem): Implement cross-system issue synchronization

### Reference issues
- **77754-R1** [Medium / concurrency] The AssignmentSource dataclass uses queued: datetime = timezone.now() as a default field value, which evaluates timezone.now() once at class definition time and shares that single datetime instance across all objects.
- **77754-R2** [Low / style] The method name has a typo: test_from_dict_inalid_data should be test_from_dict_invalid_data.
- **77754-R3** [Low / style] Method name says 'empty_array' but tests empty dict - consider renaming to 'test_from_dict_empty_dict' for clarity.
- **77754-R4** [Medium / bug] to_dict() returns a datetime for queued; if this dict is passed in task kwargs (e.g., via apply_async), JSON serialization may fail depending on the serializer, which can cause enqueue errors.

### Bot findings
- **#8** `tests/sentry/integrations/services/test_assignment_source.py:9` [type-hint] Uses concrete dict type for type hint; prefer abstract Mapping from collections.abc per Python typing guidelines.
- **#9** `tests/sentry/models/test_groupassignee.py:199` [other] Test creates model instance directly via ExternalIssue.objects.create; use fixture or factory instead.
- **#10** `tests/sentry/models/test_groupassignee.py:203` [other] Test creates model instance directly via GroupLink.objects.create; use fixture or factory instead.

## PR 80528: ref(crons): Reorganize incident creation / issue occurrence logic

### Reference issues
- **80528-R1** [High / bug] The function modifies the config variable to include display values but then returns the original monitor.config instead of the modified version.
- **80528-R2** [Low / perf] The code fetches MonitorCheckIn objects by ID when the required data already exists in previous_checkins. This creates an unnecessary database query.

### Bot findings
- **#11** `src/sentry/monitors/logic/incident_occurrence.py:34` [other] Import inside function body; avoid unless required for circular import.
- **#12** `src/sentry/monitors/logic/incident_occurrence.py:35` [other] Import inside function body; avoid unless required for circular import.
- **#13** `src/sentry/monitors/logic/incidents.py:19` [other] Import inside function body; consider moving to module level unless required to avoid a circular import.
- **#14** `src/sentry/monitors/logic/incidents.py:94` [other] Potential N+1 query: creating incident occurrences inside a loop may trigger additional database writes per iteration; consider bulk creation or batching.

## PR 95633: feat(uptime): Add ability to use queues to manage parallelism

### Reference issues
- **95633-R1** [Low / style] The magic number 50 for max_wait is used repeatedly throughout the tests. Consider extracting this as a named constant to improve maintainability.
- **95633-R2** [Low / doc_defect] The test test_thread_queue_parallel_error_handling has a docstring that doesn't match the test implementation.

### Bot findings
- **#15** `tests/sentry/remote_subscriptions/consumers/test_queue_consumer.py:380` [other] Import inside function body; imports should be at module level unless needed to avoid a circular import.
- **#16** `tests/sentry/uptime/consumers/test_results_consumer.py:1722` [other] Branching logic (if) inside test method; tests should be procedural.
- **#17** `tests/sentry/uptime/consumers/test_results_consumer.py:1769` [other] Branching logic (if) inside test method; tests should be procedural.
- **#18** `tests/sentry/uptime/consumers/test_results_consumer.py:1816` [other] Branching logic (if) inside test method; tests should be procedural.
- **#19** `tests/sentry/uptime/consumers/test_results_consumer.py:1863` [other] Test contains branching logic (if statement) which is discouraged; tests should be procedural.
- **#20** `tests/sentry/uptime/consumers/test_results_consumer.py:1916` [other] Test contains branching logic (if statement) which is discouraged; tests should be procedural.
- **#21** `tests/sentry/uptime/consumers/test_results_consumer.py:1965` [other] Test contains branching logic (if statement) which is discouraged; tests should be procedural.
- **#22** `tests/sentry/uptime/consumers/test_results_consumer.py:1980` [other] Test contains branching logic (if statement) which is discouraged; tests should be procedural.
- **#23** `tests/sentry/uptime/consumers/test_results_consumer.py:2122` [other] Branching logic inside test; tests should be procedural.

## PR 80168: feat(workflow_engine): Add in hook for producing occurrences from the stateful detector

### Reference issues
- **80168-R1** [High / api] MetricAlertDetectorHandler inherits from StatefulDetectorHandler but only contains pass, failing to implement its required abstract methods: counter_names (property), get_dedupe_value(), get_group_key_values(), and build_occurrence_and_event_data(). This will cause a TypeError at runtime when the class is instantiated.
- **80168-R2** [Low / doc_defect] Docstring says this returns a list of DetectorEvaluationResult, but the method now returns a dict keyed by DetectorGroupKey. Consider updating the docstring to match the new return type.
- **80168-R3** [Medium / test_gap] Wrong value `6` passed for `group_2` occurrence — the data packet specifies `"group_2": 10`. Should be `10` to accurately reflect the test scenario, which will ensure the test produces the correct occurrence data.

### Bot findings
- **#24** `src/sentry/workflow_engine/models/detector.py:59` [other] Use typing.Type[GroupType] instead of builtins.type[GroupType] for the return annotation.

