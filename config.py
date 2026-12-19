import os
import re
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import streamlit as st

YAPAY_ZEKA_ADI = "Pixie"
HAFIZA_DOSYASI = "pixie_hafiza.json"
SES_MODELI = "tr-TR-EmelNeural"

ANLAMAMA_TETIKLEYICILERI = [
    "anlamadım", "ne?", "bilmiyorum", "kafam karıştı", "oturmadı", "tekrar", "nasıl yani"
]

STRATEJI_HARITASI = {
    0: "1. AŞAMA (Kısa Tanım): Konuyu 1-2 net cümleyle tanımla.",
    1: "2. AŞAMA (Analoji): Kullanıcı anlamadı! Aynı kelimeleri tekrarlama, günlük hayattan veya oyunlardan somut benzetme yap.",
    2: "3. AŞAMA (Somut Örnek): Benzetme yetmedi, doğrudan somut bir senaryo/örnek üzerinden göster.",
    3: "4. AŞAMA (Adım Adım Çözüm): En temel seviyeye in, 1-2-3 şeklinde küçük adımlara böl."
}

GUNUN_NOTLARI = [
    "🌸 Küçük adımlar da seni hedefe götürür; bugün sadece bir konuyu bile halletmen harika!",
    "🐰 Tavşan hızında değil, kaplumbağa kararlılığında ilerlesen bile kazanıyorsun.",
    "🌿 Bir fincan kahve/çay eşliğinde 25 dakikalık odaklanma bile mucizeler yaratır.",
    "✨ İki bölümü birden götürmek herkesin harcı değil, kendine biraz kredi ver!",
    "🍑 Zorlandığın her konu, sınavda karşına çıkınca gülümseyeceğin bir puana dönüşecek."
]

def tr_simdi():
    try:
        return datetime.now(ZoneInfo("Europe/Istanbul"))
    except Exception:
        return datetime.now(timezone(timedelta(hours=3)))

def tr_selamla():
    saat = tr_simdi().hour
    if 5 <= saat < 12:
        return "Günaydın"
    elif 12 <= saat < 17:
        return "İyi günler"
    elif 17 <= saat < 22:
        return "İyi akşamlar"
    return "İyi geceler"

def gizli_anahtar_al(anahtar_adi):
    try:
        val = st.secrets[anahtar_adi]
    except Exception:
        val = os.getenv(anahtar_adi, "")
    return re.sub(r'[\s"\']+', '', str(val))

API_KEY = gizli_anahtar_al("GEMINI_API_KEY")
SUPABASE_URL = gizli_anahtar_al("SUPABASE_URL").rstrip("/")
SUPABASE_KEY = gizli_anahtar_al("SUPABASE_KEY")
APP_PASSWORD = gizli_anahtar_al("APP_PASSWORD")
