import logging

logger = logging.getLogger(__name__)


def process(request):
    return request


def handle(request, request_id: str) -> None:
    try:
        process(request)
    except Exception as exc:
        logger.error("request failed request_id=%s: %s", request_id, exc)
