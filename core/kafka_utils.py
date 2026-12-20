import json
from typing import Any, Dict

from real_estate_agent.worker.schemas import KafkaMetadataHeaders, AnalysisResult


def validate_message_headers(headers: Dict[str, str]) -> KafkaMetadataHeaders:
    """
    Validate that the message headers contain all required fields and can be parsed into a
    `KafkaMetadataHeaders` pydantic model.

    Parameters
    ----------
    headers : dict[str, str]
        Raw header dictionary extracted from the Kafka message.

    Returns
    -------
    KafkaMetadataHeaders
        Parsed header model.

    Raises
    ------
    ValueError
        If required fields are missing or cannot be parsed.
    """
    try:
        return KafkaMetadataHeaders(**headers)
    except Exception as exc:
        raise ValueError(f"Invalid Kafka headers: {exc}") from exc


def validate_message_payload(payload: Dict[str, Any]) -> AnalysisResult:
    """
    Validate that the message payload conforms to the `AnalysisResult` schema.

    Parameters
    ----------
    payload : dict
        Raw JSON payload extracted from the Kafka message.

    Returns
    -------
    AnalysisResult
        Parsed and validated analysis result.

    Raises
    ------
    ValueError
        If the payload does not match the expected schema.
    """
    try:
        return AnalysisResult(**payload)
    except Exception as exc:
        raise ValueError(f"Invalid message payload: {exc}") from exc


def parse_and_validate(msg) -> Dict[str, Any]:
    """
    Convenience helper that extracts headers and payload from a confluent_kafka.Message,
    validates them using the above helpers, and returns a dictionary containing
    both parsed header and payload objects.

    Parameters
    ----------
    msg : confluent_kafka.Message

    Returns
    -------
    dict
        {"headers": KafkaMetadataHeaders, "payload": AnalysisResult}
    """
    headers = KafkaConsumerWrapper.parse_headers(msg.headers())
    payload_bytes = msg.value()
    if payload_bytes is None:
        raise ValueError("Message has no payload")
    try:
        payload_dict = json.loads(payload_bytes.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Payload not valid JSON: {exc}") from exc

    return {
        "headers": validate_message_headers(headers),
        "payload": validate_message_payload(payload_dict),
    }
