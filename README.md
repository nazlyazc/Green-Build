# 🌿 Green-Build — Canlıya Alma Rehberi

## Dosya Yapısı
```
green-build/
├── main.py            ← FastAPI backend
├── green-build.html   ← Frontend
├── requirements.txt
├── Procfile
├── railway.json
└── .gitignore
```

---

## 🚀 Adım Adım Deploy

### 1. GitHub'a yükle

Bu klasördeki dosyaları GitHub'a push'la:

```bash
cd green-build
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/KULLANICI_ADIN/green-build.git
git push -u origin main
```

### 2. Railway'de proje oluştur

1. [railway.app](https://railway.app) → **Login with GitHub**
2. **New Project** → **Deploy from GitHub Repo**
3. `green-build` reposunu seç
4. Railway otomatik deploy başlatır

### 3. Anthropic API Key ekle

Deploy bittikten sonra:

1. Railway dashboard → projen → **Variables** sekmesi
2. **New Variable** ekle:
   - Key: `ANTHROPIC_API_KEY`
   - Value: `sk-ant-...` (Anthropic Console'dan al)
3. **Add** → Railway otomatik restart eder

### 4. Domain al

1. Railway → **Settings** → **Domains**
2. **Generate Domain** → `green-build-xxx.up.railway.app` hazır!

---

## 🔑 Anthropic API Key nereden alınır?

1. [console.anthropic.com](https://console.anthropic.com) → **API Keys**
2. **Create Key** → kopyala
3. Railway Variables'a yapıştır

---

## ✅ Kontrol

Deploy sonrası şu adresleri test et:
- `https://your-app.up.railway.app/` → Ana sayfa
- `https://your-app.up.railway.app/api/health` → `{"status":"ok"}`

QR kodlar artık Railway URL'ini kullanır — telefonda direkt açılır!
