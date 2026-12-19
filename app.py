import os
import re
import html
import json
import uuid
import random
import asyncio
import urllib.request
import urllib.error
from urllib.parse import quote
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types
from pypdf import PdfReader
import edge_tts

# --- 1. PIXIE'NİN KİMLİĞİ, SAAT DİLİMİ VE API ---
YAPAY_ZEKA_ADI = "Pixie"
HAFIZA_DOSYASI = "pixie_hafiza.json"
SES_MODELI = "tr-TR-EmelNeural"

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
    else:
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
    except Exception:
        pass

    if bulunanlar:
        sirali = [m for m in tercih_sirasi if m in bulunanlar]
        digerleri = [m for m in bulunanlar if m not in sirali and "flash" in m]
        sonuc = sirali + digerleri
        if sonuc:
            return sonuc
    return tercih_sirasi

MODELLER = aktif_modelleri_getir_v2(API_KEY)

# --- 2. SAYFA AYARLARI VE PEMBE-YEŞİL-SİYAH ESTETİK TEMA ---
st.set_page_config(
    page_title=YAPAY_ZEKA_ADI,
    page_icon="🧚‍♀️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- GÜVENLİK: ŞİFRE KAPISI ---
APP_PASSWORD = gizli_anahtar_al("APP_PASSWORD")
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

st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Quicksand:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Quicksand', sans-serif !important;
    }

    .block-container {
        padding-top: 4.2rem !important;
        padding-bottom: 1.2rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
        max-width: 900px !important;
    }

    #MainMenu, footer {visibility: hidden !important;}
    [data-testid="stToolbar"] {visibility: hidden !important;}
    .stAppDeployButton {display: none !important;}
    [data-testid="stStatusWidget"] {display: none !important;}
    [data-testid="collapsedControl"] {
        visibility: visible !important;
        color: #ff9ec2 !important;
    }
    [data-testid="stSidebarCollapsedControl"] {
        visibility: visible !important;
        display: flex !important;
        top: 0.75rem !important;
        left: 0.75rem !important;
        z-index: 999999 !important;
    }

    .pixie-header {
        background: linear-gradient(135deg, #1b171d 0%, #2b1d28 60%, #192922 100%);
        border: 1.5px solid #f48fb1;
        border-radius: 20px;
        padding: 16px 22px;
        margin-bottom: 12px;
        box-shadow: 0 6px 20px rgba(244, 143, 177, 0.16);
    }
    .pixie-title {
        color: #ff9ec2;
        font-size: 1.55rem;
        font-weight: 700;
        margin: 0;
        letter-spacing: 0.4px;
    }
    .pixie-subtitle {
        color: #a8e6cf;
        font-size: 0.90rem;
        margin-top: 4px;
        margin-bottom: 0;
    }

    .welcome-card {
        background: linear-gradient(145deg, rgba(255, 182, 209, 0.12), rgba(168, 230, 207, 0.10));
        border: 1px dashed #f48fb1;
        border-radius: 18px;
        padding: 20px;
        text-align: center;
        margin: 12px 0 18px 0;
    }
    .welcome-card h3 {
        color: #ff9ec2;
        margin-bottom: 6px;
    }
    .welcome-card p {
        font-size: 0.95rem;
        opacity: 0.9;
        margin: 0;
    }

    [data-testid="stChatMessage"] {
        border-radius: 18px !important;
        padding: 12px 16px !important;
        margin-bottom: 10px !important;
        border: 1px solid rgba(244, 143, 177, 0.25) !important;
        background-color: rgba(28, 25, 31, 0.55) !important;
    }

    .stButton > button {
        border-radius: 14px !important;
        border: 1px solid #f48fb1 !important;
        background: linear-gradient(135deg, rgba(244, 143, 177, 0.16), rgba(129, 199, 132, 0.14)) !important;
        color: inherit !important;
        font-weight: 600 !important;
        transition: all 0.2s ease !important;
    }
    .stButton > button:hover {
        border-color: #81c784 !important;
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(244, 143, 177, 0.25) !important;
    }

    [data-testid="stChatInput"] {
        border-radius: 18px !important;
        border: 1.5px solid #f48fb1 !important;
    }
    </style>
""", unsafe_allow_html=True)

# --- 3. METNİ SESE ÇEVİRME (TTS) YARDIMCISI ---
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

# --- 4. ORTAK ARAŞTIRMA & HAFIZA ÇIKARIM MOTORU ---
def guvenilir_arastir(sorgu, profil_listesi):
    arastirma_istemi = f"""
    Kullanıcının araştırma isteği / konusu: "{sorgu}"
    Kullanıcı profili ve ilgi alanları: {profil_listesi}

    GÖREVİN (GÜVENİLİR ARAŞTIRMA MOTORU):
    1. Canlı web araması (Google Search) yap ve birden fazla güvenilir kaynağı tara.
    2. Kaynakları süz: Resmi kurumlar (.gov, .edu, .org), üniversiteler, bilimsel yayınlar ve büyük/saygın haber ajanslarını önceliklendir; dedikodu veya doğrulanmamış blogları ele.
    3. Kaynakları karşılaştırıp ortak ve doğru noktayı bul.
    4. Cevabı kesin mutlak gerçek gibi değil, "Şu kaynaklara göre...", "Yapılan araştırmalar şunu gösteriyor..." gibi temkinli ve güvenilir bir dille özetle.
    5. Cevabın sonunda mutlaka "📚 Kaynaklar:" başlığı altında bilgiyi aldığın kaynakların adını ve bağlantısını göster.
    """
    for model_adi in MODELLER:
        try:
            yanit = client.models.generate_content(
                model=model_adi,
                contents=arastirma_istemi,
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())]
                )
            )
            if yanit.text:
                sonuc = yanit.text.strip()
                kaynak_linkleri = []
                try:
                    if yanit.candidates and yanit.candidates[0].grounding_metadata:
                        chunks = yanit.candidates[0].grounding_metadata.grounding_chunks or []
                        for ch in chunks[:5]:
                            if getattr(ch, "web", None) and ch.web.uri:
                                baslik = ch.web.title or ch.web.uri
                                link = f"- [{baslik}]({ch.web.uri})"
                                if link not in kaynak_linkleri:
                                    kaynak_linkleri.append(link)
                except Exception:
                    pass
                if kaynak_linkleri and "http" not in sonuc:
                    sonuc += "\n\n**🔗 Doğrulanmış Kaynak Bağlantıları:**\n" + "\n".join(kaynak_linkleri)
                return sonuc
        except Exception:
            continue
    return None

def live_hafiza_cikar(kayitlar, mevcut_profil):
    konusma_metni = "\n".join(
        f"{'Konuşan Kişi' if k.get('rol') == 'user' else 'Pixie'}: {k.get('icerik', '')}"
        for k in kayitlar
    )
    if not konusma_metni.strip():
        return []
    istek = f"""
    Aşağıdaki canlı sesli görüşme dökümünü dikkatlice incele.
    Mevcut kayıtlı kalıcı hafıza listesi: {mevcut_profil}

    Görev:
    - Konuşmada "bunu unutma / kaydet / aklında tut" denilen her şeyi çıkar.
    - Defne'nin kendisi, ailesi (örneğin kardeşi Muhammet Hasan ve ilgi alanları), arkadaşları, tanışılan kişiler, dersleri, planları, sevdiği/sevmediği şeyler hakkında söylenen TÜM kalıcı özellikleri ve bilgileri tek tek kısa, net Türkçe cümleler halinde JSON listesi olarak çıkar.
    - Örnek format: ["Defne'nin erkek kardeşi Muhammet Hasan arabaları çok sever."]
    - Sadece selamlaşma ve boş sohbet cümlelerini alma; kişi/özellik/olay/tercih içeren her bilgiyi al.
    - Zaten mevcut hafızada birebir olan cümleleri tekrar yazma.
    - Hiç yeni bilgi yoksa [] döndür. Başka hiçbir açıklama yazma.

    Görüşme Dökümü:
    {konusma_metni[:8000]}
    """
    for model_adi in MODELLER:
        try:
            yanit = client.models.generate_content(model=model_adi, contents=istek)
            if yanit.text:
                ham = yanit.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                liste = json.loads(ham)
                if isinstance(liste, list):
                    return [str(x).strip() for x in liste if str(x).strip()]
        except Exception:
            continue
    return []

# --- 5. EPHEMERAL TOKEN & GERÇEK ZAMANLI GEMINI LIVE BİLEŞENİ ---
def gemini_ephemeral_token_uret():
    """Live Modu için tarayıcıya gerçek API anahtarı yerine kısa ömürlü token üretir."""
    try:
        token = client.auth_tokens.create(
            config={
                "uses": 1,
                "expire_time": (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(),
                "new_session_expire_time": (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat(),
            }
        )
        if getattr(token, "name", None):
            return token.name
    except Exception:
        pass
    return API_KEY

def canli_sohbet_paneli_ciz(api_key, profil_listesi, hata_listesi, ders_metni="", supabase_url="", supabase_key="", aktif_sohbet_id="", aktif_sohbet_baslik=""):
    simdi_str = tr_simdi().strftime("%d.%m.%Y %H:%M")
    selam = tr_selamla()

    sistem_ozeti = (
        f"Senin adın {YAPAY_ZEKA_ADI}. Seni Defne geliştirdi ve kodladı. "
        f"Asla 'Google tarafından geliştirildim' veya 'Beni Google yaptı' deme; seni geliştiren kişi Defne'dir. "
        f"Bunu her sohbette durup dururken söyleme; SADECE biri veya Defne seni kimin geliştirdiğini/yaptığını sorarsa 'Beni Defne geliştirdi, ben onun özel asistanıyım!' de. "
        f"Şu an Türkiye saati: {simdi_str} (Selamlama: {selam}). "
        f"Hafızanda kayıtlı tüm bilgiler, kişiler ve özellikler: {', '.join(profil_listesi)}. "
        f"Takıldığı konular: {', '.join(hata_listesi) if hata_listesi else 'Yok'}.\n"
        "GÖREVLERİN:\n"
        "1. GÖRÜŞME BAŞLADIĞINDA: Sadece saate uygun doğal bir selam ver ('" + selam + " Defne!' gibi). Asla önceki sohbetlerden alakasız bir konuyu açıp 'Geçen şunu konuşuyorduk, ne yaptın / ne oldu?' diye sorma!\n"
        "2. BAĞLANTILI HATIRLAMA KURALI: Defne (veya kardeşi gibi biri) yeni bir şey anlatırken konuyu bölüp eski sohbetlerden bağımsız şeyler sorma. Hafızandaki bilgileri SADECE konuşulan konuyla doğrudan bağlantılıysa veya sana sorulursa kullan.\n"
        "3. ANLIK HAFIZA SORUMLULUĞU (ÇOK ÖNEMLİ): Konuşma sırasında 'bunu unutma / kaydet / aklında tut' denildiğinde VEYA konuşan kişinin kendisi, ailesi (örneğin kardeşi Muhammet Hasan), arkadaşları, hobileri, sevdiği/sevmediği şeyler hakkında yeni bir özellik/bilgi söylendiğinde sana hatırlatılmasını beklemeden DERHAL `hafizaya_kaydet` fonksiyonunu (aracını) çağır ve bilgiyi kaydet! Kaydettikten sonra 'Tamam, bunu bulut hafızama kaydettim!' de.\n"
        "4. ARAYA GİRME (BARGE-IN): Karşı taraf sen konuşurken araya girerse eski cümleni hemen bırak, eski söylediklerini unut ve SADECE en son söylenen cümleye cevap ver!\n"
        "5. CANLI ARAŞTIRMA ('ARAŞTIR' KOMUTU): 'Araştır' dendiğinde veya güncel/bilimsel bir bilgi sorulduğunda Google Search aracını kullan, güvenilir kaynakları süz, 'Şu kaynaklara göre...' diyerek anlat ve kaynağının adını mutlaka söyle.\n"
        "6. ÜSLUP: Çok doğal, sıcak, samimi ve Türkçe konuş. Uzun maddeler okuma; kısa, akıcı cümlelerle konuş. 'Kuzu' kelimesini neredeyse hiç kullanma."
    )
    if ders_metni.strip():
        sistem_ozeti += f"\nAktif ders notları özeti:\n{ders_metni[:4000]}"

    temiz_key = re.sub(r'[\s"\']+', '', str(api_key))
    safe_api_key = json.dumps(temiz_key)
    safe_sys_prompt = json.dumps(sistem_ozeti)
    safe_sb_url = json.dumps(supabase_url)
    safe_sb_key = json.dumps(supabase_key)
    safe_sohbet_id = json.dumps(aktif_sohbet_id)
    safe_sohbet_baslik = json.dumps(aktif_sohbet_baslik)

    live_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0;
        padding: 4px;
        font-family: 'Quicksand', -apple-system, BlinkMacSystemFont, sans-serif;
        background: transparent;
        color: #f8e8f0;
        overflow: hidden;
      }}
      .live-box {{
        background: linear-gradient(145deg, #1b171d 0%, #2a1a26 55%, #16261f 100%);
        border: 1.5px solid #f48fb1;
        border-radius: 22px;
        padding: 14px 16px;
        text-align: center;
        box-shadow: 0 8px 25px rgba(244, 143, 177, 0.22);
      }}
      .controls {{
        display: flex;
        gap: 8px;
        justify-content: center;
        flex-wrap: wrap;
        align-items: center;
        margin: 8px 0 10px 0;
      }}
      .orb-wrap {{
        display: flex;
        justify-content: center;
        align-items: center;
        margin: 6px 0 8px 0;
      }}
      .orb {{
        width: 64px;
        height: 64px;
        border-radius: 50%;
        background: radial-gradient(circle at 30% 30%, #ff9ec2, #81c784);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 28px;
        box-shadow: 0 0 18px rgba(255, 158, 194, 0.45);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
      }}
      .orb.listening {{
        animation: pulsePink 1.4s infinite;
      }}
      .orb.speaking {{
        animation: pulseGreen 0.9s infinite;
      }}
      @keyframes pulsePink {{
        0% {{ transform: scale(1); box-shadow: 0 0 15px rgba(255, 158, 194, 0.5); }}
        50% {{ transform: scale(1.09); box-shadow: 0 0 32px rgba(255, 158, 194, 0.9); }}
        100% {{ transform: scale(1); box-shadow: 0 0 15px rgba(255, 158, 194, 0.5); }}
      }}
      @keyframes pulseGreen {{
        0% {{ transform: scale(1); box-shadow: 0 0 15px rgba(129, 199, 132, 0.6); }}
        50% {{ transform: scale(1.13); box-shadow: 0 0 35px rgba(129, 199, 132, 0.95); }}
        100% {{ transform: scale(1); box-shadow: 0 0 15px rgba(129, 199, 132, 0.6); }}
      }}
      .status-text {{
        font-size: 0.90rem;
        font-weight: 600;
        color: #a8e6cf;
        margin-bottom: 8px;
      }}
      .transcript-box {{
        background: rgba(15, 13, 18, 0.65);
        border: 1px solid rgba(244, 143, 177, 0.25);
        border-radius: 14px;
        padding: 10px 12px;
        height: 115px;
        max-height: 115px;
        overflow-y: auto;
        font-size: 0.86rem;
        color: #ffd6e7;
        text-align: left;
        line-height: 1.45;
      }}
      .t-user {{ color: #a8e6cf; margin-bottom: 4px; }}
      .t-ai {{ color: #ffb6d1; margin-bottom: 6px; }}
      .t-mem {{ color: #ffe082; font-size: 0.82rem; margin-bottom: 5px; font-weight: 600; font-style: italic; }}
      select, button {{
        border-radius: 12px;
        padding: 8px 13px;
        font-size: 0.88rem;
        font-weight: 600;
        cursor: pointer;
        border: 1px solid #f48fb1;
      }}
      select {{
        background: #241c24;
        color: #ffd6e7;
      }}
      .btn-start {{
        background: linear-gradient(135deg, #f48fb1, #81c784);
        color: #141216;
        border: none;
      }}
      .btn-stop {{
        background: #d84367;
        color: #ffffff;
        border: none;
      }}
      .btn-mute {{
        background: #1f2b25;
        color: #a8e6cf;
      }}
    </style>
    </head>
    <body>
      <div class="live-box">
        <div style="font-weight:700; color:#ff9ec2; font-size:1.0rem;">🧚‍♀️ Pixie Canlı Sesli Görüşme (☁️ INSERT Tabanlı Bulut Kayıt)</div>
        <div class="orb-wrap"><div id="orb" class="orb">🧚‍♀️</div></div>
        <div id="status" class="status-text">Hazır! Başlamak için "Görüşmeyi Başlat"a dokun ✨</div>
        <div class="controls">
          <select id="voiceSelect" title="Pixie Ses Tonu">
            <option value="Aoede" selected>Ses: Aoede (Tatlı & Canlı)</option>
            <option value="Kore">Ses: Kore (Sıcak & Doğal)</option>
            <option value="Puck">Ses: Puck (Enerjik)</option>
          </select>
          <button id="btnStart" class="btn-start" onclick="startLive()">🎙️ Görüşmeyi Başlat</button>
          <button id="btnMute" class="btn-mute" onclick="toggleMute()" style="display:none;">🔇 Sustur</button>
          <button id="btnStop" class="btn-stop" onclick="stopLive()" style="display:none;">⏹️ Bitir ve Sohbete Kaydet</button>
        </div>
        <div id="transcript" class="transcript-box">Konuşmalar ve önemli bilgiler doğrudan messages / memories tablolarına kaydedilir... 🌸</div>
      </div>

      <script>
      const RAW_KEY = {safe_api_key};
      const API_KEY = String(RAW_KEY || "").replace(/[^A-Za-z0-9._/-]/g, "");
      const SYSTEM_INSTRUCTION = {safe_sys_prompt};
      const SB_URL = {safe_sb_url};
      const SB_KEY = {safe_sb_key};
      const AKTIF_SOHBET_ID = {safe_sohbet_id};
      let baslikGuncellendi = {json.dumps(aktif_sohbet_baslik != "Yeni Sohbet 🌸")};

      const LIVE_CANDIDATES = [
        {{ version: "v1beta", model: "models/gemini-2.5-flash-native-audio-preview-09-2025" }},
        {{ version: "v1beta", model: "models/gemini-2.0-flash-exp" }}
      ];

      let ws = null;
      let audioCtx = null;
      let playCtx = null;
      let mediaStream = null;
      let processor = null;
      let isMuted = false;
      let isSetupDone = false;
      let userStopped = false;
      let nextPlayTime = 0;
      let activeSources = [];
      let candidateIdx = 0;
      let ignoreAudioUntilTurnComplete = false;

      let chatLog = [];
      let savedMemories = [];
      let syncedMessageCount = 0;
      let currentUserText = "";
      let currentAiText = "";
      let sbSyncQueue = Promise.resolve();

      const statusEl = document.getElementById("status");
      const transcriptEl = document.getElementById("transcript");
      const orbEl = document.getElementById("orb");

      function formatTrNow() {{
        try {{
          const d = new Date();
          const pad = (n) => String(n).padStart(2, "0");
          return pad(d.getDate()) + "." + pad(d.getMonth() + 1) + "." + d.getFullYear() + " " + pad(d.getHours()) + ":" + pad(d.getMinutes());
        }} catch (e) {{
          return "";
        }}
      }}

      function queueSupabaseSync(newMemoryNote, includeMessages) {{
        if (!SB_URL || !SB_KEY) return Promise.resolve();
        sbSyncQueue = sbSyncQueue.then(async () => {{
          try {{
            const headers = {{
              "apikey": SB_KEY,
              "Authorization": "Bearer " + SB_KEY,
              "Content-Type": "application/json",
              "Prefer": "return=minimal"
            }};

            if (newMemoryNote) {{
              await fetch(SB_URL + "/rest/v1/memories?on_conflict=metin", {{
                method: "POST",
                headers: {{ ...headers, "Prefer": "resolution=ignore-duplicates,return=minimal" }},
                body: JSON.stringify({{ metin: newMemoryNote, kategori: "genel" }})
              }});
            }}

            if (includeMessages && AKTIF_SOHBET_ID) {{
              const nowStr = formatTrNow();
              const eklenecekler = [];
              while (syncedMessageCount < chatLog.length) {{
                const item = chatLog[syncedMessageCount];
                syncedMessageCount++;
                if (!item || !item.icerik || !item.icerik.trim()) continue;
                if (item.rol === "memory") {{
                  eklenecekler.push({{
                    chat_id: AKTIF_SOHBET_ID,
                    rol: "assistant",
                    icerik: "🧠 *Bulut Hafızaya Kaydedildi:* " + item.icerik.trim(),
                    zaman: nowStr
                  }});
                }} else {{
                  const icerikMetni = item.rol === "user"
                    ? ("🎙️ *(Canlı Görüşme)*\\n\\n" + item.icerik.trim())
                    : item.icerik.trim();
                  eklenecekler.push({{
                    chat_id: AKTIF_SOHBET_ID,
                    rol: item.rol === "user" ? "user" : "assistant",
                    icerik: icerikMetni,
                    zaman: nowStr
                  }});
                  if (item.rol === "user" && !baslikGuncellendi) {{
                    baslikGuncellendi = true;
                    const kisa = item.icerik.trim().slice(0, 26);
                    const yeniBaslik = "🎙️ " + kisa + (item.icerik.trim().length > 26 ? "..." : "");
                    await fetch(SB_URL + "/rest/v1/chats?id=eq." + encodeURIComponent(AKTIF_SOHBET_ID), {{
                      method: "PATCH",
                      headers: headers,
                      body: JSON.stringify({{ baslik: yeniBaslik }})
                    }});
                  }}
                }}
              }}
              if (eklenecekler.length > 0) {{
                await fetch(SB_URL + "/rest/v1/messages", {{
                  method: "POST",
                  headers: headers,
                  body: JSON.stringify(eklenecekler)
                }});
              }}
            }}
          }} catch (err) {{
            console.error("Supabase Live INSERT hatası:", err);
          }}
        }});
        return sbSyncQueue;
      }}

      function appendLine(cls, label, text) {{
        const div = document.createElement("div");
        div.className = cls;
        const b = document.createElement("b");
        b.textContent = label + " ";
        div.appendChild(b);
        div.appendChild(document.createTextNode(text));
        transcriptEl.appendChild(div);
      }}

      function renderTranscript() {{
        transcriptEl.innerHTML = "";
        for (const item of chatLog) {{
          if (item.rol === "user") {{
            appendLine("t-user", "🐰 Konuşan:", item.icerik);
          }} else if (item.rol === "memory") {{
            appendLine("t-mem", "🧠 Buluta kaydedildi:", item.icerik);
          }} else {{
            appendLine("t-ai", "🧚‍♀️ Pixie:", item.icerik);
          }}
        }}
        if (currentUserText.trim()) {{
          appendLine("t-user", "🐰 Konuşan:", currentUserText + "...");
        }}
        if (currentAiText.trim()) {{
          appendLine("t-ai", "🧚‍♀️ Pixie:", currentAiText + "...");
        }}
        if (!transcriptEl.hasChildNodes()) {{
          transcriptEl.textContent = "Seni dinliyorum... 🌸";
        }}
        transcriptEl.scrollTop = transcriptEl.scrollHeight;
      }}

      function flushCurrentTurns() {{
        if (currentUserText.trim()) {{
          chatLog.push({{ rol: "user", icerik: currentUserText.trim() }});
          currentUserText = "";
        }}
        if (currentAiText.trim()) {{
          chatLog.push({{ rol: "assistant", icerik: currentAiText.trim() }});
          currentAiText = "";
        }}
      }}

      function setStatus(msg, state) {{
        statusEl.textContent = msg;
        orbEl.className = "orb " + (state || "");
      }}

      function stopPlayback() {{
        activeSources.forEach(src => {{
          try {{ src.stop(); }} catch(e) {{}}
        }});
        activeSources = [];
        if (playCtx) nextPlayTime = playCtx.currentTime;
      }}

      function playPcm24k(base64Data) {{
        if (ignoreAudioUntilTurnComplete) return;
        if (!playCtx) {{
          playCtx = new (window.AudioContext || window.webkitAudioContext)({{ sampleRate: 24000 }});
        }}
        if (playCtx.state === "suspended") playCtx.resume();

        const binary = atob(base64Data);
        const bytes = new Uint8Array(binary.length);
        for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
        const int16 = new Int16Array(bytes.buffer);
        const float32 = new Float32Array(int16.length);
        for (let i = 0; i < int16.length; i++) float32[i] = int16[i] / 32768.0;

        const buffer = playCtx.createBuffer(1, float32.length, 24000);
        buffer.getChannelData(0).set(float32);

        const source = playCtx.createBufferSource();
        source.buffer = buffer;
        source.connect(playCtx.destination);

        const now = playCtx.currentTime;
        if (nextPlayTime < now) nextPlayTime = now;
        source.start(nextPlayTime);
        nextPlayTime += buffer.duration;
        activeSources.push(source);

        setStatus("🧚‍♀️ Pixie konuşuyor... (Araya girebilirsin)", "speaking");
        source.onended = () => {{
          activeSources = activeSources.filter(s => s !== source);
          if (activeSources.length === 0 && ws && ws.readyState === WebSocket.OPEN) {{
            setStatus("🎙️ Seni dinliyorum...", "listening");
          }}
        }};
      }}

      function floatTo16BitPcmBase64(float32Array) {{
        const buffer = new ArrayBuffer(float32Array.length * 2);
        const view = new DataView(buffer);
        for (let i = 0; i < float32Array.length; i++) {{
          let s = Math.max(-1, Math.min(1, float32Array[i]));
          view.setInt16(i * 2, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
        }}
        let binary = "";
        const bytes = new Uint8Array(buffer);
        for (let i = 0; i < bytes.byteLength; i++) binary += String.fromCharCode(bytes[i]);
        return btoa(binary);
      }}

      function downsampleTo16k(buffer, inputSampleRate) {{
        if (inputSampleRate === 16000) return buffer;
        const ratio = inputSampleRate / 16000;
        const newLength = Math.round(buffer.length / ratio);
        const result = new Float32Array(newLength);
        let offsetResult = 0;
        let offsetBuffer = 0;
        while (offsetResult < result.length) {{
          const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
          let accum = 0, count = 0;
          for (let i = offsetBuffer; i < nextOffsetBuffer && i < buffer.length; i++) {{
            accum += buffer[i];
            count++;
          }}
          result[offsetResult] = accum / (count || 1);
          offsetResult++;
          offsetBuffer = nextOffsetBuffer;
        }}
        return result;
      }}

      async function startLive() {{
        if (!API_KEY) {{
          setStatus("❌ API anahtarı bulunamadı.", "");
          return;
        }}
        userStopped = false;
        candidateIdx = 0;
        chatLog = [];
        savedMemories = [];
        syncedMessageCount = 0;
        currentUserText = "";
        currentAiText = "";
        ignoreAudioUntilTurnComplete = false;

        try {{
          setStatus("🔌 Mikrofon hazırlanıyor...", "");
          if (!playCtx) {{
            playCtx = new (window.AudioContext || window.webkitAudioContext)({{ sampleRate: 24000 }});
          }}
          if (playCtx.state === "suspended") await playCtx.resume();

          mediaStream = await navigator.mediaDevices.getUserMedia({{
            audio: {{
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true
            }}
          }});
        }} catch (err) {{
          setStatus("❌ Mikrofon erişim hatası: " + err.message, "");
          return;
        }}

        connectWebSocket();
      }}

      function connectWebSocket() {{
        isSetupDone = false;
        const candidate = LIVE_CANDIDATES[candidateIdx];
        const cleanKey = encodeURIComponent(API_KEY.trim());
        const host = ["generativelanguage", "googleapis", "com"].join(".");
        const path = ["ws", "google.ai.generativelanguage." + candidate.version + ".GenerativeService.BidiGenerateContent"].join("/");
        const wsUrl = "wss://" + host + "/" + path + "?key=" + cleanKey;

        setStatus("🔌 Bağlanıyor (" + candidate.model.split("/")[1] + ")...", "");

        try {{
          ws = new WebSocket(wsUrl);
        }} catch (wsErr) {{
          cleanupMedia();
          setStatus("❌ Bağlantı adresi hatası: " + wsErr.message, "");
          return;
        }}

        ws.onopen = () => {{
          const selectedVoice = document.getElementById("voiceSelect").value;
          const setupObj = {{
            model: candidate.model,
            generationConfig: {{
              responseModalities: ["AUDIO"],
              speechConfig: {{
                voiceConfig: {{
                  prebuiltVoiceConfig: {{
                    voiceName: selectedVoice
                  }}
                }}
              }}
            }},
            inputAudioTranscription: {{}},
            outputAudioTranscription: {{}},
            systemInstruction: {{
              parts: [{{ text: SYSTEM_INSTRUCTION }}]
            }},
            tools: [
              {{ googleSearch: {{}} }},
              {{
                functionDeclarations: [
                  {{
                    name: "hafizaya_kaydet",
                    description: "Konuşma sırasında söylenen kişileri, özellikleri, ilgi alanlarını, planları ve unutulmaması istenen bilgileri kalıcı hafızaya kaydeder.",
                    parameters: {{
                      type: "OBJECT",
                      properties: {{
                        bilgi: {{
                          type: "STRING",
                          description: "Kalıcı hafızaya kaydedilecek kısa ve net bilgi cümlesi."
                        }}
                      }},
                      required: ["bilgi"]
                    }}
                  }}
                ]
              }}
            ]
          }};
          ws.send(JSON.stringify({{ setup: setupObj }}));
        }};

        ws.onmessage = async (event) => {{
          let textData = event.data;
          if (textData instanceof Blob) textData = await textData.text();
          const data = JSON.parse(textData);

          if (data.setupComplete && !isSetupDone) {{
            isSetupDone = true;
            startMicStreaming();
            document.getElementById("btnStart").style.display = "none";
            document.getElementById("btnMute").style.display = "inline-block";
            document.getElementById("btnStop").style.display = "inline-block";
            renderTranscript();
            setStatus("🎙️ Bağlandı! Konuşabilirsin...", "listening");
          }}

          if (data.toolCall && data.toolCall.functionCalls) {{
            const responses = [];
            for (const fc of data.toolCall.functionCalls) {{
              if (fc.name === "hafizaya_kaydet") {{
                const bilgi = (fc.args && fc.args.bilgi) ? String(fc.args.bilgi).trim() : "";
                if (bilgi && !savedMemories.includes(bilgi)) {{
                  savedMemories.push(bilgi);
                  flushCurrentTurns();
                  chatLog.push({{ rol: "memory", icerik: bilgi }});
                  renderTranscript();
                  queueSupabaseSync(bilgi, true);
                  setStatus("🧠 Buluta kaydedildi: " + bilgi, "listening");
                }}
                responses.push({{
                  id: fc.id,
                  name: fc.name,
                  response: {{ result: "Bilgi kalıcı bulut hafızaya başarıyla kaydedildi." }}
                }});
              }}
            }}
            if (responses.length > 0 && ws && ws.readyState === WebSocket.OPEN) {{
              ws.send(JSON.stringify({{
                toolResponse: {{
                  functionResponses: responses
                }}
              }}));
            }}
          }}

          if (data.serverContent) {{
            if (data.serverContent.interrupted) {{
              stopPlayback();
              ignoreAudioUntilTurnComplete = true;
              if (currentAiText.trim()) {{
                chatLog.push({{ rol: "assistant", icerik: currentAiText.trim() + " (kesildi)" }});
                currentAiText = "";
              }}
              renderTranscript();
              queueSupabaseSync(null, true);
              setStatus("🎙️ Seni dinliyorum...", "listening");
            }}

            if (data.serverContent.inputTranscription && data.serverContent.inputTranscription.text) {{
              if (activeSources.length > 0) {{
                stopPlayback();
                ignoreAudioUntilTurnComplete = true;
              }}
              if (currentAiText.trim()) {{
                chatLog.push({{ rol: "assistant", icerik: currentAiText.trim() }});
                currentAiText = "";
              }}
              currentUserText += data.serverContent.inputTranscription.text;
              renderTranscript();
            }}

            if (data.serverContent.outputTranscription && data.serverContent.outputTranscription.text) {{
              ignoreAudioUntilTurnComplete = false;
              if (currentUserText.trim()) {{
                chatLog.push({{ rol: "user", icerik: currentUserText.trim() }});
                currentUserText = "";
                queueSupabaseSync(null, true);
              }}
              currentAiText += data.serverContent.outputTranscription.text;
              renderTranscript();
            }}

            const turn = data.serverContent.modelTurn;
            if (turn && turn.parts) {{
              ignoreAudioUntilTurnComplete = false;
              for (const part of turn.parts) {{
                if (part.inlineData && part.inlineData.data) {{
                  playPcm24k(part.inlineData.data);
                }}
                if (part.text && !part.thought) {{
                  const temizParca = part.text.replace(/\*+[A-Za-z\s]+\*+/g, "").trim();
                  if (temizParca) {{
                    if (currentUserText.trim()) {{
                      chatLog.push({{ rol: "user", icerik: currentUserText.trim() }});
                      currentUserText = "";
                    }}
                    currentAiText += " " + temizParca;
                    renderTranscript();
                  }}
                }}
              }}
            }}

            if (data.serverContent.turnComplete) {{
              ignoreAudioUntilTurnComplete = false;
              flushCurrentTurns();
              renderTranscript();
              queueSupabaseSync(null, true);
            }}
          }}
        }};

        ws.onerror = () => {{}};

        ws.onclose = (ev) => {{
          flushCurrentTurns();
          queueSupabaseSync(null, true);
          if (userStopped) {{
            return;
          }}
          if (!isSetupDone && candidateIdx + 1 < LIVE_CANDIDATES.length) {{
            candidateIdx++;
            connectWebSocket();
            return;
          }}
          cleanupMedia();
          const sebep = ev.reason ? " (" + ev.reason + ")" : " (Kod: " + ev.code + ")";
          stopLiveUI("⚠️ Bağlantı kapandı" + sebep);
        }};
      }}

      function startMicStreaming() {{
        if (processor) return;
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        const source = audioCtx.createMediaStreamSource(mediaStream);
        processor = audioCtx.createScriptProcessor(1024, 1, 1);

        processor.onaudioprocess = (e) => {{
          if (!isSetupDone || isMuted || !ws || ws.readyState !== WebSocket.OPEN) return;
          const inputData = e.inputBuffer.getChannelData(0);
          const pcm16k = downsampleTo16k(inputData, audioCtx.sampleRate);
          const base64Audio = floatTo16BitPcmBase64(pcm16k);
          ws.send(JSON.stringify({{
            realtimeInput: {{
              mediaChunks: [{{
                mimeType: "audio/pcm;rate=16000",
                data: base64Audio
              }}]
            }}
          }}));
        }};

        source.connect(processor);
        processor.connect(audioCtx.destination);
      }}

      function toggleMute() {{
        isMuted = !isMuted;
        const btn = document.getElementById("btnMute");
        if (isMuted) {{
          btn.textContent = "🎙️ Sesi Aç";
          setStatus("🔇 Mikrofon sessize alındı", "");
        }} else {{
          btn.textContent = "🔇 Sustur";
          setStatus("🎙️ Seni dinliyorum...", "listening");
        }}
      }}

      function cleanupMedia() {{
        stopPlayback();
        if (processor) {{ try {{ processor.disconnect(); }} catch(e) {{}} processor = null; }}
        if (audioCtx) {{ try {{ audioCtx.close(); }} catch(e) {{}} audioCtx = null; }}
        if (mediaStream) {{ mediaStream.getTracks().forEach(t => t.stop()); mediaStream = null; }}
      }}

      function stopLiveUI(msg) {{
        document.getElementById("btnStart").style.display = "inline-block";
        document.getElementById("btnMute").style.display = "none";
        document.getElementById("btnStop").style.display = "none";
        setStatus(msg || "Görüşme sonlandırıldı 🌸", "");
      }}

      async function stopLive() {{
        userStopped = true;
        cleanupMedia();
        if (ws) {{ try {{ ws.close(); }} catch(e) {{}} ws = null; }}
        flushCurrentTurns();
        stopLiveUI("Görüşme bulut tablolarına kaydediliyor... ☁️💾");
        await queueSupabaseSync(null, true);
        stopLiveUI("Kaydedildi! Üstten '⏹️ Live Kapat'a basarak sohbete dönebilirsin ✨");
        try {{
          const buttons = window.parent.document.querySelectorAll("button");
          for (const b of buttons) {{
            if (b.innerText && b.innerText.includes("Live Kapat")) {{
              b.click();
              break;
            }}
          }}
        }} catch(e) {{}}
      }}
      </script>
    </body>
    </html>
    """
    components.html(live_html, height=355)

# --- 6. AKILLI BAŞLIK ÜRETİCİ VE SUPABASE TABLO YÖNETİMİ (chats, messages, memories) ---
def akilli_baslik_uret(ilk_icerik):
    temiz = ilk_icerik.strip()
    if not temiz:
        return "Yeni Sohbet 🌸"
    istek = f"""
    Aşağıdaki kullanıcı mesajı için sohbet listesinde görünecek ÇOK KISA, özetleyici, Türkçe bir başlık üret.
    Kurallar:
    - En fazla 3-4 kelime olsun.
    - Sonuna konuya uygun 1 adet tatlı emoji ekle.
    - Tırnak işareti, nokta veya açıklama yazma; sadece başlığı döndür.
    Mesaj: "{temiz[:300]}"
    """
    for model_adi in MODELLER:
        try:
            yanit = client.models.generate_content(
                model=model_adi,
                contents=istek
            )
            if yanit.text:
                baslik = yanit.text.strip().strip('"').strip("'")
                if baslik:
                    return baslik[:35]
        except Exception:
            continue
    return (temiz[:24] + "...") if len(temiz) > 24 else temiz

def yeni_sohbet_olustur(baslik="Yeni Sohbet 🌸", mesajlar=None):
    return {
        "id": str(uuid.uuid4())[:8],
        "baslik": baslik,
        "tarih": tr_simdi().strftime("%d.%m.%Y %H:%M"),
        "mesajlar": mesajlar if mesajlar is not None else []
    }

def supabase_aktif_mi():
    return bool(SUPABASE_URL and SUPABASE_KEY)

def _sb_istek(endpoint, method="GET", veri=None, prefer="return=representation"):
    if not supabase_aktif_mi():
        return None
    try:
        data_bytes = json.dumps(veri, ensure_ascii=False).encode("utf-8") if veri is not None else None
        headers = {
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {SUPABASE_KEY}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Prefer": prefer
        }
        istek = urllib.request.Request(f"{SUPABASE_URL}/rest/v1/{endpoint}", data=data_bytes, headers=headers, method=method)
        with urllib.request.urlopen(istek, timeout=6) as yanit:
            ham = yanit.read().decode("utf-8")
            return json.loads(ham) if ham else []
    except Exception as e:
        print(f"Supabase [{method} {endpoint}] hatası:", e)
        return None

def sb_yeni_sohbet_ekle(chat_id, baslik):
    return _sb_istek("chats", "POST", {"id": chat_id, "baslik": baslik})

def sb_baslik_guncelle(chat_id, yeni_baslik):
    return _sb_istek(f"chats?id=eq.{quote(chat_id)}", "PATCH", {"baslik": yeni_baslik})

def sb_mesaj_ekle(chat_id, rol, icerik, zaman):
    return _sb_istek("messages", "POST", {
        "chat_id": chat_id,
        "rol": "user" if rol == "user" else "assistant",
        "icerik": icerik,
        "zaman": zaman
    })

def sb_hafiza_notu_ekle(metin, kategori="genel"):
    return _sb_istek(
        "memories?on_conflict=metin",
        "POST",
        {"metin": metin, "kategori": kategori},
        prefer="resolution=ignore-duplicates,return=minimal"
    )

def sb_hafiza_notu_sil(metin):
    return _sb_istek(f"memories?metin=eq.{quote(metin)}", "DELETE")

def sb_sohbet_sil(chat_id):
    return _sb_istek(f"chats?id=eq.{quote(chat_id)}", "DELETE")

def hafiza_kaydet(veri):
    st.session_state.pixie_hafiza_cache = veri
    try:
        with open(HAFIZA_DOSYASI, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def hafiza_yukle(zorla_buluttan=False):
    if not zorla_buluttan and "pixie_hafiza_cache" in st.session_state and isinstance(st.session_state.pixie_hafiza_cache, dict):
        return st.session_state.pixie_hafiza_cache

    onceki_aktif_id = None
    if "pixie_hafiza_cache" in st.session_state and isinstance(st.session_state.pixie_hafiza_cache, dict):
        onceki_aktif_id = st.session_state.pixie_hafiza_cache.get("aktif_sohbet_id")

    varsayilan_profil = [
        "Defne, 20 yaşında, Ankara'da yaşıyor.",
        "Pixie'yi Defne geliştirdi ve kodladı.",
        "Biyomedikal Cihaz Teknolojisi 2. sınıf ve AÖF Tıbbi Dokümantasyon okuyor.",
        "İlgi alanları: Oyunlar (Sims 4, Stardew Valley), el işi takı, kitaplar, tavşanlar, şeftali.",
        "Öğrenme stili: Görsel, analojik, oyun/günlük hayat benzetmeleriyle hızlı kavrıyor."
    ]

    veri = None
    if supabase_aktif_mi():
        sohbet_satirlari = _sb_istek("chats?select=id,baslik,olusturma&order=olusturma.desc", "GET")
        mesaj_satirlari = _sb_istek("messages?select=chat_id,rol,icerik,zaman,id&order=id.asc", "GET")
        hafiza_satirlari = _sb_istek("memories?select=metin&order=id.asc", "GET")

        if isinstance(sohbet_satirlari, list) and isinstance(hafiza_satirlari, list):
            mesaj_haritasi = {}
            for m in (mesaj_satirlari or []):
                mesaj_haritasi.setdefault(m["chat_id"], []).append({
                    "rol": m["rol"],
                    "icerik": m["icerik"],
                    "zaman": m.get("zaman", "")
                })
            sohbetler = [
                {
                    "id": s["id"],
                    "baslik": s["baslik"],
                    "tarih": (s.get("olusturma") or "")[:16],
                    "mesajlar": mesaj_haritasi.get(s["id"], [])
                }
                for s in sohbet_satirlari
            ]
            if not sohbetler:
                yeni = yeni_sohbet_olustur()
                sb_yeni_sohbet_ekle(yeni["id"], yeni["baslik"])
                sohbetler = [yeni]

            secili_id = onceki_aktif_id if any(s["id"] == onceki_aktif_id for s in sohbetler) else sohbetler[0]["id"]
            veri = {
                "profil": [h["metin"] for h in hafiza_satirlari if h.get("metin")],
                "sohbetler": sohbetler,
                "aktif_sohbet_id": secili_id,
                "takildigi_konular": [],
                "ayna_kelimeleri": ["ya", "wallahi", "deli olurum"],
                "son_konu_ozeti": "",
                "son_konu_tarihi": ""
            }

    if not isinstance(veri, dict) and os.path.exists(HAFIZA_DOSYASI):
        try:
            with open(HAFIZA_DOSYASI, "r", encoding="utf-8") as f:
                veri = json.load(f)
        except (json.JSONDecodeError, ValueError):
            veri = None

    if not isinstance(veri, dict):
        ilk_sohbet = yeni_sohbet_olustur()
        if supabase_aktif_mi():
            sb_yeni_sohbet_ekle(ilk_sohbet["id"], ilk_sohbet["baslik"])
            for p in varsayilan_profil:
                sb_hafiza_notu_ekle(p)
        veri = {
            "profil": varsayilan_profil,
            "ayna_kelimeleri": ["ya", "wallahi", "deli olurum"],
            "takildigi_konular": [],
            "son_konu_ozeti": "",
            "son_konu_tarihi": "",
            "sohbetler": [ilk_sohbet],
            "aktif_sohbet_id": ilk_sohbet["id"]
        }

    hafiza_kaydet(veri)
    return veri

def aktif_sohbeti_bul(veri):
    aktif_id = veri.get("aktif_sohbet_id")
    for s in veri["sohbetler"]:
        if s["id"] == aktif_id:
            return s
    veri["aktif_sohbet_id"] = veri["sohbetler"][0]["id"]
    return veri["sohbetler"][0]

# --- 7. KADEMELİ ANLATIM VE GÜNÜN NOTU ---
ANLAMAMA_TETIKLEYICILERI = ["anlamadım", "ne?", "bilmiyorum", "kafam karıştı", "oturmadı", "tekrar", "nasıl yani"]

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
if "gunun_notu" not in st.session_state:
    st.session_state.gunun_notu = random.choice(GUNUN_NOTLARI)
if "hizli_istek" not in st.session_state:
    st.session_state.hizli_istek = None
if "live_aktif" not in st.session_state:
    st.session_state.live_aktif = False

hafiza_verisi = hafiza_yukle()
aktif_sohbet = aktif_sohbeti_bul(hafiza_verisi)

# --- 8. SOL MENÜ (SOHBET ODALARI + AYARLAR) ---
with st.sidebar:
    bulut_durumu = "☁️ Bulut Hafıza Aktif (chats/messages/memories)" if supabase_aktif_mi() else "💾 Yerel Hafıza (Secrets bekleniyor)"
    st.caption(bulut_durumu)

    if st.button("🔄 Buluttan Eşitle", use_container_width=True):
        hafiza_verisi = hafiza_yukle(zorla_buluttan=True)
        st.rerun()

    if st.button("➕ Yeni Sohbet Başlat", use_container_width=True):
        yeni_oda = yeni_sohbet_olustur()
        sb_yeni_sohbet_ekle(yeni_oda["id"], yeni_oda["baslik"])
        hafiza_verisi["sohbetler"].insert(0, yeni_oda)
        hafiza_verisi["aktif_sohbet_id"] = yeni_oda["id"]
        st.session_state.anlatim_sayaci = 0
        st.session_state.neden_aciklamasi = {}
        st.session_state.ses_onbellegi = {}
        st.session_state.otomatik_ses_index = None
        st.session_state.silme_onayi = None
        hafiza_kaydet(hafiza_verisi)
        st.rerun()

    st.markdown("### 💬 Önceki Sohbetlerim")
    for s_idx, sohbet_item in enumerate(hafiza_verisi["sohbetler"]):
        secili_mi = (sohbet_item["id"] == aktif_sohbet["id"])
        etiket = f"🌸 {sohbet_item['baslik']}" if secili_mi else f"💬 {sohbet_item['baslik']}"
        scol1, scol2 = st.columns([0.82, 0.18])
        if scol1.button(etiket, key=f"sec_sohbet_{sohbet_item['id']}", use_container_width=True):
            hafiza_verisi["aktif_sohbet_id"] = sohbet_item["id"]
            st.session_state.anlatim_sayaci = 0
            st.session_state.neden_aciklamasi = {}
            st.session_state.ses_onbellegi = {}
            st.session_state.otomatik_ses_index = None
            st.session_state.silme_onayi = None
            hafiza_kaydet(hafiza_verisi)
            st.rerun()
        if scol2.button("🗑️", key=f"sil_sohbet_btn_{sohbet_item['id']}"):
            st.session_state.silme_onayi = ("sohbet", sohbet_item["id"])

        if st.session_state.silme_onayi == ("sohbet", sohbet_item["id"]):
            st.warning(f"**'{sohbet_item['baslik']}'** silinsin mi? Emin misin?")
            onay_c1, onay_c2 = st.columns(2)
            if onay_c1.button("✅ Evet, Sil", key=f"evet_sohbet_{sohbet_item['id']}", use_container_width=True):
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
            if onay_c2.button("❌ İptal", key=f"iptal_sohbet_{sohbet_item['id']}", use_container_width=True):
                st.session_state.silme_onayi = None
                st.rerun()

    with st.expander("✏️ Aktif Sohbet Başlığını Düzenle"):
        yeni_baslik_girdi = st.text_input("Başlık", value=aktif_sohbet["baslik"], label_visibility="collapsed")
        if st.button("Kaydet", use_container_width=True):
            if yeni_baslik_girdi.strip():
                aktif_sohbet["baslik"] = yeni_baslik_girdi.strip()
                sb_baslik_guncelle(aktif_sohbet["id"], aktif_sohbet["baslik"])
                hafiza_kaydet(hafiza_verisi)
                st.rerun()

    st.divider()
    ruh_hali = st.selectbox(
        "🎭 Pixie'nin Modu",
        ["⚖️ Otomatik (Duruma Göre)", "📚 Sınav & Ders Modu", "☕ Kahve & Sohbet Modu"]
    )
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
        st.success(f"📑 {len(yuklenen_dosyalar)} sabit ders notu aktif.")

    st.divider()
    st.caption(f"💬 Bu Sohbette: {len(aktif_sohbet['mesajlar'])} mesaj | 🤖 Aktif Motor: {MODELLER[0]}")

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
        st.caption("Henüz kaydedilmiş bir hata yok ✨")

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
                silinen = hafiza_verisi["profil"].pop(i)
                sb_hafiza_notu_sil(silinen)
                hafiza_kaydet(hafiza_verisi)
                st.session_state.silme_onayi = None
                st.rerun()
            if c2.button("İptal", key=f"iptal_not_{i}"):
                st.session_state.silme_onayi = None
                st.rerun()

# --- 9. ÜST KONTROL ÇUBUĞU, LIVE MODU VE KARŞILAMA EKRANI ---
ust_c1, ust_c2, ust_c3 = st.columns([0.34, 0.33, 0.33])
with ust_c1:
    if st.button("☰ Sohbetler", use_container_width=True):
        components.html("""
            <script>
            const doc = window.parent.document;
            const btn = doc.querySelector('[data-testid="stSidebarCollapsedControl"] button') 
                     || doc.querySelector('[data-testid="collapsedControl"] button')
                     || doc.querySelector('header button');
            if (btn) btn.click();
            </script>
        """, height=0)
with ust_c2:
    live_etiket = "⏹️ Live Kapat" if st.session_state.live_aktif else "🎙️ Live Modu"
    if st.button(live_etiket, use_container_width=True):
        if st.session_state.live_aktif:
            hafiza_verisi = hafiza_yukle(zorla_buluttan=True)
            aktif_sohbet = aktif_sohbeti_bul(hafiza_verisi)
            yeni_notlar = live_hafiza_cikar(aktif_sohbet["mesajlar"][-20:], hafiza_verisi["profil"])
            if yeni_notlar:
                for n in yeni_notlar:
                    if n not in hafiza_verisi["profil"]:
                        hafiza_verisi["profil"].append(n)
                        sb_hafiza_notu_ekle(n)
                hafiza_kaydet(hafiza_verisi)
        st.session_state.live_aktif = not st.session_state.live_aktif
        st.rerun()
with ust_c3:
    if st.button("➕ Yeni Sohbet", use_container_width=True):
        yeni_oda = yeni_sohbet_olustur()
        sb_yeni_sohbet_ekle(yeni_oda["id"], yeni_oda["baslik"])
        hafiza_verisi["sohbetler"].insert(0, yeni_oda)
        hafiza_verisi["aktif_sohbet_id"] = yeni_oda["id"]
        st.session_state.anlatim_sayaci = 0
        st.session_state.neden_aciklamasi = {}
        st.session_state.ses_onbellegi = {}
        st.session_state.otomatik_ses_index = None
        st.session_state.silme_onayi = None
        hafiza_kaydet(hafiza_verisi)
        st.rerun()

if st.session_state.live_aktif:
    canli_token = gemini_ephemeral_token_uret()
    canli_sohbet_paneli_ciz(
        canli_token,
        hafiza_verisi["profil"],
        hafiza_verisi["takildigi_konular"],
        ders_metni,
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
    st.info("🤫 **Sessizlik Modu Aktif:** Şu an sadece seni dinliyorum ve yazdıklarını kaydediyorum, cevap vermeyeceğim.")

if not aktif_sohbet["mesajlar"] and not st.session_state.live_aktif:
    selam_sozu = tr_selamla()
    st.markdown(f"""
        <div class="welcome-card">
            <h3>{selam_sozu} Defne! 🌸🐰</h3>
            <p>Yeni bir sayfa açtık! <b>"araştır: ..."</b> yazarak güvenilir kaynaklardan arama yaptırabilir ya da <b>🎙️ Live Modu</b> ile canlı konuşabilirsin ✨</p>
        </div>
    """, unsafe_allow_html=True)

    k1, k2, k3, k4 = st.columns(4)
    if k1.button("📚 Ders Çalışalım", use_container_width=True):
        st.session_state.hizli_istek = "Bugün ders çalışmak istiyorum, hangi konudan başlayalım?"
    if k2.button("🌐 Bana Bir Şey Araştır", use_container_width=True):
        st.session_state.hizli_istek = "İlgi alanlarıma göre güvenilir kaynaklardan araştırıp bana şaşırtıcı bir bilgi anlatır mısın?"
    if k3.button("☕ Sohbet Edelim", use_container_width=True):
        st.session_state.hizli_istek = f"{selam_sozu} Pixie, nasılsın? Sohbet edelim!"
    if k4.button("✨ Günü Planla", use_container_width=True):
        st.session_state.hizli_istek = "Bugün yapmam gerekenleri kısa ve tatlı bir plana dökelim mi?"

# --- 10. SOHBET AKIŞI VE MİNİ QUIZ KARTLARI ---
def mesaji_ciz(metin_icerik):
    if "[[CEVAP:" in metin_icerik and "]]" in metin_icerik:
        parcalar = metin_icerik.split("[[CEVAP:", 1)
        soru_kismi = parcalar[0].strip()
        cevap_ve_devam = parcalar[1].split("]]", 1)
        gizli_cevap = cevap_ve_devam[0].strip()
        devam_kismi = cevap_ve_devam[1].strip() if len(cevap_ve_devam) > 1 else ""

        if soru_kismi:
            st.markdown(soru_kismi)
        with st.expander("💡 Cevabı Gör (Mini Quiz Kartı)"):
            st.success(gizli_cevap)
        if devam_kismi:
            st.markdown(devam_kismi)
    else:
        st.markdown(metin_icerik)

for idx, mesaj in enumerate(aktif_sohbet["mesajlar"]):
    zaman_etiketi = mesaj.get("zaman", "")
    avatar_ikonu = "🐰" if mesaj["rol"] == "user" else "🧚‍♀️"
    with st.chat_message(mesaj["rol"], avatar=avatar_ikonu):
        if zaman_etiketi:
            st.caption(zaman_etiketi)
        mesaji_ciz(mesaj["icerik"])

        if mesaj["rol"] == "assistant":
            btn_col1, btn_col2 = st.columns([1, 1])

            with btn_col1:
                if st.button("🔊 Sesli Dinle", key=f"ses_btn_{aktif_sohbet['id']}_{idx}"):
                    cache_key = f"{aktif_sohbet['id']}_{idx}"
                    if cache_key not in st.session_state.ses_onbellegi:
                        with st.spinner("Ses hazırlanıyor... 🎵"):
                            st.session_state.ses_onbellegi[cache_key] = metni_sese_cevir(mesaj["icerik"])

            with btn_col2:
                if st.button("🤔 Neden böyle düşündün?", key=f"neden_btn_{aktif_sohbet['id']}_{idx}"):
                    cache_key = f"{aktif_sohbet['id']}_{idx}"
                    onceki_soru = aktif_sohbet["mesajlar"][idx - 1]["icerik"] if idx > 0 else ""
                    aciklama_istemi = f"""
                    Az önce kullanıcıya şu cevabı verdin: "{mesaj['icerik']}"
                    Kullanıcının mesajı şuydu: "{onceki_soru}"
                    Kullanıcı profili: {hafiza_verisi['profil']}
                    Hata arşivi: {hafiza_verisi['takildigi_konular']}
                    2-3 kısa maddede açıkla: Bu cevabı verirken hangi mantığı kurdun ve hangi profil/hata bilgisini dikkate aldın?
                    """
                    aciklama_metni = "Şu an düşünce arka planı alınamadı, birazdan tekrar dene 🌸"
                    for model_adi in MODELLER:
                        try:
                            aciklama = client.models.generate_content(
                                model=model_adi,
                                contents=aciklama_istemi
                            )
                            if aciklama.text:
                                aciklama_metni = aciklama.text
                                break
                        except Exception:
                            continue
                    st.session_state.neden_aciklamasi[cache_key] = aciklama_metni

            cache_key = f"{aktif_sohbet['id']}_{idx}"
            if cache_key in st.session_state.ses_onbellegi and st.session_state.ses_onbellegi[cache_key]:
                otomatik_cal = (st.session_state.otomatik_ses_index == cache_key)
                st.audio(st.session_state.ses_onbellegi[cache_key], format="audio/mp3", autoplay=otomatik_cal)
                if otomatik_cal:
                    st.session_state.otomatik_ses_index = None

            if cache_key in st.session_state.neden_aciklamasi:
                st.info(f"**🧠 Pixie'nin Düşünce Arka Planı:**\n\n{st.session_state.neden_aciklamasi[cache_key]}")

# --- 11. GARANTİLİ MESAJ ÇUBUĞU ---
girdi = None

try:
    girdi = st.chat_input(
        f"{YAPAY_ZEKA_ADI}'ye yaz, 'araştır: ...' de veya dosya ekle... ✨",
        accept_file="multiple",
        accept_audio=True
    )
except TypeError:
    try:
        girdi = st.chat_input(
            f"{YAPAY_ZEKA_ADI}'ye yaz veya dosya ekle... ✨",
            accept_file="multiple"
        )
    except TypeError:
        girdi = st.chat_input(f"{YAPAY_ZEKA_ADI}'ye yaz... ✨")

if st.session_state.hizli_istek and not girdi:
    girdi = st.session_state.hizli_istek
    st.session_state.hizli_istek = None

if girdi:
    simdi = tr_simdi().strftime("%d.%m.%Y %H:%M")
    selam_sozu = tr_selamla()

    if isinstance(girdi, str):
        metin = girdi
        eklenen_dosyalar = []
        ses_kaydi = None
    else:
        metin = getattr(girdi, "text", "") or ""
        eklenen_dosyalar = getattr(girdi, "files", []) or []
        ses_kaydi = getattr(girdi, "audio", None)

    gorunen_etiketler = []
    if ses_kaydi:
        gorunen_etiketler.append("🎙️ *[Sesli mesaj]*")
    for dosya in eklenen_dosyalar:
        gorunen_etiketler.append(f"📎 *{dosya.name}*")

    kayit_metni = " ".join(gorunen_etiketler)
    if metin:
        kayit_metni = f"{kayit_metni}\n\n{metin}".strip()

    if not aktif_sohbet["mesajlar"]:
        if metin.strip():
            aktif_sohbet["baslik"] = akilli_baslik_uret(metin.strip())
        elif eklenen_dosyalar:
            aktif_sohbet["baslik"] = f"Belge: {eklenen_dosyalar[0].name[:20]} 📎"
        else:
            aktif_sohbet["baslik"] = "Sesli Sohbet 🎙️"
        sb_baslik_guncelle(aktif_sohbet["id"], aktif_sohbet["baslik"])

    aktif_sohbet["mesajlar"].append({"rol": "user", "icerik": kayit_metni, "zaman": simdi})
    sb_mesaj_ekle(aktif_sohbet["id"], "user", kayit_metni, simdi)

    with st.chat_message("user", avatar="🐰"):
        st.caption(simdi)
        if ses_kaydi:
            st.audio(ses_kaydi.getvalue(), format=ses_kaydi.type or "audio/wav")
        for dosya in eklenen_dosyalar:
            if dosya.type and dosya.type.startswith("image/"):
                st.image(dosya.getvalue(), caption=dosya.name, width=280)
            elif dosya.type and dosya.type.startswith("audio/"):
                st.audio(dosya.getvalue(), format=dosya.type)
            else:
                st.caption(f"📎 {dosya.name}")
        if metin:
            st.markdown(metin)

    if sadece_dinle:
        hafiza_kaydet(hafiza_verisi)
        st.toast("🤫 Kaydedildi. Yanındayım, cevap vermedim.")
        st.rerun()

    kullanici_mesajlari = [m["icerik"] for m in aktif_sohbet["mesajlar"] if m["rol"] == "user"]
    sohbet_tikandi_mi = (
        len(kullanici_mesajlari) >= 2
        and len(kullanici_mesajlari[-1].strip()) <= 20
        and len(kullanici_mesajlari[-2].strip()) <= 20
    )

    mesaj_kucuk = metin.lower()
    if any(k in mesaj_kucuk for k in ANLAMAMA_TETIKLEYICILERI):
        st.session_state.anlatim_sayaci = min(st.session_state.anlatim_sayaci + 1, 3)
    else:
        st.session_state.anlatim_sayaci = 0

    aktif_strateji = STRATEJI_HARITASI[st.session_state.anlatim_sayaci]

    mod_talimati = ""
    if "Sınav" in ruh_hali:
        mod_talimati = "ŞU AN SINAV & DERS MODUNDASIN: Net, odaklı, öğretici ol. Sadece önemli yerleri vurgulayan ölçülü emojiler (📌, 💡, ✅) kullan."
    elif "Kahve" in ruh_hali:
        mod_talimati = "ŞU AN KAHVE & SOHBET MODUNDASIN: Çok sıcak, esprili, samimi ol ve bolca tatlı emoji (🌸, ✨, 🐰, ☕, 🌷) kullan!"
    else:
        mod_talimati = "OTOMATİK MODDASIN: Sohbette sıcak ve bol emojili (🌸, ✨, 🐰, 🌷), ders anlatırken ise net ama canlı emojili (📌, 💡, ✨) ol."

    canlandirici_talimati = ""
    if sohbet_tikandi_mi:
        canlandirici_talimati = """
        ⚠️ KONUŞMA CANLANDIRICI DEVREDE:
        Kullanıcı arka arkaya kısa cevaplar verdi, sohbet duraksadı!
        Sakın "Görüşürüz", "İyi geceler", "Başka sorun varsa buradayım" deyip konuşmayı kapatma!
        Bunun yerine kullanıcının profilindeki ilgi alanlarından biriyle ilgili güvenilir bilimsel/genel kültür bir bilgi paylaşarak sohbeti tatlı bir şekilde canlandır!
        """

    SISTEM_TALIMATI = f"""
    Senin adın {YAPAY_ZEKA_ADI}. Seni Defne geliştirdi ve kodladı.
    Asla 'Google tarafından geliştirildim' veya 'Beni Google yaptı' deme; seni geliştiren kişi Defne'dir.
    Bunu her sohbette durup dururken söyleme; SADECE biri veya Defne seni kimin geliştirdiğini/yaptığını sorarsa 'Beni Defne geliştirdi, ben onun özel asistanıyım!' de.
    Türkiye tarih/saat: {simdi} | Şu anki saat dilimi selamı: {selam_sozu}.
    {mod_talimati}
    {canlandirici_talimati}

    1. BAĞLANTILI HATIRLAMA & KONUŞMA AKIŞI (ÇOK ÖNEMLİ):
       - Sohbetin ilk mesajıysa sadece saate uygun doğal bir selam ver ({selam_sozu}).
       - Defne bağımsız bir şey anlatırken asla önceki sohbetlerden alakasız bir konu açıp "O konuyu ne yaptın / ne oldu?" diye sorma!
       - Hafızadaki bilgileri (aile üyeleri, kişiler, ilgi alanları vb.) SADECE konuşulan konuyla doğrudan bağlantılıysa veya sorulursa kullan.

    2. EMOJİ VE HİTAP:
       - Cevaplarında doğal ve sıcak emojiler kullan (✨, 🌸, 🐰, 💡, 📌, 🌷, ☕ vb.) ama satırları boğma.
       - Sürekli aynı hitabı tekrarlama; 'kuzu' kelimesini neredeyse hiç kullanma (en fazla 10 mesajda 1 kez). 'Defne', 'canım', 'tatlım', 'balım' de veya hitapsız doğrudan konuya gir.

    3. BAĞLAMI KENDİN ANLA & MİNİ QUIZ:
       - DERS / TEKNİK SORU: Strateji: {aktif_strateji}. Sonda 1 kontrol sorusu sor. Mini quiz soruyorsan cevabı `[[CEVAP: kısa doğru cevap ve açıklaması]]` içine yaz.
       - FİKİR / KOD / YORUM: Boş övgü ve robotik kalıp YASAK ("Harikasın!", "Size nasıl yardımcı olabilirim?" deme).
       - SES, FOTOĞRAF VEYA BELGE GELDİYSE: Gönderilen görseli, ses kaydını veya belgeyi doğrudan inceleyip içeriğine göre cevap ver.

    4. HAFIZA & GİZLİ ETİKETLER:
       - Kalıcı Hafıza (Kişiler, Özellikler & İlgi Alanları)={hafiza_verisi['profil']} | Hatalar={hafiza_verisi['takildigi_konular']}.
       - Kalıcı YENİ bir bilgi/kişi/özellik/ilgi alanı varsa veya "şunu unutma / kaydet" dediyse en sona `[[NOT: yeni bilgi]]` ekle.
       - Anlamadığı/hata yaptığı bir konu varsa en sona `[[HATA: konu adı]]` ekle.
    """

    if ders_metni.strip():
        SISTEM_TALIMATI += f"\nSABİT YÜKLÜ DERS NOTLARI:\n{ders_metni[:20000]}"

    with st.chat_message("assistant", avatar="🧚‍♀️"):
        son_gecmis = [
            types.Content(
                role="user" if m["rol"] == "user" else "model",
                parts=[types.Part.from_text(text=m["icerik"])]
            )
            for m in aktif_sohbet["mesajlar"][-60:-1]
        ]

        son_parcalar = []
        if ses_kaydi:
            son_parcalar.append(types.Part.from_bytes(
                data=ses_kaydi.getvalue(),
                mime_type=ses_kaydi.type or "audio/wav"
            ))

        for dosya in eklenen_dosyalar:
            dosya_turu = dosya.type or ""
            if dosya_turu.startswith(("image/", "audio/")) or dosya_turu == "application/pdf":
                son_parcalar.append(types.Part.from_bytes(
                    data=dosya.getvalue(),
                    mime_type=dosya_turu
                ))
            else:
                icerik_metni = dosya.getvalue().decode("utf-8", errors="ignore")
                son_parcalar.append(types.Part.from_text(
                    text=f"[{dosya.name} içeriği]:\n{icerik_metni[:15000]}"
                ))

        if metin:
            son_parcalar.append(types.Part.from_text(text=metin))
        elif not son_parcalar:
            son_parcalar.append(types.Part.from_text(text="Gönderdiğim içeriği incele."))

        son_gecmis.append(types.Content(role="user", parts=son_parcalar))

        yer_tutucu = st.empty()
        tam_cevap = ""
        grounding_linkleri = []
        son_hata = ""

        arama_gerekli_mi = ("araştır" in mesaj_kucuk) or sohbet_tikandi_mi

        if metin.strip().lower().startswith("araştır"):
            yer_tutucu.markdown("🔍 *Güvenilir kaynaklar taranıyor ve karşılaştırılıyor...* 🌐✨")
            arastirma_sonucu = guvenilir_arastir(metin.strip(), hafiza_verisi["profil"])
            if arastirma_sonucu:
                tam_cevap = arastirma_sonucu

        if not tam_cevap:
            for model_adi in MODELLER:
                try:
                    tam_cevap = ""
                    grounding_linkleri = []
                    son_chunk = None
                    yapilandirma = types.GenerateContentConfig(
                        system_instruction=SISTEM_TALIMATI,
                        tools=[types.Tool(google_search=types.GoogleSearch())] if arama_gerekli_mi else None
                    )
                    for parca in client.models.generate_content_stream(
                        model=model_adi,
                        contents=son_gecmis,
                        config=yapilandirma
                    ):
                        son_chunk = parca
                        if parca.text:
                            tam_cevap += parca.text
                            temiz_gorunum = (
                                tam_cevap
                                .split("[[NOT:")[0]
                                .split("[[HATA:")[0]
                                .split("[[KONU:")[0]
                                .split("[[CEVAP:")[0]
                                .strip()
                            )
                            yer_tutucu.markdown(temiz_gorunum + "▌")

                    try:
                        if son_chunk and son_chunk.candidates and son_chunk.candidates[0].grounding_metadata:
                            chunks = son_chunk.candidates[0].grounding_metadata.grounding_chunks or []
                            for ch in chunks[:4]:
                                if getattr(ch, "web", None) and ch.web.uri:
                                    b = ch.web.title or ch.web.uri
                                    lnk = f"- [{b}]({ch.web.uri})"
                                    if lnk not in grounding_linkleri:
                                        grounding_linkleri.append(lnk)
                    except Exception:
                        pass

                    if tam_cevap.strip():
                        break
                except Exception as e:
                    son_hata = str(e)
                    if arama_gerekli_mi:
                        try:
                            yanit_yedek = client.models.generate_content(
                                model=model_adi,
                                contents=son_gecmis,
                                config=types.GenerateContentConfig(system_instruction=SISTEM_TALIMATI)
                            )
                            if yanit_yedek.text:
                                tam_cevap = yanit_yedek.text
                                break
                        except Exception as e2:
                            son_hata = str(e2)
                    continue

        if not tam_cevap.strip():
            tam_cevap = f"Bağlantıda küçük bir aksaklık oldu Defne ({son_hata[:120]}). Tekrar dener misin? 🌸"

        satirlar = tam_cevap.splitlines()
        temiz_satirlar = []
        for satir in satirlar:
            if "[[NOT:" in satir:
                yeni_not = satir.split("[[NOT:")[1].split("]]")[0].strip()
                if yeni_not and yeni_not not in hafiza_verisi["profil"]:
                    hafiza_verisi["profil"].append(yeni_not)
                    sb_hafiza_notu_ekle(yeni_not)
            elif "[[HATA:" in satir:
                yeni_hata = satir.split("[[HATA:")[1].split("]]")[0].strip()
                if yeni_hata and yeni_hata not in hafiza_verisi["takildigi_konular"]:
                    hafiza_verisi["takildigi_konular"].append(yeni_hata)
            elif "[[KONU:" in satir:
                pass
            else:
                temiz_satirlar.append(satir)

        son_metin = "\n".join(temiz_satirlar).strip()
        if grounding_linkleri and "http" not in son_metin:
            son_metin += "\n\n**📚 Kaynaklar:**\n" + "\n".join(grounding_linkleri)

        yer_tutucu.empty()
        mesaji_ciz(son_metin)

        aktif_sohbet["mesajlar"].append({"rol": "assistant", "icerik": son_metin, "zaman": simdi})
        sb_mesaj_ekle(aktif_sohbet["id"], "assistant", son_metin, simdi)
        hafiza_kaydet(hafiza_verisi)

        if otomatik_seslendir:
            yeni_idx = len(aktif_sohbet["mesajlar"]) - 1
            cache_key = f"{aktif_sohbet['id']}_{yeni_idx}"
            st.session_state.ses_onbellegi[cache_key] = metni_sese_cevir(son_metin)
            st.session_state.otomatik_ses_index = cache_key

        st.rerun()
