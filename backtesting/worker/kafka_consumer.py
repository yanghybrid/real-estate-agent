class KafkaConsumerWrapper:
    ...
    @staticmethod
    def parse_headers(msg_or_headers):
        """
        Extract headers from a message or a raw header list.
        Accepts either a message object with a ``headers()`` method returning
        a list of (bytes, bytes) tuples, or the list itself.

        Returns
        -------
        dict[str, str]
            Header key/value pairs decoded as UTF‑8 strings.
        """
        # If we were given a raw header list directly
        if isinstance(msg_or_headers, list):
            headers = msg_or_headers
        else:
            # Assume it's a message object with a ``headers`` method
            try:
                headers = msg_or_headers.headers()
            except Exception:  # pragma: no cover
                return {}

        if not headers:
            return {}
        return {k.decode("utf-8"): v.decode("utf-8") for k, v in headers}
