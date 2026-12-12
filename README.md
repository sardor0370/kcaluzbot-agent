# KcalUzbot Instagram agenti

Har kuni: 3D video yasaydi (ssenariy, ovoz, subtitr) -> Instagram Reels + Story + Telegram kanalga joylaydi.
Har 30 daqiqada: komment va DM'larga o'zbekcha javob beradi. Hammasi tekin (GitHub Actions + Gemini + Cloudinary).

## 1. GitHub
1. github.com da yangi **public** repo oching (public bo'lsa Actions cheksiz tekin).
2. Shu papkadagi hamma fayllarni yuklang (`.github` papkasi bilan).
3. Settings -> Actions -> General -> Workflow permissions -> **Read and write**.

## 2. Kalitlar (Settings -> Secrets and variables -> Actions -> Secrets)
| Nomi | Qayerdan |
|---|---|
| `GEMINI_API_KEY` | aistudio.google.com (bepul) |
| `TG_BOT_TOKEN` | @BotFather (KcalUzbot tokeni yoki alohida bot) |
| `TG_OWNER_ID` | o'zingizning Telegram ID (@userinfobot) |
| `TG_CHANNEL_ID` | kanal (@kanal_nomi), bot kanalda **admin** bo'lsin |
| `CLD_CLOUD`, `CLD_KEY`, `CLD_SECRET` | cloudinary.com bepul akkaunt -> Dashboard |
| `IG_TOKEN`, `IG_USER_ID` | 3-qadam |

## 3. Instagram (Meta)
1. Instagram akkaunt **Professional** (Business yoki Creator) bo'lsin.
2. developers.facebook.com -> App yarating (Business turi) -> **Instagram** mahsulotini qo'shing ("Instagram API with Instagram Login").
3. O'zingizning akkauntingizni "Instagram Testers"/rollarga qo'shing va qabul qiling (Development rejimida faqat o'zingiz uchun ishlaydi, App Review shart emas).
4. Ruxsatlar: `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_comments`, `instagram_business_manage_messages`.
5. "Generate token" bosing -> bu `IG_TOKEN` (uzoq muddatli tokenga almashtiring, 60 kun yashaydi).
   `IG_USER_ID` shu sahifada ko'rinadi.
6. **Token har ~50 kunda yangilanishi kerak**, aks holda agent to'xtaydi (xato Telegramga keladi).

## 4. Ishga tushirish (birinchi hafta xavfsiz rejim)
- Actions -> "Kunlik video" -> Run workflow (publish = false). Video **sizning Telegramingizga** keladi, joylanmaydi.
- Yoqsa: Run workflow -> publish = **true** (shu videoni joylaydi).
- To'liq avtomat: Settings -> Variables -> `AUTO_POST` = `1`.

## Cheklovlar (rost)
- DM'ga faqat foydalanuvchi yozgandan keyin 24 soat ichida javob mumkin; javoblar 30 daqiqagacha kechikadi.
- Kaloriya raqamlari `agent/foods.json` da, **taxminiy**. O'z bazangiz bilan almashtiring.
- Ovoz (edge-tts) va Instagram API shu kodda **men tomondan sinab ko'rilmagan** (sandbox tarmog'i yopiq), birinchi ishga tushirishda xatolar chiqishi mumkin, ular Telegramga yoziladi.

## Ssenariylarni yangilash (oyda bir marta)
- `agent/scripts.json` faylida 30 ta ssenariy bor. Agent har kuni navbatdagisini oladi (har 5-kun taqqoslash videosi chiqadi).
- ChatGPT'dan yangi 30 ta olib, shu faylni almashtirasiz (GitHub'da faylni oching -> qalam belgisi -> tahrirlang -> Commit).
- Format: `{"hook","big","unit","lines":[3 ta gap],"caption","tags"}`. `big: 0` bo'lsa raqam o'rniga "Maslahat" ko'rinadi.
- 30 tadan keyin ro'yxat boshidan takrorlanadi. Yangilaganingizda `state.json` dagi `script_pos` ni 0 qiling.
- Raqamlarni joylashdan oldin tekshiring (ChatGPT kaloriyada xato qilishi mumkin).
