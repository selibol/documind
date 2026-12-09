# DocuMind

DocuMind, PDF belgelerinden metin çıkarıp kullanıcıların bu belgeler üzerinde soru sorabileceği bir öğrenme projesidir. Proje, RAG (Retrieval-Augmented Generation) mimarisini temel kavramlardan başlayarak modüler biçimde geliştirmeyi hedefler.

## Mevcut özellikler

- FastAPI backend’de kök (`GET /`) ve sağlık (`GET /health`) uçları bulunur.
- PDF yükleme endpoint’i dosyayı doğrular ve sayfa sayfa metin çıkarır.
- React frontend’de kontrol paneli, belge yükleme ve sohbet ekranları vardır.
- Belgeler ekranı PDF yükleme endpoint’ine bağlıdır ve çıkarılan sayfa metinlerini gösterir.

PDF’ler kalıcı olarak saklanmaz. Maksimum dosya boyutu 10 MB, maksimum sayfa sayısı 100’dür. Şifreli PDF’ler desteklenmez. Görüntü tabanlı taranmış belgeler için OCR yoktur; metin katmanı olmayan sayfalarda boş metin dönebilir.

Kontrol panelindeki istatistikler ve Sohbet ekranındaki konuşma demo verisidir. Sohbet henüz backend’e, bir LLM’e veya RAG akışına bağlı değildir. Metin bölme, embedding üretimi, vektör arama ve kaynak göstererek yanıt oluşturma henüz uygulanmamıştır.

## Teknolojiler

### Backend

- Python 3.11
- FastAPI ve Uvicorn
- PyMuPDF — PDF sayfalarından metin çıkarma
- Pydantic — API yanıt modelleri
- pytest ve HTTPX — testler
- `python-multipart` — `multipart/form-data` dosya yüklemeleri

### Frontend

- React ve TypeScript
- Vite
- Ant Design
- Axios
- React Router

## Gereksinimler

- Python 3.11
- Node.js 20.19+ veya 22.12+ ve npm (Vite 8 gereksinimi)
- Windows’ta Git Bash kullanılabilir

## Kurulum

Komutları proje kök dizininden başlatın. Git Bash örneği:

```bash
cd /c/Users/Asus/Desktop/documind
```

### Backend ortamı

Sanal ortamı ilk kez oluşturun ve etkinleştirip bağımlılıkları kurun:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

Sanal ortam zaten varsa yalnızca etkinleştirme ve bağımlılık kurulum adımlarını uygulayın.

### Frontend ortamı

Başka bir terminalde frontend klasörüne gidin. `.env.example` dosyasını `.env` olarak kopyalayın ve kilit dosyasına göre bağımlılıkları kurun:

```bash
cd /c/Users/Asus/Desktop/documind/frontend
cp .env.example .env
npm ci
```

`frontend/.env` içindeki `VITE_API_BASE_URL`, FastAPI backend adresini belirler. Varsayılan değer `http://127.0.0.1:8000`’dir. Bu değişken `VITE_` öneki nedeniyle frontend derlemesine dahil edilir; buraya gizli anahtar koymayın.

## Uygulamayı çalıştırma

Backend’i proje kök dizininde, sanal ortam etkin halde başlatın:

```bash
python -m uvicorn backend.app.main:app --reload
```

Frontend’i ikinci terminalde `frontend/` klasöründen başlatın:

```bash
npm run dev
```

Frontend `http://127.0.0.1:5173` adresinde, backend `http://127.0.0.1:8000` adresinde çalışır. Backend geliştirme sırasında yalnızca `http://127.0.0.1:5173` frontend origin’ine CORS izni verir. API’nin etkileşimli belgeleri `http://127.0.0.1:8000/docs` adresindedir.

## API

### PDF metni çıkarma

```http
POST /api/v1/documents/extract
Content-Type: multipart/form-data
```

Form alanı:

- `file`: PDF dosyası

Git Bash/curl örneği:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/documents/extract \
  -F "file=@example.pdf;type=application/pdf"
```

Başarılı yanıt:

```json
{
  "filename": "example.pdf",
  "page_count": 2,
  "pages": [
    {
      "page_number": 1,
      "text": "Extracted text from page one"
    },
    {
      "page_number": 2,
      "text": "Extracted text from page two"
    }
  ]
}
```

Sayfa numaraları 1’den başlar. Dosya boyutu sınırı aşılırsa `413`; boş, geçersiz, şifreli veya 100 sayfadan uzun PDF yüklenirse `400` döner. Dosya alanı eksik olduğunda FastAPI `422` döndürür.

## Test ve production build

Backend testlerini proje kök dizininde ve sanal ortam etkin halde çalıştırın:

```bash
python -m pytest
```

Frontend için `frontend/` klasöründen:

```bash
npm run build
```

## Kod yapısı

```text
backend/
  app/
    api/routes/       # HTTP endpoint’leri ve HTTP hata eşlemesi
    schemas/          # Pydantic istek/yanıt modelleri
    services/         # FastAPI’den bağımsız PDF işleme
  tests/              # API ve servis testleri
frontend/
  src/
    layout/           # Ortak uygulama yerleşimi
    lib/              # Axios istemcisi ve API servis fonksiyonları
    pages/            # Dashboard, Belgeler ve Sohbet sayfaları
```

Router HTTP isteklerini ve yanıtlarını yönetir; PDF servisi belgeyi açma ve sayfa metinlerini çıkarma işini yapar. Böylece PDF işleme FastAPI’den bağımsız test edilebilir ve HTTP katmanından ayrı kalır.
