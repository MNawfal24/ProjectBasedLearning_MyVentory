from datetime import date, datetime, timezone
from math import ceil
from typing import Any

from flask import jsonify, request


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def date_iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def f(value: Any) -> float:
    if value is None:
        return 0.0
    return round(float(value), 2)


def paginate_response(items: list[Any], total: int, page: int, per_page: int, path: str | None = None):
    last_page = max(1, ceil(total / per_page)) if total else 1
    page = min(max(page, 1), last_page)
    path = path or request.base_url
    links = {
        "first": f"{path}?page=1",
        "last": f"{path}?page={last_page}",
        "prev": f"{path}?page={page - 1}" if page > 1 else None,
        "next": f"{path}?page={page + 1}" if page < last_page else None,
    }
    meta_links = []
    if page > 1:
        meta_links.append({"url": f"{path}?page={page - 1}", "label": "&laquo; Previous", "page": page - 1, "active": False})
    else:
        meta_links.append({"url": None, "label": "&laquo; Previous", "page": None, "active": False})
    for number in _page_window(page, last_page):
        if number is None:
            meta_links.append({"url": None, "label": "...", "active": False})
            continue
        meta_links.append(
            {
                "url": f"{path}?page={number}",
                "label": str(number),
                "page": number,
                "active": number == page,
            }
        )
    if page < last_page:
        meta_links.append({"url": f"{path}?page={page + 1}", "label": "Next &raquo;", "page": page + 1, "active": False})
    else:
        meta_links.append({"url": None, "label": "Next &raquo;", "page": None, "active": False})

    return {
        "data": items,
        "links": links,
        "meta": {
            "current_page": page,
            "from": (page - 1) * per_page + 1 if total else None,
            "last_page": last_page,
            "links": meta_links,
            "path": path,
            "per_page": per_page,
            "to": min(page * per_page, total) if total else None,
            "total": total,
        },
    }


def _page_window(page: int, last_page: int):
    if last_page <= 12:
        return list(range(1, last_page + 1))
    if page <= 7:
        return list(range(1, 11)) + [None, last_page - 1, last_page]
    if page > last_page - 7:
        return [1, 2, None] + list(range(last_page - 9, last_page + 1))
    return [1, 2, None] + list(range(page - 4, page + 5)) + [None, last_page - 1, last_page]


def paginator_props(total: int, page: int, per_page: int, data: list[Any], path: str | None = None):
    last_page = max(1, ceil(total / per_page)) if total else 1
    page = min(max(page, 1), last_page)
    path = path or request.base_url
    return {
        "current_page": page,
        "data": data,
        "first_page_url": f"{path}?page=1",
        "from": (page - 1) * per_page + 1 if total else None,
        "last_page": last_page,
        "last_page_url": f"{path}?page={last_page}",
        "links": [],
        "next_page_url": f"{path}?page={page + 1}" if page < last_page else None,
        "path": path,
        "per_page": per_page,
        "prev_page_url": f"{path}?page={page - 1}" if page > 1 else None,
        "to": min(page * per_page, total) if total else None,
        "total": total,
    }


def validation_error(errors: dict[str, list[str]], message: str | None = None):
    first = next((messages[0] for messages in errors.values() if messages), "Data yang diberikan tidak valid.")
    return jsonify({"message": message or first, "errors": errors}), 422


def message_response(message: str, status: int = 200):
    return jsonify({"message": message}), status


def current_year():
    return utcnow().year
