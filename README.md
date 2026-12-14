# Kitoblar olami

O‘zbek tilidagi kitobxonlar sayti (Flask + SQLite).

## Imkoniyatlar
- Kitoblar katalogi: qidiruv, janr filtri, saralash, sahifalash
- Ro‘yxatdan o‘tish va kirish
- Kitobga baho va sharh, shaxsiy javon (o‘qimoqchiman / o‘qiyapman / o‘qidim)
- Yangiliklar va aloqa shakli (xabarlar bazaga saqlanadi)
- Admin panel: kitob va yangilik qo‘shish, tahrirlash, o‘chirish, xabarlarni o‘qish
- Tungi rejim
- 44 ta kitob; huquqi ochiq asarlarga to‘liq matn havolasi (ko‘pi inglizcha, Project Gutenberg)
- Admin PDF yuklay oladi (faqat tarqatish huquqi bor fayllar); o‘qish uchun hisob shart emas
- Kitob muqovalari: barcha 73 kitobning asl muqovalari `static/muqovalar/` papkasida; yangilari admin paneldan yuklanadi
- Bosh sahifadagi javon: barcha kitoblar muqovasi bilan, bosilsa kitob sahifasi ochiladi (telefonda ham)
- Bosh sahifada kategoriyalar (janrlar) va “Yangi qo‘shilganlar”, “Badiiy”, “Ilmiy” kitob qatorlari
- `seed.json` ga qo‘shilgan yangi kitoblar mavjud bazaga ham avtomatik qo‘shiladi

## Ishga tushirish
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app create-admin     # admin hisobini yaratish
flask --app app run
```
Sayt http://127.0.0.1:5000 manzilida ochiladi.

## Testlar
```bash
pip install pytest
python -m pytest
```

## Internetga joylash
### Vercel
`vercel.json` barcha so‘rovlarni `api/index.py` orqali Flask ilovasiga yuboradi.
- Muhit o‘zgaruvchisi: `SECRET_KEY` (uzun tasodifiy satr), `COOKIE_SECURE=1`
- Vercel’da baza `/tmp` da turadi va vaqti-vaqti bilan tozalanadi: ro‘yxatdan o‘tganlar, sharhlar va yuklangan muqovalar yo‘qolishi mumkin. Doimiy saqlash uchun tashqi baza kerak.

### Render, Railway, PythonAnywhere
GitHub Pages bu saytni ishlata olmaydi, chunki server kerak.

- Ishga tushirish buyrug‘i: `gunicorn "app:create_app()"`
- Muhit o‘zgaruvchilari: `SECRET_KEY` (uzun tasodifiy satr), `COOKIE_SECURE=1`, `DATABASE` (doimiy diskdagi fayl yo‘li)
- `DATABASE` doimiy diskda bo‘lmasa, qayta joylashda ma’lumotlar o‘chib ketadi.

## Hali qilinmagan
- Parolni tiklash va pochtani tasdiqlash
- Kirish urinishlarini cheklash
- Haqiqiy manzil, telefon va ijtimoiy tarmoq havolalari (hozir namuna)
