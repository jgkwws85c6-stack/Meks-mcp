"""
MCP-сервер для МЭКС (meks.zakup.sk.kz).
Даёт Claude инструменты поиска и просмотра лотов нацпроекта модернизации
энергетического и коммунального секторов.

Запуск локально:  python server.py
Транспорт:        Streamable HTTP, эндпоинт на /mcp
Для Claude сервер должен быть доступен по публичному https URL (см. README).
"""

import os
import json
from mcp.server.fastmcp import FastMCP
import meks_client

mcp = FastMCP(
    "meks-tenders",
    host=os.getenv("HOST", "0.0.0.0"),
    port=int(os.getenv("PORT", "8000")),
)


def _fmt_money(v):
    return f"{v:,.0f} тг".replace(",", " ") if isinstance(v, (int, float)) else "—"


def _fmt_date(s):
    return (s or "")[:10] or "—"


def _format_lot(l: dict) -> str:
    avans = l.get("avans_percent")
    avans_str = f"{avans:.0f}%" if avans else "нет"
    return (
        f"№{l.get('number','?')} | {l.get('name','?')}\n"
        f"   Заказчик: {l.get('customer','—')}\n"
        f"   Сумма (без НДС): {_fmt_money(l.get('total_sum'))} | "
        f"Аванс: {avans_str} | Тип: {l.get('type','—')}\n"
        f"   Статус: {l.get('status','—')} | "
        f"Приём заявок: {_fmt_date(l.get('start_date'))} → {_fmt_date(l.get('end_date'))}\n"
        f"   id: {l.get('id','—')}"
    )


@mcp.tool()
async def search_meks_lots(query: str = "", limit: int = 20,
                           only_with_advance: bool = False) -> str:
    """Поиск лотов на платформе МЭКС (meks.zakup.sk.kz) — нацпроект модернизации
    энергетического и коммунального секторов (водоснабжение, канализация, тепло- и
    электросети).

    query — ключевые слова для поиска по наименованию (например 'коллектор',
        'реконструкция водопровод', 'Лисаковск', 'КНС').
    limit — сколько лотов вернуть (по умолчанию 20).
    only_with_advance — если True, вернуть только закупки с авансом (предоплатой > 0%).

    Возвращает по каждому лоту: номер, наименование, заказчика, сумму без НДС,
    процент аванса, тип, статус, сроки приёма заявок и id для карточки."""
    try:
        lots = await meks_client.search_lots(query, limit, only_with_advance)
    except Exception as e:
        return f"Ошибка запроса к МЭКС: {e}"
    if not lots:
        return "Лоты не найдены."
    header = f"Найдено лотов: {len(lots)}" + (" (только с авансом)" if only_with_advance else "")
    return header + "\n\n" + "\n\n".join(_format_lot(l) for l in lots)


@mcp.tool()
async def get_meks_lot(announcement_id: str) -> str:
    """Полная карточка лота МЭКС по его id (UUID из результатов search_meks_lots):
    все условия, гарантии, флаги обеспечения, список приложенных документов
    (тех. спецификация, проект договора) с их id и именами файлов."""
    try:
        raw = await meks_client.get_lot(announcement_id)
    except Exception as e:
        return (f"Ошибка запроса к МЭКС: {e}\n"
                "Если эндпоинт карточки недоступен — используй search_meks_lots: "
                "список уже содержит полные данные по каждому лоту.")
    return json.dumps(raw, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
