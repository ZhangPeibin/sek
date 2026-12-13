import logging

logger = logging.getLogger(__name__)


def handle(request, request_id: str) -> None:
    try:
        payload = parse(request.body)
    except ValueError as exc:
        logger.error("parse failed: %s", exc)
        return

    try:
        save(payload)
    except OSError as exc:
        logger.error("save failed request_id=%s: %s", request_id, exc)
        return

    try:
        notify(payload)
    except Exception as exc:
        logger.error("notify failed: %s", exc)
