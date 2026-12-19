import re
import json
import logging
from pathlib import Path
from datetime import datetime, timezone, timedelta
import streamlit.components.v1 as components
from config import API_KEY, tr_simdi, tr_selamla
from prompts import live_sistem_talimati

logger = logging.getLogger(__name__)
HTML_PATH = Path(__file__).parent / "panel.html"

def gemini_ephemeral_token_uret(client):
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
    except Exception as e:
        logger.warning("Ephemeral token üretilemedi, API_KEY kullanılıyor: %s", e)
    return API_KEY

def canli_sohbet_paneli_ciz(api_key, profil_listesi, hata_listesi, ders_metni="", supabase_url="", supabase_key="", aktif_sohbet_id="", aktif_sohbet_baslik=""):
    simdi_str = tr_simdi().strftime("%d.%m.%Y %H:%M")
    selam = tr_selamla()
    sistem_ozeti = live_sistem_talimati(simdi_str, selam, profil_listesi, hata_listesi, ders_metni)
    temiz_key = re.sub(r'[\s"\']+', '', str(api_key))

    html_sablon = HTML_PATH.read_text(encoding="utf-8")
    dolu_html = (
        html_sablon
        .replace("__API_KEY__", json.dumps(temiz_key))
        .replace("__SYS_PROMPT__", json.dumps(sistem_ozeti))
        .replace("__SB_URL__", json.dumps(supabase_url))
        .replace("__SB_KEY__", json.dumps(supabase_key))
        .replace("__SOHBET_ID__", json.dumps(aktif_sohbet_id))
        .replace("__BASLIK_GUNCELLENDI__", json.dumps(aktif_sohbet_baslik != "Yeni Sohbet 🌸"))
    )
    components.html(dolu_html, height=355)
