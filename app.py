import os
import re
import json
import asyncio
from datetime import datetime
import streamlit as st
from google import genai
from google.genai import types
from pypdf import PdfReader
import edge_tts

# --- 1. PIXIE'NİN KİMLİĞİ VE API ---
YAPAY_ZEKA_ADI = "Pixie"
HAFIZA_DOSYASI = "pixie_hafiza.json"
SES_MODELI = "tr-TR-EmelNeural"  # Doğal Türkçe kadın sesi

try:
    API_KEY = st.secrets["GEMINI_API_KEY"]
except Exception:
    API_KEY = os.getenv("GEMINI_API_KEY", "")

client = genai.Client(api_key=API_KEY)

# --- 2. SAYFA AYARLARI VE GİZLİ ARAYÜZ ---
st.set_page_config(
    page_title=YAPAY_ZEKA_ADI,
    page_icon="🧚‍♀️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
    <style>
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 1rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }
    #MainMenu, footer, header {visibility: hidden !important;}
    header [data-testid="stToolbar"] {display: none !important;}
    .stAppDeployButton {display: none !important;}
    [data-testid="stStatusWidget"] {display: none !important;}
    </style>
""", unsafe_allow_html=True)

# --- 3. METNİ SESE ÇEVİRME (TTS) YARDIMCISI ---
def metni_temizle_ses_icin(metin):
    temiz = re.sub(r"```.*?```", " kod bloğu ", metin, flags=re.DOTALL)
    temiz = re.sub(r"[*#_`~>|]", "", temiz)
    temiz = re.sub(r"http\S+", "bağlantı", temiz)
    return temiz.strip()

async def _tts_uret_async(metin):
    iletisim = edge_tts.Communicate(metin, SES_MODELI)
    ses_verisi = b""
    async for parca in iletisim.stream():
        if parca["type"] == "audio":
            ses_verisi += parca["data"]
    return ses_verisi

def metni_sese_cevir(metin):
    temiz_metin = metni_temizle_ses_icin(metin)
    if not temiz_metin:
        return None
    dongu = asyncio.new_event_loop()
    try:
        return dongu.run_until_complete(_tts_uret_async(temiz_metin))
    finally:
        dongu.close()

# --- 4. KALICI HAFIZA VE KULLANICI PROFİLİ ---
def hafiza_kaydet(veri):
    with open(HAFIZA_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)

def hafiza_yukle():
    varsayilan = {
        "profil": [
            "Defne, 20 yaşında, Ankara'da yaşıyor.",
            "Biyomedikal Cihaz Teknolojisi 2. sınıf ve AÖF Tıbbi Dokümantasyon okuyor.",
            "İlgi alanları: Oyunlar (Sims 4, Stardew Valley), el işi takı, kitaplar, tavşanlar, şeftali.",
            "Öğrenme stili: Görsel, analojik, oyun/günlük hayat benzetmeleriyle hızlı kavrıyor."
        ],
        "ayna_kelimeleri": ["ya", "wallahi", "deli olurum"],
        "takildigi_konular": [],
        "sohbet_gecmisi": []
    }
    if os.path.exists(HAFIZA_DOSYASI):
        try:
            with open(HAFIZA_DOSYASI, "r", encoding="utf-8") as f:
                veri = json.load(f)
                if isinstance(veri, dict):
                    for anahtar, deger in varsayilan.items():
                        if anahtar not in veri:
                            veri[anahtar] = deger
                    return veri
        except (json.JSONDecodeError, ValueError):
            pass
    hafiza_kaydet(varsayilan)
    return varsayilan

# --- 5. KADEMELİ ANLATIM MOTORU ---
ANLAMAMA_TETIKLEYICILERI = ["anlamadım", "ne?", "bilmiyorum", "kafam karıştı", "oturmadı", "tekrar", "nasıl yani"]

STRATEJI_HARITASI = {
    0: "1. AŞAMA (Kısa Tanım): Konuyu 1-2 net cümleyle tanımla.",
    1: "2. AŞAMA (Analoji): Kullanıcı anlamadı! Aynı kelimeleri tekrarlama, günlük hayattan veya oyunlardan somut benzetme yap.",
    2: "3. AŞAMA (Somut Örnek): Benzetme yetmedi, doğrudan somut bir senaryo/örnek üzerinden göster.",
    3: "4. AŞAMA (Adım Adım Çözüm): En temel seviyeye in, 1-2-3 şeklinde küçük adımlara böl."
}

if "anlatim_sayaci" not in st.session_state:
    st.session_state.anlatim_sayaci = 0
if "silme_onayi" not in st.session_state:
    st.session_state.silme_onayi = None
if "neden_aciklamasi" not in st.session_state:
    st.session_state.neden_aciklamasi = {}
if "ses_onbellegi" not in st.session_state:
    st.session_state.ses_onbellegi = {}
if "otomatik_ses_index" not in st.session_state:
    st.session_state.otomatik_ses_index = None

hafiza_verisi = hafiza_yukle()

# --- 6. SOL MENÜ ---
with st.sidebar:
    sadece_dinle = st.toggle("🤫 Sadece Dinle (Sessizlik Modu)", value=False)
    otomatik_seslendir = st.toggle("🔊 Cevapları Otomatik Seslendir", value=False)

    st.divider()
    st.header("📚 Sabit Ders Notları (PDF / TXT)")
    yuklenen_dosyalar = st.file_uploader(
        "Kalıcı not yükle",
        type=["pdf", "txt"],
        accept_multiple_files=True,
        label_visibility="collapsed"
    )
    ders_metni = ""
    if yuklenen_dosyalar:
        for dosya in yuklenen_dosyalar:
            if dosya.name.endswith(".pdf"):
                okuyucu = PdfReader(dosya)
                for sayfa in okuyucu.pages:
                    ders_metni += (sayfa.extract_text() or "") + "\n"
            else:
                ders_metni += dosya.read().decode("utf-8", errors="ignore") + "\n"
        st.success(f"{len(yuklenen_dosyalar)} sabit ders notu aktif.")

    st.divider()
    st.caption(f"📊 Toplam Mesaj: {len(hafiza_verisi['sohbet_gecmisi'])} | 🎯 Anlatım: Aşama {st.session_state.anlatim_sayaci + 1}/4")

    st.header("⚠️ Hata Arşivi")
    if hafiza_verisi["takildigi_konular"]:
        for i, konu in enumerate(hafiza_verisi["takildigi_konular"]):
            col1, col2 = st.columns([0.85, 0.15])
            col1.markdown(f"• {konu}")
            if col2.button("❌", key=f"sil_konu_{i}"):
                st.session_state.silme_onayi = ("konu", i)
            if st.session_state.silme_onayi == ("konu", i):
                st.warning("Silmek istediğine emin misin?")
                c1, c2 = st.columns(2)
                if c1.button("Evet", key=f"evet_konu_{i}"):
                    hafiza_verisi["takildigi_konular"].pop(i)
                    hafiza_kaydet(hafiza_verisi)
                    st.session_state.silme_onayi = None
                    st.rerun()
                if c2.button("İptal", key=f"iptal_konu_{i}"):
                    st.session_state.silme_onayi = None
                    st.rerun()
    else:
        st.caption("Henüz kaydedilmiş bir hata yok.")

    st.header("🧠 Hafıza Paneli")
    for i, not_item in enumerate(hafiza_verisi["profil"]):
        col1, col2 = st.columns([0.85, 0.15])
        col1.markdown(f"• {not_item}")
        if col2.button("❌", key=f"sil_not_{i}"):
            st.session_state.silme_onayi = ("not", i)
        if st.session_state.silme_onayi == ("not", i):
            st.warning("Silmek istediğine emin misin?")
            c1, c2 = st.columns(2)
            if c1.button("Evet", key=f"evet_not_{i}"):
                hafiza_verisi["profil"].pop(i)
                hafiza_kaydet(hafiza_verisi)
                st.session_state.silme_onayi = None
                st.rerun()
            if c2.button("İptal", key=f"iptal_not_{i}"):
                st.session_state.silme_onayi = None
                st.rerun()

    st.divider()
    if st.button("🗑️ Sohbet Ekranını Temizle"):
        hafiza_verisi["sohbet_gecmisi"] = []
        st.session_state.anlatim_sayaci = 0
        st.session_state.neden_aciklamasi = {}
        st.session_state.ses_onbellegi = {}
        st.session_state.otomatik_ses_index = None
        hafiza_kaydet(hafiza_verisi)
        st.rerun()

# --- 7. ANA EKRAN VE SOHBET AKIŞI ---
st.title(f"🧚‍♀️ {YAPAY_ZEKA_ADI}")

if sadece_dinle:
    st.info("🤫 **Sessizlik Modu Aktif:** Şu an sadece seni dinliyorum ve yazdıklarını kaydediyorum, cevap vermeyeceğim.")

for idx, mesaj in enumerate(hafiza_verisi["sohbet_gecmisi"]):
    zaman_etiketi = mesaj.get("zaman", "")
    with st.chat_message(mesaj["rol"]):
        if zaman_etiketi:
            st.caption(zaman_etiketi)
        st.markdown(mesaj["icerik"])

        if mesaj["rol"] == "assistant":
            btn_col1, btn_col2 = st.columns([1, 1])

            with btn_col1:
                if st.button("🔊 Sesli Dinle", key=f"ses_btn_{idx}"):
                    if idx not in st.session_state.ses_onbellegi:
                        with st.spinner("Ses hazırlanıyor..."):
                            st.session_state.ses_onbellegi[idx] = metni_sese_cevir(mesaj["icerik"])

            with btn_col2:
                if st.button("🤔 Neden böyle düşündün?", key=f"neden_btn_{idx}"):
                    onceki_soru = hafiza_verisi["sohbet_gecmisi"][idx - 1]["icerik"] if idx > 0 else ""
                    aciklama_istemi = f"""
                    Az önce kullanıcıya şu cevabı verdin: "{mesaj['icerik']}"
                    Kullanıcının mesajı şuydu: "{onceki_soru}"
                    Kullanıcı profili: {hafiza_verisi['profil']}
                    Hata arşivi: {hafiza_verisi['takildigi_konular']}
                    2-3 kısa maddede açıkla: Bu cevabı verirken hangi mantığı kurdun ve hangi profil/hata bilgisini dikkate aldın?
                    """
                    aciklama = client