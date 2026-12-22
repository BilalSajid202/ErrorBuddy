# Production event catalog

Schema version 1 uses eight string fields. Compact ASCII JSON is limited to 1,024 bytes.
Every event has `schema_version` set to `1` and `write_outcome` set to `unknown`.
The host supplies `operation` from `acquire`, `commit`, `connect`, `read`, `rollback`, `unknown`, `write`.
The `evidence` field is one of `caller_category`, `native_code`, `exception_class` or `unknown`.
The remaining four fields appear below. The optional `db_category` input defaults to `None`.
Groups are summarized without inspecting members. Otherwise an explicit database category
takes precedence over SQLite codes, SQLite classes, runtime and Python rules, in that order.
Unexpected classifier failures reset operation and evidence to unknown.

| rule_id | category | db_category input | summary | next_check |
| --- | --- | --- | --- | --- |
| ERR-01 | python | — | A name is unavailable in this scope. | Check spelling and where the name is defined. |
| ERR-02 | python | — | An operation received an incompatible type. | Check operand and argument types. |
| ERR-03 | python | — | A value was unsuitable for the operation. | Check the required format and range. |
| ERR-04 | python | — | An index was out of range. Indexing starts at zero. | Check the index against the sequence length. |
| ERR-05 | python | — | A mapping key was missing. | Check which keys are available. |
| ERR-06 | python | — | An attribute was unavailable. | Check the attribute name and object type. |
| ERR-07 | python | — | The divisor was zero. | Handle zero explicitly before dividing. |
| ERR-08 | python | — | The path could not be found. | Check path spelling and the working directory. |
| ERR-09 | python | — | Python could not resolve a module. | Check the module name, active interpreter and local package availability. |
| ERR-10 | python | — | Python could not parse the source. | Check the syntax near the indicated line. |
| DB-01 | database | integrity | A database constraint failed. | Check uniqueness, references and required fields against the intended schema. |
| DB-02 | database | connection | Database connection failed or was lost. | Check endpoint availability and connection health. Reconcile writes before replay. |
| DB-03 | database | authentication | Database authentication failed. | Check configured identity and credential rotation without printing secrets. |
| DB-04 | database | permission | Database access was denied. | Verify the active role and required object privileges. |
| DB-05 | database | timeout | Database operation timed out. | Check transaction state and reconcile the result before replay. |
| DB-06 | database | contention | A database resource is busy or locked. | Check blocking transactions and lock duration. |
| DB-07 | database | statement | Statement or driver usage failed. | Check parameter binding, schema version and API usage. |
| DB-08 | database | deadlock | The host reported a deadlock. | Check transaction state and lock acquisition order. |
| DB-09 | database | pool_timeout | Connection checkout timed out. | Check pool occupancy, long-held connections and release paths. |
| DB-10 | database | unknown_database | Unclassified database failure. | Review restricted driver diagnostics and transaction state. |
| DB-11 | database | read_only | Write access is unavailable. | Check database mode and storage permissions. |
| DB-12 | database | serialization | Concurrent transactions conflicted. | Verify isolation level and transaction boundaries. |
| RT-01 | runtime | — | An operation timed out. Completion is uncertain. | Check the operation deadline and dependency latency. |
| RT-02 | runtime | — | A connection was refused. | Check the configured endpoint, service availability and listener. |
| RT-03 | runtime | — | The connection was reset or a pipe broke. | Check peer disconnects and request lifecycle. Verify completion before repeating a write. |
| RT-04 | runtime | — | Resource access was denied. | Check runtime identity and resource permissions. |
| RT-05 | runtime | — | No storage space was available. | Check free storage, inode availability and volume limits. |
| RT-06 | runtime | — | A file descriptor limit was reached. | Check descriptor usage, limits and resource cleanup. |
| RT-07 | runtime | — | Memory allocation failed. | Check process memory, workload size and container limits. |
| RT-08 | runtime | — | The recursion limit was reached. | Check recursion termination and call depth. |
| RT-09 | runtime | — | Runtime failure with unknown cause. | Check application state and the failing operation. |
| GENERIC | unknown | — | The specific cause is unknown. | Inspect the failing operation and its inputs. |
| GROUP | python | — | Multiple exceptions were grouped. | Review individual failures in the native diagnostic. |
| FALLBACK | unknown | — | Further analysis was unavailable. | Review the original diagnostic. |
