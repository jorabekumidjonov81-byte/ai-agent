# AI agent: o'rnatish qo'llanmasi

Agent o'zi mavzu tanlaydi, ssenariy yozadi, ovoz beradi, stickman animatsiya yasaydi va joylaydi.
U GitHub serverida jadval bo'yicha ishlaydi, kompyuteringiz o'chiq bo'lsa ham.

| Ish | Vosita (bepul) |
|---|---|
| Ssenariy | Google Gemini API, bepul tarif |
| Ovoz | edge-tts (kalit kerak emas) |
| Animatsiya | o'zimizning kod (Python + ffmpeg) |
| Jadval va server | GitHub Actions |
| Joylash | YouTube API, Instagram API |

**Oldindan bilib qo'ying:** Gemini API O'zbekistonda ishlaydi, lekin Rossiya ro'yxatda yo'q.
Google AI Studio 18 yoshdan kattalar uchun.

## 1-qadam. GitHub

1. https://github.com da ro'yxatdan o'ting.
2. **New repository** bosing, nomi `ai-agent`, turi **Private**.
3. `ai-agent.zip` ni oching (unzip).
4. Repo sahifasida **uploading an existing file** ni bosib, barcha fayllarni sudrab tashlang va **Commit changes** bosing.

`.github` papkasi yashirin bo'lgani uchun yuklanmay qolishi mumkin. Uni 3-qadamda qo'lda yaratasiz.

## 2-qadam. Gemini kaliti

1. https://aistudio.google.com/apikey ga kiring, **Create API key** bosing va kalitni nusxalang.
2. GitHub repo'da: **Settings → Secrets and variables → Actions → New repository secret**.
3. Name: `GEMINI_API_KEY`, Secret: kalitingiz.

Kalitlarni hech kimga (menga ham) yubormang. Ular faqat GitHub Secrets'da tursin.

## 3-qadam. Jadval fayli

Agar repo'da `.github/workflows/agent.yml` bo'lmasa:

1. **Add file → Create new file**.
2. Fayl nomiga aynan shuni yozing: `.github/workflows/agent.yml`
3. Ushbu qo'llanma oxiridagi kodni to'liq nusxalab qo'ying va **Commit changes** bosing.

## 4-qadam. Sinov

1. Repo'da **Actions → AI agent → Run workflow**.
2. **Kalitsiz sinov** ni belgilab ishga tushiring. Ovozsiz tayyor video chiqadi.
3. Ish tugagach, o'sha sahifa pastidagi **video** faylini yuklab oling.
4. Endi belgini olib, yana ishga tushiring. Bu safar Gemini yangi ssenariy yozadi va video ovozli chiqadi.

## 5-qadam. YouTube'ga ulash

1. https://console.cloud.google.com da yangi loyiha oching.
2. **APIs & Services → Library → YouTube Data API v3 → Enable**.
3. **OAuth consent screen** (Google Auth Platform): turi **External**, ilova nomi va emailingizni yozing.
4. **Audience** bo'limida **Publish app** bosing (holati *In production* bo'lsin).
   *Testing* holatida qolsa, kalit 7 kunda o'lib qoladi.
5. **Clients → Create client → Web application**. *Authorized redirect URIs* ga yozing:
   `https://developers.google.com/oauthplayground`
   Client ID va Client secret'ni nusxalang.
6. https://developers.google.com/oauthplayground ni oching. Tishli g'ildirak → **Use your own OAuth credentials** → ID va secret'ni kiriting. *Access type: Offline*.
7. Chapda *Input your own scopes* ga yozing: `https://www.googleapis.com/auth/youtube.upload` → **Authorize APIs**.
8. Kanalingiz akkauntini tanlang. "Google hasn't verified this app" chiqsa: **Advanced → Go to ...** (bu o'zingizning ilovangiz).
9. **Exchange authorization code for tokens** → **Refresh token** ni nusxalang.
10. GitHub Secrets'ga uchtasini qo'shing: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.

Videolar avval **private** bo'lib yuklanadi. YouTube Studio'da ko'rib chiqing.
Yoqsa, `config.json` da `"privacy": "private"` ni `"public"` qiling.

## 6-qadam. Instagram (eng qiyini, keyinroq qilsa ham bo'ladi)

Meta menyulari tez-tez o'zgaradi, nomlar biroz boshqacha chiqishi mumkin.

1. Instagram akkauntni **Professional** (Business yoki Creator) qiling.
2. Facebook **Page** oching va Instagram'ni unga ulang.
3. https://developers.facebook.com da ilova (App) yarating va Instagram API'ni qo'shing.
4. **Graph API Explorer** da ilovangizni tanlab, ruxsatlarni qo'shing:
   `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`, `pages_show_list`.
   Keyin **Generate Access Token** bosing.
5. Uzoq muddatli token oling. Brauzer manzil qatoriga (o'z qiymatlaringiz bilan):
   `https://graph.facebook.com/v26.0/oauth/access_token?grant_type=fb_exchange_token&client_id=APP_ID&client_secret=APP_SECRET&fb_exchange_token=QISQA_TOKEN`
6. Keyin:
   `https://graph.facebook.com/v26.0/me/accounts?fields=name,access_token,instagram_business_account&access_token=UZUN_TOKEN`
7. Javobdan ikkitasini GitHub Secrets'ga qo'shing:
   - `IG_ACCESS_TOKEN` = Page'ning `access_token` i
   - `IG_USER_ID` = `instagram_business_account` ichidagi `id`
8. `config.json` da `"publish": false` ni `true` qiling.

Birinchi postdan keyin u boshqa akkauntdan ham ko'rinishini tekshiring.

## Sozlash

- **Mavzu yo'nalishi, til, ovoz:** `config.json`. O'zbekcha ayol ovozi: `uz-UZ-MadinaNeural`.
- **O'z mavzungiz:** Run workflow → *Mavzu* maydoniga yozing.
- **Jadval:** Instagram kuniga 1 marta (Toshkent 19:00), YouTube 2 marta (Nyu-York qishda 11:00 va 18:00, yozda 1 soat keyin). GitHub ba'zan kechiktiradi.

## Muhim cheklovlar

- **Monetizatsiya kafolati yo'q.** YouTube bir xil qolipda ommaviy yasalgan videolarga pul to'lamaydi.
  Ssenariylarni ko'rib boring, o'z fikringiz va mavzularingizni qo'shing.
- **Ovoz:** edge-tts norasmiy xizmat. U to'xtab qolishi mumkin va tijoratda ishlatish huquqi aniq emas.
  Monetizatsiyadan oldin rasmiy ovoz xizmatiga o'tgan ma'qul.
- **Gemini bepul tarifi:** yuborilgan matndan Google o'z mahsulotlarini yaxshilashda foydalanadi.
- **Xato chiqsa:** Actions'da qizil yozuvni nusxalab, menga yuboring (kalitlarsiz).

## Ilova: `.github/workflows/agent.yml`

```yaml
name: AI agent

on:
  schedule:
    - cron: "0 14 * * *"   # Instagram: Toshkent 19:00
    - cron: "0 16 * * *"   # YouTube: Nyu-York 11:00 (qishda)
    - cron: "0 23 * * *"   # YouTube: Nyu-York 18:00 (qishda)
  workflow_dispatch:
    inputs:
      profile:
        description: Kanal
        type: choice
        options: [youtube, instagram]
        default: instagram
      topic:
        description: Mavzu (bo'sh qoldirsa, agent o'zi tanlaydi)
        required: false
      demo:
        description: Kalitsiz sinov (ovozsiz)
        type: boolean
        default: false

permissions:
  contents: write

concurrency:
  group: agent
  cancel-in-progress: false

jobs:
  run:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: "3.12"
      - run: sudo apt-get update && sudo apt-get install -y ffmpeg fonts-dejavu-core
      - run: pip install -r requirements.txt
      - name: Agentni ishga tushirish
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          YT_CLIENT_ID: ${{ secrets.YT_CLIENT_ID }}
          YT_CLIENT_SECRET: ${{ secrets.YT_CLIENT_SECRET }}
          YT_REFRESH_TOKEN: ${{ secrets.YT_REFRESH_TOKEN }}
          IG_USER_ID: ${{ secrets.IG_USER_ID }}
          IG_ACCESS_TOKEN: ${{ secrets.IG_ACCESS_TOKEN }}
          PROFILE: ${{ inputs.profile || (github.event.schedule == '0 14 * * *' && 'instagram' || 'youtube') }}
          TOPIC: ${{ inputs.topic }}
          DEMO: ${{ inputs.demo }}
        run: |
          args=(--profile "$PROFILE")
          if [ -n "$TOPIC" ]; then args+=(--topic "$TOPIC"); fi
          if [ "$DEMO" = "true" ]; then args+=(--demo); fi
          python agent.py "${args[@]}"
      - name: Videoni saqlash
        if: always()
        uses: actions/upload-artifact@v6
        with:
          name: video
          path: out/
          retention-days: 14
      - name: Tarixni yozib qo'yish
        run: |
          git config user.name "ai-agent"
          git config user.email "ai-agent@users.noreply.github.com"
          git add history.json
          git diff --cached --quiet || (git commit -m "tarix yangilandi" && git pull --rebase && git push)
```
