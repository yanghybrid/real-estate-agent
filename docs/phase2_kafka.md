# Phase 2 – Kafka

This section documents the Kafka integration used by the Real‑Estate Agent.

## 1. Consumer Wrapper (`KafkaConsumerWrapper`)

* Handles manual offset commits.
* Provides `parse_headers()` to convert raw headers into a dictionary.
* Exposes `poll()` and `commit()` for message consumption.

## 2. Producer Wrapper (`KafkaProducerWrapper`)

* Publishes JSON payloads with optional key.
* Supports heartbeat publishing via `publish_heartbeat()`.
* Flushes after each produce call to guarantee delivery in the demo environment.

## 3. Schema Validation

All messages are expected to contain:

| Header | Type | Description |
|--------|------|-------------|
| `message_type` | str | e.g., `"analysis_result"` |
| `source` | str | Producer identifier |
| `correlation_id` | str | UUID for request/response correlation |

The payload must match the `AnalysisResult` pydantic model defined in
`real_estate_agent.worker.schemas`.

Validation helpers are provided in `core/kafka_utils.py`:

