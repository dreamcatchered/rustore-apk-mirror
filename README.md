<div align="center">

# 📦 RuStore Mirror API

**Быстрый поиск, информация и скачивание APK-файлов из RuStore — без регистрации и Android-устройства.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=flat-square&logo=fastapi&logoColor=white)
![httpx](https://img.shields.io/badge/httpx-Async-7#7b7b7b?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

**English below / English version:** [README.en.md](README.en.md)

</div>

---

## Особенности

- 🔍 **Поиск приложений** по названию и пакету (`packageName`)
- ✨ **Автодополнение** запроса (`suggest`)
- 📄 **Подробная информация:** описание, рейтинг, версия, размер, скриншоты, история версий
- ⬇️ **Прямая ссылка на APK** с CDN RuStore — одним запросом
- 🖥️ **Встроенный веб-интерфейс** на русском языке (доступен по адресу `/`)
- 📚 **Интерактивная документация** API (Swagger `/docs`, ReDoc `/redoc`)
- 🔒 **Никаких токенов и авторизации** — работает из коробки

## Как это работает

Сервер выступает лёгким прокси-слоем поверх публичного API RuStore (`backapi.rustore.ru`).
Достаточно указать `packageName` приложения — и вы получаете данные или прямую ссылку на APK.

```
поиск/приложение ──▶ наш сервер ──▶ backapi.rustore.ru
скачивание APK ◀── CDN RuStore ◀── наша ссылка на скачивание
```

## Быстрый старт

### 1. Установка

```bash
git clone https://github.com/<your-user>/rustore-apk-mirror
cd rustore-apk-mirror
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Запуск

```bash
python server.py
```

После запуска:

| Что | Адрес |
|---|---|
| Веб-интерфейс | http://localhost:8000 |
| Swagger API | http://localhost:8000/docs |
| ReDoc API | http://localhost:8000/redoc |

## API

### `GET /api/search`

Поиск приложений по запросу.

| Параметр | Тип | По умолчанию | Описание |
|---|---|---|---|
| `q` | string | — | Поисковый запрос (обязателен) |
| `page` | int | `0` | Номер страницы |
| `page_size` | int | `20` | Размер страницы (1–50) |

**Пример**

```bash
curl "http://localhost:8000/api/search?q=vk&page_size=5"
```

```json
{
  "apps": [
    {
      "packageName": "com.vk.vk",
      "appName": "ВКонтакте",
      "iconUrl": "https://...",
      "averageUserRating": 4.4,
      "totalRatings": 123456,
      "roundedDownloadsText": "1M+",
      "shortDescription": "..."
    }
  ],
  "total": 42,
  "page": 0,
  "total_pages": 3
}
```

### `GET /api/suggest`

Подсказки для автодополнения при вводе.

| Параметр | Тип | Описание |
|---|---|---|
| `q` | string | Частичный запрос (обязателен) |

**Пример**

```bash
curl "http://localhost:8000/api/suggest?q=теле"
```

```json
{ "suggestions": [ { "text": "Телеграм", "packageName": "org.telegram.messenger" } ] }
```

### `GET /api/app/{packageName}`

Подробная информация о приложении (описание, рейтинг, версии, скриншоты).

**Пример**

```bash
curl "http://localhost:8000/api/app/com.telegram.messenger"
```

Возвращает: `appName`, `companyName`, `fullDescription`, `iconUrl`, `versionName`, `versionCode`, `size`, `averageRating`, `downloadsText`, `screenshots`, `category`, `changelog`, `updateDate`, `price`.

### `GET /api/download-url/{packageName}`

Прямая ссылка на APK-файл (не скачивание, а URL).

**Пример**

```bash
curl "http://localhost:8000/api/download-url/com.telegram.messenger"
```

```json
{
  "url": "https://dellstore...apk",
  "packageName": "com.telegram.messenger",
  "appName": "Телеграм",
  "versionName": "10.0.0"
}
```

### `GET /api/download/{packageName}`

Редирект на прямую ссылку скачивания APK (браузер/клиент получает `.apk`).

**Пример** (в браузере начнётся скачивание)

```
http://localhost:8000/api/download/com.telegram.messenger
```

## Структура проекта

```
rustore-apk-mirror/
├── server.py           # FastAPI-приложение (API + веб-интерфейс)
├── requirements.txt    # Зависимости
└── README.md           # Документация (RU)
```

## FAQ

**Нужно ли Android-устройство или OAuth?**
Нет. Сервис использует только публичный API RuStore, никаких Cookie, JWT или OAuth.

**Откуда берётся версия APK?**
`GET /api/download/{package}` всегда возвращает актуальную версию, которую отдаёт RuStore по запросу `download-link`.

**Почему иногда нет ссылки?** Некоторые приложения недоступны для прямого скачивания (региональные ограничения и пр.). В этом случае API вернёт ошибку `502`.

## ⚠️ Дисклеймер

Данный проект является неофициальной обёрткой над публичным API RuStore. Он не связан с RuStore / VK и не претендует на владение какими-либо материалами, размещёнными в каталоге. Скачивайте приложения только в соответствии с лицензиями и законами вашей страны. Авторы проекта не несут ответственность за использование этого инструмента.

---

<div align="center">

## License

Проект распространяется под лицензией [MIT](LICENSE).

</div>