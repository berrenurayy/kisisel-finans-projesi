# Kisisel Finans Yonetimi Uygulamasi (Pro)

Kullanici bazli gelir-gider takibi, butce yonetimi, tekrarlayan islemler, tasarruf hedefi ve raporlama iceren Streamlit + SQLite projesi.

## Ozellikler
- Login/Register (sifre hashleme ile)
- Kullaniciya ozel veri izolasyonu
- Gelir/gider ekleme, silme, filtreleme
- Butce tanimlama ve butce durum takibi
- Tekrarlayan islemler (maas, kira, abonelik)
- Tasarruf hedefi (ornek: aylik 5000 TL)
- Gerceklesme orani, kalan gun, gunluk gerekli tasarruf
- CSV disa aktarma
- PDF aylik rapor indirme
- Loglama (`app.log`)

## Proje Yapisi
- `app.py`: giris dosyasi
- `db.py`: SQLite baglantisi, schema, migrasyon
- `services.py`: is kurallari
- `ui.py`: Streamlit ekranlari
- `tests/test_services.py`: unit testler
- `docs/teknik_rapor.md`: teknik rapor + ER diyagrami

## Kurulum
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Calistirma
```bash
streamlit run app.py
```

## Test
```bash
pytest -q
```

## Teslim Notu

