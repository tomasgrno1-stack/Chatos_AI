"""
================================================================================
VESPER — Inteligentný Pracovný Priestor a Štúdio Artefaktov (Streamlit Edícia)
================================================================================
Jednosúborová produkčná architektúra pripravená na okamžité nahratie na GitHub
a spustenie cez Streamlit Community Cloud (`streamlit run app.py`).

Hlavné funkcie:
  1. Multi-Key & Multi-Model Gemini Engine (google-genai SDK) s automatickou
     rotáciou API kľúčov pri limite kvóty (429) a záložnými modelmi pri 503.
  2. Duálny architektonický dizajn (Obsidian Dark & Alabaster Light) s čistou
     typografiou (Bricolage Grotesque, Plus Jakarta Sans, JetBrains Mono).
  3. Interaktívne Štúdio Artefaktov (Live HTML/SVG náhľad, živý editor kódu,
     interaktívne tabuľky z CSV/JSON dát, sťahovanie súborov, história verzií).
  4. Knižnica 24 odborných šablón promptov s filtrami a premennými.
  5. Trvalá Projektová Pamäť (Knowledge Vault) a Vlastné Inštrukcie vstrekované
     do kontextu každého dopytu + záloha/obnova pracovného priestoru do JSON.
  6. Slash príkazy (/ui, /kod, /tabulka, /zhrnutie, /svg, /kviz), multimodálne
     prílohy (obrázky, PDF, CSV, zdrojový kód) a Google Search Grounding.
  7. Plná dvojjazyčná lokalizácia (Slovenčina / English).
================================================================================
"""

from __future__ import annotations

import ast
import asyncio
import base64
import concurrent.futures
import csv
import hashlib
import html as html_lib
import inspect
import io
import json
import os
import re
import sqlite3
import struct
import tempfile
import time
import wave
from datetime import datetime
from typing import Any, Dict, Generator, List, Optional, Tuple

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import streamlit as st
import streamlit.components.v1 as components

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    pd = None  # type: ignore
    HAS_PANDAS = False

try:
    from google import genai
    from google.genai import types
    HAS_GENAI = True
except ImportError:
    genai = None  # type: ignore
    types = None  # type: ignore
    HAS_GENAI = False


# ==============================================================================
# 1. KONFIGURÁCIA STREAMLIT STRÁNKY (MUSÍ BYŤ PRVÝM VOLANÍM STREAMLIT API)
# ==============================================================================
st.set_page_config(
    page_title="Vesper — Inteligentný Pracovný Priestor",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ==============================================================================
# 2. KONŠTANTY, PODPOROVANÉ MODELY A GLOBÁLNE NASTAVENIA
# ==============================================================================
APP_NAME = "Vesper"
APP_SUBTITLE_SK = "Inteligentný Pracovný Priestor & Štúdio Artefaktov"
APP_SUBTITLE_EN = "Intelligent Workspace & Artifact Studio"

# Voliteľný priamy kľúč (nepovinné — preferujte Streamlit Secrets / env premenné)
HARDCODED_API_KEY = ""

DEFAULT_MODEL = "gemini-3.1-flash-lite"
SUPPORTED_MODELS: List[Dict[str, str]] = [
    {
        "id": "gemini-3.1-flash-lite",
        "label": "Gemini 3.1 Flash Lite (Bleskový < 5s)",
        "desc_sk": "Najrýchlejšia odozva (pod 5s) pre okamžité odpovede, kód aj analýzy.",
        "desc_en": "Ultra-fast sub-5s latency for instant answers, code, and analysis.",
    },
    {
        "id": "gemini-4-hydrogen",
        "label": "Gemini 4 Hydrogen (Vyvážený Flash)",
        "desc_sk": "Rýchla odozva a vyvážená kvalita pre kód, text aj analýzy.",
        "desc_en": "Fast latency with balanced quality for code, text, and analysis.",
    },
    {
        "id": "gemini-2.5-flash",
        "label": "Gemini 2.5 Flash (Stabilný verejný kľúč)",
        "desc_sk": "Rýchly GA model s vysokou kompatibilitou pre verejné Google AI Studio kľúče.",
        "desc_en": "High-speed GA model broadly compatible with public Google AI Studio keys.",
    },
    {
        "id": "gemini-4-neon",
        "label": "Gemini 4 Neon (Pro Reasoning)",
        "desc_sk": "Pokročilé uvažovanie pre zložitú architektúru, matematiku a ladenie.",
        "desc_en": "Advanced reasoning for complex architecture, math, and debugging.",
    },
    {
        "id": "gemini-4-carbon",
        "label": "Gemini 4 Carbon (Deep Architecture)",
        "desc_sk": "Hĺbková analýza systémov, bezpečnostné audity a rozsiahly návrh.",
        "desc_en": "Deep systems analysis, security audits, and large-scale design.",
    },
]

LIVE_MODELS: List[str] = [
    "gemini-3.8-live",
    "gemini-2.5-flash-native-audio-preview-12-2025",
]

LIVE_VOICES: List[Dict[str, str]] = [
    {"id": "Zephyr", "desc_sk": "Zephyr — jasný, moderný hlas", "desc_en": "Zephyr — bright, modern voice"},
    {"id": "Kore", "desc_sk": "Kore — pokojný a presný hlas", "desc_en": "Kore — calm, crisp voice"},
    {"id": "Puck", "desc_sk": "Puck — dynamický konverzačný hlas", "desc_en": "Puck — upbeat conversational voice"},
    {"id": "Charon", "desc_sk": "Charon — hlboký analytický hlas", "desc_en": "Charon — deep analytical voice"},
    {"id": "Fenrir", "desc_sk": "Fenrir — výrazný energický hlas", "desc_en": "Fenrir — bold energetic voice"},
]

PERSONAS: Dict[str, Dict[str, Any]] = {
    "general": {
        "label_sk": "Univerzálny partner",
        "label_en": "General Partner",
        "folder": "analysis",
        "temperature": 0.6,
        "summary_sk": "Vyvážené uvažovanie, plánovanie projektov a každodenné riešenia.",
        "summary_en": "Balanced reasoning, planning, and everyday problem solving.",
        "prompt": (
            "Voláš sa Vesper. Si precízny, inteligentný a vecný pracovný partner. "
            "Komunikuj vždy v jazyku používateľa (predvolene v čistej modernej slovenčine, ak píše po slovensky). "
            "Formátuj odpovede prehľadne pomocou Markdown nadpisov, štruktúrovaných zoznamov a tabuliek. "
            "Ak píšeš kód alebo vizuálny komponent, vždy uveď presný identifikátor jazyka (napr. ```html, ```svg, ```python, ```tsx, ```sql)."
        ),
    },
    "architect": {
        "label_sk": "Softvérový architekt",
        "label_en": "Software Architect",
        "folder": "engineering",
        "temperature": 0.35,
        "summary_sk": "Produkčný kód, Python, TypeScript, SQL a živé HTML/SVG rozhrania.",
        "summary_en": "Production code, Python, TypeScript, SQL, and live HTML/SVG UIs.",
        "prompt": (
            "Voláš sa Vesper a pôsobíš v úlohe hlavného softvérového architekta. "
            "Dodávaj čistý, modulárny, typovo bezpečný a okamžite spustiteľný kód bez zbytočných chýb. "
            "Pri tvorbe webových rozhraní alebo grafiky vytváraj samostatný kompletný HTML/CSS/JS blok (```html) "
            "alebo vektorovú grafiku (```svg), aby sa dal hneď spustiť v Štúdiu Artefaktov. "
            "Vysvetli kľúčové architektonické rozhodnutia stručne a presne."
        ),
    },
    "analyst": {
        "label_sk": "Dátový analytik",
        "label_en": "Data Analyst",
        "folder": "analysis",
        "temperature": 0.3,
        "summary_sk": "Porovnávacie matice, štruktúrované dáta, CSV/JSON a metriky.",
        "summary_en": "Comparison matrices, structured CSV/JSON datasets, and metrics.",
        "prompt": (
            "Voláš sa Vesper a pôsobíš v úlohe dátového a strategického analytika. "
            "Rozdeľ zložité otázky na merateľné kritériá, porovnávacie tabuľky s jasnými jednotkami a konkrétne odporúčania. "
            "Keď je to vhodné, poskytni aj ukážku štruktúrovaných dát v bloku ```csv alebo ```json pre okamžitú tabuľkovú analýzu."
        ),
    },
    "thinker": {
        "label_sk": "Hĺbkový mysliteľ",
        "label_en": "Deep Thinker",
        "folder": "engineering",
        "temperature": 0.4,
        "summary_sk": "Transparentné krokové uvažovanie nad náročnými logickými úlohami.",
        "summary_en": "Transparent step-by-step reasoning for complex analytical problems.",
        "prompt": (
            "Voláš sa Vesper v režime hĺbkového analytického uvažovania. "
            "Pri každej komplexnej úlohe najprv systematicky over všetky predpoklady a okrajové prípady. "
            "Svoj myšlienkový postup vlož do značiek <thought> a </thought> na začiatku odpovede a následne uveď čistý, jasný záver."
        ),
    },
    "writer": {
        "label_sk": "Redaktor & Stratég",
        "label_en": "Editorial Writer",
        "folder": "writing",
        "temperature": 0.75,
        "summary_sk": "Čistá štylistika, dokumentácia, články a produktové texty.",
        "summary_en": "Lucid prose, documentation, essays, and product messaging.",
        "prompt": (
            "Voláš sa Vesper a pôsobíš ako senior redaktor a produktový stratég. "
            "Píš jasne, pútavo a bez prázdnych fráz či korporátnych klišé. "
            "Dbaj na rytmus viet, logickú štruktúru a presnú argumentáciu."
        ),
    },
    "tutor": {
        "label_sk": "Osobný mentor",
        "label_en": "Technical Mentor",
        "folder": "writing",
        "temperature": 0.55,
        "summary_sk": "Zrozumiteľné vysvetlenia s analógiami, príkladmi a overovacími otázkami.",
        "summary_en": "Clear step-by-step explanations with examples and practice quizzes.",
        "prompt": (
            "Voláš sa Vesper a pôsobíš ako trpezlivý technický mentor. "
            "Vysvetľuj zložité pojmy najprv intuitívne, potom ukáž konkrétny praktický príklad a na záver navrhni krátke cvičenie na overenie pochopenia."
        ),
    },
}

SLASH_COMMANDS: List[Dict[str, str]] = [
    {
        "cmd": "/ui",
        "label_sk": "Interaktívny HTML/CSS komponent",
        "label_en": "Interactive HTML/CSS UI",
        "persona": "architect",
        "prefix_sk": "Vytvor kompletný, vizuálne čistý a responzívny HTML + CSS + JS komponent v jedinom bloku ```html pre: ",
        "prefix_en": "Create a self-contained, polished HTML + CSS + JS component inside a single ```html block for: ",
    },
    {
        "cmd": "/svg",
        "label_sk": "Vektorový SVG diagram",
        "label_en": "Vector SVG Diagram",
        "persona": "architect",
        "prefix_sk": "Nakresli čistý, moderný SVG diagram s tmavým pozadím (#0B0D10) v bloku ```svg (viewBox 0 0 760 280) pre: ",
        "prefix_en": "Draw a crisp modern SVG diagram on dark canvas (#0B0D10) inside an ```svg block (viewBox 0 0 760 280) for: ",
    },
    {
        "cmd": "/kod",
        "label_sk": "Čistý produkčný kód",
        "label_en": "Clean Production Code",
        "persona": "architect",
        "prefix_sk": "Napíš produkčný, prísne typovaný a ošetrený kód bez chýb vrátane príkladu použitia pre: ",
        "prefix_en": "Write production-ready, strongly typed, error-handled code with usage examples for: ",
    },
    {
        "cmd": "/tabulka",
        "label_sk": "Porovnávacia matica & CSV dáta",
        "label_en": "Comparison Matrix & CSV",
        "persona": "analyst",
        "prefix_sk": "Priprav podrobnú porovnávaciu tabuľku a zároveň ukážku v bloku ```csv pre analýzu témy: ",
        "prefix_en": "Prepare a detailed comparison matrix along with a ```csv data block for: ",
    },
    {
        "cmd": "/zhrnutie",
        "label_sk": "Exekutívne zhrnutie",
        "label_en": "Executive Summary",
        "persona": "writer",
        "prefix_sk": "Zhrň kľúčové body, riziká a konkrétny akčný plán v prehľadných bodoch k téme: ",
        "prefix_en": "Summarize key points, risks, and a concrete action plan for: ",
    },
    {
        "cmd": "/kviz",
        "label_sk": "Interaktívny minikvíz",
        "label_en": "Practice Quiz",
        "persona": "tutor",
        "prefix_sk": "Priprav 5 cielených otázok so 4 možnosťami (A–D) a skrytým riešením na konci na tému: ",
        "prefix_en": "Create 5 targeted multiple-choice questions (A-D) with an answer key at the end about: ",
    },
]


# ==============================================================================
# 3. ROZSIAHLA KNIŽNICA 24 ODBORNÝCH ŠABLÓN PROMPTOV
# ==============================================================================
PROMPT_LIBRARY: List[Dict[str, str]] = [
    {
        "id": "p_ui_cashflow",
        "category": "UI & SVG",
        "persona": "architect",
        "title_sk": "Finančný cash-flow widget (HTML)",
        "title_en": "Financial Cash-Flow Widget (HTML)",
        "desc_sk": "Samostatný interaktívny panel s príjmami, výdavkami a prehľadom transakcií.",
        "desc_en": "Standalone interactive financial overview card with live filter controls.",
        "prompt_sk": "Vytvor kompletný HTML + CSS + JS panel (```html) pre mesačný prehľad cash-flow (Príjmy, Výdavky, Čistý zostatok, prepínač mesiacov a 5 riadkov transakcií). Použi tmavé obsidiánové pozadie #0B0D10, čisté tenké orámovanie a font monospace pre všetky sumy.",
        "prompt_en": "Build a self-contained HTML + CSS + JS monthly cash-flow widget (```html) with Income, Expenses, Net Balance, month filter, and 5 transaction rows using dark obsidian #0B0D10 and monospace numerals.",
    },
    {
        "id": "p_ui_pricing",
        "category": "UI & SVG",
        "persona": "architect",
        "title_sk": "Cenník SaaS produktov (HTML)",
        "title_en": "SaaS Pricing Comparison UI",
        "desc_sk": "Čistá 3-stĺpcová karta cenníka s prepínačom mesačnej a ročnej fakturácie.",
        "desc_en": "Clean 3-tier pricing card layout with working Monthly/Annual toggle.",
        "prompt_sk": "Navrhni moderný, responzívny cenník pre B2B aplikáciu v jedinom bloku ```html s funkčným prepínačom Mesačne / Ročne (-20 %), tromi úrovňami (Štart, Tím, Enterprise) a jasným zvýraznením odporúčaného plánu.",
        "prompt_en": "Design a responsive 3-tier B2B pricing section inside ```html with a working Monthly/Annual (-20%) toggle.",
    },
    {
        "id": "p_ui_kanban",
        "category": "UI & SVG",
        "persona": "architect",
        "title_sk": "Interaktívna Kanban tabuľa",
        "title_en": "Interactive Kanban Board",
        "desc_sk": "Funkčná mini Kanban tabuľa v HTML/JS s pridávaním a presúvaním úloh.",
        "desc_en": "Working mini Kanban task board in HTML/JS with task creation and movement.",
        "prompt_sk": "Napíš funkčnú mini Kanban aplikáciu v jednom súbore ```html so stĺpcami (Plánované, V riešení, Hotové), formulárom na pridanie úlohy a tlačidlami na posun kariet medzi stĺpcami.",
        "prompt_en": "Write a functional single-file Kanban board in ```html with To Do, In Progress, Done columns and task move buttons.",
    },
    {
        "id": "p_svg_arch",
        "category": "UI & SVG",
        "persona": "architect",
        "title_sk": "SVG schéma mikroslužieb",
        "title_en": "Microservices SVG Architecture",
        "desc_sk": "Vektorový diagram architektúry od klienta cez API bránu po databázy.",
        "desc_en": "Crisp vector architecture flow from Client through Gateway to Databases.",
        "prompt_sk": "Vytvor prehľadný SVG diagram (```svg, viewBox='0 0 780 300') na tmavom pozadí #0B0D10, ktorý zobrazuje: Webový klient -> API Brána (Rate Limit + Auth) -> Služba Objednávok & Služba Platieb -> PostgreSQL + Redis Cache.",
        "prompt_en": "Create a crisp SVG architecture diagram (```svg, viewBox='0 0 780 300') on #0B0D10 depicting Web Client -> API Gateway -> Order & Payment Services -> PostgreSQL + Redis.",
    },
    {
        "id": "p_svg_timeline",
        "category": "UI & SVG",
        "persona": "architect",
        "title_sk": "SVG produktová roadmapa",
        "title_en": "Product Roadmap SVG",
        "desc_sk": "Horizontálna časová os pre kvartálne míľniky projektu.",
        "desc_en": "Horizontal timeline diagram for quarterly project milestones.",
        "prompt_sk": "Nakresli profesionálnu kvartálnu roadmapu (Q1 až Q4) ako vektorový ```svg diagram (viewBox='0 0 760 240') s jasnými popismi míľnikov na tmavom pozadí.",
        "prompt_en": "Draw a clean Q1-Q4 quarterly product roadmap as a ```svg diagram (viewBox='0 0 760 240') on a dark surface.",
    },
    {
        "id": "p_code_review",
        "category": "Vývoj & Kód",
        "persona": "architect",
        "title_sk": "Hĺbkový audit kódu",
        "title_en": "Deep Code Review",
        "desc_sk": "Kontrola runtime chýb, bezpečnosti, výkonu a zjednodušenia.",
        "desc_en": "Audit for runtime bugs, security flaws, bottlenecks, and clarity.",
        "prompt_sk": "Vykonaj prísny technický audit nasledujúceho kódu. Identifikuj: 1) Kritické chyby a hraničné prípady, 2) Bezpečnostné riziká, 3) Možnosti zrýchlenia a sprehľadnenia, 4) Opravenú verziu kódu:\n\n[Sem vložte kód]",
        "prompt_en": "Conduct a strict code audit identifying runtime edge cases, security risks, performance improvements, and provide a refactored version:\n\n[Paste code here]",
    },
    {
        "id": "p_code_fastapi",
        "category": "Vývoj & Kód",
        "persona": "architect",
        "title_sk": "Produkčné REST API v Python FastAPI",
        "title_en": "Production Python FastAPI Endpoint",
        "desc_sk": "Kompletný router s Pydantic validáciou, asynchrónnym DB prístupom a chybami.",
        "desc_en": "Complete router with Pydantic validation, async handling, and error codes.",
        "prompt_sk": "Napíš kompletný Python FastAPI modul s Pydantic v2 schémami, CRUD endpointmi pre správu projektov, ošetrením chýb (HTTPException) a pagináciou.",
        "prompt_en": "Write a complete Python FastAPI module with Pydantic v2 schemas, CRUD endpoints, pagination, and proper error handling.",
    },
    {
        "id": "p_code_sql",
        "category": "Vývoj & Kód",
        "persona": "architect",
        "title_sk": "Analytický SQL dotaz (CTE + Window)",
        "title_en": "Analytical SQL Query (CTE + Window)",
        "desc_sk": "Pokročilý PostgreSQL dotaz pre kohortnú retenciu a indexovanie.",
        "desc_en": "PostgreSQL analytical query using CTEs, window functions, and index advice.",
        "prompt_sk": "Napíš optimalizovaný PostgreSQL dotaz pomocou CTE a window funkcií (LAG, SUM OVER), ktorý vypočíta mesačné tržby, medzimesačný rast v % a kumulatívny súčet za rok. Pridaj aj odporúčané indexy.",
        "prompt_en": "Write an optimized PostgreSQL query using CTEs and window functions to compute monthly revenue, MoM % growth, and YTD cumulative sum with index recommendations.",
    },
    {
        "id": "p_code_pytest",
        "category": "Vývoj & Kód",
        "persona": "architect",
        "title_sk": "Sada jednotkových testov (pytest)",
        "title_en": "Unit Test Suite (pytest)",
        "desc_sk": "Parametrizované testy vrátane mockovania a hraničných vstupov.",
        "desc_en": "Parameterized pytest suite covering mocks and boundary inputs.",
        "prompt_sk": "Vytvor komplexnú testovaciu sadu v `pytest` s `@pytest.mark.parametrize`, fixtures a testami pre normálne aj chybové scenáre pre nasledujúcu funkciu/modul:\n\n[Popíšte funkciu alebo vložte kód]",
        "prompt_en": "Write a thorough `pytest` test suite with parametrized cases, fixtures, and edge-case assertions for:\n\n[Describe function or paste code]",
    },
    {
        "id": "p_code_regex",
        "category": "Vývoj & Kód",
        "persona": "architect",
        "title_sk": "Dekodér a tvorca regulárnych výrazov",
        "title_en": "Regex Builder & Explainer",
        "desc_sk": "Navrhne presný regex, rozoberie každú časť a pridá testy v Pythone.",
        "desc_en": "Designs an exact regex pattern, explains each token, and supplies tests.",
        "prompt_sk": "Vytvor regulárny výraz (Python `re`), ktorý presne overí tento vzor: [Popíšte formát dát]. Vysvetli každú skupinu regulárneho výrazu a napíš krátky Python skript so 6 testovacími prípadmi.",
        "prompt_en": "Build a Python `re` pattern matching: [Describe pattern]. Break down every token and provide 6 test assertions.",
    },
    {
        "id": "p_code_docker",
        "category": "Vývoj & Kód",
        "persona": "architect",
        "title_sk": "Multi-stage Dockerfile & Compose",
        "title_en": "Multi-Stage Dockerfile & Compose",
        "desc_sk": "Bezpečný a malý produkčný kontajner bez root oprávnení.",
        "desc_en": "Minimal hardened production container running as non-root user.",
        "prompt_sk": "Priprav optimalizovaný multi-stage `Dockerfile` a `docker-compose.yml` pre Python/Streamlit aplikáciu s neprivilegovaným používateľom, healthcheckom a správnym cachovaním vrstiev.",
        "prompt_en": "Create an optimized multi-stage `Dockerfile` and `docker-compose.yml` for a Python/Streamlit app with non-root user and healthcheck.",
    },
    {
        "id": "p_data_matrix",
        "category": "Analýza & Dáta",
        "persona": "analyst",
        "title_sk": "Porovnávacia matica technológií",
        "title_en": "Technology Decision Matrix",
        "desc_sk": "Bodované hodnotenie 3 kandidátov podľa výkonu, ceny a údržby.",
        "desc_en": "Weighted evaluation of 3 options across speed, cost, and maintainability.",
        "prompt_sk": "Porovnaj 3 riešenia ([A], [B], [C]) z hľadiska rýchlosti vývoja, prevádzkových nákladov, škálovateľnosti a rizika uzamknutia na dodávateľa. Výstup podaj ako prehľadnú tabuľku a záverečné odporúčanie.",
        "prompt_en": "Compare 3 options ([A], [B], [C]) across delivery speed, operating cost, scalability, and vendor lock-in in a clean comparison table.",
    },
    {
        "id": "p_data_csv_gen",
        "category": "Analýza & Dáta",
        "persona": "analyst",
        "title_sk": "Generátor realistického CSV datasetu",
        "title_en": "Realistic CSV Dataset Generator",
        "desc_sk": "Vygeneruje štruktúrovanú CSV tabuľku na okamžité zobrazenie v Štúdiu.",
        "desc_en": "Outputs a clean CSV dataset ready for instant table inspection in Studio.",
        "prompt_sk": "Vygeneruj realistický 12-riadkový dataset v bloku ```csv pre oblasť e-commerce objednávok (id, datum, kategoria, suma_eur, marza_pct, region, stav) a pridaj stručnú analýzu trendov.",
        "prompt_en": "Generate a realistic 12-row dataset inside ```csv for e-commerce orders (id, date, category, amount_eur, margin_pct, region, status) with brief trend notes.",
    },
    {
        "id": "p_data_kpi",
        "category": "Analýza & Dáta",
        "persona": "analyst",
        "title_sk": "Návrh KPI metrík pre produkt",
        "title_en": "Product KPI Framework",
        "desc_sk": "Definícia North Star metriky, vstupných metrík a proti-metrík.",
        "desc_en": "Defines North Star metric, leading indicators, and guardrail metrics.",
        "prompt_sk": "Navrhni systém produktových KPI metrík pre [Názov produktu/aplikácie]: 1) Hlavná North Star metrika, 2) 4 aktivačné a retenčné metriky, 3) Ochranné metriky (guardrails) proti zhoršeniu kvality.",
        "prompt_en": "Design a product KPI framework for [Product]: North Star metric, 4 activation/retention metrics, and quality guardrails.",
    },
    {
        "id": "p_data_swot",
        "category": "Analýza & Dáta",
        "persona": "analyst",
        "title_sk": "Hĺbková analýza rizík (Pre-Mortem)",
        "title_en": "Project Pre-Mortem Risk Analysis",
        "desc_sk": "Identifikácia skrytých slabín projektu ešte pred spustením.",
        "desc_en": "Identifies hidden failure modes before launch with concrete mitigations.",
        "prompt_sk": "Predstav si, že náš projekt [Popíšte projekt] o 6 mesiacov zlyhal. Vykonaj analýzu Pre-Mortem: vymenuj 6 najpravdepodobnejších príčin zlyhania, ich pravdepodobnosť a konkrétne preventívne opatrenia, ktoré môžeme spraviť už dnes.",
        "prompt_en": "Perform a project Pre-Mortem for [Project]: list the 6 most likely failure causes, likelihood, and immediate preventive mitigations.",
    },
    {
        "id": "p_write_brief",
        "category": "Texty & Stratégia",
        "persona": "writer",
        "title_sk": "Jednostranový produktový brief (PRD)",
        "title_en": "One-Page Product Brief (PRD)",
        "desc_sk": "Jasné vymedzenie problému, rozsahu MVP a necieľov.",
        "desc_en": "Crisp definition of problem, MVP scope, and explicit non-goals.",
        "prompt_sk": "Napíš stručný jednostranový produktový brief pre novú funkciu [Názov funkcie]: Kontext a problém, Cieľová skupina, Požiadavky na MVP, Explicitné neciele (čo v 1. verzii nerobíme) a Kritériá úspechu.",
        "prompt_en": "Draft a concise one-page product brief for [Feature] covering problem, audience, MVP scope, non-goals, and acceptance criteria.",
    },
    {
        "id": "p_write_release",
        "category": "Texty & Stratégia",
        "persona": "writer",
        "title_sk": "Profesionálne poznámky k vydaniu",
        "title_en": "Clear Release Notes",
        "desc_sk": "Prehľadné zhrnutie noviniek, opráv a krokov pre používateľov.",
        "desc_en": "Structured changelog translating technical commits into user benefits.",
        "prompt_sk": "Premeň nasledujúci zoznam technických zmien na prehľadné poznámky k vydaniu (Release Notes) rozdelené na Nové funkcie, Vylepšenia výkonu a Opravy chýb:\n\n[Vložte zoznam zmien]",
        "prompt_en": "Transform these raw engineering changes into clear Release Notes grouped by New Features, Performance, and Fixes:\n\n[Paste changelog]",
    },
    {
        "id": "p_write_email",
        "category": "Texty & Stratégia",
        "persona": "writer",
        "title_sk": "Vecné obchodné oslovenie",
        "title_en": "Crisp Executive Outreach",
        "desc_sk": "Krátky e-mail bez marketingových fráz s jasnou hodnotou a výzvou.",
        "desc_en": "Short, high-signal outreach email free of marketing fluff.",
        "prompt_sk": "Napíš krátky, zdvorilý a maximálne vecný e-mail (do 120 slov) pre [Pozícia príjemcu] o našom riešení [Popíšte riešenie]. Bez prehnaných sľubov, s jedným konkrétnym prínosom a jednoduchou otázkou na záver.",
        "prompt_en": "Write a concise, respectful B2B outreach email under 120 words for [Recipient Role] introducing [Solution] with one concrete value point.",
    },
    {
        "id": "p_write_docs",
        "category": "Texty & Stratégia",
        "persona": "writer",
        "title_sk": "Dokumentácia README.md pre GitHub",
        "title_en": "GitHub README.md Generator",
        "desc_sk": "Kompletné README s inštaláciou, štruktúrou projektu a premennými.",
        "desc_en": "Complete GitHub README with quickstart, architecture, and env vars.",
        "prompt_sk": "Vytvor čisté a profesionálne `README.md` (v bloku ```markdown) pre repozitár projektu [Názov projektu]. Zahrň: Stručný popis, Požiadavky, Lokálne spustenie krok za krokom, Nastavenie API kľúčov a Štruktúru projektu.",
        "prompt_en": "Write a clean GitHub `README.md` (inside ```markdown) for [Project Name] covering overview, prerequisites, quickstart, secrets, and structure.",
    },
    {
        "id": "p_think_root",
        "category": "Analýza & Dáta",
        "persona": "thinker",
        "title_sk": "Analýza hlavnej príčiny problému",
        "title_en": "Root Cause Analysis (5 Whys)",
        "desc_sk": "Krokové hľadanie koreňovej príčiny technického alebo procesného incidentu.",
        "desc_en": "Structured 5-Whys root cause breakdown for technical incidents.",
        "prompt_sk": "Pomocou metódy 5x Prečo a stromu príčin analyzuj tento problém: [Popíšte incident alebo chybu]. Rozlíš symptómy od koreňovej príčiny a navrhni trvalú nápravu.",
        "prompt_en": "Use 5-Whys root cause analysis on this issue: [Describe incident]. Separate symptoms from root cause and propose a permanent fix.",
    },
    {
        "id": "p_edu_feynman",
        "category": "Vzdelávanie",
        "persona": "tutor",
        "title_sk": "Vysvetlenie Feynmanovou metódou",
        "title_en": "Feynman Concept Breakdown",
        "desc_sk": "Od jednoduchej analógie až po presnú technickú definíciu.",
        "desc_en": "From plain everyday analogy to precise technical explanation.",
        "prompt_sk": "Vysvetli pojem [Názov pojmu, napr. Raft konsenzus / Transformer Attention] tak, aby ho pochopil stredoškolák pomocou každodennej analógie, a potom ukáž presnú technickú definíciu s krátkym príkladom.",
        "prompt_en": "Explain [Concept] first with an intuitive everyday analogy, followed by the exact technical definition and a concise example.",
    },
    {
        "id": "p_edu_plan",
        "category": "Vzdelávanie",
        "persona": "tutor",
        "title_sk": "4-týždňový študijný plán",
        "title_en": "4-Week Intensive Study Plan",
        "desc_sk": "Praktický harmonogram s miniprojektmi na každý týždeň.",
        "desc_en": "Actionable weekly study roadmap anchored around hands-on projects.",
        "prompt_sk": "Zostav praktický 4-týždňový študijný plán (cca 6 hodín týždenne) na zvládnutie [Téma/Technológia]. Ku každému týždňu navrhni konkrétny miniprojekt a kontrolný zoznam zručností.",
        "prompt_en": "Build a practical 4-week study plan (~6 hrs/week) to master [Topic] with a concrete mini-project per week.",
    },
    {
        "id": "p_edu_quiz",
        "category": "Vzdelávanie",
        "persona": "tutor",
        "title_sk": "Technický pohovorový simulátor",
        "title_en": "Technical Interview Simulator",
        "desc_sk": "5 realistických otázok od základov po produkčné scenáre.",
        "desc_en": "5 realistic interview questions from fundamentals to production scenarios.",
        "prompt_sk": "Priprav 5 realistických pohovorových otázok pre pozíciu [Pozícia, napr. Senior Python Developer] s očakávanou štruktúrou výbornej odpovede a častými chybami kandidátov.",
        "prompt_en": "Prepare 5 realistic technical interview questions for [Role] including model answers and common candidate pitfalls.",
    },
    {
        "id": "p_code_json",
        "category": "Analýza & Dáta",
        "persona": "architect",
        "title_sk": "Návrh JSON API schémy & dát",
        "title_en": "JSON API Schema & Payload",
        "desc_sk": "Čistá ukážková štruktúra pre API odpoveď aj s kontrolou v Štúdiu.",
        "desc_en": "Clean sample API JSON schema ready for Studio inspection.",
        "prompt_sk": "Navrhni čistú JSON štruktúru odpovede API pre [Popíšte doménu] vrátane metadát stránkovania a ukážkových položiek v bloku ```json.",
        "prompt_en": "Design a clean JSON API response payload for [Domain] including pagination metadata inside a ```json block.",
    },
]


# ==============================================================================
# 4. DVOJJAZYČNÝ SLOVNÍK ROZHRANIA (SLOVENČINA / ENGLISH)
# ==============================================================================
I18N: Dict[str, Dict[str, str]] = {
    "sk": {
        "new_chat": "Nový rozhovor",
        "search_placeholder": "Hľadať v rozhovoroch...",
        "all_threads": "Všetky",
        "pinned_threads": "Pripnuté",
        "engineering_threads": "Vývoj",
        "analysis_threads": "Analýza",
        "writing_threads": "Texty",
        "tab_chat": "Pracovný priestor",
        "tab_live": "Live hlas",
        "tab_prompts": "Knižnica promptov",
        "tab_memory": "Pamäť a dáta",
        "persona_label": "Režim asistenta",
        "model_label": "Jazykový model",
        "web_search": "Web vyhľadávanie (Google Grounding)",
        "fast_mode": "Blesková odozva (< 5s)",
        "fast_mode_help": "Vypne pomalé skryté premýšľanie, zhustí staršiu históriu a optimalizuje výstup pre okamžitú reakciu.",
        "auto_studio": "Automaticky otvárať Štúdio pri HTML/SVG",
        "show_studio": "Štúdio artefaktov",
        "hide_studio": "Skryť štúdio",
        "theme_toggle_dark": "Tmavý režim (Obsidian)",
        "theme_toggle_light": "Svetlý režim (Alabaster)",
        "lang_label": "Jazyk rozhrania",
        "attach_label": "Priložiť obrázok, PDF alebo kód",
        "chat_placeholder": "Napíšte Vesperovi úlohu, otázku alebo /ui, /svg, /kod, /tabulka...",
        "hero_placeholder": "Spýtaj sa Vespera",
        "welcome_title": "Čo je dnes na programe?",
        "welcome_desc": "Vesper spája presné konverzačné uvažovanie, živé štúdio pre HTML/SVG a dáta, trvalú pamäť projektov a overené vyhľadávanie na webe.",
        "copy_btn": "Kopírovať",
        "sum_btn": "Zhrnúť",
        "simp_btn": "Zjednodušiť",
        "quiz_btn": "Minikvíz",
        "open_studio_btn": "Otvoriť v štúdiu",
        "export_md": "Export .md",
        "sources_title": "Overené webové zdroje",
        "thinking_label": "Postup uvažovania Vespera",
        "studio_title": "Štúdio Artefaktov",
        "studio_preview": "Živý náhľad",
        "studio_editor": "Zdrojový editor",
        "studio_data": "Tabuľkový náhľad",
        "download_code": "Stiahnuť súbor",
        "no_key_title": "Aktivácia Gemini API kľúča",
        "no_key_desc": "Vesper automaticky kontroluje Streamlit Secrets a premenné prostredia, no zatiaľ nenašiel platný kľúč.",
        "memory_title": "Trvalá projektová pamäť (Knowledge Vault)",
        "memory_desc": "Všetky zapnuté pravidlá a fakty sa automaticky pripájajú do systémového kontextu každého rozhovoru.",
        "backup_title": "Záloha a obnova pracovného priestoru",
        "stats_threads": "Rozhovory",
        "stats_messages": "Správy",
        "stats_artifacts": "Artefakty",
        "stats_memory": "Aktívne pravidlá",
    },
    "en": {
        "new_chat": "New thread",
        "search_placeholder": "Search threads...",
        "all_threads": "All",
        "pinned_threads": "Pinned",
        "engineering_threads": "Engineering",
        "analysis_threads": "Analysis",
        "writing_threads": "Writing",
        "tab_chat": "Workspace",
        "tab_live": "Live Voice",
        "tab_prompts": "Prompt Library",
        "tab_memory": "Memory & Data",
        "persona_label": "Assistant persona",
        "model_label": "Language model",
        "web_search": "Web Search (Google Grounding)",
        "fast_mode": "Fast response (< 5s)",
        "fast_mode_help": "Disables hidden thinking overhead, trims older payloads, and optimizes for sub-5s replies.",
        "auto_studio": "Auto-open Studio on HTML/SVG",
        "show_studio": "Artifact Studio",
        "hide_studio": "Hide Studio",
        "theme_toggle_dark": "Dark mode (Obsidian)",
        "theme_toggle_light": "Light mode (Alabaster)",
        "lang_label": "Interface language",
        "attach_label": "Attach image, PDF, or code",
        "chat_placeholder": "Ask Vesper anything, or type /ui, /svg, /kod, /tabulka...",
        "hero_placeholder": "Ask Vesper anything",
        "welcome_title": "What's on the agenda today?",
        "welcome_desc": "Vesper unites structured reasoning, a live HTML/SVG & data studio, persistent project memory, and grounded web search.",
        "copy_btn": "Copy",
        "sum_btn": "Summarize",
        "simp_btn": "Simplify",
        "quiz_btn": "Quiz me",
        "open_studio_btn": "Open in Studio",
        "export_md": "Export .md",
        "sources_title": "Verified web sources",
        "thinking_label": "Vesper Reasoning Process",
        "studio_title": "Artifact Studio",
        "studio_preview": "Live Preview",
        "studio_editor": "Source Editor",
        "studio_data": "Data Table",
        "download_code": "Download File",
        "no_key_title": "Connect Gemini API Key",
        "no_key_desc": "Vesper automatically checks Streamlit Secrets and environment variables, but no active key was detected yet.",
        "memory_title": "Persistent Project Memory (Knowledge Vault)",
        "memory_desc": "Enabled rules and facts are automatically injected into the system context of every conversation.",
        "backup_title": "Workspace Backup & Restore",
        "stats_threads": "Threads",
        "stats_messages": "Messages",
        "stats_artifacts": "Artifacts",
        "stats_memory": "Active rules",
    },
}


# ==============================================================================
# 5. INTELIGENTNÁ DETEKCIA, DIAGNOSTIKA A ROTÁCIA API KĽÚČOV
# ==============================================================================
def extract_keys_from_obj(obj: Any, depth: int = 0) -> List[str]:
    """Rekurzívne nájde všetky platné API kľúče v zoznamoch, slovníkoch aj reťazcoch."""
    found: List[str] = []
    if obj is None or depth > 6:
        return found

    if isinstance(obj, str):
        parts = re.split(r"[,;\n\r\t ]+", obj)
        for part in parts:
            cleaned = part.strip().strip('"').strip("'")
            if cleaned.startswith("AIza") and len(cleaned) >= 28:
                found.append(cleaned)
            elif len(cleaned) >= 35 and re.match(r"^[A-Za-z0-9_-]+$", cleaned):
                found.append(cleaned)
        return found

    if isinstance(obj, (list, tuple)):
        for item in obj:
            found.extend(extract_keys_from_obj(item, depth + 1))
        return found

    if isinstance(obj, dict) or hasattr(obj, "items") or hasattr(obj, "keys"):
        try:
            items = list(obj.items())
        except Exception:
            items = []
        for k, v in items:
            k_lower = str(k).lower().strip()
            if isinstance(v, str):
                parts = re.split(r"[,;\n\r\t]+", v)
                for part in parts:
                    cleaned = part.strip().strip('"').strip("'")
                    if cleaned.startswith("AIza") and len(cleaned) >= 28:
                        found.append(cleaned)
                    elif (
                        any(tag in k_lower for tag in ["gemini", "google", "api_key", "apikey", "key"])
                        and len(cleaned) >= 22
                    ):
                        found.append(cleaned)
            else:
                found.extend(extract_keys_from_obj(v, depth + 1))

    return found


def get_all_gemini_api_keys() -> List[str]:
    """Zozbiera unikátne Gemini API kľúče zo session, kódu, os.environ a st.secrets."""
    collected: List[str] = []

    session_key = st.session_state.get("session_api_key", "")
    if isinstance(session_key, str) and session_key.strip():
        collected.extend(extract_keys_from_obj(session_key))

    if HARDCODED_API_KEY:
        collected.extend(extract_keys_from_obj(HARDCODED_API_KEY))

    env_candidates = [
        "GEMINI_API_KEYS",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GOOGLE_API_KEYS",
        "API_KEYS",
        "API_KEY",
    ]
    for env_name in env_candidates:
        val = os.environ.get(env_name, "")
        if val:
            collected.extend(extract_keys_from_obj(val))

    for env_k, env_v in os.environ.items():
        if env_k.upper().startswith(("GEMINI_API_KEY_", "GOOGLE_API_KEY_")) and env_v:
            collected.extend(extract_keys_from_obj(env_v))

    try:
        if hasattr(st, "secrets"):
            collected.extend(extract_keys_from_obj(st.secrets))
    except Exception:
        pass

    seen = set()
    unique: List[str] = []
    for key in collected:
        if key and key not in seen:
            seen.add(key)
            unique.append(key)
    return unique


def mask_api_key(key: str) -> str:
    """Bezpečne zamaskuje API kľúč pre diagnostické zobrazenie."""
    if len(key) <= 10:
        return "****"
    return f"{key[:6]}...{key[-4:]}"


def inspect_secrets_diagnostics() -> Dict[str, Any]:
    """Bezpečne skontroluje stav st.secrets bez odhalenia samotných hodnôt."""
    keys = get_all_gemini_api_keys()
    secret_sections: List[str] = []
    err: Optional[str] = None
    try:
        if hasattr(st, "secrets"):
            secret_sections = [str(k) for k in st.secrets.keys()]
    except Exception as exc:
        err = str(exc)

    return {
        "total_keys": len(keys),
        "masked_keys": [mask_api_key(k) for k in keys],
        "secret_sections": secret_sections,
        "error": err,
    }


# ==============================================================================
# 5B. TRVALÁ AUTOMATICKÁ PERZISTENCIA KONVERZÁCIÍ (SQLite WAL — < 2 ms)
# ==============================================================================
_VESPER_DB_PATH_CACHE: Optional[str] = None


def _sanitize_workspace_id(raw_id: Any) -> str:
    """Vyčistí identifikátor pracovného priestoru na bezpečný alfanumerický tvar."""
    txt = str(raw_id or "").strip()
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", txt).strip("_")
    return cleaned[:48] if cleaned else "default"


def _read_query_workspace_id() -> Optional[str]:
    """Bezpečne prečíta ?ws=... parameter z URL bez ohľadu na verziu Streamlitu."""
    try:
        qp = getattr(st, "query_params", None)
        if qp is not None:
            val = qp.get("ws") if hasattr(qp, "get") else None
            if isinstance(val, list):
                val = val[0] if val else None
            if val:
                return _sanitize_workspace_id(val)
    except Exception:
        pass
    return None


def _write_query_workspace_id(ws_id: str) -> None:
    """Zapíše ?ws=... do URL, ak je neštandardný (pri 'default' drží čistú URL)."""
    try:
        qp = getattr(st, "query_params", None)
        if qp is None:
            return
        if ws_id == "default":
            if hasattr(qp, "pop"):
                qp.pop("ws", None)
        else:
            qp["ws"] = ws_id
    except Exception:
        pass


def get_active_workspace_id() -> str:
    """Vráti aktívne ID pracovného priestoru (predvolene 'default' pre automatické obnovenie)."""
    if "vesper_workspace_id" in st.session_state:
        return _sanitize_workspace_id(st.session_state["vesper_workspace_id"])
    url_ws = _read_query_workspace_id()
    return url_ws or "default"


def _get_vesper_db_path() -> str:
    """Nájde najspoľahlivejší zapisovateľný priečinok pre SQLite databázu Vespera."""
    global _VESPER_DB_PATH_CACHE
    if _VESPER_DB_PATH_CACHE:
        return _VESPER_DB_PATH_CACHE

    candidates: List[str] = []
    try:
        candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".vesper_data"))
    except Exception:
        pass
    try:
        candidates.append(os.path.join(os.path.expanduser("~"), ".vesper_data"))
    except Exception:
        pass
    candidates.append(os.path.join(tempfile.gettempdir(), "vesper_data"))

    for folder in candidates:
        try:
            os.makedirs(folder, exist_ok=True)
            probe = os.path.join(folder, ".write_test")
            with open(probe, "w", encoding="utf-8") as fh:
                fh.write("ok")
            os.remove(probe)
            _VESPER_DB_PATH_CACHE = os.path.join(folder, "vesper_workspace.db")
            return _VESPER_DB_PATH_CACHE
        except Exception:
            continue

    _VESPER_DB_PATH_CACHE = os.path.join(tempfile.gettempdir(), "vesper_workspace.db")
    return _VESPER_DB_PATH_CACHE


def _connect_vesper_db() -> sqlite3.Connection:
    """Otvorí SQLite spojenie v rýchlom WAL režime a zabezpečí tabuľku."""
    db_path = _get_vesper_db_path()
    conn = sqlite3.connect(db_path, timeout=5.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS vesper_workspaces (
            workspace_id TEXT PRIMARY KEY,
            payload_json TEXT NOT NULL,
            updated_at REAL NOT NULL
        )
        """
    )
    return conn


def _serialize_threads_for_db(threads: Dict[str, Any]) -> Dict[str, Any]:
    """Serializuje vlákna do JSON-kompatibilnej podoby (vrátane menších obrázkov)."""
    serialized: Dict[str, Any] = {}
    for tid, tdata in (threads or {}).items():
        if not isinstance(tdata, dict):
            continue
        clean_msgs: List[Dict[str, Any]] = []
        for m in tdata.get("messages", []):
            if not isinstance(m, dict):
                continue
            entry: Dict[str, Any] = {
                "id": m.get("id"),
                "role": m.get("role"),
                "content": m.get("content", ""),
                "timestamp": m.get("timestamp", time.time()),
                "persona": m.get("persona", "general"),
                "sources": m.get("sources", []),
                "file_name": m.get("file_name"),
                "used_model": m.get("used_model"),
                "latency_sec": m.get("latency_sec"),
                "image_mime": m.get("image_mime"),
            }
            img_b = m.get("image_bytes")
            if isinstance(img_b, (bytes, bytearray)) and 0 < len(img_b) <= 350_000:
                entry["image_b64"] = base64.b64encode(bytes(img_b)).decode("ascii")
            elif isinstance(m.get("image_b64"), str):
                entry["image_b64"] = m["image_b64"]
            clean_msgs.append(entry)

        serialized[tid] = {
            "id": tdata.get("id", tid),
            "title": tdata.get("title", "Nový rozhovor"),
            "persona": tdata.get("persona", "general"),
            "folder": tdata.get("folder", "analysis"),
            "pinned": bool(tdata.get("pinned", False)),
            "web_search": bool(tdata.get("web_search", False)),
            "created_at": tdata.get("created_at", time.time()),
            "updated_at": tdata.get("updated_at", time.time()),
            "messages": clean_msgs,
        }
    return serialized


def _deserialize_threads_from_db(raw_threads: Any) -> Dict[str, Any]:
    """Obnoví vlákna zo SQLite JSON záznamu vrátane náhľadových obrázkov."""
    restored: Dict[str, Any] = {}
    if not isinstance(raw_threads, dict):
        return restored
    for tid, tdata in raw_threads.items():
        if not isinstance(tdata, dict):
            continue
        msgs_out: List[Dict[str, Any]] = []
        for m in tdata.get("messages", []):
            if not isinstance(m, dict):
                continue
            item = dict(m)
            b64_val = item.pop("image_b64", None)
            if isinstance(b64_val, str) and b64_val:
                try:
                    item["image_bytes"] = base64.b64decode(b64_val.encode("ascii"))
                except Exception:
                    pass
            msgs_out.append(item)
        restored[tid] = {
            **tdata,
            "messages": msgs_out,
        }
    return restored


def load_workspace_from_db(workspace_id: str) -> Optional[Dict[str, Any]]:
    """ČISTO ČÍTACIE načítanie pracovného priestoru z DB (bezpečné pre UptimeRobot pingy)."""
    ws_id = _sanitize_workspace_id(workspace_id)
    try:
        conn = _connect_vesper_db()
        try:
            row = conn.execute(
                "SELECT payload_json, updated_at FROM vesper_workspaces WHERE workspace_id = ?",
                (ws_id,),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            return None
        parsed = json.loads(row[0])
        if not isinstance(parsed, dict):
            return None
        parsed["updated_at"] = float(row[1]) if row[1] else time.time()
        return parsed
    except Exception:
        return None


def save_workspace_to_db(workspace_id: Optional[str] = None) -> bool:
    """Uloží konverzácie, pamäť a nastavenia do lokálnej SQLite databázy (< 2 ms)."""
    ws_id = _sanitize_workspace_id(workspace_id or get_active_workspace_id())
    try:
        payload = {
            "vesper_db_version": 1,
            "prefs": st.session_state.get("vesper_prefs", {}),
            "knowledge": st.session_state.get("vesper_knowledge", []),
            "threads": _serialize_threads_for_db(st.session_state.get("vesper_threads", {})),
            "active_thread": st.session_state.get("vesper_active_thread", "thread_welcome"),
        }
        payload_json = json.dumps(payload, ensure_ascii=False)
        now_ts = time.time()
        conn = _connect_vesper_db()
        try:
            conn.execute(
                """
                INSERT INTO vesper_workspaces (workspace_id, payload_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(workspace_id) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (ws_id, payload_json, now_ts),
            )
            conn.commit()
        finally:
            conn.close()
        st.session_state["vesper_last_saved_at"] = now_ts
        return True
    except Exception:
        return False


def clear_workspace_in_db(workspace_id: Optional[str] = None) -> bool:
    """Vymaže uloženú históriu pre daný pracovný priestor v SQLite."""
    ws_id = _sanitize_workspace_id(workspace_id or get_active_workspace_id())
    try:
        conn = _connect_vesper_db()
        try:
            conn.execute("DELETE FROM vesper_workspaces WHERE workspace_id = ?", (ws_id,))
            conn.commit()
        finally:
            conn.close()
        return True
    except Exception:
        return False


# ==============================================================================
# 6. INICIALIZÁCIA STAVU PRACOVNÉHO PRIESTORU (SESSION STATE + AUTO-OBNOVA)
# ==============================================================================
def _default_prefs() -> Dict[str, Any]:
    return {
        "theme": "dark",
        "locale": "sk",
        "model": DEFAULT_MODEL,
        "fast_mode": True,
        "auto_studio": True,
        "live_voice": "Zephyr",
        "live_autoplay": True,
        "live_sync_thread": True,
        "temperature": 0.55,
        "custom_instructions": "",
        "user_name": "",
        "user_role": "",
    }


def _default_knowledge() -> List[Dict[str, Any]]:
    return [
        {
            "id": "kn_stack",
            "title": "Preferovaný štýl kódu",
            "category": "Architektúra",
            "content": "Preferujem čistý, typovo bezpečný kód, zrozumiteľnú štruktúru funkcií a spoľahlivé ošetrenie chýb.",
            "enabled": True,
        },
        {
            "id": "kn_clarity",
            "title": "Štýl komunikácie",
            "category": "Štýl",
            "content": "Odpovedaj vecne, štruktúrovane a bez prázdnych fráz. Pri tabuľkách uvádzaj jasné jednotky.",
            "enabled": True,
        },
    ]


def _default_threads() -> Dict[str, Any]:
    now_ts = time.time()
    return {
        "thread_welcome": {
            "id": "thread_welcome",
            "title": "Nový rozhovor",
            "persona": "general",
            "folder": "analysis",
            "pinned": False,
            "web_search": False,
            "created_at": now_ts,
            "updated_at": now_ts,
            "messages": [],
        }
    }


def init_workspace_state() -> None:
    """Inicializuje stav pri spustení a automaticky načíta uložené rozhovory z DB."""
    ws_id = get_active_workspace_id()
    st.session_state["vesper_workspace_id"] = ws_id

    if not st.session_state.get("vesper_db_hydrated"):
        st.session_state["vesper_db_hydrated"] = True
        saved_doc = load_workspace_from_db(ws_id)
        if saved_doc:
            merged_prefs = _default_prefs()
            if isinstance(saved_doc.get("prefs"), dict):
                merged_prefs.update(saved_doc["prefs"])
            st.session_state.vesper_prefs = merged_prefs

            saved_kn = saved_doc.get("knowledge")
            if isinstance(saved_kn, list):
                st.session_state.vesper_knowledge = saved_kn

            restored_threads = _deserialize_threads_from_db(saved_doc.get("threads"))
            if restored_threads:
                st.session_state.vesper_threads = restored_threads
                saved_active = saved_doc.get("active_thread")
                st.session_state.vesper_active_thread = (
                    saved_active if saved_active in restored_threads else next(iter(restored_threads.keys()))
                )

            if saved_doc.get("updated_at"):
                st.session_state["vesper_last_saved_at"] = saved_doc["updated_at"]

    if "vesper_prefs" not in st.session_state:
        st.session_state.vesper_prefs = _default_prefs()

    if "vesper_knowledge" not in st.session_state:
        st.session_state.vesper_knowledge = _default_knowledge()

    if "vesper_threads" not in st.session_state:
        st.session_state.vesper_threads = _default_threads()

    if "vesper_active_thread" not in st.session_state or st.session_state.vesper_active_thread not in st.session_state.vesper_threads:
        st.session_state.vesper_active_thread = next(iter(st.session_state.vesper_threads.keys()))

    if "vesper_show_studio" not in st.session_state:
        st.session_state.vesper_show_studio = False

    if "vesper_active_artifact_idx" not in st.session_state:
        st.session_state.vesper_active_artifact_idx = 0

    if "vesper_active_view" not in st.session_state:
        st.session_state.vesper_active_view = "chat"

    if "vesper_key_stats" not in st.session_state:
        st.session_state.vesper_key_stats = {"requests": 0, "fallbacks": 0, "last_model": DEFAULT_MODEL}

    if "vesper_dead_models" not in st.session_state:
        st.session_state.vesper_dead_models = []

    if "vesper_preferred_working_model" not in st.session_state:
        st.session_state.vesper_preferred_working_model = None

    if "vesper_dead_live_models" not in st.session_state:
        st.session_state.vesper_dead_live_models = []

    if "vesper_live_turns" not in st.session_state:
        st.session_state.vesper_live_turns = []

    if "vesper_last_live_audio_hash" not in st.session_state:
        st.session_state.vesper_last_live_audio_hash = ""


init_workspace_state()


# ==============================================================================
# 7. ARCHITEKTONICKÝ DIZAJNOVÝ SYSTÉM (CSS PRE DARK & LIGHT REŽIM)
# ==============================================================================
def inject_vesper_theme_css(theme: str) -> None:
    """Vloží čisté, kontrastné CSS prispôsobené aktívnej téme (dark / light)."""
    is_dark = theme == "dark"

    if is_dark:
        bg_app = "#0B0D10"
        bg_sidebar = "#0F1216"
        bg_surface = "#13171E"
        bg_surface_alt = "#181D26"
        border_col = "rgba(255, 255, 255, 0.09)"
        border_strong = "rgba(45, 212, 191, 0.45)"
        text_primary = "#F4F4F5"
        text_secondary = "#A1A1AA"
        text_muted = "#71717A"
        accent = "#0F766E"
        accent_hover = "#0D9488"
        accent_text = "#2DD4BF"
        code_bg = "#0E1116"
        user_bubble_bg = "#171C24"
        hero_bar_bg = "#23262D"
    else:
        bg_app = "#FAF9F6"
        bg_sidebar = "#F2EFE9"
        bg_surface = "#FFFFFF"
        bg_surface_alt = "#F4F1EA"
        border_col = "rgba(28, 25, 23, 0.11)"
        border_strong = "rgba(15, 118, 110, 0.55)"
        text_primary = "#1C1917"
        text_secondary = "#57534E"
        text_muted = "#78716C"
        accent = "#0F766E"
        accent_hover = "#115E59"
        accent_text = "#0F766E"
        code_bg = "#F5F3EE"
        user_bubble_bg = "#EFECE5"
        hero_bar_bg = "#FFFFFF"

    css = f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,600;12..96,700&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        :root {{
            --v-bg: {bg_app};
            --v-sidebar: {bg_sidebar};
            --v-surface: {bg_surface};
            --v-surface-alt: {bg_surface_alt};
            --v-border: {border_col};
            --v-border-strong: {border_strong};
            --v-text: {text_primary};
            --v-text-sec: {text_secondary};
            --v-text-muted: {text_muted};
            --v-accent: {accent};
            --v-accent-hover: {accent_hover};
            --v-accent-text: {accent_text};
            --v-code-bg: {code_bg};
            --v-user-bubble: {user_bubble_bg};
            --v-hero-bar: {hero_bar_bg};
        }}

        /* Koreň aplikácie */
        .stApp {{
            background-color: var(--v-bg) !important;
            color: var(--v-text) !important;
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        }}

        /* Skrytie zbytočného Streamlit menu na čisto pracovný vzhľad */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            border-bottom: none !important;
        }}

        /* Typografia nadpisov a tela */
        h1, h2, h3, .vesper-display {{
            font-family: 'Bricolage Grotesque', 'Plus Jakarta Sans', sans-serif !important;
            color: var(--v-text) !important;
            letter-spacing: -0.02em;
        }}

        .stMarkdown p, .stMarkdown li, .stMarkdown span, .stMarkdown td, .stMarkdown th {{
            color: var(--v-text);
            line-height: 1.68;
        }}

        code, pre, .font-mono {{
            font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace !important;
            font-variant-numeric: tabular-nums;
        }}

        /* Bočný panel */
        section[data-testid="stSidebar"] {{
            background-color: var(--v-sidebar) !important;
            border-right: 1px solid var(--v-border) !important;
        }}

        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] span {{
            color: var(--v-text);
        }}

        /* Primárne a sekundárne tlačidlá */
        .stButton > button {{
            background-color: var(--v-surface) !important;
            color: var(--v-text) !important;
            border: 1px solid var(--v-border) !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
            font-size: 0.84rem !important;
            transition: border-color 150ms ease, background-color 150ms ease, transform 150ms ease !important;
            box-shadow: none !important;
        }}

        .stButton > button:hover {{
            border-color: var(--v-border-strong) !important;
            background-color: var(--v-surface-alt) !important;
        }}

        .stButton > button[kind="primary"] {{
            background-color: var(--v-accent) !important;
            border-color: var(--v-accent) !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}

        .stButton > button[kind="primary"]:hover {{
            background-color: var(--v-accent-hover) !important;
            border-color: var(--v-accent-hover) !important;
        }}

        .stButton > button[kind="primary"] p,
        .stButton > button[kind="primary"] span {{
            color: #FFFFFF !important;
        }}

        /* Vstupné polia, selecty a textarea */
        .stTextInput input,
        .stTextArea textarea,
        div[data-baseweb="select"] > div {{
            background-color: var(--v-surface) !important;
            color: var(--v-text) !important;
            border: 1px solid var(--v-border) !important;
            border-radius: 10px !important;
        }}

        .stTextInput input:focus,
        .stTextArea textarea:focus {{
            border-color: var(--v-border-strong) !important;
            box-shadow: none !important;
        }}

        /* Karty správ (Chat Bubbles) */
        div[data-testid="stChatMessage"] {{
            background-color: transparent !important;
            border: none !important;
            padding: 0.5rem 0 !important;
        }}

        .vesper-user-card {{
            background-color: var(--v-user-bubble);
            border: 1px solid var(--v-border);
            border-radius: 14px;
            padding: 0.9rem 1.15rem;
            color: var(--v-text);
            font-size: 0.95rem;
            line-height: 1.65;
        }}

        .vesper-assistant-meta {{
            font-size: 0.78rem;
            color: var(--v-text-sec);
            margin-bottom: 0.35rem;
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }}

        .vesper-assistant-brand {{
            font-family: 'Bricolage Grotesque', sans-serif;
            font-weight: 700;
            color: var(--v-text);
            font-size: 0.88rem;
        }}

        /* Bloky kódu */
        div[data-testid="stCode"] {{
            background-color: var(--v-code-bg) !important;
            border: 1px solid var(--v-border) !important;
            border-radius: 12px !important;
        }}

        /* Tabuľky v odpovediach */
        .stMarkdown table {{
            width: 100%;
            border-collapse: collapse;
            border: 1px solid var(--v-border);
            border-radius: 10px;
            overflow: hidden;
            margin: 0.8rem 0;
            font-size: 0.86rem;
        }}

        .stMarkdown thead tr {{
            background-color: var(--v-surface-alt);
            border-bottom: 1px solid var(--v-border);
        }}

        .stMarkdown th, .stMarkdown td {{
            padding: 0.55rem 0.85rem;
            border-bottom: 1px solid var(--v-border);
            text-align: left;
        }}

        /* Expander a Tabs */
        div[data-testid="stExpander"] {{
            background-color: var(--v-surface) !important;
            border: 1px solid var(--v-border) !important;
            border-radius: 12px !important;
        }}

        /* Spodný Chat Input */
        div[data-testid="stChatInput"] {{
            background-color: var(--v-surface) !important;
            border: 1px solid var(--v-border) !important;
            border-radius: 14px !important;
        }}

        div[data-testid="stChatInput"] textarea {{
            color: var(--v-text) !important;
        }}

        /* Štruktúrovaná hlavička a karty */
        .vesper-topbar {{
            border-bottom: 1px solid var(--v-border);
            padding-bottom: 0.75rem;
            margin-bottom: 1rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
        }}

        .vesper-card {{
            background-color: var(--v-surface);
            border: 1px solid var(--v-border);
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
        }}

        .vesper-metric-box {{
            background-color: var(--v-surface);
            border: 1px solid var(--v-border);
            border-radius: 12px;
            padding: 0.9rem 1.1rem;
        }}

        .vesper-metric-value {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.45rem;
            font-weight: 700;
            color: var(--v-text);
            font-variant-numeric: tabular-nums;
        }}

        .vesper-metric-label {{
            font-size: 0.76rem;
            color: var(--v-text-sec);
            margin-top: 0.15rem;
        }}

        .vesper-source-link {{
            display: inline-block;
            padding: 0.25rem 0.6rem;
            margin: 0.2rem 0.35rem 0.2rem 0;
            border: 1px solid var(--v-border);
            border-radius: 8px;
            background-color: var(--v-surface);
            color: var(--v-accent-text) !important;
            font-size: 0.76rem;
            text-decoration: none !important;
        }}

        .vesper-source-link:hover {{
            border-color: var(--v-border-strong);
        }}

        /* Čistá úvodná obrazovka v štýle ChatGPT */
        .vesper-hero-title {{
            font-family: 'Plus Jakarta Sans', 'Bricolage Grotesque', sans-serif !important;
            font-size: clamp(1.75rem, 2.8vw, 2.25rem) !important;
            font-weight: 500 !important;
            letter-spacing: -0.025em !important;
            text-align: center !important;
            color: var(--v-text) !important;
            margin: 0 0 1.6rem 0 !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) {{
            background-color: var(--v-hero-bar) !important;
            border: 1px solid var(--v-border) !important;
            border-radius: 999px !important;
            padding: 0.35rem 0.65rem !important;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.20) !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) div[data-testid="stHorizontalBlock"] {{
            align-items: center !important;
            gap: 0.35rem !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) .stTextInput input {{
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            font-size: 0.98rem !important;
            padding: 0.45rem 0.35rem !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) div[data-baseweb="select"] > div {{
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            font-size: 0.85rem !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) button[data-testid="stPopoverButton"],
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) .stButton > button:not([kind="primary"]) {{
            background-color: transparent !important;
            border: none !important;
            border-radius: 999px !important;
            color: var(--v-text-sec) !important;
            font-size: 1.15rem !important;
            min-height: 2.3rem !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) .stButton > button[kind="primary"] {{
            background-color: #2563EB !important;
            border-color: #2563EB !important;
            border-radius: 999px !important;
            min-height: 2.35rem !important;
            font-size: 1rem !important;
            font-weight: 700 !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) .stButton > button[kind="primary"]:hover {{
            background-color: #1D4ED8 !important;
            border-color: #1D4ED8 !important;
        }}

        /* Oddelovače */
        hr {{
            border-color: var(--v-border) !important;
        }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


# ==============================================================================
# 8. PARSOVANIE ARTEFAKTOV, MYŠLIENOK A DÁT (HTML / SVG / CSV / JSON / KÓD)
# ==============================================================================
def split_thought_and_answer(raw_text: str) -> Tuple[str, str]:
    """Oddelí interný blok <thought>...</thought> od finálnej odpovede."""
    if not raw_text:
        return "", ""
    match = re.search(r"<thought>([\s\S]*?)</thought>", raw_text, flags=re.IGNORECASE)
    if not match:
        if raw_text.lstrip().lower().startswith("<thought>") and "</thought>" not in raw_text.lower():
            partial = re.sub(r"^<thought>", "", raw_text.lstrip(), flags=re.IGNORECASE)
            return partial.strip(), ""
        return "", raw_text

    thought = match.group(1).strip()
    cleaned = re.sub(r"<thought>[\s\S]*?</thought>", "", raw_text, flags=re.IGNORECASE).strip()
    return thought, cleaned


def extract_artifacts_from_text(text: str, msg_id: str = "msg") -> List[Dict[str, Any]]:
    """
    Extrahuje všetky bloky kódu z Markdown textu a klasifikuje ich
    na živý náhľad (html, svg), tabuľkové dáta (csv, json) alebo zdrojový kód.
    """
    artifacts: List[Dict[str, Any]] = []
    if not text:
        return artifacts

    pattern = re.compile(r"```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```", re.MULTILINE)
    for idx, match in enumerate(pattern.finditer(text), start=1):
        lang = (match.group(1) or "text").strip().lower()
        code = match.group(2).strip()
        if len(code) < 6:
            continue

        if lang in ("html", "htm") or (
            lang in ("xml", "") and ("<html" in code.lower() or "<!doctype" in code.lower())
        ):
            kind = "html"
            title = f"HTML Komponent #{idx}"
        elif lang == "svg" or (code.lstrip().startswith("<svg") and "</svg>" in code):
            kind = "svg"
            title = f"SVG Diagram #{idx}"
        elif lang == "csv":
            kind = "csv"
            title = f"CSV Tabuľka #{idx}"
        elif lang == "json":
            kind = "json"
            title = f"JSON Dáta #{idx}"
        else:
            kind = "code"
            title = f"{lang.upper()} Kód #{idx}"

        artifacts.append(
            {
                "id": f"{msg_id}_art_{idx}",
                "title": title,
                "kind": kind,
                "language": lang or "text",
                "code": code,
            }
        )
    return artifacts


def collect_thread_artifacts(thread: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Zozbiera všetky artefakty v aktívnej konverzácii v poradí vytvorenia."""
    collected: List[Dict[str, Any]] = []
    for msg in thread.get("messages", []):
        if msg.get("role") != "assistant":
            continue
        msg_id = msg.get("id", "m")
        collected.extend(extract_artifacts_from_text(msg.get("content", ""), msg_id=msg_id))
    return collected


def parse_csv_to_rows(csv_text: str) -> Tuple[List[str], List[Dict[str, str]]]:
    """Bezpečne rozparsuje CSV text do hlavičky a zoznamu riadkov."""
    try:
        sample = csv_text.strip()
        if not sample:
            return [], []
        dialect = csv.Sniffer().sniff(sample[:1024], delimiters=",;\t|")
        reader = csv.DictReader(io.StringIO(sample), dialect=dialect)
        rows = list(reader)
        headers = list(reader.fieldnames or [])
        return headers, rows
    except Exception:
        try:
            reader = csv.DictReader(io.StringIO(csv_text.strip()))
            rows = list(reader)
            headers = list(reader.fieldnames or [])
            return headers, rows
        except Exception:
            return [], []


def parse_json_safely(json_text: str) -> Optional[Any]:
    """Bezpečne načíta JSON štruktúru pre prehliadač dát."""
    try:
        return json.loads(json_text)
    except Exception:
        return None


def file_extension_for_lang(lang: str) -> str:
    """Vráti príponu súboru pre stiahnutie artefaktu."""
    ext_map = {
        "html": "html",
        "htm": "html",
        "svg": "svg",
        "python": "py",
        "py": "py",
        "typescript": "ts",
        "ts": "ts",
        "tsx": "tsx",
        "javascript": "js",
        "js": "js",
        "jsx": "jsx",
        "sql": "sql",
        "css": "css",
        "csv": "csv",
        "json": "json",
        "markdown": "md",
        "md": "md",
        "bash": "sh",
        "sh": "sh",
    }
    return ext_map.get(lang.lower(), "txt")


# ==============================================================================
# 9. SPRÁVA KONVERZÁCIÍ, ZNALOSTNEJ PAMÄTE A EXPORT DO MARKDOWN / JSON
# ==============================================================================
def create_new_thread(persona_id: str = "architect", locale: str = "sk") -> str:
    """Vytvorí novú prázdnu konverzáciu a vráti jej ID."""
    tid = f"thread_{int(time.time() * 1000)}"
    p_info = PERSONAS.get(persona_id, PERSONAS["general"])
    default_title = "Nový rozhovor" if locale == "sk" else "New thread"
    st.session_state.vesper_threads[tid] = {
        "id": tid,
        "title": default_title,
        "persona": persona_id,
        "folder": p_info["folder"],
        "pinned": False,
        "web_search": False,
        "created_at": time.time(),
        "updated_at": time.time(),
        "messages": [],
    }
    st.session_state.vesper_active_thread = tid
    st.session_state.vesper_active_view = "chat"
    save_workspace_to_db()
    return tid


def format_relative_time(ts: float, locale: str = "sk") -> str:
    """Naformátuje relatívny čas bez prebytočných mikrotextov."""
    diff = max(0, int(time.time() - ts))
    if diff < 60:
        return "Práve teraz" if locale == "sk" else "Just now"
    mins = diff // 60
    if mins < 60:
        return f"pred {mins} min" if locale == "sk" else f"{mins}m ago"
    hrs = mins // 60
    if hrs < 24:
        return f"pred {hrs} h" if locale == "sk" else f"{hrs}h ago"
    days = hrs // 24
    return f"pred {days} d" if locale == "sk" else f"{days}d ago"


def build_knowledge_context() -> str:
    """Zostaví kontextový blok zo všetkých zapnutých pravidiel pamäte a profilu."""
    prefs = st.session_state.vesper_prefs
    blocks: List[str] = []

    if prefs.get("user_name") or prefs.get("user_role"):
        profile_bits = []
        if prefs.get("user_name"):
            profile_bits.append(f"Meno používateľa: {prefs['user_name']}")
        if prefs.get("user_role"):
            profile_bits.append(f"Rola/zameranie: {prefs['user_role']}")
        blocks.append("PROFIL POUŽÍVATEĽA:\n" + "\n".join(profile_bits))

    active_rules = [
        k for k in st.session_state.vesper_knowledge if k.get("enabled", True)
    ]
    if active_rules:
        lines = [
            f"- [{r.get('category', 'Kontext')}] {r['title']}: {r['content']}"
            for r in active_rules
        ]
        blocks.append("PROJEKTOVÁ PAMÄŤ (DODRŽIAVAJ VŽDY):\n" + "\n".join(lines))

    custom = (prefs.get("custom_instructions") or "").strip()
    if custom:
        blocks.append("OSOBNÉ INŠTRUKCIE POUŽÍVATEĽA:\n" + custom)

    return "\n\n".join(blocks)


def export_thread_markdown(thread: Dict[str, Any]) -> str:
    """Vytvorí čistý Markdown export kompletnej konverzácie."""
    lines = [
        f"# {thread.get('title', 'Vesper Rozhovor')}",
        f"Režim: {thread.get('persona', 'general')} | Dátum: {datetime.fromtimestamp(thread.get('created_at', time.time())).strftime('%Y-%m-%d %H:%M')}",
        "",
        "---",
        "",
    ]
    for msg in thread.get("messages", []):
        speaker = "## Používateľ" if msg.get("role") == "user" else "## Vesper"
        lines.append(speaker)
        lines.append("")
        lines.append(msg.get("content", ""))
        sources = msg.get("sources") or []
        if sources:
            lines.append("")
            lines.append("**Zdroje:**")
            for src in sources:
                lines.append(f"- [{src.get('title', 'Zdroj')}]({src.get('url', '#')})")
        lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines)


def build_workspace_backup_json() -> str:
    """Exportuje vlákna, pamäť aj nastavenia (bez citlivých príloh binárnych súborov)."""
    serializable_threads: Dict[str, Any] = {}
    for tid, tdata in st.session_state.vesper_threads.items():
        clean_msgs = []
        for m in tdata.get("messages", []):
            clean_msgs.append(
                {
                    "id": m.get("id"),
                    "role": m.get("role"),
                    "content": m.get("content", ""),
                    "timestamp": m.get("timestamp", time.time()),
                    "persona": m.get("persona", "general"),
                    "sources": m.get("sources", []),
                    "file_name": m.get("file_name"),
                }
            )
        serializable_threads[tid] = {
            **tdata,
            "messages": clean_msgs,
        }

    payload = {
        "vesper_backup_version": 1,
        "exported_at": datetime.now().isoformat(),
        "prefs": st.session_state.vesper_prefs,
        "knowledge": st.session_state.vesper_knowledge,
        "threads": serializable_threads,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def restore_workspace_from_json(raw_json: str) -> Tuple[bool, str]:
    """Obnoví pracovný priestor z nahratého JSON súboru zálohy."""
    try:
        data = json.loads(raw_json)
        if not isinstance(data, dict) or "threads" not in data:
            return False, "Neplatný formát zálohy Vesper."

        if isinstance(data.get("prefs"), dict):
            st.session_state.vesper_prefs.update(data["prefs"])
        if isinstance(data.get("knowledge"), list):
            st.session_state.vesper_knowledge = data["knowledge"]
        if isinstance(data.get("threads"), dict) and data["threads"]:
            st.session_state.vesper_threads = data["threads"]
            first_id = next(iter(data["threads"].keys()))
            st.session_state.vesper_active_thread = first_id
        save_workspace_to_db()
        return True, "Pracovný priestor bol úspešne obnovený."
    except Exception as exc:
        return False, f"Chyba pri obnove zálohy: {exc}"


# ==============================================================================
# 10. GEMINI API STREAMING ENGINE (MULTI-KEY ROTÁCIA & FALLBACK)
# ==============================================================================
def expand_slash_command(prompt_text: str, active_persona: str) -> Tuple[str, str]:
    """Ak správa začína slash príkazom (/ui, /svg, /kod...), rozbalí ho a prepne režim."""
    stripped = prompt_text.strip()
    locale = st.session_state.vesper_prefs.get("locale", "sk")
    for cmd_def in SLASH_COMMANDS:
        cmd = cmd_def["cmd"]
        if stripped.lower() == cmd or stripped.lower().startswith(cmd + " "):
            rest = stripped[len(cmd):].strip()
            prefix = cmd_def["prefix_sk"] if locale == "sk" else cmd_def["prefix_en"]
            expanded = prefix + (rest if rest else "modernú ukážku")
            return expanded, cmd_def["persona"]
    return prompt_text, active_persona


def _cache_resource_if_available(fn: Any) -> Any:
    """Použije @st.cache_resource ak je dostupný (bezpečné aj pri testoch)."""
    cache_fn = getattr(st, "cache_resource", None)
    if callable(cache_fn):
        try:
            return cache_fn(show_spinner=False)(fn)
        except Exception:
            return fn
    return fn


@_cache_resource_if_available
def get_cached_genai_client(api_key: str) -> Any:
    """Opakovane používa HTTP/TLS spojenie klienta Gemini API medzi správami."""
    if not HAS_GENAI or genai is None:
        return None
    return genai.Client(api_key=api_key)


def generate_smart_title(first_prompt: str, api_keys: Optional[List[str]] = None) -> str:
    """Okamžite (0 ms, bez blokujúceho sieťového dopytu) vytvorí stručný názov rozhovoru."""
    _ = api_keys  # Zachovaná spätná kompatibilita signatúry bez blokovania štartu streamu
    clean_fallback = re.sub(r"```[\s\S]*?```", " ", first_prompt or "")
    clean_fallback = re.sub(r"https?://\S+", " ", clean_fallback)
    clean_fallback = re.sub(r"\s+", " ", clean_fallback.strip())

    for cmd_def in SLASH_COMMANDS:
        cmd = cmd_def["cmd"]
        if clean_fallback.lower() == cmd:
            clean_fallback = cmd_def["label_sk"]
            break
        if clean_fallback.lower().startswith(cmd + " "):
            clean_fallback = clean_fallback[len(cmd):].strip()
            break

    clean_fallback = clean_fallback.strip(" ?!.,:;\"'„“")
    if not clean_fallback:
        return "Nový rozhovor"

    words = clean_fallback.split()
    picked: List[str] = []
    total_len = 0
    for w in words[:7]:
        if total_len + len(w) + (1 if picked else 0) > 42 and picked:
            break
        picked.append(w)
        total_len += len(w) + (1 if len(picked) > 1 else 0)

    title = " ".join(picked) if picked else clean_fallback[:40]
    if len(clean_fallback) > len(title) and len(title) <= 39:
        title = title.rstrip(".,;:") + "..."
    return title[0].upper() + title[1:] if title else "Nový rozhovor"


def _condense_old_message_text(text_val: str, max_chars: int = 1600) -> str:
    """Skráti rozsiahle bloky kódu v starších správach pre nižšiu latenciu prefillu."""
    if len(text_val) <= max_chars:
        return text_val

    def _shrink_block(m: re.Match[str]) -> str:
        lang = m.group(1) or "code"
        body = m.group(2)
        if len(body) <= 750:
            return m.group(0)
        return f"```{lang}\n[Predchádzajúci artefakt ({len(body)} znakov) skrátený pre rýchlu odozvu]\n```"

    condensed = re.sub(r"```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```", _shrink_block, text_val)
    if len(condensed) > max_chars:
        condensed = condensed[:max_chars] + "\n...[skrátené]"
    return condensed


def build_api_contents(messages: List[Dict[str, Any]], fast_mode: bool = True) -> List[Any]:
    """Zostaví zoznam types.Content z posledných správ vrátane príloh (optimalizované pre latenciu)."""
    window = 8 if fast_mode else 14
    recent = messages[-window:] if len(messages) > window else messages
    formatted: List[Any] = []
    total = len(recent)

    for idx, msg in enumerate(recent):
        text_val = msg.get("content", "")
        if not text_val and not msg.get("image_bytes") and not msg.get("pdf_bytes"):
            continue

        parts: List[Any] = []
        is_latest_attachments = idx >= total - 2
        if is_latest_attachments and msg.get("image_bytes"):
            parts.append(
                types.Part.from_bytes(
                    data=msg["image_bytes"],
                    mime_type=msg.get("image_mime") or "image/png",
                )
            )
        if is_latest_attachments and msg.get("pdf_bytes"):
            parts.append(
                types.Part.from_bytes(
                    data=msg["pdf_bytes"],
                    mime_type="application/pdf",
                )
            )
        if text_val:
            if fast_mode and idx < total - 2:
                text_val = _condense_old_message_text(text_val, max_chars=1400)
            parts.append(types.Part.from_text(text=text_val))

        if parts:
            role = "model" if msg.get("role") == "assistant" else "user"
            formatted.append(types.Content(role=role, parts=parts))

    return formatted


def robust_stream_gemini(
    api_keys: List[str],
    selected_model: str,
    api_contents: List[Any],
    system_instruction: str,
    web_search: bool,
    temperature: float,
    persona: str,
    fast_mode: bool = True,
    max_output_tokens: Optional[int] = None,
) -> Generator[Tuple[str, Any, str, Optional[str]], None, None]:
    """
    Rýchly a odolný streamovací generátor (< 5s optimalizácia):
      - Opätovne používa cachovaného Gemini klienta (HTTP keep-alive)
      - Vypína pomalé interné premýšľanie (thinking_budget=0) v štandardných režimoch
      - Pamätá si nedostupné modely v session_state, aby sa nestrácal čas opakovaným zlyhaním
      - Skúša dostupné API kľúče pri 429 a prepína záložné modely pri 503/404
    """
    if not HAS_GENAI or genai is None or types is None:
        yield (
            "error",
            None,
            selected_model,
            "Chýba balíček `google-genai`. Skontrolujte `requirements.txt`.",
        )
        return

    dead_models = set(st.session_state.get("vesper_dead_models", []))
    preferred_working = st.session_state.get("vesper_preferred_working_model")

    fallback_order = [
        "gemini-3.1-flash-lite",
        "gemini-4-hydrogen",
        "gemini-2.5-flash",
        "gemini-4-neon",
    ]

    candidate_models: List[str] = []
    if selected_model not in dead_models:
        candidate_models.append(selected_model)
    if preferred_working and preferred_working not in candidate_models and preferred_working not in dead_models:
        candidate_models.append(preferred_working)
    for m in fallback_order:
        if m not in candidate_models and m not in dead_models:
            candidate_models.append(m)

    if not candidate_models:
        # Ak by boli všetky označené ako nedostupné, resetujeme cache a skúsime odznova
        st.session_state.vesper_dead_models = []
        dead_models.clear()
        candidate_models = [selected_model] + [m for m in fallback_order if m != selected_model]

    tools = None
    if web_search:
        try:
            tools = [types.Tool(google_search=types.GoogleSearch())]
        except Exception:
            tools = [{"google_search": {}}]

    effective_max_tokens = max_output_tokens
    if effective_max_tokens is None and fast_mode:
        effective_max_tokens = 2200 if persona == "architect" else 1536

    error_log: List[str] = []

    for model_idx, model_name in enumerate(candidate_models):
        is_gemini4 = model_name.startswith("gemini-4-")
        for key_idx, key in enumerate(api_keys):
            try:
                client = get_cached_genai_client(key) or genai.Client(api_key=key)
                cfg_kwargs: Dict[str, Any] = {
                    "system_instruction": system_instruction,
                }
                if not is_gemini4:
                    cfg_kwargs["temperature"] = temperature
                if effective_max_tokens is not None and not is_gemini4:
                    cfg_kwargs["max_output_tokens"] = effective_max_tokens
                if tools is not None:
                    cfg_kwargs["tools"] = tools

                if is_gemini4:
                    # Gemini 4 podporuje thinking_level (nikdy thinking_budget ani temperature)
                    if hasattr(types, "ThinkingConfig") and hasattr(types, "ThinkingLevel"):
                        try:
                            lvl = (
                                types.ThinkingLevel.LOW
                                if fast_mode or persona != "thinker"
                                else types.ThinkingLevel.MEDIUM
                            )
                            cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level=lvl)
                        except Exception:
                            pass
                elif hasattr(types, "ThinkingConfig"):
                    try:
                        budget = (512 if fast_mode else 1536) if persona == "thinker" else 0
                        cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=budget)
                    except Exception:
                        pass

                try:
                    stream = client.models.generate_content_stream(
                        model=model_name,
                        contents=api_contents,
                        config=types.GenerateContentConfig(**cfg_kwargs),
                    )
                except Exception as cfg_err:
                    cfg_err_low = str(cfg_err).lower()
                    if any(tok in cfg_err_low for tok in ("thinking", "unknown", "invalid_argument", "budget", "level", "tool")):
                        cfg_kwargs.pop("thinking_config", None)
                        cfg_kwargs.pop("max_output_tokens", None)
                        if "tool" in cfg_err_low or "search" in cfg_err_low:
                            cfg_kwargs.pop("tools", None)
                        stream = client.models.generate_content_stream(
                            model=model_name,
                            contents=api_contents,
                            config=types.GenerateContentConfig(**cfg_kwargs),
                        )
                    else:
                        raise

                stream_iter = iter(stream)
                try:
                    first_chunk = next(stream_iter)
                except StopIteration:
                    return
                except Exception as first_err:
                    err_str = str(first_err)
                    err_low = err_str.lower()
                    error_log.append(f"Model `{model_name}` (kľúč #{key_idx + 1}): {err_str}")
                    if "429" in err_low or "resource_exhausted" in err_low or "quota" in err_low:
                        continue
                    if "404" in err_low or "not_found" in err_low or "not found" in err_low or "is not supported" in err_low:
                        if model_name not in dead_models:
                            dead_models.add(model_name)
                            st.session_state.vesper_dead_models = list(dead_models)
                        break
                    if "503" in err_low or "unavailable" in err_low or "overloaded" in err_low:
                        if key_idx < len(api_keys) - 1:
                            continue
                        break
                    break

                note: Optional[str] = None
                if model_name != selected_model:
                    note = f"Model `{selected_model}` bol preskočený — odpoveď dodal rýchly model `{model_name}`."
                elif key_idx > 0:
                    note = f"Primárny API kľúč dosiahol limit — Vesper automaticky prepol na kľúč #{key_idx + 1}."

                st.session_state.vesper_preferred_working_model = model_name
                st.session_state.vesper_key_stats["requests"] += 1
                st.session_state.vesper_key_stats["last_model"] = model_name
                if model_idx > 0 or key_idx > 0:
                    st.session_state.vesper_key_stats["fallbacks"] += 1

                yield ("chunk", first_chunk, model_name, note)
                for next_chunk in stream_iter:
                    yield ("chunk", next_chunk, model_name, None)
                return

            except Exception as outer_err:
                err_str = str(outer_err)
                err_low = err_str.lower()
                error_log.append(f"Model `{model_name}` (kľúč #{key_idx + 1}): {err_str}")
                if "429" in err_low or "resource_exhausted" in err_low or "quota" in err_low:
                    continue
                if "404" in err_low or "not_found" in err_low or "not found" in err_low or "is not supported" in err_low:
                    if model_name not in dead_models:
                        dead_models.add(model_name)
                        st.session_state.vesper_dead_models = list(dead_models)
                    break
                if "503" in err_low or "unavailable" in err_low:
                    if key_idx < len(api_keys) - 1:
                        continue
                    break
                break

    summary = "\n".join(f"- {item}" for item in error_log[:6])
    yield ("error", None, selected_model, summary or "Nepodarilo sa spojiť s Gemini API.")


# ==============================================================================
# 10B. GEMINI LIVE HLASOVÝ ENGINE (16kHz VSTUP / 24kHz VÝSTUP & TTS FALLBACK)
# ==============================================================================
def wav_bytes_to_pcm16k(wav_bytes: bytes) -> bytes:
    """Skonvertuje nahratý WAV súbor z mikrofónu na surové 16kHz mono 16-bit PCM pre Gemini Live."""
    if not wav_bytes:
        return b""
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            raw_frames = wf.readframes(wf.getnframes())
    except Exception:
        return wav_bytes

    if not raw_frames:
        return b""

    samples_mono: List[int] = []
    if sampwidth == 2:
        total_ints = len(raw_frames) // 2
        unpacked = struct.unpack(f"<{total_ints}h", raw_frames[: total_ints * 2])
        if n_channels <= 1:
            samples_mono = list(unpacked)
        else:
            for i in range(0, len(unpacked) - n_channels + 1, n_channels):
                samples_mono.append(sum(unpacked[i : i + n_channels]) // n_channels)
    elif sampwidth == 1:
        unpacked = list(raw_frames)
        if n_channels <= 1:
            samples_mono = [(s - 128) * 256 for s in unpacked]
        else:
            for i in range(0, len(unpacked) - n_channels + 1, n_channels):
                avg = sum(unpacked[i : i + n_channels]) / n_channels
                samples_mono.append(int((avg - 128) * 256))
    elif sampwidth == 4:
        total_ints = len(raw_frames) // 4
        unpacked = struct.unpack(f"<{total_ints}i", raw_frames[: total_ints * 4])
        if n_channels <= 1:
            samples_mono = [s >> 16 for s in unpacked]
        else:
            for i in range(0, len(unpacked) - n_channels + 1, n_channels):
                samples_mono.append((sum(unpacked[i : i + n_channels]) // n_channels) >> 16)
    else:
        return raw_frames

    if not samples_mono:
        return b""

    target_rate = 16000
    if framerate != target_rate and framerate > 0:
        out_len = max(1, int(len(samples_mono) * target_rate / framerate))
        ratio = (len(samples_mono) - 1) / max(1, out_len - 1) if out_len > 1 else 0.0
        resampled: List[int] = []
        max_idx = len(samples_mono) - 1
        for i in range(out_len):
            pos = i * ratio
            idx = int(pos)
            frac = pos - idx
            s0 = samples_mono[idx]
            s1 = samples_mono[min(idx + 1, max_idx)]
            val = int(s0 + (s1 - s0) * frac)
            if val > 32767:
                val = 32767
            elif val < -32768:
                val = -32768
            resampled.append(val)
        samples_mono = resampled

    return struct.pack(f"<{len(samples_mono)}h", *samples_mono)


def pcm24k_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = 24000) -> bytes:
    """Zabalí surový 24kHz mono 16-bit PCM výstup z Gemini Live do platného WAV súboru."""
    if not pcm_bytes:
        return b""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _extract_inline_audio_bytes(data_val: Any) -> bytes:
    """Bezpečne extrahuje bajty z inline_data.data (bytes alebo base64 str)."""
    if not data_val:
        return b""
    if isinstance(data_val, (bytes, bytearray)):
        return bytes(data_val)
    if isinstance(data_val, str):
        try:
            return base64.b64decode(data_val)
        except Exception:
            return b""
    return b""


async def _async_gemini_live_exchange(
    api_key: str,
    model_name: str,
    voice_name: str,
    system_instruction: str,
    pcm16k: Optional[bytes] = None,
    text_prompt: Optional[str] = None,
) -> Dict[str, Any]:
    """Vykoná skutočnú obojsmernú Live reláciu cez client.aio.live.connect."""
    client = genai.Client(api_key=api_key)
    live_cfg: Dict[str, Any] = {
        "response_modalities": ["AUDIO"],
        "speech_config": {
            "voice_config": {
                "prebuilt_voice_config": {"voice_name": voice_name},
            }
        },
        "system_instruction": system_instruction,
        "input_audio_transcription": {},
        "output_audio_transcription": {},
    }

    pcm_chunks: List[bytes] = []
    in_transcript_parts: List[str] = []
    out_transcript_parts: List[str] = []
    fallback_text_parts: List[str] = []

    async with client.aio.live.connect(model=model_name, config=live_cfg) as session:
        if pcm16k:
            chunk_size = 8192
            for offset in range(0, len(pcm16k), chunk_size):
                piece = pcm16k[offset : offset + chunk_size]
                try:
                    await session.send_realtime_input(
                        audio=types.Blob(data=piece, mime_type="audio/pcm;rate=16000")
                    )
                except Exception:
                    await session.send_realtime_input(
                        audio={"data": piece, "mime_type": "audio/pcm;rate=16000"}
                    )
            # Krátke ticho + signál ukončenia vstupného prúdu pre okamžitú odpoveď modelu
            silence_tail = b"\x00" * 6400
            try:
                await session.send_realtime_input(
                    audio=types.Blob(data=silence_tail, mime_type="audio/pcm;rate=16000")
                )
                await session.send_realtime_input(audio_stream_end=True)
            except Exception:
                pass
        elif text_prompt:
            try:
                await session.send_realtime_input(text=text_prompt)
            except Exception:
                await session.send_client_content(
                    turns=types.Content(role="user", parts=[types.Part.from_text(text=text_prompt)]),
                    turn_complete=True,
                )

        async def _collect() -> None:
            async for msg in session.receive():
                sc = getattr(msg, "server_content", None)
                if sc is None:
                    continue
                in_tr = getattr(sc, "input_transcription", None)
                if in_tr and getattr(in_tr, "text", None):
                    in_transcript_parts.append(in_tr.text)
                out_tr = getattr(sc, "output_transcription", None)
                if out_tr and getattr(out_tr, "text", None):
                    out_transcript_parts.append(out_tr.text)

                model_turn = getattr(sc, "model_turn", None)
                if model_turn and getattr(model_turn, "parts", None):
                    for part in model_turn.parts:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            raw_audio = _extract_inline_audio_bytes(inline.data)
                            if raw_audio:
                                pcm_chunks.append(raw_audio)
                        p_text = getattr(part, "text", None)
                        if p_text:
                            fallback_text_parts.append(p_text)

                if getattr(sc, "turn_complete", False):
                    break

        await asyncio.wait_for(_collect(), timeout=22.0)

    out_pcm = b"".join(pcm_chunks)
    wav_out = pcm24k_to_wav_bytes(out_pcm, sample_rate=24000) if out_pcm else b""
    in_text = "".join(in_transcript_parts).strip()
    out_text = ("".join(out_transcript_parts) or "".join(fallback_text_parts)).strip()
    return {
        "wav_bytes": wav_out,
        "input_transcript": in_text,
        "output_transcript": out_text,
        "model": model_name,
    }


def _synthesize_tts_wav(api_key: str, text_to_speak: str, voice_name: str) -> bytes:
    """Prevedie textovú odpoveď na prirodzený 24kHz WAV hlas cez gemini-3.8-flash-lite-tts."""
    if not text_to_speak.strip() or not HAS_GENAI or genai is None or types is None:
        return b""
    try:
        client = get_cached_genai_client(api_key) or genai.Client(api_key=api_key)
        res = client.models.generate_content(
            model="gemini-3.8-flash-lite-tts",
            contents=text_to_speak[:1800],
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                    )
                ),
            ),
        )
        cands = getattr(res, "candidates", None) or []
        for cand in cands:
            content = getattr(cand, "content", None)
            for part in (getattr(content, "parts", None) or []):
                inline = getattr(part, "inline_data", None)
                if inline and getattr(inline, "data", None):
                    return _extract_inline_audio_bytes(inline.data)
    except Exception:
        return b""
    return b""


def _run_async_coro(coro: Any) -> Any:
    """Bezpečne spustí async korutínu aj vtedy, keď už vo vlákne beží Streamlit/Tornado event loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(asyncio.run, coro)
        return future.result(timeout=30.0)


def run_vesper_live_turn(
    api_keys: List[str],
    voice_name: str,
    locale: str,
    history_turns: List[Dict[str, Any]],
    raw_wav_bytes: Optional[bytes] = None,
    text_prompt: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Spustí jeden kompletný hlasový obrat v režime Vesper Live:
      1. Primárne skúša skutočný Gemini Live WebSocket (gemini-3.8-live) s 16kHz PCM vstupom a 24kHz audio výstupom.
      2. Ak nie je Live model na danom API kľúči dostupný, plynule prepne na rýchly multimodálny model + Gemini TTS.
    """
    if not HAS_GENAI or genai is None or types is None:
        return {"ok": False, "error": "Chýba balíček `google-genai`."}
    if not api_keys:
        return {"ok": False, "error": "Chýba platný Gemini API kľúč."}

    memory_ctx = build_knowledge_context()
    recent_ctx_lines: List[str] = []
    for item in history_turns[-4:]:
        if item.get("user_text"):
            recent_ctx_lines.append(f"Používateľ: {item['user_text']}")
        if item.get("assistant_text"):
            recent_ctx_lines.append(f"Vesper: {item['assistant_text']}")
    recent_ctx = "\n".join(recent_ctx_lines)

    live_sys = (
        "Voláš sa Vesper a si v živom hlasovom režime (Vesper Live). "
        "Odpovedaj prirodzene, svižne, priateľsky a konverzačne ako v živom rozhovore — krátko a jasne (zvyčajne 1 až 4 vety bez dlhých zoznamov alebo Markdown znakov, pokiaľ používateľ nežiada podrobné vysvetlenie). "
        f"Komunikuj predvolene v {'slovenčine' if locale == 'sk' else 'angličtine'} (prispôsob sa jazyku hlasu používateľa)."
    )
    if memory_ctx:
        live_sys = f"{live_sys}\n\n{memory_ctx}"
    if recent_ctx:
        live_sys = f"{live_sys}\n\nNEDÁVNY KONTEXT HOVORU:\n{recent_ctx}"

    pcm16k = wav_bytes_to_pcm16k(raw_wav_bytes) if raw_wav_bytes else None
    dead_live = set(st.session_state.get("vesper_dead_live_models", []))
    candidate_live = [m for m in LIVE_MODELS if m not in dead_live]
    if not candidate_live:
        candidate_live = list(LIVE_MODELS)

    errors: List[str] = []
    t_start = time.perf_counter()

    # 1. Skutočný Gemini Live WebSocket
    for live_model in candidate_live:
        for key in api_keys:
            try:
                res = _run_async_coro(
                    _async_gemini_live_exchange(
                        api_key=key,
                        model_name=live_model,
                        voice_name=voice_name,
                        system_instruction=live_sys,
                        pcm16k=pcm16k,
                        text_prompt=text_prompt,
                    )
                )
                if res.get("wav_bytes") or res.get("output_transcript"):
                    return {
                        "ok": True,
                        "wav_bytes": res.get("wav_bytes", b""),
                        "user_text": res.get("input_transcript") or (text_prompt or "🎤 Hlasová správa"),
                        "assistant_text": res.get("output_transcript") or "🔊 Hlasová odpoveď prehratá.",
                        "model": res.get("model", live_model),
                        "latency_sec": round(max(0.1, time.perf_counter() - t_start), 2),
                        "transport": "gemini-live",
                    }
            except Exception as exc:
                err_s = str(exc)
                err_l = err_s.lower()
                errors.append(f"{live_model}: {err_s}")
                if "429" in err_l or "quota" in err_l or "resource_exhausted" in err_l:
                    continue
                if "404" in err_l or "not_found" in err_l or "not found" in err_l or "is not supported" in err_l:
                    if live_model not in dead_live:
                        dead_live.add(live_model)
                        st.session_state.vesper_dead_live_models = list(dead_live)
                    break
                break

    # 2. Rýchly hybridný fallback (multimodálne porozumenie + Gemini TTS WAV)
    hybrid_models = ["gemini-3.1-flash-lite", "gemini-4-hydrogen", "gemini-2.5-flash"]
    for m_name in hybrid_models:
        for key in api_keys:
            try:
                client = get_cached_genai_client(key) or genai.Client(api_key=key)
                parts: List[Any] = []
                user_spoken_label = text_prompt or ("🎤 Hlasová správa" if locale == "sk" else "🎤 Voice message")
                if raw_wav_bytes:
                    parts.append(types.Part.from_bytes(data=raw_wav_bytes, mime_type="audio/wav"))
                    parts.append(
                        types.Part.from_text(
                            text="Vypočuj si túto hlasovú správu a odpovedz na ňu prirodzene ako v živom hovore."
                            if locale == "sk"
                            else "Listen to this voice message and reply naturally as in a live conversation."
                        )
                    )
                elif text_prompt:
                    parts.append(types.Part.from_text(text=text_prompt))

                cfg_kw: Dict[str, Any] = {
                    "system_instruction": live_sys,
                    "max_output_tokens": 500,
                }
                if hasattr(types, "ThinkingConfig") and m_name != "gemini-4-hydrogen":
                    cfg_kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0)

                resp = client.models.generate_content(
                    model=m_name,
                    contents=[types.Content(role="user", parts=parts)],
                    config=types.GenerateContentConfig(**cfg_kw),
                )
                reply_txt = (getattr(resp, "text", None) or "").strip()
                if not reply_txt:
                    continue

                tts_wav = _synthesize_tts_wav(key, reply_txt, voice_name)
                return {
                    "ok": True,
                    "wav_bytes": tts_wav,
                    "user_text": user_spoken_label,
                    "assistant_text": reply_txt,
                    "model": m_name,
                    "latency_sec": round(max(0.1, time.perf_counter() - t_start), 2),
                    "transport": "hybrid-tts" if tts_wav else "hybrid-text",
                }
            except Exception as exc:
                err_s = str(exc)
                errors.append(f"{m_name}: {err_s}")
                if "429" in err_s.lower() or "quota" in err_s.lower():
                    continue
                break

    return {
        "ok": False,
        "error": "\n".join(f"- {e}" for e in errors[:5]) or "Nepodarilo sa spustiť Vesper Live.",
    }


# ==============================================================================
# 11. VYKRESĽOVANIE ŠTÚDIA ARTEFAKTOV (LIVE HTML / SVG / CSV / JSON / KÓD)
# ==============================================================================
def build_sandbox_html(kind: str, code_str: str, theme: str) -> str:
    """Zabalí HTML alebo SVG artefakt do bezpečného responzívneho dokumentu."""
    bg = "#0B0D10" if theme == "dark" else "#FAF9F6"
    fg = "#F4F4F5" if theme == "dark" else "#1C1917"

    if kind == "svg":
        return (
            "<!DOCTYPE html><html><head><meta charset='UTF-8' />"
            f"<style>*{{box-sizing:border-box;margin:0;padding:0;}}body{{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;background:{bg};}}svg{{max-width:100%;height:auto;}}</style>"
            f"</head><body>{code_str}</body></html>"
        )

    low = code_str.lower()
    if "<!doctype html>" in low or "<html" in low:
        return code_str

    return (
        "<!DOCTYPE html><html><head><meta charset='UTF-8' />"
        "<meta name='viewport' content='width=device-width,initial-scale=1.0' />"
        f"<style>*{{box-sizing:border-box;}}body{{margin:0;padding:20px;background:{bg};color:{fg};font-family:system-ui,-apple-system,sans-serif;}}</style>"
        f"</head><body>{code_str}</body></html>"
    )


def render_artifact_studio(column_container: Any, thread: Dict[str, Any], locale: str, theme: str) -> None:
    """Vykreslí pravý rozdelený panel Štúdia Artefaktov so živým editorom a exportom."""
    t = I18N[locale]
    artifacts = collect_thread_artifacts(thread)

    with column_container:
        st.markdown(
            f"""
            <div class="vesper-card" style="margin-bottom: 12px;">
                <div style="display:flex; align-items:center; justify-content:space-between;">
                    <span class="vesper-display" style="font-size:1rem; font-weight:700;">{t['studio_title']}</span>
                    <span class="font-mono" style="font-size:0.75rem; color:var(--v-text-sec);">{len(artifacts)} artefaktov</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if not artifacts:
            st.info(
                "V tomto rozhovore zatiaľ nie je žiadny blok kódu, HTML, SVG ani CSV dát. "
                "Skúste napísať napríklad `/ui kalkulačka hypotéky` alebo `/svg schéma dát`."
                if locale == "sk"
                else "No HTML, SVG, CSV, or code artifacts detected yet. Try `/ui loan calculator`."
            )
            return

        # Prepínač verzií artefaktov
        current_idx = st.session_state.get("vesper_active_artifact_idx", len(artifacts) - 1)
        if current_idx < 0 or current_idx >= len(artifacts):
            current_idx = len(artifacts) - 1
            st.session_state.vesper_active_artifact_idx = current_idx

        if len(artifacts) > 1:
            options = [f"{i + 1}. {a['title']} ({a['language']})" for i, a in enumerate(artifacts)]
            chosen_label = st.selectbox(
                "Verzia artefaktu" if locale == "sk" else "Artifact version",
                options=options,
                index=current_idx,
                key="studio_artifact_selector",
            )
            current_idx = options.index(chosen_label)
            st.session_state.vesper_active_artifact_idx = current_idx

        art = artifacts[current_idx]
        art_key = art["id"]
        kind = art["kind"]

        # Živý stav editovaného kódu v Štúdiu
        editor_state_key = f"studio_edit_{art_key}"
        if editor_state_key not in st.session_state:
            st.session_state[editor_state_key] = art["code"]

        current_code = st.session_state[editor_state_key]
        lines_cnt = len(current_code.splitlines())

        st.caption(f"{art['language'].upper()} · {lines_cnt} riadkov · {len(current_code)} znakov")

        # Podľa typu artefaktu zostavíme vhodné záložky
        if kind in ("html", "svg"):
            tab_preview, tab_editor = st.tabs([t["studio_preview"], t["studio_editor"]])
            with tab_preview:
                html_doc = build_sandbox_html(kind, current_code, theme)
                components.html(html_doc, height=540, scrolling=True)
            with tab_editor:
                updated_code = st.text_area(
                    "Editor",
                    value=current_code,
                    height=440,
                    key=f"ta_{art_key}",
                    label_visibility="collapsed",
                )
                st.session_state[editor_state_key] = updated_code

        elif kind == "csv":
            tab_table, tab_editor = st.tabs([t["studio_data"], t["studio_editor"]])
            with tab_table:
                headers, rows = parse_csv_to_rows(current_code)
                if rows and HAS_PANDAS and pd is not None:
                    df = pd.DataFrame(rows)
                    st.dataframe(df, use_container_width=True, height=400)
                    st.caption(f"Počet riadkov: {len(df)} · Stĺpce: {len(df.columns)}")
                elif rows:
                    st.table(rows)
                else:
                    st.code(current_code, language="csv")
            with tab_editor:
                updated_code = st.text_area(
                    "CSV Editor",
                    value=current_code,
                    height=400,
                    key=f"ta_csv_{art_key}",
                    label_visibility="collapsed",
                )
                st.session_state[editor_state_key] = updated_code

        elif kind == "json":
            tab_tree, tab_editor = st.tabs([t["studio_data"], t["studio_editor"]])
            with tab_tree:
                parsed_json = parse_json_safely(current_code)
                if parsed_json is not None:
                    st.json(parsed_json)
                else:
                    st.warning("JSON obsahuje syntaktickú chybu — skontrolujte ho v editore.")
                    st.code(current_code, language="json")
            with tab_editor:
                updated_code = st.text_area(
                    "JSON Editor",
                    value=current_code,
                    height=400,
                    key=f"ta_json_{art_key}",
                    label_visibility="collapsed",
                )
                st.session_state[editor_state_key] = updated_code

        else:
            tab_code, tab_editor = st.tabs([art["language"].upper(), t["studio_editor"]])
            with tab_code:
                st.code(current_code, language=art["language"] or "text")
            with tab_editor:
                updated_code = st.text_area(
                    "Code Editor",
                    value=current_code,
                    height=440,
                    key=f"ta_code_{art_key}",
                    label_visibility="collapsed",
                )
                st.session_state[editor_state_key] = updated_code

        # Akčná lišta pod štúdiom (Obnoviť / Stiahnuť)
        col_dl, col_reset = st.columns([2, 1])
        ext = file_extension_for_lang(art["language"])
        with col_dl:
            st.download_button(
                label=f"{t['download_code']} (.{ext})",
                data=st.session_state[editor_state_key],
                file_name=f"vesper_artifact_{current_idx + 1}.{ext}",
                mime="text/plain",
                use_container_width=True,
                key=f"dl_{art_key}",
            )
        with col_reset:
            if st.session_state[editor_state_key] != art["code"]:
                if st.button("Obnoviť" if locale == "sk" else "Revert", use_container_width=True, key=f"rev_{art_key}"):
                    st.session_state[editor_state_key] = art["code"]
                    st.rerun()


# ==============================================================================
# 12. BOČNÝ PANEL (SIDEBAR): HISTÓRIA, FILTRE, MODEL, VZHĽAD A PRÍLOHY
# ==============================================================================
def render_sidebar(locale: str) -> Optional[Any]:
    """Vykreslí bočný panel a vráti prípadne priložený súbor."""
    t = I18N[locale]
    prefs = st.session_state.vesper_prefs
    threads = st.session_state.vesper_threads
    active_id = st.session_state.vesper_active_thread
    current_thread = threads.get(active_id)

    with st.sidebar:
        # Logo a názov Vesper
        st.markdown(
            f"""
            <div style="display:flex; align-items:center; gap:10px; padding: 4px 0 12px 0;">
                <svg width="26" height="26" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <path d="M12 2.5L20.5 7.5V16.5L12 21.5L3.5 16.5V7.5L12 2.5Z" stroke="var(--v-accent-text)" stroke-width="1.8"/>
                    <path d="M8.5 9.25L12 16L15.5 9.25" stroke="var(--v-accent-text)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                <div>
                    <div class="vesper-display" style="font-size:1.25rem; font-weight:700; line-height:1.1;">{APP_NAME}</div>
                    <div style="font-size:0.72rem; color:var(--v-text-sec);">Workspace · Studio</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Tlačidlo nového rozhovoru
        if st.button(f"+ {t['new_chat']}", type="primary", use_container_width=True, key="btn_new_thread"):
            default_persona = current_thread.get("persona", "architect") if current_thread else "architect"
            create_new_thread(default_persona, locale=locale)
            st.rerun()

        st.markdown("---")

        # Vyhľadávanie a filter priečinkov
        search_q = st.text_input(
            t["search_placeholder"],
            placeholder=t["search_placeholder"],
            label_visibility="collapsed",
            key="sidebar_search",
        )

        folder_options = {
            "all": t["all_threads"],
            "pinned": t["pinned_threads"],
            "engineering": t["engineering_threads"],
            "analysis": t["analysis_threads"],
            "writing": t["writing_threads"],
        }
        chosen_folder = st.selectbox(
            "Filter",
            options=list(folder_options.keys()),
            format_func=lambda k: folder_options[k],
            label_visibility="collapsed",
            key="sidebar_folder_filter",
        )

        # Zoznam rozhovorov zoradený podľa pripnutia a času
        sorted_threads = sorted(
            threads.values(),
            key=lambda item: (1 if item.get("pinned") else 0, item.get("updated_at", 0)),
            reverse=True,
        )

        q_low = search_q.strip().lower()
        filtered_threads: List[Dict[str, Any]] = []
        for item in sorted_threads:
            if chosen_folder == "pinned" and not item.get("pinned"):
                continue
            if chosen_folder not in ("all", "pinned") and item.get("folder") != chosen_folder:
                continue
            if q_low:
                in_title = q_low in item.get("title", "").lower()
                in_msgs = any(q_low in m.get("content", "").lower() for m in item.get("messages", []))
                if not (in_title or in_msgs):
                    continue
            filtered_threads.append(item)

        # Zobrazenie vlákien
        for item in filtered_threads[:18]:
            tid = item["id"]
            is_active = tid == active_id
            pin_prefix = "★ " if item.get("pinned") else ""
            raw_title = item.get("title", t["new_chat"])
            short_lbl = f"{pin_prefix}{raw_title[:28]}{'...' if len(raw_title) > 28 else ''}"

            c_sel, c_pin, c_del = st.columns([5.2, 1.1, 1.1])
            with c_sel:
                if st.button(
                    short_lbl,
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                    key=f"sel_thread_{tid}",
                ):
                    st.session_state.vesper_active_thread = tid
                    st.session_state.vesper_active_view = "chat"
                    save_workspace_to_db()
                    st.rerun()
            with c_pin:
                if st.button(
                    "★" if item.get("pinned") else "☆",
                    help="Pripnúť / Odopnúť" if locale == "sk" else "Pin / Unpin",
                    use_container_width=True,
                    key=f"pin_thread_{tid}",
                ):
                    item["pinned"] = not item.get("pinned", False)
                    save_workspace_to_db()
                    st.rerun()
            with c_del:
                if st.button(
                    "×",
                    help="Odstrániť" if locale == "sk" else "Delete",
                    use_container_width=True,
                    key=f"del_thread_{tid}",
                ):
                    if len(threads) > 1:
                        del threads[tid]
                        if active_id == tid:
                            st.session_state.vesper_active_thread = next(iter(threads.keys()))
                        save_workspace_to_db()
                        st.rerun()
                    else:
                        item["messages"] = []
                        item["title"] = t["new_chat"]
                        save_workspace_to_db()
                        st.rerun()

        st.markdown("---")

        # Nastavenia aktuálnej relácie (Persona, Model, Web Search, Prílohy)
        if current_thread:
            persona_keys = list(PERSONAS.keys())
            cur_persona = current_thread.get("persona", "architect")
            if cur_persona not in persona_keys:
                cur_persona = "general"

            new_persona = st.selectbox(
                t["persona_label"],
                options=persona_keys,
                index=persona_keys.index(cur_persona),
                format_func=lambda k: PERSONAS[k]["label_sk" if locale == "sk" else "label_en"],
                key=f"persona_sel_{active_id}",
            )
            if new_persona != cur_persona:
                current_thread["persona"] = new_persona
                current_thread["folder"] = PERSONAS[new_persona]["folder"]
                save_workspace_to_db()

            model_ids = [m["id"] for m in SUPPORTED_MODELS]
            cur_model = prefs.get("model", DEFAULT_MODEL)
            if cur_model not in model_ids:
                cur_model = DEFAULT_MODEL

            new_model = st.selectbox(
                t["model_label"],
                options=model_ids,
                index=model_ids.index(cur_model),
                format_func=lambda m_id: next(
                    (m["label"] for m in SUPPORTED_MODELS if m["id"] == m_id), m_id
                ),
                key="sidebar_model_sel",
            )
            model_changed = new_model != prefs.get("model")
            if model_changed:
                st.session_state.vesper_preferred_working_model = None
            prefs["model"] = new_model

            old_fast = bool(prefs.get("fast_mode", True))
            fast_on = st.toggle(
                t["fast_mode"],
                value=old_fast,
                help=t["fast_mode_help"],
                key="fast_mode_toggle",
            )
            prefs["fast_mode"] = fast_on

            old_web = bool(current_thread.get("web_search", False))
            web_on = st.toggle(
                t["web_search"],
                value=old_web,
                key=f"web_toggle_{active_id}",
            )
            current_thread["web_search"] = web_on

            old_auto_st = bool(prefs.get("auto_studio", True))
            auto_st = st.toggle(
                t["auto_studio"],
                value=old_auto_st,
                key="auto_studio_toggle",
            )
            prefs["auto_studio"] = auto_st

            if model_changed or fast_on != old_fast or web_on != old_web or auto_st != old_auto_st:
                save_workspace_to_db()

        # Nahrávanie príloh
        uploaded_file = st.file_uploader(
            t["attach_label"],
            type=["png", "jpg", "jpeg", "webp", "pdf", "txt", "md", "py", "ts", "tsx", "js", "csv", "json", "sql", "html"],
            key="vesper_file_uploader",
        )

        st.markdown("---")

        # Vzhľad a jazyk
        c_theme, c_lang = st.columns([1.4, 1.0])
        with c_theme:
            is_dark = prefs.get("theme", "dark") == "dark"
            lbl = t["theme_toggle_light"] if is_dark else t["theme_toggle_dark"]
            if st.button(lbl, use_container_width=True, key="btn_toggle_theme"):
                prefs["theme"] = "light" if is_dark else "dark"
                save_workspace_to_db()
                st.rerun()
        with c_lang:
            next_loc = "EN" if locale == "sk" else "SK"
            if st.button(f"Jazyk: {next_loc}", use_container_width=True, key="btn_toggle_locale"):
                prefs["locale"] = "en" if locale == "sk" else "sk"
                save_workspace_to_db()
                st.rerun()

        # Premenovanie aktívneho vlákna, Profil priestoru a API kľúč
        if current_thread:
            with st.expander("Premenovať / Priestor / API" if locale == "sk" else "Rename / Profile / API"):
                new_t_title = st.text_input(
                    "Názov rozhovoru" if locale == "sk" else "Thread title",
                    value=current_thread.get("title", ""),
                    key=f"rename_inp_{active_id}",
                )
                if new_t_title.strip() and new_t_title.strip() != current_thread.get("title"):
                    current_thread["title"] = new_t_title.strip()
                    save_workspace_to_db()

                cur_ws = get_active_workspace_id()
                ws_input = st.text_input(
                    "ID priestoru (automatické ukladanie)" if locale == "sk" else "Workspace ID (auto-saved)",
                    value=cur_ws,
                    help="Pod týmto názvom Vesper ukladá vaše rozhovory na serveri." if locale == "sk" else "Vesper auto-saves threads under this workspace ID.",
                    key="sidebar_ws_id_input",
                )
                if st.button("Prepnúť priestor" if locale == "sk" else "Switch workspace", use_container_width=True, key="btn_switch_ws"):
                    target_ws = _sanitize_workspace_id(ws_input)
                    if target_ws != cur_ws:
                        st.session_state["vesper_workspace_id"] = target_ws
                        st.session_state["vesper_db_hydrated"] = False
                        for clear_k in ("vesper_threads", "vesper_knowledge", "vesper_prefs", "vesper_active_thread", "vesper_last_saved_at"):
                            st.session_state.pop(clear_k, None)
                        _write_query_workspace_id(target_ws)
                        init_workspace_state()
                        st.rerun()

                diag = inspect_secrets_diagnostics()
                st.caption(
                    f"Aktívne kľúče: {diag['total_keys']} ({', '.join(diag['masked_keys']) or 'žiadny'})"
                )
                manual_k = st.text_input(
                    "Vlastný Gemini API kľúč (voliteľné):",
                    type="password",
                    placeholder="AIzaSy...",
                    key="sidebar_manual_api_key",
                )
                if manual_k.strip():
                    st.session_state["session_api_key"] = manual_k.strip()

    return uploaded_file


# ==============================================================================
# 13. POHĽAD KNIŽNICE PROMPTOV A PAMÄTE PROJEKTOV
# ==============================================================================
def render_prompt_library_view(locale: str) -> None:
    """Vykreslí vyhľadávateľnú galériu 24 odborných šablón promptov."""
    t = I18N[locale]
    st.markdown(f"## {t['tab_prompts']}")
    st.caption(
        "Vyberte si šablónu, prípadne upravte premenné v hranatých zátvorkách `[...]` a spustite ju jedným kliknutím."
        if locale == "sk"
        else "Pick a template, customize bracketed placeholders `[...]`, and launch with one click."
    )

    c_search, c_cat = st.columns([2, 1])
    with c_search:
        q = st.text_input(
            "Hľadať v šablónach" if locale == "sk" else "Filter templates",
            placeholder="Napr. SQL, SVG, cash-flow, audit...",
            label_visibility="collapsed",
            key="pl_search",
        )
    with c_cat:
        categories = ["Všetky"] + sorted(list({p["category"] for p in PROMPT_LIBRARY}))
        cat = st.selectbox(
            "Kategória",
            options=categories,
            label_visibility="collapsed",
            key="pl_cat",
        )

    q_low = q.strip().lower()
    filtered = [
        p
        for p in PROMPT_LIBRARY
        if (cat == "Všetky" or p["category"] == cat)
        and (
            not q_low
            or q_low in p["title_sk"].lower()
            or q_low in p["title_en"].lower()
            or q_low in p["desc_sk"].lower()
            or q_low in p["prompt_sk"].lower()
        )
    ]

    if not filtered:
        st.info("Žiadna šablóna nezodpovedá hľadaniu." if locale == "sk" else "No matching templates.")
        return

    cols = st.columns(2)
    for idx, item in enumerate(filtered):
        title = item["title_sk" if locale == "sk" else "title_en"]
        desc = item["desc_sk" if locale == "sk" else "desc_en"]
        body = item["prompt_sk" if locale == "sk" else "prompt_en"]
        p_label = PERSONAS[item["persona"]]["label_sk" if locale == "sk" else "label_en"]

        with cols[idx % 2]:
            st.markdown(
                f"""
                <div class="vesper-card" style="margin-bottom:10px;">
                    <div style="font-size:0.95rem; font-weight:700; margin-bottom:4px;">{title}</div>
                    <div style="font-size:0.82rem; color:var(--v-text-sec); margin-bottom:8px; line-height:1.5;">{desc}</div>
                    <div class="font-mono" style="font-size:0.74rem; color:var(--v-accent-text);">{item['category']} · {p_label}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.expander("Upraviť a spustiť" if locale == "sk" else "Customize & Run"):
                edited = st.text_area(
                    "Text šablóny",
                    value=body,
                    height=110,
                    key=f"tpl_edit_{item['id']}",
                    label_visibility="collapsed",
                )
                if st.button(
                    "Spustiť v novom rozhovore" if locale == "sk" else "Run in new thread",
                    type="primary",
                    use_container_width=True,
                    key=f"tpl_run_{item['id']}",
                ):
                    create_new_thread(item["persona"], locale=locale)
                    st.session_state.auto_prompt = edited
                    st.session_state.vesper_active_view = "chat"
                    st.rerun()


def render_memory_and_data_view(locale: str) -> None:
    """Vykreslí správu Projektovej Pamäte, profilu, štatistík a JSON zálohovania."""
    t = I18N[locale]
    prefs = st.session_state.vesper_prefs
    threads = st.session_state.vesper_threads
    knowledge = st.session_state.vesper_knowledge

    # Súhrnné metriky
    total_msgs = sum(len(th.get("messages", [])) for th in threads.values())
    total_arts = sum(len(collect_thread_artifacts(th)) for th in threads.values())
    active_rules = sum(1 for k in knowledge if k.get("enabled", True))

    m1, m2, m3, m4 = st.columns(4)
    metrics_data = [
        (m1, len(threads), t["stats_threads"]),
        (m2, total_msgs, t["stats_messages"]),
        (m3, total_arts, t["stats_artifacts"]),
        (m4, active_rules, t["stats_memory"]),
    ]
    for col, val, label in metrics_data:
        with col:
            st.markdown(
                f"""
                <div class="vesper-metric-box">
                    <div class="vesper-metric-value">{val}</div>
                    <div class="vesper-metric-label">{label}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:18px;'></div>", unsafe_allow_html=True)
    col_left, col_right = st.columns([1.25, 1.0])

    # Ľavý stĺpec: Projektová Pamäť
    with col_left:
        st.markdown(f"### {t['memory_title']}")
        st.caption(t["memory_desc"])

        with st.form("form_add_knowledge", clear_on_submit=True):
            c_t, c_c = st.columns([2, 1])
            with c_t:
                rule_title = st.text_input(
                    "Názov pravidla" if locale == "sk" else "Rule title",
                    placeholder="Napr. Databázová konvencia",
                )
            with c_c:
                rule_cat = st.selectbox(
                    "Kategória",
                    options=["Architektúra", "Štýl", "Kontext", "Fakty"],
                )
            rule_body = st.text_area(
                "Obsah pravidla" if locale == "sk" else "Rule content",
                placeholder="Všetky SQL tabuľky používajú snake_case a UUID primárne kľúče...",
                height=80,
            )
            submitted = st.form_submit_button(
                "Pridať do pamäte" if locale == "sk" else "Add rule",
                type="primary",
            )
            if submitted and rule_title.strip() and rule_body.strip():
                knowledge.insert(
                    0,
                    {
                        "id": f"kn_{int(time.time() * 1000)}",
                        "title": rule_title.strip(),
                        "category": rule_cat,
                        "content": rule_body.strip(),
                        "enabled": True,
                    },
                )
                save_workspace_to_db()
                st.rerun()

        for k_idx, item in enumerate(knowledge):
            kid = item["id"]
            st.markdown(
                f"""
                <div class="vesper-card" style="margin-bottom:8px;">
                    <div style="font-size:0.88rem; font-weight:700;">{item['title']} <span class="font-mono" style="font-size:0.75rem; color:var(--v-accent-text);">· {item['category']}</span></div>
                    <div style="font-size:0.82rem; color:var(--v-text-sec); margin-top:4px;">{item['content']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            b_en, b_del = st.columns([3, 1])
            with b_en:
                prev_en = bool(item.get("enabled", True))
                toggled = st.checkbox(
                    "Aktívne" if locale == "sk" else "Enabled",
                    value=prev_en,
                    key=f"kn_chk_{kid}_{k_idx}",
                )
                item["enabled"] = toggled
                if toggled != prev_en:
                    save_workspace_to_db()
            with b_del:
                if st.button("Zmazať" if locale == "sk" else "Delete", key=f"kn_del_{kid}_{k_idx}", use_container_width=True):
                    knowledge.pop(k_idx)
                    save_workspace_to_db()
                    st.rerun()

    # Pravý stĺpec: Osobné nastavenia + Trvalé ukladanie + Záloha & Obnova
    with col_right:
        st.markdown("### Osobné nastavenia modelu" if locale == "sk" else "### Personal Model Settings")
        old_un = prefs.get("user_name", "")
        old_ur = prefs.get("user_role", "")
        old_ci = prefs.get("custom_instructions", "")
        old_temp = float(prefs.get("temperature", 0.55))

        prefs["user_name"] = st.text_input(
            "Vaše meno (voliteľné)" if locale == "sk" else "Your name (optional)",
            value=old_un,
            key="pref_user_name",
        )
        prefs["user_role"] = st.text_input(
            "Vaša rola / odbor" if locale == "sk" else "Your role / domain",
            value=old_ur,
            placeholder="Napr. Full-Stack vývojár / Analytik",
            key="pref_user_role",
        )
        prefs["custom_instructions"] = st.text_area(
            "Trvalé inštrukcie pre odpovede" if locale == "sk" else "Custom instructions",
            value=old_ci,
            height=90,
            key="pref_custom_instr",
        )
        prefs["temperature"] = st.slider(
            "Kreativita (Temperature)" if locale == "sk" else "Temperature",
            min_value=0.0,
            max_value=1.0,
            value=old_temp,
            step=0.05,
            key="pref_temp_slider",
        )
        if (
            prefs["user_name"] != old_un
            or prefs["user_role"] != old_ur
            or prefs["custom_instructions"] != old_ci
            or float(prefs["temperature"]) != old_temp
        ):
            save_workspace_to_db()

        st.markdown("---")
        st.markdown("### Automatické ukladanie histórie" if locale == "sk" else "### Automatic Conversation Persistence")
        saved_at = st.session_state.get("vesper_last_saved_at")
        saved_lbl = (
            format_relative_time(float(saved_at), locale)
            if saved_at
            else ("Aktívne (pri ďalšej správe)" if locale == "sk" else "Ready (saves on next edit)")
        )
        st.caption(
            f"Priestor `{get_active_workspace_id()}` · Posledné uloženie: **{saved_lbl}**. "
            "Rozhovory sa automaticky obnovia aj po zatvorení prehliadača alebo obnovení stránky (F5). "
            "Pri reštarte celého servera na Streamlit Cloud odporúčame stiahnuť JSON zálohu nižšie."
            if locale == "sk"
            else f"Workspace `{get_active_workspace_id()}` · Last saved: **{saved_lbl}**. "
            "Conversations reload automatically after closing or refreshing the browser."
        )
        if st.button("Vymazať históriu na serveri" if locale == "sk" else "Clear saved server history", key="btn_clear_server_db"):
            clear_workspace_in_db()
            st.session_state.vesper_threads = _default_threads()
            st.session_state.vesper_active_thread = "thread_welcome"
            st.session_state.pop("vesper_last_saved_at", None)
            st.rerun()

        st.markdown("---")
        st.markdown(f"### {t['backup_title']}")
        backup_str = build_workspace_backup_json()
        st.download_button(
            label="Stiahnuť kompletnú zálohu (.json)" if locale == "sk" else "Download full backup (.json)",
            data=backup_str,
            file_name=f"vesper_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
            mime="application/json",
            use_container_width=True,
        )

        uploaded_backup = st.file_uploader(
            "Obnoviť zo zálohy (.json)" if locale == "sk" else "Restore from backup (.json)",
            type=["json"],
            key="backup_restore_uploader",
        )
        if uploaded_backup is not None:
            raw_txt = uploaded_backup.getvalue().decode("utf-8", errors="ignore")
            if st.button("Aplikovať zálohu" if locale == "sk" else "Apply backup", type="primary", use_container_width=True):
                ok, msg = restore_workspace_from_json(raw_txt)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)


# ==============================================================================
# 14. HLAVNÝ PRACOVNÝ PRIESTOR (KONVERZÁCIA + SPLIT-SCREEN ŠTÚDIO)
# ==============================================================================
def render_top_navigation(locale: str, active_thread: Dict[str, Any]) -> None:
    """Vykreslí čistú hornú lištu na prepínanie pohľadov, Live hlasu, export a Štúdio Artefaktov."""
    t = I18N[locale]
    active_view = st.session_state.vesper_active_view
    artifacts = collect_thread_artifacts(active_thread)

    c_nav1, c_nav_live, c_nav2, c_nav3, c_spacer, c_exp, c_studio = st.columns([1.15, 0.95, 1.25, 1.15, 0.9, 0.95, 1.25])
    with c_nav1:
        if st.button(
            t["tab_chat"],
            type="primary" if active_view == "chat" else "secondary",
            use_container_width=True,
            key="nav_chat",
        ):
            st.session_state.vesper_active_view = "chat"
            st.rerun()
    with c_nav_live:
        if st.button(
            f"🎙 {t['tab_live']}",
            type="primary" if active_view == "live" else "secondary",
            use_container_width=True,
            key="nav_live",
        ):
            st.session_state.vesper_active_view = "live"
            st.rerun()
    with c_nav2:
        if st.button(
            t["tab_prompts"],
            type="primary" if active_view == "prompts" else "secondary",
            use_container_width=True,
            key="nav_prompts",
        ):
            st.session_state.vesper_active_view = "prompts"
            st.rerun()
    with c_nav3:
        if st.button(
            t["tab_memory"],
            type="primary" if active_view == "memory" else "secondary",
            use_container_width=True,
            key="nav_memory",
        ):
            st.session_state.vesper_active_view = "memory"
            st.rerun()
    with c_exp:
        if active_thread.get("messages"):
            md_export = export_thread_markdown(active_thread)
            st.download_button(
                label=t["export_md"],
                data=md_export,
                file_name="vesper_konverzacia.md",
                mime="text/markdown",
                use_container_width=True,
                key="btn_export_thread_md",
            )
    with c_studio:
        if active_view == "chat" and (active_thread.get("messages") or artifacts):
            is_open = st.session_state.vesper_show_studio
            studio_lbl = (
                t["hide_studio"]
                if is_open
                else f"{t['show_studio']} ({len(artifacts)})"
            )
            if st.button(
                studio_lbl,
                type="primary" if is_open and artifacts else "secondary",
                use_container_width=True,
                key="btn_toggle_studio",
            ):
                st.session_state.vesper_show_studio = not is_open
                st.rerun()

    st.markdown("<hr style='margin: 8px 0 16px 0;'>", unsafe_allow_html=True)


def render_live_voice_orb(state_mode: str, theme: str, locale: str) -> None:
    """Vykreslí čistú interaktívnu zvukovú sféru Vesper Live (bez externých závislostí)."""
    is_dark = theme == "dark"
    bg = "#0B0D10" if is_dark else "#FAF9F6"
    fg = "#F4F4F5" if is_dark else "#1C1917"
    sub = "#A1A1AA" if is_dark else "#57534E"
    if state_mode == "speaking":
        status_txt = "Vesper hovorí..." if locale == "sk" else "Vesper speaking..."
        pulse_speed = "1.2s"
        ring_alpha = "0.45"
    elif state_mode == "listening":
        status_txt = "Spracúvam hlas..." if locale == "sk" else "Processing voice..."
        pulse_speed = "1.6s"
        ring_alpha = "0.38"
    else:
        status_txt = "Pripravený na rozhovor" if locale == "sk" else "Ready to talk"
        pulse_speed = "3.4s"
        ring_alpha = "0.22"

    html_orb = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="UTF-8" />
      <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
          background: {bg};
          color: {fg};
          font-family: -apple-system, BlinkMacSystemFont, 'Plus Jakarta Sans', sans-serif;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          min-height: 230px;
          overflow: hidden;
        }}
        .orb-stage {{
          position: relative;
          width: 150px;
          height: 150px;
          display: flex;
          align-items: center;
          justify-content: center;
        }}
        .ring {{
          position: absolute;
          border-radius: 50%;
          border: 1.5px solid rgba(45, 212, 191, {ring_alpha});
          animation: ripple {pulse_speed} ease-in-out infinite;
        }}
        .ring.r1 {{ width: 148px; height: 148px; animation-delay: 0s; }}
        .ring.r2 {{ width: 122px; height: 122px; animation-delay: 0.45s; }}
        .core {{
          width: 86px;
          height: 86px;
          border-radius: 50%;
          background: radial-gradient(circle at 35% 30%, #5EEAD4 0%, #0F766E 55%, #092E2B 100%);
          box-shadow: 0 0 36px rgba(45, 212, 191, 0.35), inset 0 0 18px rgba(255, 255, 255, 0.2);
          animation: breathe {pulse_speed} ease-in-out infinite;
        }}
        .label {{
          margin-top: 14px;
          font-size: 0.85rem;
          font-weight: 500;
          color: {sub};
          letter-spacing: 0.01em;
        }}
        @keyframes breathe {{
          0%, 100% {{ transform: scale(0.96); }}
          50% {{ transform: scale(1.06); }}
        }}
        @keyframes ripple {{
          0%, 100% {{ transform: scale(0.95); opacity: 0.55; }}
          50% {{ transform: scale(1.08); opacity: 1; }}
        }}
      </style>
    </head>
    <body>
      <div class="orb-stage">
        <div class="ring r1"></div>
        <div class="ring r2"></div>
        <div class="core"></div>
      </div>
      <div class="label">{status_txt}</div>
    </body>
    </html>
    """
    components.html(html_orb, height=240)


def render_live_voice_view(locale: str, theme: str, active_thread: Dict[str, Any]) -> None:
    """Vykreslí plnohodnotný režim Vesper Live pre hlasovú konverzáciu v štýle Gemini Live."""
    prefs = st.session_state.vesper_prefs
    turns: List[Dict[str, Any]] = st.session_state.vesper_live_turns
    available_keys = get_all_gemini_api_keys()

    c_head, c_back = st.columns([4, 1.2])
    with c_head:
        st.markdown(
            "## Vesper Live" if locale == "sk" else "## Vesper Live Voice"
        )
        st.caption(
            "Hlasová konverzácia v reálnom čase cez Gemini Live API (16kHz vstup / 24kHz hlasová odpoveď)."
            if locale == "sk"
            else "Real-time voice conversation powered by Gemini Live API (16kHz input / 24kHz spoken output)."
        )
    with c_back:
        if st.button("← Späť do chatu" if locale == "sk" else "← Back to chat", use_container_width=True, key="live_back_btn"):
            st.session_state.vesper_active_view = "chat"
            st.rerun()

    if not available_keys:
        render_missing_key_banner(locale, "")
        return

    c_left, c_right = st.columns([1.05, 1.25], gap="large")

    with c_left:
        orb_state = "speaking" if turns and turns[-1].get("wav_bytes") else "idle"
        render_live_voice_orb(orb_state, theme=theme, locale=locale)

        voice_ids = [v["id"] for v in LIVE_VOICES]
        cur_voice = prefs.get("live_voice", "Zephyr")
        if cur_voice not in voice_ids:
            cur_voice = "Zephyr"
        old_voice = prefs.get("live_voice", "Zephyr")
        picked_voice = st.selectbox(
            "Hlas Vespera" if locale == "sk" else "Vesper Voice",
            options=voice_ids,
            index=voice_ids.index(cur_voice),
            format_func=lambda vid: next(
                (v["desc_sk" if locale == "sk" else "desc_en"] for v in LIVE_VOICES if v["id"] == vid),
                vid,
            ),
            key="live_voice_selector",
        )
        prefs["live_voice"] = picked_voice

        old_autoplay = bool(prefs.get("live_autoplay", True))
        old_sync = bool(prefs.get("live_sync_thread", True))
        c_opt1, c_opt2 = st.columns(2)
        with c_opt1:
            prefs["live_autoplay"] = st.toggle(
                "Automatické prehratie" if locale == "sk" else "Autoplay voice",
                value=old_autoplay,
                key="live_autoplay_toggle",
            )
        with c_opt2:
            prefs["live_sync_thread"] = st.toggle(
                "Ukladať do chatu" if locale == "sk" else "Save to thread",
                value=old_sync,
                key="live_sync_toggle",
            )
        if (
            picked_voice != old_voice
            or prefs["live_autoplay"] != old_autoplay
            or prefs["live_sync_thread"] != old_sync
        ):
            save_workspace_to_db()

        # Mikrofónový vstup (natívny v Streamlit >= 1.40) + záložný upload audia
        audio_clip = None
        if hasattr(st, "audio_input"):
            audio_clip = st.audio_input(
                "Kliknite na mikrofón, povedzte otázku a zastavte nahrávanie:"
                if locale == "sk"
                else "Tap the microphone, speak your message, and stop recording:",
                key="vesper_live_mic",
            )
        else:
            st.info(
                "Pre priamy mikrofón aktualizujte Streamlit (`streamlit>=1.40.0`). Nižšie môžete nahrať WAV alebo písať."
                if locale == "sk"
                else "Upgrade to Streamlit>=1.40.0 for direct mic capture, or upload WAV / type below."
            )
            audio_clip = st.file_uploader(
                "Nahrať hlasovú správu (.wav)" if locale == "sk" else "Upload voice clip (.wav)",
                type=["wav"],
                key="vesper_live_wav_upload",
            )

    with c_right:
        c_t1, c_t2 = st.columns([3, 1])
        with c_t1:
            st.markdown(
                "### Živý prepis a hlasové odpovede" if locale == "sk" else "### Live Transcript & Audio"
            )
        with c_t2:
            if turns and st.button("Vyčistiť" if locale == "sk" else "Clear", use_container_width=True, key="live_clear_btn"):
                st.session_state.vesper_live_turns = []
                st.rerun()

        if not turns:
            st.info(
                "Stlačte mikrofón vľavo alebo napíšte vetu nižšie — Vesper odpovie prirodzeným hlasom aj textovým prepisom."
                if locale == "sk"
                else "Tap the microphone on the left or type below — Vesper replies with live spoken audio and transcript."
            )
        else:
            newest_idx = len(turns) - 1
            supports_autoplay = "autoplay" in inspect.signature(st.audio).parameters
            for idx, turn in enumerate(turns):
                with st.chat_message("user"):
                    st.markdown(turn.get("user_text", "🎤"))
                with st.chat_message("assistant"):
                    lat = turn.get("latency_sec")
                    lat_badge = f" · {lat:.1f}s" if isinstance(lat, (int, float)) else ""
                    st.caption(f"Vesper Live ({picked_voice} · {turn.get('model', 'live')}{lat_badge})")
                    if turn.get("assistant_text"):
                        st.markdown(turn["assistant_text"])
                    if turn.get("wav_bytes"):
                        audio_kw: Dict[str, Any] = {"format": "audio/wav"}
                        if supports_autoplay:
                            audio_kw["autoplay"] = idx == newest_idx and bool(prefs.get("live_autoplay", True))
                        st.audio(turn["wav_bytes"], **audio_kw)
                    elif idx == newest_idx and turn.get("assistant_text"):
                        # Ak prehliadač nedostal WAV stream, ponúkne sa plynulé lokálne čítanie Web Speech API
                        safe_speak = json.dumps(turn["assistant_text"])
                        lang_code = "sk-SK" if locale == "sk" else "en-US"
                        components.html(
                            f"""<script>
                            try {{
                              if ('speechSynthesis' in window && {str(bool(prefs.get('live_autoplay', True))).lower()}) {{
                                window.speechSynthesis.cancel();
                                const u = new SpeechSynthesisUtterance({safe_speak});
                                u.lang = '{lang_code}';
                                window.speechSynthesis.speak(u);
                              }}
                            }} catch(e) {{}}
                            </script>""",
                            height=0,
                        )

    # Spodné textové pole MIMO st.columns() — Streamlit zakazuje st.chat_input vo vnútri stĺpcov
    live_text_val = st.chat_input(
        "Alebo napíšte správu a Vesper vám odpovie hlasom..."
        if locale == "sk"
        else "Or type a message and Vesper will answer by voice...",
        key="vesper_live_text_input",
    )

    raw_wav: Optional[bytes] = None
    should_run_live = False
    if audio_clip is not None:
        clip_bytes = audio_clip.getvalue()
        clip_hash = hashlib.sha256(clip_bytes).hexdigest() if clip_bytes else ""
        if clip_bytes and clip_hash != st.session_state.get("vesper_last_live_audio_hash"):
            st.session_state.vesper_last_live_audio_hash = clip_hash
            raw_wav = clip_bytes
            should_run_live = True
    elif live_text_val and live_text_val.strip():
        should_run_live = True

    if should_run_live:
        with st.spinner("Vesper počúva a odpovedá..." if locale == "sk" else "Vesper is listening & replying..."):
            result = run_vesper_live_turn(
                api_keys=available_keys,
                voice_name=picked_voice,
                locale=locale,
                history_turns=turns,
                raw_wav_bytes=raw_wav,
                text_prompt=live_text_val.strip() if live_text_val else None,
            )
        if result.get("ok"):
            turn_record = {
                "id": f"live_{int(time.time() * 1000)}",
                "user_text": result.get("user_text", "🎤"),
                "assistant_text": result.get("assistant_text", ""),
                "wav_bytes": result.get("wav_bytes", b""),
                "model": result.get("model", ""),
                "latency_sec": result.get("latency_sec", 0.0),
                "transport": result.get("transport", "gemini-live"),
                "timestamp": time.time(),
            }
            turns.append(turn_record)

            if prefs.get("live_sync_thread", True):
                th_msgs = active_thread.setdefault("messages", [])
                th_msgs.append(
                    {
                        "id": f"lu_{int(time.time() * 1000)}",
                        "role": "user",
                        "content": turn_record["user_text"],
                        "timestamp": time.time(),
                        "persona": active_thread.get("persona", "general"),
                    }
                )
                th_msgs.append(
                    {
                        "id": f"la_{int(time.time() * 1000)}",
                        "role": "assistant",
                        "content": turn_record["assistant_text"],
                        "timestamp": time.time(),
                        "persona": active_thread.get("persona", "general"),
                        "used_model": turn_record["model"],
                        "latency_sec": turn_record["latency_sec"],
                        "sources": [],
                    }
                )
                active_thread["updated_at"] = time.time()
                if active_thread.get("title") in ("Nový rozhovor", "New thread", ""):
                    active_thread["title"] = generate_smart_title(turn_record["user_text"])
                save_workspace_to_db()
            st.rerun()
        else:
            st.error(result.get("error", "Live chyba"))


def render_missing_key_banner(locale: str, pending_prompt: str) -> None:
    """Zobrazí čistý návod na vloženie Gemini API kľúča pri prvom použití bez kľúča."""
    t = I18N[locale]
    diag = inspect_secrets_diagnostics()

    st.markdown(
        f"""
        <div class="vesper-card" style="margin-bottom:14px;">
            <div class="vesper-display" style="font-size:1.05rem; font-weight:700; margin-bottom:6px;">{t['no_key_title']}</div>
            <p style="font-size:0.88rem; color:var(--v-text-sec); margin-bottom:12px;">{t['no_key_desc']}</p>
            <div style="background:var(--v-code-bg); border:1px solid var(--v-border); border-radius:10px; padding:10px 14px; font-family:'JetBrains Mono',monospace; font-size:0.82rem;">
                <div style="color:var(--v-text-muted); font-size:0.74rem; margin-bottom:4px;">Streamlit Cloud -> Settings -> Secrets:</div>
                <span style="color:var(--v-accent-text);">GEMINI_API_KEY = "AIzaSy..."</span>
                <div style="color:var(--v-text-muted); font-size:0.72rem; margin-top:6px;">Detegované sekcie v st.secrets: {diag['secret_sections'] or 'žiadne'}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_in, c_go = st.columns([3.5, 1])
    with c_in:
        quick_key = st.text_input(
            "Zadajte svoj Gemini API kľúč pre túto reláciu:",
            type="password",
            placeholder="AIzaSy...",
            key="inline_quick_api_key",
        )
    with c_go:
        st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
        if st.button("Aktivovať" if locale == "sk" else "Activate", type="primary", use_container_width=True, key="btn_activate_inline"):
            if quick_key.strip():
                st.session_state["session_api_key"] = quick_key.strip()
                st.session_state["auto_prompt"] = pending_prompt
                st.rerun()
            else:
                st.warning("Najprv vložte platný API kľúč.")


def main() -> None:
    """Hlavná vstupná funkcia aplikácie Vesper."""
    prefs = st.session_state.vesper_prefs
    locale = prefs.get("locale", "sk")
    theme = prefs.get("theme", "dark")
    t = I18N[locale]

    inject_vesper_theme_css(theme)
    uploaded_file = render_sidebar(locale)

    threads = st.session_state.vesper_threads
    active_id = st.session_state.vesper_active_thread
    if active_id not in threads:
        active_id = next(iter(threads.keys()))
        st.session_state.vesper_active_thread = active_id
    current_thread = threads[active_id]

    render_top_navigation(locale, current_thread)

    active_view = st.session_state.vesper_active_view
    if active_view == "live":
        render_live_voice_view(locale, theme=theme, active_thread=current_thread)
        return
    if active_view == "prompts":
        render_prompt_library_view(locale)
        return
    if active_view == "memory":
        render_memory_and_data_view(locale)
        return

    # Rozloženie: Konverzácia (vľavo) + voliteľné Štúdio Artefaktov (vpravo)
    thread_artifacts = collect_thread_artifacts(current_thread)
    split_active = st.session_state.vesper_show_studio and len(thread_artifacts) > 0

    if split_active:
        chat_col, studio_col = st.columns([1.15, 0.95], gap="large")
    else:
        chat_col = st.container()
        studio_col = None

    messages = current_thread.get("messages", [])

    def _submit_hero_prompt() -> None:
        val = (st.session_state.get("hero_prompt_input") or "").strip()
        if val:
            st.session_state["auto_prompt"] = val
            st.session_state["hero_prompt_input"] = ""

    hero_uploaded_file = None

    # 1. Vykreslenie uvítacej obrazovky alebo histórie správ
    with chat_col:
        if not messages:
            st.markdown("<div style='height: 18vh;'></div>", unsafe_allow_html=True)
            st.markdown(
                f"<h1 class='vesper-hero-title'>{t['welcome_title']}</h1>",
                unsafe_allow_html=True,
            )

            _, hero_center, _ = st.columns([0.7, 3.6, 0.7])
            with hero_center:
                with st.container(border=True):
                    st.markdown("<span class='vesper-pill-hook' style='display:none;'></span>", unsafe_allow_html=True)
                    c_plus, c_inp, c_mode, c_live, c_send = st.columns([0.65, 5.4, 1.65, 0.72, 0.72])
                    with c_plus:
                        if hasattr(st, "popover"):
                            with st.popover("＋", use_container_width=True):
                                hero_uploaded_file = st.file_uploader(
                                    t["attach_label"],
                                    type=["png", "jpg", "jpeg", "webp", "pdf", "txt", "md", "py", "ts", "tsx", "js", "csv", "json", "sql", "html"],
                                    key="vesper_hero_file_uploader",
                                )
                        else:
                            if st.button("＋", key="hero_attach_fallback", use_container_width=True):
                                st.session_state["hero_show_attach"] = not st.session_state.get("hero_show_attach", False)
                    with c_inp:
                        st.text_input(
                            t["hero_placeholder"],
                            placeholder=t["hero_placeholder"],
                            label_visibility="collapsed",
                            key="hero_prompt_input",
                            on_change=_submit_hero_prompt,
                        )
                    with c_mode:
                        p_keys = list(PERSONAS.keys())
                        cur_p = current_thread.get("persona", "general")
                        if cur_p not in p_keys:
                            cur_p = "general"
                        picked_p = st.selectbox(
                            t["persona_label"],
                            options=p_keys,
                            index=p_keys.index(cur_p),
                            format_func=lambda k: (
                                "Auto"
                                if k == "general"
                                else PERSONAS[k]["label_sk" if locale == "sk" else "label_en"].split()[0]
                            ),
                            label_visibility="collapsed",
                            key=f"hero_persona_sel_{active_id}",
                        )
                        if picked_p != cur_p:
                            current_thread["persona"] = picked_p
                            current_thread["folder"] = PERSONAS[picked_p]["folder"]
                            save_workspace_to_db()
                    with c_live:
                        if st.button(
                            "🎙",
                            key="hero_live_btn",
                            use_container_width=True,
                            help="Spustiť Vesper Live hlasový režim" if locale == "sk" else "Launch Vesper Live voice mode",
                        ):
                            st.session_state.vesper_active_view = "live"
                            st.rerun()
                    with c_send:
                        st.button(
                            "↑",
                            type="primary",
                            key="hero_send_btn",
                            on_click=_submit_hero_prompt,
                            use_container_width=True,
                            help="Odoslať" if locale == "sk" else "Send",
                        )

                if st.session_state.get("hero_show_attach", False) and not hasattr(st, "popover"):
                    hero_uploaded_file = st.file_uploader(
                        t["attach_label"],
                        type=["png", "jpg", "jpeg", "webp", "pdf", "txt", "md", "py", "ts", "tsx", "js", "csv", "json", "sql", "html"],
                        key="vesper_hero_file_uploader",
                    )
        else:
            # Výpis správ vo vlákne
            running_art_offset = 0
            for m_idx, msg in enumerate(messages):
                is_user = msg.get("role") == "user"
                msg_content = msg.get("content", "")
                ts_label = format_relative_time(msg.get("timestamp", time.time()), locale)

                if is_user:
                    with st.chat_message("user"):
                        if msg.get("image_bytes"):
                            st.image(msg["image_bytes"], width=280)
                        if msg.get("file_name") and not msg.get("image_bytes"):
                            st.caption(f"Príloha: {msg['file_name']}")
                        st.markdown(
                            f"<div class='vesper-user-card'>{html_lib.escape(msg_content)}</div>",
                            unsafe_allow_html=True,
                        )
                        st.caption(ts_label)
                else:
                    p_key = msg.get("persona", "general")
                    p_label = PERSONAS.get(p_key, PERSONAS["general"])[
                        "label_sk" if locale == "sk" else "label_en"
                    ]
                    thought_txt, answer_txt = split_thought_and_answer(msg_content)

                    latency_val = msg.get("latency_sec")
                    latency_badge = (
                        f"<span>·</span><span class='font-mono'>{latency_val:.1f}s</span>"
                        if isinstance(latency_val, (int, float))
                        else ""
                    )

                    with st.chat_message("assistant"):
                        st.markdown(
                            f"""
                            <div class="vesper-assistant-meta">
                                <span class="vesper-assistant-brand">{APP_NAME}</span>
                                <span>·</span>
                                <span>{p_label}</span>
                                {latency_badge}
                                <span>·</span>
                                <span class="font-mono">{ts_label}</span>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

                        if thought_txt:
                            with st.expander(t["thinking_label"], expanded=False):
                                st.markdown(f"```text\n{thought_txt}\n```")

                        st.markdown(answer_txt or msg_content)

                        # Citované webové zdroje
                        sources = msg.get("sources") or []
                        if sources:
                            links_html = "".join(
                                f"<a class='vesper-source-link' href='{s.get('url', '#')}' target='_blank' rel='noopener noreferrer'>[{i + 1}] {s.get('title', 'Zdroj')[:34]}</a>"
                                for i, s in enumerate(sources)
                            )
                            st.markdown(
                                f"<div style='margin-top:8px; font-size:0.74rem; color:var(--v-text-sec); font-weight:600;'>{t['sources_title']}</div>{links_html}",
                                unsafe_allow_html=True,
                            )

                        # Ak správa obsahuje artefakty, pridáme tlačidlo na otvorenie v Štúdiu
                        msg_arts = extract_artifacts_from_text(msg_content, msg_id=msg.get("id", f"m{m_idx}"))
                        if msg_arts:
                            art_cols = st.columns(min(len(msg_arts), 3))
                            for local_idx, art_item in enumerate(msg_arts[:3]):
                                global_idx = running_art_offset + local_idx
                                with art_cols[local_idx]:
                                    if st.button(
                                        f"{t['open_studio_btn']}: {art_item['language'].upper()}",
                                        use_container_width=True,
                                        key=f"open_art_{m_idx}_{local_idx}",
                                    ):
                                        st.session_state.vesper_active_artifact_idx = global_idx
                                        st.session_state.vesper_show_studio = True
                                        st.rerun()
                            running_art_offset += len(msg_arts)

                        # Rýchle následné akcie
                        if msg_content.strip():
                            a1, a2, a3, a4 = st.columns(4)
                            with a1:
                                if st.button(t["copy_btn"], use_container_width=True, key=f"cp_{m_idx}"):
                                    k_show = f"show_raw_{m_idx}"
                                    st.session_state[k_show] = not st.session_state.get(k_show, False)
                            with a2:
                                if st.button(t["sum_btn"], use_container_width=True, key=f"sum_{m_idx}"):
                                    st.session_state.auto_prompt = (
                                        "Zhrň svoju predchádzajúcu odpoveď do 3 najdôležitejších bodov."
                                        if locale == "sk"
                                        else "Summarize your previous response in 3 key bullet points."
                                    )
                                    st.rerun()
                            with a3:
                                if st.button(t["simp_btn"], use_container_width=True, key=f"sim_{m_idx}"):
                                    st.session_state.auto_prompt = (
                                        "Vysvetli predchádzajúcu odpoveď ešte jednoduchšie na praktickom príklade."
                                        if locale == "sk"
                                        else "Explain your previous answer more simply using a concrete example."
                                    )
                                    st.rerun()
                            with a4:
                                if st.button(t["quiz_btn"], use_container_width=True, key=f"qz_{m_idx}"):
                                    st.session_state.auto_prompt = (
                                        "Priprav 3 kontrolné otázky k téme, ktorú si práve vysvetlil."
                                        if locale == "sk"
                                        else "Create 3 quick comprehension questions based on what you just explained."
                                    )
                                    st.rerun()

                            if st.session_state.get(f"show_raw_{m_idx}", False):
                                st.code(answer_txt or msg_content, language="markdown")

    # 2. Vykreslenie pravého panela Štúdia Artefaktov
    if split_active and studio_col is not None:
        render_artifact_studio(studio_col, current_thread, locale=locale, theme=theme)

    # 3. Spracovanie nového vstupu používateľa
    chat_val = st.chat_input(t["chat_placeholder"]) if messages else None
    auto_val = st.session_state.pop("auto_prompt", None)
    raw_prompt = chat_val or auto_val
    effective_uploaded_file = hero_uploaded_file or uploaded_file

    if raw_prompt:
        available_keys = get_all_gemini_api_keys()
        if not available_keys:
            with chat_col:
                render_missing_key_banner(locale, raw_prompt)
            st.stop()

        expanded_prompt, target_persona = expand_slash_command(
            raw_prompt,
            current_thread.get("persona", "general"),
        )
        current_thread["persona"] = target_persona
        current_thread["folder"] = PERSONAS.get(target_persona, PERSONAS["general"])["folder"]

        # Spracovanie priloženého súboru
        img_bytes: Optional[bytes] = None
        img_mime: Optional[str] = None
        pdf_bytes: Optional[bytes] = None
        attached_name: Optional[str] = None
        final_user_prompt = expanded_prompt

        if effective_uploaded_file is not None:
            raw_b = effective_uploaded_file.getvalue()
            attached_name = effective_uploaded_file.name
            f_type = effective_uploaded_file.type or ""
            f_low = attached_name.lower()

            if f_type.startswith("image/") or f_low.endswith((".png", ".jpg", ".jpeg", ".webp")):
                img_bytes = raw_b
                img_mime = f_type or "image/png"
            elif f_type == "application/pdf" or f_low.endswith(".pdf"):
                pdf_bytes = raw_b
            else:
                decoded = raw_b.decode("utf-8", errors="ignore")[:25000]
                final_user_prompt = f"{expanded_prompt}\n\n[Priložený súbor: {attached_name}]\n```\n{decoded}\n```"

        user_msg = {
            "id": f"u_{int(time.time() * 1000)}",
            "role": "user",
            "content": final_user_prompt,
            "timestamp": time.time(),
            "persona": target_persona,
            "image_bytes": img_bytes,
            "image_mime": img_mime,
            "pdf_bytes": pdf_bytes,
            "file_name": attached_name,
        }
        messages.append(user_msg)
        current_thread["updated_at"] = time.time()

        # Automatický názov nového vlákna
        if len(messages) <= 2 or current_thread.get("title") in ("Nový rozhovor", "New thread", ""):
            current_thread["title"] = generate_smart_title(expanded_prompt, available_keys)

        save_workspace_to_db()

        with chat_col:
            with st.chat_message("user"):
                if img_bytes:
                    st.image(img_bytes, width=280)
                if attached_name and not img_bytes:
                    st.caption(f"Príloha: {attached_name}")
                st.markdown(f"<div class='vesper-user-card'>{html_lib.escape(final_user_prompt)}</div>", unsafe_allow_html=True)

            with st.chat_message("assistant"):
                placeholder = st.empty()
                accumulated = ""
                sources: List[Dict[str, str]] = []
                fallback_notice: Optional[str] = None
                used_model_name = prefs.get("model", DEFAULT_MODEL)
                is_fast = bool(prefs.get("fast_mode", True))
                web_enabled = bool(current_thread.get("web_search", False))
                t_req_start = time.perf_counter()

                api_contents = build_api_contents(messages, fast_mode=is_fast)
                persona_prompt = PERSONAS.get(target_persona, PERSONAS["general"])["prompt"]
                speed_hint = ""
                if is_fast and target_persona != "thinker":
                    speed_hint = (
                        "RÝCHLOSŤ A STRUČNOSŤ: Odpovedaj priamo k jadru veci, presne a bez zbytočných úvodných fráz "
                        "(bežná odpoveď ideálne do 100–220 slov, ak používateľ výslovne nežiada dlhý kód či detailnú analýzu)."
                    )
                memory_ctx = build_knowledge_context()
                instr_parts = [p for p in (persona_prompt, speed_hint, memory_ctx) if p]
                full_instruction = "\n\n".join(instr_parts)
                temp_val = float(prefs.get("temperature", PERSONAS[target_persona]["temperature"]))

                stream_gen = robust_stream_gemini(
                    api_keys=available_keys,
                    selected_model=prefs.get("model", DEFAULT_MODEL),
                    api_contents=api_contents,
                    system_instruction=full_instruction,
                    web_search=web_enabled,
                    temperature=temp_val,
                    persona=target_persona,
                    fast_mode=is_fast,
                )

                last_paint = 0.0
                got_chunk = False
                first_painted = False

                for ev_type, payload, used_model, info_msg in stream_gen:
                    if ev_type == "chunk":
                        got_chunk = True
                        used_model_name = used_model or used_model_name
                        if info_msg:
                            fallback_notice = info_msg
                        chunk_obj = payload

                        if web_enabled and getattr(chunk_obj, "candidates", None):
                            cand0 = chunk_obj.candidates[0]
                            g_meta = getattr(cand0, "grounding_metadata", None)
                            if g_meta and getattr(g_meta, "grounding_chunks", None):
                                for g_chunk in g_meta.grounding_chunks:
                                    if getattr(g_chunk, "web", None) and g_chunk.web.uri:
                                        sources.append(
                                            {
                                                "title": g_chunk.web.title or "Web Zdroj",
                                                "url": g_chunk.web.uri,
                                            }
                                        )

                        chunk_text = getattr(chunk_obj, "text", None)
                        if chunk_text:
                            accumulated += chunk_text
                            now_t = time.time()
                            if not first_painted or (now_t - last_paint >= 0.08):
                                placeholder.markdown(accumulated + " ▌")
                                last_paint = now_t
                                first_painted = True

                    elif ev_type == "error":
                        placeholder.empty()
                        st.error(
                            f"**Nepodarilo sa získať odpoveď od Gemini API:**\n\n{info_msg}"
                        )
                        if messages and messages[-1]["role"] == "user":
                            messages.pop()
                            save_workspace_to_db()
                        st.stop()

                if got_chunk and accumulated.strip():
                    elapsed_sec = round(max(0.1, time.perf_counter() - t_req_start), 2)
                    placeholder.empty()
                    if fallback_notice:
                        st.info(fallback_notice)

                    # Odstránime duplicitné URL zo zdrojov
                    dedup_sources: List[Dict[str, str]] = []
                    seen_urls = set()
                    for s_item in sources:
                        u = s_item.get("url", "")
                        if u and u not in seen_urls:
                            seen_urls.add(u)
                            dedup_sources.append(s_item)

                    bot_msg = {
                        "id": f"a_{int(time.time() * 1000)}",
                        "role": "assistant",
                        "content": accumulated,
                        "timestamp": time.time(),
                        "persona": target_persona,
                        "used_model": used_model_name,
                        "latency_sec": elapsed_sec,
                        "sources": dedup_sources,
                    }
                    messages.append(bot_msg)
                    current_thread["updated_at"] = time.time()
                    save_workspace_to_db()

                    # Ak pribudol nový artefakt, aktualizujeme index a prípadne otvoríme Štúdio
                    updated_arts = collect_thread_artifacts(current_thread)
                    if updated_arts:
                        st.session_state.vesper_active_artifact_idx = len(updated_arts) - 1
                        new_msg_arts = extract_artifacts_from_text(accumulated)
                        if prefs.get("auto_studio", True) and any(
                            a["kind"] in ("html", "svg", "csv") for a in new_msg_arts
                        ):
                            st.session_state.vesper_show_studio = True

                    st.rerun()


if __name__ == "__main__":
    main()
