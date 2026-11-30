cat << 'EOF' > ~/Plocha/app.py
import streamlit as st
import time
import datetime
import subprocess
import os
import random
import math
import json
import hashlib

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

# ==============================================================================
# 1. KONFIGURÁCIA APLIKÁCIE A STAVOVÉ PREMENNÉ
# ==============================================================================
st.set_page_config(
    page_title="Chatoš AI",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

INTRO_MESSAGE = (
    "Ahoj! Som **Chatoš AI** – tvoj osobný AI parťák v plnej sile. "
    "Môžeme spolu tvoriť nápady, písať texty, ladiť kód, zahrať si hry "
    "alebo poslať rozpracovaný materiál rovno do **LibreOffice**. Na čo sa dnes vrhneme?"
)

def init_state():
    defaults = {
        "messages": [
            {
                "role": "assistant",
                "content": INTRO_MESSAGE,
                "time": datetime.datetime.now().strftime("%H:%M:%S"),
                "personality": "Chatoš Klasik",
                "mood": "Energický"
            }
        ],
        "theme_name": "Neon Chatoš",
        "personality": "Chatoš Klasik",
        "mood": "Energický",
        "typing_delay": 0.02,
        "show_meta": True,
        "show_banner_clock": True,
        "compact_mode": False,
        "notes_buffer": "",
        "doc_title": "Chatos_Dokument",
        "total_questions": 0,
        "quiz_score": 0,
        "quiz_streak": 0,
        "quiz_pos": 0,
        "quiz_answered": False,
        "riddle_pos": 0,
        "riddle_revealed": False,
        "lucky_number": random.randint(1, 999),
        "favorite_topics": ["Technológie", "Písanie", "Nápady"],
        "custom_snippets": [
            "Napíš stručné zhrnutie hlavných bodov.",
            "Vymysli kreatívny názov projektu a krátky popis.",
            "Rozdeľ túto tému na 5 prehľadných krokov."
        ]
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

init_state()

# ==============================================================================
# 2. VIZUÁLNE TÉMY CHATOŠA AI (FARBY, RÁMČEKY, ŽIARA, FONTY)
# ==============================================================================
THEMES = {
    "Neon Chatoš": {
        "bg_main": "#080b16",
        "bg_grad_1": "rgba(99, 102, 241, 0.16)",
        "bg_grad_2": "rgba(168, 85, 247, 0.14)",
        "surface": "#11162a",
        "surface_2": "#18203c",
        "border": "rgba(129, 140, 248, 0.32)",
        "accent": "#818cf8",
        "accent_2": "#c084fc",
        "text": "#f8fafc",
        "subtext": "#94a3b8",
        "header_grad": "linear-gradient(135deg, #4f46e5 0%, #7e22ce 55%, #db2777 100%)",
        "shadow": "0 10px 30px rgba(79, 70, 229, 0.25)"
    },
    "Emerald Matrix": {
        "bg_main": "#040d08",
        "bg_grad_1": "rgba(16, 185, 129, 0.14)",
        "bg_grad_2": "rgba(52, 211, 153, 0.10)",
        "surface": "#0a1912",
        "surface_2": "#10281d",
        "border": "rgba(16, 185, 129, 0.32)",
        "accent": "#34d399",
        "accent_2": "#a3e635",
        "text": "#ecfdf5",
        "subtext": "#86efac",
        "header_grad": "linear-gradient(135deg, #059669 0%, #0f766e 60%, #15803d 100%)",
        "shadow": "0 10px 30px rgba(16, 185, 129, 0.20)"
    },
    "Sunset Synth": {
        "bg_main": "#120814",
        "bg_grad_1": "rgba(244, 63, 94, 0.16)",
        "bg_grad_2": "rgba(251, 146, 60, 0.14)",
        "surface": "#1e1022",
        "surface_2": "#2b1630",
        "border": "rgba(251, 113, 133, 0.32)",
        "accent": "#fb7185",
        "accent_2": "#fbbf24",
        "text": "#fff1f2",
        "subtext": "#fda4af",
        "header_grad": "linear-gradient(135deg, #e11d48 0%, #ea580c 60%, #d97706 100%)",
        "shadow": "0 10px 30px rgba(225, 29, 72, 0.22)"
    },
    "Arctic Glass": {
        "bg_main": "#0b1320",
        "bg_grad_1": "rgba(56, 189, 248, 0.15)",
        "bg_grad_2": "rgba(99, 102, 241, 0.12)",
        "surface": "#132033",
        "surface_2": "#1b2c46",
        "border": "rgba(56, 189, 248, 0.30)",
        "accent": "#38bdf8",
        "accent_2": "#60a5fa",
        "text": "#f0f9ff",
        "subtext": "#bae6fd",
        "header_grad": "linear-gradient(135deg, #0284c7 0%, #2563eb 60%, #4f46e5 100%)",
        "shadow": "0 10px 30px rgba(2, 132, 199, 0.22)"
    },
    "Gold Sovereign": {
        "bg_main": "#110e06",
        "bg_grad_1": "rgba(245, 158, 11, 0.15)",
        "bg_grad_2": "rgba(234, 179, 8, 0.11)",
        "surface": "#1c170b",
        "surface_2": "#292211",
        "border": "rgba(245, 158, 11, 0.32)",
        "accent": "#fbbf24",
        "accent_2": "#fde047",
        "text": "#fefce8",
        "subtext": "#fde68a",
        "header_grad": "linear-gradient(135deg, #b45309 0%, #d97706 55%, #ca8a04 100%)",
        "shadow": "0 10px 30px rgba(217, 119, 6, 0.22)"
    }
}

cur_theme = THEMES.get(st.session_state.theme_name, THEMES["Neon Chatoš"])
bubble_pad = "10px 14px" if st.session_state.compact_mode else "16px 20px"

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600;700&display=swap');

.stApp {{
    background:
        radial-gradient(circle at 12% 10%, {cur_theme['bg_grad_1']}, transparent 40%),
        radial-gradient(circle at 88% 85%, {cur_theme['bg_grad_2']}, transparent 42%),
        {cur_theme['bg_main']};
    color: {cur_theme['text']};
    font-family: 'Space Grotesk', sans-serif;
}}

#MainMenu {{visibility: hidden;}}
footer {{visibility: hidden;}}
header {{visibility: hidden;}}

@keyframes pulseBorder {{
    0% {{ border-color: {cur_theme['border']}; }}
    50% {{ border-color: {cur_theme['accent']}; }}
    100% {{ border-color: {cur_theme['border']}; }}
}}

.chatos-hero {{
    background: {cur_theme['header_grad']};
    border-radius: 22px;
    padding: 24px 28px;
    margin-bottom: 18px;
    box-shadow: {cur_theme['shadow']};
    color: #ffffff;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
}}

.chatos-hero-title {{
    font-size: 30px;
    font-weight: 700;
    margin: 0;
    line-height: 1.15;
    letter-spacing: -0.4px;
}}

.chatos-hero-sub {{
    font-size: 14px;
    opacity: 0.92;
    margin-top: 6px;
}}

.chatos-badge {{
    background: rgba(0, 0, 0, 0.28);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(255, 255, 255, 0.25);
    border-radius: 999px;
    padding: 8px 16px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
}}

.kpi-card {{
    background: {cur_theme['surface']};
    border: 1px solid {cur_theme['border']};
    border-radius: 16px;
    padding: 14px;
    text-align: center;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.22);
    animation: pulseBorder 6s infinite ease-in-out;
}}

.kpi-val {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 21px;
    font-weight: 700;
    color: {cur_theme['accent']};
}}

.kpi-lbl {{
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.9px;
    color: {cur_theme['subtext']};
    margin-top: 4px;
}}

.stChatMessage {{
    background: {cur_theme['surface']} !important;
    border: 1px solid {cur_theme['border']} !important;
    border-radius: 18px !important;
    padding: {bubble_pad} !important;
    margin-bottom: 12px !important;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.22) !important;
}}

.stChatInput textarea, .stChatInput input {{
    background: {cur_theme['surface_2']} !important;
    color: {cur_theme['text']} !important;
    border: 1px solid {cur_theme['border']} !important;
    border-radius: 15px !important;
}}

.stButton > button {{
    background: {cur_theme['surface_2']} !important;
    color: {cur_theme['text']} !important;
    border: 1px solid {cur_theme['border']} !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    transition: all 0.18s ease !important;
}}

.stButton > button:hover {{
    border-color: {cur_theme['accent']} !important;
    color: {cur_theme['accent']} !important;
    transform: translateY(-1px);
}}

[data-testid="stSidebar"] {{
    background: {cur_theme['surface']} !important;
    border-right: 1px solid {cur_theme['border']} !important;
}}

.stTabs [data-baseweb="tab-list"] {{
    background: {cur_theme['surface']} !important;
    border: 1px solid {cur_theme['border']} !important;
    border-radius: 16px !important;
    padding: 6px !important;
    gap: 6px;
}}

.stTabs [data-baseweb="tab"] {{
    border-radius: 11px !important;
    color: {cur_theme['subtext']} !important;
    font-weight: 600 !important;
}}

.stTabs [aria-selected="true"] {{
    background: {cur_theme['header_grad']} !important;
    color: #ffffff !important;
}}

.idea-box {{
    background: {cur_theme['surface']};
    border-left: 4px solid {cur_theme['accent']};
    border-top: 1px solid {cur_theme['border']};
    border-right: 1px solid {cur_theme['border']};
    border-bottom: 1px solid {cur_theme['border']};
    border-radius: 14px;
    padding: 16px 20px;
    margin-bottom: 14px;
}}

code, pre {{
    font-family: 'JetBrains Mono', monospace !important;
}}
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 3. BOHATÁ DATABÁZA NÁPADOV, ŠABLÓN, KVÍZOV A HÁDANIEK
# ==============================================================================
PROJECT_IDEAS = [
    {
        "title": "Osobný denník nápadov a projektov",
        "category": "Produktivita",
        "difficulty": "Ľahká",
        "desc": "Aplikácia alebo dokument, kam si zapisuješ každý dobrý nápad hneď, ako ti napadne, a na konci týždňa si vyberieš jeden na realizáciu."
    },
    {
        "title": "Generátor vtipných výziev na víkend",
        "category": "Zábava & Kód",
        "difficulty": "Stredná",
        "desc": "Skript v Pythone, ktorý ti vyžrebujú kombináciu témy, formátu a časového limitu – ideálne na rýchle tvorenie."
    },
    {
        "title": "Šablóna na prehľadné poznámky a slohy",
        "category": "Škola & Texty",
        "difficulty": "Ľahká",
        "desc": "Vlastná šablóna v LibreOffice Writer so štýlovými nadpismi, odrážkami a blokom na zhrnutie hlavných myšlienok."
    },
    {
        "title": "Interaktívny kvíz pre kamarátov",
        "category": "Hry & Kód",
        "difficulty": "Stredná",
        "desc": "Vlastná sada otázok s bodovaním, sériou správnych odpovedí a vtipnými hláškami podľa výsledku."
    },
    {
        "title": "Prehľadný plánovač dňa a cieľov",
        "category": "Organizácia",
        "difficulty": "Ľahká",
        "desc": "Rozdelenie dňa na dopoludnie, popoludnie a večer s tromi hlavnými prioritami, ktoré sa naozaj stihnú."
    },
    {
        "title": "Zbierka najlepších príbehov a hlášok",
        "category": "Kreativita",
        "difficulty": "Ľahká",
        "desc": "Archív krátkych scénok, dialógov a nápadov, z ktorých neskôr poskladáš dlhší príbeh alebo komiks."
    }
]

DOCUMENT_TEMPLATES = {
    "Štruktúra slohu / eseje": (
        "NÁZOV PRÁCE: [Doplň názov]\n"
        "========================================\n\n"
        "1. ÚVOD\n"
        "- Zaujímavé otvorenie témy\n"
        "- Prečo je téma aktuálna alebo dôležitá\n"
        "- Hlavná myšlienka textu\n\n"
        "2. HLAVNÁ ČASŤ\n"
        "- Prvý kľúčový bod a príklad z praxe\n"
        "- Druhý kľúčový bod a porovnanie\n"
        "- Tretí kľúčový bod a širšie súvislosti\n\n"
        "3. ZÁVER\n"
        "- Zhrnutie hlavných poznatkov\n"
        "- Záverečná myšlienka na zamyslenie\n"
    ),
    "Plán projektu krok za krokom": (
        "NÁZOV PROJEKTU: [Doplň názov]\n"
        "========================================\n\n"
        "CIEĽ:\n"
        "Čo má byť na konci hotové a ako to spoznám?\n\n"
        "KROK 1 – PRÍPRAVA:\n"
        "Potrebné nástroje, podklady a základný náčrt.\n\n"
        "KROK 2 – TVORBA JADRA:\n"
        "Hlavná funkčná verzia bez zbytočných detailov.\n\n"
        "KROK 3 – VYLEPŠENIA A DIZAJN:\n"
        "Vzhľad, prehľadnosť, testy a doladenie chýb.\n\n"
        "KROK 4 – DOKONČENIE:\n"
        "Finálna kontrola a uloženie výsledku.\n"
    ),
    "Zápisník rýchlych myšlienok": (
        "RÝCHLE MYŠLIENKY A POZNÁMKY\n"
        "========================================\n\n"
        "- Nápady:\n"
        "- Otázky na neskôr:\n"
        "- Veci, ktoré chcem vyskúšať:\n"
    )
}

QUIZ_BANK = [
    {
        "question": "Aký jazyk poháňa logiku aplikácie Chatoš AI?",
        "options": ["Python", "HTML tabuľky", "Excel vzorce"],
        "answer": "Python",
        "explain": "Logika, stavy konverzácie aj generovanie odpovedí bežia v Pythone."
    },
    {
        "question": "Na čo v našom prostredí skvele poslúži LibreOffice Writer?",
        "options": ["Na písanie a formátovanie dokumentov", "Na čistenie prachu z ventilátora", "Na meranie napätia v zásuvke"],
        "answer": "Na písanie a formátovanie dokumentov",
        "explain": "LibreOffice Writer je ideálny na čisté dokumenty, poznámky, slohy aj poznámkové listy."
    },
    {
        "question": "Čo pomáha udržať dlhší text prehľadným?",
        "options": ["Nadpisy, odseky a odrážky", "Jeden nekonečný riadok bez bodiek", "Náhodné medzery každé dve písmená"],
        "answer": "Nadpisy, odseky a odrážky",
        "explain": "Dobrá štruktúra uľahčuje čítanie aj neskoršie upravovanie textu."
    },
    {
        "question": "Prečo sa pri väčších projektoch oplatí postupovať po krokoch?",
        "options": ["Ľahšie sa odhalí chyba a vidíš priebežný pokrok", "Lebo počítač inak neukladá súbory", "Aby bol kód čo najdlhší"],
        "answer": "Ľahšie sa odhalí chyba a vidíš priebežný pokrok",
        "explain": "Postupné kroky znižujú stres a umožňujú hneď otestovať každú novú časť."
    },
    {
        "question": "Čo robí tlačidlo na odoslanie odpovede do Zápisníka?",
        "options": ["Prenesie text do editora na ďalšie úpravy a export", "Reštartuje celý systém", "Vymaže všetky súbory na ploche"],
        "answer": "Prenesie text do editora na ďalšie úpravy a export",
        "explain": "Vďaka tomu vieš odpoveď ďalej upraviť a uložiť na Plochu alebo otvoriť v LibreOffice."
    }
]

RIDDLE_BANK = [
    {
        "riddle": "Nemám nohy, no prebehnem celým mestom za zlomok sekundy, a keď ma zavrieš, ostanem v tme. Čo som?",
        "answer": "Svetlo / lúč v zrkadle alebo obraz na displeji."
    },
    {
        "riddle": "Mám klávesy, ale nie som klavír; mám pamäť, ale nie som človek. Čo som?",
        "answer": "Počítač alebo klávesnica."
    },
    {
        "riddle": "Čím viac ma berieš, tým väčší sa stávam. Čo som?",
        "answer": "Priestoru pre nápady alebo jama."
    }
]
EOF
cat << 'EOF' >> ~/Plocha/chatos-ai.html
  <div class="app-shell">
    <aside class="sidebar">
      <h2 class="brand-title">🤖 CHATOŠ AI</h2>
      <div class="brand-sub">Prehliadačová edícia • Všetko v jednom súbore</div>

      <div class="section-label">🎨 Vizuálna téma</div>
      <select id="themeSelect" onchange="changeTheme(this.value)">
        <option value="neon">Neon Chatoš</option>
        <option value="emerald">Emerald Matrix</option>
        <option value="sunset">Sunset Synth</option>
        <option value="arctic">Arctic Glass</option>
        <option value="gold">Gold Sovereign</option>
      </select>

      <div class="section-label">🧠 Osobnosť Chatoša</div>
      <select id="personaSelect" onchange="changePersona(this.value)">
        <option value="Chatoš Klasik">Chatoš Klasik</option>
        <option value="Chatoš Kóder">Chatoš Kóder</option>
        <option value="Chatoš Spisovateľ">Chatoš Spisovateľ</option>
        <option value="Chatoš Nápadník">Chatoš Nápadník</option>
        <option value="Chatoš Parťák">Chatoš Parťák</option>
      </select>

      <div class="section-label">⚡ Rýchlosť písania</div>
      <select id="speedSelect" onchange="changeSpeed(this.value)">
        <option value="18">Rýchly (18 ms)</option>
        <option value="32" selected>Plynulý (32 ms)</option>
        <option value="5">Bleskový (5 ms)</option>
        <option value="0">Okamžitý (0 ms)</option>
      </select>

      <div class="section-label">💾 Konverzácia</div>
      <div class="btn-row">
        <button class="btn" onclick="exportChat()">⬇️ Stiahnuť .txt</button>
        <button class="btn" onclick="resetChat()">🧹 Nový chat</button>
      </div>
    </aside>

    <main class="main-panel">
      <header class="hero">
        <div>
          <h1>Chatoš AI</h1>
          <p id="heroSubtitle">Osobnosť: <b>Chatoš Klasik</b> • Téma: <b>Neon Chatoš</b></p>
        </div>
        <div class="status-pill" id="clockBadge">● ONLINE • --:--:--</div>
      </header>

      <section class="stats-grid">
        <div class="stat-card">
          <div class="stat-value" id="statMessages">1</div>
          <div class="stat-name">Správ v chate</div>
        </div>
        <div class="stat-card">
          <div class="stat-value" id="statWords">0</div>
          <div class="stat-name">Slov spolu</div>
        </div>
        <div class="stat-card">
          <div class="stat-value" id="statQuiz">0</div>
          <div class="stat-name">Body v kvíze</div>
        </div>
        <div class="stat-card">
          <div class="stat-value" id="statLucky">--</div>
          <div class="stat-name">Šťastné číslo</div>
        </div>
      </section>

      <nav class="tabs-bar">
        <button class="tab-btn active" onclick="switchTab('chatTab', this)">💬 Chat s Chatošom</button>
        <button class="tab-btn" onclick="switchTab('notesTab', this)">✍️ Zápisník</button>
        <button class="tab-btn" onclick="switchTab('ideasTab', this)">💡 Nápady</button>
        <button class="tab-btn" onclick="switchTab('quizTab', this)">🎮 Kvíz & Hádanky</button>
      </nav>

      <section id="chatTab" class="tab-content active">
        <div class="btn-row" style="margin-bottom: 12px; margin-top: 0;">
          <button class="btn" onclick="sendQuick('Vymysli 3 originálne nápady na projekt.')">💡 Vymysli projekt</button>
          <button class="btn" onclick="sendQuick('Napíš prehľadnú osnovu pre text alebo sloh.')">📝 Osnova textu</button>
          <button class="btn" onclick="sendQuick('Ukáž pekný príklad kódu v Pythone.')">💻 Python príklad</button>
          <button class="btn" onclick="sendQuick('Daj mi rýchly tip na produktivitu.')">⚡ Tip dňa</button>
        </div>

        <div class="chat-feed" id="chatFeed"></div>

        <form class="chat-input-row" onsubmit="handleSubmit(event)">
          <input id="chatInput" type="text" placeholder="Napíš správu pre Chatoša AI..." autocomplete="off" />
          <button class="btn btn-primary" type="submit">Odoslať</button>
        </form>
      </section>

      <section id="notesTab" class="tab-content">
        <h3>✍️ Zápisník Chatoša AI</h3>
        <p style="color: var(--muted); margin-top: 0;">Sem si môžeš posielať odpovede z chatu, dopisovať vlastné poznámky a stiahnuť si ich ako textový súbor.</p>
        <input id="docTitleInput" type="text" value="Chatos_Poznamky" style="margin-bottom: 10px;" />
        <textarea id="notesArea" rows="11" placeholder="Sem napíš alebo pošli text z chatu..."></textarea>
        <div class="btn-row">
          <button class="btn btn-primary" onclick="downloadNotes()">💾 Stiahnuť poznámky (.txt)</button>
          <button class="btn" onclick="appendLastBotMessage()">➕ Pridať poslednú odpoveď</button>
          <button class="btn" onclick="clearNotes()">🗑️ Vymazať zápisník</button>
        </div>
      </section>

      <section id="ideasTab" class="tab-content">
        <h3>💡 Nápady na projekty</h3>
        <div class="btn-row" style="margin-bottom: 14px;">
          <button class="btn btn-primary" onclick="rollLuckyNumber()">🎲 Vylosovať nové šťastné číslo</button>
        </div>
        <div id="ideasContainer"></div>
      </section>

      <section id="quizTab" class="tab-content">
        <h3>🎮 Kvíz s Chatošom AI</h3>
        <p id="quizQuestion" style="font-weight: 600; font-size: 16px;"></p>
        <div id="quizOptions" class="btn-row"></div>
        <p id="quizFeedback" style="margin-top: 12px; color: var(--accent);"></p>
        <button class="btn" style="margin-top: 8px;" onclick="nextQuizQuestion()">➡️ Ďalšia otázka</button>

        <hr style="border-color: var(--border); margin: 22px 0;" />

        <h3>🧩 Hádanka</h3>
        <p id="riddleText"></p>
        <div class="btn-row">
          <button class="btn" onclick="revealRiddle()">👀 Odhaliť odpoveď</button>
          <button class="btn" onclick="nextRiddle()">🔀 Nová hádanka</button>
        </div>
        <p id="riddleAnswer" style="margin-top: 10px; color: var(--accent-2); font-weight: 600;"></p>
      </section>
    </main>
  </div>

  <div class="toast" id="toastBox"></div>
EOF
cat << 'EOF' >> ~/Plocha/chatos-ai.html
  <script>
    const THEME_LABELS = {
      neon: "Neon Chatoš",
      emerald: "Emerald Matrix",
      sunset: "Sunset Synth",
      arctic: "Arctic Glass",
      gold: "Gold Sovereign"
    };

    const IDEAS = [
      {
        title: "Vlastný archív nápadov a projektov",
        desc: "Zapisuj si každý nápad hneď, ako príde, a na konci týždňa vyber jeden, ktorý dotiahneš do konca."
      },
      {
        title: "Mini generátor výziev a tém",
        desc: "Vytvor si jednoduchý zoznam tém a náhodných obmedzení, aby si mal vždy čerstvú inšpiráciu."
      },
      {
        title: "Šablóna na prehľadné poznámky",
        desc: "Priprav si jednotnú štruktúru s nadpismi, odrážkami a krátkym zhrnutím na konci."
      },
      {
        title: "Kvíz pre kamarátov na mieru",
        desc: "Poskladaj otázky z obľúbených tém, pridaj bodovanie a vtipné komentáre ku každej odpovedi."
      }
    ];

    const QUIZ = [
      {
        q: "Ktorý jazyk sa najčastejšie používa na interaktivitu priamo v prehliadači?",
        opts: ["JavaScript", "SQL", "Bash"],
        ans: "JavaScript",
        note: "JavaScript sa stará o tlačidlá, prepínanie tém, animácie aj plynulé dopisovanie odpovedí."
      },
      {
        q: "Na čo slúži Zápisník v Chatošovi AI?",
        opts: ["Na úpravu a uloženie textov do súboru", "Na čistenie klávesnice", "Na vypnutie monitora"],
        ans: "Na úpravu a uloženie textov do súboru",
        note: "Môžeš si tam poslať odpovede z chatu, dopísať vlastný text a stiahnuť ho ako .txt."
      },
      {
        q: "Prečo sa oplatí rozdeliť text na nadpisy a odrážky?",
        opts: ["Je oveľa prehľadnejší a ľahšie sa číta", "Aby zaberal viac miesta na disku", "Kvôli zmene farby písma"],
        ans: "Je oveľa prehľadnejší a ľahšie sa číta",
        note: "Prehľadné členenie pomáha pri rýchlom zorientovaní sa v dlhších myšlienkach."
      }
    ];

    const RIDDLES = [
      {
        q: "Mám klávesy, no nie som klavír; mám obraz, no nie som televízor. Čo som?",
        a: "Počítač alebo notebook."
      },
      {
        q: "Čím viac ma je, tým menej vidíš. Čo som?",
        a: "Tma alebo hmla."
      },
      {
        q: "Beží stále dokola, no nikdy sa nepohne z miesta. Čo som?",
        a: "Hodiny."
      }
    ];

    let state = {
      theme: "neon",
      persona: "Chatoš Klasik",
      typingMs: 32,
      quizScore: 0,
      quizIdx: 0,
      riddleIdx: 0,
      lucky: Math.floor(Math.random() * 900) + 100,
      messages: [
        {
          role: "bot",
          text: "Ahoj! Som Chatoš AI vo verzii pre prehliadač. Vyber si tému alebo osobnosť vľavo a poďme niečo vymyslieť, napísať alebo otestovať!",
          time: nowTime(),
          persona: "Chatoš Klasik"
        }
      ]
    };

    function nowTime() {
      const d = new Date();
      return d.toTimeString().slice(0, 8);
    }

    function showToast(msg) {
      const box = document.getElementById("toastBox");
      box.textContent = msg;
      box.classList.add("show");
      setTimeout(() => box.classList.remove("show"), 2200);
    }

    function updateClock() {
      const el = document.getElementById("clockBadge");
      if (el) el.textContent = `● ONLINE • ${nowTime()}`;
    }

    function updateHeroAndStats() {
      const heroSub = document.getElementById("heroSubtitle");
      heroSub.innerHTML = `Osobnosť: <b>${state.persona}</b> • Téma: <b>${THEME_LABELS[state.theme]}</b>`;

      const totalWords = state.messages.reduce((acc, m) => acc + m.text.trim().split(/\s+/).filter(Boolean).length, 0);
      document.getElementById("statMessages").textContent = state.messages.length;
      document.getElementById("statWords").textContent = totalWords;
      document.getElementById("statQuiz").textContent = state.quizScore;
      document.getElementById("statLucky").textContent = state.lucky;
    }

    function changeTheme(val) {
      state.theme = val;
      document.body.setAttribute("data-theme", val);
      updateHeroAndStats();
      showToast(`Téma zmenená na ${THEME_LABELS[val]}`);
    }

    function changePersona(val) {
      state.persona = val;
      updateHeroAndStats();
      showToast(`Osobnosť: ${val}`);
    }

    function changeSpeed(val) {
      state.typingMs = Number(val);
    }

    function switchTab(tabId, btnEl) {
      document.querySelectorAll(".tab-content").forEach(el => el.classList.remove("active"));
      document.querySelectorAll(".tab-btn").forEach(el => el.classList.remove("active"));
      document.getElementById(tabId).classList.add("active");
      if (btnEl) btnEl.classList.add("active");
    }

    function generateReply(prompt, persona) {
      const clean = prompt.trim();
      const low = clean.toLowerCase();

      if (persona === "Chatoš Kóder") {
        return `[Chatoš Kóder] Zadanie: "${clean}"\n\nTu je čistý základ v JavaScripte:\n\nfunction pozdrav(meno) {\n  return "Ahoj " + meno + ", Chatoš AI je pripravený!";\n}\n\nconsole.log(pozdrav("svet"));\n\nChceš upraviť logiku na niečo konkrétne?`;
      }
      if (persona === "Chatoš Spisovateľ") {
        return `[Chatoš Spisovateľ] Štruktúra pre tému "${clean}":\n\n1. Úvod: Zaujať čitateľa a predstaviť hlavnú myšlienku.\n2. Hlavná časť: 2–3 silné body s konkrétnymi príkladmi.\n3. Záver: Stručné zhrnutie a výrazná bodka na záver.`;
      }
      if (persona === "Chatoš Nápadník") {
        return `[Chatoš Nápadník] Nápady pre "${clean}":\n\n• Sprav rýchlu verziu do 15 minút a hneď si ju vyskúšaj.\n• Pridaj prehľadné rozdelenie a pekný vizuál.\n• Doplň interaktívny prvok, ktorý bude ľudí baviť.`;
      }
      if (persona === "Chatoš Parťák") {
        return `[Chatoš Parťák] Počúvaj, ohľadom "${clean}" to vieme rozbehnúť parádne. Chceš to vziať po krokoch alebo rovno spraviť hrubý náčrt?`;
      }

      if (low.includes("ahoj") || low.includes("čau") || low.includes("nazdar")) {
        return `[Chatoš Klasik] Ahoj! Som pripravený. Môžeme vymyslieť nápad, napísať osnovu, ukázať kód alebo si zahrať kvíz. Čo ťa dnes zaujíma?`;
      }
      return `[Chatoš Klasik] Spracoval som tvoju správu: "${clean}".\n\nMôžeš si túto odpoveď poslať do Zápisníka, zmeniť vľavo osobnosť Chatoša alebo zadať ďalšiu otázku.`;
    }
EOF
cat << 'EOF' >> ~/Plocha/chatos-ai.html
    function appendMessageBubble(msg, index) {
      const feed = document.getElementById("chatFeed");
      const div = document.createElement("div");
      div.className = `msg ${msg.role}`;

      const meta = document.createElement("div");
      meta.className = "msg-meta";
      const who = msg.role === "bot" ? `🤖 ${msg.persona || state.persona}` : "🧑 Ty";
      meta.textContent = `${who} • ${msg.time}`;
      div.appendChild(meta);

      const body = document.createElement("div");
      body.textContent = msg.text;
      div.appendChild(body);

      if (msg.role === "bot" && index > 0) {
        const sendBtn = document.createElement("button");
        sendBtn.className = "btn";
        sendBtn.style.marginTop = "10px";
        sendBtn.textContent = "✍️ Pošli do Zápisníka";
        sendBtn.onclick = () => {
          const area = document.getElementById("notesArea");
          area.value = area.value ? `${area.value}\n\n${msg.text}` : msg.text;
          showToast("Pridané do Zápisníka!");
        };
        div.appendChild(sendBtn);
      }

      feed.appendChild(div);
      feed.scrollTop = feed.scrollHeight;
      return body;
    }

    function renderAllMessages() {
      const feed = document.getElementById("chatFeed");
      feed.innerHTML = "";
      state.messages.forEach((m, i) => appendMessageBubble(m, i));
      updateHeroAndStats();
    }

    function typeReplyEffect(fullText, targetEl, onDone) {
      if (state.typingMs <= 0) {
        targetEl.textContent = fullText;
        if (onDone) onDone();
        return;
      }
      const words = fullText.split(" ");
      let i = 0;
      targetEl.textContent = "";
      const timer = setInterval(() => {
        if (i < words.length) {
          targetEl.textContent += (i === 0 ? "" : " ") + words[i];
          i++;
          const feed = document.getElementById("chatFeed");
          feed.scrollTop = feed.scrollHeight;
        } else {
          clearInterval(timer);
          if (onDone) onDone();
        }
      }, state.typingMs);
    }

    function sendMessage(text) {
      const trimmed = text.trim();
      if (!trimmed) return;

      const userMsg = {
        role: "user",
        text: trimmed,
        time: nowTime(),
        persona: state.persona
      };
      state.messages.push(userMsg);
      appendMessageBubble(userMsg, state.messages.length - 1);

      const replyText = generateReply(trimmed, state.persona);
      const botMsg = {
        role: "bot",
        text: replyText,
        time: nowTime(),
        persona: state.persona
      };

      const bodyEl = appendMessageBubble({ ...botMsg, text: "" }, state.messages.length);
      typeReplyEffect(replyText, bodyEl, () => {
        state.messages.push(botMsg);
        renderAllMessages();
      });
    }

    function handleSubmit(e) {
      e.preventDefault();
      const inp = document.getElementById("chatInput");
      sendMessage(inp.value);
      inp.value = "";
    }

    function sendQuick(text) {
      sendMessage(text);
    }

    function resetChat() {
      state.messages = [
        {
          role: "bot",
          text: "Chat bol vyčistený. Chatoš AI je znova pripravený na nové otázky a nápady!",
          time: nowTime(),
          persona: state.persona
        }
      ];
      renderAllMessages();
      showToast("Nový chat pripravený");
    }

    function exportChat() {
      const content = state.messages
        .map(m => `[${m.time}] ${m.role.toUpperCase()} (${m.persona}):\n${m.text}`)
        .join("\n\n");
      const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "chatos_ai_konverzacia.txt";
      a.click();
      URL.revokeObjectURL(url);
      showToast("Konverzácia stiahnutá (.txt)");
    }

    function appendLastBotMessage() {
      const bots = state.messages.filter(m => m.role === "bot");
      if (!bots.length) return;
      const last = bots[bots.length - 1].text;
      const area = document.getElementById("notesArea");
      area.value = area.value ? `${area.value}\n\n${last}` : last;
      showToast("Posledná odpoveď pridaná do Zápisníka");
    }

    function clearNotes() {
      document.getElementById("notesArea").value = "";
      showToast("Zápisník vyčistený");
    }

    function downloadNotes() {
      const titleRaw = document.getElementById("docTitleInput").value.trim() || "Chatos_Poznamky";
      const safeTitle = titleRaw.replace(/[^a-zA-Z0-9_-]/g, "_") || "Chatos_Poznamky";
      const text = document.getElementById("notesArea").value;
      const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${safeTitle}.txt`;
      a.click();
      URL.revokeObjectURL(url);
      showToast(`Uložené ako ${safeTitle}.txt`);
    }

    function renderIdeas() {
      const container = document.getElementById("ideasContainer");
      container.innerHTML = "";
      IDEAS.forEach(item => {
        const card = document.createElement("div");
        card.className = "idea-card";
        card.innerHTML = `<h4>${item.title}</h4><div>${item.desc}</div>`;

        const btn = document.createElement("button");
        btn.className = "btn";
        btn.style.marginTop = "10px";
        btn.textContent = "📥 Vložiť do Zápisníka";
        btn.onclick = () => {
          const area = document.getElementById("notesArea");
          const block = `${item.title}\n${item.desc}`;
          area.value = area.value ? `${area.value}\n\n${block}` : block;
          showToast("Nápad vložený do Zápisníka");
        };
        card.appendChild(btn);
        container.appendChild(card);
      });
    }

    function rollLuckyNumber() {
      state.lucky = Math.floor(Math.random() * 900) + 100;
      updateHeroAndStats();
      showToast(`Nové šťastné číslo: ${state.lucky}`);
    }

    function renderQuiz() {
      const item = QUIZ[state.quizIdx % QUIZ.length];
      document.getElementById("quizQuestion").textContent = item.q;
      document.getElementById("quizFeedback").textContent = "";
      const optsBox = document.getElementById("quizOptions");
      optsBox.innerHTML = "";

      item.opts.forEach(opt => {
        const btn = document.createElement("button");
        btn.className = "btn";
        btn.textContent = opt;
        btn.onclick = () => {
          const fb = document.getElementById("quizFeedback");
          if (opt === item.ans) {
            state.quizScore += 1;
            updateHeroAndStats();
            fb.textContent = `Správne! ${item.note}`;
          } else {
            fb.textContent = `Správna odpoveď je "${item.ans}". ${item.note}`;
          }
        };
        optsBox.appendChild(btn);
      });
    }

    function nextQuizQuestion() {
      state.quizIdx += 1;
      renderQuiz();
    }

    function renderRiddle() {
      const r = RIDDLES[state.riddleIdx % RIDDLES.length];
      document.getElementById("riddleText").textContent = r.q;
      document.getElementById("riddleAnswer").textContent = "";
    }

    function revealRiddle() {
      const r = RIDDLES[state.riddleIdx % RIDDLES.length];
      document.getElementById("riddleAnswer").textContent = `Odpoveď: ${r.a}`;
    }

    function nextRiddle() {
      state.riddleIdx += 1;
      renderRiddle();
    }

    setInterval(updateClock, 1000);
    updateClock();
    renderAllMessages();
    renderIdeas();
    renderQuiz();
    renderRiddle();
  </script>
</body>
</html>
EOF
