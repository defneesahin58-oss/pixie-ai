import json
import logging
import streamlit as st
from google.genai import types

logger = logging.getLogger(__name__)

def quiz_uret(client, modeller, konu_veya_ders, kaynak_metin="", soru_sayisi=3):
    """Gemini'den yapılandırılmış JSON formatında çoktan seçmeli quiz soruları üretir."""
    baglam = f"\n\nKullanıcının Ders Notları (öncelikle buradan sor):\n{kaynak_metin[:8000]}" if kaynak_metin.strip() else ""
    istek = f"""
    Konu / Ders: "{konu_veya_ders}"
    Soru sayısı: {soru_sayisi}

    GÖREV:
    Aşağıdaki JSON şemasına birebir uyan, Türkçe, öğretici ve sınav formatında {soru_sayisi} adet çoktan seçmeli soru üret.
    Sadece saf JSON listesi döndür, başına veya sonuna ```json yazma veya açıklama ekleme.

    Şema:
    [
      {{
        "soru": "Soru metni?",
        "secenekler": ["A) ...", "B) ...", "C) ...", "D) ..."],
        "dogru_index": 0,
        "konu": "Sorunun ait olduğu kısa alt konu adı",
        "aciklama": "Doğru cevabın kısa ve net açıklaması"
      }}
    ]
    {baglam}
    """
    for model_adi in modeller:
        try:
            yanit = client.models.generate_content(
                model=model_adi,
                contents=istek,
                config=types.GenerateContentConfig(response_mime_type="application/json")
            )
            if yanit.text:
                ham = yanit.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                veri = json.loads(ham)
                if isinstance(veri, list) and veri:
                    return veri
        except Exception as e:
            logger.warning("Quiz üretme hatası (%s): %s", model_adi, e)
    return []

def quiz_panelini_ciz(hafiza_verisi, hafiza_kaydet_fn):
    """Aktif quiz sorularını etkileşimli kart olarak çizer ve yanlışları Hata Arşivi'ne ekler."""
    sorular = st.session_state.get("aktif_quiz", [])
    if not sorular:
        return

    with st.container(border=True):
        c_baslik, c_kapat = st.columns([0.8, 0.2])
        c_baslik.markdown("### 📝 Aktif Mini Quiz")
        if c_kapat.button("❌ Kapat", key="quiz_kapat", use_container_width=True):
            st.session_state.aktif_quiz = []
            st.session_state.quiz_cevaplari = {}
            st.rerun()

        if "quiz_cevaplari" not in st.session_state:
            st.session_state.quiz_cevaplari = {}

        dogru_sayisi = 0
        cevaplanan_sayisi = 0

        for idx, q in enumerate(sorular):
            st.markdown(f"**{idx + 1}. {q.get('soru', '')}**")
            secenekler = q.get("secenekler", [])
            dogru_idx = int(q.get("dogru_index", 0))
            konu = q.get("konu", "Genel Tekrar").strip()
            aciklama = q.get("aciklama", "")

            secim = st.radio(
                "Cevabını seç:",
                secenekler,
                index=None,
                key=f"quiz_radio_{idx}",
                label_visibility="collapsed"
            )

            if idx not in st.session_state.quiz_cevaplari:
                if st.button("✅ Kontrol Et", key=f"quiz_kontrol_{idx}"):
                    if secim is not None:
                        secilen_idx = secenekler.index(secim)
                        dogru_mu = (secilen_idx == dogru_idx)
                        st.session_state.quiz_cevaplari[idx] = dogru_mu

                        # Yanlış yapıldıysa otomatik Hata Arşivi'ne ekle
                        if not dogru_mu and konu and konu not in hafiza_verisi["takildigi_konular"]:
                            hafiza_verisi["takildigi_konular"].append(konu)
                            hafiza_kaydet_fn(hafiza_verisi)
                            st.toast(f"⚠️ '{konu}' otomatik Hata Arşivi'ne eklendi!")
                        st.rerun()
                    else:
                        st.warning("Önce bir şık seçmelisin 🌸")
            else:
                cevaplanan_sayisi += 1
                if st.session_state.quiz_cevaplari[idx]:
                    dogru_sayisi += 1
                    st.success(f"🎉 Doğru! {aciklama}")
                else:
                    dogru_metin = secenekler[dogru_idx] if 0 <= dogru_idx < len(secenekler) else ""
                    st.error(f"❌ Yanlış. Doğru cevap: **{dogru_metin}**\n\n💡 {aciklama}")
            st.divider()

        if cevaplanan_sayisi == len(sorular):
            st.info(f"🏁 **Quiz Bitti!** Sonuç: **{dogru_sayisi} / {len(sorular)}** doğru ✨")
