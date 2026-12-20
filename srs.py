from datetime import datetime, timedelta
import streamlit as st

ARALIKLAR = [1, 3, 7, 14]  # Gün bazında tekrar aralıkları

def _bugun_str():
    return datetime.now().strftime("%Y-%m-%d")

def srs_normalize(hafiza_verisi):
    """Eski string listesi olan takildigi_konular'ı SRS sözlük yapısına dönüştürür."""
    if "srs_konular" not in hafiza_verisi or not isinstance(hafiza_verisi["srs_konular"], dict):
        hafiza_verisi["srs_konular"] = {}

    # Eski listedeki konuları otomatik içeri aktar
    for konu in hafiza_verisi.get("takildigi_konular", []):
        k = str(konu).strip()
        if k and k not in hafiza_verisi["srs_konular"]:
            hafiza_verisi["srs_konular"][k] = {
                "seviye": 0,
                "sonraki_tekrar": _bugun_str(),  # İlk eklemede hemen tekrar edilebilir
            }
    return hafiza_verisi

def srs_konu_ekle(hafiza_verisi, konu):
    """Yeni bir hata konusunu 1. gün (yarın) tekrarına planlar."""
    srs_normalize(hafiza_verisi)
    k = str(konu).strip()
    if not k:
        return
    if k not in hafiza_verisi["takildigi_konular"]:
        hafiza_verisi["takildigi_konular"].append(k)
    yarin = (datetime.now() + timedelta(days=ARALIKLAR[0])).strftime("%Y-%m-%d")
    hafiza_verisi["srs_konular"][k] = {
        "seviye": 0,
        "sonraki_tekrar": yarin,
    }

def srs_bugun_tekrar_listesi(hafiza_verisi):
    """Tekrar tarihi bugün veya geçmiş olan konuları döndürür."""
    srs_normalize(hafiza_verisi)
    bugun = _bugun_str()
    return [
        (konu, bilgi)
        for konu, bilgi in hafiza_verisi["srs_konular"].items()
        if bilgi.get("sonraki_tekrar", bugun) <= bugun
    ]

def srs_guncelle(hafiza_verisi, konu, bildi_mi):
    """Kullanıcı bildiyse seviyeyi artırır (1→3→7→14 gün), bilemediyse başa (1 gün) sarar."""
    srs_normalize(hafiza_verisi)
    if konu not in hafiza_verisi["srs_konular"]:
        return
    mevcut_seviye = int(hafiza_verisi["srs_konular"][konu].get("seviye", 0))
    if bildi_mi:
        yeni_seviye = min(mevcut_seviye + 1, len(ARALIKLAR) - 1)
    else:
        yeni_seviye = 0

    gun = ARALIKLAR[yeni_seviye]
    yeni_tarih = (datetime.now() + timedelta(days=gun)).strftime("%Y-%m-%d")
    hafiza_verisi["srs_konular"][konu] = {
        "seviye": yeni_seviye,
        "sonraki_tekrar": yeni_tarih,
    }

def srs_bildirim_karti_ciz(hafiza_verisi, hafiza_kaydet_fn):
    """Ana ekranda bugün tekrar zamanı gelen konular varsa kart olarak gösterir."""
    bekleyenler = srs_bugun_tekrar_listesi(hafiza_verisi)
    if not bekleyenler:
        return

    with st.expander(f"⏰ Bugün tekrar edilecek {len(bekleyenler)} konu var!", expanded=True):
        for konu, bilgi in bekleyenler:
            seviye = int(bilgi.get("seviye", 0))
            sonraki_gun = ARALIKLAR[min(seviye + 1, len(ARALIKLAR) - 1)]
            c1, c2, c3 = st.columns([0.56, 0.22, 0.22])
            c1.markdown(f"⚠️ **{konu}** *(Aşama {seviye + 1}/4)*")
            if c2.button(f"✅ Bildim (+{sonraki_gun}g)", key=f"srs_ok_{konu}", use_container_width=True):
                srs_guncelle(hafiza_verisi, konu, True)
                hafiza_kaydet_fn(hafiza_verisi)
                st.toast(f"🎉 '{konu}' {sonraki_gun} gün sonraya ertelendi!")
                st.rerun()
            if c3.button("🔄 Unuttum (1g)", key=f"srs_no_{konu}", use_container_width=True):
                srs_guncelle(hafiza_verisi, konu, False)
                hafiza_kaydet_fn(hafiza_verisi)
                st.toast(f"🔁 '{konu}' yarın tekrar sorulacak.")
                st.rerun()
