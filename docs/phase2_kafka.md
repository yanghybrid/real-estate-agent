# Kafka vision worker

Use Python 3.12+ and run from the repository root on each authorized machine.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -e '.[test]'
export KAFKA_BOOTSTRAP_SERVERS=127.0.0.1:9092
```

For two hosts set the same reachable broker address on both. Use an approved broker with access controls and TLS. Set KAFKA_CONFIG_FILE to a private JSON file containing shared librdkafka security settings. Keep credentials outside Git. Only send imagery you have permission to transfer and process. JPEG pixels and embedded metadata can still identify a place. Use separate topic prefixes for each database and model. Pre-create these topics with appropriate retention and message limits.

| Default topic | Contents |
|---|---|
| property.image.ready | Raw JPEG bytes |
| property.analysis.done | JSON task_id, observations and summary |
| property.analysis.dlq | Failure details and task reference |
| property.worker.heartbeat | Worker ID, UTC timestamp and status |

Use the same --prefix on each command. Task and result keys are task_id. UTF-8 headers carry schema_version, task_id, image_year, image_format, image_sha256, model_name, prompt_version, retry_count and created_at. The worker needs no parcel database, address, APN, source URL or image path. Only the local Ollama request base64-encodes the image.

## Worker host

Start Ollama locally and install the model. The worker remains active until SIGINT or SIGTERM. Use a separate durable dedup file per deployment.

```sh
ollama pull gemma3:4b
python -m real_estate_agent.worker run --model gemma3:4b --dedup data/dedup.db
```

## Property database host

Start the result consumer in a dedicated terminal. The database must already exist. In a second terminal publish one or more **property_imagery.id** values, not property IDs. The independent local analyze command still performs local inference.

```sh
python -m real_estate_agent.worker results --db data/database/real_estate.db
# Second terminal with the same environment
sqlite3 data/database/real_estate.db 'SELECT id,year,image_path FROM property_imagery ORDER BY id DESC LIMIT 10'
# Substitute IDs that exist in your own database
python -m real_estate_agent.worker publish 1 2 --db data/database/real_estate.db
python -m streamlit run dashboard/app.py
```

At-least-once delivery allows replay after a crash. The worker waits for result or DLQ confirmation before committing. Inference has two retries. The database host checks task identity and current file digest, calculates the weighted score, and records observations and completion in one SQLite transaction. Delivery and storage failures stop consumption before advancing the offset. Restart after fixing the underlying error. Resolve DLQ failures and republish the original imagery ID. Do not delete a worker's dedup file to replay results. Restore the consumer offset or replay the retained result instead.

## Data sources

```sh
python -m real_estate_agent properties sync --city Cupertino --limit 10
python -m real_estate_agent analyze --property 1 --years 2024
REA_SCHOOLS_FILE=/path/to/verified.json python -m real_estate_agent schools sync --city Cupertino
```

Cupertino aerial services are configured for 2019, 2022, 2023 and 2024. School input is a JSON object indexed by city. Each array element contains district (name, type), school (name, type, grade_range, address, latitude, longitude, optional rating and rating_source) and boundary_wkt (WGS84 Polygon or MultiPolygon). Supply a source for any rating. The separate GeoPandas spatial join accepts boundary_file_path. No school feed or license is bundled.

## Reproduce validation

Use a disposable local Kafka cluster with topic creation privileges and a running local Ollama. Supply an authorized JPEG with a filename ending in _YYYY.jpg. Test topics use unique names and one-hour record retention. Delete the disposable cluster after use.

```sh
export KAFKA_TEST_BROKER=127.0.0.1:19092
export KAFKA_TEST_JPEG="$PWD/data/imagery/prop_1_2024.jpg"
python -m pytest -q
python -m scripts.benchmark_worker --broker "$KAFKA_TEST_BROKER" data/imagery/prop_1_*.jpg
```

Without KAFKA_TEST_BROKER only the offline tests run. The benchmark measures dispatch through confirmed SQLite persistence, including first consumer assignment. It checks byte equality and replays each result to verify idempotency. It does not measure bulk throughput or model accuracy.
