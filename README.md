## Dataset Management and Versioning

EvalGuard provides a robust dataset management service for reproducible LLM evaluation and benchmarking.

### Implemented Features

- Project-scoped dataset management with CRUD operations.
- CSV and JSON dataset ingestion.
- Schema validation and input sanitization.
- SHA-256 content hashing for duplicate detection.
- Immutable dataset versions with sequential version numbering.
- PostgreSQL JSONB support for test case metadata.
- Transactional dataset ingestion with atomic rollback.
- Pessimistic row-level locking for concurrent uploads.
- Foreign key constraints and protected resource deletion.
- Nine REST API endpoints with pagination and structured error responses.

### Testing and Reliability

The backend includes 129 passing automated tests covering:

- Unit testing
- Service integration testing
- REST API integration testing
- Transaction rollback and recovery
- Concurrent dataset uploads
- Duplicate content detection
- Referential integrity

The dataset management service provides a version-controlled foundation for reproducible LLM experiments and regression testing.