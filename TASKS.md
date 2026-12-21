# Project Implementation Tasks
## Phase 1 - Foundation
- [x] T001 Create Python project structure
- [x] T002 Configure pyproject.toml
- [x] T003 Implement configuration loader
- [x] T004 Implement structured logging

## Phase 2 - Kafka
- [x] T005 Implement Kafka consumer
- [x] T006 Implement Kafka producer
- [x] T007 Implement message schema validation
- [x] T008 Implement manual offset commits
- [x] T009 Implement task deduplication

## Phase 3 - Image Processing
- [x] T010 Implement JPEG validation
- [x] T011 Detect partial black images
- [x] T012 Detect cyan images
- [x] T013 Implement image checksum validation

## Phase 4 - AI
- [x] T014 Implement Ollama client
- [x] T015 Implement Gemma vision analysis
- [x] T016 Implement JSON response validation

## Phase 5 - Reliability
- [x] T017 Implement retry mechanism
- [x] T018 Implement dead letter queue
- [x] T019 Implement worker heartbeat
- [x] T020 Implement graceful shutdown

## Phase 6 - Verification
- [x] T021 Complete unit tests
- [x] T022 Complete integration tests
- [x] T023 Run performance benchmarks
- [x] T024 Update documentation

## Acceptance evidence for the 15 requested changes

Base 284c979, with synchronization and scoring restored from db13b57. Reproduction commands and input contracts are in [the worker guide](docs/phase2_kafka.md).

| # | Delivered | Verification |
|---|---|---|
| 1 | Shared worker and compatibility imports | Backtesting image tests collected with application tests |
| 2 | Kafka dependencies and package install | Editable install with binary dependencies, pip check clean |
| 3 | Fixed parser imports and normalized headers | Real Kafka round trip and checksum failure case |
| 4 | JPEG value and metadata headers | Benchmark checks received bytes against each source file |
| 5 | Worker CLI | Subprocess test starts the installed command module |
| 6 | Continuous consumer | Live CLI consumes input after heartbeat |
| 7 | SQLite task deduplication | Duplicate delivery invokes inference once in unit test |
| 8 | Manual offset after confirmation | Broker offset checked after exit, failed delivery leaves offset untouched |
| 9 | Retries, DLQ, heartbeat and shutdown | Live malformed message, heartbeat and SIGTERM, retry exhaustion test |
| 10 | JPEG quality checks | Partial black, blue, cyan, missing line, dimensions and truncation fixtures |
| 11 | Ollama vision with structured output | Live gemma3:4b requests with image input |
| 12 | Result consumer and persistence | Real SQLite writes, replay, replaced image and rollback tests |
| 13 | Integration coverage | Full suite with both live tests enabled, 45 passed, zero skipped |
| 14 | Real benchmark | Four JPEGs, 24 observations, 1.69 images/minute |
| 15 | Evidence and instructions | This table and the worker guide |

## Validation scope

- Python 3.12 on Apple Silicon, single local Kafka 4.2.2 broker and local Ollama. Separate worker process verified heartbeat, malformed-message handling, committed offset and SIGTERM. The vision benchmark used the producer, worker and result consumer in one Python process with real broker traffic and isolated SQLite.
- First benchmark reached the DLQ when an unconstrained response used an unsupported condition. After passing the JSON schema to Ollama, 2019, 2022, 2023 and 2024 images of one parcel took 44.24, 34.39, 34.49 and 29.26 seconds respectively. Total 142.37 seconds. Some model time overlapped a separate test. This small sample does not establish production capacity or accuracy.
- Live Cupertino GIS check created one parcel and stored a valid 2024 aerial JPEG via the alternate service. School import and boundary joins used isolated fixtures. A verified school dataset and a two-host corporate deployment were unavailable. The original sample school records are excluded from production.
- Streamlit AppTest opened all five pages on an isolated database. Ruff checked changed Python files and compileall checked application modules. Default pip selected a Rasterio source build without local GDAL tools. The documented wheel install succeeded.
