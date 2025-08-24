# Crypto History Loader

Простой пример FastAPI приложения для загрузки исторических данных с CoinGecko или Poloniex в MongoDB и просмотра этих данных через веб-интерфейс.

## Возможности
- Загрузка исторических данных:
  - CoinGecko (цены; OHLC упрощены — все значения равны цене)
  - Poloniex (полные свечи OHLCV)
- Выбор источника, пары, интервала (для Poloniex), диапазона дат (ISO 8601)
- Хранение в MongoDB (коллекция `candles`)
- Просмотр с пагинацией и фильтрами (источник, пара, период)
- Конфигурация в `config/configuration.conf`
- Docker Compose (два сервиса: `mongo` и `app`)

## Структура
```
docker-compose.yml
Dockerfile
requirements.txt
config/configuration.conf
app/
  main.py
  fetchers.py
  db.py
  config_loader.py
  templates/
    base.html
    index.html
    data.html
```

## Быстрый старт
```bash
docker compose up --build
```
После запуска откройте http://localhost:8000

Запуск локально: uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

## Использование
1. На главной странице выберите:
   - Source: coingecko или poloniex
   - Pair: например BTC_USDT
   - Interval: для Poloniex (по умолчанию 5m)
   - Start / End: даты в формате ISO (например 2025-01-01T00:00:00)
2. Нажмите Load — данные загрузятся и вы будете перенаправлены на страницу /data.
3. На странице Data можно накладывать фильтры и переключать страницы.

## Ограничения / Упрощения
- Для CoinGecko OHLC сведены к точечной цене (market_chart/range не выдаёт свечи напрямую).
- Поддерживаются лишь указанные в конфиге пары и соответствующие CoinGecko ID. Stablecoin котировки (USDT/USDC/BUSD/DAI/TUSD/USDP/USDD) автоматически нормализуются к USD для CoinGecko (из-за ограничения `vs_currency`).
- Нет асинхронной фоновой очереди — загрузка выполняется синхронно (для небольших диапазонов это приемлемо).

## Настройка
Отредактируйте `config/configuration.conf` для изменения:
- Mongo URI / имя БД / коллекции
- Список разрешённых пар
- Mapping тикеров в CoinGecko ID
- Параметры пагинации

## Лицензия
MIT (пример кода, использовать на свой риск)
