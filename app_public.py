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
import unicodedata
import wave
import zipfile
from datetime import datetime
from typing import Any, Dict, Generator, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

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

try:
    from fpdf import FPDF as _FPDF_CLS
    HAS_FPDF = True
except ImportError:
    _FPDF_CLS = None  # type: ignore
    HAS_FPDF = False

try:
    import docx as _py_docx
    HAS_DOCX = True
except ImportError:
    _py_docx = None  # type: ignore
    HAS_DOCX = False

try:
    import openpyxl as _openpyxl
    HAS_OPENPYXL = True
except ImportError:
    _openpyxl = None  # type: ignore
    HAS_OPENPYXL = False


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

IMAGE_MODELS: List[str] = [
    "gemini-3.8-flash-image",
    "gemini-2.5-flash-image",
    "gemini-3.1-flash-image-preview",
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
# 4. VIACJAZYČNÝ SLOVNÍK ROZHRANIA & AUTOMATICKÁ DETEKCIA JAZYKA
# ==============================================================================
LANGUAGE_NAMES: Dict[str, str] = {
    "sk": "Slovak (Slovenčina)",
    "en": "English",
    "cs": "Czech (Čeština)",
    "de": "German (Deutsch)",
    "es": "Spanish (Español)",
    "fr": "French (Français)",
    "pl": "Polish (Polski)",
    "hu": "Hungarian (Magyar)",
    "it": "Italian (Italiano)",
    "pt": "Portuguese (Português)",
    "nl": "Dutch (Nederlands)",
    "uk": "Ukrainian (Українська)",
    "ru": "Russian (Русский)",
    "ja": "Japanese (日本語)",
    "ko": "Korean (한국어)",
    "zh": "Chinese (中文)",
    "ar": "Arabic (العربية)",
    "tr": "Turkish (Türkçe)",
    "ro": "Romanian (Română)",
    "hr": "Croatian (Hrvatski)",
}

SPEECH_LANG_TAGS: Dict[str, str] = {
    "sk": "sk-SK", "en": "en-US", "cs": "cs-CZ", "de": "de-DE",
    "es": "es-ES", "fr": "fr-FR", "pl": "pl-PL", "hu": "hu-HU",
    "it": "it-IT", "pt": "pt-PT", "nl": "nl-NL", "uk": "uk-UA",
    "ru": "ru-RU", "ja": "ja-JP", "ko": "ko-KR", "zh": "zh-CN",
    "ar": "ar-SA", "tr": "tr-TR", "ro": "ro-RO", "hr": "hr-HR",
}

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
        "tab_prompts": "Knižnica promptov",
        "tab_memory": "Pamäť a dáta",
        "persona_label": "Režim asistenta",
        "model_label": "Jazykový model",
        "web_search": "Web vyhľadávanie (Google Grounding)",
        "fast_mode": "Blesková odozva (< 5s)",
        "fast_mode_help": "Vypne pomalé skryté premýšľanie a optimalizuje výstup pre okamžitú reakciu.",
        "auto_studio": "Automaticky otvárať Štúdio pri HTML/SVG",
        "show_studio": "Štúdio artefaktov",
        "hide_studio": "Skryť štúdio",
        "attach_label": "Priložiť obrázok, PDF alebo kód",
        "chat_placeholder": "Napíšte Vesperovi úlohu, otázku alebo /ui, /svg, /kod, /tabulka...",
        "hero_placeholder": "Spýtaj sa Vespera",
        "welcome_title": "Čo je dnes na programe?",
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
        "live_btn_label": "Live",
        "live_btn_help": "Spustiť Vesper Live hlasový režim",
        "send_help": "Odoslať",
        "pin_help": "Pripnúť / Odopnúť",
        "delete_help": "Odstrániť",
        "expander_tools": "Premenovať / Priestor / API",
        "thread_title_label": "Názov rozhovoru",
        "workspace_id_label": "ID priestoru (automatické ukladanie)",
        "workspace_id_help": "Pod týmto názvom Vesper ukladá vaše rozhovory na serveri.",
        "switch_workspace_btn": "Prepnúť priestor",
        "active_keys_label": "Aktívne kľúče",
        "no_key_word": "žiadny",
        "manual_key_label": "Vlastný Gemini API kľúč (voliteľné):",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Príloha",
        "sum_prompt": "Zhrň svoju predchádzajúcu odpoveď do 3 najdôležitejších bodov.",
        "simp_prompt": "Vysvetli predchádzajúcu odpoveď ešte jednoduchšie na praktickom príklade.",
        "quiz_prompt": "Priprav 3 kontrolné otázky k téme, ktorú si práve vysvetlil.",
        "api_err_prefix": "Nepodarilo sa získať odpoveď od Gemini API:",
        "prompts_subtitle": "Vyberte si šablónu, prípadne upravte premenné v `[...]` a spustite ju jedným kliknutím.",
        "prompts_search_ph": "Napr. SQL, SVG, cash-flow, audit...",
        "prompts_all_cat": "Všetky",
        "prompts_empty": "Žiadna šablóna nezodpovedá hľadaniu.",
        "prompts_customize": "Upraviť a spustiť",
        "prompts_run": "Spustiť v novom rozhovore",
        "rule_title_lbl": "Názov pravidla",
        "rule_cat_lbl": "Kategória",
        "rule_body_lbl": "Obsah pravidla",
        "add_rule_btn": "Pridať do pamäte",
        "enabled_lbl": "Aktívne",
        "delete_lbl": "Zmazať",
        "personal_settings_title": "Osobné nastavenia modelu",
        "user_name_lbl": "Vaše meno (voliteľné)",
        "user_role_lbl": "Vaša rola / odbor",
        "custom_instr_lbl": "Trvalé inštrukcie pre odpovede",
        "temp_lbl": "Kreativita (Temperature)",
        "persistence_title": "Automatické ukladanie histórie",
        "persistence_ready": "Aktívne (pri ďalšej správe)",
        "persistence_desc": "Priestor `{ws}` · Posledné uloženie: **{saved}**. Rozhovory sa automaticky obnovia aj po zatvorení prehliadača.",
        "clear_history_btn": "Vymazať históriu na serveri",
        "backup_dl_btn": "Stiahnuť kompletnú zálohu (.json)",
        "backup_restore_lbl": "Obnoviť zo zálohy (.json)",
        "backup_apply_btn": "Aplikovať zálohu",
        "studio_artifacts_word": "artefaktov",
        "studio_empty_info": "V tomto rozhovore zatiaľ nie je žiadny blok kódu, HTML, SVG ani CSV dát.",
        "studio_version_lbl": "Verzia artefaktu",
        "studio_lines_word": "riadkov",
        "studio_chars_word": "znakov",
        "studio_rows_lbl": "Počet riadkov",
        "studio_cols_lbl": "Stĺpce",
        "studio_json_err": "JSON obsahuje syntaktickú chybu — skontrolujte ho v editore.",
        "revert_btn": "Obnoviť",
        "live_title": "Vesper Live",
        "live_subtitle": "Hlasová konverzácia v reálnom čase cez Gemini Live API.",
        "live_back_btn": "← Späť do chatu",
        "live_voice_lbl": "Hlas Vespera",
        "live_autoplay_lbl": "Automatické prehratie",
        "live_sync_lbl": "Ukladať do chatu",
        "live_mic_lbl": "Kliknite na mikrofón, povedzte otázku a zastavte nahrávanie:",
        "live_transcript_title": "Živý prepis a hlasové odpovede",
        "live_clear_btn": "Vyčistiť",
        "live_empty_info": "Stlačte mikrofón vľavo alebo napíšte vetu nižšie — Vesper odpovie hlasom aj textom.",
        "live_input_ph": "Alebo napíšte správu a Vesper vám odpovie hlasom...",
        "live_spinner": "Vesper počúva a odpovedá...",
        "live_orb_speaking": "Vesper hovorí...",
        "live_orb_listening": "Spracúvam hlas...",
        "live_orb_ready": "Pripravený na rozhovor",
        "quick_key_lbl": "Zadajte svoj Gemini API kľúč pre túto reláciu:",
        "activate_btn": "Aktivovať",
        "invalid_key_warn": "Najprv vložte platný API kľúč.",
        "time_just_now": "Práve teraz",
        "time_min_ago": "pred {n} min",
        "time_hr_ago": "pred {n} h",
        "time_day_ago": "pred {n} d",
        "persona_general": "Univerzálny partner",
        "persona_architect": "Softvérový architekt",
        "persona_analyst": "Dátový analytik",
        "persona_thinker": "Hĺbkový mysliteľ",
        "persona_writer": "Redaktor & Stratég",
        "persona_tutor": "Osobný mentor",
        "img_mode_toggle": "Generovať / upraviť obrázok",
        "img_gen_spinner": "Vesper vytvára obrázok...",
        "img_done_caption": "Vygenerovaný obrázok",
        "img_dl_btn": "Stiahnuť PNG",
        "img_err_prefix": "Nepodarilo sa vygenerovať obrázok:",
        "dictate_btn": "Diktovať",
        "dictate_lbl": "Nahrať hlasovú správu (prepíše sa a odošle):",
        "dictate_spinner": "Prepisujem reč...",
        "dictate_empty": "Nepodarilo sa zachytiť reč, skúste znova.",
        "custom_folders_title": "Vlastné priečinky projektov",
        "folder_name_lbl": "Názov priečinka",
        "folder_instr_lbl": "Inštrukcia pre tento priečinok (voliteľné)",
        "folder_add_btn": "Vytvoriť priečinok",
        "rule_scope_lbl": "Priečinok (rozsah pamäte)",
        "scope_all_folders": "Všetky priečinky (globálne)",
        "thread_folder_lbl": "Priečinok rozhovoru",
        "export_menu": "Exportovať",
        "export_pdf": "Stiahnuť PDF (.pdf)",
        "export_docx": "Stiahnuť Word (.docx)",
        "export_xlsx": "Stiahnuť Excel (.xlsx)",
        "audit_btn": "Skontrolovať chyby",
        "audit_prompt": "Kriticky skontroluj svoju predchádzajúcu odpoveď. Nájdi prípadné faktické chyby, logické medzery, chýbajúce okrajové prípady alebo chyby v kóde/výpočtoch a uveď presné opravy.",
        "edit_btn": "Upraviť",
        "edit_excerpt_lbl": "Konkrétne slová / pasáž (voliteľné)",
        "edit_excerpt_ph": "Nechajte prázdne pre celú odpoveď alebo vložte časť textu...",
        "edit_shorten_btn": "Skrátiť",
        "edit_formal_btn": "Formálnejší tón",
        "edit_friendly_btn": "Priateľskejší tón",
        "edit_expand_btn": "Pridať príklady",
        "edit_trans_lbl": "Preložiť do jazyka",
        "edit_trans_btn": "Preložiť",
        "share_link_lbl": "Odkaz na tento rozhovor",
        "share_link_help": "Pridajte tieto parametre za URL aplikácie pre priame otvorenie tohto rozhovoru.",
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
        "tab_prompts": "Prompt Library",
        "tab_memory": "Memory & Data",
        "persona_label": "Assistant persona",
        "model_label": "Language model",
        "web_search": "Web Search (Google Grounding)",
        "fast_mode": "Fast response (< 5s)",
        "fast_mode_help": "Disables hidden thinking overhead and optimizes output for sub-5s replies.",
        "auto_studio": "Auto-open Studio on HTML/SVG",
        "show_studio": "Artifact Studio",
        "hide_studio": "Hide Studio",
        "attach_label": "Attach image, PDF, or code",
        "chat_placeholder": "Ask Vesper anything, or type /ui, /svg, /kod, /tabulka...",
        "hero_placeholder": "Ask Vesper anything",
        "welcome_title": "What's on the agenda today?",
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
        "no_key_desc": "Vesper checks Streamlit Secrets and environment variables, but no active key was found yet.",
        "memory_title": "Persistent Project Memory (Knowledge Vault)",
        "memory_desc": "Enabled rules and facts are automatically injected into the context of every conversation.",
        "backup_title": "Workspace Backup & Restore",
        "stats_threads": "Threads",
        "stats_messages": "Messages",
        "stats_artifacts": "Artifacts",
        "stats_memory": "Active rules",
        "live_btn_label": "Live",
        "live_btn_help": "Launch Vesper Live voice mode",
        "send_help": "Send",
        "pin_help": "Pin / Unpin",
        "delete_help": "Delete",
        "expander_tools": "Rename / Profile / API",
        "thread_title_label": "Thread title",
        "workspace_id_label": "Workspace ID (auto-saved)",
        "workspace_id_help": "Vesper automatically saves your threads under this ID.",
        "switch_workspace_btn": "Switch workspace",
        "active_keys_label": "Active keys",
        "no_key_word": "none",
        "manual_key_label": "Custom Gemini API key (optional):",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Attachment",
        "sum_prompt": "Summarize your previous response in 3 key bullet points.",
        "simp_prompt": "Explain your previous answer more simply using a concrete example.",
        "quiz_prompt": "Create 3 quick comprehension questions based on what you just explained.",
        "api_err_prefix": "Failed to get a response from Gemini API:",
        "prompts_subtitle": "Pick a template, adjust bracketed `[...]` placeholders, and launch with one click.",
        "prompts_search_ph": "e.g. SQL, SVG, cash-flow, audit...",
        "prompts_all_cat": "All",
        "prompts_empty": "No matching templates found.",
        "prompts_customize": "Customize & Run",
        "prompts_run": "Run in new thread",
        "rule_title_lbl": "Rule title",
        "rule_cat_lbl": "Category",
        "rule_body_lbl": "Rule content",
        "add_rule_btn": "Add rule",
        "enabled_lbl": "Enabled",
        "delete_lbl": "Delete",
        "personal_settings_title": "Personal Model Settings",
        "user_name_lbl": "Your name (optional)",
        "user_role_lbl": "Your role / domain",
        "custom_instr_lbl": "Custom instructions",
        "temp_lbl": "Creativity (Temperature)",
        "persistence_title": "Automatic Conversation Persistence",
        "persistence_ready": "Ready (saves on next edit)",
        "persistence_desc": "Workspace `{ws}` · Last saved: **{saved}**. Threads restore automatically when reopening the browser.",
        "clear_history_btn": "Clear saved server history",
        "backup_dl_btn": "Download full backup (.json)",
        "backup_restore_lbl": "Restore from backup (.json)",
        "backup_apply_btn": "Apply backup",
        "studio_artifacts_word": "artifacts",
        "studio_empty_info": "No HTML, SVG, CSV, or code artifacts detected in this thread yet.",
        "studio_version_lbl": "Artifact version",
        "studio_lines_word": "lines",
        "studio_chars_word": "chars",
        "studio_rows_lbl": "Rows",
        "studio_cols_lbl": "Columns",
        "studio_json_err": "JSON syntax error — check it in the editor.",
        "revert_btn": "Revert",
        "live_title": "Vesper Live Voice",
        "live_subtitle": "Real-time voice conversation powered by Gemini Live API.",
        "live_back_btn": "← Back to chat",
        "live_voice_lbl": "Vesper Voice",
        "live_autoplay_lbl": "Autoplay voice",
        "live_sync_lbl": "Save to thread",
        "live_mic_lbl": "Tap the microphone, speak your message, and stop recording:",
        "live_transcript_title": "Live Transcript & Audio",
        "live_clear_btn": "Clear",
        "live_empty_info": "Tap the microphone on the left or type below — Vesper replies by voice and text.",
        "live_input_ph": "Or type a message and Vesper will answer by voice...",
        "live_spinner": "Vesper is listening & replying...",
        "live_orb_speaking": "Vesper speaking...",
        "live_orb_listening": "Processing voice...",
        "live_orb_ready": "Ready to talk",
        "quick_key_lbl": "Enter your Gemini API key for this session:",
        "activate_btn": "Activate",
        "invalid_key_warn": "Please enter a valid API key first.",
        "time_just_now": "Just now",
        "time_min_ago": "{n}m ago",
        "time_hr_ago": "{n}h ago",
        "time_day_ago": "{n}d ago",
        "persona_general": "General Partner",
        "persona_architect": "Software Architect",
        "persona_analyst": "Data Analyst",
        "persona_thinker": "Deep Thinker",
        "persona_writer": "Editorial Writer",
        "persona_tutor": "Technical Mentor",
        "img_mode_toggle": "Generate / edit image",
        "img_gen_spinner": "Vesper is creating the image...",
        "img_done_caption": "Generated image",
        "img_dl_btn": "Download PNG",
        "img_err_prefix": "Could not generate image:",
        "dictate_btn": "Dictate",
        "dictate_lbl": "Record voice message (transcribes & sends):",
        "dictate_spinner": "Transcribing speech...",
        "dictate_empty": "No speech detected, please try again.",
        "custom_folders_title": "Custom Project Folders",
        "folder_name_lbl": "Folder name",
        "folder_instr_lbl": "Folder-specific instruction (optional)",
        "folder_add_btn": "Create folder",
        "rule_scope_lbl": "Folder scope",
        "scope_all_folders": "All folders (global)",
        "thread_folder_lbl": "Thread folder",
        "export_menu": "Export",
        "export_pdf": "Download PDF (.pdf)",
        "export_docx": "Download Word (.docx)",
        "export_xlsx": "Download Excel (.xlsx)",
        "audit_btn": "Check errors",
        "audit_prompt": "Critically audit your previous response. Identify any factual mistakes, logical gaps, missing edge cases, or code/math errors and provide exact fixes.",
        "edit_btn": "Edit",
        "edit_excerpt_lbl": "Specific words / excerpt (optional)",
        "edit_excerpt_ph": "Leave empty for entire answer or paste a snippet...",
        "edit_shorten_btn": "Shorten",
        "edit_formal_btn": "More formal",
        "edit_friendly_btn": "Friendlier tone",
        "edit_expand_btn": "Add examples",
        "edit_trans_lbl": "Translate to language",
        "edit_trans_btn": "Translate",
        "share_link_lbl": "Shareable thread link",
        "share_link_help": "Append these query params to the app URL to open this exact thread anywhere.",
    },
    "cs": {
        "new_chat": "Nový rozhovor",
        "search_placeholder": "Hledat v rozhovorech...",
        "all_threads": "Všechny",
        "pinned_threads": "Připnuté",
        "engineering_threads": "Vývoj",
        "analysis_threads": "Analýza",
        "writing_threads": "Texty",
        "tab_chat": "Pracovní prostor",
        "tab_prompts": "Knihovna promptů",
        "tab_memory": "Paměť a data",
        "persona_label": "Režim asistenta",
        "model_label": "Jazykový model",
        "web_search": "Webové vyhledávání (Google Grounding)",
        "fast_mode": "Blesková odezva (< 5s)",
        "fast_mode_help": "Vypne pomalé skryté přemýšlení a zrychlí odpovědi.",
        "auto_studio": "Automaticky otevírat Studio u HTML/SVG",
        "show_studio": "Studio artefaktů",
        "hide_studio": "Skrýt studio",
        "attach_label": "Přiložit obrázek, PDF nebo kód",
        "chat_placeholder": "Napište Vesperovi úkol, dotaz nebo /ui, /svg, /kod, /tabulka...",
        "hero_placeholder": "Zeptej se Vespera",
        "welcome_title": "Co je dnes na programu?",
        "copy_btn": "Kopírovat",
        "sum_btn": "Shrnout",
        "simp_btn": "Zjednodušit",
        "quiz_btn": "Minikvíz",
        "open_studio_btn": "Otevřít ve studiu",
        "export_md": "Export .md",
        "sources_title": "Ověřené webové zdroje",
        "thinking_label": "Postup uvažování Vespera",
        "studio_title": "Studio Artefaktů",
        "studio_preview": "Živý náhled",
        "studio_editor": "Zdrojový editor",
        "studio_data": "Tabulkový náhled",
        "download_code": "Stáhnout soubor",
        "no_key_title": "Aktivace Gemini API klíče",
        "no_key_desc": "Vesper automaticky kontroluje Streamlit Secrets a proměnné prostředí, ale zatím nenašel platný klíč.",
        "memory_title": "Trvalá projektová paměť (Knowledge Vault)",
        "memory_desc": "Všechna zapnutá pravidla se automaticky připojují do kontextu každého rozhovoru.",
        "backup_title": "Záloha a obnova pracovního prostoru",
        "stats_threads": "Rozhovory",
        "stats_messages": "Zprávy",
        "stats_artifacts": "Artefakty",
        "stats_memory": "Aktivní pravidla",
        "live_btn_label": "Live",
        "live_btn_help": "Spustit Vesper Live hlasový režim",
        "send_help": "Odeslat",
        "pin_help": "Připnout / Odepnout",
        "delete_help": "Smazat",
        "expander_tools": "Přejmenovat / Prostor / API",
        "thread_title_label": "Název rozhovoru",
        "workspace_id_label": "ID prostoru (automatické ukládání)",
        "workspace_id_help": "Pod tímto názvem Vesper ukládá vaše rozhovory.",
        "switch_workspace_btn": "Přepnout prostor",
        "active_keys_label": "Aktivní klíče",
        "no_key_word": "žádný",
        "manual_key_label": "Vlastní Gemini API klíč (volitelné):",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Příloha",
        "sum_prompt": "Shrň svou předchozí odpověď do 3 nejdůležitějších bodů.",
        "simp_prompt": "Vysvětli předchozí odpověď ještě jednodušeji na praktickém příkladu.",
        "quiz_prompt": "Připrav 3 kontrolní otázky k tématu, které jsi právě vysvětlil.",
        "api_err_prefix": "Nepodařilo se získat odpověď z Gemini API:",
        "prompts_subtitle": "Vyberte šablonu, upravte proměnné v `[...]` a spusťte jedním kliknutím.",
        "prompts_search_ph": "Např. SQL, SVG, cash-flow, audit...",
        "prompts_all_cat": "Všechny",
        "prompts_empty": "Žádná šablona neodpovídá hledání.",
        "prompts_customize": "Upravit a spustit",
        "prompts_run": "Spustit v novém rozhovoru",
        "rule_title_lbl": "Název pravidla",
        "rule_cat_lbl": "Kategorie",
        "rule_body_lbl": "Obsah pravidla",
        "add_rule_btn": "Přidat do paměti",
        "enabled_lbl": "Aktivní",
        "delete_lbl": "Smazat",
        "personal_settings_title": "Osobní nastavení modelu",
        "user_name_lbl": "Vaše jméno (volitelné)",
        "user_role_lbl": "Vaše role / obor",
        "custom_instr_lbl": "Trvalé instrukce pro odpovědi",
        "temp_lbl": "Kreativita (Temperature)",
        "persistence_title": "Automatické ukládání historie",
        "persistence_ready": "Aktivní (při další zprávě)",
        "persistence_desc": "Prostor `{ws}` · Poslední uložení: **{saved}**. Rozhovory se obnoví i po zavření prohlížeče.",
        "clear_history_btn": "Vymazat historii na serveru",
        "backup_dl_btn": "Stáhnout kompletní zálohu (.json)",
        "backup_restore_lbl": "Obnovit ze zálohy (.json)",
        "backup_apply_btn": "Aplikovat zálohu",
        "studio_artifacts_word": "artefaktů",
        "studio_empty_info": "V tomto rozhovoru zatím není žádný blok kódu, HTML, SVG ani CSV dat.",
        "studio_version_lbl": "Verze artefaktu",
        "studio_lines_word": "řádků",
        "studio_chars_word": "znaků",
        "studio_rows_lbl": "Počet řádků",
        "studio_cols_lbl": "Sloupce",
        "studio_json_err": "JSON obsahuje syntaktickou chybu — zkontrolujte jej v editoru.",
        "revert_btn": "Obnovit",
        "live_title": "Vesper Live",
        "live_subtitle": "Hlasová konverzace v reálném čase přes Gemini Live API.",
        "live_back_btn": "← Zpět do chatu",
        "live_voice_lbl": "Hlas Vespera",
        "live_autoplay_lbl": "Automatické přehrání",
        "live_sync_lbl": "Ukládat do chatu",
        "live_mic_lbl": "Klikněte na mikrofon, řekněte dotaz a zastavte nahrávání:",
        "live_transcript_title": "Živý přepis a hlasové odpovědi",
        "live_clear_btn": "Vyčistit",
        "live_empty_info": "Stiskněte mikrofon vlevo nebo napište zprávu níže — Vesper odpoví hlasem i textem.",
        "live_input_ph": "Nebo napište zprávu a Vesper vám odpoví hlasem...",
        "live_spinner": "Vesper poslouchá a odpovídá...",
        "live_orb_speaking": "Vesper mluví...",
        "live_orb_listening": "Zpracovávám hlas...",
        "live_orb_ready": "Připraven k rozhovoru",
        "quick_key_lbl": "Zadejte svůj Gemini API klíč pro tuto relaci:",
        "activate_btn": "Aktivovat",
        "invalid_key_warn": "Nejprve vložte platný API klíč.",
        "time_just_now": "Právě teď",
        "time_min_ago": "před {n} min",
        "time_hr_ago": "před {n} h",
        "time_day_ago": "před {n} d",
        "persona_general": "Univerzální partner",
        "persona_architect": "Softwarový architekt",
        "persona_analyst": "Datový analytik",
        "persona_thinker": "Hloubkový myslitel",
        "persona_writer": "Redaktor & Stratég",
        "persona_tutor": "Osobní mentor",
        "img_mode_toggle": "Generovat / upravit obrázek",
        "img_gen_spinner": "Vesper vytváří obrázek...",
        "img_done_caption": "Vygenerovaný obrázek",
        "img_dl_btn": "Stáhnout PNG",
        "img_err_prefix": "Nepodařilo se vygenerovat obrázek:",
        "dictate_btn": "Diktovat",
        "dictate_lbl": "Nahrát hlasovou zprávu (přepíše se a odešle):",
        "dictate_spinner": "Přepisuji řeč...",
        "dictate_empty": "Nepodařilo se zachytit řeč, zkuste to znovu.",
        "custom_folders_title": "Vlastní složky projektů",
        "folder_name_lbl": "Název složky",
        "folder_instr_lbl": "Instrukce pro tuto složku (volitelné)",
        "folder_add_btn": "Vytvořit složku",
        "rule_scope_lbl": "Složka (rozsah paměti)",
        "scope_all_folders": "Všechny složky (globální)",
        "thread_folder_lbl": "Složka konverzace",
        "export_menu": "Exportovat",
        "export_pdf": "Stáhnout PDF (.pdf)",
        "export_docx": "Stáhnout Word (.docx)",
        "export_xlsx": "Stáhnout Excel (.xlsx)",
        "audit_btn": "Zkontrolovat chyby",
        "audit_prompt": "Kriticky zkontroluj svou předchozí odpověď. Najdi případné faktické chyby, logické mezery, chybějící okrajové případy nebo chyby v kódu/výpočtech a uveď přesné opravy.",
        "edit_btn": "Upravit",
        "edit_excerpt_lbl": "Konkrétní slova / pasáž (volitelné)",
        "edit_excerpt_ph": "Ponechte prázdné pro celou odpověď nebo vložte část textu...",
        "edit_shorten_btn": "Zkrátit",
        "edit_formal_btn": "Formálnější tón",
        "edit_friendly_btn": "Přátelštější tón",
        "edit_expand_btn": "Přidat příklady",
        "edit_trans_lbl": "Přeložit do jazyka",
        "edit_trans_btn": "Přeložit",
        "share_link_lbl": "Odkaz na tuto konverzaci",
        "share_link_help": "Přidejte tyto parametry za URL aplikace pro přímé otevření vlákna.",
    },
    "de": {
        "new_chat": "Neuer Chat",
        "search_placeholder": "Chats durchsuchen...",
        "all_threads": "Alle",
        "pinned_threads": "Angepinnt",
        "engineering_threads": "Entwicklung",
        "analysis_threads": "Analyse",
        "writing_threads": "Texte",
        "tab_chat": "Arbeitsbereich",
        "tab_prompts": "Prompt-Bibliothek",
        "tab_memory": "Speicher & Daten",
        "persona_label": "Assistenten-Modus",
        "model_label": "Sprachmodell",
        "web_search": "Websuche (Google Grounding)",
        "fast_mode": "Schnelle Antwort (< 5s)",
        "fast_mode_help": "Deaktiviert langsame Denkschritte für sofortige Antworten.",
        "auto_studio": "Studio bei HTML/SVG automatisch öffnen",
        "show_studio": "Artefakt-Studio",
        "hide_studio": "Studio ausblenden",
        "attach_label": "Bild, PDF oder Code anhängen",
        "chat_placeholder": "Schreibe Vesper eine Aufgabe oder /ui, /svg, /kod...",
        "hero_placeholder": "Frag Vesper etwas",
        "welcome_title": "Was steht heute auf dem Plan?",
        "copy_btn": "Kopieren",
        "sum_btn": "Zusammenfassen",
        "simp_btn": "Vereinfachen",
        "quiz_btn": "Mini-Quiz",
        "open_studio_btn": "Im Studio öffnen",
        "export_md": "Export .md",
        "sources_title": "Geprüfte Webquellen",
        "thinking_label": "Denkprozess von Vesper",
        "studio_title": "Artefakt-Studio",
        "studio_preview": "Live-Vorschau",
        "studio_editor": "Quellcode-Editor",
        "studio_data": "Tabellenansicht",
        "download_code": "Datei herunterladen",
        "no_key_title": "Gemini API-Schlüssel verbinden",
        "no_key_desc": "Vesper prüft Streamlit Secrets und Umgebungsvariablen, hat aber noch keinen Schlüssel gefunden.",
        "memory_title": "Dauerhafter Projektspeicher (Knowledge Vault)",
        "memory_desc": "Aktivierte Regeln werden automatisch in den Kontext jedes Chats eingefügt.",
        "backup_title": "Sicherung & Wiederherstellung",
        "stats_threads": "Chats",
        "stats_messages": "Nachrichten",
        "stats_artifacts": "Artefakte",
        "stats_memory": "Aktive Regeln",
        "live_btn_label": "Live",
        "live_btn_help": "Vesper Live-Sprachmodus starten",
        "send_help": "Senden",
        "pin_help": "Anpinnen / Lösen",
        "delete_help": "Löschen",
        "expander_tools": "Umbenennen / Bereich / API",
        "thread_title_label": "Chat-Titel",
        "workspace_id_label": "Bereichs-ID (Auto-Speicherung)",
        "workspace_id_help": "Unter dieser ID speichert Vesper Ihre Chats automatisch.",
        "switch_workspace_btn": "Bereich wechseln",
        "active_keys_label": "Aktive Schlüssel",
        "no_key_word": "keine",
        "manual_key_label": "Eigener Gemini API-Schlüssel (optional):",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Anhang",
        "sum_prompt": "Fasse deine vorherige Antwort in 3 wichtigen Punkten zusammen.",
        "simp_prompt": "Erkläre deine vorherige Antwort noch einfacher anhand eines Beispiels.",
        "quiz_prompt": "Erstelle 3 kurze Verständnisfragen zu dem gerade erklärten Thema.",
        "api_err_prefix": "Antwort von der Gemini API fehlgeschlagen:",
        "prompts_subtitle": "Vorlage wählen, Platzhalter `[...]` anpassen und mit einem Klick starten.",
        "prompts_search_ph": "z. B. SQL, SVG, Cashflow, Audit...",
        "prompts_all_cat": "Alle",
        "prompts_empty": "Keine passenden Vorlagen gefunden.",
        "prompts_customize": "Anpassen & Starten",
        "prompts_run": "In neuem Chat starten",
        "rule_title_lbl": "Regeltitel",
        "rule_cat_lbl": "Kategorie",
        "rule_body_lbl": "Regelinhalt",
        "add_rule_btn": "Regel hinzufügen",
        "enabled_lbl": "Aktiv",
        "delete_lbl": "Löschen",
        "personal_settings_title": "Persönliche Modelleinstellungen",
        "user_name_lbl": "Ihr Name (optional)",
        "user_role_lbl": "Ihre Rolle / Fachgebiet",
        "custom_instr_lbl": "Dauerhafte Anweisungen",
        "temp_lbl": "Kreativität (Temperature)",
        "persistence_title": "Automatische Verlaufsspeicherung",
        "persistence_ready": "Bereit (speichert automatisch)",
        "persistence_desc": "Bereich `{ws}` · Zuletzt gespeichert: **{saved}**. Chats werden nach Neustart wiederhergestellt.",
        "clear_history_btn": "Gespeicherten Verlauf löschen",
        "backup_dl_btn": "Vollständiges Backup laden (.json)",
        "backup_restore_lbl": "Aus Backup wiederherstellen (.json)",
        "backup_apply_btn": "Backup anwenden",
        "studio_artifacts_word": "Artefakte",
        "studio_empty_info": "Noch kein Code-, HTML-, SVG- oder CSV-Artefakt vorhanden.",
        "studio_version_lbl": "Artefakt-Version",
        "studio_lines_word": "Zeilen",
        "studio_chars_word": "Zeichen",
        "studio_rows_lbl": "Zeilen",
        "studio_cols_lbl": "Spalten",
        "studio_json_err": "JSON-Syntaxfehler — bitte im Editor prüfen.",
        "revert_btn": "Zurücksetzen",
        "live_title": "Vesper Live Sprache",
        "live_subtitle": "Echtzeit-Sprachgespräch über die Gemini Live API.",
        "live_back_btn": "← Zurück zum Chat",
        "live_voice_lbl": "Vesper-Stimme",
        "live_autoplay_lbl": "Automatisch abspielen",
        "live_sync_lbl": "Im Chat speichern",
        "live_mic_lbl": "Mikrofon tippen, sprechen und Aufnahme beenden:",
        "live_transcript_title": "Live-Transkript & Audio",
        "live_clear_btn": "Leeren",
        "live_empty_info": "Mikrofon links tippen oder unten schreiben — Vesper antwortet per Sprache und Text.",
        "live_input_ph": "Oder Nachricht schreiben — Vesper antwortet per Stimme...",
        "live_spinner": "Vesper hört zu und antwortet...",
        "live_orb_speaking": "Vesper spricht...",
        "live_orb_listening": "Verarbeite Sprache...",
        "live_orb_ready": "Bereit zum Sprechen",
        "quick_key_lbl": "Gemini API-Schlüssel für diese Sitzung eingeben:",
        "activate_btn": "Aktivieren",
        "invalid_key_warn": "Bitte zuerst einen gültigen API-Schlüssel eingeben.",
        "time_just_now": "Gerade eben",
        "time_min_ago": "vor {n} Min.",
        "time_hr_ago": "vor {n} Std.",
        "time_day_ago": "vor {n} T.",
        "persona_general": "Allround-Partner",
        "persona_architect": "Software-Architekt",
        "persona_analyst": "Datenanalyst",
        "persona_thinker": "Tiefendenker",
        "persona_writer": "Redakteur & Stratege",
        "persona_tutor": "Persönlicher Mentor",
        "img_mode_toggle": "Bild erstellen / bearbeiten",
        "img_gen_spinner": "Vesper erstellt das Bild...",
        "img_done_caption": "Erstelltes Bild",
        "img_dl_btn": "PNG herunterladen",
        "img_err_prefix": "Bild konnte nicht erstellt werden:",
        "dictate_btn": "Diktieren",
        "dictate_lbl": "Sprachnachricht aufnehmen (transkribiert & sendet):",
        "dictate_spinner": "Sprache wird transkribiert...",
        "dictate_empty": "Keine Sprache erkannt, bitte erneut versuchen.",
        "custom_folders_title": "Eigene Projektordner",
        "folder_name_lbl": "Ordnername",
        "folder_instr_lbl": "Ordnerspezifische Anweisung (optional)",
        "folder_add_btn": "Ordner erstellen",
        "rule_scope_lbl": "Ordnerbereich",
        "scope_all_folders": "Alle Ordner (global)",
        "thread_folder_lbl": "Chat-Ordner",
        "export_menu": "Exportieren",
        "export_pdf": "PDF herunterladen (.pdf)",
        "export_docx": "Word herunterladen (.docx)",
        "export_xlsx": "Excel herunterladen (.xlsx)",
        "audit_btn": "Fehler prüfen",
        "audit_prompt": "Prüfe deine vorherige Antwort kritisch. Finde sachliche Fehler, Logiklücken, fehlende Randfälle oder Code-/Rechenfehler und liefere exakte Korrekturen.",
        "edit_btn": "Bearbeiten",
        "edit_excerpt_lbl": "Bestimmte Wörter / Textstelle (optional)",
        "edit_excerpt_ph": "Leer lassen für die gesamte Antwort oder Ausschnitt einfügen...",
        "edit_shorten_btn": "Kürzen",
        "edit_formal_btn": "Formeller",
        "edit_friendly_btn": "Freundlicher",
        "edit_expand_btn": "Beispiele hinzufügen",
        "edit_trans_lbl": "Übersetzen in",
        "edit_trans_btn": "Übersetzen",
        "share_link_lbl": "Direktlink zu diesem Chat",
        "share_link_help": "Füge diese Parameter an die App-URL an, um genau diesen Chat zu öffnen.",
    },
    "es": {
        "new_chat": "Nuevo chat",
        "search_placeholder": "Buscar en los chats...",
        "all_threads": "Todos",
        "pinned_threads": "Fijados",
        "engineering_threads": "Desarrollo",
        "analysis_threads": "Análisis",
        "writing_threads": "Textos",
        "tab_chat": "Espacio de trabajo",
        "tab_prompts": "Biblioteca de prompts",
        "tab_memory": "Memoria y datos",
        "persona_label": "Modo asistente",
        "model_label": "Modelo de lenguaje",
        "web_search": "Búsqueda web (Google Grounding)",
        "fast_mode": "Respuesta rápida (< 5s)",
        "fast_mode_help": "Desactiva el razonamiento oculto lento para responder al instante.",
        "auto_studio": "Abrir Estudio automáticamente con HTML/SVG",
        "show_studio": "Estudio de artefactos",
        "hide_studio": "Ocultar estudio",
        "attach_label": "Adjuntar imagen, PDF o código",
        "chat_placeholder": "Escribe a Vesper una tarea o /ui, /svg, /kod...",
        "hero_placeholder": "Pregunta a Vesper",
        "welcome_title": "¿Qué hay en la agenda hoy?",
        "copy_btn": "Copiar",
        "sum_btn": "Resumir",
        "simp_btn": "Simplificar",
        "quiz_btn": "Minicuestionario",
        "open_studio_btn": "Abrir en Estudio",
        "export_md": "Exportar .md",
        "sources_title": "Fuentes web verificadas",
        "thinking_label": "Proceso de razonamiento",
        "studio_title": "Estudio de Artefactos",
        "studio_preview": "Vista previa",
        "studio_editor": "Editor de código",
        "studio_data": "Tabla de datos",
        "download_code": "Descargar archivo",
        "no_key_title": "Conectar clave API de Gemini",
        "no_key_desc": "Vesper revisa Streamlit Secrets y variables de entorno, pero no encontró clave activa.",
        "memory_title": "Memoria Persistente del Proyecto",
        "memory_desc": "Las reglas activas se inyectan automáticamente en el contexto de cada chat.",
        "backup_title": "Copia de seguridad y restauración",
        "stats_threads": "Chats",
        "stats_messages": "Mensajes",
        "stats_artifacts": "Artefactos",
        "stats_memory": "Reglas activas",
        "live_btn_label": "Live",
        "live_btn_help": "Iniciar modo de voz Vesper Live",
        "send_help": "Enviar",
        "pin_help": "Fijar / Soltar",
        "delete_help": "Eliminar",
        "expander_tools": "Renombrar / Espacio / API",
        "thread_title_label": "Título del chat",
        "workspace_id_label": "ID del espacio (autoguardado)",
        "workspace_id_help": "Vesper guarda automáticamente tus chats bajo este ID.",
        "switch_workspace_btn": "Cambiar espacio",
        "active_keys_label": "Claves activas",
        "no_key_word": "ninguna",
        "manual_key_label": "Clave API propia (opcional):",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Adjunto",
        "sum_prompt": "Resume tu respuesta anterior en 3 puntos clave.",
        "simp_prompt": "Explica tu respuesta anterior de forma más sencilla con un ejemplo.",
        "quiz_prompt": "Prepara 3 preguntas rápidas sobre lo que acabas de explicar.",
        "api_err_prefix": "Error al obtener respuesta de Gemini API:",
        "prompts_subtitle": "Elige una plantilla, ajusta `[...]` y ejecútala con un clic.",
        "prompts_search_ph": "Ej. SQL, SVG, auditoría...",
        "prompts_all_cat": "Todos",
        "prompts_empty": "No se encontraron plantillas.",
        "prompts_customize": "Editar y ejecutar",
        "prompts_run": "Ejecutar en nuevo chat",
        "rule_title_lbl": "Título de la regla",
        "rule_cat_lbl": "Categoría",
        "rule_body_lbl": "Contenido de la regla",
        "add_rule_btn": "Añadir a memoria",
        "enabled_lbl": "Activa",
        "delete_lbl": "Eliminar",
        "personal_settings_title": "Configuración personal del modelo",
        "user_name_lbl": "Tu nombre (opcional)",
        "user_role_lbl": "Tu rol / área",
        "custom_instr_lbl": "Instrucciones permanentes",
        "temp_lbl": "Creatividad (Temperature)",
        "persistence_title": "Guardado automático del historial",
        "persistence_ready": "Listo (se guarda automáticamente)",
        "persistence_desc": "Espacio `{ws}` · Último guardado: **{saved}**. Los chats se restauran al reabrir el navegador.",
        "clear_history_btn": "Borrar historial del servidor",
        "backup_dl_btn": "Descargar copia (.json)",
        "backup_restore_lbl": "Restaurar desde copia (.json)",
        "backup_apply_btn": "Aplicar copia",
        "studio_artifacts_word": "artefactos",
        "studio_empty_info": "Aún no hay bloques de código, HTML, SVG o CSV aquí.",
        "studio_version_lbl": "Versión del artefacto",
        "studio_lines_word": "líneas",
        "studio_chars_word": "caracteres",
        "studio_rows_lbl": "Filas",
        "studio_cols_lbl": "Columnas",
        "studio_json_err": "Error de sintaxis JSON — revísalo en el editor.",
        "revert_btn": "Restaurar",
        "live_title": "Vesper Live Voz",
        "live_subtitle": "Conversación de voz en tiempo real con Gemini Live API.",
        "live_back_btn": "← Volver al chat",
        "live_voice_lbl": "Voz de Vesper",
        "live_autoplay_lbl": "Reproducción automática",
        "live_sync_lbl": "Guardar en el chat",
        "live_mic_lbl": "Pulsa el micrófono, habla y detén la grabación:",
        "live_transcript_title": "Transcripción y audio en vivo",
        "live_clear_btn": "Limpiar",
        "live_empty_info": "Pulsa el micrófono o escribe abajo — Vesper responderá por voz y texto.",
        "live_input_ph": "O escribe un mensaje y Vesper responderá por voz...",
        "live_spinner": "Vesper está escuchando...",
        "live_orb_speaking": "Vesper está hablando...",
        "live_orb_listening": "Procesando voz...",
        "live_orb_ready": "Listo para hablar",
        "quick_key_lbl": "Introduce tu clave API de Gemini:",
        "activate_btn": "Activar",
        "invalid_key_warn": "Introduce primero una clave API válida.",
        "time_just_now": "Ahora mismo",
        "time_min_ago": "hace {n} min",
        "time_hr_ago": "hace {n} h",
        "time_day_ago": "hace {n} d",
        "persona_general": "Socio Universal",
        "persona_architect": "Arquitecto de Software",
        "persona_analyst": "Analista de Datos",
        "persona_thinker": "Pensador Profundo",
        "persona_writer": "Editor y Estratega",
        "persona_tutor": "Mentor Técnico",
        "img_mode_toggle": "Generar / editar imagen",
        "img_gen_spinner": "Vesper está creando la imagen...",
        "img_done_caption": "Imagen generada",
        "img_dl_btn": "Descargar PNG",
        "img_err_prefix": "No se pudo generar la imagen:",
        "dictate_btn": "Dictar",
        "dictate_lbl": "Grabar nota de voz (transcribe y envía):",
        "dictate_spinner": "Transcribiendo voz...",
        "dictate_empty": "No se detectó voz, inténtalo de nuevo.",
        "custom_folders_title": "Carpetas de proyecto",
        "folder_name_lbl": "Nombre de la carpeta",
        "folder_instr_lbl": "Instrucción para esta carpeta (opcional)",
        "folder_add_btn": "Crear carpeta",
        "rule_scope_lbl": "Ámbito de carpeta",
        "scope_all_folders": "Todas las carpetas (global)",
        "thread_folder_lbl": "Carpeta del chat",
        "export_menu": "Exportar",
        "export_pdf": "Descargar PDF (.pdf)",
        "export_docx": "Descargar Word (.docx)",
        "export_xlsx": "Descargar Excel (.xlsx)",
        "audit_btn": "Revisar errores",
        "audit_prompt": "Audita críticamente tu respuesta anterior. Detecta errores factuales, lagunas lógicas, casos límite o fallos de código y muestra las correcciones exactas.",
        "edit_btn": "Editar",
        "edit_excerpt_lbl": "Palabras o fragmento específico (opcional)",
        "edit_excerpt_ph": "Deja vacío para toda la respuesta o pega un fragmento...",
        "edit_shorten_btn": "Acortar",
        "edit_formal_btn": "Tono formal",
        "edit_friendly_btn": "Tono cercano",
        "edit_expand_btn": "Añadir ejemplos",
        "edit_trans_lbl": "Traducir a",
        "edit_trans_btn": "Traducir",
        "share_link_lbl": "Enlace directo al chat",
        "share_link_help": "Añade estos parámetros a la URL para abrir este chat directamente.",
    },
    "fr": {
        "new_chat": "Nouvelle discussion",
        "search_placeholder": "Rechercher...",
        "all_threads": "Toutes",
        "pinned_threads": "Épinglées",
        "engineering_threads": "Développement",
        "analysis_threads": "Analyse",
        "writing_threads": "Rédaction",
        "tab_chat": "Espace de travail",
        "tab_prompts": "Bibliothèque",
        "tab_memory": "Mémoire & Données",
        "persona_label": "Mode assistant",
        "model_label": "Modèle IA",
        "web_search": "Recherche Web (Google Grounding)",
        "fast_mode": "Réponse rapide (< 5s)",
        "fast_mode_help": "Désactive la réflexion cachée pour des réponses instantanées.",
        "auto_studio": "Ouvrir le Studio pour HTML/SVG",
        "show_studio": "Studio d'artefacts",
        "hide_studio": "Masquer le studio",
        "attach_label": "Joindre image, PDF ou code",
        "chat_placeholder": "Demandez à Vesper ou tapez /ui, /svg, /kod...",
        "hero_placeholder": "Demandez à Vesper",
        "welcome_title": "Qu'y a-t-il au programme aujourd'hui ?",
        "copy_btn": "Copier",
        "sum_btn": "Résumer",
        "simp_btn": "Simplifier",
        "quiz_btn": "Mini-quiz",
        "open_studio_btn": "Ouvrir dans Studio",
        "export_md": "Exporter .md",
        "sources_title": "Sources web vérifiées",
        "thinking_label": "Raisonnement de Vesper",
        "studio_title": "Studio d'Artefacts",
        "studio_preview": "Aperçu en direct",
        "studio_editor": "Éditeur source",
        "studio_data": "Tableau de données",
        "download_code": "Télécharger",
        "no_key_title": "Connecter une clé API Gemini",
        "no_key_desc": "Aucune clé API active détectée dans les secrets ou l'environnement.",
        "memory_title": "Mémoire Projet Persistante",
        "memory_desc": "Les règles activées sont injectées dans chaque conversation.",
        "backup_title": "Sauvegarde et restauration",
        "stats_threads": "Discussions",
        "stats_messages": "Messages",
        "stats_artifacts": "Artefacts",
        "stats_memory": "Règles actives",
        "live_btn_label": "Live",
        "live_btn_help": "Lancer le mode vocal Vesper Live",
        "send_help": "Envoyer",
        "pin_help": "Épingler / Détacher",
        "delete_help": "Supprimer",
        "expander_tools": "Renommer / Espace / API",
        "thread_title_label": "Titre",
        "workspace_id_label": "ID de l'espace (auto)",
        "workspace_id_help": "Vos discussions sont enregistrées sous cet ID.",
        "switch_workspace_btn": "Changer d'espace",
        "active_keys_label": "Clés actives",
        "no_key_word": "aucune",
        "manual_key_label": "Clé API Gemini (optionnel):",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Pièce jointe",
        "sum_prompt": "Résume ta réponse précédente en 3 points clés.",
        "simp_prompt": "Explique ta réponse précédente plus simplement avec un exemple.",
        "quiz_prompt": "Prépare 3 questions rapides sur ce que tu viens d'expliquer.",
        "api_err_prefix": "Erreur de l'API Gemini :",
        "prompts_subtitle": "Choisissez un modèle, adaptez `[...]` et lancez en un clic.",
        "prompts_search_ph": "Ex. SQL, SVG, audit...",
        "prompts_all_cat": "Toutes",
        "prompts_empty": "Aucun modèle trouvé.",
        "prompts_customize": "Modifier et lancer",
        "prompts_run": "Lancer dans un nouveau chat",
        "rule_title_lbl": "Titre de la règle",
        "rule_cat_lbl": "Catégorie",
        "rule_body_lbl": "Contenu",
        "add_rule_btn": "Ajouter",
        "enabled_lbl": "Active",
        "delete_lbl": "Supprimer",
        "personal_settings_title": "Paramètres personnels",
        "user_name_lbl": "Votre nom (optionnel)",
        "user_role_lbl": "Votre rôle",
        "custom_instr_lbl": "Instructions permanentes",
        "temp_lbl": "Créativité (Temperature)",
        "persistence_title": "Sauvegarde automatique",
        "persistence_ready": "Prêt (sauvegarde auto)",
        "persistence_desc": "Espace `{ws}` · Dernière sauvegarde : **{saved}**.",
        "clear_history_btn": "Effacer l'historique serveur",
        "backup_dl_btn": "Télécharger sauvegarde (.json)",
        "backup_restore_lbl": "Restaurer (.json)",
        "backup_apply_btn": "Appliquer",
        "studio_artifacts_word": "artefacts",
        "studio_empty_info": "Aucun code, HTML, SVG ou CSV ici pour l'instant.",
        "studio_version_lbl": "Version",
        "studio_lines_word": "lignes",
        "studio_chars_word": "caractères",
        "studio_rows_lbl": "Lignes",
        "studio_cols_lbl": "Colonnes",
        "studio_json_err": "Erreur JSON — vérifiez dans l'éditeur.",
        "revert_btn": "Rétablir",
        "live_title": "Vesper Live Voix",
        "live_subtitle": "Conversation vocale en temps réel via Gemini Live API.",
        "live_back_btn": "← Retour au chat",
        "live_voice_lbl": "Voix de Vesper",
        "live_autoplay_lbl": "Lecture auto",
        "live_sync_lbl": "Enregistrer au chat",
        "live_mic_lbl": "Appuyez sur le micro, parlez puis arrêtez :",
        "live_transcript_title": "Transcription & Audio",
        "live_clear_btn": "Effacer",
        "live_empty_info": "Utilisez le micro ou écrivez ci-dessous — Vesper répond à la voix.",
        "live_input_ph": "Ou écrivez un message pour une réponse vocale...",
        "live_spinner": "Vesper écoute et répond...",
        "live_orb_speaking": "Vesper parle...",
        "live_orb_listening": "Traitement vocal...",
        "live_orb_ready": "Prêt à parler",
        "quick_key_lbl": "Entrez votre clé API Gemini :",
        "activate_btn": "Activer",
        "invalid_key_warn": "Veuillez saisir une clé valide.",
        "time_just_now": "À l'instant",
        "time_min_ago": "il y a {n} min",
        "time_hr_ago": "il y a {n} h",
        "time_day_ago": "il y a {n} j",
        "persona_general": "Partenaire Général",
        "persona_architect": "Architecte Logiciel",
        "persona_analyst": "Analyste Données",
        "persona_thinker": "Penseur Analytique",
        "persona_writer": "Rédacteur & Stratège",
        "persona_tutor": "Mentor Technique",
        "img_mode_toggle": "Générer / modifier image",
        "img_gen_spinner": "Vesper crée l'image...",
        "img_done_caption": "Image générée",
        "img_dl_btn": "Télécharger PNG",
        "img_err_prefix": "Impossible de générer l'image :",
        "dictate_btn": "Dicter",
        "dictate_lbl": "Enregistrer un message vocal (transcrit et envoie) :",
        "dictate_spinner": "Transcription vocale...",
        "dictate_empty": "Aucune voix détectée, réessayez.",
        "custom_folders_title": "Dossiers de projet",
        "folder_name_lbl": "Nom du dossier",
        "folder_instr_lbl": "Instruction pour ce dossier (optionnel)",
        "folder_add_btn": "Créer le dossier",
        "rule_scope_lbl": "Portée du dossier",
        "scope_all_folders": "Tous les dossiers (global)",
        "thread_folder_lbl": "Dossier du chat",
        "export_menu": "Exporter",
        "export_pdf": "Télécharger PDF (.pdf)",
        "export_docx": "Télécharger Word (.docx)",
        "export_xlsx": "Télécharger Excel (.xlsx)",
        "audit_btn": "Vérifier erreurs",
        "audit_prompt": "Vérifie de manière critique ta réponse précédente. Identifie toute erreur factuelle, faille logique, cas limite ou bug et donne les corrections exactes.",
        "edit_btn": "Modifier",
        "edit_excerpt_lbl": "Mots ou passage précis (optionnel)",
        "edit_excerpt_ph": "Laissez vide pour toute la réponse ou collez un extrait...",
        "edit_shorten_btn": "Raccourcir",
        "edit_formal_btn": "Ton formel",
        "edit_friendly_btn": "Ton plus simple",
        "edit_expand_btn": "Ajouter exemples",
        "edit_trans_lbl": "Traduire en",
        "edit_trans_btn": "Traduire",
        "share_link_lbl": "Lien direct vers ce chat",
        "share_link_help": "Ajoutez ces paramètres à l'URL pour ouvrir directement cette discussion.",
    },
    "pl": {
        "new_chat": "Nowy czat",
        "search_placeholder": "Szukaj w rozmowach...",
        "all_threads": "Wszystkie",
        "pinned_threads": "Przypięte",
        "engineering_threads": "Programowanie",
        "analysis_threads": "Analiza",
        "writing_threads": "Teksty",
        "tab_chat": "Przestrzeń robocza",
        "tab_prompts": "Biblioteka promptów",
        "tab_memory": "Pamięć i dane",
        "persona_label": "Tryb asystenta",
        "model_label": "Model językowy",
        "web_search": "Wyszukiwanie w sieci (Google)",
        "fast_mode": "Błyskawiczna odpowiedź (< 5s)",
        "fast_mode_help": "Wyłącza powolne ukryte myślenie dla szybkich odpowiedzi.",
        "auto_studio": "Otwieraj Studio dla HTML/SVG",
        "show_studio": "Studio artefaktów",
        "hide_studio": "Ukryj studio",
        "attach_label": "Załącz obraz, PDF lub kod",
        "chat_placeholder": "Napisz pytanie do Vespera lub /ui, /svg, /kod...",
        "hero_placeholder": "Zapytaj Vespera",
        "welcome_title": "Co jest dziś w planie?",
        "copy_btn": "Kopiuj",
        "sum_btn": "Podsumuj",
        "simp_btn": "Uprość",
        "quiz_btn": "Mini-quiz",
        "open_studio_btn": "Otwórz w Studiu",
        "export_md": "Eksport .md",
        "sources_title": "Zweryfikowane źródła",
        "thinking_label": "Proces myślenia Vespera",
        "studio_title": "Studio Artefaktów",
        "studio_preview": "Podgląd na żywo",
        "studio_editor": "Edytor kodu",
        "studio_data": "Tabela danych",
        "download_code": "Pobierz plik",
        "no_key_title": "Aktywuj klucz Gemini API",
        "no_key_desc": "Nie wykryto aktywnego klucza w Streamlit Secrets ani zmiennych.",
        "memory_title": "Trwała pamięć projektu",
        "memory_desc": "Włączone reguły są automatycznie dodawane do każdej rozmowy.",
        "backup_title": "Kopia zapasowa",
        "stats_threads": "Rozmowy",
        "stats_messages": "Wiadomości",
        "stats_artifacts": "Artefakty",
        "stats_memory": "Aktywne reguły",
        "live_btn_label": "Live",
        "live_btn_help": "Uruchom tryb głosowy Vesper Live",
        "send_help": "Wyślij",
        "pin_help": "Przypnij / Odepnij",
        "delete_help": "Usuń",
        "expander_tools": "Zmień nazwę / Przestrzeń / API",
        "thread_title_label": "Nazwa rozmowy",
        "workspace_id_label": "ID przestrzeni (autozapis)",
        "workspace_id_help": "Pod tą nazwą Vesper zapisuje Twoje rozmowy.",
        "switch_workspace_btn": "Przełącz przestrzeń",
        "active_keys_label": "Aktywne klucze",
        "no_key_word": "brak",
        "manual_key_label": "Własny klucz Gemini API (opcjonalnie):",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Załącznik",
        "sum_prompt": "Podsumuj poprzednią odpowiedź w 3 najważniejszych punktach.",
        "simp_prompt": "Wyjaśnij poprzednią odpowiedź jeszcze prościej na przykładzie.",
        "quiz_prompt": "Przygotuj 3 pytania sprawdzające do tego tematu.",
        "api_err_prefix": "Błąd odpowiedzi Gemini API:",
        "prompts_subtitle": "Wybierz szablon, dostosuj `[...]` i uruchom jednym kliknięciem.",
        "prompts_search_ph": "Np. SQL, SVG, audyt...",
        "prompts_all_cat": "Wszystkie",
        "prompts_empty": "Brak pasujących szablonów.",
        "prompts_customize": "Edytuj i uruchom",
        "prompts_run": "Uruchom w nowym czacie",
        "rule_title_lbl": "Nazwa reguły",
        "rule_cat_lbl": "Kategoria",
        "rule_body_lbl": "Treść reguły",
        "add_rule_btn": "Dodaj do pamięci",
        "enabled_lbl": "Aktywna",
        "delete_lbl": "Usuń",
        "personal_settings_title": "Ustawienia osobiste modelu",
        "user_name_lbl": "Twoje imię (opcjonalnie)",
        "user_role_lbl": "Twoja rola / branża",
        "custom_instr_lbl": "Stałe instrukcje",
        "temp_lbl": "Kreatywność (Temperature)",
        "persistence_title": "Automatyczny zapis historii",
        "persistence_ready": "Gotowe (zapis automatyczny)",
        "persistence_desc": "Przestrzeń `{ws}` · Ostatni zapis: **{saved}**.",
        "clear_history_btn": "Wyczyść historię na serwerze",
        "backup_dl_btn": "Pobierz kopię (.json)",
        "backup_restore_lbl": "Przywróć z kopii (.json)",
        "backup_apply_btn": "Zastosuj kopię",
        "studio_artifacts_word": "artefaktów",
        "studio_empty_info": "Brak bloków kodu, HTML, SVG lub CSV w tej rozmowie.",
        "studio_version_lbl": "Wersja artefaktu",
        "studio_lines_word": "linii",
        "studio_chars_word": "znaków",
        "studio_rows_lbl": "Wiersze",
        "studio_cols_lbl": "Kolumny",
        "studio_json_err": "Błąd składni JSON — sprawdź w edytorze.",
        "revert_btn": "Przywróć",
        "live_title": "Vesper Live Głos",
        "live_subtitle": "Rozmowa głosowa na żywo przez Gemini Live API.",
        "live_back_btn": "← Wróć do czatu",
        "live_voice_lbl": "Głos Vespera",
        "live_autoplay_lbl": "Autoodtwarzanie",
        "live_sync_lbl": "Zapisuj w czacie",
        "live_mic_lbl": "Kliknij mikrofon, mów i zatrzymaj nagrywanie:",
        "live_transcript_title": "Transkrypcja na żywo i audio",
        "live_clear_btn": "Wyczyść",
        "live_empty_info": "Naciśnij mikrofon lub napisz poniżej — Vesper odpowie głosem.",
        "live_input_ph": "Lub napisz wiadomość, a Vesper odpowie głosem...",
        "live_spinner": "Vesper słucha i odpowiada...",
        "live_orb_speaking": "Vesper mówi...",
        "live_orb_listening": "Przetwarzam głos...",
        "live_orb_ready": "Gotowy do rozmowy",
        "quick_key_lbl": "Wpisz swój klucz Gemini API:",
        "activate_btn": "Aktywuj",
        "invalid_key_warn": "Najpierw wpisz prawidłowy klucz.",
        "time_just_now": "Przed chwilą",
        "time_min_ago": "{n} min temu",
        "time_hr_ago": "{n} godz. temu",
        "time_day_ago": "{n} dn. temu",
        "persona_general": "Partner Ogólny",
        "persona_architect": "Architekt Oprogramowania",
        "persona_analyst": "Analityk Danych",
        "persona_thinker": "Analityk Myślowy",
        "persona_writer": "Redaktor i Strateg",
        "persona_tutor": "Mentor Techniczny",
        "img_mode_toggle": "Generuj / edytuj obraz",
        "img_gen_spinner": "Vesper tworzy obraz...",
        "img_done_caption": "Wygenerowany obraz",
        "img_dl_btn": "Pobierz PNG",
        "img_err_prefix": "Nie udało się utworzyć obrazu:",
        "dictate_btn": "Dyktuj",
        "dictate_lbl": "Nagraj wiadomość głosową (transkrypcja i wysyłka):",
        "dictate_spinner": "Transkrypcja mowy...",
        "dictate_empty": "Nie wykryto mowy, spróbuj ponownie.",
        "custom_folders_title": "Własne foldery projektów",
        "folder_name_lbl": "Nazwa folderu",
        "folder_instr_lbl": "Instrukcja dla folderu (opcjonalnie)",
        "folder_add_btn": "Utwórz folder",
        "rule_scope_lbl": "Zakres folderu",
        "scope_all_folders": "Wszystkie foldery (globalnie)",
        "thread_folder_lbl": "Folder wątku",
        "export_menu": "Eksportuj",
        "export_pdf": "Pobierz PDF (.pdf)",
        "export_docx": "Pobierz Word (.docx)",
        "export_xlsx": "Pobierz Excel (.xlsx)",
        "audit_btn": "Sprawdź błędy",
        "audit_prompt": "Krytycznie sprawdź swoją poprzednią odpowiedź. Wskaż błędy rzeczowe, luki logiczne, brakujące przypadki brzegowe lub błędy w kodzie i podaj poprawki.",
        "edit_btn": "Edytuj",
        "edit_excerpt_lbl": "Wybrane słowa / fragment (opcjonalnie)",
        "edit_excerpt_ph": "Zostaw puste dla całej odpowiedzi lub wklej fragment...",
        "edit_shorten_btn": "Skróć",
        "edit_formal_btn": "Bardziej formalny",
        "edit_friendly_btn": "Przyjaźniejszy ton",
        "edit_expand_btn": "Dodaj przykłady",
        "edit_trans_lbl": "Przetłumacz na",
        "edit_trans_btn": "Przetłumacz",
        "share_link_lbl": "Link do tego wątku",
        "share_link_help": "Dodaj te parametry do adresu URL aplikacji, aby otworzyć dokładnie ten wątek.",
    },
    "hu": {
        "new_chat": "Új beszélgetés",
        "search_placeholder": "Keresés a beszélgetésekben...",
        "all_threads": "Összes",
        "pinned_threads": "Kitűzött",
        "engineering_threads": "Fejlesztés",
        "analysis_threads": "Elemzés",
        "writing_threads": "Szövegek",
        "tab_chat": "Munkaterület",
        "tab_prompts": "Prompt könyvtár",
        "tab_memory": "Memória és adatok",
        "persona_label": "Asszisztens mód",
        "model_label": "Nyelvi modell",
        "web_search": "Webes keresés (Google)",
        "fast_mode": "Villámgyors válasz (< 5s)",
        "fast_mode_help": "Optimalizált mód az azonnali válaszadáshoz.",
        "auto_studio": "Stúdió automatikus megnyitása HTML/SVG-nél",
        "show_studio": "Stúdió",
        "hide_studio": "Stúdió elrejtése",
        "attach_label": "Kép, PDF vagy kód csatolása",
        "chat_placeholder": "Írj feladatot Vespernek vagy /ui, /svg, /kod...",
        "hero_placeholder": "Kérdezd Vespert",
        "welcome_title": "Mi van ma napirenden?",
        "copy_btn": "Másolás",
        "sum_btn": "Összegzés",
        "simp_btn": "Egyszerűsítés",
        "quiz_btn": "Minikvíz",
        "open_studio_btn": "Megnyitás Stúdióban",
        "export_md": "Export .md",
        "sources_title": "Ellenőrzött források",
        "thinking_label": "Vesper gondolatmenete",
        "studio_title": "Artefakt Stúdió",
        "studio_preview": "Élő előnézet",
        "studio_editor": "Forrásszerkesztő",
        "studio_data": "Táblázat",
        "download_code": "Fájl letöltése",
        "no_key_title": "Gemini API kulcs csatlakoztatása",
        "no_key_desc": "Nem található aktív API kulcs a Secrets vagy környezeti változók között.",
        "memory_title": "Állandó projektmemória",
        "memory_desc": "Az aktív szabályok minden beszélgetéshez csatolódnak.",
        "backup_title": "Biztonsági mentés",
        "stats_threads": "Beszélgetések",
        "stats_messages": "Üzenetek",
        "stats_artifacts": "Artefaktok",
        "stats_memory": "Aktív szabályok",
        "live_btn_label": "Live",
        "live_btn_help": "Vesper Live hangmód indítása",
        "send_help": "Küldés",
        "pin_help": "Kitűzés / Levétel",
        "delete_help": "Törlés",
        "expander_tools": "Átnevezés / Munkatér / API",
        "thread_title_label": "Beszélgetés címe",
        "workspace_id_label": "Munkatér ID (automatikus mentés)",
        "workspace_id_help": "Vesper ezen a néven menti a beszélgetéseket.",
        "switch_workspace_btn": "Váltás",
        "active_keys_label": "Aktív kulcsok",
        "no_key_word": "nincs",
        "manual_key_label": "Saját Gemini API kulcs:",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Melléklet",
        "sum_prompt": "Foglald össze az előző választ 3 fő pontban.",
        "simp_prompt": "Magyarázd el egyszerűbben egy gyakorlati példával.",
        "quiz_prompt": "Készíts 3 rövid ellenőrző kérdést a témából.",
        "api_err_prefix": "Gemini API hiba:",
        "prompts_subtitle": "Válassz sablont, módosítsd `[...]` részeket és indítsd egy kattintással.",
        "prompts_search_ph": "Pl. SQL, SVG, audit...",
        "prompts_all_cat": "Összes",
        "prompts_empty": "Nincs találat.",
        "prompts_customize": "Szerkesztés és indítás",
        "prompts_run": "Indítás új beszélgetésben",
        "rule_title_lbl": "Szabály neve",
        "rule_cat_lbl": "Kategória",
        "rule_body_lbl": "Szabály tartalma",
        "add_rule_btn": "Hozzáadás",
        "enabled_lbl": "Aktív",
        "delete_lbl": "Törlés",
        "personal_settings_title": "Személyes modellbeállítások",
        "user_name_lbl": "Neved (opcionális)",
        "user_role_lbl": "Szerepkör / terület",
        "custom_instr_lbl": "Állandó utasítások",
        "temp_lbl": "Kreativitás (Temperature)",
        "persistence_title": "Automatikus mentés",
        "persistence_ready": "Aktív",
        "persistence_desc": "Munkatér `{ws}` · Utolsó mentés: **{saved}**.",
        "clear_history_btn": "Szerver előzmények törlése",
        "backup_dl_btn": "Mentés letöltése (.json)",
        "backup_restore_lbl": "Visszaállítás (.json)",
        "backup_apply_btn": "Alkalmaz",
        "studio_artifacts_word": "artefakt",
        "studio_empty_info": "Még nincs kód, HTML, SVG vagy CSV blokk.",
        "studio_version_lbl": "Verzió",
        "studio_lines_word": "sor",
        "studio_chars_word": "karakter",
        "studio_rows_lbl": "Sorok",
        "studio_cols_lbl": "Oszlopok",
        "studio_json_err": "JSON szintaxishiba.",
        "revert_btn": "Visszaállítás",
        "live_title": "Vesper Live Hang",
        "live_subtitle": "Valós idejű hangbeszélgetés a Gemini Live API segítségével.",
        "live_back_btn": "← Vissza a chathez",
        "live_voice_lbl": "Vesper hangja",
        "live_autoplay_lbl": "Automatikus lejátszás",
        "live_sync_lbl": "Mentés a chatbe",
        "live_mic_lbl": "Nyomd meg a mikrofont és beszélj:",
        "live_transcript_title": "Élő átirat és hang",
        "live_clear_btn": "Törlés",
        "live_empty_info": "Használd a mikrofont vagy írj alább — Vesper hanggal válaszol.",
        "live_input_ph": "Vagy írj üzenetet hangválaszhoz...",
        "live_spinner": "Vesper figyel és válaszol...",
        "live_orb_speaking": "Vesper beszél...",
        "live_orb_listening": "Feldolgozás...",
        "live_orb_ready": "Készen áll",
        "quick_key_lbl": "Add meg a Gemini API kulcsot:",
        "activate_btn": "Aktiválás",
        "invalid_key_warn": "Adj meg érvényes kulcsot.",
        "time_just_now": "Épp most",
        "time_min_ago": "{n} perce",
        "time_hr_ago": "{n} órája",
        "time_day_ago": "{n} napja",
        "persona_general": "Általános Partner",
        "persona_architect": "Szoftverarchitekt",
        "persona_analyst": "Adatelemző",
        "persona_thinker": "Mélygondolkodó",
        "persona_writer": "Szerkesztő",
        "persona_tutor": "Mentor",
        "img_mode_toggle": "Kép létrehozása / szerkesztése",
        "img_gen_spinner": "A Vesper elkészíti a képet...",
        "img_done_caption": "Létrehozott kép",
        "img_dl_btn": "PNG letöltése",
        "img_err_prefix": "Nem sikerült elkészíteni a képet:",
        "dictate_btn": "Diktálás",
        "dictate_lbl": "Hangüzenet rögzítése (átírás és küldés):",
        "dictate_spinner": "Beszéd átírása...",
        "dictate_empty": "Nem észlelhető beszéd, próbáld újra.",
        "custom_folders_title": "Egyéni projektmappák",
        "folder_name_lbl": "Mappa neve",
        "folder_instr_lbl": "Utasítás ehhez a mappához (opcionális)",
        "folder_add_btn": "Mappa létrehozása",
        "rule_scope_lbl": "Mappa hatóköre",
        "scope_all_folders": "Minden mappa (globális)",
        "thread_folder_lbl": "Beszélgetés mappája",
        "export_menu": "Exportálás",
        "export_pdf": "PDF letöltése (.pdf)",
        "export_docx": "Word letöltése (.docx)",
        "export_xlsx": "Excel letöltése (.xlsx)",
        "audit_btn": "Hibák ellenőrzése",
        "audit_prompt": "Kritikusan ellenőrizd az előző válaszodat. Keresd meg a tárgyi hibákat, logikai hiányosságokat vagy kód-/számítási hibákat, és add meg a javításokat.",
        "edit_btn": "Szerkesztés",
        "edit_excerpt_lbl": "Konkrét szavak / részlet (opcionális)",
        "edit_excerpt_ph": "Hagyd üresen a teljes válaszhoz vagy illessz be egy részt...",
        "edit_shorten_btn": "Rövidítés",
        "edit_formal_btn": "Hivatalosabb",
        "edit_friendly_btn": "Barátságosabb",
        "edit_expand_btn": "Példák hozzáadása",
        "edit_trans_lbl": "Fordítás erre:",
        "edit_trans_btn": "Fordítás",
        "share_link_lbl": "Közvetlen hivatkozás",
        "share_link_help": "Illeszd ezeket a paramétereket az alkalmazás URL-je végére.",
    },
    "it": {
        "new_chat": "Nuova chat",
        "search_placeholder": "Cerca nelle chat...",
        "all_threads": "Tutte",
        "pinned_threads": "Fissate",
        "engineering_threads": "Sviluppo",
        "analysis_threads": "Analisi",
        "writing_threads": "Testi",
        "tab_chat": "Spazio di lavoro",
        "tab_prompts": "Libreria prompt",
        "tab_memory": "Memoria e dati",
        "persona_label": "Modalità assistente",
        "model_label": "Modello linguistico",
        "web_search": "Ricerca Web (Google)",
        "fast_mode": "Risposta rapida (< 5s)",
        "fast_mode_help": "Ottimizza la risposta per latenza inferiore a 5 secondi.",
        "auto_studio": "Apri Studio con HTML/SVG",
        "show_studio": "Studio artefatti",
        "hide_studio": "Nascondi Studio",
        "attach_label": "Allega immagine, PDF o codice",
        "chat_placeholder": "Chiedi a Vesper o usa /ui, /svg, /kod...",
        "hero_placeholder": "Chiedi a Vesper",
        "welcome_title": "Cosa c'è in programma oggi?",
        "copy_btn": "Copia",
        "sum_btn": "Riassumi",
        "simp_btn": "Semplifica",
        "quiz_btn": "Mini-quiz",
        "open_studio_btn": "Apri nello Studio",
        "export_md": "Esporta .md",
        "sources_title": "Fonti web verificate",
        "thinking_label": "Ragionamento di Vesper",
        "studio_title": "Studio Artefatti",
        "studio_preview": "Anteprima live",
        "studio_editor": "Editor codice",
        "studio_data": "Tabella dati",
        "download_code": "Scarica file",
        "no_key_title": "Connetti chiave API Gemini",
        "no_key_desc": "Nessuna chiave API attiva rilevata.",
        "memory_title": "Memoria Persistente",
        "memory_desc": "Le regole attive vengono incluse in ogni chat.",
        "backup_title": "Backup e ripristino",
        "stats_threads": "Chat",
        "stats_messages": "Messaggi",
        "stats_artifacts": "Artefatti",
        "stats_memory": "Regole attive",
        "live_btn_label": "Live",
        "live_btn_help": "Avvia modalità vocale Vesper Live",
        "send_help": "Invia",
        "pin_help": "Fissa / Rimuovi",
        "delete_help": "Elimina",
        "expander_tools": "Rinomina / Spazio / API",
        "thread_title_label": "Titolo chat",
        "workspace_id_label": "ID spazio (salvataggio auto)",
        "workspace_id_help": "Vesper salva automaticamente le chat con questo ID.",
        "switch_workspace_btn": "Cambia spazio",
        "active_keys_label": "Chiavi attive",
        "no_key_word": "nessuna",
        "manual_key_label": "Chiave API Gemini (opzionale):",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Allegato",
        "sum_prompt": "Riassumi la risposta precedente in 3 punti chiave.",
        "simp_prompt": "Spiega la risposta precedente in modo più semplice con un esempio.",
        "quiz_prompt": "Prepara 3 domande rapide su quanto hai appena spiegato.",
        "api_err_prefix": "Errore API Gemini:",
        "prompts_subtitle": "Scegli un modello e avvia con un clic.",
        "prompts_search_ph": "Es. SQL, SVG, audit...",
        "prompts_all_cat": "Tutte",
        "prompts_empty": "Nessun modello trovato.",
        "prompts_customize": "Modifica e avvia",
        "prompts_run": "Avvia in nuova chat",
        "rule_title_lbl": "Titolo regola",
        "rule_cat_lbl": "Categoria",
        "rule_body_lbl": "Contenuto",
        "add_rule_btn": "Aggiungi",
        "enabled_lbl": "Attiva",
        "delete_lbl": "Elimina",
        "personal_settings_title": "Impostazioni personali",
        "user_name_lbl": "Nome (opzionale)",
        "user_role_lbl": "Ruolo / settore",
        "custom_instr_lbl": "Istruzioni permanenti",
        "temp_lbl": "Creatività (Temperature)",
        "persistence_title": "Salvataggio automatico",
        "persistence_ready": "Pronto",
        "persistence_desc": "Spazio `{ws}` · Ultimo salvataggio: **{saved}**.",
        "clear_history_btn": "Cancella cronologia server",
        "backup_dl_btn": "Scarica backup (.json)",
        "backup_restore_lbl": "Ripristina (.json)",
        "backup_apply_btn": "Applica",
        "studio_artifacts_word": "artefatti",
        "studio_empty_info": "Nessun codice, HTML, SVG o CSV trovato.",
        "studio_version_lbl": "Versione",
        "studio_lines_word": "righe",
        "studio_chars_word": "caratteri",
        "studio_rows_lbl": "Righe",
        "studio_cols_lbl": "Colonne",
        "studio_json_err": "Errore JSON.",
        "revert_btn": "Ripristina",
        "live_title": "Vesper Live Voce",
        "live_subtitle": "Conversazione vocale in tempo reale con Gemini Live API.",
        "live_back_btn": "← Torna alla chat",
        "live_voice_lbl": "Voce di Vesper",
        "live_autoplay_lbl": "Riproduzione auto",
        "live_sync_lbl": "Salva nella chat",
        "live_mic_lbl": "Tocca il microfono e parla:",
        "live_transcript_title": "Trascrizione e audio",
        "live_clear_btn": "Pulisci",
        "live_empty_info": "Usa il microfono o scrivi qui sotto.",
        "live_input_ph": "Oppure scrivi per una risposta vocale...",
        "live_spinner": "Vesper sta ascoltando...",
        "live_orb_speaking": "Vesper parla...",
        "live_orb_listening": "Elaborazione...",
        "live_orb_ready": "Pronto",
        "quick_key_lbl": "Inserisci chiave API Gemini:",
        "activate_btn": "Attiva",
        "invalid_key_warn": "Inserisci una chiave valida.",
        "time_just_now": "Proprio ora",
        "time_min_ago": "{n} min fa",
        "time_hr_ago": "{n} h fa",
        "time_day_ago": "{n} g fa",
        "persona_general": "Partner Generale",
        "persona_architect": "Architetto Software",
        "persona_analyst": "Analista Dati",
        "persona_thinker": "Pensatore Profondo",
        "persona_writer": "Redattore & Stratega",
        "persona_tutor": "Mentore Tecnico",
        "img_mode_toggle": "Genera / modifica immagine",
        "img_gen_spinner": "Vesper sta creando l'immagine...",
        "img_done_caption": "Immagine generata",
        "img_dl_btn": "Scarica PNG",
        "img_err_prefix": "Impossibile generare l'immagine:",
        "dictate_btn": "Detta",
        "dictate_lbl": "Registra nota vocale (trascrive e invia):",
        "dictate_spinner": "Trascrizione in corso...",
        "dictate_empty": "Nessuna voce rilevata, riprova.",
        "custom_folders_title": "Cartelle di progetto",
        "folder_name_lbl": "Nome cartella",
        "folder_instr_lbl": "Istruzione per questa cartella (opzionale)",
        "folder_add_btn": "Crea cartella",
        "rule_scope_lbl": "Ambito cartella",
        "scope_all_folders": "Tutte le cartelle (globale)",
        "thread_folder_lbl": "Cartella della chat",
        "export_menu": "Esporta",
        "export_pdf": "Scarica PDF (.pdf)",
        "export_docx": "Scarica Word (.docx)",
        "export_xlsx": "Scarica Excel (.xlsx)",
        "audit_btn": "Controlla errori",
        "audit_prompt": "Verifica criticamente la tua risposta precedente. Individua errori fattuali, lacune logiche, casi limite o bug e fornisci le correzioni esatte.",
        "edit_btn": "Modifica",
        "edit_excerpt_lbl": "Parole o brano specifico (opzionale)",
        "edit_excerpt_ph": "Lascia vuoto per tutta la risposta o incolla un estratto...",
        "edit_shorten_btn": "Accorcia",
        "edit_formal_btn": "Tono formale",
        "edit_friendly_btn": "Tono cordiale",
        "edit_expand_btn": "Aggiungi esempi",
        "edit_trans_lbl": "Traduci in",
        "edit_trans_btn": "Traduci",
        "share_link_lbl": "Link diretto alla chat",
        "share_link_help": "Aggiungi questi parametri all'URL dell'app per aprire questa chat.",
    },
    "uk": {
        "new_chat": "Новий чат",
        "search_placeholder": "Пошук у чатах...",
        "all_threads": "Усі",
        "pinned_threads": "Закріплені",
        "engineering_threads": "Розробка",
        "analysis_threads": "Аналіз",
        "writing_threads": "Тексти",
        "tab_chat": "Робочий простір",
        "tab_prompts": "Бібліотека промптів",
        "tab_memory": "Пам'ять і дані",
        "persona_label": "Режим асистента",
        "model_label": "Мовна модель",
        "web_search": "Пошук в Інтернеті (Google)",
        "fast_mode": "Швидка відповідь (< 5с)",
        "fast_mode_help": "Оптимізує модель для миттєвих відповідей.",
        "auto_studio": "Автоматично відкривати Студію для HTML/SVG",
        "show_studio": "Студія артефактів",
        "hide_studio": "Сховати студію",
        "attach_label": "Додати зображення, PDF або код",
        "chat_placeholder": "Напишіть Vesper завдання або /ui, /svg, /kod...",
        "hero_placeholder": "Запитайте Vesper",
        "welcome_title": "Що сьогодні на порядку денному?",
        "copy_btn": "Копіювати",
        "sum_btn": "Підсумувати",
        "simp_btn": "Спростити",
        "quiz_btn": "Міні-вікторина",
        "open_studio_btn": "Відкрити в Студії",
        "export_md": "Експорт .md",
        "sources_title": "Перевірені джерела",
        "thinking_label": "Хід думок Vesper",
        "studio_title": "Студія Артефактів",
        "studio_preview": "Живий перегляд",
        "studio_editor": "Редактор коду",
        "studio_data": "Таблиця даних",
        "download_code": "Завантажити файл",
        "no_key_title": "Підключити ключ Gemini API",
        "no_key_desc": "Активний ключ API не знайдено.",
        "memory_title": "Постійна пам'ять проєкту",
        "memory_desc": "Активні правила додаються до контексту кожного чату.",
        "backup_title": "Резервна копія",
        "stats_threads": "Чати",
        "stats_messages": "Повідомлення",
        "stats_artifacts": "Артефакти",
        "stats_memory": "Активні правила",
        "live_btn_label": "Live",
        "live_btn_help": "Запустити голосовий режим Vesper Live",
        "send_help": "Надіслати",
        "pin_help": "Закріпити / Відкріпити",
        "delete_help": "Видалити",
        "expander_tools": "Перейменувати / Простір / API",
        "thread_title_label": "Назва чату",
        "workspace_id_label": "ID простору (автозбереження)",
        "workspace_id_help": "Під цим ID автоматично зберігаються ваші чати.",
        "switch_workspace_btn": "Перемкнути",
        "active_keys_label": "Активні ключі",
        "no_key_word": "немає",
        "manual_key_label": "Власний ключ Gemini API:",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Вкладення",
        "sum_prompt": "Підсумуй попередню відповідь у 3 головних пунктах.",
        "simp_prompt": "Поясни попередню відповідь простіше на прикладі.",
        "quiz_prompt": "Створи 3 контрольні запитання до цієї теми.",
        "api_err_prefix": "Помилка Gemini API:",
        "prompts_subtitle": "Оберіть шаблон і запустіть в один клік.",
        "prompts_search_ph": "Напр. SQL, SVG, аудит...",
        "prompts_all_cat": "Усі",
        "prompts_empty": "Шаблонів не знайдено.",
        "prompts_customize": "Змінити і запустити",
        "prompts_run": "Запустити в новому чаті",
        "rule_title_lbl": "Назва правила",
        "rule_cat_lbl": "Категорія",
        "rule_body_lbl": "Зміст",
        "add_rule_btn": "Додати",
        "enabled_lbl": "Активне",
        "delete_lbl": "Видалити",
        "personal_settings_title": "Особисті налаштування",
        "user_name_lbl": "Ваше ім'я (необов'язково)",
        "user_role_lbl": "Ваша роль",
        "custom_instr_lbl": "Постійні інструкції",
        "temp_lbl": "Креативність (Temperature)",
        "persistence_title": "Автоматичне збереження",
        "persistence_ready": "Активне",
        "persistence_desc": "Простір `{ws}` · Збережено: **{saved}**.",
        "clear_history_btn": "Очистити історію на сервері",
        "backup_dl_btn": "Завантажити копію (.json)",
        "backup_restore_lbl": "Відновити (.json)",
        "backup_apply_btn": "Застосувати",
        "studio_artifacts_word": "артефактів",
        "studio_empty_info": "Поки немає коду, HTML, SVG або CSV.",
        "studio_version_lbl": "Версія",
        "studio_lines_word": "рядків",
        "studio_chars_word": "символів",
        "studio_rows_lbl": "Рядки",
        "studio_cols_lbl": "Стовпці",
        "studio_json_err": "Помилка синтаксису JSON.",
        "revert_btn": "Відновити",
        "live_title": "Vesper Live Голос",
        "live_subtitle": "Голосовий діалог у реальному часі через Gemini Live API.",
        "live_back_btn": "← Назад до чату",
        "live_voice_lbl": "Голос Vesper",
        "live_autoplay_lbl": "Автовідтворення",
        "live_sync_lbl": "Зберігати в чат",
        "live_mic_lbl": "Натисніть мікрофон та говоріть:",
        "live_transcript_title": "Живий запис і аудіо",
        "live_clear_btn": "Очистити",
        "live_empty_info": "Натисніть мікрофон або напишіть нижче.",
        "live_input_ph": "Або напишіть повідомлення для голосової відповіді...",
        "live_spinner": "Vesper слухає та відповідає...",
        "live_orb_speaking": "Vesper говорить...",
        "live_orb_listening": "Обробка голосу...",
        "live_orb_ready": "Готовий до розмови",
        "quick_key_lbl": "Введіть ключ Gemini API:",
        "activate_btn": "Активувати",
        "invalid_key_warn": "Спочатку введіть дійсний ключ.",
        "time_just_now": "Щойно",
        "time_min_ago": "{n} хв тому",
        "time_hr_ago": "{n} год тому",
        "time_day_ago": "{n} дн тому",
        "persona_general": "Універсальний партнер",
        "persona_architect": "Архітектор ПЗ",
        "persona_analyst": "Аналітик даних",
        "persona_thinker": "Глибокий мислитель",
        "persona_writer": "Редактор і стратег",
        "persona_tutor": "Технічний ментор",
        "img_mode_toggle": "Створити / змінити зображення",
        "img_gen_spinner": "Vesper створює зображення...",
        "img_done_caption": "Згенероване зображення",
        "img_dl_btn": "Завантажити PNG",
        "img_err_prefix": "Не вдалося створити зображення:",
        "dictate_btn": "Диктувати",
        "dictate_lbl": "Записати голосове повідомлення (розшифрує і надішле):",
        "dictate_spinner": "Розпізнавання мовлення...",
        "dictate_empty": "Мовлення не виявлено, спробуйте ще раз.",
        "custom_folders_title": "Власні папки проєктів",
        "folder_name_lbl": "Назва папки",
        "folder_instr_lbl": "Інструкція для папки (необов'язково)",
        "folder_add_btn": "Створити папку",
        "rule_scope_lbl": "Область папки",
        "scope_all_folders": "Усі папки (глобально)",
        "thread_folder_lbl": "Папка розмови",
        "export_menu": "Експорт",
        "export_pdf": "Завантажити PDF (.pdf)",
        "export_docx": "Завантажити Word (.docx)",
        "export_xlsx": "Завантажити Excel (.xlsx)",
        "audit_btn": "Перевірити помилки",
        "audit_prompt": "Критично перевір свою попередню відповідь. Знайди можливі фактичні помилки, логічні прогалини або помилки в коді та надай виправлення.",
        "edit_btn": "Змінити",
        "edit_excerpt_lbl": "Конкретні слова / фрагмент (необов'язково)",
        "edit_excerpt_ph": "Залиште порожнім для всієї відповіді або вставте уривок...",
        "edit_shorten_btn": "Скоротити",
        "edit_formal_btn": "Офіційний тон",
        "edit_friendly_btn": "Простіший тон",
        "edit_expand_btn": "Додати приклади",
        "edit_trans_lbl": "Перекласти на",
        "edit_trans_btn": "Перекласти",
        "share_link_lbl": "Посилання на розмову",
        "share_link_help": "Додайте ці параметри до адреси додатка, щоб відкрити цей чат.",
    },
    "ru": {
        "new_chat": "Новый чат",
        "search_placeholder": "Поиск в чатах...",
        "all_threads": "Все",
        "pinned_threads": "Закреплённые",
        "engineering_threads": "Разработка",
        "analysis_threads": "Анализ",
        "writing_threads": "Тексты",
        "tab_chat": "Рабочее пространство",
        "tab_prompts": "Библиотека промптов",
        "tab_memory": "Память и данные",
        "persona_label": "Режим ассистента",
        "model_label": "Языковая модель",
        "web_search": "Поиск в сети (Google)",
        "fast_mode": "Быстрый ответ (< 5с)",
        "fast_mode_help": "Оптимизирует модель для мгновенного отклика.",
        "auto_studio": "Автооткрытие Студии для HTML/SVG",
        "show_studio": "Студия артефактов",
        "hide_studio": "Скрыть студию",
        "attach_label": "Прикрепить фото, PDF или код",
        "chat_placeholder": "Напишите Vesper задачу или /ui, /svg, /kod...",
        "hero_placeholder": "Спросите Vesper",
        "welcome_title": "Что сегодня в планах?",
        "copy_btn": "Копировать",
        "sum_btn": "Кратко",
        "simp_btn": "Упростить",
        "quiz_btn": "Мини-тест",
        "open_studio_btn": "Открыть в Студии",
        "export_md": "Экспорт .md",
        "sources_title": "Проверенные источники",
        "thinking_label": "Ход рассуждений Vesper",
        "studio_title": "Студия Артефактов",
        "studio_preview": "Предпросмотр",
        "studio_editor": "Редактор кода",
        "studio_data": "Таблица данных",
        "download_code": "Скачать файл",
        "no_key_title": "Подключить ключ Gemini API",
        "no_key_desc": "Активный ключ API не найден.",
        "memory_title": "Постоянная память проекта",
        "memory_desc": "Активные правила добавляются в контекст каждого чата.",
        "backup_title": "Резервная копия",
        "stats_threads": "Чаты",
        "stats_messages": "Сообщения",
        "stats_artifacts": "Артефакты",
        "stats_memory": "Активные правила",
        "live_btn_label": "Live",
        "live_btn_help": "Запустить голосовой режим Vesper Live",
        "send_help": "Отправить",
        "pin_help": "Закрепить / Открепить",
        "delete_help": "Удалить",
        "expander_tools": "Переименовать / Пространство / API",
        "thread_title_label": "Название чата",
        "workspace_id_label": "ID пространства (автосохранение)",
        "workspace_id_help": "Под этим ID автоматически сохраняются чаты.",
        "switch_workspace_btn": "Переключить",
        "active_keys_label": "Активные ключи",
        "no_key_word": "нет",
        "manual_key_label": "Свой ключ Gemini API:",
        "subtitle_ws": "Workspace · Studio",
        "attachment_lbl": "Вложение",
        "sum_prompt": "Кратко обобщи предыдущий ответ в 3 главных пунктах.",
        "simp_prompt": "Объясни предыдущий ответ проще на конкретном примере.",
        "quiz_prompt": "Составь 3 проверочных вопроса по этой теме.",
        "api_err_prefix": "Ошибка Gemini API:",
        "prompts_subtitle": "Выберите шаблон и запустите в один клик.",
        "prompts_search_ph": "Напр. SQL, SVG, аудит...",
        "prompts_all_cat": "Все",
        "prompts_empty": "Шаблоны не найдены.",
        "prompts_customize": "Изменить и запустить",
        "prompts_run": "Запустить в новом чате",
        "rule_title_lbl": "Название правила",
        "rule_cat_lbl": "Категория",
        "rule_body_lbl": "Содержание",
        "add_rule_btn": "Добавить",
        "enabled_lbl": "Активно",
        "delete_lbl": "Удалить",
        "personal_settings_title": "Личные настройки",
        "user_name_lbl": "Ваше имя (необязательно)",
        "user_role_lbl": "Ваша роль",
        "custom_instr_lbl": "Постоянные инструкции",
        "temp_lbl": "Креативность (Temperature)",
        "persistence_title": "Автоматическое сохранение",
        "persistence_ready": "Активно",
        "persistence_desc": "Пространство `{ws}` · Сохранено: **{saved}**.",
        "clear_history_btn": "Очистить историю на сервере",
        "backup_dl_btn": "Скачать копию (.json)",
        "backup_restore_lbl": "Восстановить (.json)",
        "backup_apply_btn": "Применить",
        "studio_artifacts_word": "артефактов",
        "studio_empty_info": "Пока нет блоков кода, HTML, SVG или CSV.",
        "studio_version_lbl": "Версия",
        "studio_lines_word": "строк",
        "studio_chars_word": "символов",
        "studio_rows_lbl": "Строки",
        "studio_cols_lbl": "Столбцы",
        "studio_json_err": "Ошибка синтаксиса JSON.",
        "revert_btn": "Восстановить",
        "live_title": "Vesper Live Голос",
        "live_subtitle": "Голосовой диалог в реальном времени через Gemini Live API.",
        "live_back_btn": "← Назад в чат",
        "live_voice_lbl": "Голос Vesper",
        "live_autoplay_lbl": "Автовоспроизведение",
        "live_sync_lbl": "Сохранять в чат",
        "live_mic_lbl": "Нажмите на микрофон и говорите:",
        "live_transcript_title": "Живая транскрипция и аудио",
        "live_clear_btn": "Очистить",
        "live_empty_info": "Нажмите микрофон или напишите ниже.",
        "live_input_ph": "Или напишите сообщение для голосового ответа...",
        "live_spinner": "Vesper слушает и отвечает...",
        "live_orb_speaking": "Vesper говорит...",
        "live_orb_listening": "Обработка голоса...",
        "live_orb_ready": "Готов к разговору",
        "quick_key_lbl": "Введите ключ Gemini API:",
        "activate_btn": "Активировать",
        "invalid_key_warn": "Сначала введите корректный ключ.",
        "time_just_now": "Только что",
        "time_min_ago": "{n} мин назад",
        "time_hr_ago": "{n} ч назад",
        "time_day_ago": "{n} дн назад",
        "persona_general": "Универсальный партнёр",
        "persona_architect": "Архитектор ПО",
        "persona_analyst": "Аналитик данных",
        "persona_thinker": "Глубокий мыслитель",
        "persona_writer": "Редактор и стратег",
        "persona_tutor": "Технический ментор",
        "img_mode_toggle": "Создать / изменить изображение",
        "img_gen_spinner": "Vesper создаёт изображение...",
        "img_done_caption": "Сгенерированное изображение",
        "img_dl_btn": "Скачать PNG",
        "img_err_prefix": "Не удалось создать изображение:",
        "dictate_btn": "Диктовать",
        "dictate_lbl": "Записать голосовое сообщение (расшифрует и отправит):",
        "dictate_spinner": "Распознаю речь...",
        "dictate_empty": "Речь не распознана, попробуйте ещё раз.",
        "custom_folders_title": "Свои папки проектов",
        "folder_name_lbl": "Название папки",
        "folder_instr_lbl": "Инструкция для папки (необязательно)",
        "folder_add_btn": "Создать папку",
        "rule_scope_lbl": "Папка (область памяти)",
        "scope_all_folders": "Все папки (глобально)",
        "thread_folder_lbl": "Папка диалога",
        "export_menu": "Экспорт",
        "export_pdf": "Скачать PDF (.pdf)",
        "export_docx": "Скачать Word (.docx)",
        "export_xlsx": "Скачать Excel (.xlsx)",
        "audit_btn": "Проверить ошибки",
        "audit_prompt": "Критически проверь свой предыдущий ответ. Найди фактические ошибки, логические пробелы, неучтённые крайние случаи или ошибки в коде и укажи исправления.",
        "edit_btn": "Изменить",
        "edit_excerpt_lbl": "Отдельные слова / фрагмент (необязательно)",
        "edit_excerpt_ph": "Оставьте пустым для всего ответа или вставьте фрагмент...",
        "edit_shorten_btn": "Сократить",
        "edit_formal_btn": "Официальный тон",
        "edit_friendly_btn": "Проще и теплее",
        "edit_expand_btn": "Добавить примеры",
        "edit_trans_lbl": "Перевести на",
        "edit_trans_btn": "Перевести",
        "share_link_lbl": "Ссылка на диалог",
        "share_link_help": "Добавьте эти параметры к URL приложения для прямого открытия чата.",
    },
}


def get_i18n(locale: str) -> Dict[str, str]:
    """Vráti kompletný slovník rozhrania pre daný jazyk (vrátane dynamických prekladov)."""
    dyn = st.session_state.get("vesper_dynamic_i18n", {})
    base = dict(I18N.get("en", {}))
    if locale in I18N:
        base.update(I18N[locale])
    elif isinstance(dyn, dict) and isinstance(dyn.get(locale), dict):
        base.update(dyn[locale])
    return base


def get_persona_label(persona_key: str, locale: str) -> str:
    """Vráti lokalizovaný názov režimu asistenta."""
    t = get_i18n(locale)
    k = f"persona_{persona_key}"
    if k in t:
        return t[k]
    p = PERSONAS.get(persona_key, PERSONAS["general"])
    return p["label_sk" if locale == "sk" else "label_en"]


def get_language_name(code: str) -> str:
    """Vráti čitateľný názov jazyka pre systémovú inštrukciu Gemini."""
    return LANGUAGE_NAMES.get(code, code.upper())


def detect_language_from_text(text: str, fallback_locale: str = "sk") -> str:
    """Rýchla (<0.2 ms) detekcia jazyka správy používateľa pre automatické prepnutie celého UI."""
    cleaned = re.sub(r"```[\s\S]*?```", " ", text or "")
    cleaned = re.sub(r"^\s*/(?:ui|svg|kod|tabulka|zhrnutie|kviz)\b", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"https?://\S+", " ", cleaned).strip()
    if not cleaned:
        return fallback_locale

    # 1. Nepolatinové písma (okamžitá presná detekcia)
    if re.search(r"[\u3040-\u30ff]", cleaned):
        return "ja"
    if re.search(r"[\uac00-\ud7af]", cleaned):
        return "ko"
    if re.search(r"[\u4e00-\u9fff]", cleaned):
        return "zh"
    if re.search(r"[\u0600-\u06ff]", cleaned):
        return "ar"
    if re.search(r"[іїєґІЇЄҐ]", cleaned):
        return "uk"
    if re.search(r"[а-яА-ЯёЁ]", cleaned):
        return "ru"

    low = cleaned.lower()
    words = re.findall(r"[a-záčďéěíĺľňóôöőŕřšťúůüűýžłćśźżńñ¿¡àèêîûçãõ]+", low)
    if not words:
        return fallback_locale

    scores: Dict[str, int] = {
        "sk": 0, "cs": 0, "en": 0, "de": 0, "es": 0,
        "fr": 0, "pl": 0, "hu": 0, "it": 0,
    }

    # Jednoznačné znaky
    if any(c in low for c in "ôäĺľŕ"):
        scores["sk"] += 5
    if any(c in low for c in "ěěřů"):
        scores["cs"] += 6
    if any(c in low for c in "ß"):
        scores["de"] += 6
    if any(c in low for c in "üö") and not any(c in low for c in "őű"):
        scores["de"] += 2
    if any(c in low for c in "őű"):
        scores["hu"] += 7
    if any(c in low for c in "łćśźżńąę"):
        scores["pl"] += 6
    if any(c in low for c in "ñ¿¡"):
        scores["es"] += 6
    if any(c in low for c in "çœàèêîû"):
        scores["fr"] += 3

    lex: Dict[str, set[str]] = {
        "sk": {
            "ako", "prečo", "preco", "čo", "co", "kde", "kedy", "niečo", "nieco",
            "prosím", "prosim", "ďakujem", "dakujem", "ahoj", "čau", "cau", "som",
            "sme", "ste", "sú", "su", "môžeš", "mozes", "sprav", "vytvor", "napíš",
            "napis", "povedz", "vysvetli", "lebo", "alebo", "keď", "ked", "ešte",
            "este", "tiež", "tiez", "tento", "toto", "takže", "takze", "veľmi",
            "velmi", "dobrý", "dobry", "slovensky", "rozhovor", "pre", "akože",
            "chcem", "aby", "odpovedal", "zmenil", "jazyk", "funguje", "pomôž", "pomoz",
        },
        "cs": {
            "proč", "proc", "jak", "udělej", "udelej", "napiš", "děkuji", "dekuji",
            "ahoj", "česky", "můžeš", "protože", "když", "ještě", "taky", "nebo",
            "jsou", "jsem", "řekni", "vysvětli", "tento", "dobrý", "velmi", "prosím",
        },
        "en": {
            "the", "and", "is", "are", "was", "were", "what", "how", "why", "when",
            "where", "who", "which", "this", "that", "with", "from", "for", "you",
            "your", "can", "could", "would", "should", "please", "create", "build",
            "make", "write", "explain", "hello", "hi", "hey", "thanks", "thank",
            "help", "show", "tell", "about", "into", "have", "has", "do", "does",
            "don't", "english", "translate", "answer", "code", "please", "need",
        },
        "de": {
            "ich", "du", "sie", "wir", "ihr", "und", "oder", "aber", "nicht", "ist",
            "sind", "war", "wie", "was", "warum", "wann", "wo", "bitte", "danke",
            "hallo", "guten", "kannst", "erstelle", "schreibe", "erkläre", "mit",
            "für", "von", "auf", "ein", "eine", "der", "die", "das", "deutsch",
        },
        "es": {
            "hola", "gracias", "favor", "qué", "que", "cómo", "como", "cuándo",
            "dónde", "eres", "está", "están", "para", "con", "una", "uno", "los",
            "las", "del", "puedes", "crea", "escribe", "explica", "español", "por",
        },
        "fr": {
            "bonjour", "salut", "merci", "pourquoi", "comment", "quand", "où",
            "est", "sont", "avec", "pour", "dans", "les", "des", "une", "peux",
            "écris", "explique", "français", "quoi", "très", "bonjour", "fait",
        },
        "pl": {
            "cześć", "dziękuję", "proszę", "jak", "dlaczego", "gdzie", "jest",
            "są", "nie", "tak", "możesz", "napisz", "stwórz", "wyjaśnij",
            "polsku", "oraz", "bardzo", "czy", "to", "dla",
        },
        "hu": {
            "szia", "köszönöm", "kérem", "hogyan", "miért", "mikor", "hol",
            "vagy", "van", "vannak", "nem", "igen", "tudsz", "írj", "magyarázd",
            "magyarul", "hogy", "ez", "az", "egy", "és", "vagyok",
        },
        "it": {
            "ciao", "grazie", "come", "cosa", "perché", "quando", "dove",
            "sono", "sei", "con", "per", "della", "degli", "puoi", "scrivi",
            "spiega", "crea", "italiano", "buongiorno", "molto",
        },
    }

    for w in words:
        for lang, vocab in lex.items():
            if w in vocab:
                scores[lang] += 3

    # Diakritika špecifická pre slovenčinu/češtinu ak nerozhodli vyššie znaky
    if any(c in low for c in "áéíóúýčďňšťž"):
        scores["sk"] += 1
        scores["cs"] += 1

    best_lang, best_score = max(scores.items(), key=lambda kv: kv[1])
    if best_score < 2:
        return fallback_locale
    return best_lang


def ensure_dynamic_locale_pack(lang_code: str, api_keys: List[str]) -> None:
    """Ak používateľ napíše v jazyku mimo statických slovníkov, raz preloží UI a uloží do cache."""
    if lang_code in I18N or not api_keys or not HAS_GENAI or genai is None or types is None:
        return
    dyn = st.session_state.setdefault("vesper_dynamic_i18n", {})
    if isinstance(dyn.get(lang_code), dict) and len(dyn[lang_code]) > 20:
        return

    src_pack = I18N["en"]
    lang_name = get_language_name(lang_code)
    prompt = (
        f"Translate all values of this JSON object into {lang_name} (keep all JSON keys identical, "
        f"keep placeholders like {{ws}}, {{saved}}, {{n}}, `[...]`, `.md`, `.json`, `Vesper`, `Live` intact). "
        f"Return ONLY valid JSON:\n{json.dumps(src_pack, ensure_ascii=False)}"
    )
    for key in api_keys[:2]:
        try:
            client = get_cached_genai_client(key) or genai.Client(api_key=key)
            cfg_kw: Dict[str, Any] = {"response_mime_type": "application/json"}
            if hasattr(types, "ThinkingConfig"):
                cfg_kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
            resp = client.models.generate_content(
                model="gemini-3.1-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(**cfg_kw),
            )
            raw_txt = (getattr(resp, "text", None) or "").strip()
            parsed = json.loads(raw_txt)
            if isinstance(parsed, dict) and len(parsed) >= 20:
                dyn[lang_code] = {str(k): str(v) for k, v in parsed.items()}
                return
        except Exception:
            continue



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


def _read_query_chat_id() -> Optional[str]:
    """Bezpečne prečíta ?chat=... parameter z URL pre priame otvorenie vlákna."""
    try:
        qp = getattr(st, "query_params", None)
        if qp is not None:
            val = qp.get("chat") if hasattr(qp, "get") else None
            if isinstance(val, list):
                val = val[0] if val else None
            if val:
                cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "", str(val).strip())
                return cleaned[:64] if cleaned else None
    except Exception:
        pass
    return None


def _write_query_params(ws_id: str, chat_id: Optional[str] = None) -> None:
    """Zapíše ?ws=... a voliteľne ?chat=... do URL pre okamžité zdieľanie odkazu."""
    try:
        qp = getattr(st, "query_params", None)
        if qp is None:
            return
        if ws_id == "default":
            if hasattr(qp, "pop"):
                qp.pop("ws", None)
        else:
            qp["ws"] = ws_id
        if chat_id:
            qp["chat"] = str(chat_id)
    except Exception:
        pass


def _write_query_workspace_id(ws_id: str) -> None:
    """Spätne kompatibilný obal pre zápis ?ws=... do URL."""
    _write_query_params(ws_id, st.session_state.get("vesper_active_thread"))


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
            if isinstance(img_b, (bytes, bytearray)) and 0 < len(img_b) <= 1_800_000:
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
            "custom_folders": st.session_state.get("vesper_custom_folders", {}),
            "threads": _serialize_threads_for_db(st.session_state.get("vesper_threads", {})),
            "active_thread": st.session_state.get("vesper_active_thread", "thread_welcome"),
            "dynamic_i18n": st.session_state.get("vesper_dynamic_i18n", {}),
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
            if isinstance(saved_doc.get("dynamic_i18n"), dict):
                st.session_state["vesper_dynamic_i18n"] = saved_doc["dynamic_i18n"]
            if isinstance(saved_doc.get("custom_folders"), dict):
                st.session_state["vesper_custom_folders"] = saved_doc["custom_folders"]

    if "vesper_prefs" not in st.session_state:
        st.session_state.vesper_prefs = _default_prefs()

    if "vesper_knowledge" not in st.session_state:
        st.session_state.vesper_knowledge = _default_knowledge()

    if "vesper_custom_folders" not in st.session_state or not isinstance(st.session_state.vesper_custom_folders, dict):
        st.session_state.vesper_custom_folders = {}

    if "vesper_threads" not in st.session_state:
        st.session_state.vesper_threads = _default_threads()

    url_chat_id = _read_query_chat_id()
    if url_chat_id and url_chat_id in st.session_state.vesper_threads:
        st.session_state.vesper_active_thread = url_chat_id
    elif "vesper_active_thread" not in st.session_state or st.session_state.vesper_active_thread not in st.session_state.vesper_threads:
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

    if "vesper_dead_image_models" not in st.session_state:
        st.session_state.vesper_dead_image_models = []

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

        /* Čisté neorezané ikony v riadkoch bočného panela (★ / ✕) */
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] {{
            gap: 0.28rem !important;
            align-items: center !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] .stButton > button {{
            padding: 0.34rem 0.25rem !important;
            min-width: 0 !important;
            min-height: 2.25rem !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] > div:first-child .stButton > button {{
            padding: 0.34rem 0.6rem !important;
            justify-content: flex-start !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] .stButton > button p {{
            margin: 0 !important;
            line-height: 1.15 !important;
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] > div:nth-child(2) .stButton > button,
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] > div:nth-child(3) .stButton > button {{
            font-size: 0.96rem !important;
            padding: 0.3rem 0.08rem !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] > div:nth-child(2) .stButton > button div,
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] > div:nth-child(3) .stButton > button div,
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] > div:nth-child(2) .stButton > button p,
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] > div:nth-child(3) .stButton > button p {{
            overflow: visible !important;
            text-overflow: clip !important;
            width: auto !important;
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
            font-size: 0.92rem !important;
            font-weight: 500 !important;
            min-height: 2.3rem !important;
            padding: 0.25rem 0.5rem !important;
            white-space: nowrap !important;
            min-width: 0 !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) button[data-testid="stPopoverButton"] {{
            font-size: 1.2rem !important;
            padding: 0.2rem 0.45rem !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) button[data-testid="stPopoverButton"] svg {{
            display: none !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"]:has(.vesper-pill-hook) .stButton > button[kind="primary"] {{
            background-color: #2563EB !important;
            border-color: #2563EB !important;
            border-radius: 999px !important;
            min-height: 2.35rem !important;
            font-size: 1rem !important;
            font-weight: 700 !important;
            padding: 0.25rem 0.5rem !important;
            min-width: 0 !important;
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
    default_title = get_i18n(locale)["new_chat"]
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
    _write_query_params(get_active_workspace_id(), tid)
    save_workspace_to_db()
    return tid


def format_relative_time(ts: float, locale: str = "sk") -> str:
    """Naformátuje relatívny čas v aktuálnom jazyku rozhrania."""
    t = get_i18n(locale)
    diff = max(0, int(time.time() - ts))
    if diff < 60:
        return t["time_just_now"]
    mins = diff // 60
    if mins < 60:
        return t["time_min_ago"].format(n=mins)
    hrs = mins // 60
    if hrs < 24:
        return t["time_hr_ago"].format(n=hrs)
    days = hrs // 24
    return t["time_day_ago"].format(n=days)


def get_all_folder_options(locale: str) -> Dict[str, str]:
    """Vráti vstavané aj vlastné pracovné priečinky s preloženými názvami."""
    t = get_i18n(locale)
    folders: Dict[str, str] = {
        "engineering": t["engineering_threads"],
        "analysis": t["analysis_threads"],
        "writing": t["writing_threads"],
    }
    custom = st.session_state.get("vesper_custom_folders", {})
    if isinstance(custom, dict):
        for fid, fmeta in custom.items():
            if isinstance(fmeta, dict) and fmeta.get("name"):
                folders[fid] = str(fmeta["name"])
    return folders


def build_knowledge_context(folder_id: Optional[str] = None) -> str:
    """Zostaví kontextový blok zo zapnutých pravidiel pamäte (globálnych aj pre daný priečinok)."""
    prefs = st.session_state.vesper_prefs
    blocks: List[str] = []

    if prefs.get("user_name") or prefs.get("user_role"):
        profile_bits = []
        if prefs.get("user_name"):
            profile_bits.append(f"Meno používateľa: {prefs['user_name']}")
        if prefs.get("user_role"):
            profile_bits.append(f"Rola/zameranie: {prefs['user_role']}")
        blocks.append("PROFIL POUŽÍVATEĽA:\n" + "\n".join(profile_bits))

    custom_folders = st.session_state.get("vesper_custom_folders", {})
    if folder_id and isinstance(custom_folders, dict) and isinstance(custom_folders.get(folder_id), dict):
        f_meta = custom_folders[folder_id]
        f_instr = (f_meta.get("instruction") or "").strip()
        if f_instr:
            blocks.append(f"KONTEXT PRIEČINKA ({f_meta.get('name', folder_id)}):\n{f_instr}")

    active_rules: List[Dict[str, Any]] = []
    for k in st.session_state.vesper_knowledge:
        if not k.get("enabled", True):
            continue
        scope = k.get("folder", "all") or "all"
        if scope == "all" or (folder_id and scope == folder_id):
            active_rules.append(k)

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


def _strip_markdown_for_doc(text: str) -> str:
    """Odstráni základné Markdown značky pre čistý text v PDF/Word."""
    s = re.sub(r"```[a-zA-Z0-9_+-]*\n?", "", text or "")
    s = s.replace("```", "")
    s = re.sub(r"\*\*(.*?)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return s.strip()


def _to_ascii_latin(text: str) -> str:
    """Prevedie text na čisté ASCII pre vstavané PDF fonty, ak chýba Unicode TTF font."""
    norm = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in norm if not unicodedata.combining(ch))
    return stripped.encode("latin-1", errors="replace").decode("latin-1")


def _sanitize_xml_text(text: str) -> str:
    """Odstráni neplatné riadiace znaky XML z textu pre DOCX/XLSX."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(text or ""))


def export_thread_docx(thread: Dict[str, Any]) -> bytes:
    """Exportuje konverzáciu do Word dokumentu (.docx) s plnou podporou UTF-8 diakritiky."""
    title = _sanitize_xml_text(thread.get("title", "Vesper")) or "Vesper"
    created_str = datetime.fromtimestamp(thread.get("created_at", time.time())).strftime("%Y-%m-%d %H:%M")

    if HAS_DOCX and _py_docx is not None:
        try:
            doc = _py_docx.Document()
            doc.add_heading(title, level=1)
            doc.add_paragraph(f"Vesper | {created_str}")
            for msg in thread.get("messages", []):
                speaker = "User" if msg.get("role") == "user" else "Vesper"
                doc.add_heading(speaker, level=2)
                body = _sanitize_xml_text(_strip_markdown_for_doc(msg.get("content", "")))
                for para in body.split("\n\n"):
                    if para.strip():
                        doc.add_paragraph(para.strip())
            out = io.BytesIO()
            doc.save(out)
            return out.getvalue()
        except Exception:
            pass

    # Čistý OpenXML .docx záložný generátor (funguje bez externých knižníc)
    para_xml_parts: List[str] = [
        f'<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr><w:r><w:t>{xml_escape(title)}</w:t></w:r></w:p>',
        f'<w:p><w:r><w:t>Vesper · {xml_escape(created_str)}</w:t></w:r></w:p>',
    ]
    for msg in thread.get("messages", []):
        speaker = "User" if msg.get("role") == "user" else "Vesper"
        para_xml_parts.append(
            f'<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{xml_escape(speaker)}</w:t></w:r></w:p>'
        )
        body = _sanitize_xml_text(_strip_markdown_for_doc(msg.get("content", "")))
        for line in body.splitlines():
            para_xml_parts.append(
                f'<w:p><w:r><w:t xml:space="preserve">{xml_escape(line)}</w:t></w:r></w:p>'
            )

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(para_xml_parts)}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", rels_xml.encode("utf-8"))
        zf.writestr("word/document.xml", doc_xml.encode("utf-8"))
    return buf.getvalue()


def _pdf_wrap_long_tokens(text: str, max_token_len: int = 72) -> str:
    """Rozdelí extrémne dlhé slová/URL bez medzier, aby fpdf2 multi_cell nikdy nespadol."""
    out_lines: List[str] = []
    for raw_ln in str(text or "").splitlines():
        words: List[str] = []
        for token in raw_ln.split(" "):
            if len(token) > max_token_len:
                words.extend(token[i : i + max_token_len] for i in range(0, len(token), max_token_len))
            else:
                words.append(token)
        out_lines.append(" ".join(words))
    return "\n".join(out_lines) if out_lines else " "


def _pdf_safe_multicell(pdf: Any, line_h: float, text: str) -> None:
    """Bezpečne zapíše blok textu na ľavý okraj so správnym resetom X pozície pre fpdf2 aj fpdf."""
    l_margin = float(getattr(pdf, "l_margin", 10.0))
    r_margin = float(getattr(pdf, "r_margin", 10.0))
    page_w = float(getattr(pdf, "w", 210.0))
    avail_w = max(40.0, float(getattr(pdf, "epw", page_w - l_margin - r_margin)))
    safe_txt = _pdf_wrap_long_tokens(text) or " "
    pdf.set_x(l_margin)
    try:
        pdf.multi_cell(avail_w, line_h, safe_txt, new_x="LMARGIN", new_y="NEXT")
    except TypeError:
        pdf.multi_cell(avail_w, line_h, safe_txt)
        pdf.set_x(l_margin)


def export_thread_pdf(thread: Dict[str, Any]) -> bytes:
    """Exportuje konverzáciu do PDF dokumentu (.pdf)."""
    title = str(thread.get("title", "Vesper")) or "Vesper"
    created_str = datetime.fromtimestamp(thread.get("created_at", time.time())).strftime("%Y-%m-%d %H:%M")

    if HAS_FPDF and _FPDF_CLS is not None:
        try:
            pdf = _FPDF_CLS()
            pdf.set_margins(15, 15, 15)
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()

            unicode_font = None
            for font_cand in (
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            ):
                if os.path.exists(font_cand):
                    unicode_font = font_cand
                    break

            if unicode_font:
                pdf.add_font("VesperSans", "", unicode_font)
                pdf.set_font("VesperSans", size=16)
                _pdf_safe_multicell(pdf, 9, title)
                pdf.set_font("VesperSans", size=9)
                _pdf_safe_multicell(pdf, 6, f"Vesper | {created_str}")
                pdf.ln(3)
                for msg in thread.get("messages", []):
                    speaker = "User" if msg.get("role") == "user" else "Vesper"
                    pdf.set_font("VesperSans", size=11)
                    _pdf_safe_multicell(pdf, 7, f"[{speaker}]")
                    pdf.set_font("VesperSans", size=10)
                    _pdf_safe_multicell(pdf, 5.8, _strip_markdown_for_doc(msg.get("content", "")))
                    pdf.ln(3)
            else:
                pdf.set_font("Helvetica", "B", 16)
                _pdf_safe_multicell(pdf, 9, _to_ascii_latin(title))
                pdf.set_font("Helvetica", "", 9)
                _pdf_safe_multicell(pdf, 6, f"Vesper | {created_str}")
                pdf.ln(3)
                for msg in thread.get("messages", []):
                    speaker = "User" if msg.get("role") == "user" else "Vesper"
                    pdf.set_font("Helvetica", "B", 11)
                    _pdf_safe_multicell(pdf, 7, speaker)
                    pdf.set_font("Helvetica", "", 10)
                    _pdf_safe_multicell(pdf, 5.8, _to_ascii_latin(_strip_markdown_for_doc(msg.get("content", ""))))
                    pdf.ln(3)
            return bytes(pdf.output())
        except Exception:
            pass

    # Čistý vstavaný PDF 1.4 záložný generátor
    lines: List[str] = [_to_ascii_latin(title), _to_ascii_latin(f"Vesper | {created_str}"), ""]
    for msg in thread.get("messages", []):
        speaker = "User:" if msg.get("role") == "user" else "Vesper:"
        lines.append(speaker)
        raw_txt = _to_ascii_latin(_strip_markdown_for_doc(msg.get("content", "")))
        for raw_line in raw_txt.splitlines():
            for chunk_i in range(0, max(1, len(raw_line)), 88):
                lines.append(raw_line[chunk_i : chunk_i + 88])
        lines.append("")

    stream_lines = ["BT", "/F1 10 Tf", "48 760 Td", "13 TL"]
    for ln in lines[:52]:
        esc = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream_lines.append(f"({esc}) Tj T*")
    stream_lines.append("ET")
    stream_bytes = "\n".join(stream_lines).encode("latin-1", errors="replace")

    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(stream_bytes)).encode("ascii") + b" >>\nstream\n" + stream_bytes + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    pdf_out = bytearray(b"%PDF-1.4\n")
    offsets: List[int] = [0]
    for ob in objs:
        offsets.append(len(pdf_out))
        pdf_out.extend(ob)
    xref_pos = len(pdf_out)
    pdf_out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        pdf_out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf_out.extend(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf_out)


def _extract_tables_from_thread(thread: Dict[str, Any]) -> List[Tuple[str, List[List[str]]]]:
    """Extrahuje CSV bloky alebo Markdown tabuľky z konverzácie, prípadne vytvorí prehľad správ."""
    sheets: List[Tuple[str, List[List[str]]]] = []
    arts = collect_thread_artifacts(thread)
    t_idx = 1
    for art in arts:
        if art.get("kind") == "csv":
            headers, rows = parse_csv_to_rows(art.get("code", ""))
            if headers and rows:
                table_rows = [headers] + [[str(r.get(h, "")) for h in headers] for r in rows]
                sheets.append((f"Table_{t_idx}", table_rows))
                t_idx += 1

    # Ak nie sú CSV artefakty, extrahuj prípadné Markdown pipe tabuľky
    if not sheets:
        for msg in thread.get("messages", []):
            lines = (msg.get("content") or "").splitlines()
            buf_rows: List[List[str]] = []
            for ln in lines:
                s = ln.strip()
                if s.startswith("|") and s.endswith("|") and s.count("|") >= 2:
                    cells = [c.strip() for c in s.strip("|").split("|")]
                    if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
                        continue
                    buf_rows.append(cells)
                else:
                    if len(buf_rows) >= 2:
                        sheets.append((f"Table_{t_idx}", buf_rows))
                        t_idx += 1
                    buf_rows = []
            if len(buf_rows) >= 2:
                sheets.append((f"Table_{t_idx}", buf_rows))
                t_idx += 1

    if not sheets:
        conv_rows: List[List[str]] = [["Time", "Role", "Persona", "Content"]]
        for msg in thread.get("messages", []):
            ts_str = datetime.fromtimestamp(msg.get("timestamp", time.time())).strftime("%Y-%m-%d %H:%M")
            conv_rows.append([
                ts_str,
                str(msg.get("role", "")),
                str(msg.get("persona", "general")),
                _strip_markdown_for_doc(msg.get("content", ""))[:32000],
            ])
        sheets.append(("Conversation", conv_rows))
    return sheets


def _xlsx_col_letter(idx_1based: int) -> str:
    """Prevedie 1-indexovaný stĺpec na názov stĺpca Excelu (A, B, ..., AA)."""
    res = ""
    n = idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res or "A"


def export_tables_xlsx(sheets: List[Tuple[str, List[List[str]]]]) -> bytes:
    """Vytvorí platný Excel zošit (.xlsx) z poskytnutých hárkov."""
    if HAS_OPENPYXL and _openpyxl is not None:
        try:
            wb = _openpyxl.Workbook()
            first = True
            for name, rows in sheets:
                ws = wb.active if first else wb.create_sheet()
                first = False
                ws.title = re.sub(r"[\[\]:*?/\\]", "_", name)[:31] or "Data"
                for r in rows:
                    ws.append([_sanitize_xml_text(c) for c in r])
            out = io.BytesIO()
            wb.save(out)
            return out.getvalue()
        except Exception:
            pass

    # Čistý vstavaný OpenXML .xlsx generátor (zero-dependency fallback)
    sheet_entries = sheets[:10] or [("Data", [["Empty"]])]
    sheet_defs_xml: List[str] = []
    wb_rels_xml: List[str] = []
    ct_overrides: List[str] = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    ]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for s_i, (s_name, rows) in enumerate(sheet_entries, start=1):
            clean_name = re.sub(r"[\[\]:*?/\\]", "_", s_name)[:31] or f"Sheet{s_i}"
            sheet_defs_xml.append(
                f'<sheet name="{xml_escape(clean_name)}" sheetId="{s_i}" r:id="rId{s_i}"/>'
            )
            wb_rels_xml.append(
                f'<Relationship Id="rId{s_i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{s_i}.xml"/>'
            )
            ct_overrides.append(
                f'<Override PartName="/xl/worksheets/sheet{s_i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )

            row_xmls: List[str] = []
            for r_i, row in enumerate(rows, start=1):
                cell_xmls: List[str] = []
                for c_i, val in enumerate(row, start=1):
                    ref = f"{_xlsx_col_letter(c_i)}{r_i}"
                    txt = _sanitize_xml_text(val)
                    cell_xmls.append(
                        f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{xml_escape(txt)}</t></is></c>'
                    )
                row_xmls.append(f'<row r="{r_i}">{"".join(cell_xmls)}</row>')

            ws_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f"<sheetData>{''.join(row_xmls)}</sheetData></worksheet>"
            )
            zf.writestr(f"xl/worksheets/sheet{s_i}.xml", ws_xml.encode("utf-8"))

        wb_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{''.join(sheet_defs_xml)}</sheets></workbook>"
        )
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/workbook" Target="xl/workbook.xml"/>'
            "</Relationships>"
        )
        wb_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{''.join(wb_rels_xml)}</Relationships>"
        )
        ct_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f"{''.join(ct_overrides)}</Types>"
        )
        zf.writestr("[Content_Types].xml", ct_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels.encode("utf-8"))
        zf.writestr("xl/workbook.xml", wb_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels.encode("utf-8"))
    return buf.getvalue()


def export_thread_xlsx(thread: Dict[str, Any]) -> bytes:
    """Exportuje tabuľky (alebo prehľad správ) z konverzácie do .xlsx."""
    return export_tables_xlsx(_extract_tables_from_thread(thread))


def export_single_csv_xlsx(csv_code: str) -> bytes:
    """Exportuje jeden CSV artefakt zo Štúdia do súboru Excel (.xlsx)."""
    headers, rows = parse_csv_to_rows(csv_code)
    if headers and rows:
        table_rows = [headers] + [[str(r.get(h, "")) for h in headers] for r in rows]
        return export_tables_xlsx([("Data", table_rows)])
    return export_tables_xlsx([("Raw", [[line] for line in (csv_code or "").splitlines() or [""]])])


def should_handle_as_image_request(prompt_text: str, force_flag: bool = False) -> bool:
    """Zistí, či používateľ žiada vygenerovať alebo upraviť rastrový obrázok priamo v chate."""
    if force_flag:
        return True
    low = (prompt_text or "").strip().lower()
    if not low:
        return False
    if re.match(r"^/(?:obrazok|image|img|nakresli|plagat)\b", low):
        return True
    # Vylúčime požiadavky na kód / SVG / HTML rozhrania
    if any(tok in low for tok in ("svg", "html", "css", "mermaid", "python", "react", "javascript", "kód", "code")):
        return False
    patterns = (
        r"\b(vytvor|vygeneruj|nakresli|namaľuj|namaluj|sprav|urob)\b.{0,30}\b(obrázok|obrazok|plagát|plagat|logo|ilustráciu|ilustraciu|fotku|grafiku|avatara|ikonu)\b",
        r"\b(uprav|zmeň|zmen|retušuj|pridaj na|odstráň z)\b.{0,28}\b(obrázok|obrazok|fotku|foto|obrázku|obrazku)\b",
        r"\b(generate|create|draw|paint|design|make)\b.{0,28}\b(an image|a picture|a poster|a logo|an illustration|a photo|artwork)\b",
        r"\b(edit|modify|retouch)\b.{0,24}\b(this image|the image|this photo|the photo)\b",
        r"\b(erstelle|generiere|zeichne)\b.{0,24}\b(bild|plakat|poster|logo|illustration)\b",
    )
    return any(re.search(pat, low) for pat in patterns)


def generate_or_edit_vesper_image(
    api_keys: List[str],
    prompt: str,
    source_image_bytes: Optional[bytes] = None,
    source_image_mime: Optional[str] = None,
    locale: str = "sk",
) -> Dict[str, Any]:
    """Vygeneruje nový obrázok alebo upraví priložený obrázok pomocou Gemini Image modelov."""
    if not HAS_GENAI or genai is None or types is None:
        return {"ok": False, "error": "Chýba knižnica `google-genai`."}
    if not api_keys:
        return {"ok": False, "error": "Chýba platný API kľúč Gemini."}

    clean_prompt = re.sub(r"^/(?:obrazok|image|img|nakresli|plagat)\s*", "", prompt.strip(), flags=re.I).strip() or prompt.strip()
    dead_img = set(st.session_state.get("vesper_dead_image_models", []))
    candidates = [m for m in IMAGE_MODELS if m not in dead_img] or list(IMAGE_MODELS)

    errors: List[str] = []
    t_start = time.perf_counter()

    for m_name in candidates:
        for key in api_keys:
            try:
                client = get_cached_genai_client(key) or genai.Client(api_key=key)
                parts: List[Any] = []
                if source_image_bytes:
                    parts.append(
                        types.Part.from_bytes(
                            data=source_image_bytes,
                            mime_type=source_image_mime or "image/png",
                        )
                    )
                parts.append(types.Part.from_text(text=clean_prompt))

                cfg = None
                try:
                    cfg = types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"])
                except Exception:
                    cfg = None

                resp = client.models.generate_content(
                    model=m_name,
                    contents=[types.Content(role="user", parts=parts)],
                    config=cfg,
                )

                img_out: Optional[bytes] = None
                img_mime_out = "image/png"
                txt_parts: List[str] = []

                for cand in (getattr(resp, "candidates", None) or []):
                    content = getattr(cand, "content", None)
                    for part in (getattr(content, "parts", None) or []):
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            mime_p = getattr(inline, "mime_type", None) or "image/png"
                            if mime_p.startswith("image/"):
                                raw_data = inline.data
                                if isinstance(raw_data, (bytes, bytearray)):
                                    img_out = bytes(raw_data)
                                elif isinstance(raw_data, str):
                                    img_out = base64.b64decode(raw_data)
                                img_mime_out = mime_p
                        p_txt = getattr(part, "text", None)
                        if p_txt:
                            txt_parts.append(p_txt)

                if img_out:
                    return {
                        "ok": True,
                        "image_bytes": img_out,
                        "image_mime": img_mime_out,
                        "caption": "\n".join(txt_parts).strip() or get_i18n(locale)["img_done_caption"],
                        "model": m_name,
                        "latency_sec": round(max(0.1, time.perf_counter() - t_start), 2),
                    }
            except Exception as exc:
                err_s = str(exc)
                err_l = err_s.lower()
                errors.append(f"{m_name}: {err_s}")
                if "429" in err_l or "quota" in err_l or "resource_exhausted" in err_l:
                    continue
                if "404" in err_l or "not_found" in err_l or "not found" in err_l or "not supported" in err_l:
                    if m_name not in dead_img:
                        dead_img.add(m_name)
                        st.session_state.vesper_dead_image_models = list(dead_img)
                    break
                if "503" in err_l or "unavailable" in err_l:
                    continue
                break

    return {"ok": False, "error": "\n".join(errors[:4]) or "Image generation error."}


def transcribe_voice_dictation(api_keys: List[str], audio_bytes: bytes) -> str:
    """Presne prepíše hlasovú nahrávku do čistého textu v jazyku hovoriaceho."""
    if not audio_bytes or not HAS_GENAI or genai is None or types is None or not api_keys:
        return ""
    transcribe_models = ["gemini-3.1-flash-lite", "gemini-4-hydrogen", "gemini-2.5-flash"]
    prompt_txt = (
        "Transcribe this speech audio accurately word-for-word in the exact language spoken. "
        "Return ONLY the raw transcription without quotes, labels, or extra commentary. "
        "If the audio contains no intelligible speech, return an empty string."
    )
    for m_name in transcribe_models:
        for key in api_keys[:3]:
            try:
                client = get_cached_genai_client(key) or genai.Client(api_key=key)
                cfg_kw: Dict[str, Any] = {"max_output_tokens": 500}
                if hasattr(types, "ThinkingConfig") and m_name != "gemini-4-hydrogen":
                    cfg_kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
                resp = client.models.generate_content(
                    model=m_name,
                    contents=[
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
                                types.Part.from_text(text=prompt_txt),
                            ],
                        )
                    ],
                    config=types.GenerateContentConfig(**cfg_kw),
                )
                txt = (getattr(resp, "text", None) or "").strip()
                if txt:
                    return txt
            except Exception as exc:
                err_l = str(exc).lower()
                if "429" in err_l or "quota" in err_l or "503" in err_l:
                    continue
                break
    return ""


def build_workspace_backup_json() -> str:
    """Exportuje vlákna, pamäť, vlastné priečinky aj nastavenia."""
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
        "custom_folders": st.session_state.get("vesper_custom_folders", {}),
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
        if isinstance(data.get("custom_folders"), dict):
            st.session_state.vesper_custom_folders = data["custom_folders"]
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
            detected = detect_language_from_text(rest, fallback_locale=locale) if rest else locale
            prefix = cmd_def["prefix_sk"] if detected == "sk" else cmd_def["prefix_en"]
            expanded = prefix + (rest if rest else "modern example")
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

    target_lang_name = get_language_name(locale)
    live_sys = (
        "Voláš sa Vesper a si v živom hlasovom režime (Vesper Live). "
        "Odpovedaj prirodzene, svižne, priateľsky a konverzačne ako v živom rozhovore — krátko a jasne (zvyčajne 1 až 4 vety bez dlhých zoznamov alebo Markdown znakov, pokiaľ používateľ nežiada podrobné vysvetlenie). "
        f"POVINNÝ JAZYK: Odpovedaj VÝHRADNE v jazyku používateľa (aktuálne zistený jazyk: {target_lang_name}, kód: {locale}). Ak používateľ hovorí alebo píše v inom jazyku, okamžite prejdi do jeho jazyka."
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
    t = get_i18n(locale)
    artifacts = collect_thread_artifacts(thread)

    with column_container:
        st.markdown(
            f"""
            <div class="vesper-card" style="margin-bottom: 12px;">
                <div style="display:flex; align-items:center; justify-content:space-between;">
                    <span class="vesper-display" style="font-size:1rem; font-weight:700;">{t['studio_title']}</span>
                    <span class="font-mono" style="font-size:0.75rem; color:var(--v-text-sec);">{len(artifacts)} {t['studio_artifacts_word']}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if not artifacts:
            st.info(t["studio_empty_info"])
            return

        # Prepínač verzií artefaktov
        current_idx = st.session_state.get("vesper_active_artifact_idx", len(artifacts) - 1)
        if current_idx < 0 or current_idx >= len(artifacts):
            current_idx = len(artifacts) - 1
            st.session_state.vesper_active_artifact_idx = current_idx

        if len(artifacts) > 1:
            options = [f"{i + 1}. {a['title']} ({a['language']})" for i, a in enumerate(artifacts)]
            chosen_label = st.selectbox(
                t["studio_version_lbl"],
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

        st.caption(f"{art['language'].upper()} · {lines_cnt} {t['studio_lines_word']} · {len(current_code)} {t['studio_chars_word']}")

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
                    st.caption(f"{t['studio_rows_lbl']}: {len(df)} · {t['studio_cols_lbl']}: {len(df.columns)}")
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
                    st.warning(t["studio_json_err"])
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

        # Akčná lišta pod štúdiom (Stiahnuť + XLSX pre CSV + Obnoviť)
        if kind == "csv":
            col_dl, col_xlsx, col_reset = st.columns([1.45, 1.35, 1])
            with col_xlsx:
                st.download_button(
                    label="Excel (.xlsx)",
                    data=export_single_csv_xlsx(st.session_state[editor_state_key]),
                    file_name=f"vesper_table_{current_idx + 1}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key=f"dl_xlsx_{art_key}",
                )
        else:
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
                if st.button(t["revert_btn"], use_container_width=True, key=f"rev_{art_key}"):
                    st.session_state[editor_state_key] = art["code"]
                    st.rerun()


# ==============================================================================
# 12. BOČNÝ PANEL (SIDEBAR): HISTÓRIA, FILTRE, MODEL, VZHĽAD A PRÍLOHY
# ==============================================================================
def render_sidebar(locale: str) -> Optional[Any]:
    """Vykreslí bočný panel a vráti prípadne priložený súbor."""
    t = get_i18n(locale)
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
                    <div style="font-size:0.72rem; color:var(--v-text-sec);">{t['subtitle_ws']}</div>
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
            **get_all_folder_options(locale),
        }
        chosen_folder = st.selectbox(
            "Filter",
            options=list(folder_options.keys()),
            format_func=lambda k: folder_options.get(k, k),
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

        # Zobrazenie vlákien s čistými neorezanými ikonami
        default_titles = {"Nový rozhovor", "New thread", t["new_chat"]}
        for item in filtered_threads[:18]:
            tid = item["id"]
            is_active = tid == active_id
            pin_prefix = "★ " if item.get("pinned") else ""
            raw_title = item.get("title", t["new_chat"])
            if not item.get("messages") and raw_title in default_titles:
                raw_title = t["new_chat"]
            short_lbl = f"{pin_prefix}{raw_title[:24]}{'...' if len(raw_title) > 24 else ''}"

            c_sel, c_pin, c_del = st.columns([4.3, 1.35, 1.35], gap="small")
            with c_sel:
                if st.button(
                    short_lbl,
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                    key=f"sel_thread_{tid}",
                ):
                    st.session_state.vesper_active_thread = tid
                    st.session_state.vesper_active_view = "chat"
                    _write_query_params(get_active_workspace_id(), tid)
                    save_workspace_to_db()
                    st.rerun()
            with c_pin:
                if st.button(
                    "★" if item.get("pinned") else "☆",
                    help=t["pin_help"],
                    use_container_width=True,
                    key=f"pin_thread_{tid}",
                ):
                    item["pinned"] = not item.get("pinned", False)
                    save_workspace_to_db()
                    st.rerun()
            with c_del:
                if st.button(
                    "✕",
                    help=t["delete_help"],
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
                format_func=lambda k: get_persona_label(k, locale),
                key=f"persona_sel_{active_id}",
            )
            if new_persona != cur_persona:
                current_thread["persona"] = new_persona
                if current_thread.get("folder") not in st.session_state.get("vesper_custom_folders", {}):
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

        # Premenovanie aktívneho vlákna, Priečinok, Odkaz, Priestor a API kľúč
        if current_thread:
            with st.expander(t["expander_tools"]):
                new_t_title = st.text_input(
                    t["thread_title_label"],
                    value=current_thread.get("title", ""),
                    key=f"rename_inp_{active_id}",
                )
                if new_t_title.strip() and new_t_title.strip() != current_thread.get("title"):
                    current_thread["title"] = new_t_title.strip()
                    save_workspace_to_db()

                all_f = get_all_folder_options(locale)
                f_keys = list(all_f.keys())
                cur_f = current_thread.get("folder", "analysis")
                if cur_f not in f_keys:
                    cur_f = f_keys[0]
                picked_f = st.selectbox(
                    t["thread_folder_lbl"],
                    options=f_keys,
                    index=f_keys.index(cur_f),
                    format_func=lambda fid: all_f.get(fid, fid),
                    key=f"thread_folder_sel_{active_id}",
                )
                if picked_f != current_thread.get("folder"):
                    current_thread["folder"] = picked_f
                    save_workspace_to_db()

                cur_ws = get_active_workspace_id()
                share_suffix = f"?ws={cur_ws}&chat={active_id}" if cur_ws != "default" else f"?chat={active_id}"
                st.caption(t["share_link_lbl"])
                st.code(share_suffix, language="text")
                st.caption(t["share_link_help"])

                ws_input = st.text_input(
                    t["workspace_id_label"],
                    value=cur_ws,
                    help=t["workspace_id_help"],
                    key="sidebar_ws_id_input",
                )
                if st.button(t["switch_workspace_btn"], use_container_width=True, key="btn_switch_ws"):
                    target_ws = _sanitize_workspace_id(ws_input)
                    if target_ws != cur_ws:
                        st.session_state["vesper_workspace_id"] = target_ws
                        st.session_state["vesper_db_hydrated"] = False
                        for clear_k in ("vesper_threads", "vesper_knowledge", "vesper_custom_folders", "vesper_prefs", "vesper_active_thread", "vesper_last_saved_at"):
                            st.session_state.pop(clear_k, None)
                        _write_query_params(target_ws, None)
                        init_workspace_state()
                        st.rerun()

                diag = inspect_secrets_diagnostics()
                st.caption(
                    f"{t['active_keys_label']}: {diag['total_keys']} ({', '.join(diag['masked_keys']) or t['no_key_word']})"
                )
                manual_k = st.text_input(
                    t["manual_key_label"],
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
    t = get_i18n(locale)
    st.markdown(f"## {t['tab_prompts']}")
    st.caption(t["prompts_subtitle"])

    c_search, c_cat = st.columns([2, 1])
    with c_search:
        q = st.text_input(
            t["prompts_search_ph"],
            placeholder=t["prompts_search_ph"],
            label_visibility="collapsed",
            key="pl_search",
        )
    with c_cat:
        all_lbl = t["prompts_all_cat"]
        categories = [all_lbl] + sorted(list({p["category"] for p in PROMPT_LIBRARY}))
        cat = st.selectbox(
            t["rule_cat_lbl"],
            options=categories,
            label_visibility="collapsed",
            key="pl_cat",
        )

    q_low = q.strip().lower()
    filtered = [
        p
        for p in PROMPT_LIBRARY
        if (cat == all_lbl or p["category"] == cat)
        and (
            not q_low
            or q_low in p["title_sk"].lower()
            or q_low in p["title_en"].lower()
            or q_low in p["desc_sk"].lower()
            or q_low in p["prompt_sk"].lower()
        )
    ]

    if not filtered:
        st.info(t["prompts_empty"])
        return

    cols = st.columns(2)
    lang_key = "sk" if locale == "sk" else "en"
    for idx, item in enumerate(filtered):
        title = item[f"title_{lang_key}"]
        desc = item[f"desc_{lang_key}"]
        body = item[f"prompt_{lang_key}"]
        p_label = get_persona_label(item["persona"], locale)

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
            with st.expander(t["prompts_customize"]):
                edited = st.text_area(
                    "Template",
                    value=body,
                    height=110,
                    key=f"tpl_edit_{item['id']}",
                    label_visibility="collapsed",
                )
                if st.button(
                    t["prompts_run"],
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
    t = get_i18n(locale)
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

    # Ľavý stĺpec: Vlastné priečinky + Projektová Pamäť
    with col_left:
        all_f_map = get_all_folder_options(locale)
        scope_map = {"all": t["scope_all_folders"], **all_f_map}

        st.markdown(f"### {t['custom_folders_title']}")
        custom_folders = st.session_state.setdefault("vesper_custom_folders", {})
        with st.form("form_add_custom_folder", clear_on_submit=True):
            cf_name = st.text_input(t["folder_name_lbl"], placeholder="...")
            cf_instr = st.text_area(t["folder_instr_lbl"], placeholder="...", height=64)
            cf_submit = st.form_submit_button(t["folder_add_btn"])
            if cf_submit and cf_name.strip():
                fid = f"fld_{int(time.time() * 1000)}"
                custom_folders[fid] = {
                    "name": cf_name.strip(),
                    "instruction": cf_instr.strip(),
                }
                save_workspace_to_db()
                st.rerun()

        if custom_folders:
            for cf_id, cf_meta in list(custom_folders.items()):
                c_fn, c_fd = st.columns([3.2, 1])
                with c_fn:
                    st.caption(f"📁 **{cf_meta.get('name', cf_id)}** — {cf_meta.get('instruction', '')[:90]}")
                with c_fd:
                    if st.button(t["delete_lbl"], key=f"del_cf_{cf_id}", use_container_width=True):
                        custom_folders.pop(cf_id, None)
                        save_workspace_to_db()
                        st.rerun()

        st.markdown("---")
        st.markdown(f"### {t['memory_title']}")
        st.caption(t["memory_desc"])

        with st.form("form_add_knowledge", clear_on_submit=True):
            c_t, c_c = st.columns([2, 1])
            with c_t:
                rule_title = st.text_input(
                    t["rule_title_lbl"],
                    placeholder="...",
                )
            with c_c:
                rule_cat = st.selectbox(
                    t["rule_cat_lbl"],
                    options=["Architektúra", "Štýl", "Kontext", "Fakty"],
                )
            rule_scope = st.selectbox(
                t["rule_scope_lbl"],
                options=list(scope_map.keys()),
                format_func=lambda k: scope_map.get(k, k),
            )
            rule_body = st.text_area(
                t["rule_body_lbl"],
                placeholder="...",
                height=80,
            )
            submitted = st.form_submit_button(
                t["add_rule_btn"],
                type="primary",
            )
            if submitted and rule_title.strip() and rule_body.strip():
                knowledge.insert(
                    0,
                    {
                        "id": f"kn_{int(time.time() * 1000)}",
                        "title": rule_title.strip(),
                        "category": rule_cat,
                        "folder": rule_scope,
                        "content": rule_body.strip(),
                        "enabled": True,
                    },
                )
                save_workspace_to_db()
                st.rerun()

        for k_idx, item in enumerate(knowledge):
            kid = item["id"]
            scope_lbl = scope_map.get(item.get("folder", "all"), t["scope_all_folders"])
            st.markdown(
                f"""
                <div class="vesper-card" style="margin-bottom:8px;">
                    <div style="font-size:0.88rem; font-weight:700;">{item['title']} <span class="font-mono" style="font-size:0.75rem; color:var(--v-accent-text);">· {item['category']} · {scope_lbl}</span></div>
                    <div style="font-size:0.82rem; color:var(--v-text-sec); margin-top:4px;">{item['content']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            b_en, b_del = st.columns([3, 1])
            with b_en:
                prev_en = bool(item.get("enabled", True))
                toggled = st.checkbox(
                    t["enabled_lbl"],
                    value=prev_en,
                    key=f"kn_chk_{kid}_{k_idx}",
                )
                item["enabled"] = toggled
                if toggled != prev_en:
                    save_workspace_to_db()
            with b_del:
                if st.button(t["delete_lbl"], key=f"kn_del_{kid}_{k_idx}", use_container_width=True):
                    knowledge.pop(k_idx)
                    save_workspace_to_db()
                    st.rerun()

    # Pravý stĺpec: Osobné nastavenia + Trvalé ukladanie + Záloha & Obnova
    with col_right:
        st.markdown(f"### {t['personal_settings_title']}")
        old_un = prefs.get("user_name", "")
        old_ur = prefs.get("user_role", "")
        old_ci = prefs.get("custom_instructions", "")
        old_temp = float(prefs.get("temperature", 0.55))

        prefs["user_name"] = st.text_input(
            t["user_name_lbl"],
            value=old_un,
            key="pref_user_name",
        )
        prefs["user_role"] = st.text_input(
            t["user_role_lbl"],
            value=old_ur,
            placeholder="Full-Stack / Analyst...",
            key="pref_user_role",
        )
        prefs["custom_instructions"] = st.text_area(
            t["custom_instr_lbl"],
            value=old_ci,
            height=90,
            key="pref_custom_instr",
        )
        prefs["temperature"] = st.slider(
            t["temp_lbl"],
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
        st.markdown(f"### {t['persistence_title']}")
        saved_at = st.session_state.get("vesper_last_saved_at")
        saved_lbl = format_relative_time(float(saved_at), locale) if saved_at else t["persistence_ready"]
        st.caption(t["persistence_desc"].format(ws=get_active_workspace_id(), saved=saved_lbl))
        if st.button(t["clear_history_btn"], key="btn_clear_server_db"):
            clear_workspace_in_db()
            st.session_state.vesper_threads = _default_threads()
            st.session_state.vesper_active_thread = "thread_welcome"
            st.session_state.pop("vesper_last_saved_at", None)
            st.rerun()

        st.markdown("---")
        st.markdown(f"### {t['backup_title']}")
        backup_str = build_workspace_backup_json()
        st.download_button(
            label=t["backup_dl_btn"],
            data=backup_str,
            file_name=f"vesper_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
            mime="application/json",
            use_container_width=True,
        )

        uploaded_backup = st.file_uploader(
            t["backup_restore_lbl"],
            type=["json"],
            key="backup_restore_uploader",
        )
        if uploaded_backup is not None:
            raw_txt = uploaded_backup.getvalue().decode("utf-8", errors="ignore")
            if st.button(t["backup_apply_btn"], type="primary", use_container_width=True):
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
    """Vykreslí čistú hornú lištu na prepínanie pohľadov, export a Štúdio Artefaktov."""
    t = get_i18n(locale)
    active_view = st.session_state.vesper_active_view
    artifacts = collect_thread_artifacts(active_thread)

    c_nav1, c_nav2, c_nav3, c_spacer, c_exp, c_studio = st.columns([1.25, 1.35, 1.25, 1.55, 0.95, 1.25])
    with c_nav1:
        if st.button(
            t["tab_chat"],
            type="primary" if active_view == "chat" else "secondary",
            use_container_width=True,
            key="nav_chat",
        ):
            st.session_state.vesper_active_view = "chat"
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
            if hasattr(st, "popover"):
                with st.popover(t["export_menu"], use_container_width=True):
                    st.download_button(
                        label=t["export_md"],
                        data=export_thread_markdown(active_thread),
                        file_name="vesper_konverzacia.md",
                        mime="text/markdown",
                        use_container_width=True,
                        key="btn_export_thread_md",
                    )
                    st.download_button(
                        label=t["export_pdf"],
                        data=export_thread_pdf(active_thread),
                        file_name="vesper_konverzacia.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        key="btn_export_thread_pdf",
                    )
                    st.download_button(
                        label=t["export_docx"],
                        data=export_thread_docx(active_thread),
                        file_name="vesper_konverzacia.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        use_container_width=True,
                        key="btn_export_thread_docx",
                    )
                    st.download_button(
                        label=t["export_xlsx"],
                        data=export_thread_xlsx(active_thread),
                        file_name="vesper_data.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        key="btn_export_thread_xlsx",
                    )
            else:
                st.download_button(
                    label=t["export_md"],
                    data=export_thread_markdown(active_thread),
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
    t = get_i18n(locale)
    is_dark = theme == "dark"
    bg = "#0B0D10" if is_dark else "#FAF9F6"
    fg = "#F4F4F5" if is_dark else "#1C1917"
    sub = "#A1A1AA" if is_dark else "#57534E"
    if state_mode == "speaking":
        status_txt = t["live_orb_speaking"]
        pulse_speed = "1.2s"
        ring_alpha = "0.45"
    elif state_mode == "listening":
        status_txt = t["live_orb_listening"]
        pulse_speed = "1.6s"
        ring_alpha = "0.38"
    else:
        status_txt = t["live_orb_ready"]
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
    t = get_i18n(locale)
    prefs = st.session_state.vesper_prefs
    turns: List[Dict[str, Any]] = st.session_state.vesper_live_turns
    available_keys = get_all_gemini_api_keys()

    c_head, c_back = st.columns([4, 1.2])
    with c_head:
        st.markdown(f"## {t['live_title']}")
        st.caption(t["live_subtitle"])
    with c_back:
        if st.button(t["live_back_btn"], use_container_width=True, key="live_back_btn"):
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
            t["live_voice_lbl"],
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
                t["live_autoplay_lbl"],
                value=old_autoplay,
                key="live_autoplay_toggle",
            )
        with c_opt2:
            prefs["live_sync_thread"] = st.toggle(
                t["live_sync_lbl"],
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
                t["live_mic_lbl"],
                key="vesper_live_mic",
            )
        else:
            st.info(t["live_empty_info"])
            audio_clip = st.file_uploader(
                t["attach_label"],
                type=["wav"],
                key="vesper_live_wav_upload",
            )

    with c_right:
        c_t1, c_t2 = st.columns([3, 1])
        with c_t1:
            st.markdown(f"### {t['live_transcript_title']}")
        with c_t2:
            if turns and st.button(t["live_clear_btn"], use_container_width=True, key="live_clear_btn"):
                st.session_state.vesper_live_turns = []
                st.rerun()

        if not turns:
            st.info(t["live_empty_info"])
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
                        safe_speak = json.dumps(turn["assistant_text"])
                        lang_code = SPEECH_LANG_TAGS.get(locale, "en-US")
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
        t["live_input_ph"],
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
        active_locale = locale
        if live_text_val and live_text_val.strip():
            detected = detect_language_from_text(live_text_val, fallback_locale=locale)
            if detected != locale:
                active_locale = detected
                prefs["locale"] = detected
                ensure_dynamic_locale_pack(detected, available_keys)
                t = get_i18n(detected)

        with st.spinner(t["live_spinner"]):
            result = run_vesper_live_turn(
                api_keys=available_keys,
                voice_name=picked_voice,
                locale=active_locale,
                history_turns=turns,
                raw_wav_bytes=raw_wav,
                text_prompt=live_text_val.strip() if live_text_val else None,
            )
        if result.get("ok"):
            spoken_src = (result.get("user_text") or result.get("assistant_text") or "").strip()
            if spoken_src and not live_text_val:
                detected_voice_lang = detect_language_from_text(spoken_src, fallback_locale=active_locale)
                if detected_voice_lang != active_locale:
                    active_locale = detected_voice_lang
                    prefs["locale"] = detected_voice_lang
                    ensure_dynamic_locale_pack(detected_voice_lang, available_keys)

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
            st.error(result.get("error", "Live error"))


def render_missing_key_banner(locale: str, pending_prompt: str) -> None:
    """Zobrazí čistý návod na vloženie Gemini API kľúča pri prvom použití bez kľúča."""
    t = get_i18n(locale)
    diag = inspect_secrets_diagnostics()

    st.markdown(
        f"""
        <div class="vesper-card" style="margin-bottom:14px;">
            <div class="vesper-display" style="font-size:1.05rem; font-weight:700; margin-bottom:6px;">{t['no_key_title']}</div>
            <p style="font-size:0.88rem; color:var(--v-text-sec); margin-bottom:12px;">{t['no_key_desc']}</p>
            <div style="background:var(--v-code-bg); border:1px solid var(--v-border); border-radius:10px; padding:10px 14px; font-family:'JetBrains Mono',monospace; font-size:0.82rem;">
                <div style="color:var(--v-text-muted); font-size:0.74rem; margin-bottom:4px;">Streamlit Cloud -> Settings -> Secrets:</div>
                <span style="color:var(--v-accent-text);">GEMINI_API_KEY = "AIzaSy..."</span>
                <div style="color:var(--v-text-muted); font-size:0.72rem; margin-top:6px;">Secrets: {diag['secret_sections'] or '-'}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_in, c_go = st.columns([3.5, 1])
    with c_in:
        quick_key = st.text_input(
            t["quick_key_lbl"],
            type="password",
            placeholder="AIzaSy...",
            key="inline_quick_api_key",
        )
    with c_go:
        st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
        if st.button(t["activate_btn"], type="primary", use_container_width=True, key="btn_activate_inline"):
            if quick_key.strip():
                st.session_state["session_api_key"] = quick_key.strip()
                st.session_state["auto_prompt"] = pending_prompt
                st.rerun()
            else:
                st.warning(t["invalid_key_warn"])


def main() -> None:
    """Hlavná vstupná funkcia aplikácie Vesper."""
    prefs = st.session_state.vesper_prefs
    locale = prefs.get("locale", "sk")
    if prefs.get("theme") != "dark":
        prefs["theme"] = "dark"
    theme = "dark"
    t = get_i18n(locale)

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
    dictated_audio_clip = None

    # 1. Vykreslenie uvítacej obrazovky alebo histórie správ
    with chat_col:
        if not messages:
            st.markdown("<div style='height: 18vh;'></div>", unsafe_allow_html=True)
            st.markdown(
                f"<h1 class='vesper-hero-title'>{t['welcome_title']}</h1>",
                unsafe_allow_html=True,
            )

            _, hero_center, _ = st.columns([0.55, 3.9, 0.55])
            with hero_center:
                with st.container(border=True):
                    st.markdown("<span class='vesper-pill-hook' style='display:none;'></span>", unsafe_allow_html=True)
                    c_plus, c_inp, c_mode, c_live, c_send = st.columns([1.05, 4.35, 1.55, 1.35, 0.78])
                    with c_plus:
                        if hasattr(st, "popover"):
                            with st.popover("＋", use_container_width=True):
                                hero_uploaded_file = st.file_uploader(
                                    t["attach_label"],
                                    type=["png", "jpg", "jpeg", "webp", "pdf", "txt", "md", "py", "ts", "tsx", "js", "csv", "json", "sql", "html"],
                                    key="vesper_hero_file_uploader",
                                )
                                st.checkbox(
                                    t["img_mode_toggle"],
                                    value=bool(st.session_state.get("vesper_force_image_mode", False)),
                                    key="vesper_force_image_mode",
                                )
                                if hasattr(st, "audio_input"):
                                    dictated_audio_clip = st.audio_input(
                                        t["dictate_lbl"],
                                        key="vesper_hero_dictate_mic",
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
                                else get_persona_label(k, locale).split()[0]
                            ),
                            label_visibility="collapsed",
                            key=f"hero_persona_sel_{active_id}",
                        )
                        if picked_p != cur_p:
                            current_thread["persona"] = picked_p
                            if current_thread.get("folder") not in st.session_state.get("vesper_custom_folders", {}):
                                current_thread["folder"] = PERSONAS[picked_p]["folder"]
                            save_workspace_to_db()
                    with c_live:
                        if st.button(
                            f"🎙 {t['live_btn_label']}",
                            key="hero_live_btn",
                            use_container_width=True,
                            help=t["live_btn_help"],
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
                            help=t["send_help"],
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
                            st.caption(f"{t['attachment_lbl']}: {msg['file_name']}")
                        st.markdown(
                            f"<div class='vesper-user-card'>{html_lib.escape(msg_content)}</div>",
                            unsafe_allow_html=True,
                        )
                        st.caption(ts_label)
                else:
                    p_key = msg.get("persona", "general")
                    p_label = get_persona_label(p_key, locale)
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

                        if msg.get("image_bytes"):
                            st.image(msg["image_bytes"], width=460)
                            st.download_button(
                                label=t["img_dl_btn"],
                                data=msg["image_bytes"],
                                file_name=f"vesper_image_{m_idx + 1}.png",
                                mime=msg.get("image_mime") or "image/png",
                                key=f"dl_gen_img_{m_idx}",
                            )

                        st.markdown(answer_txt or msg_content)

                        # Citované webové zdroje
                        sources = msg.get("sources") or []
                        if sources:
                            links_html = "".join(
                                f"<a class='vesper-source-link' href='{s.get('url', '#')}' target='_blank' rel='noopener noreferrer'>[{i + 1}] {s.get('title', 'Web')[:34]}</a>"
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

                        # Rýchle následné akcie + Skontrolovať chyby + Rýchla úprava textu
                        if msg_content.strip():
                            a1, a2, a3, a4, a5, a6 = st.columns([0.9, 0.9, 0.95, 0.9, 1.2, 0.95])
                            with a1:
                                if st.button(t["copy_btn"], use_container_width=True, key=f"cp_{m_idx}"):
                                    k_show = f"show_raw_{m_idx}"
                                    st.session_state[k_show] = not st.session_state.get(k_show, False)
                            with a2:
                                if st.button(t["sum_btn"], use_container_width=True, key=f"sum_{m_idx}"):
                                    st.session_state.auto_prompt = t["sum_prompt"]
                                    st.rerun()
                            with a3:
                                if st.button(t["simp_btn"], use_container_width=True, key=f"sim_{m_idx}"):
                                    st.session_state.auto_prompt = t["simp_prompt"]
                                    st.rerun()
                            with a4:
                                if st.button(t["quiz_btn"], use_container_width=True, key=f"qz_{m_idx}"):
                                    st.session_state.auto_prompt = t["quiz_prompt"]
                                    st.rerun()
                            with a5:
                                if st.button(t["audit_btn"], use_container_width=True, key=f"audit_{m_idx}"):
                                    st.session_state.auto_prompt = t["audit_prompt"]
                                    st.session_state["audit_next_turn"] = True
                                    st.rerun()
                            with a6:
                                if hasattr(st, "popover"):
                                    with st.popover(t["edit_btn"], use_container_width=True):
                                        excerpt = st.text_input(
                                            t["edit_excerpt_lbl"],
                                            placeholder=t["edit_excerpt_ph"],
                                            key=f"edit_exc_{m_idx}",
                                        )
                                        scope_note = (
                                            f"Apply ONLY to this specific excerpt from your previous response:\n\"{excerpt.strip()}\"\n"
                                            if excerpt.strip()
                                            else "Apply to your previous response above.\n"
                                        )
                                        eb1, eb2 = st.columns(2)
                                        with eb1:
                                            if st.button(t["edit_shorten_btn"], use_container_width=True, key=f"ed_sh_{m_idx}"):
                                                st.session_state.auto_prompt = f"{scope_note}Make it noticeably shorter and tighter while preserving key meaning."
                                                st.session_state["force_reply_locale"] = locale
                                                st.rerun()
                                            if st.button(t["edit_friendly_btn"], use_container_width=True, key=f"ed_fr_{m_idx}"):
                                                st.session_state.auto_prompt = f"{scope_note}Rewrite in a clearer, warmer, friendlier tone."
                                                st.session_state["force_reply_locale"] = locale
                                                st.rerun()
                                        with eb2:
                                            if st.button(t["edit_formal_btn"], use_container_width=True, key=f"ed_fm_{m_idx}"):
                                                st.session_state.auto_prompt = f"{scope_note}Rewrite in a polished, formal professional tone."
                                                st.session_state["force_reply_locale"] = locale
                                                st.rerun()
                                            if st.button(t["edit_expand_btn"], use_container_width=True, key=f"ed_ex_{m_idx}"):
                                                st.session_state.auto_prompt = f"{scope_note}Expand with concrete practical examples."
                                                st.session_state["force_reply_locale"] = locale
                                                st.rerun()
                                        lang_codes = list(LANGUAGE_NAMES.keys())
                                        tr_idx = lang_codes.index("en") if locale == "sk" and "en" in lang_codes else 0
                                        target_tr = st.selectbox(
                                            t["edit_trans_lbl"],
                                            options=lang_codes,
                                            index=tr_idx,
                                            format_func=lambda c: LANGUAGE_NAMES.get(c, c),
                                            key=f"ed_tr_sel_{m_idx}",
                                        )
                                        if st.button(t["edit_trans_btn"], type="primary", use_container_width=True, key=f"ed_tr_go_{m_idx}"):
                                            target_name = get_language_name(target_tr)
                                            st.session_state.auto_prompt = f"{scope_note}Translate accurately into {target_name}."
                                            st.session_state["force_reply_locale"] = target_tr
                                            st.rerun()

                            if st.session_state.get(f"show_raw_{m_idx}", False):
                                st.code(answer_txt or msg_content, language="markdown")

            # Lišta rýchlych nástrojov tesne nad písacím poľom: Diktovanie + Live + Režim obrázka
            _, c_chat_img, c_chat_dict, c_chat_live = st.columns([3.05, 1.35, 1.05, 1.05])
            with c_chat_img:
                st.checkbox(
                    t["img_mode_toggle"],
                    value=bool(st.session_state.get("vesper_force_image_mode", False)),
                    key="vesper_force_image_mode",
                )
            with c_chat_dict:
                if hasattr(st, "popover") and hasattr(st, "audio_input"):
                    with st.popover(f"🎙 {t['dictate_btn']}", use_container_width=True):
                        dictated_audio_clip = st.audio_input(
                            t["dictate_lbl"],
                            key="vesper_chat_dictate_mic",
                        )
            with c_chat_live:
                if st.button(
                    f"🎙 {t['live_btn_label']}",
                    key="chat_live_btn",
                    use_container_width=True,
                    help=t["live_btn_help"],
                ):
                    st.session_state.vesper_active_view = "live"
                    st.rerun()

    # 2. Vykreslenie pravého panela Štúdia Artefaktov
    if split_active and studio_col is not None:
        render_artifact_studio(studio_col, current_thread, locale=locale, theme=theme)

    # 2B. Spracovanie diktovania hlasom (prepis -> auto_prompt)
    if dictated_audio_clip is not None:
        dict_bytes = dictated_audio_clip.getvalue()
        dict_hash = hashlib.sha256(dict_bytes).hexdigest() if dict_bytes else ""
        if dict_bytes and dict_hash != st.session_state.get("vesper_last_dictate_hash"):
            st.session_state.vesper_last_dictate_hash = dict_hash
            avail = get_all_gemini_api_keys()
            if avail:
                with chat_col:
                    with st.spinner(t["dictate_spinner"]):
                        spoken_txt = transcribe_voice_dictation(avail, dict_bytes)
                if spoken_txt.strip():
                    st.session_state["auto_prompt"] = spoken_txt.strip()
                    st.rerun()
                else:
                    with chat_col:
                        st.warning(t["dictate_empty"])

    # 3. Spracovanie nového vstupu používateľa + automatické prepnutie jazyka
    chat_val = st.chat_input(t["chat_placeholder"]) if messages else None
    auto_val = st.session_state.pop("auto_prompt", None)
    forced_locale = st.session_state.pop("force_reply_locale", None)
    is_audit_turn = bool(st.session_state.pop("audit_next_turn", False))
    raw_prompt = chat_val or auto_val
    effective_uploaded_file = hero_uploaded_file or uploaded_file

    if raw_prompt:
        available_keys = get_all_gemini_api_keys()
        if not available_keys:
            with chat_col:
                render_missing_key_banner(locale, raw_prompt)
            st.stop()

        detected_locale = forced_locale or detect_language_from_text(raw_prompt, fallback_locale=locale)
        if detected_locale != locale:
            locale = detected_locale
            prefs["locale"] = detected_locale
            ensure_dynamic_locale_pack(detected_locale, available_keys)
            t = get_i18n(detected_locale)
            if not messages and current_thread.get("title") in ("Nový rozhovor", "New thread", ""):
                current_thread["title"] = t["new_chat"]

        old_persona = current_thread.get("persona", "general")
        expanded_prompt, target_persona = expand_slash_command(
            raw_prompt,
            old_persona,
        )
        current_thread["persona"] = target_persona
        if target_persona != old_persona and current_thread.get("folder") not in st.session_state.get("vesper_custom_folders", {}):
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
                final_user_prompt = f"{expanded_prompt}\n\n[{t['attachment_lbl']}: {attached_name}]\n```\n{decoded}\n```"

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
        if len(messages) <= 2 or current_thread.get("title") in ("Nový rozhovor", "New thread", t["new_chat"], ""):
            current_thread["title"] = generate_smart_title(expanded_prompt, available_keys)

        _write_query_params(get_active_workspace_id(), active_id)
        save_workspace_to_db()

        force_img = bool(st.session_state.pop("vesper_force_image_mode", False))
        is_image_req = should_handle_as_image_request(raw_prompt, force_flag=force_img)

        with chat_col:
            with st.chat_message("user"):
                if img_bytes:
                    st.image(img_bytes, width=280)
                if attached_name and not img_bytes:
                    st.caption(f"{t['attachment_lbl']}: {attached_name}")
                st.markdown(f"<div class='vesper-user-card'>{html_lib.escape(final_user_prompt)}</div>", unsafe_allow_html=True)

            # Vetva A: Generovanie / úprava obrázka priamo v chate
            if is_image_req:
                ref_img_bytes = img_bytes
                ref_img_mime = img_mime
                if ref_img_bytes is None:
                    for prev_m in reversed(messages[:-1]):
                        if prev_m.get("image_bytes"):
                            ref_img_bytes = prev_m["image_bytes"]
                            ref_img_mime = prev_m.get("image_mime")
                            break

                with st.chat_message("assistant"):
                    with st.spinner(t["img_gen_spinner"]):
                        img_res = generate_or_edit_vesper_image(
                            api_keys=available_keys,
                            prompt=raw_prompt,
                            source_image_bytes=ref_img_bytes,
                            source_image_mime=ref_img_mime,
                            locale=locale,
                        )
                    if img_res.get("ok"):
                        bot_msg = {
                            "id": f"a_{int(time.time() * 1000)}",
                            "role": "assistant",
                            "content": img_res.get("caption", t["img_done_caption"]),
                            "timestamp": time.time(),
                            "persona": target_persona,
                            "used_model": img_res.get("model", "gemini-image"),
                            "latency_sec": img_res.get("latency_sec", 0.0),
                            "sources": [],
                            "image_bytes": img_res.get("image_bytes"),
                            "image_mime": img_res.get("image_mime", "image/png"),
                        }
                        messages.append(bot_msg)
                        current_thread["updated_at"] = time.time()
                        save_workspace_to_db()
                        st.rerun()
                    else:
                        st.error(f"**{t['img_err_prefix']}**\n\n{img_res.get('error', '')}")
                        if messages and messages[-1]["role"] == "user":
                            messages.pop()
                            save_workspace_to_db()
                        st.stop()

            # Vetva B: Blesková textová/kódová/audit odpoveď
            with st.chat_message("assistant"):
                placeholder = st.empty()
                accumulated = ""
                sources: List[Dict[str, str]] = []
                fallback_notice: Optional[str] = None
                used_model_name = "gemini-4-neon" if is_audit_turn else prefs.get("model", DEFAULT_MODEL)
                is_fast = False if is_audit_turn else bool(prefs.get("fast_mode", True))
                web_enabled = bool(current_thread.get("web_search", False))
                t_req_start = time.perf_counter()

                api_contents = build_api_contents(messages, fast_mode=is_fast)
                persona_prompt = PERSONAS.get(target_persona, PERSONAS["general"])["prompt"]
                lang_directive = (
                    f"MANDATORY RESPONSE LANGUAGE / POVINNÝ JAZYK ODPOVEDE: "
                    f"Reply EXCLUSIVELY in {get_language_name(locale)} (code: {locale}), "
                    f"matching the exact language of the user's request, even if system notes or earlier messages used another language."
                )
                speed_hint = ""
                if is_fast and target_persona != "thinker":
                    speed_hint = (
                        "SPEED & CONCISENESS: Answer directly to the core point without filler intros "
                        "(ideally 100-220 words for normal questions unless full code or deep analysis is requested)."
                    )
                memory_ctx = build_knowledge_context(folder_id=current_thread.get("folder"))
                instr_parts = [p for p in (persona_prompt, lang_directive, speed_hint, memory_ctx) if p]
                full_instruction = "\n\n".join(instr_parts)
                temp_val = float(prefs.get("temperature", PERSONAS[target_persona]["temperature"]))

                stream_gen = robust_stream_gemini(
                    api_keys=available_keys,
                    selected_model=used_model_name,
                    api_contents=api_contents,
                    system_instruction=full_instruction,
                    web_search=web_enabled,
                    temperature=temp_val,
                    persona="thinker" if is_audit_turn else target_persona,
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
                                                "title": g_chunk.web.title or "Web",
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
                        st.error(f"**{t['api_err_prefix']}**\n\n{info_msg}")
                        if messages and messages[-1]["role"] == "user":
                            messages.pop()
                            save_workspace_to_db()
                        st.stop()

                if got_chunk and accumulated.strip():
                    elapsed_sec = round(max(0.1, time.perf_counter() - t_req_start), 2)
                    placeholder.empty()
                    if fallback_notice:
                        st.info(fallback_notice)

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
