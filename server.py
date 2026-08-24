#!/usr/bin/env python3
"""
RuStore Mirror — красивый сайт для поиска и скачивания APK из RuStore.
FastAPI backend + встроенный фронтенд.
"""

import asyncio
import re
from pathlib import Path

import httpx
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# ── Конфигурация ──────────────────────────────────────────────
BASE_URL = "https://backapi.rustore.ru"
API_HEADERS = {
    "ruStoreVerCode": "1105002",
    "User-Agent": "okhttp/4.9.3",
}
STATIC_DIR = Path(__file__).parent / "static"
TEMPLATE_DIR = Path(__file__).parent / "templates"
STATIC_DIR.mkdir(exist_ok=True)
TEMPLATE_DIR.mkdir(exist_ok=True)

# ── FastAPI приложение ─────────────────────────────────────────
app = FastAPI(
    title="RuStore Mirror API",
    description="Поиск, информация и скачивание APK из RuStore",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Статические файлы
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ── HTTP клиент ────────────────────────────────────────────────
client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)


# ── Вспомогательные функции ────────────────────────────────────
def _extract_category(categories):
    """Безопасно извлекает название категории (может быть строкой или dict)."""
    if not categories or not isinstance(categories, list):
        return None
    first = categories[0]
    if isinstance(first, dict):
        return first.get("name")
    return first  # строка типа "foodAndDrink"


def extract_package_name(url_or_pkg: str) -> str:
    """Извлекает packageName из ссылки или возвращает как есть."""
    if url_or_pkg.startswith("http"):
        parts = url_or_pkg.rstrip("/").split("/")
        return parts[-1]
    return url_or_pkg


# ── API Эндпоинты ──────────────────────────────────────────────

@app.get("/api/search")
async def search_apps(
    q: str = Query(..., min_length=1, description="Поисковый запрос"),
    page: int = Query(0, ge=0),
    page_size: int = Query(20, ge=1, le=50),
):
    """
    Поиск приложений в RuStore.
    Возвращает список приложений с иконками, названиями, рейтингом.
    """
    try:
        resp = await client.get(
            f"{BASE_URL}/applicationData/apps",
            params={"query": q, "pageNumber": page, "pageSize": page_size},
            headers=API_HEADERS,
        )
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != "OK":
            raise HTTPException(status_code=502, detail=data.get("message", "Ошибка API RuStore"))

        body = data.get("body", {})
        return {
            "apps": body.get("content", []),
            "total": body.get("totalElements", 0),
            "page": body.get("pageNumber", 0),
            "total_pages": body.get("totalPages", 0),
        }
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Ошибка связи с RuStore: {e}")


@app.get("/api/suggest")
async def suggest(q: str = Query(..., min_length=1, description="Частичный запрос для автодополнения")):
    """
    Автодополнение поиска — быстрые подсказки при вводе.
    """
    try:
        resp = await client.get(
            f"{BASE_URL}/search/suggest",
            params={"query": q},
            headers=API_HEADERS,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != "OK":
            return {"suggestions": []}
        return {"suggestions": data.get("body", {}).get("suggests", [])}
    except Exception:
        return {"suggestions": []}


@app.get("/api/app/{package_name}")
async def app_info(package_name: str):
    """
    Полная информация о приложении: описание, рейтинг, версия, иконка, скриншоты, история версий.
    """
    pkg = extract_package_name(package_name)
    try:
        # Информация о приложении
        resp = await client.get(
            f"{BASE_URL}/applicationData/overallInfo/{pkg}",
            headers=API_HEADERS,
        )
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != "OK":
            raise HTTPException(status_code=404, detail="Приложение не найдено")

        body = data.get("body", {})

        # История изменений (what's new)
        app_id = body.get("appId")
        changelog = []
        if app_id:
            try:
                cl_resp = await client.get(
                    f"{BASE_URL}/applicationData/allAppVersionWhatsNew/{app_id}",
                    headers=API_HEADERS,
                )
                cl_data = cl_resp.json()
                if cl_data.get("code") == "OK":
                    changelog = cl_data.get("body", {}).get("content", [])
            except Exception:
                pass

        return {
            "appId": body.get("appId"),
            "packageName": body.get("packageName", pkg),
            "appName": body.get("appName"),
            "companyName": body.get("companyName"),
            "shortDescription": body.get("shortDescription"),
            "fullDescription": body.get("fullDescription"),
            "iconUrl": body.get("iconUrl"),
            "versionName": body.get("versionName"),
            "versionCode": body.get("versionCode"),
            "minSdkVersion": body.get("minSdkVersion"),
            "size": body.get("fileSize"),
            "averageRating": body.get("rating", {}).get("average") if isinstance(body.get("rating"), dict) else body.get("rating"),
            "totalRatings": body.get("rating", {}).get("votes") if isinstance(body.get("rating"), dict) else body.get("totalRatings", body.get("downloads")),
            "downloadsText": body.get("roundedDownloadsText"),
            "screenshots": body.get("screenshotUrls") or body.get("screenshots") or body.get("fileUrls") or [],
            "category": body.get("categoryName") or _extract_category(body.get("categories")),
            "changelog": changelog,
            "updateDate": body.get("appVerUpdatedAt") or body.get("updateDate") or body.get("updatedAt"),
            "price": body.get("price"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Ошибка: {e}")


@app.get("/api/download-url/{package_name}")
async def get_download_url(package_name: str):
    """
    Возвращает прямую ссылку на скачивание APK.
    """
    pkg = extract_package_name(package_name)
    try:
        # Шаг 1: получаем appId
        resp = await client.get(
            f"{BASE_URL}/applicationData/overallInfo/{pkg}",
            headers=API_HEADERS,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != "OK":
            raise HTTPException(status_code=404, detail="Приложение не найдено")

        app_id = data["body"]["appId"]

        # Шаг 2: получаем ссылку (пробуем v2, затем v1)
        url = f"{BASE_URL}/applicationData/v2/download-link"
        payload = {
            "appId": app_id,
            "firstInstall": True,
            "screenDensity": 320,
            "sdkVersion": 33,
            "withoutSplits": False,
            "supportedAbis": ["arm64-v8a", "armeabi-v7a"],
        }
        dl_resp = await client.post(
            url,
            headers={**API_HEADERS, "Content-Type": "application/json"},
            json=payload,
        )
        dl_data = dl_resp.json()

        if dl_data.get("code") != "OK":
            # Пробуем v1
            dl_resp = await client.post(
                f"{BASE_URL}/applicationData/download-link",
                headers={**API_HEADERS, "Content-Type": "application/json"},
                json={"appId": app_id, "firstInstall": True},
            )
            dl_data = dl_resp.json()
            if dl_data.get("code") != "OK":
                raise HTTPException(status_code=502, detail="Не удалось получить ссылку на скачивание")
            apk_url = dl_data["body"].get("apkUrl")
        else:
            urls = dl_data["body"].get("downloadUrls", [])
            apk_url = urls[0]["url"] if urls else dl_data["body"].get("apkUrl")

        if not apk_url:
            raise HTTPException(status_code=502, detail="Ссылка на APK не найдена")

        return {
            "url": apk_url,
            "packageName": pkg,
            "appName": data["body"].get("appName"),
            "versionName": data["body"].get("versionName"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Ошибка: {e}")


@app.get("/api/download/{package_name}")
async def download_apk(package_name: str):
    """
    Редирект на прямую ссылку скачивания APK с CDN RuStore.
    """
    pkg = extract_package_name(package_name)
    dl_info = await get_download_url(pkg)
    apk_url = dl_info["url"]
    safe_name = re.sub(r"[^\w\-.]", "_", pkg)
    filename = f"{safe_name}_{dl_info['versionName']}.apk"

    return RedirectResponse(
        url=apk_url,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


# ── Фронтенд ───────────────────────────────────────────────────

HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>RuStore Mirror — скачай любое APK</title>
    <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>📦</text></svg>">
    <style>
        :root {
            --bg: #0a0a1a;
            --surface: #12122a;
            --card: #1a1a35;
            --card-hover: #222248;
            --primary: #6c5ce7;
            --primary-glow: #a78bfa;
            --text: #e8e8f0;
            --text-dim: #8888aa;
            --radius: 16px;
            --radius-sm: 10px;
            --transition: 0.25s cubic-bezier(0.4, 0, 0.2, 1);
        }

        * { margin: 0; padding: 0; box-sizing: border-box; }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
            background: var(--bg);
            color: var(--text);
            min-height: 100vh;
            overflow-x: hidden;
        }

        /* Фоновые градиенты */
        body::before {
            content: '';
            position: fixed;
            top: -50%;
            left: -50%;
            width: 200%;
            height: 200%;
            background:
                radial-gradient(ellipse at 20% 20%, rgba(108,92,231,0.08) 0%, transparent 50%),
                radial-gradient(ellipse at 80% 80%, rgba(167,139,250,0.06) 0%, transparent 50%),
                radial-gradient(ellipse at 50% 0%, rgba(108,92,231,0.04) 0%, transparent 40%);
            pointer-events: none;
            z-index: 0;
        }

        .container {
            position: relative;
            z-index: 1;
            max-width: 1200px;
            margin: 0 auto;
            padding: 0 24px;
        }

        /* ─── Шапка ─── */
        header {
            padding: 20px 0;
            display: flex;
            align-items: center;
            gap: 12px;
        }
        header .logo {
            font-size: 1.4rem;
            font-weight: 700;
            background: linear-gradient(135deg, var(--primary), var(--primary-glow));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            letter-spacing: -0.5px;
        }
        header nav { margin-left: auto; display: flex; gap: 16px; }
        header nav a {
            color: var(--text-dim);
            text-decoration: none;
            font-size: 0.9rem;
            transition: var(--transition);
        }
        header nav a:hover { color: var(--text); }

        /* ─── Главный поиск ─── */
        .hero {
            text-align: center;
            padding: 80px 0 40px;
            transition: padding 0.4s ease;
        }
        .hero.compact { padding: 20px 0; }
        .hero h1 {
            font-size: clamp(2rem, 5vw, 3.4rem);
            font-weight: 800;
            letter-spacing: -1.5px;
            margin-bottom: 12px;
            transition: all 0.4s ease;
        }
        .hero.compact h1 { font-size: 1.4rem; margin-bottom: 0; opacity: 0; height: 0; overflow: hidden; }
        .hero .subtitle {
            color: var(--text-dim);
            font-size: 1.1rem;
            margin-bottom: 36px;
            transition: all 0.4s ease;
        }
        .hero.compact .subtitle { opacity: 0; height: 0; overflow: hidden; margin-bottom: 0; }

        .search-wrapper {
            position: relative;
            max-width: 680px;
            margin: 0 auto;
        }
        .search-box {
            width: 100%;
            padding: 18px 56px 18px 24px;
            font-size: 1.15rem;
            background: var(--surface);
            border: 2px solid rgba(108,92,231,0.25);
            border-radius: 50px;
            color: var(--text);
            outline: none;
            transition: var(--transition);
            box-shadow: 0 4px 30px rgba(108,92,231,0.1);
        }
        .search-box:focus {
            border-color: var(--primary);
            box-shadow: 0 4px 40px rgba(108,92,231,0.25), 0 0 0 1px var(--primary);
        }
        .search-box::placeholder { color: var(--text-dim); }
        .search-icon {
            position: absolute;
            right: 20px;
            top: 50%;
            transform: translateY(-50%);
            font-size: 1.4rem;
            pointer-events: none;
            transition: var(--transition);
        }
        .search-box:focus + .search-icon { transform: translateY(-50%) scale(1.1); }

        /* Подсказки (suggestions) */
        .suggestions {
            position: absolute;
            top: 62px;
            left: 0;
            right: 0;
            background: var(--surface);
            border: 1px solid rgba(108,92,231,0.15);
            border-radius: var(--radius-sm);
            overflow: hidden;
            box-shadow: 0 8px 30px rgba(0,0,0,0.5);
            z-index: 100;
            display: none;
        }
        .suggestions.active { display: block; }
        .suggestions .item {
            padding: 14px 20px;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 12px;
            transition: var(--transition);
            border-bottom: 1px solid rgba(255,255,255,0.03);
        }
        .suggestions .item:hover { background: var(--card-hover); }
        .suggestions .item .s-icon {
            width: 32px; height: 32px;
            border-radius: 8px;
            object-fit: cover;
        }
        .suggestions .item .s-name { font-weight: 500; }
        .suggestions .item .s-pkg { color: var(--text-dim); font-size: 0.8rem; margin-left: auto; }

        /* ─── Сетка результатов ─── */
        .results {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 20px;
            padding: 20px 0 60px;
        }
        .app-card {
            background: var(--card);
            border-radius: var(--radius);
            padding: 24px;
            cursor: pointer;
            transition: var(--transition);
            border: 1px solid transparent;
            position: relative;
            overflow: hidden;
        }
        .app-card:hover {
            background: var(--card-hover);
            border-color: rgba(108,92,231,0.2);
            transform: translateY(-3px);
            box-shadow: 0 12px 40px rgba(0,0,0,0.4);
        }
        .app-card .card-header {
            display: flex;
            align-items: center;
            gap: 16px;
            margin-bottom: 12px;
        }
        .app-card .app-icon {
            width: 56px; height: 56px;
            border-radius: 14px;
            object-fit: cover;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        }
        .app-card .app-name {
            font-weight: 700;
            font-size: 1rem;
            line-height: 1.2;
        }
        .app-card .app-company {
            font-size: 0.8rem;
            color: var(--text-dim);
        }
        .app-card .card-meta {
            display: flex;
            align-items: center;
            gap: 16px;
            font-size: 0.8rem;
            color: var(--text-dim);
            margin-top: 8px;
        }
        .app-card .rating {
            color: #fbbf24;
            font-weight: 600;
        }
        .app-card .card-desc {
            font-size: 0.85rem;
            color: var(--text-dim);
            margin-top: 8px;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }
        .app-card::after {
            content: '';
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 2px;
            background: linear-gradient(90deg, var(--primary), var(--primary-glow), var(--primary));
            opacity: 0;
            transition: var(--transition);
        }
        .app-card:hover::after { opacity: 1; }

        /* ─── Страница приложения (модалка) ─── */
        .modal-overlay {
            position: fixed;
            inset: 0;
            background: rgba(0,0,0,0.7);
            backdrop-filter: blur(8px);
            z-index: 200;
            display: none;
            align-items: center;
            justify-content: center;
            padding: 40px 20px;
        }
        .modal-overlay.active { display: flex; }
        .modal {
            background: var(--surface);
            border-radius: var(--radius);
            max-width: 700px;
            width: 100%;
            max-height: 85vh;
            overflow-y: auto;
            padding: 32px;
            position: relative;
            border: 1px solid rgba(108,92,231,0.15);
            box-shadow: 0 20px 60px rgba(0,0,0,0.6);
            animation: modalIn 0.3s ease;
        }
        @keyframes modalIn {
            from { opacity: 0; transform: translateY(30px) scale(0.96); }
            to { opacity: 1; transform: translateY(0) scale(1); }
        }
        .modal .close-btn {
            position: absolute;
            top: 16px; right: 16px;
            width: 36px; height: 36px;
            border-radius: 50%;
            border: 1px solid rgba(255,255,255,0.1);
            background: var(--card);
            color: var(--text);
            cursor: pointer;
            font-size: 1.2rem;
            display: flex; align-items: center; justify-content: center;
            transition: var(--transition);
        }
        .modal .close-btn:hover { background: var(--card-hover); }

        .modal .detail-header {
            display: flex; gap: 20px; margin-bottom: 24px;
        }
        .modal .detail-icon {
            width: 88px; height: 88px;
            border-radius: 20px;
            object-fit: cover;
            box-shadow: 0 8px 24px rgba(0,0,0,0.4);
        }
        .modal .detail-info h2 { font-size: 1.5rem; font-weight: 700; }
        .modal .detail-info .company { color: var(--text-dim); margin: 4px 0; }
        .modal .detail-meta {
            display: flex; gap: 20px; flex-wrap: wrap;
            margin: 16px 0;
        }
        .modal .meta-chip {
            background: var(--card);
            padding: 8px 14px;
            border-radius: 20px;
            font-size: 0.85rem;
            display: flex; align-items: center; gap: 6px;
        }

        .modal .download-btn {
            display: inline-flex; align-items: center; gap: 10px;
            background: linear-gradient(135deg, var(--primary), #8b5cf6);
            color: white;
            border: none;
            padding: 14px 28px;
            border-radius: 50px;
            font-size: 1rem;
            font-weight: 600;
            cursor: pointer;
            transition: var(--transition);
            text-decoration: none;
            box-shadow: 0 4px 20px rgba(108,92,231,0.4);
        }
        .modal .download-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 30px rgba(108,92,231,0.6);
        }
        .modal .download-btn:active { transform: scale(0.97); }

        .modal .screenshots {
            display: flex; gap: 12px;
            overflow-x: auto;
            padding: 12px 0;
            margin: 20px 0;
        }
        .modal .screenshots img {
            height: 280px;
            border-radius: var(--radius-sm);
            box-shadow: 0 4px 16px rgba(0,0,0,0.3);
        }

        .modal .description {
            color: var(--text-dim);
            line-height: 1.7;
            margin: 20px 0;
            white-space: pre-line;
        }

        .modal .changelog {
            margin-top: 24px;
        }
        .modal .changelog h3 { margin-bottom: 12px; }
        .modal .cl-item {
            background: var(--card);
            padding: 16px;
            border-radius: var(--radius-sm);
            margin-bottom: 8px;
        }
        .modal .cl-version { font-weight: 600; color: var(--primary-glow); }

        /* ─── Состояния ─── */
        .loading {
            text-align: center;
            padding: 60px 20px;
            color: var(--text-dim);
        }
        .loading .spinner {
            width: 40px; height: 40px;
            border: 3px solid var(--card);
            border-top-color: var(--primary);
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 16px;
        }
        @keyframes spin { to { transform: rotate(360deg); } }

        .empty-state {
            text-align: center;
            padding: 80px 20px;
            color: var(--text-dim);
        }
        .empty-state .empty-icon { font-size: 4rem; margin-bottom: 16px; }

        .error-msg {
            background: rgba(239,68,68,0.1);
            border: 1px solid rgba(239,68,68,0.3);
            border-radius: var(--radius-sm);
            padding: 16px;
            color: #fca5a5;
            text-align: center;
            margin: 20px 0;
        }

        /* ─── Адаптив ─── */
        @media (max-width: 600px) {
            .hero { padding: 40px 0 24px; }
            .results { grid-template-columns: 1fr; padding: 12px 0 40px; }
            .modal { padding: 20px; }
            .modal .detail-header { flex-direction: column; align-items: center; text-align: center; }
            .modal .detail-meta { justify-content: center; }
        }

        /* Скроллбар */
        ::-webkit-scrollbar { width: 6px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: var(--text-dim); border-radius: 3px; }
    </style>
</head>
<body>
    <div class="container">
        <!-- Шапка -->
        <header>
            <span class="logo">📦 RuStore Mirror</span>
            <nav>
                <a href="#" onclick="resetPage()">Главная</a>
                <a href="/docs" target="_blank">API</a>
                <a href="/redoc" target="_blank">Документация</a>
            </nav>
        </header>

        <!-- Хиро-секция с поиском -->
        <div class="hero" id="hero">
            <h1>Скачай любое APK<br>из RuStore</h1>
            <p class="subtitle">Мгновенный поиск и скачивание приложений без регистрации</p>
            <div class="search-wrapper">
                <input
                    type="text"
                    class="search-box"
                    id="searchInput"
                    placeholder="Введи название приложения..."
                    autocomplete="off"
                >
                <span class="search-icon">🔍</span>
                <div class="suggestions" id="suggestions"></div>
            </div>
        </div>

        <!-- Результаты -->
        <div class="results" id="results"></div>

        <!-- Индикатор загрузки -->
        <div class="loading" id="loading" style="display:none">
            <div class="spinner"></div>
            <p>Ищем приложения...</p>
        </div>

        <!-- Пустое состояние -->
        <div class="empty-state" id="emptyState">
            <div class="empty-icon">📱</div>
            <p>Введи название приложения в поиске выше,<br>чтобы найти и скачать APK</p>
        </div>

        <!-- Сообщение об ошибке -->
        <div class="error-msg" id="errorMsg" style="display:none"></div>
    </div>

    <!-- Модальное окно приложения -->
    <div class="modal-overlay" id="modalOverlay">
        <div class="modal" id="modal">
            <button class="close-btn" onclick="closeModal()">✕</button>
            <div id="modalContent"></div>
        </div>
    </div>

    <script>
        const searchInput = document.getElementById('searchInput');
        const suggestions = document.getElementById('suggestions');
        const results = document.getElementById('results');
        const loading = document.getElementById('loading');
        const emptyState = document.getElementById('emptyState');
        const errorMsg = document.getElementById('errorMsg');
        const hero = document.getElementById('hero');
        const modalOverlay = document.getElementById('modalOverlay');
        const modalContent = document.getElementById('modalContent');

        let debounceTimer;
        let searchAbortController;

        // Дебаунс поиска
        searchInput.addEventListener('input', () => {
            clearTimeout(debounceTimer);
            const q = searchInput.value.trim();
            if (q.length >= 2) {
                debounceTimer = setTimeout(() => doSearch(q), 350);
                fetchSuggestions(q);
            } else if (q.length === 0) {
                resetPage();
            }
        });

        // Enter — сразу поиск
        searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                clearTimeout(debounceTimer);
                const q = searchInput.value.trim();
                if (q.length >= 2) {
                    hideSuggestions();
                    doSearch(q);
                }
            }
        });

        // Клик вне поиска — закрыть подсказки
        document.addEventListener('click', (e) => {
            if (!e.target.closest('.search-wrapper')) hideSuggestions();
        });

        async function fetchSuggestions(q) {
            try {
                const resp = await fetch(`/api/suggest?q=${encodeURIComponent(q)}`);
                const data = await resp.json();
                renderSuggestions(data.suggestions || []);
            } catch { hideSuggestions(); }
        }

        function renderSuggestions(items) {
            if (!items.length) { hideSuggestions(); return; }
            suggestions.innerHTML = items.slice(0, 6).map(item => `
                <div class="item" onclick="selectSuggestion('${escapeHtml(item.packageName || '')}', '${escapeHtml(item.text || item.packageName || '')}')">
                    ${item.iconUrl ? `<img class="s-icon" src="${escapeHtml(item.iconUrl)}" loading="lazy">` : '<span class="s-icon" style="background:var(--card)">📦</span>'}
                    <span class="s-name">${escapeHtml(item.text || item.appName || item.packageName)}</span>
                    <span class="s-pkg">${escapeHtml(item.packageName || '')}</span>
                </div>
            `).join('');
            suggestions.classList.add('active');
        }

        function hideSuggestions() { suggestions.classList.remove('active'); }

        function selectSuggestion(pkg, displayText) {
            hideSuggestions();
            searchInput.value = displayText || pkg;
            if (pkg) doSearch(pkg);
        }

        async function doSearch(q) {
            if (searchAbortController) searchAbortController.abort();
            searchAbortController = new AbortController();

            hero.classList.add('compact');
            emptyState.style.display = 'none';
            errorMsg.style.display = 'none';
            results.innerHTML = '';
            loading.style.display = 'block';

            try {
                const resp = await fetch(`/api/search?q=${encodeURIComponent(q)}&pageSize=30`, {
                    signal: searchAbortController.signal
                });
                const data = await resp.json();
                loading.style.display = 'none';

                if (data.apps && data.apps.length) {
                    renderResults(data.apps);
                } else {
                    results.innerHTML = '';
                    emptyState.innerHTML = `<div class="empty-icon">🔍</div><p>По запросу «${escapeHtml(q)}» ничего не найдено</p>`;
                    emptyState.style.display = 'block';
                }
            } catch (err) {
                if (err.name !== 'AbortError') {
                    loading.style.display = 'none';
                    errorMsg.textContent = 'Ошибка при поиске. Проверь интернет-соединение.';
                    errorMsg.style.display = 'block';
                }
            }
        }

        function renderResults(apps) {
            results.innerHTML = apps.map(app => `
                <div class="app-card" onclick="openApp('${escapeHtml(app.packageName)}')">
                    <div class="card-header">
                        <img class="app-icon" src="${escapeHtml(app.iconUrl || '')}" loading="lazy" onerror="this.style.display='none'">
                        <div>
                            <div class="app-name">${escapeHtml(app.appName)}</div>
                            <div class="app-company">${escapeHtml(app.shortDescription || '')}</div>
                        </div>
                    </div>
                    <div class="card-meta">
                        ${app.averageUserRating ? `<span class="rating">★ ${app.averageUserRating.toFixed(1)}</span>` : ''}
                        ${app.totalRatings ? `<span>${app.totalRatings.toLocaleString()} оценок</span>` : ''}
                        ${app.roundedDownloadsText ? `<span>↓ ${escapeHtml(app.roundedDownloadsText)}</span>` : ''}
                    </div>
                </div>
            `).join('');
            emptyState.style.display = 'none';
        }

        async function openApp(packageName) {
            modalContent.innerHTML = `<div class="loading"><div class="spinner"></div><p>Загружаю...</p></div>`;
            modalOverlay.classList.add('active');
            document.body.style.overflow = 'hidden';

            try {
                const resp = await fetch(`/api/app/${encodeURIComponent(packageName)}`);
                const app = await resp.json();
                if (resp.ok) renderAppDetail(app);
                else modalContent.innerHTML = `<div class="error-msg">${escapeHtml(app.detail || 'Ошибка')}</div>`;
            } catch {
                modalContent.innerHTML = '<div class="error-msg">Ошибка загрузки данных</div>';
            }
        }

        function renderAppDetail(app) {
            const screenshots = (app.screenshots || []).slice(0, 5);
            const changelog = (app.changelog || []).slice(0, 5);

            modalContent.innerHTML = `
                <div class="detail-header">
                    <img class="detail-icon" src="${escapeHtml(app.iconUrl || '')}" onerror="this.style.display='none'">
                    <div class="detail-info">
                        <h2>${escapeHtml(app.appName)}</h2>
                        <div class="company">${escapeHtml(app.companyName || '')}</div>
                    </div>
                </div>

                <div class="detail-meta">
                    ${app.averageRating ? `<div class="meta-chip">★ ${app.averageRating.toFixed(1)} (${(app.totalRatings||0).toLocaleString()})</div>` : ''}
                    ${app.versionName ? `<div class="meta-chip">🏷 ${escapeHtml(app.versionName)}</div>` : ''}
                    ${app.downloadsText ? `<div class="meta-chip">↓ ${escapeHtml(app.downloadsText)}</div>` : ''}
                    ${app.size ? `<div class="meta-chip">💾 ${formatSize(app.size)}</div>` : ''}
                    ${app.category ? `<div class="meta-chip">📂 ${escapeHtml(app.category)}</div>` : ''}
                    ${app.minSdkVersion ? `<div class="meta-chip">🤖 SDK ${app.minSdkVersion}+</div>` : ''}
                </div>

                <a href="/api/download/${escapeHtml(app.packageName)}" class="download-btn">
                    ⬇ Скачать APK (${escapeHtml(app.versionName || 'latest')})
                </a>

                ${screenshots.length ? `
                    <div class="screenshots">
                        ${screenshots.map(url => `<img src="${escapeHtml(url)}" loading="lazy" onerror="this.style.display='none'">`).join('')}
                    </div>
                ` : ''}

                ${app.fullDescription ? `<div class="description">${escapeHtml(app.fullDescription).replace(/\n/g, '<br>')}</div>` : ''}
                ${app.shortDescription && !app.fullDescription ? `<div class="description">${escapeHtml(app.shortDescription)}</div>` : ''}

                ${changelog.length ? `
                    <div class="changelog">
                        <h3>📋 История версий</h3>
                        ${changelog.map(cl => `
                            <div class="cl-item">
                                <div class="cl-version">v${escapeHtml(cl.versionName || cl.version || '?')}</div>
                                <div style="color:var(--text-dim);margin-top:4px;font-size:0.85rem">${escapeHtml(cl.description || cl.whatsNew || '').replace(/\n/g, '<br>')}</div>
                            </div>
                        `).join('')}
                    </div>
                ` : ''}
            `;
        }

        function closeModal() {
            modalOverlay.classList.remove('active');
            document.body.style.overflow = '';
        }

        modalOverlay.addEventListener('click', (e) => {
            if (e.target === modalOverlay) closeModal();
        });

        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') closeModal();
        });

        function resetPage() {
            hero.classList.remove('compact');
            results.innerHTML = '';
            loading.style.display = 'none';
            emptyState.innerHTML = `<div class="empty-icon">📱</div><p>Введи название приложения в поиске выше,<br>чтобы найти и скачать APK</p>`;
            emptyState.style.display = 'block';
            errorMsg.style.display = 'none';
            searchInput.value = '';
        }

        function formatSize(bytes) {
            if (!bytes) return '?';
            const n = parseInt(bytes);
            if (n > 1024 * 1024 * 1024) return (n / (1024*1024*1024)).toFixed(1) + ' GB';
            if (n > 1024 * 1024) return (n / (1024*1024)).toFixed(1) + ' MB';
            if (n > 1024) return (n / 1024).toFixed(1) + ' KB';
            return n + ' B';
        }

        function escapeHtml(str) {
            if (!str) return '';
            const div = document.createElement('div');
            div.textContent = str;
            return div.innerHTML;
        }

        // Фокус на поиск при загрузке
        searchInput.focus();
    </script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
async def index():
    """Главная страница сайта."""
    return HTML


# ── Запуск ─────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    banner = "=" * 55
    print(f"\n{banner}\n  RuStore Mirror - server started!\n  http://localhost:8000\n  http://localhost:8000/docs  - Swagger API docs\n  http://localhost:8000/redoc - ReDoc API docs\n{banner}\n")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
