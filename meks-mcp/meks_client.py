"""
Клиент к МЭКС (meks.zakup.sk.kz).

Эндпоинт публичный (/api/pub/...), авторизация НЕ требуется.
Структура запроса и ответа подтверждена живым ответом сайта — заглушек нет.

Поиск лотов:  GET /api/pub/application-announcement-311/list
Параметры:    concursName (текст поиска), page, size
Ответ:        {"content": [ {лот}, ... ], "totalElements": N, ...}  (Spring Data)
"""

import os
import httpx

BASE_URL = os.getenv("MEKS_BASE_URL", "https://meks.zakup.sk.kz")
SEARCH_PATH = "/api/pub/application-announcement-311/list"
DETAIL_PATH = "/api/pub/application-announcement-311/{id}"  # по UUID лота

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36",
    "Referer": f"{BASE_URL}/board",
}

# Расшифровка статусов закупки
STATUS_RU = {
    "ACCEPTING_APPLICATIONS": "Приём заявок",
    "UNDER_CONSIDERATION_BY_QUALIFYING_BODY": "На рассмотрении квалиф. органом",
    "COMPETITION_COMPLETED": "Конкурс завершён",
    "CANCELLED": "Отменён",
    "DRAFT": "Черновик",
    "PUBLISHED": "Опубликован",
}
TYPE_RU = {"works": "Работы", "services": "Услуги", "goods": "Товары"}


def _num(v):
    """Безопасно приводит к float (в ответе суммы приходят как 5.9E8 и т.п.)."""
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _parse_lot(raw: dict) -> dict:
    data = raw.get("data") or {}
    avans = _num(data.get("avans"))
    return {
        "id": raw.get("id"),
        "number": raw.get("concursNum"),
        "name": (raw.get("concursName") or "").strip(),
        "customer": raw.get("customerName"),
        "customer_bin": raw.get("customerBin"),
        "status": STATUS_RU.get(raw.get("status"), raw.get("status")),
        "type": TYPE_RU.get(data.get("procurementTypeCode"), data.get("procurementTypeCode")),
        "subject": data.get("enstruName"),
        "total_sum": _num(data.get("totalSumWithoutNDS")),  # сумма закупки без НДС
        "margin_cost": _num(data.get("marginCost")),         # предельная стоимость
        "avans_percent": avans,                              # аванс, %
        "local_content": _num(data.get("shareLocalContent")),
        "warranty_months": data.get("warrantyPeriod"),
        "start_date": data.get("startDate"),
        "end_date": data.get("endDate"),
        "docs": [
            {"filename": a.get("filename"), "id": a.get("id")}
            for a in (data.get("appendixTSAttachments") or [])
        ],
        "url": f"{BASE_URL}/board",  # карточка открывается на доске закупок по номеру
    }


async def search_lots(query: str = "", limit: int = 20,
                      only_with_advance: bool = False) -> list[dict]:
    """Поиск лотов на МЭКС.
    query — текст (ищется в наименовании закупки).
    only_with_advance — оставить только лоты с авансом (>0%)."""
    params = {"concursName": query, "page": 0, "size": max(limit, 50 if only_with_advance else limit)}
    async with httpx.AsyncClient(timeout=30, headers=HEADERS) as client:
        resp = await client.get(f"{BASE_URL}{SEARCH_PATH}", params=params)
        resp.raise_for_status()
        data = resp.json()

    items = data.get("content", data if isinstance(data, list) else [])
    lots = [_parse_lot(x) for x in items]
    if only_with_advance:
        lots = [l for l in lots if (l["avans_percent"] or 0) > 0]
    return lots[:limit]


async def get_lot(announcement_id: str) -> dict:
    """Полная карточка лота по UUID (поле id из результатов поиска)."""
    async with httpx.AsyncClient(timeout=30, headers=HEADERS) as client:
        resp = await client.get(f"{BASE_URL}{DETAIL_PATH.format(id=announcement_id)}")
        resp.raise_for_status()
        return resp.json()
