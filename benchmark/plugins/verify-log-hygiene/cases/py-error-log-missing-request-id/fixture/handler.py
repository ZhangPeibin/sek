import logging

logger = logging.getLogger(__name__)


def handle(request, request_id: str) -> None:
    try:
        process(request)
    except Exception as exc:
        logger.error("request failed: %s", exc)
