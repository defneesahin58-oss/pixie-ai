import os
import json
import uuid
import logging
import urllib.request
from urllib.parse import quote
import streamlit as st
from config import HAFIZA_DOSYASI, SUPABASE_URL, SUPABASE_KEY, tr_simdi

logger = logging.getLogger(__name__)

VARSAYILAN_PROFIL = [
    "Defne, 20 yaşında, Ankara'da yaşıyor.",
    "Pixie'yi Defne geliştirdi ve kodladı.",
    "Biyomedikal Cihaz Teknolojisi 2. sınıf ve AÖF Tıbbi Dokümantasyon okuyor.",
    "İlgi alanları: Oyunlar (Sims 4, Stardew Valley), el işi takı, kitaplar, tavşanlar, şeftali.",
    "Öğrenme stili: Görsel, analojik, oyun/günlük hayat benzetmeleriyle hızlı kavrıyor."
]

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
        istek = urllib.request.Request(
            f"{SUPABASE_URL}/rest/v1/{endpoint}",
            data=data_bytes,
            headers=headers,
            method=method
        )
        with urllib.request.urlopen(istek, timeout=6) as yanit:
            ham = yanit.read().decode("utf-8")
            return json.loads(ham) if ham else []
    except Exception as e:
        logger.warning("Supabase [%s %s] hatası: %s", method, endpoint, e)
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
    except Exception as e:
        logger.warning("Yerel hafıza yazılamadı: %s", e)

def hafiza_yukle(zorla_buluttan=False):
    if not zorla_buluttan and "pixie_hafiza_cache" in st.session_state and isinstance(st.session_state.pixie_hafiza_cache, dict):
        return st.session_state.pixie_hafiza_cache

    onceki_aktif_id = None
    if "pixie_hafiza_cache" in st.session_state and isinstance(st.session_state.pixie_hafiza_cache, dict):
        onceki_aktif_id = st.session_state.pixie_hafiza_cache.get("aktif_sohbet_id")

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
        except Exception as e:
            logger.warning("Yerel hafıza okunamadı: %s", e)
            veri = None

    if not isinstance(veri, dict):
        ilk_sohbet = yeni_sohbet_olustur()
        if supabase_aktif_mi():
            sb_yeni_sohbet_ekle(ilk_sohbet["id"], ilk_sohbet["baslik"])
            for p in VARSAYILAN_PROFIL:
                sb_hafiza_notu_ekle(p)
        veri = {
            "profil": list(VARSAYILAN_PROFIL),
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
