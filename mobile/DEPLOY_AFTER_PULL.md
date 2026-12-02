# Mobile app: GST bill photo + PythonAnywhere backend

## 1. Update server (PythonAnywhere Bash)

```bash
cd ~/pro_keeper
workon prokeeper
git pull origin main
pip install -r requirements-pythonanywhere.txt
python manage.py migrate
python manage.py collectstatic --no-input
```

**Web** tab → green **Reload**.

Confirm media is mapped (required for bill photos):

| URL | Directory |
|-----|-----------|
| `/media/` | `/home/YOURUSERNAME/pro_keeper/media` |

Test API (after login token): `GET https://YOURUSERNAME.pythonanywhere.com/api/mobile/hrms/daily-expenses/meta/`

## 2. Install dependencies (your PC)

```powershell
cd "c:\Users\Naren\OneDrive\Desktop\python basic\tenant\mobile"
npm install
npx expo install expo-image-picker
```

## 3. Run app locally

```powershell
npx expo start
```

On the login screen, server URL = `https://narenthar.pythonanywhere.com` (or your PA URL).

Sign in as **employee**, **manager**, or **owner** with HRMS enabled and **Daily expenses** privilege.

## 4. GST bill from phone

1. Open the **Expenses** tab (or **More → Daily site expenses**).
2. **Add expense + GST bill photo**.
3. Turn on **GST bill on this line**.
4. **Take bill photo (camera)** or **Choose from gallery**.
5. **Save expense** — photo uploads as `gst_bill_file` to the server (`/media/hrms/gst_bills/...`).

## 5. Build APK (optional)

```powershell
cd mobile
.\build-android-apk.bat
```

Or: `eas build --platform android --profile preview`

After server `git pull`, users only need a new APK if mobile code changed; backend updates work without reinstalling when using Expo Go with latest local `mobile/` code.