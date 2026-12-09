# DocuMind

DocuMind, PDF belgelerinden bilgi bulup soruları yanıtlamaya yönelik bir öğrenme projesidir. Amaç, RAG (Retrieval-Augmented Generation) iş akışını temel kavramlarından başlayarak modüler biçimde geliştirmektir.

## Mevcut durum

Şu an FastAPI uygulamasında iki temel uç vardır:

- `GET /` — uygulama karşılama mesajını ve çalışma durumunu döndürür.
- `GET /health` — basit sağlık durumunu döndürür.

PDF yükleme ve işleme, metin bölme, embedding üretimi, vektör arama ve LLM ile yanıt oluşturma henüz uygulanmamıştır.

## Teknolojiler

- Python 3.11
- FastAPI — HTTP API
- Uvicorn — ASGI geliştirme sunucusu
- pytest — test çatısı
- HTTPX — FastAPI `TestClient` için istemci bağımlılığı

## Windows ve Git Bash ile başlama

Komutları **proje kök dizininden** çalıştırın. Bu dizinde `backend/`, `README.md` ve `requirements.txt` bulunur. Git Bash'te örneğin:

```bash
cd /c/Users/Asus/Desktop/documind
```

Sanal ortamı ilk kez oluşturmak gerekiyorsa:

```bash
python -m venv .venv
```

Git Bash içinde sanal ortamı etkinleştirin ve proje bağımlılıklarını kurun:

```bash
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

## Testleri çalıştırma

Proje kök dizinindeyken:

```bash
python -m pytest
```

## Uygulamayı başlatma

Proje kök dizinindeyken geliştirme sunucusunu başlatın:

```bash
python -m uvicorn backend.app.main:app --reload
```

Varsayılan olarak uygulama `http://127.0.0.1:8000` adresinde açılır. API belgeleri `/docs` yolundadır.
