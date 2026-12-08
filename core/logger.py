import logging
import sys

def setup_logging(level=logging.INFO):
    """Sets up structured logging to stdout."""
    logger = logging.getLogger("real_estate_agent")
    logger.setLevel(level)
    
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    handler.setFormatter(formatter)
    
    if not logger.handlers:
        logger.addHandler(handler)
    
    return logger

logger = setup_logging()
