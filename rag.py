import io
import re
import math
from collections import Counter
from pypdf import PdfReader

# Ders listesi (Biyomedikal 2. Sınıf Güz & Tıbbi Dokümantasyon 1. Sınıf Güz)
DERSLER = [
    "📚 Tümü",
    # --- Biyomedikal Cihaz Teknolojisi (2. Sınıf Güz) ---
    "🔧 Sayısal Elektronik (Hümeyra Hoca)",
    "🏥 Ameliyathane ve Yaşam Destek Cihazları (Cansu Hoca)",
    "🩺 Tedavi Cihazları (Hamza Hoca)",
    "📈 Fizyolojik Sinyal İzleyiciler (Cansu Hoca)",
    "🛠️ Arıza Giderme ve Arıza Analizi (Hamza Hoca)",
    "🧰 Bakım ve Sarf Malzemeleri (Hümeyra Hoca)",
    "⚖️ Kalibrasyon (Hümeyra Hoca)",
    "🎯 Kariyer Planlama (Alişan Hoca)",
    # --- Tıbbi Dokümantasyon ve Sekreterlik (1. Sınıf Güz) ---
    "📖 Temel Sağlık ve Hastalık Bilgisi",
    "🗂️ Tıbbi Belgeleme",
    "🧬 Tıp Terimleri",
    "💻 Temel Bilgi Teknolojileri",
    "🤝 Halkla İlişkiler ve İletişim",
    "📝 Genel Ders Notları",
]

def _kelimelere_ayir(metin):
    """Türkçe karakterleri koruyarak küçük harf kelime listesi çıkarır."""
    metin = metin.lower()
    kelimeler = re.findall(r"[a-zçğıöşü0-9]{2,}", metin)
    # Çok yaygın bağlaçları ele
    durak_kelimeler = {"ve", "veya", "ile", "bir", "bu", "şu", "için", "gibi", "daha", "çok", "ise", "ama", "de", "da", "mi", "mı", "mu", "mü", "ne", "olan", "olarak"}
    return [k for k in kelimeler if k not in durak_kelimeler]

def pdf_veya_txt_parcala(dosya_baytlari, dosya_adi, ders_adi="Genel Ders Notları", parca_boyutu=800, ortusme=150):
    """Dosyayı sayfa numaralı ve örtüşen (overlapping) küçük parçalara böler."""
    parcalar = []
    sayfalar = []

    if dosya_adi.lower().endswith(".pdf"):
        okuyucu = PdfReader(io.BytesIO(dosya_baytlari))
        for sayfa_no, sayfa in enumerate(okuyucu.pages, start=1):
            yazi = (sayfa.extract_text() or "").strip()
            if yazi:
                sayfalar.append((sayfa_no, yazi))
    else:
        yazi = dosya_baytlari.decode("utf-8", errors="ignore").strip()
        if yazi:
            sayfalar.append((1, yazi))

    for sayfa_no, yazi in sayfalar:
        yazi = re.sub(r"\s+", " ", yazi)
        if len(yazi) <= parca_boyutu:
            parcalar.append({
                "dosya": dosya_adi,
                "ders": ders_adi,
                "sayfa": sayfa_no,
                "metin": yazi,
            })
        else:
            baslangic = 0
            while baslangic < len(yazi):
                bitis = baslangic + parca_boyutu
                parca_metin = yazi[baslangic:bitis].strip()
                if parca_metin:
                    parcalar.append({
                        "dosya": dosya_adi,
                        "ders": ders_adi,
                        "sayfa": sayfa_no,
                        "metin": parca_metin,
                    })
                baslangic += parca_boyutu - ortusme

    return parcalar

def notlarda_ara(soru, tum_parcalar, secili_ders="📚 Tümü", top_k=4):
    """Soruya en çok benzeyen top_k parçayı (TF-IDF benzeri skorlama ile) bulur."""
    if not tum_parcalar or not soru.strip():
        return []

    if secili_ders and secili_ders != "📚 Tümü":
        havuz = [p for p in tum_parcalar if p.get("ders") == secili_ders]
    else:
        havuz = tum_parcalar

    if not havuz:
        return []

    soru_kelimeleri = _kelimelere_ayir(soru)
    if not soru_kelimeleri:
        return havuz[:top_k]

    # Basit IDF hesabı (nadir/teknik terimler daha yüksek puan alır)
    toplam_belge = len(havuz)
    belge_frekansi = Counter()
    parca_sayaclari = []
    for p in havuz:
        kelimeler = _kelimelere_ayir(p["metin"])
        sayac = Counter(kelimeler)
        parca_sayaclari.append(sayac)
        for k in set(kelimeler):
            belge_frekansi[k] += 1

    skorlar = []
    for idx, p in enumerate(havuz):
        sayac = parca_sayaclari[idx]
        skor = 0.0
        for sk in soru_kelimeleri:
            if sk in sayac:
                tf = sayac[sk]
                idf = math.log((toplam_belge + 1) / (belge_frekansi[sk] + 1)) + 1.0
                skor += tf * idf
        if skor > 0:
            skorlar.append((skor, p))

    skorlar.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in skorlar[:top_k]]

def rag_baglami_olustur(bulunan_parcalar):
    """Bulunan parçaları kaynak etiketli tek bir metin bloğuna çevirir."""
    if not bulunan_parcalar:
        return ""
    satirlar = []
    for p in bulunan_parcalar:
        satirlar.append(
            f"[Kaynak: {p['dosya']} | Ders: {p['ders']} | Sayfa: {p['sayfa']}]\n{p['metin']}"
        )
    return "\n\n---\n\n".join(satirlar)
