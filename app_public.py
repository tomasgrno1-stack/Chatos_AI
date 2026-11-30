cat << 'EOF' > ~/Plocha/app.py
import streamlit as st
import time
import datetime
import subprocess
import os
import random
import hashlib

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

# ==============================================================================
# 1. KONFIGURÁCIA APLIKÁCIE A ZÁKLADNÝ STAV
# ==============================================================================
st.set_page_config(
    page_title="Chatoš AI",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded"
)

DEFAULT_WELCOME = (
    "Ahoj! Som **Chatoš AI** – tvoj osobný inteligentný asistent. "
    "Môžeme spolu vymýšľať nápady, písať texty, ladiť kód, zahrať si rýchly kvíz "
    "alebo preniesť rozpracovaný text rovno do **LibreOffice**. Na čo máš dnes chuť?"
)

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": DEFAULT_WELCOME,
            "time": datetime.datetime.now().strftime("%H:%M:%S"),
            "mode": "Bežný parťák"
        }
    ]

if "chatos_theme" not in st.session_state:
    st.session_state.chatos_theme = "Aurora Pulse"

if "chatos_mode" not in st.session_state:
    st.session_state.chatos_mode = "Bežný parťák"

if "draft_text" not in st.session_state:
    st.session_state.draft_text = ""

if "msg_counter" not in st.session_state:
    st.session_state.msg_counter = 0

if "quiz_score" not in st.session_state:
    st.session_state.quiz_score = 0

if "quiz_index" not in st.session_state:
    st.session_state.quiz_index = 0

if "typing_speed" not in st.session_state:
    st.session_state.typing_speed = 0.018

if "show_timestamps" not in st.session_state:
    st.session_state.show_timestamps = True

# ==============================================================================
# 2. VIZUÁLNE TÉMY PRE CHATOŠA AI
# ==============================================================================
CHATOS_THEMES = {
    "Aurora Pulse": {
        "bg": "#070913",
        "card": "#101528",
        "card_alt": "#161d38",
        "primary": "#7c3aed",
        "secondary": "#06b6d4",
        "text": "#f8fafc",
        "muted": "#94a3b8",
        "border": "rgba(124, 58, 237, 0.35)",
        "shadow": "0 10px 30px rgba(124, 58, 237, 0.22)",
        "badge_bg": "rgba(6, 182, 212, 0.15)",
        "badge_text": "#22d3ee"
    },
    "Cyber Tokyo": {
        "bg": "#0b0612",
        "card": "#170c24",
        "card_alt": "#221136",
        "primary": "#f43f5e",
        "secondary": "#a855f7",
        "text": "#fdf4ff",
        "muted": "#c4b5fd",
        "border": "rgba(244, 63, 94, 0.35)",
        "shadow": "0 10px 30px rgba(244, 63, 94, 0.22)",
        "badge_bg": "rgba(244, 63, 94, 0.15)",
        "badge_text": "#fb7185"
    },
    "Retro CRT": {
        "bg": "#040d06",
        "card": "#091a0d",
        "card_alt": "#0f2915",
        "primary": "#22c55e",
        "secondary": "#84cc16",
        "text": "#dcfce7",
        "muted": "#86efac",
        "border": "rgba(34, 197, 94, 0.35)",
        "shadow": "0 10px 28px rgba(34, 197, 94, 0.18)",
        "badge_bg": "rgba(34, 197, 94, 0.15)",
        "badge_text": "#4ade80"
    },
    "Frost Glass": {
        "bg": "#0f172a",
        "card": "#1e293b",
        "card_alt": "#273549",
        "primary": "#38bdf8",
        "secondary": "#818cf8",
        "text": "#f1f5f9",
        "muted": "#cbd5e1",
        "border": "rgba(148, 163, 184, 0.25)",
        "shadow": "0 10px 30px rgba(15, 23, 42, 0.45)",
        "badge_bg": "rgba(56, 189, 248, 0.15)",
        "badge_text": "#7dd3fc"
    }
}

th = CHATOS_THEMES[st.session_state.chatos_theme]

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600;700&display=swap');

.stApp {{
    background: radial-gradient(circle at top right, {th['primary']}18, transparent 45%),
                radial-gradient(circle at bottom left, {th['secondary']}14, transparent 45%),
                {th['bg']};
    color: {th['text']};
    font-family: 'Plus Jakarta Sans', sans-serif;
}}

#MainMenu {{visibility: hidden;}}
footer {{visibility: hidden;}}
header {{visibility: hidden;}}

@keyframes floatGlow {{
    0% {{ box-shadow: 0 0 18px {th['primary']}25; }}
    50% {{ box-shadow: 0 0 32px {th['secondary']}35; }}
    100% {{ box-shadow: 0 0 18px {th['primary']}25; }}
}}

.chatos-banner {{
    background: linear-gradient(135deg, {th['card']} 0%, {th['card_alt']} 100%);
    border: 1px solid {th['border']};
    border-radius: 22px;
    padding: 22px 26px;
    margin-bottom: 18px;
    animation: floatGlow 5s infinite ease-in-out;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
}}

.chatos-title {{
    font-size: 32px;
    font-weight: 800;
    letter-spacing: -0.5px;
    background: linear-gradient(90deg, {th['text']}, {th['secondary']}, {th['primary']});
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0;
    line-height: 1.15;
}}

.chatos-sub {{
    color: {th['muted']};
    font-size: 14px;
    margin-top: 6px;
}}

.chatos-pill {{
    background: {th['badge_bg']};
    color: {th['badge_text']};
    border: 1px solid {th['border']};
    padding: 7px 14px;
    border-radius: 999px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
}}

.stat-box {{
    background: {th['card']};
    border: 1px solid {th['border']};
    border-radius: 16px;
    padding: 14px 16px;
    text-align: center;
    box-shadow: {th['shadow']};
}}

.stat-num {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 22px;
    font-weight: 700;
    color: {th['badge_text']};
}}

.stat-label {{
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    color: {th['muted']};
    margin-top: 2px;
}}

.stChatMessage {{
    background: {th['card']} !important;
    border: 1px solid {th['border']} !important;
    border-radius: 18px !important;
    padding: 14px 18px !important;
    margin-bottom: 12px !important;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.2) !important;
}}

.stChatInput textarea, .stChatInput input {{
    background-color: {th['card_alt']} !important;
    color: {th['text']} !important;
    border: 1px solid {th['border']} !important;
    border-radius: 16px !important;
}}

.stButton > button {{
    background: linear-gradient(135deg, {th['card_alt']}, {th['card']}) !important;
    color: {th['text']} !important;
    border: 1px solid {th['border']} !important;
    border-radius: 13px !important;
    font-weight: 600 !important;
    padding: 8px 14px !important;
    transition: all 0.2s ease !important;
}}

.stButton > button:hover {{
    border-color: {th['secondary']} !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 18px {th['primary']}30 !important;
}}

[data-testid="stSidebar"] {{
    background: {th['card']} !important;
    border-right: 1px solid {th['border']} !important;
}}

.stTabs [data-baseweb="tab-list"] {{
    background-color: {th['card']} !important;
    border: 1px solid {th['border']} !important;
    border-radius: 16px !important;
    padding: 6px !important;
    gap: 6px;
}}

.stTabs [data-baseweb="tab"] {{
    border-radius: 11px !important;
    color: {th['muted']} !important;
    font-weight: 600 !important;
}}

.stTabs [aria-selected="true"] {{
    background: linear-gradient(135deg, {th['primary']}, {th['secondary']}) !important;
    color: #ffffff !important;
}}

code, pre {{
    font-family: 'JetBrains Mono', monospace !important;
}}
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 3. POMOCNÉ FUNKCIE A INTELIGENTNÉ ODPOVEDE CHATOŠA AI
# ==============================================================================
def run_bg(cmd):
    try:
        subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False

def count_stats(text):
    words = len(text.split())
    chars = len(text)
    read_sec = max(1, round((words / 200) * 60))
    return words, chars, read_sec

def build_reply(user_text, mode):
    clean = user_text.strip()
    low = clean.lower()

    # Priame akcie v systéme
    if any(k in low for k in ["otvor writer", "spusti writer", "libreoffice writer"]):
        run_bg("libreoffice --writer &")
        return "Práve som spustil **LibreOffice Writer**! Môžeš začať písať dokument a kedykoľvek si sem prísť po nápady alebo osnovu."

    if any(k in low for k in ["otvor calc", "spusti calc", "tabuľku"]):
        run_bg("libreoffice --calc &")
        return "Spúšťam **LibreOffice Calc** na tabuľky a výpočty. Ak potrebuješ vzorce alebo štruktúru dát, stačí napísať!"

    if any(k in low for k in ["otvor impress", "prezentáciu"]):
        run_bg("libreoffice --impress &")
        return "Otváram **LibreOffice Impress** na prezentácie. Chceš pomôcť rozvrhnúť snímky (slajdy)?"

    # Režim: Kóder & Ladic
    if mode == "Kóder & Ladic":
        if "python" in low or "skript" in low or "funkcia" in low:
            return (
                f"Pozrel som sa na požiadavku: **{clean}**.\n\n"
                "Tu je čistý a čitateľný základ v Pythone, na ktorom môžeš hneď stavať:\n\n"
                "```python\n"
                "def spracuj_ulohu(nazov: str, priority: int = 1) -> dict:\n"
                "    return {\n"
                "        'uloha': nazov,\n"
                "        'priorita': priority,\n"
                "        'stav': 'pripravene'\n"
                "    }\n\n"
                "vysledok = spracuj_ulohu('Chatoš AI vylepšenie', priority=2)\n"
                "print(vysledok)\n"
                "```\n\n"
                "Chceš tento kód upraviť na konkrétny problém alebo pridať ošetrenie chýb?"
            )
        return (
            f"**[DEV MÓD]** Spracovávam zadanie: `{clean}`.\n\n"
            "Ak riešiš chybu alebo chceš navrhnúť štruktúru programu:\n"
            "1. Napíš, čo má program robiť na vstupe a čo na výstupe.\n"
            "2. Ak ti niečo hádže chybu, prilep sem presný text chyby.\n"
            "3. Navrhnem ti čisté riešenie krok za krokom."
        )

    # Režim: Spisovateľ & Slohy
    if mode == "Spisovateľ & Slohy":
        return (
            f"Pripravil som pre teba prehľadnú štruktúru pre tému **{clean}**:\n\n"
            "### 1. Úvod\n"
            "* Zaujať čitateľa hneď prvou vetou (otázka, zaujímavosť alebo silný obraz).\n"
            "* Jasne pomenovať tému a prečo je dôležitá.\n\n"
            "### 2. Jadro textu (2 – 3 odseky)\n"
            "* **Prvý bod:** Hlavná myšlienka + konkrétny príklad.\n"
            "* **Druhý bod:** Porovnanie, súvislosť alebo vývoj v čase.\n"
            "* **Tretí bod:** Praktický pohľad alebo zaujímavý detail.\n\n"
            "### 3. Záver\n"
            "* Zhrnúť hlavné posolstvo bez opakovania tých istých slov.\n"
            "* Nechať silnú bodku na záver.\n\n"
            "Chceš, aby som tento text rovno rozpracoval do súvislých odsekov?"
        )

    # Režim: Nárečový / Vtipný mód
    if mode == "Nárečový / Vtipný mód":
        variants = [
            f"No tak počúvaj, čo sa týka **„{clean}“** – keby to malo bežať na kolesách, už to fičí po ceste! Poďme to rozobrať tak, aby to malo šťavu a dávalo zmysel.",
            f"Ha, dobrá trefa s tým **„{clean}“**! Žiadne zbytočné omáčky – povieme si, čo je podstatné, a hneď máme plán.",
            f"Tak toto je poriadna téma: **„{clean}“**. Chceš to poňať naľahko s humorom, alebo to vezmeme pekne vážne a do hĺbky?"
        ]
        return random.choice(variants)

    # Režim: Mozgový búrlivák (Nápady)
    if mode == "Mozgový búrlivák (Nápady)":
        return (
            f"Tu sú 4 čerstvé nápady na tému **{clean}**:\n\n"
            "1. **Rýchly štart:** Malý prototyp alebo mini-verzia, ktorú spravíš za jeden večer a hneď vidíš výsledok.\n"
            "2. **Vizuálny prvok:** Pridať prehľadný prehľad, tabuľku alebo pekný dizajn, aby to hneď pútalo pozornosť.\n"
            "3. **Interaktivita:** Niečo, čo si človek môže sám vyskúšať, preklikať alebo otestovať.\n"
            "4. **Vlastný podpis:** Pridať do toho detail, ktorý to odlíši od bežných vecí.\n\n"
            "Ktorý z týchto štyroch smerov ťa chytil najviac?"
        )

    # Režim: Kvízmajster
    if mode == "Kvízmajster":
        return (
            f"Spravme si kvízovú vsuvku na tému **{clean}**!\n\n"
            "**Otázka na rozbeh:** Ak by si mal túto tému vysvetliť niekomu v jednej jedinej vete, ktoré kľúčové slovo by tam nesmelo chýbať?\n\n"
            "Napíš svoju odpoveď a poďme ďalej – alebo prepni na záložku **Minihra & Kvíz**!"
        )

    # Predvolený: Bežný parťák
    if any(g in low for g in ["ahoj", "čau", "nazdar", "zdar"]):
        return "Ahoj! Som tu a pripravený. Môžeme rozbehnúť nový nápad, napísať text, vymyslieť kód alebo si len tak pokecať. Čo máš na pláne?"

    if "ďakujem" in low or "dík" in low:
        return "Niet za čo! Kedykoľvek budeš potrebovať ďalší nápad, úpravu textu alebo pomoc s projektom, stačí napísať."

    return (
        f"Rozumiem tvojej správe: **{clean}**.\n\n"
        "Tu je niekoľko spôsobov, ako s tým môžeme hneď pokračovať:\n"
        "* **Rozpracovať do hĺbky** – doplním konkrétne kroky, príklady alebo vysvetlenie.\n"
        "* **Pripraviť podklad do dokumentu** – prenesiem to do pracovného zošita alebo otvorím **LibreOffice Writer**.\n"
        "* **Zmeniť štýl odpovede** – v ľavom paneli môžeš kedykoľvek prepnúť režim Chatoša AI."
    )
EOF
