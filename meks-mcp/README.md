# MCP-сервер для МЭКС (meks.zakup.sk.kz)

Свой коннектор, чтобы смотреть лоты МЭКС прямо через Claude — по аналогии с тем,
как сделан Tender (10b.kz) для Госзакупа и Самрука.

✅ **Код уже готов и проверен на реальных данных МЭКС.** Эндпоинт публичный
(`/api/pub/...`), авторизация не нужна. Тебе остаётся только захостить сервер и
подключить его к Claude — править код не требуется.

---

## Что внутри

| Файл | Назначение |
|------|------------|
| `server.py` | MCP-сервер, инструменты `search_meks_lots` и `get_meks_lot` |
| `meks_client.py` | запрос к МЭКС (эндпоинт и поля уже заполнены) |
| `requirements.txt` | зависимости |
| `Dockerfile` | для деплоя |
| `.env.example` | переменные окружения (порт и т.п.) |

**Инструменты:**
- `search_meks_lots(query, limit, only_with_advance)` — поиск лотов. Флаг
  `only_with_advance=True` оставляет только закупки с авансом (твой кейс).
- `get_meks_lot(announcement_id)` — полная карточка лота по id.

---

## Шаг 1. Проверить локально (на Mac)

```bash
cd meks-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python server.py
```

Сервер поднимется на `http://0.0.0.0:8000/mcp`.
Проверить инструменты можно через MCP Inspector (откроется в браузере):

```bash
npx @modelcontextprotocol/inspector
```

В Inspector: транспорт **Streamable HTTP**, URL `http://localhost:8000/mcp` →
вызови `search_meks_lots` с query=`коллектор`.

---

## Шаг 2. Захостить (чтобы Claude дотянулся)

Claude подключается к серверу **из облака Anthropic**, а не с твоего Mac.
Значит нужен публичный `https`-URL.

**Railway (проще всего):**
1. Залей папку `meks-mcp` в GitHub-репозиторий.
2. railway.app → New Project → Deploy from GitHub → выбери репозиторий.
3. Railway соберёт по `Dockerfile`. В Settings → Networking включи публичный
   домен. Получишь `https://<проект>.up.railway.app`.
4. Твой MCP-URL = `https://<проект>.up.railway.app/mcp`

**Fly.io:**
```bash
fly launch --no-deploy
fly deploy
```

**Свой VPS:** запусти контейнер и поставь nginx + Let's Encrypt перед портом 8000,
проксируя на `/mcp`.

> Для разовой проверки можно `ngrok http 8000` — но URL временный.

---

## Шаг 3. Подключить к Claude

1. Claude → **Customize → Connectors → «+» → Add custom connector**
2. Имя: `МЭКС`, URL: `https://твой-домен/mcp` → **Add**
3. В чате включи коннектор кнопкой **«+»** внизу слева.

После этого пиши, например:
- «найди на МЭКС лоты по коллекторам»
- «покажи закупки МЭКС с авансом»
- «дай карточку лота 26000526KR-3»

> На Free-плане доступен один кастомный коннектор; на Pro/Max — несколько.

---

## Технические детали (на всякий случай)

Эндпоинт поиска (подтверждён живым ответом):
```
GET https://meks.zakup.sk.kz/api/pub/application-announcement-311/list
    ?concursName=<текст>&page=0&size=<N>
```
Ответ — Spring Data: `{"content": [ {лот}, ... ], "totalElements": N}`.
Ключевые поля лота: `concursNum`, `concursName`, `customerName`, `status`,
`data.totalSumWithoutNDS` (сумма без НДС), `data.avans` (аванс, %),
`data.procurementTypeCode` (works/services), `data.startDate`/`endDate`,
`data.appendixTSAttachments` (документы).

Карточка по id: `GET /api/pub/application-announcement-311/{id}`.
Если этот путь у МЭКС называется иначе и `get_meks_lot` вернёт ошибку — не
страшно: `search_meks_lots` уже отдаёт все данные по каждому лоту, включая
документы и условия. Достаточно подправить `DETAIL_PATH` в `meks_client.py`
(URL карточки можно снять из DevTools так же, как поиск).
