<div align="center">

# 📦 RuStore Mirror API

**Search, discover and download APK files from RuStore — without registration or an Android device.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=flat-square&logo=fastapi&logoColor=white)
![httpx](https://img.shields.io/badge/httpx-Async-7#7b7b7b?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

**Русская версия / Russian version:** [README.md](README.md)

</div>

---

## Features

- 🔍 **App search** by name or package name
- ✨ **Autocomplete** suggestions while typing (`suggest`)
- 📄 **Rich app details:** description, rating, version, size, screenshots, changelog
- ⬇️ **Direct APK link** from RuStore CDN with a single request
- 🖥️ **Built-in web UI** available at `/`
- 📚 **Interactive API docs** (Swagger `/docs`, ReDoc `/redoc`)
- 🔒 **No tokens, no auth** — works out of the box

## How it works

The server acts as a lightweight proxy layer over RuStore's public API (`backapi.rustore.ru`).
Just provide an app's `packageName` and you get rich data or a direct APK link.

```
search / app info ──▶ our server ──▶ backapi.rustore.ru
APK download ◀── RuStore CDN ◀── our download link
```

## Quick start

### 1. Installation

```bash
git clone https://github.com/<your-user>/rustore-apk-mirror
cd rustore-apk-mirror
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run

```bash
python server.py
```

| What | URL |
|---|---|
| Web UI | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

## API

### `GET /api/search`

Search apps by query.

| Param | Type | Default | Description |
|---|---|---|---|
| `q` | string | — | Search query (required) |
| `page` | int | `0` | Page number |
| `page_size` | int | `20` | Page size (1–50) |

```bash
curl "http://localhost:8000/api/search?q=telegram&page_size=5"
```

```json
{
  "apps": [
    {
      "packageName": "org.telegram.messenger",
      "appName": "Telegram",
      "iconUrl": "https://...",
      "averageUserRating": 4.6,
      "totalRatings": 98765,
      "roundedDownloadsText": "500M+",
      "shortDescription": "..."
    }
  ],
  "total": 17,
  "page": 0,
  "total_pages": 2
}
```

### `GET /api/suggest`

Autocomplete suggestions while typing.

| Param | Type | Description |
|---|---|---|
| `q` | string | Partial query (required) |

```bash
curl "http://localhost:8000/api/suggest?q=tele"
```

```json
{ "suggestions": [ { "text": "Telegram", "packageName": "org.telegram.messenger" } ] }
```

### `GET /api/app/{packageName}`

Full app information: description, rating, versions, screenshots.

```bash
curl "http://localhost:8000/api/app/org.telegram.messenger"
```

Returns: `appName`, `companyName`, `fullDescription`, `iconUrl`, `versionName`, `versionCode`, `size`, `averageRating`, `downloadsText`, `screenshots`, `category`, `changelog`, `updateDate`, `price`.

### `GET /api/download-url/{packageName}`

Get the direct APK URL (no download performed).

```bash
curl "http://localhost:8000/api/download-url/org.telegram.messenger"
```

```json
{
  "url": "https://dellstore...apk",
  "packageName": "org.telegram.messenger",
  "appName": "Telegram",
  "versionName": "10.0.0"
}
```

### `GET /api/download/{packageName}`

Redirect to the direct APK download URL (browser starts the download).

```
http://localhost:8000/api/download/org.telegram.messenger
```

## Project layout

```
rustore-apk-mirror/
├── server.py           # FastAPI application (API + web UI)
├── requirements.txt    # Dependencies
└── README.md           # Documentation
```

## FAQ

**Do I need an Android device or OAuth?**
No. The service only uses RuStore's public API — no cookies, JWT or OAuth are required.

**Which APK version is returned?**
`GET /api/download/{package}` always returns the current version served by RuStore's `download-link` endpoint.

**Why can't I get a link sometimes?**
Some apps are not available for direct download (regional restrictions, etc.). The API then returns error `502`.

## ⚠️ Disclaimer

This project is an unofficial wrapper around RuStore's public API. It is not affiliated with RuStore / VK and claims no ownership over any content in the catalog. Download apps only in accordance with their licenses and your local laws. The authors are not responsible for how this tool is used.

---

<div align="center">

## License

Distributed under the [MIT](LICENSE) license.

</div>