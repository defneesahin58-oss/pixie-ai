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
SES_MODELI = "tr-TR-EmelNeural"
MODELLER = ["gemini-3.5-flash-lite", "gemini-2.5-flash"]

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
                    aciklama_metni = "Şu an düşünce arka planı alınamadı, birazdan tekrar dene."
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
                    st.session_state.neden_aciklamasi[idx] = aciklama_metni

            if idx in st.session_state.ses_onbellegi and st.session_state.ses_onbellegi[idx]:
                otomatik_cal = (st.session_state.otomatik_ses_index == idx)
                st.audio(st.session_state.ses_onbellegi[idx], format="audio/mp3", autoplay=otomatik_cal)
                if otomatik_cal:
                    st.session_state.otomatik_ses_index = None

            if idx in st.session_state.neden_aciklamasi:
                st.info(f"**🧠 Pixie'nin Düşünce Arka Planı:**\n\n{st.session_state.neden_aciklamasi[idx]}")

# --- 8. GARANTİLİ MESAJ ÇUBUĞU (YEDEKLEMELİ) ---
girdi = None

try:
    girdi = st.chat_input(
        f"{YAPAY_ZEKA_ADI}'ye yaz, dosya ekle veya konuş...",
        accept_file="multiple",
        accept_audio=True
    )
except TypeError:
    try:
        girdi = st.chat_input(
            f"{YAPAY_ZEKA_ADI}'ye yaz veya dosya ekle...",
            accept_file="multiple"
        )
    except TypeError:
        girdi = st.chat_input(f"{YAPAY_ZEKA_ADI}'ye yaz...")

if girdi:
    simdi = datetime.now().strftime("%d.%m.%Y %H:%M")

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

    hafiza_verisi["sohbet_gecmisi"].append({"rol": "user", "icerik": kayit_metni, "zaman": simdi})

    with st.chat_message("user"):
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

    mesaj_kucuk = metin.lower()
    if any(k in mesaj_kucuk for k in ANLAMAMA_TETIKLEYICILERI):
        st.session_state.anlatim_sayaci = min(st.session_state.anlatim_sayaci + 1, 3)
    else:
        st.session_state.anlatim_sayaci = 0

    aktif_strateji = STRATEJI_HARITASI[st.session_state.anlatim_sayaci]

    SISTEM_TALIMATI = f"""
    Senin adın {YAPAY_ZEKA_ADI}. Defne'ye özel tasarlanmış kişisel asistansın. Tarih/saat: {simdi}.

    1. HİTAP VE TON (ÇOK ÖNEMLİ):
       - Sürekli aynı hitabı tekrarlama; 'kuzu' kelimesini neredeyse hiç kullanma (en fazla 10 mesajda 1 kez).
       - Bunun yerine 'Defne', 'canım', 'tatlım', 'balım' gibi çeşitli ve doğal hitaplar kullan veya çoğu cümlede hitap kullanmadan doğrudan konuya gir.

    2. BAĞLAMI KENDİN ANLA:
       - DERS / TEKNİK SORU: Ciddi öğretmen ol, sürpriz/şaka YASAK. Strateji: {aktif_strateji}. Sonda 1 kopyasız kontrol sorusu sor (metinde cevabını doğrudan verdiğin kelimeyi soru olarak sorma).
       - FİKİR / KOD / YORUM: Boş övgü ve robotik kalıp YASAK ("Harikasın!", "Size nasıl yardımcı olabilirim?" deme). Hata varsa sert ama adil düzelt ve daha basit yolunu göster.
       - KISA / ACELE MESAJ: Sadece net cevap ver, uzatma, sonda soru sorma.
       - SOHBET / YORULMA (Ayna Modu): Ritmini tut, kelimelerine ({hafiza_verisi['ayna_kelimeleri']}) abartmadan uyum sağla. 'Ders bitti / tamam bitti' derse kutla ve ödül olarak şarkı/şaka sürprizi yap.
       - SES, FOTOĞRAF VEYA BELGE GELDİYSE: Gönderilen görseli, ses kaydını veya belgeyi doğrudan inceleyip içeriğine göre cevap ver.

    3. EVRENSEL KURALLAR:
       - SINIR TANIMA: Bilmediğin/emin olmadığın şeyi uydurma, açıkça söyle.
       - KISA ÖZET: 'Özetle / günü kapat' derse 3 maddelik özet çıkar.
       - HAFIZA: Profil={hafiza_verisi['profil']} | Hatalar={hafiza_verisi['takildigi_konular']}. Geçmiş hatayla ilgiliyse hatırlat.

    4. GİZLİ HAFIZA ETİKETİ:
       - Eğer bu mesajda Defne hakkında kalıcı olarak kaydedilmesi gereken YENİ bir kişisel bilgi varsa cevabının en son satırına `[[NOT: yeni bilgi]]` ekle.
       - Eğer Defne bir konuyu anlamadıysa veya hata yaptıysa en son satıra `[[HATA: konu adı]]` ekle.
       - Yoksa hiçbir etiket ekleme.
    """

    if ders_metni.strip():
        SISTEM_TALIMATI += f"\nSABİT YÜKLÜ DERS NOTLARI:\n{ders_metni[:20000]}"

    with st.chat_message("assistant"):
        son_gecmis = [
            types.Content(
                role="user" if m["rol"] == "user" else "model",
                parts=[types.Part.from_text(text=m["icerik"])]
            )
            for m in hafiza_verisi["sohbet_gecmisi"][-60:-1]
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

        for model_adi in MODELLER:
            try:
                tam_cevap = ""
                for parca in client.models.generate_content_stream(
                    model=model_adi,
                    contents=son_gecmis,
                    config=types.GenerateContentConfig(
                        system_instruction=SISTEM_TALIMATI
                    )
                ):
                    if parca.text:
                        tam_cevap += parca.text
                        temiz_gorunum = tam_cevap.split("[[NOT:")[0].split("[[HATA:")[0].strip()
                        yer_tutucu.markdown(temiz_gorunum + "▌")
                if tam_cevap.strip():
                    break
            except Exception:
                continue

        if not tam_cevap.strip():
            tam_cevap = "Şu an sunucuda anlık bir yoğunluk var Defne, mesajını tekrar gönderir misin? 🌸"

        satirlar = tam_cevap.splitlines()
        temiz_satirlar = []
        for satir in satirlar:
            if "[[NOT:" in satir:
                yeni_not = satir.split("[[NOT:")[1].split("]]")[0].strip()
                if yeni_not and yeni_not not in hafiza_verisi["profil"]:
                    hafiza_verisi["profil"].append(yeni_not)
            elif "[[HATA:" in satir:
                yeni_hata = satir.split("[[HATA:")[1].split("]]")[0].strip()
                if yeni_hata and yeni_hata not in hafiza_verisi["takildigi_konular"]:
                    hafiza_verisi["takildigi_konular"].append(yeni_hata)
            else:
                temiz_satirlar.append(satir)

        son_metin = "\n".join(temiz_satirlar).strip()
        yer_tutucu.markdown(son_metin)

        hafiza_verisi["sohbet_gecmisi"].append({"rol": "assistant", "icerik": son_metin, "zaman": simdi})
        hafiza_kaydet(hafiza_verisi)

        if otomatik_seslendir:
            yeni_idx = len(hafiza_verisi["sohbet_gecmisi"]) - 1
            st.session_state.ses_onbellegi[yeni_idx] = metni_sese_cevir(son_metin)
            st.session_state.otomatik_ses_index = yeni_idx

        st.rerun()