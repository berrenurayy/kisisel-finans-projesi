# Teknik Rapor - Kisisel Finans Yonetimi Uygulamasi

## 1. Proje Ozeti
Bu uygulama, kullanici bazli gelir-gider takibi, butce yonetimi, tekrarlayan islem otomasyonu, tasarruf hedefi takibi ve PDF/CSV raporlama saglar.

## 2. Teknoloji Yigini
- Arayuz: Streamlit
- Veritabani: SQLite
- Dil: Python
- Test: Pytest
- PDF: ReportLab

## 3. Mimari
- `app.py`: Uygulama giris noktasi ve logging kurulumu
- `db.py`: Veritabani baglantisi, tablo kurulumu ve migrasyonlar
- `services.py`: Is kurallari (auth, islemler, butce, hedef, rapor)
- `ui.py`: Streamlit ekranlari ve kullanici akisları
- `tests/test_services.py`: Is mantigi unit testleri

## 4. ER Diyagrami
```mermaid
erDiagram
    users ||--o{ transactions : "owns"
    users ||--o{ budgets : "plans"
    users ||--o{ recurring_transactions : "defines"
    users ||--o{ savings_goals : "targets"
    recurring_transactions ||--o{ transactions : "generates"

    users {
        int id PK
        string username UK
        string password_hash
        datetime created_at
    }

    transactions {
        int id PK
        int user_id FK
        string trans_date
        string trans_type
        string category
        float amount
        string note
        int recurring_id FK
        datetime created_at
    }

    budgets {
        int id PK
        int user_id FK
        string budget_month
        string category
        float limit_amount
    }

    recurring_transactions {
        int id PK
        int user_id FK
        string trans_type
        string category
        float amount
        int day_of_month
        string start_date
        string end_date
        int is_active
        string last_run_month
    }

    savings_goals {
        int id PK
        int user_id FK
        string goal_month
        float target_amount
    }
```

## 5. Is Kurallari
- Kullanici kaydi/girisi zorunludur.
- Her kullanici sadece kendi verilerini gorur.
- Tekrarlayan islem her ay en fazla 1 kez otomatik isleme donusur.
- Butce kullanim durumu: `Normal`, `Kritik (>=80%)`, `Asim (>100%)`.
- Tasarruf hedefi: aylik net tasarruf / hedef oranina gore hesaplanir.

## 6. Hata Yonetimi ve Loglama
- Kritik aksiyonlarda `try/except` ile kullaniciya hata mesaji verilir.
- Uygulama seviyesinde `app.log` dosyasina log yazilir.

## 7. Test Kapsami
`tests/test_services.py` dosyasinda 10 test vardir:
- Ay format dogrulama
- Kullanici kayit/giris
- Ayni kullanici adinda tekrar kayit
- Kullanici bazli veri izolasyonu
- Butce upsert davranisi
- Tekrarlayan islemin ayda tek sefer olusmasi
- Tasarruf hedefi hesaplama
- Kalan gun hesaplama
- PDF rapor ciktisi
- Filtreleme davranisi

## 8. Ekran Goruntusu
Canli ekran goruntusunu teslimde eklemek icin:
- Uygulamayi acin: `streamlit run app.py`
- Ekran goruntusunu `docs/ekran_goruntusu.png` olarak kaydedin.
