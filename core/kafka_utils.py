from hashlib import sha256

from real_estate_agent.worker.kafka_consumer import KafkaConsumerWrapper
from real_estate_agent.worker.schemas import (
    AnalysisResult,
    KafkaMetadataHeaders,
    ResultMessage,
)


def validate_message_headers(headers):
    return KafkaMetadataHeaders.model_validate(headers)


def validate_message_payload(payload):
    return AnalysisResult.model_validate(payload)


def parse_and_validate(msg, *, image=False):
    meta = validate_message_headers(KafkaConsumerWrapper.parse_headers(msg.headers()))
    payload = msg.value()
    if msg.key() != meta.task_id.encode() or not payload:
        raise ValueError("Missing payload or mismatched key")
    if image:
        if sha256(payload).hexdigest() != meta.image_sha256:
            raise ValueError("JPEG checksum mismatch")
    else:
        payload = ResultMessage.model_validate_json(payload)
        if payload.task_id != meta.task_id:
            raise ValueError("Result task mismatch")
    return meta, payload
