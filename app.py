import re
import html
import json
import random
import asyncio
import logging
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types
import edge_tts

from config import (
    YAPAY_ZEKA_ADI,
    SES_MODELI,
    API_KEY,
    SUPABASE_URL,
    SUPABASE_KEY,
    APP_PASSWORD,
    ANLAMAMA_TETIKLEYICILERI,
    STRATEJI_HARITASI,
    GUNUN_NOTLARI,
    tr_simdi,
    tr_selamla,
)
from prompts import sohbet_sistem_talimati
from memory import (
    yeni_sohbet_olustur,
    supabase_aktif_mi,
    sb_yeni_sohbet_ekle,
    sb_baslik_guncelle,
    sb_mesaj_ekle,
    sb_hafiza_notu_ekle,
    sb_hafiza_notu_sil,
    sb_sohbet_sil,
    hafiza_kaydet,
    hafiza_yukle,
    aktif_sohbeti_bul,
)
from rag import DERSLER, pdf_veya_txt_parcala, notlarda_ara, rag_baglami_olustur
from live.panel import gemini_ephemeral_token_uret, canli_sohbet_paneli_ciz
from quiz import quiz_uret, quiz_panelini_ciz
from srs import srs_normalize, srs_konu_ekle, srs_bildirim_karti_ciz

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- 1. SAYFA AYARLARI VE ŞİFRE KAPISI ---
st.set_page_config(
    page_title=YAPAY_ZEKA_ADI,
    page_icon="🧚‍♀️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

if APP_PASSWORD and not st.session_state.get("giris_yapildi", False):
    st.markdown("<h2 style='text-align:center; color:#ff9ec2; margin-top:4rem;'>🧚‍♀️ Pixie Giriş</h2>", unsafe_allow_html=True)
    girilen_sifre = st.text_input("Devam etmek için şifreni gir:", type="password")
    if st.button("Giriş Yap", use_container_width=True):
        if girilen_sifre == APP_PASSWORD:
            st.session_state.giris_yapildi = True
            st.rerun()
        else:
            st.error("❌ Şifre hatalı, tekrar dene!")
    st.stop()

client = genai.Client(api_key=API_KEY, http_options={"api_version": "v1beta"})

@st.cache_data(ttl=600)
def aktif_modelleri_getir_v2(_api_key):
    tercih_sirasi = [
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-3.1-flash-lite-preview",
        "gemini-2.5-pro",
        "gemini-flash-latest"
    ]
    bulunanlar = []
    try:
        for m in client.models.list():
            ad = getattr(m, "name", "").replace("models/", "")
            yasakli = ("tts", "image", "audio", "embedding", "imagen", "veo", "aqa", "bison", "gecko")
            if "gemini" in ad and not any(y in ad for y in yasakli):
                bulunanlar.append(ad)
    except Exception as e:
        logger.warning("Model listesi alınamadı: %s", e)

    if bulunanlar:
        sirali = [m for m in tercih_sirasi if m in bulunanlar]
        digerleri = [m for m in bulunanlar if m not in sirali and "flash" in m]
        if sirali + digerleri:
            return sirali + digerleri
    return tercih_sirasi

MODELLER = aktif_modelleri_getir_v2(API_KEY)

@st.cache_data(show_spinner=False)
def dosya_parcala_cached(dosya_baytlari, dosya_adi, ders_adi):
    return pdf_veya_txt_parcala(dosya_baytlari, dosya_adi, ders_adi)

# --- 2. TEMA CSS ---
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Quicksand:wght@400;500;600;700&display=swap');
    html, body, [class*="css"] { font-family: 'Quicksand', sans-serif !important; }
    .block-container {
        padding-top: 4.2rem !important; padding-bottom: 1.2rem !important;
        padding-left: 1rem !important; padding-right: 1rem !important;
        max-width: 900px !important;
    }
    #MainMenu, footer, [data-testid="stToolbar"], .stAppDeployButton, [data-testid="stStatusWidget"] {
        visibility: hidden !important; display: none !important;
    }
    [data-testid="collapsedControl"] { visibility: visible !important; color: #ff9ec2 !important; }
    [data-testid="stSidebarCollapsedControl"] {
        visibility: visible !important; display: flex !important;
        top: 0.75rem !important; left: 0.75rem !important; z-index: 999999 !important;
    }
    .pixie-header {
        background: linear-gradient(135deg, #1b171d 0%, #2b1d28 60%, #192922 100%);
        border: 1.5px solid #f48fb1; border-radius: 20px; padding: 16px 22px;
        margin-bottom: 12px; box-shadow: 0 6px 20px rgba(244, 143, 177, 0.16);
    }
    .pixie-title { color: #ff9ec2; font-size: 1.55rem; font-weight: 700; margin: 0; }
    .pixie-subtitle { color: #a8e6cf; font-size: 0.90rem; margin: 4px 0 0 0; }
    .welcome-card {
        background: linear-gradient(145deg, rgba(255, 182, 209, 0.12), rgba(168, 230, 207, 0.10));
        border: 1px dashed #f48fb1; border-radius: 18px; padding: 20px;
        text-align: center; margin: 12px 0 18px 0;
    }
    .welcome-card h3 { color: #ff9ec2; margin-bottom: 6px; }
    .welcome-card p { font-size: 0.95rem; opacity: 0.9; margin: 0; }
    [data-testid="stChatMessage"] {
        border-radius: 18px !important; padding: 12px 16px !important; margin-bottom: 10px !important;
        border: 1px solid rgba(244, 143, 177, 0.25) !important; background-color: rgba(28, 25, 31, 0.55) !important;
    }
    .stButton > button {
        border-radius: 14px !important; border: 1px solid #f48fb1 !important;
        background: linear-gradient(135deg, rgba(244, 143, 177, 0.16), rgba(129, 199, 132, 0.14)) !important;
        color: inherit !important; font-weight: 600 !important;
    }
    [data-testid="stChatInput"] { border-radius: 18px !important; border: 1.5px solid #f48fb1 !important; }
    </style>
""", unsafe_allow_html=True)

# --- 3. TTS VE YARDIMCI LLM FONKSİYONLARI ---
def metni_temizle_ses_icin(metin):
    temiz = re.sub(r"```.*?```", " kod bloğu ", metin, flags=re.DOTALL)
    temiz = re.sub(r"\[\[CEVAP:.*?\]\]", "", temiz, flags=re.DOTALL)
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

def guvenilir_arastir(sorgu, profil_listesi):
    istek = f"""
    Kullanıcının araştırma isteği: "{sorgu}"
    Kullanıcı profili: {profil_listesi}
    Canlı Google Search yap, güvenilir kaynakları süz, ortak noktayı temkinli bir dille özetle ve sonunda kaynakları listele.
    """
    for model_adi in MODELLER:
        try:
            yanit = client.models.generate_content(
                model=model_adi,
                contents=istek,
                config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())])
            )
            if yanit.text:
                sonuc = yanit.text.strip()
                kaynak_linkleri = []
                if yanit.candidates and yanit.candidates[0].grounding_metadata:
                    for ch in (yanit.candidates[0].grounding_metadata.grounding_chunks or [])[:5]:
                        if getattr(ch, "web", None) and ch.web.uri:
                            lnk = f"- [{ch.web.title or ch.web.uri}]({ch.web.uri})"
                            if lnk not in kaynak_linkleri:
                                kaynak_linkleri.append(lnk)
                if kaynak_linkleri and "http" not in sonuc:
                    sonuc += "\n\n**🔗 Doğrulanmış Kaynaklar:**\n" + "\n".join(kaynak_linkleri)
                return sonuc
        except Exception as e:
            logger.warning("Araştırma hatası (%s): %s", model_adi, e)
    return None

def live_hafiza_cikar(kayitlar, mevcut_profil):
    konusma = "\n".join(f"{'Konuşan' if k.get('rol') == 'user' else 'Pixie'}: {k.get('icerik', '')}" for k in kayitlar)
    if not konusma.strip():
        return []
    istek = f"Mevcut hafıza: {mevcut_profil}\nGörüşmeden yeni kalıcı bilgileri JSON liste olarak çıkar, yoksa [] döndür:\n{konusma[:8000]}"
    for model_adi in MODELLER:
        try:
            yanit = client.models.generate_content(model=model_adi, contents=istek)
            if yanit.text:
                ham = yanit.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                liste = json.loads(ham)
                if isinstance(liste, list):
                    return [str(x).strip() for x in liste if str(x).strip()]
        except Exception as e:
            logger.warning("Live hafıza çıkarım hatası (%s): %s", model_adi, e)
    return []

def akilli_baslik_uret(ilk_icerik):
    temiz = ilk_icerik.strip()
    if not temiz:
        return "Yeni Sohbet 🌸"
    istek = f"En fazla 3-4 kelimelik, sonunda 1 emoji olan kısa Türkçe başlık üret (sadece başlığı döndür): \"{temiz[:300]}\""
    for model_adi in MODELLER:
        try:
            yanit = client.models.generate_content(model=model_adi, contents=istek)
            if yanit.text:
                baslik = yanit.text.strip().strip('"').strip("'")
                if baslik:
                    return baslik[:35]
        except Exception as e:
            logger.warning("Başlık üretme hatası (%s): %s", model_adi, e)
    return (temiz[:24] + "...") if len(temiz) > 24 else temiz

# --- 4. DURUM YÖNETİMİ ---
for anahtar, varsayilan in [
    ("anlatim_sayaci", 0), ("silme_onayi", None), ("neden_aciklamasi", {}),
    ("ses_onbellegi", {}), ("otomatik_ses_index", None),
    ("gunun_notu", random.choice(GUNUN_NOTLARI)), ("hizli_istek", None), ("live_aktif", False),
]:
    if anahtar not in st.session_state:
        st.session_state[anahtar] = varsayilan

hafiza_verisi = hafiza_yukle()
hafiza_verisi = srs_normalize(hafiza_verisi)
aktif_sohbet = aktif_sohbeti_bul(hafiza_verisi)

# --- 5. SOL MENÜ ---
with st.sidebar:
    st.caption("☁️ Bulut Hafıza Aktif (chats/messages/memories)" if supabase_aktif_mi() else "💾 Yerel Hafıza")
    if st.button("🔄 Buluttan Eşitle", use_container_width=True):
        hafiza_verisi = srs_normalize(hafiza_yukle(zorla_buluttan=True))
        st.rerun()
    if st.button("➕ Yeni Sohbet Başlat", use_container_width=True):
        yeni_oda = yeni_sohbet_olustur()
        sb_yeni_sohbet_ekle(yeni_oda["id"], yeni_oda["baslik"])
        hafiza_verisi["sohbetler"].insert(0, yeni_oda)
        hafiza_verisi["aktif_sohbet_id"] = yeni_oda["id"]
        st.session_state.anlatim_sayaci = 0
        st.session_state.neden_aciklamasi = {}
        st.session_state.ses_onbellegi = {}
        st.session_state.silme_onayi = None
        hafiza_kaydet(hafiza_verisi)
        st.rerun()

    st.markdown("### 💬 Önceki Sohbetlerim")
    for s_idx, sohbet_item in enumerate(hafiza_verisi["sohbetler"]):
        etiket = f"🌸 {sohbet_item['baslik']}" if sohbet_item["id"] == aktif_sohbet["id"] else f"💬 {sohbet_item['baslik']}"
        scol1, scol2 = st.columns([0.82, 0.18])
        if scol1.button(etiket, key=f"sec_{sohbet_item['id']}", use_container_width=True):
            hafiza_verisi["aktif_sohbet_id"] = sohbet_item["id"]
            st.session_state.silme_onayi = None
            hafiza_kaydet(hafiza_verisi)
            st.rerun()
        if scol2.button("🗑️", key=f"sil_btn_{sohbet_item['id']}"):
            st.session_state.silme_onayi = ("sohbet", sohbet_item["id"])
        if st.session_state.silme_onayi == ("sohbet", sohbet_item["id"]):
            st.warning(f"**'{sohbet_item['baslik']}'** silinsin mi?")
            oc1, oc2 = st.columns(2)
            if oc1.button("✅ Sil", key=f"evet_s_{sohbet_item['id']}", use_container_width=True):
                sb_sohbet_sil(sohbet_item["id"])
                hafiza_verisi["sohbetler"].pop(s_idx)
                if not hafiza_verisi["sohbetler"]:
                    yeni_oda = yeni_sohbet_olustur()
                    sb_yeni_sohbet_ekle(yeni_oda["id"], yeni_oda["baslik"])
                    hafiza_verisi["sohbetler"] = [yeni_oda]
                hafiza_verisi["aktif_sohbet_id"] = hafiza_verisi["sohbetler"][0]["id"]
                st.session_state.silme_onayi = None
                hafiza_kaydet(hafiza_verisi)
                st.rerun()
            if oc2.button("❌ İptal", key=f"ipt_s_{sohbet_item['id']}", use_container_width=True):
                st.session_state.silme_onayi = None
                st.rerun()

    with st.expander("✏️ Aktif Sohbet Başlığını Düzenle"):
        yeni_b = st.text_input("Başlık", value=aktif_sohbet["baslik"], label_visibility="collapsed")
        if st.button("Kaydet", use_container_width=True) and yeni_b.strip():
            aktif_sohbet["baslik"] = yeni_b.strip()
            sb_baslik_guncelle(aktif_sohbet["id"], aktif_sohbet["baslik"])
            hafiza_kaydet(hafiza_verisi)
            st.rerun()

    st.divider()
    ruh_hali = st.selectbox("🎭 Pixie'nin Modu", ["⚖️ Otomatik (Duruma Göre)", "📚 Sınav & Ders Modu", "☕ Kahve & Sohbet Modu"])
    sadece_dinle = st.toggle("🤫 Sadece Dinle (Sessizlik Modu)", value=False)
    otomatik_seslendir = st.toggle("🔊 Cevapları Otomatik Seslendir", value=False)

    st.divider()
    st.header("📚 Ders Notları (RAG)")
    secili_ders = st.selectbox("🎯 Aktif Ders Filtresi", DERSLER)
    yuklenen_dosyalar = st.file_uploader(
        "Seçili derse not yükle (PDF/TXT)",
        type=["pdf", "txt"],
        accept_multiple_files=True,
        label_visibility="collapsed"
    )
    not_parcalari = []
    if yuklenen_dosyalar:
        kayit_dersi = secili_ders if secili_ders != "📚 Tümü" else "📝 Genel Ders Notları"
        for d in yuklenen_dosyalar:
            not_parcalari.extend(dosya_parcala_cached(d.getvalue(), d.name, kayit_dersi))
        st.success(f"📑 {len(yuklenen_dosyalar)} dosya, {len(not_parcalari)} aranabilir parçaya bölündü.")

    st.divider()
    st.header("📝 Hızlı Quiz & Hata Arşivi")
    quiz_soru_sayisi = st.slider("Soru sayısı", 1, 5, 3)
    if st.button("🚀 Seçili Dersten Quiz Başlat", use_container_width=True):
        with st.spinner("Sorular hazırlanıyor... ✨"):
            kaynak = rag_baglami_olustur(not_parcalari[:8]) if not_parcalari else ""
            hedef = secili_ders if secili_ders != "📚 Tümü" else "Biyomedikal ve Tıbbi Dokümantasyon"
            st.session_state.aktif_quiz = quiz_uret(client, MODELLER, hedef, kaynak, quiz_soru_sayisi)
            st.session_state.quiz_cevaplari = {}
        st.rerun()

    if hafiza_verisi["takildigi_konular"]:
        for h_i, h_konu in enumerate(hafiza_verisi["takildigi_konular"]):
            hc1, hc2 = st.columns([0.85, 0.15])
            hc1.markdown(f"⚠️ {h_konu}")
            if hc2.button("❌", key=f"sil_hata_{h_i}"):
                silinen_konu = hafiza_verisi["takildigi_konular"].pop(h_i)
                if "srs_konular" in hafiza_verisi and silinen_konu in hafiza_verisi["srs_konular"]:
                    del hafiza_verisi["srs_konular"][silinen_konu]
                hafiza_kaydet(hafiza_verisi)
                st.rerun()
    else:
        st.caption("Henüz hata arşivinde konu yok ✨")

    st.divider()
    st.header("🧠 Hafıza Paneli")
    for i, not_item in enumerate(hafiza_verisi["profil"]):
        c1, c2 = st.columns([0.85, 0.15])
        c1.markdown(f"• {not_item}")
        if c2.button("❌", key=f"sil_not_{i}"):
            silinen = hafiza_verisi["profil"].pop(i)
            sb_hafiza_notu_sil(silinen)
            hafiza_kaydet(hafiza_verisi)
            st.rerun()

# --- 6. ÜST BAR, LIVE PANEL & BAŞLIK ---
u1, u2, u3 = st.columns([0.34, 0.33, 0.33])
if u1.button("☰ Sohbetler", use_container_width=True):
    st.session_state.menu_tetik = st.session_state.get("menu_tetik", 0) + 1
    components.html(f"""
        <script>
        // Tetik: {st.session_state.menu_tetik}
        const doc = window.parent.document;
        const btn = doc.querySelector('[data-testid="stSidebarCollapsedControl"] button')
                 || doc.querySelector('[data-testid="collapsedControl"] button')
                 || doc.querySelector('[data-testid="stExpandSidebarButton"]')
                 || doc.querySelector('button[aria-label*="sidebar" i]')
                 || doc.querySelector('button[aria-label*="Open" i]');
        if (btn) btn.click();
        </script>
    """, height=0)
if u2.button("⏹️ Live Kapat" if st.session_state.live_aktif else "🎙️ Live Modu", use_container_width=True):
    if st.session_state.live_aktif:
        hafiza_verisi = srs_normalize(hafiza_yukle(zorla_buluttan=True))
        aktif_sohbet = aktif_sohbeti_bul(hafiza_verisi)
        for n in live_hafiza_cikar(aktif_sohbet["mesajlar"][-20:], hafiza_verisi["profil"]):
            if n not in hafiza_verisi["profil"]:
                hafiza_verisi["profil"].append(n)
                sb_hafiza_notu_ekle(n)
        hafiza_kaydet(hafiza_verisi)
    st.session_state.live_aktif = not st.session_state.live_aktif
    st.rerun()
if u3.button("➕ Yeni Sohbet", use_container_width=True):
    yeni_oda = yeni_sohbet_olustur()
    sb_yeni_sohbet_ekle(yeni_oda["id"], yeni_oda["baslik"])
    hafiza_verisi["sohbetler"].insert(0, yeni_oda)
    hafiza_verisi["aktif_sohbet_id"] = yeni_oda["id"]
    hafiza_kaydet(hafiza_verisi)
    st.rerun()

if st.session_state.live_aktif:
    live_ders_ozeti = rag_baglami_olustur(not_parcalari[:5]) if not_parcalari else ""
    canli_sohbet_paneli_ciz(
        gemini_ephemeral_token_uret(client),
        hafiza_verisi["profil"],
        hafiza_verisi["takildigi_konular"],
        live_ders_ozeti,
        SUPABASE_URL,
        SUPABASE_KEY,
        aktif_sohbet["id"],
        aktif_sohbet["baslik"]
    )

st.markdown(f"""
    <div class="pixie-header">
        <p class="pixie-title">🧚‍♀️ {html.escape(YAPAY_ZEKA_ADI)} • {html.escape(aktif_sohbet['baslik'])}</p>
        <p class="pixie-subtitle">{html.escape(st.session_state.gunun_notu)}</p>
    </div>
""", unsafe_allow_html=True)

if sadece_dinle:
    st.info("🤫 **Sessizlik Modu Aktif:** Sadece kaydediyorum, cevap vermeyeceğim.")

if not aktif_sohbet["mesajlar"] and not st.session_state.live_aktif:
    selam_sozu = tr_selamla()
    st.markdown(f"""
        <div class="welcome-card">
            <h3>{selam_sozu} Defne! 🌸🐰</h3>
            <p><b>"araştır: ..."</b> yazarak güvenilir arama yapabilir ya da <b>🎙️ Live Modu</b> ile canlı konuşabilirsin ✨</p>
        </div>
    """, unsafe_allow_html=True)

# --- 7. SOHBET AKIŞI ---
srs_bildirim_karti_ciz(hafiza_verisi, hafiza_kaydet)
quiz_panelini_ciz(hafiza_verisi, hafiza_kaydet)

def mesaji_ciz(metin_icerik):
    if "[[CEVAP:" in metin_icerik and "]]" in metin_icerik:
        soru_kismi, kalan = metin_icerik.split("[[CEVAP:", 1)
        gizli_cevap, devam = kalan.split("]]", 1)
        if soru_kismi.strip():
            st.markdown(soru_kismi.strip())
        with st.expander("💡 Cevabı Gör (Mini Quiz Kartı)"):
            st.success(gizli_cevap.strip())
        if devam.strip():
            st.markdown(devam.strip())
    else:
        st.markdown(metin_icerik)

for idx, mesaj in enumerate(aktif_sohbet["mesajlar"]):
    with st.chat_message(mesaj["rol"], avatar="🐰" if mesaj["rol"] == "user" else "🧚‍♀️"):
        if mesaj.get("zaman"):
            st.caption(mesaj["zaman"])
        mesaji_ciz(mesaj["icerik"])
        if mesaj["rol"] == "assistant":
            cache_key = f"{aktif_sohbet['id']}_{idx}"
            if st.button("🔊 Sesli Dinle", key=f"ses_{cache_key}"):
                with st.spinner("Ses hazırlanıyor... 🎵"):
                    st.session_state.ses_onbellegi[cache_key] = metni_sese_cevir(mesaj["icerik"])
            if cache_key in st.session_state.ses_onbellegi and st.session_state.ses_onbellegi[cache_key]:
                st.audio(st.session_state.ses_onbellegi[cache_key], format="audio/mp3", autoplay=(st.session_state.otomatik_ses_index == cache_key))
                if st.session_state.otomatik_ses_index == cache_key:
                    st.session_state.otomatik_ses_index = None

# --- 8. MESAJ ÇUBUĞU ---
try:
    girdi = st.chat_input(f"{YAPAY_ZEKA_ADI}'ye yaz, 'araştır: ...' de veya dosya ekle... ✨", accept_file="multiple", accept_audio=True)
except TypeError:
    girdi = st.chat_input(f"{YAPAY_ZEKA_ADI}'ye yaz... ✨")

if girdi:
    simdi = tr_simdi().strftime("%d.%m.%Y %H:%M")
    selam_sozu = tr_selamla()
    metin = girdi if isinstance(girdi, str) else (getattr(girdi, "text", "") or "")
    eklenen_dosyalar = [] if isinstance(girdi, str) else (getattr(girdi, "files", []) or [])
    ses_kaydi = None if isinstance(girdi, str) else getattr(girdi, "audio", None)

    etiketler = (["🎙️ *[Sesli mesaj]*"] if ses_kaydi else []) + [f"📎 *{d.name}*" for d in eklenen_dosyalar]
    kayit_metni = (" ".join(etiketler) + ("\n\n" + metin if metin else "")).strip()

    if not aktif_sohbet["mesajlar"]:
        aktif_sohbet["baslik"] = akilli_baslik_uret(metin) if metin.strip() else "Yeni Sohbet 📎"
        sb_baslik_guncelle(aktif_sohbet["id"], aktif_sohbet["baslik"])

    aktif_sohbet["mesajlar"].append({"rol": "user", "icerik": kayit_metni, "zaman": simdi})
    sb_mesaj_ekle(aktif_sohbet["id"], "user", kayit_metni, simdi)
    # Kullanıcı mesajını beklemeden anında ekranda göster
    with st.chat_message("user", avatar="🐰"):
        st.caption(simdi)
        st.markdown(kayit_metni)

    if sadece_dinle:
        hafiza_kaydet(hafiza_verisi)
        st.rerun()

    mesaj_kucuk = metin.lower()
    st.session_state.anlatim_sayaci = min(st.session_state.anlatim_sayaci + 1, 3) if any(k in mesaj_kucuk for k in ANLAMAMA_TETIKLEYICILERI) else 0
    mod_t = "SINAV MODU: Net ol." if "Sınav" in ruh_hali else ("SOHBET MODU: Sıcak ve bol emojili ol." if "Kahve" in ruh_hali else "OTOMATİK MOD.")

    ilgili_parcalar = notlarda_ara(metin, not_parcalari, secili_ders, top_k=4)
    aktif_ders_metni = rag_baglami_olustur(ilgili_parcalar)

    SISTEM_TALIMATI = sohbet_sistem_talimati(
        simdi, selam_sozu, mod_t, "", STRATEJI_HARITASI[st.session_state.anlatim_sayaci],
        hafiza_verisi["profil"], hafiza_verisi["takildigi_konular"], aktif_ders_metni
    )

    with st.chat_message("assistant", avatar="🧚‍♀️"):
        son_gecmis = [types.Content(role="user" if m["rol"] == "user" else "model", parts=[types.Part.from_text(text=m["icerik"])]) for m in aktif_sohbet["mesajlar"][-60:-1]]
        son_parcalar = []
        if ses_kaydi:
            son_parcalar.append(types.Part.from_bytes(data=ses_kaydi.getvalue(), mime_type=ses_kaydi.type or "audio/wav"))
        for d in eklenen_dosyalar:
            if (d.type or "").startswith(("image/", "audio/")) or d.type == "application/pdf":
                son_parcalar.append(types.Part.from_bytes(data=d.getvalue(), mime_type=d.type))
            else:
                son_parcalar.append(types.Part.from_text(text=f"[{d.name}]:\n{d.getvalue().decode('utf-8', errors='ignore')[:15000]}"))
        son_parcalar.append(types.Part.from_text(text=metin or "Gönderdiğim içeriği incele."))
        son_gecmis.append(types.Content(role="user", parts=son_parcalar))

        yer_tutucu = st.empty()
        tam_cevap = ""
        if metin.strip().lower().startswith("araştır"):
            yer_tutucu.markdown("🔍 *Güvenilir kaynaklar taranıyor...* 🌐✨")
            tam_cevap = guvenilir_arastir(metin.strip(), hafiza_verisi["profil"]) or ""

        def hafizaya_kaydet(bilgi: str, kategori: str = "genel") -> str:
            """Kullanıcı hakkında söylenen yeni kalıcı bilgileri (kişi, ders, tercih, plan) Supabase memories tablosuna kaydeder."""
            temiz_bilgi = str(bilgi).strip()
            if temiz_bilgi and temiz_bilgi not in hafiza_verisi["profil"]:
                hafiza_verisi["profil"].append(temiz_bilgi)
                sb_hafiza_notu_ekle(temiz_bilgi, kategori or "genel")
                st.toast(f"🧠 Hafızaya kaydedildi: {temiz_bilgi}")
                return "Bilgi kalıcı bulut hafızaya başarıyla kaydedildi."
            return "Bu bilgi zaten hafızada kayıtlı."

        if not tam_cevap:
            for model_adi in MODELLER:
                try:
                    tam_cevap = ""
                    aktif_araclar = [hafizaya_kaydet]
                    if "araştır" in mesaj_kucuk:
                        aktif_araclar.append(types.Tool(google_search=types.GoogleSearch()))

                    cfg = types.GenerateContentConfig(
                        system_instruction=SISTEM_TALIMATI,
                        temperature=1.0,
                        max_output_tokens=600 if "Sohbet" in ruh_hali else 1500,
                        tools=aktif_araclar
                    )

                    for parca in client.models.generate_content_stream(model=model_adi, contents=son_gecmis, config=cfg):
                        if parca.text:
                            tam_cevap += parca.text
                            yer_tutucu.markdown(tam_cevap.split("[[NOT:")[0].split("[[HATA:")[0].split("[[CEVAP:")[0].strip() + "▌")
                    if tam_cevap.strip():
                        break
                except Exception as e:
                    logger.warning("Model hatası (%s): %s", model_adi, e)

        temiz_satirlar = []
        for satir in tam_cevap.splitlines():
            if "[[HATA:" in satir:
                yeni_hata = satir.split("[[HATA:")[1].split("]]")[0].strip()
                if yeni_hata:
                    srs_konu_ekle(hafiza_verisi, yeni_hata)
            elif "[[NOT:" not in satir:
                temiz_satirlar.append(satir)

        son_metin = "\n".join(temiz_satirlar).strip() or "Küçük bir bağlantı aksaklığı oldu, tekrar dener misin? 🌸"
        yer_tutucu.empty()
        mesaji_ciz(son_metin)

        aktif_sohbet["mesajlar"].append({"rol": "assistant", "icerik": son_metin, "zaman": simdi})
        sb_mesaj_ekle(aktif_sohbet["id"], "assistant", son_metin, simdi)
        hafiza_kaydet(hafiza_verisi)

        if otomatik_seslendir:
            ck = f"{aktif_sohbet['id']}_{len(aktif_sohbet['mesajlar']) - 1}"
            st.session_state.ses_onbellegi[ck] = metni_sese_cevir(son_metin)
            st.session_state.otomatik_ses_index = ck

        st.rerun()
