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
import contextlib
import csv
import difflib
import hashlib
import html as html_lib
import inspect
import io
import ipaddress
import json
import math
import os
import random
import re
import socket
import sqlite3
import struct
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
import uuid
import wave
import zipfile
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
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

VIDEO_MODELS: List[str] = [
    "gemini-omni-1.2-flash",
    "veo-3.0-generate-001",
    "veo-2.0-generate-001",
]

TTS_MODELS: List[str] = [
    "gemini-3.8-flash-lite-tts",
    "gemini-3.8-flash-tts",
    "gemini-2.5-flash-preview-tts",
    "gemini-2.5-pro-preview-tts",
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

BUILTIN_WORKFLOWS: List[Dict[str, Any]] = [
    {
        "id": "wf_doc_audit",
        "persona": "analyst",
        "title_sk": "Analýza → Riziká → Akčný plán",
        "title_en": "Analysis → Risks → Action Plan",
        "desc_sk": "V troch krokoch rozoberie podklady, odhalí slabé miesta a vytvorí konkrétny plán krokov.",
        "desc_en": "Breaks down inputs, identifies hidden risks, and produces a concrete action plan.",
        "steps_sk": [
            "Podrobne analyzuj nasledujúce zadanie/podklady a vytiahni 5–7 kľúčových faktov a cieľov.",
            "Na základe predchádzajúcej analýzy nájdi hlavné riziká, chýbajúce predpoklady a úzke miesta.",
            "Zostav konkrétny časový akčný plán (Krok, Priorita, Zodpovednosť, Výstup) v prehľadnej tabuľke.",
        ],
        "steps_en": [
            "Analyze the input thoroughly and extract 5–7 core facts and goals.",
            "Based on your previous analysis, identify major risks, missing assumptions, and bottlenecks.",
            "Create an actionable roadmap table (Step, Priority, Owner, Deliverable).",
        ],
    },
    {
        "id": "wf_launch",
        "persona": "writer",
        "title_sk": "Produktový koncept → Landing Page → E-mail",
        "title_en": "Concept → Landing Copy → Launch Email",
        "desc_sk": "Navrhne hodnotovú ponuku, napíše texty na web a pripraví oznamovací e-mail klientom.",
        "desc_en": "Defines value proposition, drafts landing page copy, and writes a launch email.",
        "steps_sk": [
            "Definuj cieľovú skupinu, hlavný problém a jasnú hodnotovú ponuku (Value Proposition) pre tento projekt.",
            "Na základe predchádzajúcej ponuky napíš štruktúru a texty modernej landing page (Hero, Výhody, FAQ, CTA).",
            "Vytvor pútavý a stručný spúšťací e-mail pre existujúcich zákazníkov s jasným CTA.",
        ],
        "steps_en": [
            "Define the target audience, core problem, and clear value proposition for this project.",
            "Draft landing page sections and copy (Hero, Benefits, FAQ, CTA) based on the positioning above.",
            "Write a concise, engaging launch announcement email with a clear call to action.",
        ],
    },
    {
        "id": "wf_code_hardening",
        "persona": "architect",
        "title_sk": "Návrh kódu → Bezpečnostný audit → Testy",
        "title_en": "Code Design → Security Review → Unit Tests",
        "desc_sk": "Vytvorí implementáciu, kriticky ju skontroluje na chyby a dopíše automatické testy.",
        "desc_en": "Generates implementation, audits edge cases/security, and writes unit tests.",
        "steps_sk": [
            "Navrhni a napíš čistý, modulárny produkčný kód pre zadanú požiadavku.",
            "Kriticky skontroluj kód z predchádzajúceho kroku: nájdi okrajové prípady, chyby výkonu alebo bezpečnostné riziká a oprav kód.",
            "Napíš kompletné jednotkové testy (`pytest` / `unittest`) pokrývajúce normálne aj hraničné scenáre.",
        ],
        "steps_en": [
            "Design and write clean, modular production code for the requested task.",
            "Audit the code from the previous step for bugs, edge cases, and security issues, then provide the hardened version.",
            "Write thorough unit tests covering normal and edge-case scenarios.",
        ],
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
        "studio_chart_tab": "Graf",
        "studio_run_tab": "Spustiť Python",
        "studio_run_btn": "▶ Spustiť kód",
        "studio_run_ok": "Výstup vykonávania",
        "studio_run_empty": "(Skript dobehol bez výstupu do konzoly)",
        "chart_type_lbl": "Typ grafu",
        "chart_x_lbl": "Os X (kategória)",
        "chart_y_lbl": "Os Y (hodnota)",
        "chart_no_num": "CSV tabuľka neobsahuje číselný stĺpec na vykreslenie grafu.",
        "mermaid_dl_svg": "Stiahnuť diagram (.svg)",
        "url_loaded_lbl": "Načítané odkazy",
        "tts_read_btn": "🔊 Prečítať",
        "tts_spinner": "Pripravujem hlasovú nahrávku...",
        "tts_err": "Nepodarilo sa vytvoriť hlasovú nahrávku.",
        "user_edit_btn": "✏️ Upraviť",
        "user_resend_btn": "Odoslať znova",
        "regen_btn": "🔄 Skúsiť znova",
        "branch_btn": "🌿 Vetviť",
        "branch_suffix": "Vetva",
        "ab_toggle": "⚖️ Porovnať A/B",
        "ab_model_b_lbl": "Druhý model (B)",
        "ab_choose_btn": "✅ Vybrať túto odpoveď",
        "ab_banner": "Vyberte lepšiu odpoveď — druhá sa zahodí a vybraná ostane v histórii:",
        "pl_tab_templates": "📚 Šablóny",
        "pl_tab_workflows": "⛓️ Mini-Workflowy",
        "wf_input_lbl": "Vstupný text / zadanie pre workflow",
        "wf_input_ph": "Vložte tému, podklady alebo cieľ...",
        "wf_run_btn": "▶ Spustiť workflow",
        "wf_running": "Spúšťam krok {step}/{total}...",
        "wf_new_title": "Vytvoriť vlastný reťazený workflow",
        "wf_name_lbl": "Názov workflow",
        "wf_steps_lbl": "Kroky (jeden krok na riadok)",
        "wf_add_btn": "Uložiť workflow",
        "incognito_btn": "🕵️ Inkognito",
        "incognito_banner": "🕵️ Inkognito režim — tento rozhovor sa neukladá do histórie ani nepoužíva projektovú pamäť.",
        "incognito_exit": "Ukončiť inkognito",
        "pl_tab_diff": "🔍 Porovnávač (Diff)",
        "diff_a_lbl": "Verzia A (pôvodná)",
        "diff_b_lbl": "Verzia B (nová)",
        "diff_upload_lbl": "Nahrať súbor (voliteľné)",
        "diff_stats": "+{added} pridaných · -{removed} odstránených · {unchanged} zhodných riadkov",
        "diff_empty": "Vložte alebo nahrajte oba texty / kódy na zobrazenie presných rozdielov.",
        "diff_ai_btn": "🤖 Analyzovať rozdiely a riziká",
        "diff_ai_spinner": "Analyzujem rozdiely medzi verziami...",
        "pl_tab_briefing": "☀️ Denný briefing",
        "brief_desc": "Uložte si sledované témy alebo verejné odkazy a jedným klikom získajte aktuálny súhrn s overenými zdrojmi.",
        "brief_topic_lbl": "Téma alebo otázka (napr. Kurz EUR/USD, novinky v AI)",
        "brief_url_lbl": "URL adresa na sledovanie (voliteľné)",
        "brief_add_btn": "Pridať do briefingu",
        "brief_run_btn": "☀️ Vygenerovať briefing teraz",
        "brief_empty": "Zatiaľ nemáte žiadne položky briefingu — pridajte prvú tému vyššie.",
        "analytics_title": "Prehľad rýchlosti a používania modelov",
        "analytics_empty": "Zatiaľ nemáte zaznamenané žiadne odpovede — štatistiky sa zobrazia po prvej správe.",
        "analytics_total": "Odpovede",
        "analytics_avg_lat": "Priemerná odozva",
        "analytics_fast_lat": "Najrýchlejšia",
        "analytics_top_model": "Najpoužívanejší",
        "analytics_chart_cnt": "Počet odpovedí podľa modelu",
        "analytics_chart_lat": "Priemerná odozva (s) podľa modelu",
        "analytics_recent": "Posledné dopyty",
        "zip_summary_lbl": "ZIP archív ({n} súborov)",
        "pl_tab_translate": "🌐 Prekladač",
        "trans_desc": "Nahrajte dokument (.docx, .pdf, .md, .txt) alebo vložte text — Vesper ho preloží so zachovaním nadpisov a tabuliek.",
        "trans_upload_lbl": "Dokument na preklad (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Alebo vložte text na preklad",
        "trans_target_lbl": "Cieľový jazyk",
        "trans_note_lbl": "Štýl / slovník (voliteľné, napr. právny štýl)",
        "trans_run_btn": "🌐 Preložiť celý dokument",
        "trans_spinner": "Prekladám dokument so zachovaním štruktúry...",
        "trans_dl_md": "Stiahnuť (.md)",
        "trans_dl_docx": "Stiahnuť (.docx)",
        "custom_personas_title": "Vlastné AI roly (Personas)",
        "persona_name_lbl": "Názov role (napr. Právnik SR, Účtovník)",
        "persona_prompt_lbl": "Systémové pravidlá a štýl odpovede",
        "persona_add_btn": "Uložiť rolu",
        "bm_btn": "★ Uložiť",
        "bm_saved_btn": "★ Uložené",
        "bookmarks_title": "Obľúbené odpovede (Záložky)",
        "bookmarks_empty": "Zatiaľ nemáte uložené žiadne obľúbené odpovede.",
        "todo_btn": "✅ Úlohy",
        "todo_title": "Akčné kroky (Checklist)",
        "todo_add_ph": "Pridať vlastnú úlohu...",
        "todo_clear_done": "Vymazať hotové",
        "pl_tab_audit": "📑 Audit zmlúv",
        "audit_doc_desc": "Nahrajte zmluvu, faktúru alebo obchodné podmienky — Vesper vytiahne sumy, termíny a červené vlajky do tabuľky s exportom do Excelu.",
        "audit_doc_up_lbl": "Zmluva alebo faktúra (.pdf, .docx, .txt, obrázok)",
        "audit_doc_ta_lbl": "Alebo vložte text dokumentu",
        "audit_doc_run_btn": "📑 Spustiť audit rizík a termínov",
        "audit_doc_spinner": "Kontrolujem rizikové ustanovenia, sumy a termíny...",
        "audit_doc_dl_xlsx": "Stiahnuť tabuľku (.xlsx)",
        "hero_sugg_1": "💻 Navrhnúť UI",
        "hero_sugg_1_prompt": "/ui Navrhni moderný, responzívny finančný KPI dashboard v čistom HTML/CSS s prehľadnými kartami.",
        "hero_sugg_2": "📊 Analyzovať trendy",
        "hero_sugg_2_prompt": "Priprav prehľad 5 kľúčových technologických trendov na rok 2026 vrátane porovnávacej tabuľky.",
        "hero_sugg_3": "🐍 Python skript",
        "hero_sugg_3_prompt": "/kod Napíš čistý Python skript na automatické spracovanie a sumarizáciu CSV reportov.",
        "hero_sugg_4": "☀️ Správy (Web)",
        "hero_sugg_4_prompt": "Vyhľadaj a zhrň najdôležitejšie správy z posledných 24 hodín v oblasti AI a ekonomiky s overenými odkazmi.",
        "pl_cat_create": "✨ Prompty & Tvorba",
        "pl_cat_docs": "📊 Dokumenty, Dáta & Web",
        "pl_cat_strategy": "🧠 Stratégia, Plány & Učenie",
        "pl_tab_slides": "🎞️ Prezentácie",
        "slides_desc": "Zadajte tému alebo text — Vesper vytvorí kompletnú prezentáciu s náhľadom, poznámkami a exportom do PowerPointu (.pptx).",
        "slides_topic_lbl": "Téma, cieľ alebo text podkladu",
        "slides_count_lbl": "Počet slidov",
        "slides_run_btn": "🎞️ Vytvoriť prezentáciu",
        "slides_spinner": "Pripravujem štruktúru slidov a poznámky pre rečníka...",
        "slides_dl_pptx": "Stiahnuť (.pptx)",
        "slides_notes_lbl": "Poznámky rečníka",
        "pl_tab_meeting": "🎙️ Stretnutia",
        "meet_desc": "Nahrajte audio (.mp3, .wav, .m4a) alebo nahrajte hlas — Vesper vytvorí zápisnicu, rozhodnutia, úlohy a follow-up e-mail.",
        "meet_up_lbl": "Audio záznam stretnutia / prednášky",
        "meet_mic_lbl": "Alebo nahrajte priamo cez mikrofón",
        "meet_run_btn": "🎙️ Analyzovať stretnutie",
        "meet_spinner": "Prepisujem nahrávku a extrahujem rozhodnutia a úlohy...",
        "meet_push_todo_btn": "✅ Pridať úlohy do aktívneho rozhovoru",
        "meet_pushed_ok": "Úlohy boli pridané do checklistu aktívneho rozhovoru.",
        "pl_tab_bi": "📊 Excel/CSV Analýza",
        "bi_desc": "Nahrajte .csv alebo .xlsx tabuľku — okamžite uvidíte štatistiky, grafy a môžete sa pýtať ľudskou rečou.",
        "bi_up_lbl": "Dátová tabuľka (.csv, .xlsx)",
        "bi_q_lbl": "Otázka k dátam (napr. Trendy, anomálie, TOP položky)",
        "bi_run_btn": "📊 Analyzovať dáta",
        "bi_spinner": "Analyzujem stĺpce, korelácie a anomálie...",
        "bi_rows_lbl": "Riadky",
        "bi_cols_lbl": "Stĺpce",
        "bi_miss_lbl": "Chýbajúce",
        "pl_tab_roundtable": "🗣️ Porada AI",
        "rt_desc": "Vyberte 2 až 4 expertov — rozoberú váš nápad z viacerých uhlov pohľadu a vytvoria víťazný plán.",
        "rt_personas_lbl": "Účastníci porady (2–4 roly)",
        "rt_topic_lbl": "Téma alebo problém na poradu",
        "rt_run_btn": "🗣️ Spustiť poradu expertov",
        "rt_spinner": "Experti diskutujú a hľadajú riešenie...",
        "rt_send_chat_btn": "💬 Preniesť závery do nového rozhovoru",
        "pl_tab_planner": "📅 Plánovač (.ics)",
        "plan_desc": "Zadajte cieľ a dátum štartu — Vesper zostaví harmonogram s míľnikmi, Gantt diagramom a súborom .ics pre kalendár.",
        "plan_goal_lbl": "Cieľ projektu a obmedzenia",
        "plan_start_lbl": "Dátum štartu",
        "plan_weeks_lbl": "Trvanie (týždne)",
        "plan_run_btn": "📅 Vytvoriť harmonogram",
        "plan_spinner": "Plánujem fázy, míľniky a termíny...",
        "plan_dl_ics": "Stiahnuť do kalendára (.ics)",
        "pl_tab_study": "🧠 Štúdium",
        "study_desc": "Vložte poznámky alebo nahrajte dokument — Vesper vytvorí interaktívne kartičky s adaptívnym precvičovaním.",
        "study_up_lbl": "Študijný materiál (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Alebo vložte poznámky / učivo",
        "study_run_btn": "🧠 Vygenerovať kartičky",
        "study_spinner": "Vytváram pamäťové kartičky...",
        "study_flip_btn": "👁️ Ukázať / Skryť odpoveď",
        "study_know_btn": "✅ Viem",
        "study_again_btn": "🔁 Ešte precvičiť",
        "study_only_todo": "Skúšať len neovládané",
        "study_reset_btn": "🔄 Resetovať pokrok",
        "study_all_done": "🎉 Všetky kartičky v tomto balíku ovládaš!",
        "pl_tab_decision": "⚖️ Rozhodnutia",
        "dec_desc": "Porovnajte možnosti cez váženú bodovaciu maticu a 3 scenáre (optimistický, reálny, krízový).",
        "dec_problem_lbl": "Čo sa rozhodujete vybrať?",
        "dec_options_lbl": "Možnosti (oddelené čiarkou alebo po riadkoch)",
        "dec_criteria_lbl": "Dôležité kritériá (napr. Cena, Kvalita, Riziko)",
        "dec_run_btn": "⚖️ Vyhodnotiť možnosti",
        "dec_spinner": "Počítam bodovanie a modelujem scenáre...",
        "pl_tab_reply": "✉️ Odpovede",
        "rep_desc": "Vložte prijatý e-mail, správu alebo screenshot — jedným klikom dostanete 3 hotové odpovede v rôznych tónoch.",
        "rep_up_lbl": "Screenshot správy (nepovinné)",
        "rep_ta_lbl": "Text prijatého e-mailu / správy",
        "rep_goal_lbl": "Čo chcete dosiahnuť (nepovinné)",
        "rep_run_btn": "✉️ Pripraviť 3 odpovede",
        "rep_spinner": "Pripravujem 3 varianty odpovede...",
        "pl_tab_watch": "🌐 Sledovač webov",
        "watch_desc": "Sledujte zmeny na vybraných stránkach (cenníky, konkurencia, zákony) oproti poslednej uloženej snímke.",
        "watch_name_lbl": "Názov sledovania",
        "watch_url_lbl": "Verejná URL adresa (https://...)",
        "watch_add_btn": "Pridať stránku",
        "watch_check_btn": "🔍 Skontrolovať zmeny",
        "watch_spinner": "Sťahujem stránku a porovnávam rozdiely...",
        "watch_empty": "Zatiaľ nesledujete žiadnu stránku.",
        "watch_init_snap": "Prvá snímka uložená. Pri ďalšej kontrole uvidíte presné rozdiely.",
        "watch_no_diff": "Žiadna zmena od poslednej kontroly.",
        "brand_title": "🎨 Firemný Brand Kit",
        "brand_desc": "Nastavte farby, tón a štýl značky — Vesper ich použije pri tvorbe webov, SVG a prezentácií.",
        "brand_enable_lbl": "Používať Brand Kit v odpovediach a Štúdiu",
        "brand_name_lbl": "Názov značky",
        "brand_primary_lbl": "Primárna farba",
        "brand_accent_lbl": "Akcentová farba",
        "brand_tone_lbl": "Tón a štýl značky",
        "brand_logo_lbl": "Logo/ukážka pre vytiahnutie farieb (nepovinné)",
        "brand_extract_btn": "🎨 Vytiahnuť farby a tón z obrázka",
        "nav_feedback": "💬 Spätná väzba",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Spätná väzba a nahlásenie problému",
        "fb_desc": "Narazili ste na chybu alebo máte nápad? Pošlite nám správu priamo na tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Typ správy",
        "fb_subj_lbl": "Predmet",
        "fb_msg_lbl": "Popis problému alebo návrhu",
        "fb_email_lbl": "Váš kontaktný e-mail (nepovinné)",
        "fb_diag_chk": "Priložiť technickú diagnostiku (model, jazyk — bez obsahu chatov)",
        "fb_send_btn": "📨 Odoslať spätnú väzbu",
        "fb_mailto_btn": "✉️ Otvoriť e-mail pre tomasgrno1@outlook.com",
        "fb_sent_ok": "Spätná väzba bola odoslaná na tomasgrno1@outlook.com!",
        "fb_mailto_note": "Ak sa automatický odosielač nepoužil, kliknite na tlačidlo nižšie — okamžite otvorí predvyplnený e-mail pre tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Riešenie problémov",
        "help_desc": "Rýchle riešenia najčastejších situácií. Ak vám postup nepomôže, napíšte nám cez Spätnú väzbu.",
        "help_go_fb": "💬 Nefunguje to? Poslať spätnú väzbu na tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Hľadať všade",
        "gsearch_ph": "Hľadať v chatoch, záložkách, pamäti, úlohách...",
        "opt_prompt_btn": "✨ Vylepšiť",
        "opt_prompt_ph": "Napíšte krátky nápad na vylepšenie...",
        "opt_apply_btn": "🚀 Odoslať vylepšený prompt",
        "pii_toggle": "🛡️ Anonymizér",
        "pii_help": "Pred odoslaním skryje e-maily, IBAN, telefóny a API kľúče a v odpovedi ich vráti späť.",
        "ab_persona_b_lbl": "Persona B (súboj)",
        "timetravel_btn": "⏪ Sem",
        "export_html_snap": "🌐 HTML Snapshot",
        "pl_cat_auto": "⚡ Automatizácia, Tréning & Zdieľanie",
        "pl_tab_invoice": "🧾 Faktúry & Ponuky",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 UI Klonovač",
        "pl_tab_career": "📄 CV & Kariéra",
        "pl_tab_mindmap": "🎨 Mind-Map & Info",
        "pl_tab_receipts": "🧾 Bločky → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Video Dekodér",
        "pl_tab_finlab": "🧮 Finančné Lab.",
        "pl_tab_travel": "🌍 Cesty & Eventy",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Týždenný Digest",
        "pl_tab_roleplay": "🎭 Roleplay Tréner",
        "pl_tab_snapshot": "🌐 HTML Snapshot",
        "inv_run": "🧾 Vytvoriť PDF faktúru / ponuku",
        "inv_dl": "⬇️ Stiahnuť PDF dokument",
        "soc_run": "📱 Vygenerovať kampaň pre siete",
        "uic_run": "📸 Nakódovať UI prototyp",
        "car_run": "📄 Analyzovať CV a ponuku",
        "mm_run": "🎨 Vytvoriť infografiku / mind-mapu",
        "rec_run": "🧾 Vyťažiť doklady do Excelu",
        "res_run": "🕵️ Spustiť Deep Research",
        "vid_run": "🎬 Dekódovať video / podcast",
        "fin_run": "🧮 Vypočítať scenár & AI stratégiu",
        "trv_run": "🌍 Naplánovať itinerár + .ics",
        "pip_run": "🔗 Spustiť reťazec úloh",
        "cr_run": "💻 Spustiť Code & Security Audit",
        "dig_run": "📊 Vyhodnotiť týždenný digest",
        "rp_run": "🎭 Odoslať odpoveď v simulácii",
        "snap_dl": "⬇️ Stiahnuť zdieľateľnú .html stránku",
        "pl_tab_podcast": "🎙️ AI Podcast",
        "pod_run": "🎙️ Vytvoriť 2-hlasový Podcast",
        "pl_tab_scam": "🔐 Detektor podvodov",
        "scam_run": "🔐 Vyhodnotiť riziko podvodu",
        "pl_tab_shop": "🛍️ Rádca nákupov",
        "shop_run": "🛍️ Porovnať a vybrať víťaza",
        "pl_tab_legal": "🧾 Zmluvy & GDPR",
        "leg_run": "🧾 Vygenerovať právny dokument",
        "pl_tab_langsim": "🌍 Jazykový tréner",
        "ls_run": "🌍 Odoslať repliku v jazyku",
        "pl_tab_markets": "📈 Kurzy & Portfólio",
        "mkt_run": "📈 Načítať kurzy a vyhodnotiť",
        "pl_tab_tax2026": "🧮 TPP vs Živnosť vs s.r.o.",
        "tax_run": "🧮 Vypočítať odvody a AI tipy",
        "pl_tab_academic": "🔬 Akademické PDF",
        "aca_run": "🔬 Analyzovať s citáciou strán",
        "pl_tab_moodboard": "🖼️ Moodboard & Logo",
        "mb_run": "🖼️ Vygenerovať sériu konceptov",
        "pl_tab_games": "🎮 Hry & Kvízy",
        "gam_run": "🎮 Vytvoriť hrateľnú HTML hru",
        "pl_tab_coldseq": "📧 Cold-Email Sekvencer",
        "csq_run": "📧 Pripraviť 4-krokovú kampaň",
        "studio_zip_dl": "📦 Stiahnuť web (.zip)",
        "kg_title": "🗂️ Smart Knowledge Graph (Mapa prepojení)",
        "kg_desc": "Vizuálna sieť prepojených vlákien, poznámok pamäte, záložiek a úloh podľa tém.",
        "slash_title": "⚡ Vlastné Slash skratky (/prikaz)",
        "slash_add_btn": "Uložiť skratku",
        "pom_toggle": "🍅 Fokus",
        "pom_title": "🍅 Fokus Timer (Pomodoro)",
        "pl_tab_vidgen": "🎥 AI Video Štúdio",
        "vidgen_run": "🎥 Vygenerovať video",
        "vidgen_dl": "⬇️ Stiahnuť video (.mp4)",
        "tut_open_btn": "🎓 Spustiť tutoriál (20 kariet)",
        "tut_badge": "Sprievodca Vesperom",
        "tut_prev": "← Späť",
        "tut_next": "Ďalej →",
        "tut_finish": "✅ Dokončiť a začať",
        "tut_skip": "Preskočiť",
        "tut_tip_lbl": "💡 Tip na vyskúšanie",
        "bv_title": "💻 Lokálne ukladanie v prehliadači (Windows disk)",
        "bv_desc": "Automaticky ukladá všetky rozhovory, pamäť a nastavenia priamo do IndexedDB + localStorage vo vašom prehliadači na disku. Ak sa cloud reštartuje, história sa sama obnoví.",
        "bv_toggle": "Automaticky ukladať do prehliadača (IndexedDB)",
        "bv_pull_btn": "🔄 Obnoviť z prehliadača",
        "bv_push_btn": "💾 Zálohovať do prehliadača teraz",
        "bv_clear_btn": "🧹 Vymazať dáta v prehliadači",
        "bv_status_on": "Aktívne · Priestor '{ws}' sa priebežne ukladá do úložiska prehliadača na disku.",
        "bv_status_off": "Pozastavené · Automatické ukladanie do prehliadača je vypnuté.",
        "bv_restored_toast": "💾 Konverzácie boli automaticky obnovené z lokálneho úložiska prehliadača.",
        "pl_tab_clipsolve": "📸 Riešič (Ctrl+V)",
        "pl_tab_factcheck": "🔍 Overovač faktov",
        "pl_tab_cvstudio": "📄 CV & Motivačný list",
        "pl_tab_fridge": "🍽️ Chladnička & Nákup",
        "pl_tab_autohome": "🚗 Auto & Domácnosť",
        "pl_tab_audiolab": "🎵 Zvuk & Focus Štúdio",
        "pl_tab_qrstudio": "📱 QR & Vizitky",
        "pl_tab_habits": "📅 Návyky & Bilancia",
        "wf_win_title": "📁 Zrkadlenie do Windows priečinka (Chrome / Edge)",
        "wf_win_desc": "Uloží všetky vlákna ako čitateľné .md súbory + plnú .json zálohu priamo do vybraného priečinka vo Windows (napr. Dokumenty\\Vesper).",
        "diff_dl_html": "⬇️ Stiahnuť farebný Diff (.html)",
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
        "studio_chart_tab": "Chart",
        "studio_run_tab": "Run Python",
        "studio_run_btn": "▶ Run code",
        "studio_run_ok": "Execution output",
        "studio_run_empty": "(Script finished with no console output)",
        "chart_type_lbl": "Chart type",
        "chart_x_lbl": "X axis (label)",
        "chart_y_lbl": "Y axis (value)",
        "chart_no_num": "CSV table has no numeric column to plot.",
        "mermaid_dl_svg": "Download diagram (.svg)",
        "url_loaded_lbl": "Loaded links",
        "tts_read_btn": "🔊 Read aloud",
        "tts_spinner": "Generating voice audio...",
        "tts_err": "Could not synthesize voice audio.",
        "user_edit_btn": "✏️ Edit",
        "user_resend_btn": "Resend",
        "regen_btn": "🔄 Regenerate",
        "branch_btn": "🌿 Branch",
        "branch_suffix": "Branch",
        "ab_toggle": "⚖️ Compare A/B",
        "ab_model_b_lbl": "Model B",
        "ab_choose_btn": "✅ Choose this reply",
        "ab_banner": "Pick the stronger response to save into your thread:",
        "pl_tab_templates": "📚 Templates",
        "pl_tab_workflows": "⛓️ Mini-Workflows",
        "wf_input_lbl": "Input text / task for workflow",
        "wf_input_ph": "Enter topic, notes, or goal...",
        "wf_run_btn": "▶ Run workflow",
        "wf_running": "Running step {step}/{total}...",
        "wf_new_title": "Create custom chained workflow",
        "wf_name_lbl": "Workflow title",
        "wf_steps_lbl": "Steps (one step per line)",
        "wf_add_btn": "Save workflow",
        "incognito_btn": "🕵️ Incognito",
        "incognito_banner": "🕵️ Incognito mode — this thread is not saved to history and does not load project memory.",
        "incognito_exit": "Exit incognito",
        "pl_tab_diff": "🔍 Diff Compare",
        "diff_a_lbl": "Version A (original)",
        "diff_b_lbl": "Version B (updated)",
        "diff_upload_lbl": "Upload file (optional)",
        "diff_stats": "+{added} added · -{removed} removed · {unchanged} unchanged lines",
        "diff_empty": "Paste or upload both versions to inspect line-by-line differences.",
        "diff_ai_btn": "🤖 Summarize differences & risks",
        "diff_ai_spinner": "Analyzing differences between versions...",
        "pl_tab_briefing": "☀️ Daily Briefing",
        "brief_desc": "Save watched topics or public URLs and generate an up-to-date grounded briefing in one click.",
        "brief_topic_lbl": "Topic or question (e.g. AI engineering news)",
        "brief_url_lbl": "URL to watch (optional)",
        "brief_add_btn": "Add to briefing",
        "brief_run_btn": "☀️ Generate briefing now",
        "brief_empty": "No briefing items yet — add your first topic above.",
        "analytics_title": "Model Speed & Usage Analytics",
        "analytics_empty": "No model responses recorded yet — charts appear after your first reply.",
        "analytics_total": "Responses",
        "analytics_avg_lat": "Avg latency",
        "analytics_fast_lat": "Fastest",
        "analytics_top_model": "Top model",
        "analytics_chart_cnt": "Responses per model",
        "analytics_chart_lat": "Average latency (s) per model",
        "analytics_recent": "Recent requests",
        "zip_summary_lbl": "ZIP archive ({n} files)",
        "pl_tab_translate": "🌐 Translator",
        "trans_desc": "Upload a document (.docx, .pdf, .md, .txt) or paste text — Vesper translates it while preserving headings and tables.",
        "trans_upload_lbl": "Document to translate (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Or paste text to translate",
        "trans_target_lbl": "Target language",
        "trans_note_lbl": "Style / glossary note (optional)",
        "trans_run_btn": "🌐 Translate full document",
        "trans_spinner": "Translating document while preserving structure...",
        "trans_dl_md": "Download (.md)",
        "trans_dl_docx": "Download (.docx)",
        "custom_personas_title": "Custom AI Personas",
        "persona_name_lbl": "Persona name (e.g. Legal Counsel, CFO)",
        "persona_prompt_lbl": "System rules and response style",
        "persona_add_btn": "Save persona",
        "bm_btn": "★ Save",
        "bm_saved_btn": "★ Saved",
        "bookmarks_title": "Bookmarked Replies",
        "bookmarks_empty": "You have no saved bookmarks yet.",
        "todo_btn": "✅ Tasks",
        "todo_title": "Action Checklist",
        "todo_add_ph": "Add custom task...",
        "todo_clear_done": "Clear done",
        "pl_tab_audit": "📑 Contract Audit",
        "audit_doc_desc": "Upload a contract, invoice, or terms — Vesper extracts amounts, deadlines, and red flags into a table with Excel export.",
        "audit_doc_up_lbl": "Contract or invoice (.pdf, .docx, .txt, image)",
        "audit_doc_ta_lbl": "Or paste document text",
        "audit_doc_run_btn": "📑 Run risk & deadline audit",
        "audit_doc_spinner": "Reviewing risk clauses, amounts, and deadlines...",
        "audit_doc_dl_xlsx": "Download table (.xlsx)",
        "hero_sugg_1": "💻 Design UI",
        "hero_sugg_1_prompt": "/ui Design a modern responsive financial KPI dashboard in clean HTML/CSS with clear metric cards.",
        "hero_sugg_2": "📊 Compare trends",
        "hero_sugg_2_prompt": "Create a concise overview of 5 key technology trends for 2026 with a comparison table.",
        "hero_sugg_3": "🐍 Python script",
        "hero_sugg_3_prompt": "/kod Write a clean Python script for summarizing CSV reports automatically.",
        "hero_sugg_4": "☀️ Web news",
        "hero_sugg_4_prompt": "Search and summarize the most important AI and economic news from the last 24 hours with verified links.",
        "pl_cat_create": "✨ Prompts & Creation",
        "pl_cat_docs": "📊 Docs, Data & Web",
        "pl_cat_strategy": "🧠 Strategy, Plans & Study",
        "pl_tab_slides": "🎞️ Presentations",
        "slides_desc": "Enter a topic or source notes — Vesper builds a full presentation with speaker notes and PowerPoint (.pptx) export.",
        "slides_topic_lbl": "Topic, goal, or source text",
        "slides_count_lbl": "Slide count",
        "slides_run_btn": "🎞️ Create Presentation",
        "slides_spinner": "Building slide deck structure and speaker notes...",
        "slides_dl_pptx": "Download (.pptx)",
        "slides_notes_lbl": "Speaker notes",
        "pl_tab_meeting": "🎙️ Meetings",
        "meet_desc": "Upload audio (.mp3, .wav, .m4a) or record via mic — Vesper extracts transcript, decisions, tasks, and follow-up email.",
        "meet_up_lbl": "Meeting / lecture audio file",
        "meet_mic_lbl": "Or record directly via microphone",
        "meet_run_btn": "🎙️ Analyze Meeting",
        "meet_spinner": "Transcribing audio and extracting decisions & tasks...",
        "meet_push_todo_btn": "✅ Add tasks to active thread",
        "meet_pushed_ok": "Tasks added to the active thread checklist.",
        "pl_tab_bi": "📊 Excel/CSV BI",
        "bi_desc": "Upload a .csv or .xlsx table — inspect instant stats, charts, and ask questions in plain language.",
        "bi_up_lbl": "Data table (.csv, .xlsx)",
        "bi_q_lbl": "Question about the data (trends, anomalies, top items...)",
        "bi_run_btn": "📊 Analyze Data",
        "bi_spinner": "Analyzing columns, correlations, and anomalies...",
        "bi_rows_lbl": "Rows",
        "bi_cols_lbl": "Columns",
        "bi_miss_lbl": "Missing",
        "pl_tab_roundtable": "🗣️ AI Roundtable",
        "rt_desc": "Pick 2 to 4 expert personas — they debate your idea from multiple angles and synthesize a winning plan.",
        "rt_personas_lbl": "Panelists (2–4 personas)",
        "rt_topic_lbl": "Topic or challenge to debate",
        "rt_run_btn": "🗣️ Start AI Roundtable",
        "rt_spinner": "Experts are debating and synthesizing recommendations...",
        "rt_send_chat_btn": "💬 Send summary to new chat",
        "pl_tab_planner": "📅 Planner (.ics)",
        "plan_desc": "Enter goal and start date — Vesper builds a phased roadmap, Gantt chart, and .ics calendar file.",
        "plan_goal_lbl": "Project goal and constraints",
        "plan_start_lbl": "Start date",
        "plan_weeks_lbl": "Duration (weeks)",
        "plan_run_btn": "📅 Build Roadmap",
        "plan_spinner": "Planning phases, milestones, and dates...",
        "plan_dl_ics": "Download Calendar (.ics)",
        "pl_tab_study": "🧠 Study Arena",
        "study_desc": "Paste notes or upload a document — Vesper creates interactive flashcards with adaptive review.",
        "study_up_lbl": "Study material (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Or paste study notes",
        "study_run_btn": "🧠 Generate Flashcards",
        "study_spinner": "Generating flashcards...",
        "study_flip_btn": "👁️ Show / Hide Answer",
        "study_know_btn": "✅ Got it",
        "study_again_btn": "🔁 Practice again",
        "study_only_todo": "Only unmastered cards",
        "study_reset_btn": "🔄 Reset progress",
        "study_all_done": "🎉 You mastered every card in this deck!",
        "pl_tab_decision": "⚖️ Decision Lab",
        "dec_desc": "Compare options with a weighted scoring matrix and 3 scenarios (best, base, worst case).",
        "dec_problem_lbl": "What decision are you making?",
        "dec_options_lbl": "Options (comma or newline separated)",
        "dec_criteria_lbl": "Key criteria (e.g. Cost, Quality, Risk)",
        "dec_run_btn": "⚖️ Evaluate Options",
        "dec_spinner": "Scoring options and modeling scenarios...",
        "pl_tab_reply": "✉️ Smart Reply",
        "rep_desc": "Paste an incoming email, message, or screenshot — get 3 ready-to-send replies in distinct tones.",
        "rep_up_lbl": "Message screenshot (optional)",
        "rep_ta_lbl": "Incoming email / message text",
        "rep_goal_lbl": "Desired outcome (optional)",
        "rep_run_btn": "✉️ Draft 3 Replies",
        "rep_spinner": "Drafting 3 tailored replies...",
        "pl_tab_watch": "🌐 Web Watch",
        "watch_desc": "Track changes on watched pages (pricing, competitors, regulations) against the last saved snapshot.",
        "watch_name_lbl": "Watch title",
        "watch_url_lbl": "Public URL (https://...)",
        "watch_add_btn": "Add page",
        "watch_check_btn": "🔍 Check Changes",
        "watch_spinner": "Fetching page and comparing diffs...",
        "watch_empty": "No watched pages yet.",
        "watch_init_snap": "Initial snapshot saved. Next check will highlight exact changes.",
        "watch_no_diff": "No changes since the last check.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Configure brand colors, tone, and style — Vesper applies them to HTML/SVG Studio outputs and slide decks.",
        "brand_enable_lbl": "Apply Brand Kit in replies & Studio",
        "brand_name_lbl": "Brand name",
        "brand_primary_lbl": "Primary color",
        "brand_accent_lbl": "Accent color",
        "brand_tone_lbl": "Brand voice & style",
        "brand_logo_lbl": "Upload logo/sample to auto-extract colors (optional)",
        "brand_extract_btn": "🎨 Extract colors & tone from image",
        "nav_feedback": "💬 Feedback",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Feedback & Bug Report",
        "fb_desc": "Found an issue or have a great idea? Send us a message directly to tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Category",
        "fb_subj_lbl": "Subject",
        "fb_msg_lbl": "Detailed description",
        "fb_email_lbl": "Your reply e-mail (optional)",
        "fb_diag_chk": "Include anonymous technical diagnostics (model, locale — no chat content)",
        "fb_send_btn": "📨 Send Feedback",
        "fb_mailto_btn": "✉️ Open E-mail to tomasgrno1@outlook.com",
        "fb_sent_ok": "Feedback sent to tomasgrno1@outlook.com!",
        "fb_mailto_note": "If auto-mailer is not configured on this server, click below to open a pre-filled e-mail to tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Troubleshooting",
        "help_desc": "Quick fixes for common issues. If it still does not work, write to us via Feedback.",
        "help_go_fb": "💬 Still not working? Send Feedback to tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Search Everywhere",
        "gsearch_ph": "Search chats, bookmarks, memory, todos...",
        "opt_prompt_btn": "✨ Optimize",
        "opt_prompt_ph": "Write a short draft to expand...",
        "opt_apply_btn": "🚀 Send Optimized Prompt",
        "pii_toggle": "🛡️ Privacy Shield",
        "pii_help": "Masks emails, IBANs, phone numbers and API keys before sending and restores them in replies.",
        "ab_persona_b_lbl": "Persona B (duel)",
        "timetravel_btn": "⏪ Here",
        "export_html_snap": "🌐 HTML Snapshot",
        "pl_cat_auto": "⚡ Automation, Training & Sharing",
        "pl_tab_invoice": "🧾 Invoices & Quotes",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 UI Cloner",
        "pl_tab_career": "📄 CV & Career",
        "pl_tab_mindmap": "🎨 Mind-Map & Info",
        "pl_tab_receipts": "🧾 Receipts → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Video Decoder",
        "pl_tab_finlab": "🧮 Financial Lab",
        "pl_tab_travel": "🌍 Travel & Events",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Weekly Digest",
        "pl_tab_roleplay": "🎭 Roleplay Trainer",
        "pl_tab_snapshot": "🌐 HTML Snapshot",
        "inv_run": "🧾 Build PDF Invoice / Quote",
        "inv_dl": "⬇️ Download PDF Document",
        "soc_run": "📱 Generate Social Campaign",
        "uic_run": "📸 Build UI Prototype",
        "car_run": "📄 Analyze CV & Job Offer",
        "mm_run": "🎨 Generate Infographic / Mind-Map",
        "rec_run": "🧾 Extract Receipts to Excel",
        "res_run": "🕵️ Run Deep Research",
        "vid_run": "🎬 Decode Video / Podcast",
        "fin_run": "🧮 Compute Scenario & Strategy",
        "trv_run": "🌍 Plan Itinerary + .ics",
        "pip_run": "🔗 Run Pipeline",
        "cr_run": "💻 Run Code & Security Audit",
        "dig_run": "📊 Generate Weekly Digest",
        "rp_run": "🎭 Send Roleplay Turn",
        "snap_dl": "⬇️ Download Shareable .html Page",
        "pl_tab_podcast": "🎙️ AI Podcast",
        "pod_run": "🎙️ Generate Dual-Voice Podcast",
        "pl_tab_scam": "🔐 Scam Detector",
        "scam_run": "🔐 Analyze Phishing & Risk",
        "pl_tab_shop": "🛍️ Shopping Advisor",
        "shop_run": "🛍️ Compare & Pick Winner",
        "pl_tab_legal": "🧾 Contracts & GDPR",
        "leg_run": "🧾 Generate Legal Document",
        "pl_tab_langsim": "🌍 Language Tutor",
        "ls_run": "🌍 Send Practice Reply",
        "pl_tab_markets": "📈 FX, Crypto & ETF",
        "mkt_run": "📈 Fetch Rates & Analyze",
        "pl_tab_tax2026": "🧮 Tax & Salary 2026",
        "tax_run": "🧮 Compare Net Income & Tips",
        "pl_tab_academic": "🔬 Academic PDF",
        "aca_run": "🔬 Analyze with Page Citations",
        "pl_tab_moodboard": "🖼️ Moodboard Studio",
        "mb_run": "🖼️ Generate Visual Variants",
        "pl_tab_games": "🎮 Games & Quizzes",
        "gam_run": "🎮 Build Playable HTML Game",
        "pl_tab_coldseq": "📧 Cold-Email Sequencer",
        "csq_run": "📧 Generate 4-Step Campaign",
        "studio_zip_dl": "📦 Download Web (.zip)",
        "kg_title": "🗂️ Smart Knowledge Graph",
        "kg_desc": "Interactive visual network connecting threads, memory rules, bookmarks, and tasks.",
        "slash_title": "⚡ Custom Slash Shortcuts (/cmd)",
        "slash_add_btn": "Save Shortcut",
        "pom_toggle": "🍅 Focus",
        "pom_title": "🍅 Focus Timer (Pomodoro)",
        "pl_tab_vidgen": "🎥 AI Video Studio",
        "vidgen_run": "🎥 Generate Video",
        "vidgen_dl": "⬇️ Download Video (.mp4)",
        "tut_open_btn": "🎓 Start Tutorial (20 Cards)",
        "tut_badge": "Vesper Tour",
        "tut_prev": "← Back",
        "tut_next": "Next →",
        "tut_finish": "✅ Finish & Start",
        "tut_skip": "Skip Tour",
        "tut_tip_lbl": "💡 Try it out",
        "bv_title": "💻 Browser Local Storage (Windows Disk)",
        "bv_desc": "Automatically mirrors your threads, memory, and settings to IndexedDB + localStorage inside your browser on disk. Conversations auto-restore even after cloud restarts.",
        "bv_toggle": "Auto-save conversations to browser (IndexedDB)",
        "bv_pull_btn": "🔄 Restore from browser",
        "bv_push_btn": "💾 Sync to browser now",
        "bv_clear_btn": "🧹 Clear browser vault",
        "bv_status_on": "Active · Workspace '{ws}' is continuously synced to your local browser disk storage.",
        "bv_status_off": "Paused · Automatic browser storage sync is turned off.",
        "bv_restored_toast": "💾 Conversations were automatically restored from your local browser storage.",
        "pl_tab_clipsolve": "📸 Clipboard Solver",
        "pl_tab_factcheck": "🔍 Fact-Checker",
        "pl_tab_cvstudio": "📄 CV & Cover Letter",
        "pl_tab_fridge": "🍽️ Fridge & Groceries",
        "pl_tab_autohome": "🚗 Auto & Home Fix",
        "pl_tab_audiolab": "🎵 Audio & Focus Synth",
        "pl_tab_qrstudio": "📱 QR & Cards (SVG)",
        "pl_tab_habits": "📅 Habits & Review",
        "wf_win_title": "📁 Mirror to Windows Folder (Chrome / Edge)",
        "wf_win_desc": "Saves all threads as readable .md files plus a full .json backup directly into a chosen folder on your disk.",
        "diff_dl_html": "⬇️ Download Color Diff (.html)",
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
        "studio_chart_tab": "Graf",
        "studio_run_tab": "Spustit Python",
        "studio_run_btn": "▶ Spustit kód",
        "studio_run_ok": "Výstup spuštění",
        "studio_run_empty": "(Skript doběhl bez výstupu do konzole)",
        "chart_type_lbl": "Typ grafu",
        "chart_x_lbl": "Osa X (kategorie)",
        "chart_y_lbl": "Osa Y (hodnota)",
        "chart_no_num": "CSV tabulka neobsahuje číselný sloupec pro graf.",
        "mermaid_dl_svg": "Stáhnout diagram (.svg)",
        "url_loaded_lbl": "Načtené odkazy",
        "tts_read_btn": "🔊 Přečíst",
        "tts_spinner": "Připravuji hlasovou nahrávku...",
        "tts_err": "Nepodařilo se vytvořit hlasovou nahrávku.",
        "user_edit_btn": "✏️ Upravit",
        "user_resend_btn": "Odeslat znovu",
        "regen_btn": "🔄 Zkusit znovu",
        "branch_btn": "🌿 Větvit",
        "branch_suffix": "Větev",
        "ab_toggle": "⚖️ Porovnat A/B",
        "ab_model_b_lbl": "Druhý model (B)",
        "ab_choose_btn": "✅ Vybrat tuto odpověď",
        "ab_banner": "Vyberte lepší odpověď — vybraná zůstane v historii:",
        "pl_tab_templates": "📚 Šablony",
        "pl_tab_workflows": "⛓️ Mini-Workflow",
        "wf_input_lbl": "Vstupní text / zadání pro workflow",
        "wf_input_ph": "Vložte téma, podklady nebo cíl...",
        "wf_run_btn": "▶ Spustit workflow",
        "wf_running": "Spouštím krok {step}/{total}...",
        "wf_new_title": "Vytvořit vlastní zřetězený workflow",
        "wf_name_lbl": "Název workflow",
        "wf_steps_lbl": "Kroky (jeden krok na řádek)",
        "wf_add_btn": "Uložit workflow",
        "incognito_btn": "🕵️ Inkognito",
        "incognito_banner": "🕵️ Režim inkognito — tato konverzace se neukládá do historie ani nepoužívá projektovou paměť.",
        "incognito_exit": "Ukončit inkognito",
        "pl_tab_diff": "🔍 Porovnávač (Diff)",
        "diff_a_lbl": "Verze A (původní)",
        "diff_b_lbl": "Verze B (nová)",
        "diff_upload_lbl": "Nahrát soubor (volitelné)",
        "diff_stats": "+{added} přidaných · -{removed} smazaných · {unchanged} shodných řádků",
        "diff_empty": "Vložte nebo nahrajte oba texty / kódy pro zobrazení rozdílů.",
        "diff_ai_btn": "🤖 Analyzovat rozdíly a rizika",
        "diff_ai_spinner": "Analyzuji rozdíly mezi verzemi...",
        "pl_tab_briefing": "☀️ Denní briefing",
        "brief_desc": "Uložte si sledovaná témata nebo veřejné odkazy a jedním kliknutím získejte aktuální souhrn.",
        "brief_topic_lbl": "Téma nebo otázka",
        "brief_url_lbl": "URL adresa ke sledování (volitelné)",
        "brief_add_btn": "Přidat do briefingu",
        "brief_run_btn": "☀️ Vygenerovat briefing nyní",
        "brief_empty": "Zatím nemáte žádné položky briefingu.",
        "analytics_title": "Přehled rychlosti a používání modelů",
        "analytics_empty": "Zatím nejsou zaznamenány žádné odpovědi.",
        "analytics_total": "Odpovědi",
        "analytics_avg_lat": "Průměrná odezva",
        "analytics_fast_lat": "Nejrychlejší",
        "analytics_top_model": "Nejpoužívanější",
        "analytics_chart_cnt": "Počet odpovědí podle modelu",
        "analytics_chart_lat": "Průměrná odezva (s) podle modelu",
        "analytics_recent": "Poslední dotazy",
        "zip_summary_lbl": "ZIP archiv ({n} souborů)",
        "pl_tab_translate": "🌐 Překladač",
        "trans_desc": "Nahrajte dokument (.docx, .pdf, .md, .txt) nebo vložte text — Vesper jej přeloží se zachováním nadpisů a tabulek.",
        "trans_upload_lbl": "Dokument k překladu (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Nebo vložte text k překladu",
        "trans_target_lbl": "Cílový jazyk",
        "trans_note_lbl": "Styl / slovník (volitelné)",
        "trans_run_btn": "🌐 Přeložit celý dokument",
        "trans_spinner": "Překládám dokument se zachováním struktury...",
        "trans_dl_md": "Stáhnout (.md)",
        "trans_dl_docx": "Stáhnout (.docx)",
        "custom_personas_title": "Vlastní AI role (Personas)",
        "persona_name_lbl": "Název role (např. Právník, Účetní)",
        "persona_prompt_lbl": "Systémová pravidla a styl odpovědi",
        "persona_add_btn": "Uložit roli",
        "bm_btn": "★ Uložit",
        "bm_saved_btn": "★ Uloženo",
        "bookmarks_title": "Oblíbené odpovědi (Záložky)",
        "bookmarks_empty": "Zatím nemáte uložené žádné oblíbené odpovědi.",
        "todo_btn": "✅ Úkoly",
        "todo_title": "Akční kroky (Checklist)",
        "todo_add_ph": "Přidat vlastní úkol...",
        "todo_clear_done": "Smazat hotové",
        "pl_tab_audit": "📑 Audit smluv",
        "audit_doc_desc": "Nahrajte smlouvu, fakturu nebo podmínky — Vesper vytáhne částky, termíny a rizika do tabulky s exportem do Excelu.",
        "audit_doc_up_lbl": "Smlouva nebo faktura (.pdf, .docx, .txt, obrázek)",
        "audit_doc_ta_lbl": "Nebo vložte text dokumentu",
        "audit_doc_run_btn": "📑 Spustit audit rizik a termínů",
        "audit_doc_spinner": "Kontroluji riziková ustanovení, částky a termíny...",
        "audit_doc_dl_xlsx": "Stáhnout tabulku (.xlsx)",
        "hero_sugg_1": "💻 Navrhnout UI",
        "hero_sugg_1_prompt": "/ui Navrhni moderní responzivní finanční KPI dashboard v čistém HTML/CSS s přehlednými kartami.",
        "hero_sugg_2": "📊 Analyzovat trendy",
        "hero_sugg_2_prompt": "Připrav přehled 5 klíčových technologických trendů pro rok 2026 včetně srovnávací tabulky.",
        "hero_sugg_3": "🐍 Python skript",
        "hero_sugg_3_prompt": "/kod Napiš čistý Python skript pro automatické zpracování a sumarizaci CSV reportů.",
        "hero_sugg_4": "☀️ Zprávy (Web)",
        "hero_sugg_4_prompt": "Vyhledej a shrň nejdůležitější zprávy za posledných 24 hodin v oblasti AI a ekonomiky s ověřenými odkazy.",
        "pl_cat_create": "✨ Prompty & Tvorba",
        "pl_cat_docs": "📊 Dokumenty, Data & Web",
        "pl_cat_strategy": "🧠 Strategie, Plány & Studium",
        "pl_tab_slides": "🎞️ Prezentace",
        "slides_desc": "Zadejte téma nebo text — Vesper vytvoří prezentaci s náhledem, poznámkami řečníka a exportem do PowerPointu (.pptx).",
        "slides_topic_lbl": "Téma, cíl nebo text podkladu",
        "slides_count_lbl": "Počet slidů",
        "slides_run_btn": "🎞️ Vytvořit prezentaci",
        "slides_spinner": "Připravuji strukturu slidů a poznámky řečníka...",
        "slides_dl_pptx": "Stáhnout (.pptx)",
        "slides_notes_lbl": "Poznámky řečníka",
        "pl_tab_meeting": "🎙️ Schůzky",
        "meet_desc": "Nahrajte audio (.mp3, .wav, .m4a) nebo mikrofonem — Vesper vytvoří zápis, rozhodnutí, úkoly a follow-up e-mail.",
        "meet_up_lbl": "Audio záznam schůzky / přednášky",
        "meet_mic_lbl": "Nebo nahrajte přímo přes mikrofon",
        "meet_run_btn": "🎙️ Analyzovat schůzku",
        "meet_spinner": "Přepisuji nahrávku a extrahuji rozhodnutí a úkoly...",
        "meet_push_todo_btn": "✅ Přidat úkoly do aktivního chatu",
        "meet_pushed_ok": "Úkoly byly přidány do checklistu aktivního chatu.",
        "pl_tab_bi": "📊 Excel/CSV Analýza",
        "bi_desc": "Nahrajte .csv nebo .xlsx tabulku — ihned uvidíte statistiky, grafy a můžete se ptát lidskou řečí.",
        "bi_up_lbl": "Datová tabulka (.csv, .xlsx)",
        "bi_q_lbl": "Otázka k datům (trendy, anomálie, TOP položky)",
        "bi_run_btn": "📊 Analyzovat data",
        "bi_spinner": "Analyzuji sloupce, korelace a anomálie...",
        "bi_rows_lbl": "Řádky",
        "bi_cols_lbl": "Sloupce",
        "bi_miss_lbl": "Chybějící",
        "pl_tab_roundtable": "🗣️ Porada AI",
        "rt_desc": "Vyberte 2 až 4 experty — rozeberou váš nápad z více pohledů a vytvoří vítězný plán.",
        "rt_personas_lbl": "Účastníci porady (2–4 role)",
        "rt_topic_lbl": "Téma nebo problém k poradě",
        "rt_run_btn": "🗣️ Spustit poradu expertů",
        "rt_spinner": "Experti diskutují a hledají řešení...",
        "rt_send_chat_btn": "💬 Přenést závěry do nového chatu",
        "pl_tab_planner": "📅 Plánovač (.ics)",
        "plan_desc": "Zadejte cíl a datum startu — Vesper sestaví harmonogram s milníky, Gantt diagramem a souborem .ics do kalendáře.",
        "plan_goal_lbl": "Cíl projektu a omezení",
        "plan_start_lbl": "Datum startu",
        "plan_weeks_lbl": "Trvání (týdny)",
        "plan_run_btn": "📅 Vytvořit harmonogram",
        "plan_spinner": "Plánuji fáze, milníky a termíny...",
        "plan_dl_ics": "Stáhnout do kalendáře (.ics)",
        "pl_tab_study": "🧠 Studium",
        "study_desc": "Vložte poznámky nebo nahrajte dokument — Vesper vytvoří interaktivní kartičky s adaptivním procvičováním.",
        "study_up_lbl": "Studijní materiál (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Nebo vložte poznámky / učivo",
        "study_run_btn": "🧠 Vygenerovat kartičky",
        "study_spinner": "Vytvářím paměťové kartičky...",
        "study_flip_btn": "👁️ Ukázat / Skrýt odpověď",
        "study_know_btn": "✅ Umím",
        "study_again_btn": "🔁 Ještě procvičit",
        "study_only_todo": "Zkoušet jen neovládané",
        "study_reset_btn": "🔄 Resetovat pokrok",
        "study_all_done": "🎉 Všechny kartičky v tomto balíku už umíš!",
        "pl_tab_decision": "⚖️ Rozhodování",
        "dec_desc": "Porovnejte možnosti pomocí vážené bodovací matice a 3 scénářů (optimistický, reálný, krizový).",
        "dec_problem_lbl": "Co se rozhodujete vybrat?",
        "dec_options_lbl": "Možnosti (oddělené čárkou nebo po řádcích)",
        "dec_criteria_lbl": "Důležitá kritéria (např. Cena, Kvalita, Riziko)",
        "dec_run_btn": "⚖️ Vyhodnotit možnosti",
        "dec_spinner": "Počítám bodování a modeluji scénáře...",
        "pl_tab_reply": "✉️ Odpovědi",
        "rep_desc": "Vložte přijatý e-mail, zprávu nebo screenshot — jedním kliknutím získáte 3 hotové odpovědi v různých tónech.",
        "rep_up_lbl": "Screenshot zprávy (volitelné)",
        "rep_ta_lbl": "Text přijatého e-mailu / zprávy",
        "rep_goal_lbl": "Čeho chcete dosáhnout (volitelné)",
        "rep_run_btn": "✉️ Připravit 3 odpovědi",
        "rep_spinner": "Připravuji 3 varianty odpovědi...",
        "pl_tab_watch": "🌐 Sledovač webů",
        "watch_desc": "Sledujte změny na vybraných stránkách (ceníky, konkurence, zákony) oproti poslední uložené verzi.",
        "watch_name_lbl": "Název sledování",
        "watch_url_lbl": "Veřejná URL adresa (https://...)",
        "watch_add_btn": "Přidat stránku",
        "watch_check_btn": "🔍 Zkontrolovat změny",
        "watch_spinner": "Stahuji stránku a porovnávám rozdíly...",
        "watch_empty": "Zatím nesledujete žádnou stránku.",
        "watch_init_snap": "První snímek uložen. Při příští kontrole uvidíte přesné rozdíly.",
        "watch_no_diff": "Žádná změna od poslední kontroly.",
        "brand_title": "🎨 Firemní Brand Kit",
        "brand_desc": "Nastavte barvy, tón a styl značky — Vesper je použije při tvorbě webů, SVG a prezentací.",
        "brand_enable_lbl": "Používat Brand Kit v odpovědích a Studiu",
        "brand_name_lbl": "Název značky",
        "brand_primary_lbl": "Primární barva",
        "brand_accent_lbl": "Akcentová barva",
        "brand_tone_lbl": "Tón a styl značky",
        "brand_logo_lbl": "Logo/ukázka pro vytažení barev (volitelné)",
        "brand_extract_btn": "🎨 Vytáhnout barvy a tón z obrázku",
        "nav_feedback": "💬 Zpětná vazba",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Zpětná vazba a hlášení chyb",
        "fb_desc": "Narazili jste na problém nebo máte nápad? Napište nám přímo na tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Typ zprávy",
        "fb_subj_lbl": "Předmět",
        "fb_msg_lbl": "Podrobný popis",
        "fb_email_lbl": "Váš e-mail (nepovinné)",
        "fb_diag_chk": "Přiložit anonymní diagnostiku (model, jazyk — bez obsahu chatů)",
        "fb_send_btn": "📨 Odeslat zpětnou vazbu",
        "fb_mailto_btn": "✉️ Otevřít e-mail pro tomasgrno1@outlook.com",
        "fb_sent_ok": "Zpětná vazba byla odeslána na tomasgrno1@outlook.com!",
        "fb_mailto_note": "Pokud není SMTP nakonfigurováno, klikněte níže pro otevření předvyplněného e-mailu pro tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Řešení potíží",
        "help_desc": "Rychlá řešení častých problémů. Pokud potíže trvají, napište na Zpětnou vazbu.",
        "help_go_fb": "💬 Nefunguje to? Napsat na tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Hledat všude",
        "gsearch_ph": "Hledat v chatech, záložkách, paměti, úkolech...",
        "opt_prompt_btn": "✨ Vylepšit",
        "opt_prompt_ph": "Krátký nápad k rozvinutí...",
        "opt_apply_btn": "🚀 Odeslat vylepšený prompt",
        "pii_toggle": "🛡️ Anonymizér",
        "pii_help": "Skryje e-maily, IBAN, telefony a klíče před odesláním.",
        "ab_persona_b_lbl": "Persona B (souboj)",
        "timetravel_btn": "⏪ Sem",
        "export_html_snap": "🌐 HTML Snapshot",
        "pl_cat_auto": "⚡ Automatizace, Trénink & Sdílení",
        "pl_tab_invoice": "🧾 Faktury & Nabídky",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 UI Klonovač",
        "pl_tab_career": "📄 CV & Kariéra",
        "pl_tab_mindmap": "🎨 Mind-Map & Info",
        "pl_tab_receipts": "🧾 Účtenky → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Video Dekodér",
        "pl_tab_finlab": "🧮 Finanční Lab.",
        "pl_tab_travel": "🌍 Cesty & Eventy",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Týdenní Digest",
        "pl_tab_roleplay": "🎭 Roleplay Trenér",
        "pl_tab_snapshot": "🌐 HTML Snapshot",
        "inv_run": "🧾 Vytvořit PDF fakturu / nabídku",
        "inv_dl": "⬇️ Stáhnout PDF dokument",
        "soc_run": "📱 Vygenerovat kampaň",
        "uic_run": "📸 Nakódovat UI prototyp",
        "car_run": "📄 Analyzovat CV a nabídku",
        "mm_run": "🎨 Vytvořit infografiku / mind-mapu",
        "rec_run": "🧾 Vytěžit doklady do Excelu",
        "res_run": "🕵️ Spustit Deep Research",
        "vid_run": "🎬 Dekódovat video / podcast",
        "fin_run": "🧮 Spočítat scénář & strategii",
        "trv_run": "🌍 Naplánovat itinerář + .ics",
        "pip_run": "🔗 Spustit pipeline",
        "cr_run": "💻 Spustit Code & Security Audit",
        "dig_run": "📊 Vyhodnotit týdenní digest",
        "rp_run": "🎭 Odeslat tah v simulaci",
        "snap_dl": "⬇️ Stáhnout sdílenou .html stránku",
        "pl_tab_podcast": "🎙️ AI Podcast",
        "pod_run": "🎙️ Vytvořit 2-hlasý Podcast",
        "pl_tab_scam": "🔐 Detektor podvodů",
        "scam_run": "🔐 Vyhodnotit riziko podvodu",
        "pl_tab_shop": "🛍️ Rádce nákupů",
        "shop_run": "🛍️ Porovnat a vybrat vítěze",
        "pl_tab_legal": "🧾 Smlouvy & GDPR",
        "leg_run": "🧾 Vygenerovat dokument",
        "pl_tab_langsim": "🌍 Jazykový trenér",
        "ls_run": "🌍 Odeslat odpověď",
        "pl_tab_markets": "📈 Kurzy & Portfolio",
        "mkt_run": "📈 Načíst kurzy a vyhodnotit",
        "pl_tab_tax2026": "🧮 HPP vs OSVČ vs s.r.o.",
        "tax_run": "🧮 Spočítat odvody a AI tipy",
        "pl_tab_academic": "🔬 Akademické PDF",
        "aca_run": "🔬 Analyzovat s citací stran",
        "pl_tab_moodboard": "🖼️ Moodboard & Logo",
        "mb_run": "🖼️ Vygenerovat varianty",
        "pl_tab_games": "🎮 Hry & Kvízy",
        "gam_run": "🎮 Vytvořit hratelnou hru",
        "pl_tab_coldseq": "📧 Cold-Email Sekvence",
        "csq_run": "📧 Připravit 4-krokovou kampaň",
        "studio_zip_dl": "📦 Stáhnout web (.zip)",
        "kg_title": "🗂️ Smart Knowledge Graph",
        "kg_desc": "Vizuální síť propojených vláken, paměti, záložek a úkolů podle témat.",
        "slash_title": "⚡ Vlastní Slash zkratky (/prikaz)",
        "slash_add_btn": "Uložit zkratku",
        "pom_toggle": "🍅 Fokus",
        "pom_title": "🍅 Fokus Timer (Pomodoro)",
        "pl_tab_vidgen": "🎥 AI Video Studio",
        "vidgen_run": "🎥 Vygenerovat video",
        "vidgen_dl": "⬇️ Stáhnout video (.mp4)",
        "tut_open_btn": "🎓 Spustit tutoriál (20 karet)",
        "tut_badge": "Průvodce Vesperem",
        "tut_prev": "← Zpět",
        "tut_next": "Další →",
        "tut_finish": "✅ Dokončit a začít",
        "tut_skip": "Přeskočit",
        "tut_tip_lbl": "💡 Tip na vyzkoušení",
        "bv_title": "💻 Lokální ukládání v prohlížeči (Windows disk)",
        "bv_desc": "Automaticky ukládá konverzace, paměť a nastavení přímo do IndexedDB + localStorage ve vašem prohlížeči na disku. Po restartu cloudu se historie sama obnoví.",
        "bv_toggle": "Automaticky ukládat do prohlížeče (IndexedDB)",
        "bv_pull_btn": "🔄 Obnovit z prohlížeče",
        "bv_push_btn": "💾 Zálohovat do prohlížeče teď",
        "bv_clear_btn": "🧹 Vymazat data v prohlížeči",
        "bv_status_on": "Aktivní · Prostor '{ws}' se průběžně ukládá do úložiště prohlížeče na disku.",
        "bv_status_off": "Pozastaveno · Automatické ukládání do prohlížeče je vypnuté.",
        "bv_restored_toast": "💾 Konverzace byly automaticky obnoveny z lokálního úložiště prohlížeče.",
        "pl_tab_clipsolve": "📸 Řešič (Ctrl+V)",
        "pl_tab_factcheck": "🔍 Ověřovač faktů",
        "pl_tab_cvstudio": "📄 CV & Motivační dopis",
        "pl_tab_fridge": "🍽️ Lednice & Nákup",
        "pl_tab_autohome": "🚗 Auto & Domácnost",
        "pl_tab_audiolab": "🎵 Zvuk & Focus Studio",
        "pl_tab_qrstudio": "📱 QR & Vizitky",
        "pl_tab_habits": "📅 Návyky & Bilance",
        "wf_win_title": "📁 Zrcadlení do složky Windows (Chrome / Edge)",
        "wf_win_desc": "Uloží všechna vlákna jako čitelné .md soubory + .json zálohu přímo do vybrané složky na vašem disku.",
        "diff_dl_html": "⬇️ Stáhnout barevný Diff (.html)",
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
        "studio_chart_tab": "Diagramm",
        "studio_run_tab": "Python ausführen",
        "studio_run_btn": "▶ Code ausführen",
        "studio_run_ok": "Ausgabe",
        "studio_run_empty": "(Skript ohne Konsolenausgabe beendet)",
        "chart_type_lbl": "Diagrammtyp",
        "chart_x_lbl": "X-Achse",
        "chart_y_lbl": "Y-Achse",
        "chart_no_num": "CSV enthält keine numerische Spalte.",
        "mermaid_dl_svg": "Diagramm laden (.svg)",
        "url_loaded_lbl": "Geladene Links",
        "tts_read_btn": "🔊 Vorlesen",
        "tts_spinner": "Erstelle Sprachausgabe...",
        "tts_err": "Sprachausgabe konnte nicht erstellt werden.",
        "user_edit_btn": "✏️ Bearbeiten",
        "user_resend_btn": "Erneut senden",
        "regen_btn": "🔄 Neu generieren",
        "branch_btn": "🌿 Abzweigen",
        "branch_suffix": "Zweig",
        "ab_toggle": "⚖️ A/B-Vergleich",
        "ab_model_b_lbl": "Modell B",
        "ab_choose_btn": "✅ Diese Antwort wählen",
        "ab_banner": "Wähle die bessere Antwort für den Verlauf:",
        "pl_tab_templates": "📚 Vorlagen",
        "pl_tab_workflows": "⛓️ Mini-Workflows",
        "wf_input_lbl": "Eingabetext / Aufgabe",
        "wf_input_ph": "Thema, Notizen oder Ziel eingeben...",
        "wf_run_btn": "▶ Workflow starten",
        "wf_running": "Schritt {step}/{total} läuft...",
        "wf_new_title": "Eigenen Workflow erstellen",
        "wf_name_lbl": "Workflow-Name",
        "wf_steps_lbl": "Schritte (ein Schritt pro Zeile)",
        "wf_add_btn": "Workflow speichern",
        "incognito_btn": "🕵️ Inkognito",
        "incognito_banner": "🕵️ Inkognito-Modus — dieser Chat wird nicht im Verlauf gespeichert und nutzt keinen Projektspeicher.",
        "incognito_exit": "Inkognito beenden",
        "pl_tab_diff": "🔍 Diff-Vergleich",
        "diff_a_lbl": "Version A (Original)",
        "diff_b_lbl": "Version B (Neu)",
        "diff_upload_lbl": "Datei hochladen (optional)",
        "diff_stats": "+{added} hinzugefügt · -{removed} entfernt · {unchanged} unverändert",
        "diff_empty": "Beide Versionen einfügen oder hochladen, um Unterschiede zu prüfen.",
        "diff_ai_btn": "🤖 Änderungen & Risiken analysieren",
        "diff_ai_spinner": "Analysiere Unterschiede...",
        "pl_tab_briefing": "☀️ Tages-Briefing",
        "brief_desc": "Themen oder öffentliche URLs speichern und per Klick ein aktuelles Briefing erstellen.",
        "brief_topic_lbl": "Thema oder Frage",
        "brief_url_lbl": "URL beobachten (optional)",
        "brief_add_btn": "Zum Briefing hinzufügen",
        "brief_run_btn": "☀️ Briefing jetzt erstellen",
        "brief_empty": "Noch keine Briefing-Einträge vorhanden.",
        "analytics_title": "Modell-Geschwindigkeit & Nutzung",
        "analytics_empty": "Noch keine Antworten aufgezeichnet.",
        "analytics_total": "Antworten",
        "analytics_avg_lat": "Ø Latenz",
        "analytics_fast_lat": "Schnellste",
        "analytics_top_model": "Top-Modell",
        "analytics_chart_cnt": "Antworten pro Modell",
        "analytics_chart_lat": "Ø Latenz (s) pro Modell",
        "analytics_recent": "Letzte Anfragen",
        "zip_summary_lbl": "ZIP-Archiv ({n} Dateien)",
        "pl_tab_translate": "🌐 Übersetzer",
        "trans_desc": "Dokument (.docx, .pdf, .md, .txt) hochladen oder Text einfügen — Vesper übersetzt unter Beibehaltung der Struktur.",
        "trans_upload_lbl": "Dokument übersetzen (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Oder Text einfügen",
        "trans_target_lbl": "Zielsprache",
        "trans_note_lbl": "Stil / Glossar (optional)",
        "trans_run_btn": "🌐 Gesamtes Dokument übersetzen",
        "trans_spinner": "Dokument wird strukturiert übersetzt...",
        "trans_dl_md": "Herunterladen (.md)",
        "trans_dl_docx": "Herunterladen (.docx)",
        "custom_personas_title": "Eigene KI-Rollen (Personas)",
        "persona_name_lbl": "Rollenname (z. B. Rechtsberater, CFO)",
        "persona_prompt_lbl": "Systemregeln und Antwortstil",
        "persona_add_btn": "Rolle speichern",
        "bm_btn": "★ Merken",
        "bm_saved_btn": "★ Gemerkt",
        "bookmarks_title": "Gespeicherte Antworten (Lesezeichen)",
        "bookmarks_empty": "Noch keine Lesezeichen gespeichert.",
        "todo_btn": "✅ Aufgaben",
        "todo_title": "Aktions-Checkliste",
        "todo_add_ph": "Eigene Aufgabe hinzufügen...",
        "todo_clear_done": "Erledigte löschen",
        "pl_tab_audit": "📑 Vertragsprüfung",
        "audit_doc_desc": "Vertrag oder Rechnung hochladen — Vesper extrahiert Beträge, Fristen und Risiken als Tabelle mit Excel-Export.",
        "audit_doc_up_lbl": "Vertrag oder Rechnung (.pdf, .docx, .txt, Bild)",
        "audit_doc_ta_lbl": "Oder Dokumenttext einfügen",
        "audit_doc_run_btn": "📑 Risiko- & Fristenprüfung starten",
        "audit_doc_spinner": "Prüfe Klauseln, Beträge und Fristen...",
        "audit_doc_dl_xlsx": "Tabelle (.xlsx) laden",
        "hero_sugg_1": "💻 UI entwerfen",
        "hero_sugg_1_prompt": "/ui Entwirf ein modernes responsives Finanz-KPI-Dashboard in sauberem HTML/CSS.",
        "hero_sugg_2": "📊 Trends analysieren",
        "hero_sugg_2_prompt": "Erstelle eine Übersicht über 5 wichtige Technologietrends 2026 mit Vergleichstabelle.",
        "hero_sugg_3": "🐍 Python-Skript",
        "hero_sugg_3_prompt": "/kod Schreibe ein sauberes Python-Skript zur automatischen Zusammenfassung von CSV-Berichten.",
        "hero_sugg_4": "☀️ Web-News",
        "hero_sugg_4_prompt": "Suche und fasse die wichtigsten KI- und Wirtschaftsnachrichten der letzten 24 Stunden mit Quellen zusammen.",
        "pl_cat_create": "✨ Prompts & Erstellung",
        "pl_cat_docs": "📊 Doku, Daten & Web",
        "pl_cat_strategy": "🧠 Strategie, Pläne & Lernen",
        "pl_tab_slides": "🎞️ Präsentationen",
        "slides_desc": "Thema oder Notizen eingeben — Vesper erstellt eine Präsentation mit Sprechernotizen und PowerPoint-Export (.pptx).",
        "slides_topic_lbl": "Thema, Ziel oder Quelltext",
        "slides_count_lbl": "Folienanzahl",
        "slides_run_btn": "🎞️ Präsentation erstellen",
        "slides_spinner": "Erstelle Folienstruktur und Sprechernotizen...",
        "slides_dl_pptx": "Herunterladen (.pptx)",
        "slides_notes_lbl": "Sprechernotizen",
        "pl_tab_meeting": "🎙️ Meetings",
        "meet_desc": "Audio (.mp3, .wav, .m4a) hochladen oder aufnehmen — Vesper erstellt Transkript, Beschlüsse, Aufgaben & Follow-up-Mail.",
        "meet_up_lbl": "Meeting- / Vorlesungs-Audio",
        "meet_mic_lbl": "Oder direkt über Mikrofon aufnehmen",
        "meet_run_btn": "🎙️ Meeting analysieren",
        "meet_spinner": "Transkribiere Audio und extrahiere Aufgaben...",
        "meet_push_todo_btn": "✅ Aufgaben in aktiven Chat übernehmen",
        "meet_pushed_ok": "Aufgaben zur Checkliste des aktiven Chats hinzugefügt.",
        "pl_tab_bi": "📊 Excel/CSV BI",
        "bi_desc": "CSV- oder XLSX-Tabelle hochladen — sofort Statistiken, Diagramme sehen und Fragen stellen.",
        "bi_up_lbl": "Datentabelle (.csv, .xlsx)",
        "bi_q_lbl": "Frage zu den Daten (Trends, Anomalien...)",
        "bi_run_btn": "📊 Daten analysieren",
        "bi_spinner": "Analysiere Spalten, Korrelationen und Anomalien...",
        "bi_rows_lbl": "Zeilen",
        "bi_cols_lbl": "Spalten",
        "bi_miss_lbl": "Fehlend",
        "pl_tab_roundtable": "🗣️ KI-Expertenrunde",
        "rt_desc": "Wähle 2 bis 4 Rollen — sie debattieren deine Idee aus verschiedenen Blickwinkeln und erstellen einen Plan.",
        "rt_personas_lbl": "Teilnehmer (2–4 Rollen)",
        "rt_topic_lbl": "Thema oder Herausforderung",
        "rt_run_btn": "🗣️ Expertenrunde starten",
        "rt_spinner": "Experten diskutieren und erstellen einen Aktionsplan...",
        "rt_send_chat_btn": "💬 Fazit in neuen Chat übernehmen",
        "pl_tab_planner": "📅 Planer (.ics)",
        "plan_desc": "Ziel und Startdatum eingeben — Vesper erstellt Meilensteine, Gantt-Diagramm und .ics-Kalenderdatei.",
        "plan_goal_lbl": "Projektziel und Rahmenbedingungen",
        "plan_start_lbl": "Startdatum",
        "plan_weeks_lbl": "Dauer (Wochen)",
        "plan_run_btn": "📅 Zeitplan erstellen",
        "plan_spinner": "Plane Phasen, Meilensteine und Termine...",
        "plan_dl_ics": "Kalender herunterladen (.ics)",
        "pl_tab_study": "🧠 Lernarena",
        "study_desc": "Notizen einfügen oder Dokument hochladen — Vesper erstellt interaktive Lernkarten.",
        "study_up_lbl": "Lernmaterial (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Oder Lernnotizen einfügen",
        "study_run_btn": "🧠 Lernkarten generieren",
        "study_spinner": "Erstelle Lernkarten...",
        "study_flip_btn": "👁️ Antwort zeigen / verbergen",
        "study_know_btn": "✅ Gewusst",
        "study_again_btn": "🔁 Noch üben",
        "study_only_todo": "Nur ungelöste Karten",
        "study_reset_btn": "🔄 Fortschritt zurücksetzen",
        "study_all_done": "🎉 Alle Karten in diesem Stapel gemeistert!",
        "pl_tab_decision": "⚖️ Entscheidungslabor",
        "dec_desc": "Vergleiche Optionen mit gewichteter Bewertungsmatrix und 3 Szenarien.",
        "dec_problem_lbl": "Welche Entscheidung triffst du?",
        "dec_options_lbl": "Optionen (Komma oder Zeilenumbruch)",
        "dec_criteria_lbl": "Wichtige Kriterien (z.B. Preis, Qualität, Risiko)",
        "dec_run_btn": "⚖️ Optionen bewerten",
        "dec_spinner": "Berechne Punktzahl und Szenarien...",
        "pl_tab_reply": "✉️ Smart-Antwort",
        "rep_desc": "E-Mail, Nachricht oder Screenshot einfügen — 3 fertige Antworten in verschiedenen Tönen erhalten.",
        "rep_up_lbl": "Nachrichten-Screenshot (optional)",
        "rep_ta_lbl": "Empfangener E-Mail- / Nachrichtentext",
        "rep_goal_lbl": "Gewünschtes Ziel (optional)",
        "rep_run_btn": "✉️ 3 Antworten erstellen",
        "rep_spinner": "Erstelle 3 Antwortvarianten...",
        "pl_tab_watch": "🌐 Web-Wächter",
        "watch_desc": "Überwache Änderungen auf gewählten Webseiten im Vergleich zum letzten Snapshot.",
        "watch_name_lbl": "Name der Überwachung",
        "watch_url_lbl": "Öffentliche URL (https://...)",
        "watch_add_btn": "Seite hinzufügen",
        "watch_check_btn": "🔍 Änderungen prüfen",
        "watch_spinner": "Lade Seite und vergleiche Unterschiede...",
        "watch_empty": "Noch keine überwachten Seiten.",
        "watch_init_snap": "Erster Snapshot gespeichert. Beim nächsten Check siehst du genaue Änderungen.",
        "watch_no_diff": "Keine Änderungen seit der letzten Prüfung.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Markenfarben, Tonfall und Stil festlegen — Vesper nutzt sie im Studio und bei Präsentationen.",
        "brand_enable_lbl": "Brand Kit in Antworten & Studio verwenden",
        "brand_name_lbl": "Markenname",
        "brand_primary_lbl": "Primärfarbe",
        "brand_accent_lbl": "Akzentfarbe",
        "brand_tone_lbl": "Markenton & Stil",
        "brand_logo_lbl": "Logo/Beispiel für Farbextraktion hochladen (optional)",
        "brand_extract_btn": "🎨 Farben & Ton aus Bild extrahieren",
        "nav_feedback": "💬 Feedback",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Feedback & Problem melden",
        "fb_desc": "Fehler gefunden oder Idee? Senden Sie uns eine Nachricht direkt an tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Kategorie",
        "fb_subj_lbl": "Betreff",
        "fb_msg_lbl": "Beschreibung",
        "fb_email_lbl": "Ihre E-Mail (optional)",
        "fb_diag_chk": "Anonyme Diagnose anhängen (Modell, Sprache — ohne Chat-Inhalte)",
        "fb_send_btn": "📨 Feedback senden",
        "fb_mailto_btn": "✉️ E-Mail an tomasgrno1@outlook.com öffnen",
        "fb_sent_ok": "Feedback an tomasgrno1@outlook.com gesendet!",
        "fb_mailto_note": "Falls kein Auto-Mailer konfiguriert ist, klicken Sie unten für eine vorausgefüllte E-Mail an tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Fehlerbehebung",
        "help_desc": "Schnelle Lösungen für häufige Probleme. Falls es weiter nicht klappt, schreiben Sie uns im Feedback.",
        "help_go_fb": "💬 Funktioniert nicht? Feedback an tomasgrno1@outlook.com senden",
        "gsearch_lbl": "🔍 Überall suchen",
        "gsearch_ph": "Chats, Lesezeichen, Wissen, Aufgaben durchsuchen...",
        "opt_prompt_btn": "✨ Optimieren",
        "opt_prompt_ph": "Kurzen Entwurf eingeben...",
        "opt_apply_btn": "🚀 Optimierten Prompt senden",
        "pii_toggle": "🛡️ Privacy Shield",
        "pii_help": "Maskiert E-Mails, IBANs, Telefonnummern und API-Keys automatisch.",
        "ab_persona_b_lbl": "Persona B (Duell)",
        "timetravel_btn": "⏪ Hier",
        "export_html_snap": "🌐 HTML Snapshot",
        "pl_cat_auto": "⚡ Automation, Training & Teilen",
        "pl_tab_invoice": "🧾 Rechnungen & Angebote",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 UI Cloner",
        "pl_tab_career": "📄 CV & Karriere",
        "pl_tab_mindmap": "🎨 Mind-Map & Info",
        "pl_tab_receipts": "🧾 Belege → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Video Decoder",
        "pl_tab_finlab": "🧮 Finanz-Labor",
        "pl_tab_travel": "🌍 Reisen & Events",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Wochen-Digest",
        "pl_tab_roleplay": "🎭 Roleplay Trainer",
        "pl_tab_snapshot": "🌐 HTML Snapshot",
        "inv_run": "🧾 PDF-Rechnung erstellen",
        "inv_dl": "⬇️ PDF herunterladen",
        "soc_run": "📱 Social-Kampagne erstellen",
        "uic_run": "📸 UI-Prototyp generieren",
        "car_run": "📄 CV & Stelle analysieren",
        "mm_run": "🎨 Infografik / Mind-Map erstellen",
        "rec_run": "🧾 Belege nach Excel extrahieren",
        "res_run": "🕵️ Deep Research starten",
        "vid_run": "🎬 Video / Podcast dekodieren",
        "fin_run": "🧮 Szenario & Strategie berechnen",
        "trv_run": "🌍 Reiseplan + .ics erstellen",
        "pip_run": "🔗 Pipeline ausführen",
        "cr_run": "💻 Code & Security Audit starten",
        "dig_run": "📊 Wochen-Digest erstellen",
        "rp_run": "🎭 Antwort im Rollenspiel senden",
        "snap_dl": "⬇️ Teilbare .html-Seite laden",
        "pl_tab_podcast": "🎙️ KI-Podcast",
        "pod_run": "🎙️ Podcast erzeugen",
        "pl_tab_scam": "🔐 Betrugs-Detektor",
        "scam_run": "🔐 Risiko prüfen",
        "pl_tab_shop": "🛍️ Kaufberater",
        "shop_run": "🛍️ Vergleichen & Sieger wählen",
        "pl_tab_legal": "🧾 Verträge & DSGVO",
        "leg_run": "🧾 Dokument erstellen",
        "pl_tab_langsim": "🌍 Sprachtrainer",
        "ls_run": "🌍 Antwort senden",
        "pl_tab_markets": "📈 Kurse & Portfolio",
        "mkt_run": "📈 Kurse laden & analysieren",
        "pl_tab_tax2026": "🧮 Steuer-Vergleich 2026",
        "tax_run": "🧮 Netto & KI-Tipps berechnen",
        "pl_tab_academic": "🔬 Akademisches PDF",
        "aca_run": "🔬 Mit Seitenzahlen prüfen",
        "pl_tab_moodboard": "🖼️ Moodboard Studio",
        "mb_run": "🖼️ Konzepte generieren",
        "pl_tab_games": "🎮 Spiele & Quiz",
        "gam_run": "🎮 Spielbares HTML erstellen",
        "pl_tab_coldseq": "📧 Cold-Email Sequenz",
        "csq_run": "📧 4-Schritt-Kampagne bauen",
        "studio_zip_dl": "📦 Web laden (.zip)",
        "kg_title": "🗂️ Smart Knowledge Graph",
        "kg_desc": "Interaktives Netzwerk deiner Threads, Regeln, Lesezeichen und Aufgaben.",
        "slash_title": "⚡ Eigene Slash-Kürzel (/cmd)",
        "slash_add_btn": "Kürzel speichern",
        "pom_toggle": "🍅 Fokus",
        "pom_title": "🍅 Fokus-Timer (Pomodoro)",
        "pl_tab_vidgen": "🎥 KI-Video-Studio",
        "vidgen_run": "🎥 Video generieren",
        "vidgen_dl": "⬇️ Video herunterladen (.mp4)",
        "tut_open_btn": "🎓 Tutorial starten (20 Karten)",
        "tut_badge": "Vesper-Einführung",
        "tut_prev": "← Zurück",
        "tut_next": "Weiter →",
        "tut_finish": "✅ Fertig & Starten",
        "tut_skip": "Überspringen",
        "tut_tip_lbl": "💡 Tipp zum Ausprobieren",
        "bv_title": "💻 Lokaler Browser-Speicher (Windows-Festplatte)",
        "bv_desc": "Spiegelt Chats, Speicher und Einstellungen automatisch in IndexedDB + localStorage auf Ihrer Festplatte. Nach einem Server-Neustart werden Verläufe automatisch wiederhergestellt.",
        "bv_toggle": "Chats automatisch im Browser speichern (IndexedDB)",
        "bv_pull_btn": "🔄 Aus Browser wiederherstellen",
        "bv_push_btn": "💾 Jetzt im Browser sichern",
        "bv_clear_btn": "🧹 Browser-Speicher leeren",
        "bv_status_on": "Aktiv · Bereich '{ws}' wird laufend lokal im Browser gespeichert.",
        "bv_status_off": "Pausiert · Automatische Browser-Speicherung ist deaktiviert.",
        "bv_restored_toast": "💾 Unterhaltungen wurden automatisch aus Ihrem Browser-Speicher wiederhergestellt.",
        "pl_tab_clipsolve": "📸 Zwischenablage-Löser",
        "pl_tab_factcheck": "🔍 Faktencheck",
        "pl_tab_cvstudio": "📄 Lebenslauf-Studio",
        "pl_tab_fridge": "🍽️ Kühlschrank & Einkauf",
        "pl_tab_autohome": "🚗 Auto & Haus",
        "pl_tab_audiolab": "🎵 Audio & Fokus-Synth",
        "pl_tab_qrstudio": "📱 QR & Visitenkarten",
        "pl_tab_habits": "📅 Gewohnheiten",
        "wf_win_title": "📁 In lokalen Ordner spiegeln (Chrome / Edge)",
        "wf_win_desc": "Speichert alle Chats als lesbare .md-Dateien und .json-Backup direkt in einen gewählten Ordner auf Ihrer Festplatte.",
        "diff_dl_html": "⬇️ Farbigen Diff (.html) laden",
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
        "studio_chart_tab": "Gráfico",
        "studio_run_tab": "Ejecutar Python",
        "studio_run_btn": "▶ Ejecutar código",
        "studio_run_ok": "Salida de ejecución",
        "studio_run_empty": "(El script terminó sin salida en consola)",
        "chart_type_lbl": "Tipo de gráfico",
        "chart_x_lbl": "Eje X",
        "chart_y_lbl": "Eje Y",
        "chart_no_num": "El CSV no tiene ninguna columna numérica.",
        "mermaid_dl_svg": "Descargar diagrama (.svg)",
        "url_loaded_lbl": "Enlaces cargados",
        "tts_read_btn": "🔊 Leer en voz alta",
        "tts_spinner": "Generando audio...",
        "tts_err": "No se pudo generar el audio.",
        "user_edit_btn": "✏️ Editar",
        "user_resend_btn": "Reenviar",
        "regen_btn": "🔄 Regenerar",
        "branch_btn": "🌿 Bifurcar",
        "branch_suffix": "Rama",
        "ab_toggle": "⚖️ Comparar A/B",
        "ab_model_b_lbl": "Modelo B",
        "ab_choose_btn": "✅ Elegir esta respuesta",
        "ab_banner": "Elige la mejor respuesta para conservarla en el chat:",
        "pl_tab_templates": "📚 Plantillas",
        "pl_tab_workflows": "⛓️ Mini-Flujos",
        "wf_input_lbl": "Texto / tarea de entrada",
        "wf_input_ph": "Introduce tema, notas u objetivo...",
        "wf_run_btn": "▶ Ejecutar flujo",
        "wf_running": "Ejecutando paso {step}/{total}...",
        "wf_new_title": "Crear flujo encadenado propio",
        "wf_name_lbl": "Nombre del flujo",
        "wf_steps_lbl": "Pasos (uno por línea)",
        "wf_add_btn": "Guardar flujo",
        "incognito_btn": "🕵️ Incógnito",
        "incognito_banner": "🕵️ Modo incógnito — este chat no se guarda en el historial ni usa la memoria del proyecto.",
        "incognito_exit": "Salir de incógnito",
        "pl_tab_diff": "🔍 Comparar (Diff)",
        "diff_a_lbl": "Versión A (original)",
        "diff_b_lbl": "Versión B (nueva)",
        "diff_upload_lbl": "Subir archivo (opcional)",
        "diff_stats": "+{added} añadidas · -{removed} eliminadas · {unchanged} iguales",
        "diff_empty": "Pega o sube ambas versiones para ver las diferencias línea por línea.",
        "diff_ai_btn": "🤖 Resumir cambios y riesgos",
        "diff_ai_spinner": "Analizando diferencias entre versiones...",
        "pl_tab_briefing": "☀️ Resumen diario",
        "brief_desc": "Guarda temas o URLs públicas y genera un resumen actualizado con un solo clic.",
        "brief_topic_lbl": "Tema o pregunta",
        "brief_url_lbl": "URL a seguir (opcional)",
        "brief_add_btn": "Añadir al resumen",
        "brief_run_btn": "☀️ Generar resumen ahora",
        "brief_empty": "Todavía no hay elementos en el resumen.",
        "analytics_title": "Velocidad y uso de modelos",
        "analytics_empty": "Aún no hay respuestas registradas.",
        "analytics_total": "Respuestas",
        "analytics_avg_lat": "Latencia media",
        "analytics_fast_lat": "Más rápida",
        "analytics_top_model": "Más usado",
        "analytics_chart_cnt": "Respuestas por modelo",
        "analytics_chart_lat": "Latencia media (s) por modelo",
        "analytics_recent": "Consultas recientes",
        "zip_summary_lbl": "Archivo ZIP ({n} archivos)",
        "pl_tab_translate": "🌐 Traductor",
        "trans_desc": "Sube un documento (.docx, .pdf, .md, .txt) o pega texto — Vesper traduce conservando títulos y tablas.",
        "trans_upload_lbl": "Documento a traducir (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "O pega texto para traducir",
        "trans_target_lbl": "Idioma destino",
        "trans_note_lbl": "Estilo / glosario (opcional)",
        "trans_run_btn": "🌐 Traducir documento completo",
        "trans_spinner": "Traduciendo documento conservando estructura...",
        "trans_dl_md": "Descargar (.md)",
        "trans_dl_docx": "Descargar (.docx)",
        "custom_personas_title": "Roles IA personalizados",
        "persona_name_lbl": "Nombre del rol (ej. Abogado, CFO)",
        "persona_prompt_lbl": "Reglas del sistema y estilo",
        "persona_add_btn": "Guardar rol",
        "bm_btn": "★ Guardar",
        "bm_saved_btn": "★ Guardado",
        "bookmarks_title": "Respuestas favoritas",
        "bookmarks_empty": "Aún no tienes respuestas guardadas.",
        "todo_btn": "✅ Tareas",
        "todo_title": "Lista de acción",
        "todo_add_ph": "Añadir tarea personalizada...",
        "todo_clear_done": "Limpiar hechas",
        "pl_tab_audit": "📑 Auditoría contratos",
        "audit_doc_desc": "Sube un contrato o factura — Vesper extrae importes, plazos y riesgos en una tabla exportable a Excel.",
        "audit_doc_up_lbl": "Contrato o factura (.pdf, .docx, .txt, imagen)",
        "audit_doc_ta_lbl": "O pega el texto del documento",
        "audit_doc_run_btn": "📑 Auditar riesgos y plazos",
        "audit_doc_spinner": "Analizando cláusulas, importes y plazos...",
        "audit_doc_dl_xlsx": "Descargar tabla (.xlsx)",
        "hero_sugg_1": "💻 Diseñar UI",
        "hero_sugg_1_prompt": "/ui Diseña un panel KPI financiero moderno y responsivo en HTML/CSS limpio.",
        "hero_sugg_2": "📊 Analizar tendencias",
        "hero_sugg_2_prompt": "Prepara un resumen de 5 tendencias tecnológicas clave para 2026 con tabla comparativa.",
        "hero_sugg_3": "🐍 Script Python",
        "hero_sugg_3_prompt": "/kod Escribe un script en Python limpio para resumir informes CSV automáticamente.",
        "hero_sugg_4": "☀️ Noticias Web",
        "hero_sugg_4_prompt": "Busca y resume las noticias más importantes de IA y economía de las últimas 24 horas con enlaces.",
        "pl_cat_create": "✨ Prompts y Creación",
        "pl_cat_docs": "📊 Docs, Datos y Web",
        "pl_cat_strategy": "🧠 Estrategia, Planes y Estudio",
        "pl_tab_slides": "🎞️ Presentaciones",
        "slides_desc": "Introduce tema o notas — Vesper crea presentaciones con notas del orador y exportación .pptx.",
        "slides_topic_lbl": "Tema, objetivo o texto base",
        "slides_count_lbl": "Número de diapositivas",
        "slides_run_btn": "🎞️ Crear presentación",
        "slides_spinner": "Generando diapositivas y notas...",
        "slides_dl_pptx": "Descargar (.pptx)",
        "slides_notes_lbl": "Notas del orador",
        "pl_tab_meeting": "🎙️ Reuniones",
        "meet_desc": "Sube audio (.mp3, .wav, .m4a) o graba por micrófono — obtén transcripción, decisiones, tareas y correo.",
        "meet_up_lbl": "Archivo de audio de reunión",
        "meet_mic_lbl": "O graba directamente con micrófono",
        "meet_run_btn": "🎙️ Analizar reunión",
        "meet_spinner": "Transcribiendo audio y extrayendo tareas...",
        "meet_push_todo_btn": "✅ Añadir tareas al chat activo",
        "meet_pushed_ok": "Tareas añadidas al checklist del chat activo.",
        "pl_tab_bi": "📊 Análisis Excel/CSV",
        "bi_desc": "Sube .csv o .xlsx — consulta métricas, gráficos y haz preguntas en lenguaje natural.",
        "bi_up_lbl": "Tabla de datos (.csv, .xlsx)",
        "bi_q_lbl": "Pregunta sobre los datos",
        "bi_run_btn": "📊 Analizar datos",
        "bi_spinner": "Analizando columnas y anomalías...",
        "bi_rows_lbl": "Filas",
        "bi_cols_lbl": "Columnas",
        "bi_miss_lbl": "Faltantes",
        "pl_tab_roundtable": "🗣️ Mesa Redonda IA",
        "rt_desc": "Elige 2 a 4 expertos — debaten tu idea desde varios ángulos y crean un plan final.",
        "rt_personas_lbl": "Participantes (2–4 roles)",
        "rt_topic_lbl": "Tema o reto",
        "rt_run_btn": "🗣️ Iniciar Mesa Redonda",
        "rt_spinner": "Los expertos están debatiendo...",
        "rt_send_chat_btn": "💬 Enviar resumen a nuevo chat",
        "pl_tab_planner": "📅 Planificador (.ics)",
        "plan_desc": "Indica objetivo y fecha de inicio — genera hitos, diagrama Gantt y archivo .ics.",
        "plan_goal_lbl": "Objetivo del proyecto",
        "plan_start_lbl": "Fecha de inicio",
        "plan_weeks_lbl": "Duración (semanas)",
        "plan_run_btn": "📅 Crear plan",
        "plan_spinner": "Planificando fases y fechas...",
        "plan_dl_ics": "Descargar calendario (.ics)",
        "pl_tab_study": "🧠 Estudio",
        "study_desc": "Pega apuntes o sube un documento — genera tarjetas interactivas.",
        "study_up_lbl": "Material de estudio (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "O pega tus apuntes",
        "study_run_btn": "🧠 Generar tarjetas",
        "study_spinner": "Generando tarjetas de estudio...",
        "study_flip_btn": "👁️ Mostrar / Ocultar respuesta",
        "study_know_btn": "✅ Lo sé",
        "study_again_btn": "🔁 Repasar",
        "study_only_todo": "Solo pendientes",
        "study_reset_btn": "🔄 Reiniciar progreso",
        "study_all_done": "🎉 ¡Dominas todas las tarjetas!",
        "pl_tab_decision": "⚖️ Laboratorio Decisión",
        "dec_desc": "Compara opciones con matriz ponderada y 3 escenarios.",
        "dec_problem_lbl": "¿Qué decisión estás tomando?",
        "dec_options_lbl": "Opciones (coma o línea nueva)",
        "dec_criteria_lbl": "Criterios clave (ej. Precio, Calidad, Riesgo)",
        "dec_run_btn": "⚖️ Evaluar opciones",
        "dec_spinner": "Calculando puntuación y escenarios...",
        "pl_tab_reply": "✉️ Respuestas",
        "rep_desc": "Pega un correo, mensaje o captura — obtén 3 respuestas listas en distintos tonos.",
        "rep_up_lbl": "Captura del mensaje (opcional)",
        "rep_ta_lbl": "Texto recibido",
        "rep_goal_lbl": "Objetivo deseado (opcional)",
        "rep_run_btn": "✉️ Redactar 3 respuestas",
        "rep_spinner": "Redactando 3 variantes...",
        "pl_tab_watch": "🌐 Monitor Web",
        "watch_desc": "Vigila cambios en páginas públicas frente a la última captura guardada.",
        "watch_name_lbl": "Nombre del monitor",
        "watch_url_lbl": "URL pública (https://...)",
        "watch_add_btn": "Añadir página",
        "watch_check_btn": "🔍 Comprobar cambios",
        "watch_spinner": "Descargando y comparando diferencias...",
        "watch_empty": "Aún no hay páginas vigiladas.",
        "watch_init_snap": "Primera captura guardada.",
        "watch_no_diff": "Sin cambios desde la última comprobación.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Configura colores, tono y estilo de marca para Estudio y presentaciones.",
        "brand_enable_lbl": "Usar Brand Kit en respuestas y Estudio",
        "brand_name_lbl": "Nombre de marca",
        "brand_primary_lbl": "Color primario",
        "brand_accent_lbl": "Color acento",
        "brand_tone_lbl": "Tono y estilo",
        "brand_logo_lbl": "Subir logo/muestra para extraer colores (opcional)",
        "brand_extract_btn": "🎨 Extraer colores y tono de imagen",
        "nav_feedback": "💬 Comentarios",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Comentarios y reporte de errores",
        "fb_desc": "¿Encontraste un problema o tienes una idea? Escríbenos a tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Categoría",
        "fb_subj_lbl": "Asunto",
        "fb_msg_lbl": "Descripción detallada",
        "fb_email_lbl": "Tu correo (opcional)",
        "fb_diag_chk": "Incluir diagnóstico anónimo (modelo, idioma — sin chats)",
        "fb_send_btn": "📨 Enviar comentarios",
        "fb_mailto_btn": "✉️ Abrir correo para tomasgrno1@outlook.com",
        "fb_sent_ok": "¡Comentarios enviados a tomasgrno1@outlook.com!",
        "fb_mailto_note": "Si no hay SMTP automático, pulsa abajo para abrir un correo prellenado para tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Solución de problemas",
        "help_desc": "Soluciones rápidas para problemas frecuentes. Si persiste, escríbenos en Comentarios.",
        "help_go_fb": "💬 ¿No funciona? Enviar comentarios a tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Buscar en todo",
        "gsearch_ph": "Buscar en chats, marcadores, memoria, tareas...",
        "opt_prompt_btn": "✨ Optimizar",
        "opt_prompt_ph": "Escribe una idea corta...",
        "opt_apply_btn": "🚀 Enviar prompt optimizado",
        "pii_toggle": "🛡️ Escudo Privacidad",
        "pii_help": "Oculta correos, IBAN, teléfonos y claves antes de enviar.",
        "ab_persona_b_lbl": "Persona B (duelo)",
        "timetravel_btn": "⏪ Aquí",
        "export_html_snap": "🌐 HTML Snapshot",
        "pl_cat_auto": "⚡ Automatización, Entrenamiento y Compartir",
        "pl_tab_invoice": "🧾 Facturas y Presupuestos",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 Clonador UI",
        "pl_tab_career": "📄 CV y Carrera",
        "pl_tab_mindmap": "🎨 Mapa Mental e Info",
        "pl_tab_receipts": "🧾 Recibos → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Decodificador Video",
        "pl_tab_finlab": "🧮 Lab. Financiero",
        "pl_tab_travel": "🌍 Viajes y Eventos",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Resumen Semanal",
        "pl_tab_roleplay": "🎭 Entrenador Roleplay",
        "pl_tab_snapshot": "🌐 HTML Snapshot",
        "inv_run": "🧾 Crear Factura PDF",
        "inv_dl": "⬇️ Descargar PDF",
        "soc_run": "📱 Generar Campaña Social",
        "uic_run": "📸 Crear Prototipo UI",
        "car_run": "📄 Analizar CV y Oferta",
        "mm_run": "🎨 Crear Infografía / Mapa",
        "rec_run": "🧾 Extraer Recibos a Excel",
        "res_run": "🕵️ Iniciar Deep Research",
        "vid_run": "🎬 Decodificar Video / Podcast",
        "fin_run": "🧮 Calcular Escenario",
        "trv_run": "🌍 Planificar Itinerario + .ics",
        "pip_run": "🔗 Ejecutar Pipeline",
        "cr_run": "💻 Auditoría de Código",
        "dig_run": "📊 Generar Resumen Semanal",
        "rp_run": "🎭 Enviar Turno",
        "snap_dl": "⬇️ Descargar Página .html",
        "pl_tab_podcast": "🎙️ Podcast IA",
        "pod_run": "🎙️ Generar Podcast dual",
        "pl_tab_scam": "🔐 Detector Estafas",
        "scam_run": "🔐 Analizar riesgo phishing",
        "pl_tab_shop": "🛍️ Asesor Compras",
        "shop_run": "🛍️ Comparar y elegir ganador",
        "pl_tab_legal": "🧾 Contratos y RGPD",
        "leg_run": "🧾 Generar documento legal",
        "pl_tab_langsim": "🌍 Tutor Idiomas",
        "ls_run": "🌍 Enviar práctica",
        "pl_tab_markets": "📈 Divisas y Cripto",
        "mkt_run": "📈 Cargar tasas y analizar",
        "pl_tab_tax2026": "🧮 Fiscalidad 2026",
        "tax_run": "🧮 Calcular neto y consejos",
        "pl_tab_academic": "🔬 PDF Académico",
        "aca_run": "🔬 Analizar con citas de página",
        "pl_tab_moodboard": "🖼️ Moodboard Estudio",
        "mb_run": "🖼️ Generar variantes",
        "pl_tab_games": "🎮 Juegos y Quiz",
        "gam_run": "🎮 Crear juego HTML",
        "pl_tab_coldseq": "📧 Secuencia Cold-Email",
        "csq_run": "📧 Crear campaña 4 pasos",
        "studio_zip_dl": "📦 Descargar Web (.zip)",
        "kg_title": "🗂️ Grafo de Conocimiento",
        "kg_desc": "Red visual que conecta hilos, reglas, favoritos y tareas.",
        "slash_title": "⚡ Atajos Slash (/cmd)",
        "slash_add_btn": "Guardar atajo",
        "pom_toggle": "🍅 Foco",
        "pom_title": "🍅 Temporizador Pomodoro",
        "pl_tab_vidgen": "🎥 Estudio Video IA",
        "vidgen_run": "🎥 Generar vídeo",
        "vidgen_dl": "⬇️ Descargar vídeo (.mp4)",
        "tut_open_btn": "🎓 Iniciar tutorial (20 tarjetas)",
        "tut_badge": "Guía de Vesper",
        "tut_prev": "← Atrás",
        "tut_next": "Siguiente →",
        "tut_finish": "✅ Finalizar y empezar",
        "tut_skip": "Saltar",
        "tut_tip_lbl": "💡 Consejo práctico",
        "bv_title": "💻 Almacenamiento local del navegador (Disco Windows)",
        "bv_desc": "Guarda automáticamente hilos, memoria y ajustes en IndexedDB + localStorage en tu disco. Se restauran solos tras reiniciar el servidor.",
        "bv_toggle": "Guardar chats automáticamente en el navegador (IndexedDB)",
        "bv_pull_btn": "🔄 Restaurar del navegador",
        "bv_push_btn": "💾 Sincronizar ahora",
        "bv_clear_btn": "🧹 Borrar datos del navegador",
        "bv_status_on": "Activo · El espacio '{ws}' se guarda continuamente en el navegador.",
        "bv_status_off": "Pausado · La sincronización automática en el navegador está desactivada.",
        "bv_restored_toast": "💾 Las conversaciones se restauraron automáticamente desde tu navegador.",
        "pl_tab_clipsolve": "📸 Portapapeles",
        "pl_tab_factcheck": "🔍 Verificador",
        "pl_tab_cvstudio": "📄 CV y Carta",
        "pl_tab_fridge": "🍽️ Nevera y Lista",
        "pl_tab_autohome": "🚗 Auto y Hogar",
        "pl_tab_audiolab": "🎵 Audio y Enfoque",
        "pl_tab_qrstudio": "📱 QR y Tarjetas",
        "pl_tab_habits": "📅 Hábitos",
        "wf_win_title": "📁 Espejo a carpeta local (Chrome / Edge)",
        "wf_win_desc": "Guarda todos los hilos como archivos .md legibles y copia .json directamente en una carpeta de tu disco.",
        "diff_dl_html": "⬇️ Descargar Diff (.html)",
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
        "studio_chart_tab": "Graphique",
        "studio_run_tab": "Exécuter Python",
        "studio_run_btn": "▶ Exécuter",
        "studio_run_ok": "Sortie d'exécution",
        "studio_run_empty": "(Script terminé sans sortie console)",
        "chart_type_lbl": "Type de graphique",
        "chart_x_lbl": "Axe X",
        "chart_y_lbl": "Axe Y",
        "chart_no_num": "Le CSV ne contient aucune colonne numérique.",
        "mermaid_dl_svg": "Télécharger diagramme (.svg)",
        "url_loaded_lbl": "Liens chargés",
        "tts_read_btn": "🔊 Lire à voix haute",
        "tts_spinner": "Génération audio...",
        "tts_err": "Impossible de générer l'audio.",
        "user_edit_btn": "✏️ Modifier",
        "user_resend_btn": "Renvoyer",
        "regen_btn": "🔄 Régénérer",
        "branch_btn": "🌿 Dupliquer ici",
        "branch_suffix": "Branche",
        "ab_toggle": "⚖️ Comparer A/B",
        "ab_model_b_lbl": "Modèle B",
        "ab_choose_btn": "✅ Choisir cette réponse",
        "ab_banner": "Choisissez la meilleure réponse à conserver :",
        "pl_tab_templates": "📚 Modèles",
        "pl_tab_workflows": "⛓️ Mini-Workflows",
        "wf_input_lbl": "Texte ou tâche d'entrée",
        "wf_input_ph": "Entrez un sujet, des notes ou un objectif...",
        "wf_run_btn": "▶ Lancer workflow",
        "wf_running": "Étape {step}/{total} en cours...",
        "wf_new_title": "Créer un workflow enchaîné",
        "wf_name_lbl": "Nom du workflow",
        "wf_steps_lbl": "Étapes (une par ligne)",
        "wf_add_btn": "Enregistrer",
        "incognito_btn": "🕵️ Incognito",
        "incognito_banner": "🕵️ Mode incognito — cette discussion n'est pas enregistrée et n'utilise pas la mémoire projet.",
        "incognito_exit": "Quitter incognito",
        "pl_tab_diff": "🔍 Comparateur (Diff)",
        "diff_a_lbl": "Version A (originale)",
        "diff_b_lbl": "Version B (nouvelle)",
        "diff_upload_lbl": "Importer un fichier (optionnel)",
        "diff_stats": "+{added} ajoutées · -{removed} supprimées · {unchanged} identiques",
        "diff_empty": "Collez ou importez les deux versions pour afficher les différences.",
        "diff_ai_btn": "🤖 Résumer changements et risques",
        "diff_ai_spinner": "Analyse des différences en cours...",
        "pl_tab_briefing": "☀️ Briefing du jour",
        "brief_desc": "Enregistrez des sujets ou URL publiques pour générer une synthèse actualisée en un clic.",
        "brief_topic_lbl": "Sujet ou question",
        "brief_url_lbl": "URL à suivre (optionnel)",
        "brief_add_btn": "Ajouter au briefing",
        "brief_run_btn": "☀️ Générer le briefing",
        "brief_empty": "Aucun élément de briefing enregistré.",
        "analytics_title": "Vitesse et utilisation des modèles",
        "analytics_empty": "Aucune réponse enregistrée pour le moment.",
        "analytics_total": "Réponses",
        "analytics_avg_lat": "Latence moy.",
        "analytics_fast_lat": "Plus rapide",
        "analytics_top_model": "Plus utilisé",
        "analytics_chart_cnt": "Réponses par modèle",
        "analytics_chart_lat": "Latence moyenne (s) par modèle",
        "analytics_recent": "Requêtes récentes",
        "zip_summary_lbl": "Archive ZIP ({n} fichiers)",
        "pl_tab_translate": "🌐 Traducteur",
        "trans_desc": "Importez un document (.docx, .pdf, .md, .txt) ou collez du texte — Vesper traduit en préservant titres et tableaux.",
        "trans_upload_lbl": "Document à traduire (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Ou collez le texte à traduire",
        "trans_target_lbl": "Langue cible",
        "trans_note_lbl": "Style / glossaire (optionnel)",
        "trans_run_btn": "🌐 Traduire tout le document",
        "trans_spinner": "Traduction structurée du document...",
        "trans_dl_md": "Télécharger (.md)",
        "trans_dl_docx": "Télécharger (.docx)",
        "custom_personas_title": "Rôles IA personnalisés",
        "persona_name_lbl": "Nom du rôle (ex. Juriste, CFO)",
        "persona_prompt_lbl": "Règles système et style",
        "persona_add_btn": "Enregistrer le rôle",
        "bm_btn": "★ Favori",
        "bm_saved_btn": "★ Enregistré",
        "bookmarks_title": "Réponses favorites",
        "bookmarks_empty": "Aucun favori enregistré pour l'instant.",
        "todo_btn": "✅ Tâches",
        "todo_title": "Liste d'actions",
        "todo_add_ph": "Ajouter une tâche...",
        "todo_clear_done": "Effacer terminées",
        "pl_tab_audit": "📑 Audit contrats",
        "audit_doc_desc": "Importez un contrat ou une facture — Vesper extrait montants, délais et risques vers un tableau Excel.",
        "audit_doc_up_lbl": "Contrat ou facture (.pdf, .docx, .txt, image)",
        "audit_doc_ta_lbl": "Ou collez le texte du document",
        "audit_doc_run_btn": "📑 Lancer l'audit risques et délais",
        "audit_doc_spinner": "Analyse des clauses, montants et délais...",
        "audit_doc_dl_xlsx": "Télécharger (.xlsx)",
        "hero_sugg_1": "💻 Créer une UI",
        "hero_sugg_1_prompt": "/ui Conçois un tableau de bord KPI financier moderne et réactif en HTML/CSS.",
        "hero_sugg_2": "📊 Tendances 2026",
        "hero_sugg_2_prompt": "Prépare une synthèse des 5 grandes tendances tech 2026 avec un tableau comparatif.",
        "hero_sugg_3": "🐍 Script Python",
        "hero_sugg_3_prompt": "/kod Écris un script Python propre pour résumer automatiquement des rapports CSV.",
        "hero_sugg_4": "☀️ Actualités Web",
        "hero_sugg_4_prompt": "Recherche et résume les actualités IA et économie des dernières 24h avec sources vérifiées.",
        "pl_cat_create": "✨ Prompts & Création",
        "pl_cat_docs": "📊 Docs, Données & Web",
        "pl_cat_strategy": "🧠 Stratégie, Plans & Étude",
        "pl_tab_slides": "🎞️ Présentations",
        "slides_desc": "Saisissez un sujet ou texte — Vesper crée des diapositives avec notes et export PowerPoint (.pptx).",
        "slides_topic_lbl": "Sujet, objectif ou texte source",
        "slides_count_lbl": "Nombre de diapositives",
        "slides_run_btn": "🎞️ Créer la présentation",
        "slides_spinner": "Génération des diapositives et notes...",
        "slides_dl_pptx": "Télécharger (.pptx)",
        "slides_notes_lbl": "Notes de l'orateur",
        "pl_tab_meeting": "🎙️ Réunions",
        "meet_desc": "Importez un audio (.mp3, .wav, .m4a) ou enregistrez — Vesper extrait transcription, décisions et tâches.",
        "meet_up_lbl": "Audio de réunion / cours",
        "meet_mic_lbl": "Ou enregistrer au micro",
        "meet_run_btn": "🎙️ Analyser la réunion",
        "meet_spinner": "Transcription et extraction des tâches...",
        "meet_push_todo_btn": "✅ Ajouter tâches au chat actif",
        "meet_pushed_ok": "Tâches ajoutées à la check-list du chat actif.",
        "pl_tab_bi": "📊 Analyse Excel/CSV",
        "bi_desc": "Importez un fichier .csv ou .xlsx — statistiques, graphiques et questions en langage naturel.",
        "bi_up_lbl": "Tableau de données (.csv, .xlsx)",
        "bi_q_lbl": "Question sur les données",
        "bi_run_btn": "📊 Analyser les données",
        "bi_spinner": "Analyse des colonnes et anomalies...",
        "bi_rows_lbl": "Lignes",
        "bi_cols_lbl": "Colonnes",
        "bi_miss_lbl": "Manquants",
        "pl_tab_roundtable": "🗣️ Table Ronde IA",
        "rt_desc": "Choisissez 2 à 4 experts — ils débattent votre idée et rédigent un plan d'action.",
        "rt_personas_lbl": "Participants (2–4 rôles)",
        "rt_topic_lbl": "Sujet ou défi",
        "rt_run_btn": "🗣️ Lancer la Table Ronde",
        "rt_spinner": "Les experts débattent...",
        "rt_send_chat_btn": "💬 Envoyer vers un nouveau chat",
        "pl_tab_planner": "📅 Planificateur (.ics)",
        "plan_desc": "Indiquez objectif et date de début — jalons, diagramme Gantt et fichier calendrier .ics.",
        "plan_goal_lbl": "Objectif du projet",
        "plan_start_lbl": "Date de début",
        "plan_weeks_lbl": "Durée (semaines)",
        "plan_run_btn": "📅 Créer le planning",
        "plan_spinner": "Planification des phases et dates...",
        "plan_dl_ics": "Télécharger calendrier (.ics)",
        "pl_tab_study": "🧠 Étude",
        "study_desc": "Collez des notes ou importez un document — crée des cartes mémoire interactives.",
        "study_up_lbl": "Support d'étude (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Ou collez vos notes",
        "study_run_btn": "🧠 Générer les cartes",
        "study_spinner": "Génération des cartes mémoire...",
        "study_flip_btn": "👁️ Afficher / Masquer réponse",
        "study_know_btn": "✅ Je sais",
        "study_again_btn": "🔁 À revoir",
        "study_only_todo": "Uniquement non maîtrisées",
        "study_reset_btn": "🔄 Réinitialiser",
        "study_all_done": "🎉 Toutes les cartes sont maîtrisées !",
        "pl_tab_decision": "⚖️ Labo Décision",
        "dec_desc": "Comparez les options avec une matrice pondérée et 3 scénarios.",
        "dec_problem_lbl": "Quelle décision prenez-vous ?",
        "dec_options_lbl": "Options (virgule ou retour ligne)",
        "dec_criteria_lbl": "Critères clés (ex. Prix, Qualité, Risque)",
        "dec_run_btn": "⚖️ Évaluer les options",
        "dec_spinner": "Calcul des scores et scénarios...",
        "pl_tab_reply": "✉️ Réponses",
        "rep_desc": "Collez un e-mail, message ou capture — obtenez 3 réponses prêtes selon le ton.",
        "rep_up_lbl": "Capture d'écran (optionnel)",
        "rep_ta_lbl": "Texte reçu",
        "rep_goal_lbl": "Objectif souhaité (optionnel)",
        "rep_run_btn": "✉️ Rédiger 3 réponses",
        "rep_spinner": "Rédaction de 3 variantes...",
        "pl_tab_watch": "🌐 Veille Web",
        "watch_desc": "Surveillez les changements sur des pages publiques par rapport à la dernière capture.",
        "watch_name_lbl": "Nom de la veille",
        "watch_url_lbl": "URL publique (https://...)",
        "watch_add_btn": "Ajouter la page",
        "watch_check_btn": "🔍 Vérifier changements",
        "watch_spinner": "Récupération et comparaison...",
        "watch_empty": "Aucune page surveillée.",
        "watch_init_snap": "Première capture enregistrée.",
        "watch_no_diff": "Aucun changement détecté.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Configurez couleurs, ton et style de marque pour le Studio et les présentations.",
        "brand_enable_lbl": "Appliquer Brand Kit dans le chat & Studio",
        "brand_name_lbl": "Nom de la marque",
        "brand_primary_lbl": "Couleur principale",
        "brand_accent_lbl": "Couleur d'accent",
        "brand_tone_lbl": "Ton et style",
        "brand_logo_lbl": "Logo/aperçu pour extraire les couleurs (optionnel)",
        "brand_extract_btn": "🎨 Extraire couleurs & ton de l'image",
        "nav_feedback": "💬 Retours",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Retours & Signalement",
        "fb_desc": "Un problème ou une idée ? Écrivez directement à tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Catégorie",
        "fb_subj_lbl": "Objet",
        "fb_msg_lbl": "Description détaillée",
        "fb_email_lbl": "Votre e-mail (optionnel)",
        "fb_diag_chk": "Inclure le diagnostic anonyme (modèle, langue — sans messages)",
        "fb_send_btn": "📨 Envoyer le retour",
        "fb_mailto_btn": "✉️ Ouvrir l'e-mail vers tomasgrno1@outlook.com",
        "fb_sent_ok": "Retour envoyé à tomasgrno1@outlook.com !",
        "fb_mailto_note": "Si le SMTP automatique n'est pas configuré, cliquez ci-dessous pour ouvrir un e-mail prérempli vers tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Dépannage",
        "help_desc": "Solutions rapides aux problèmes courants. Si cela persiste, écrivez-nous via Retours.",
        "help_go_fb": "💬 Toujours bloqué ? Envoyer un retour à tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Rechercher partout",
        "gsearch_ph": "Rechercher chats, favoris, mémoire, tâches...",
        "opt_prompt_btn": "✨ Optimiser",
        "opt_prompt_ph": "Écrivez une courte ébauche...",
        "opt_apply_btn": "🚀 Envoyer le prompt optimisé",
        "pii_toggle": "🛡️ Bouclier Privé",
        "pii_help": "Masque e-mails, IBAN, téléphones et clés avant l'envoi.",
        "ab_persona_b_lbl": "Persona B (duel)",
        "timetravel_btn": "⏪ Ici",
        "export_html_snap": "🌐 Snapshot HTML",
        "pl_cat_auto": "⚡ Automatisation, Formation & Partage",
        "pl_tab_invoice": "🧾 Factures & Devis",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 Cloneur UI",
        "pl_tab_career": "📄 CV & Carrière",
        "pl_tab_mindmap": "🎨 Mind-Map & Info",
        "pl_tab_receipts": "🧾 Reçus → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Décodeur Vidéo",
        "pl_tab_finlab": "🧮 Labo Financier",
        "pl_tab_travel": "🌍 Voyages & Événements",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Bilan Hebdo",
        "pl_tab_roleplay": "🎭 Coach Roleplay",
        "pl_tab_snapshot": "🌐 Snapshot HTML",
        "inv_run": "🧾 Créer Facture PDF",
        "inv_dl": "⬇️ Télécharger PDF",
        "soc_run": "📱 Générer Campagne Sociale",
        "uic_run": "📸 Créer Prototype UI",
        "car_run": "📄 Analyser CV & Offre",
        "mm_run": "🎨 Créer Infographie / Carte",
        "rec_run": "🧾 Extraire Reçus vers Excel",
        "res_run": "🕵️ Lancer Deep Research",
        "vid_run": "🎬 Décoder Vidéo / Podcast",
        "fin_run": "🧮 Calculer Scénario",
        "trv_run": "🌍 Planifier Itinéraire + .ics",
        "pip_run": "🔗 Lancer Pipeline",
        "cr_run": "💻 Audit Code & Sécurité",
        "dig_run": "📊 Générer Bilan Hebdo",
        "rp_run": "🎭 Envoyer Réponse",
        "snap_dl": "⬇️ Télécharger Page .html",
        "pl_tab_podcast": "🎙️ Podcast IA",
        "pod_run": "🎙️ Générer Podcast duo",
        "pl_tab_scam": "🔐 Anti-Arnaques",
        "scam_run": "🔐 Analyser risque phishing",
        "pl_tab_shop": "🛍️ Guide Achat",
        "shop_run": "🛍️ Comparer et choisir",
        "pl_tab_legal": "🧾 Contrats & RGPD",
        "leg_run": "🧾 Générer document légal",
        "pl_tab_langsim": "🌍 Coach Langues",
        "ls_run": "🌍 Envoyer réplique",
        "pl_tab_markets": "📈 Devises & Crypto",
        "mkt_run": "📈 Charger taux & analyser",
        "pl_tab_tax2026": "🧮 Fiscalité 2026",
        "tax_run": "🧮 Calculer net & conseils",
        "pl_tab_academic": "🔬 PDF Académique",
        "aca_run": "🔬 Citer par numéro de page",
        "pl_tab_moodboard": "🖼️ Moodboard Studio",
        "mb_run": "🖼️ Générer variantes",
        "pl_tab_games": "🎮 Jeux & Quiz",
        "gam_run": "🎮 Créer jeu HTML jouable",
        "pl_tab_coldseq": "📧 Séquence Cold-Email",
        "csq_run": "📧 Créer séquence 4 étapes",
        "studio_zip_dl": "📦 Télécharger Web (.zip)",
        "kg_title": "🗂️ Graphe de Connaissances",
        "kg_desc": "Réseau visuel reliant discussions, mémoire, favoris et tâches.",
        "slash_title": "⚡ Raccourcis Slash (/cmd)",
        "slash_add_btn": "Enregistrer",
        "pom_toggle": "🍅 Focus",
        "pom_title": "🍅 Minuteur Pomodoro",
        "pl_tab_vidgen": "🎥 Studio Vidéo IA",
        "vidgen_run": "🎥 Générer la vidéo",
        "vidgen_dl": "⬇️ Télécharger (.mp4)",
        "tut_open_btn": "🎓 Lancer le tutoriel (20 cartes)",
        "tut_badge": "Guide Vesper",
        "tut_prev": "← Précédent",
        "tut_next": "Suivant →",
        "tut_finish": "✅ Terminer",
        "tut_skip": "Passer",
        "tut_tip_lbl": "💡 Astuce à tester",
        "bv_title": "💻 Stockage local du navigateur (Disque Windows)",
        "bv_desc": "Enregistre automatiquement vos fils, mémoire et réglages dans IndexedDB + localStorage sur votre disque. Restauration auto après redémarrage du cloud.",
        "bv_toggle": "Sauvegarder automatiquement dans le navigateur (IndexedDB)",
        "bv_pull_btn": "🔄 Restaurer depuis le navigateur",
        "bv_push_btn": "💾 Sauvegarder maintenant",
        "bv_clear_btn": "🧹 Effacer le stockage navigateur",
        "bv_status_on": "Actif · L'espace '{ws}' est synchronisé sur votre disque via le navigateur.",
        "bv_status_off": "En pause · La sauvegarde automatique dans le navigateur est désactivée.",
        "bv_restored_toast": "💾 Vos conversations ont été restaurées automatiquement depuis le navigateur.",
        "pl_tab_clipsolve": "📸 Presse-papiers",
        "pl_tab_factcheck": "🔍 Vérificateur",
        "pl_tab_cvstudio": "📄 CV & Lettre",
        "pl_tab_fridge": "🍽️ Frigo & Courses",
        "pl_tab_autohome": "🚗 Auto & Maison",
        "pl_tab_audiolab": "🎵 Audio & Focus",
        "pl_tab_qrstudio": "📱 QR & Cartes",
        "pl_tab_habits": "📅 Habitudes",
        "wf_win_title": "📁 Miroir vers dossier local (Chrome / Edge)",
        "wf_win_desc": "Enregistre vos discussions en fichiers .md lisibles et sauvegarde .json dans un dossier de votre disque.",
        "diff_dl_html": "⬇️ Télécharger Diff (.html)",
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
        "studio_chart_tab": "Wykres",
        "studio_run_tab": "Uruchom Python",
        "studio_run_btn": "▶ Uruchom kod",
        "studio_run_ok": "Wynik wykonania",
        "studio_run_empty": "(Skrypt zakończony bez wyjścia w konsoli)",
        "chart_type_lbl": "Typ wykresu",
        "chart_x_lbl": "Oś X",
        "chart_y_lbl": "Oś Y",
        "chart_no_num": "Plik CSV nie ma kolumny liczbowej.",
        "mermaid_dl_svg": "Pobierz diagram (.svg)",
        "url_loaded_lbl": "Wczytane linki",
        "tts_read_btn": "🔊 Przeczytaj",
        "tts_spinner": "Generuję nagranie głosowe...",
        "tts_err": "Nie udało się wygenerować dźwięku.",
        "user_edit_btn": "✏️ Edytuj",
        "user_resend_btn": "Wyślij ponownie",
        "regen_btn": "🔄 Wygeneruj ponownie",
        "branch_btn": "🌿 Rozgałęź",
        "branch_suffix": "Gałąź",
        "ab_toggle": "⚖️ Porównaj A/B",
        "ab_model_b_lbl": "Model B",
        "ab_choose_btn": "✅ Wybierz tę odpowiedź",
        "ab_banner": "Wybierz lepszą odpowiedź do zapisania w historii:",
        "pl_tab_templates": "📚 Szablony",
        "pl_tab_workflows": "⛓️ Mini-Workflow",
        "wf_input_lbl": "Tekst wejściowy / zadanie",
        "wf_input_ph": "Wpisz temat, notatki lub cel...",
        "wf_run_btn": "▶ Uruchom workflow",
        "wf_running": "Krok {step}/{total}...",
        "wf_new_title": "Utwórz własny workflow",
        "wf_name_lbl": "Nazwa workflow",
        "wf_steps_lbl": "Kroki (jeden na linię)",
        "wf_add_btn": "Zapisz workflow",
        "incognito_btn": "🕵️ Incognito",
        "incognito_banner": "🕵️ Tryb incognito — ten czat nie zapisuje się w historii i nie używa pamięci projektu.",
        "incognito_exit": "Zakończ incognito",
        "pl_tab_diff": "🔍 Porównywarka (Diff)",
        "diff_a_lbl": "Wersja A (oryginał)",
        "diff_b_lbl": "Wersja B (nowa)",
        "diff_upload_lbl": "Wgraj plik (opcjonalnie)",
        "diff_stats": "+{added} dodanych · -{removed} usuniętych · {unchanged} bez zmian",
        "diff_empty": "Wklej lub wgraj obie wersje, aby zobaczyć dokładne różnice.",
        "diff_ai_btn": "🤖 Podsumuj zmiany i ryzyka",
        "diff_ai_spinner": "Analizuję różnice między wersjami...",
        "pl_tab_briefing": "☀️ Dzienny briefing",
        "brief_desc": "Zapisz tematy lub publiczne linki i wygeneruj aktualne podsumowanie jednym kliknięciem.",
        "brief_topic_lbl": "Temat lub pytanie",
        "brief_url_lbl": "URL do śledzenia (opcjonalnie)",
        "brief_add_btn": "Dodaj do briefingu",
        "brief_run_btn": "☀️ Wygeneruj briefing teraz",
        "brief_empty": "Brak zapisanych tematów briefingu.",
        "analytics_title": "Szybkość i użycie modeli",
        "analytics_empty": "Brak zarejestrowanych odpowiedzi modeli.",
        "analytics_total": "Odpowiedzi",
        "analytics_avg_lat": "Śr. czas",
        "analytics_fast_lat": "Najszybsza",
        "analytics_top_model": "Najczęstszy",
        "analytics_chart_cnt": "Odpowiedzi według modelu",
        "analytics_chart_lat": "Średni czas (s) według modelu",
        "analytics_recent": "Ostatnie zapytania",
        "zip_summary_lbl": "Archiwum ZIP ({n} plików)",
        "pl_tab_translate": "🌐 Tłumacz",
        "trans_desc": "Prześlij dokument (.docx, .pdf, .md, .txt) lub wklej tekst — Vesper przetłumaczy z zachowaniem struktury.",
        "trans_upload_lbl": "Dokument do tłumaczenia (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Lub wklej tekst do tłumaczenia",
        "trans_target_lbl": "Język docelowy",
        "trans_note_lbl": "Styl / słownik (opcjonalnie)",
        "trans_run_btn": "🌐 Przetłumacz cały dokument",
        "trans_spinner": "Tłumaczenie dokumentu z zachowaniem układu...",
        "trans_dl_md": "Pobierz (.md)",
        "trans_dl_docx": "Pobierz (.docx)",
        "custom_personas_title": "Własne role AI (Personas)",
        "persona_name_lbl": "Nazwa roli (np. Prawnik, Księgowy)",
        "persona_prompt_lbl": "Zasady systemowe i styl odpowiedzi",
        "persona_add_btn": "Zapisz rolę",
        "bm_btn": "★ Zapisz",
        "bm_saved_btn": "★ Zapisano",
        "bookmarks_title": "Ulubione odpowiedzi (Zakładki)",
        "bookmarks_empty": "Brak zapisanych odpowiedzi.",
        "todo_btn": "✅ Zadania",
        "todo_title": "Lista zadań",
        "todo_add_ph": "Dodaj własne zadanie...",
        "todo_clear_done": "Usuń ukończone",
        "pl_tab_audit": "📑 Audyt umów",
        "audit_doc_desc": "Prześlij umowę lub fakturę — Vesper wyciągnie kwoty, terminy i ryzyka do tabeli z eksportem do Excela.",
        "audit_doc_up_lbl": "Umowa lub faktura (.pdf, .docx, .txt, obraz)",
        "audit_doc_ta_lbl": "Lub wklej treść dokumentu",
        "audit_doc_run_btn": "📑 Uruchom audyt ryzyk i terminów",
        "audit_doc_spinner": "Sprawdzam klauzule ryzyka, kwoty i terminy...",
        "audit_doc_dl_xlsx": "Pobierz tabelę (.xlsx)",
        "hero_sugg_1": "💻 Projekt UI",
        "hero_sugg_1_prompt": "/ui Zaprojektuj nowoczesny responsywny dashboard KPI finansowych w czystym HTML/CSS.",
        "hero_sugg_2": "📊 Trendy 2026",
        "hero_sugg_2_prompt": "Przygotuj przegląd 5 głównych trendów technologicznych na 2026 z tabelą porównawczą.",
        "hero_sugg_3": "🐍 Skrypt Python",
        "hero_sugg_3_prompt": "/kod Napisz czysty skrypt Python do automatycznego podsumowywania raportów CSV.",
        "hero_sugg_4": "☀️ Wiadomości Web",
        "hero_sugg_4_prompt": "Wyszukaj i podsumuj najważniejsze wiadomości AI i gospodarcze z ostatnich 24h wraz z linkami.",
        "pl_cat_create": "✨ Prompty i Tworzenie",
        "pl_cat_docs": "📊 Dokumenty, Dane i Web",
        "pl_cat_strategy": "🧠 Strategia, Plany i Nauka",
        "pl_tab_slides": "🎞️ Prezentacje",
        "slides_desc": "Podaj temat lub notatki — Vesper stworzy prezentację z notatkami mówcy i eksportem .pptx.",
        "slides_topic_lbl": "Temat, cel lub tekst źródłowy",
        "slides_count_lbl": "Liczba slajdów",
        "slides_run_btn": "🎞️ Utwórz prezentację",
        "slides_spinner": "Tworzę strukturę slajdów i notatki...",
        "slides_dl_pptx": "Pobierz (.pptx)",
        "slides_notes_lbl": "Notatki mówcy",
        "pl_tab_meeting": "🎙️ Spotkania",
        "meet_desc": "Wgraj audio (.mp3, .wav, .m4a) lub nagraj mikrofonem — transkrypcja, decyzje, zadania i e-mail.",
        "meet_up_lbl": "Nagranie audio ze spotkania",
        "meet_mic_lbl": "Lub nagraj mikrofonem",
        "meet_run_btn": "🎙️ Analizuj spotkanie",
        "meet_spinner": "Transkrybuję i wyciągam zadania...",
        "meet_push_todo_btn": "✅ Dodaj zadania do aktywnego czatu",
        "meet_pushed_ok": "Zadania dodane do listy w aktywnym czacie.",
        "pl_tab_bi": "📊 Analiza Excel/CSV",
        "bi_desc": "Wgraj .csv lub .xlsx — zobacz statystyki, wykresy i zadawaj pytania.",
        "bi_up_lbl": "Tabela danych (.csv, .xlsx)",
        "bi_q_lbl": "Pytanie do danych",
        "bi_run_btn": "📊 Analizuj dane",
        "bi_spinner": "Analizuję kolumny i anomalie...",
        "bi_rows_lbl": "Wiersze",
        "bi_cols_lbl": "Kolumny",
        "bi_miss_lbl": "Braki",
        "pl_tab_roundtable": "🗣️ Narada AI",
        "rt_desc": "Wybierz 2–4 role — przedyskutują pomysł z różnych stron i stworzą plan.",
        "rt_personas_lbl": "Uczestnicy (2–4 role)",
        "rt_topic_lbl": "Temat lub problem",
        "rt_run_btn": "🗣️ Rozpocznij naradę",
        "rt_spinner": "Eksperci dyskutują...",
        "rt_send_chat_btn": "💬 Przenieś wnioski do nowego czatu",
        "pl_tab_planner": "📅 Planer (.ics)",
        "plan_desc": "Podaj cel i datę startu — kamienie milowe, diagram Gantta i plik kalendarza .ics.",
        "plan_goal_lbl": "Cel projektu",
        "plan_start_lbl": "Data startu",
        "plan_weeks_lbl": "Czas trwania (tygodnie)",
        "plan_run_btn": "📅 Utwórz harmonogram",
        "plan_spinner": "Planuję etapy i daty...",
        "plan_dl_ics": "Pobierz kalendarz (.ics)",
        "pl_tab_study": "🧠 Nauka",
        "study_desc": "Wklej notatki lub wgraj plik — wygeneruje interaktywne fiszki.",
        "study_up_lbl": "Materiał do nauki (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Lub wklej notatki",
        "study_run_btn": "🧠 Generuj fiszki",
        "study_spinner": "Tworzę fiszki...",
        "study_flip_btn": "👁️ Pokaż / Ukryj odpowiedź",
        "study_know_btn": "✅ Umiem",
        "study_again_btn": "🔁 Powtórz",
        "study_only_todo": "Tylko nieopanowane",
        "study_reset_btn": "🔄 Resetuj postęp",
        "study_all_done": "🎉 Opanowałeś wszystkie fiszki!",
        "pl_tab_decision": "⚖️ Decyzje",
        "dec_desc": "Porównaj opcje w macierzy ważonej oraz 3 scenariuszach.",
        "dec_problem_lbl": "Jaką decyzję podejmujesz?",
        "dec_options_lbl": "Opcje (przecinek lub nowa linia)",
        "dec_criteria_lbl": "Kluczowe kryteria (np. Cena, Jakość, Ryzyko)",
        "dec_run_btn": "⚖️ Oceń opcje",
        "dec_spinner": "Liczę punktację i scenariusze...",
        "pl_tab_reply": "✉️ Odpowiedzi",
        "rep_desc": "Wklej otrzymany e-mail, wiadomość lub zrzut ekranu — otrzymasz 3 gotowe odpowiedzi.",
        "rep_up_lbl": "Zrzut ekranu wiadomości (opcjonalnie)",
        "rep_ta_lbl": "Treść otrzymanej wiadomości",
        "rep_goal_lbl": "Cel odpowiedzi (opcjonalnie)",
        "rep_run_btn": "✉️ Przygotuj 3 odpowiedzi",
        "rep_spinner": "Przygotowuję 3 warianty...",
        "pl_tab_watch": "🌐 Monitor WWW",
        "watch_desc": "Śledź zmiany na wybranych stronach względem ostatnio zapisanej wersji.",
        "watch_name_lbl": "Nazwa monitoringu",
        "watch_url_lbl": "Publiczny URL (https://...)",
        "watch_add_btn": "Dodaj stronę",
        "watch_check_btn": "🔍 Sprawdź zmiany",
        "watch_spinner": "Pobieram stronę i porównuję różnice...",
        "watch_empty": "Brak obserwowanych stron.",
        "watch_init_snap": "Zapisano pierwszą migawkę.",
        "watch_no_diff": "Brak zmian od ostatniego sprawdzenia.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Ustaw kolory, ton i styl marki dla Studia i prezentacji.",
        "brand_enable_lbl": "Używaj Brand Kit w czacie i Studiu",
        "brand_name_lbl": "Nazwa marki",
        "brand_primary_lbl": "Kolor główny",
        "brand_accent_lbl": "Kolor akcentowy",
        "brand_tone_lbl": "Ton i styl",
        "brand_logo_lbl": "Logo/próbka do pobrania kolorów (opcjonalnie)",
        "brand_extract_btn": "🎨 Pobierz kolory i ton z obrazu",
        "nav_feedback": "💬 Opinia",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Opinia i zgłoszenie błędu",
        "fb_desc": "Znalazłeś problem lub masz pomysł? Napisz do nas na tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Kategoria",
        "fb_subj_lbl": "Temat",
        "fb_msg_lbl": "Szczegółowy opis",
        "fb_email_lbl": "Twój e-mail (opcjonalnie)",
        "fb_diag_chk": "Dołącz anonimową diagnostykę (model, język — bez czatów)",
        "fb_send_btn": "📨 Wyślij opinię",
        "fb_mailto_btn": "✉️ Otwórz e-mail do tomasgrno1@outlook.com",
        "fb_sent_ok": "Opinia wysłana na tomasgrno1@outlook.com!",
        "fb_mailto_note": "Jeśli automatyczny SMTP nie jest skonfigurowany, kliknij poniżej, aby otworzyć gotowy e-mail do tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Rozwiązywanie problemów",
        "help_desc": "Szybkie rozwiązania częstych problemów. Jeśli nie pomogą, napisz przez Opinię.",
        "help_go_fb": "💬 Nadal nie działa? Wyślij opinię na tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Szukaj wszędzie",
        "gsearch_ph": "Szukaj w czatach, zakładkach, pamięci, zadaniach...",
        "opt_prompt_btn": "✨ Ulepsz",
        "opt_prompt_ph": "Wpisz krótki szkic...",
        "opt_apply_btn": "🚀 Wyślij ulepszony prompt",
        "pii_toggle": "🛡️ Anonimizator",
        "pii_help": "Ukrywa e-maile, IBAN, telefony i klucze przed wysłaniem.",
        "ab_persona_b_lbl": "Persona B (pojedynek)",
        "timetravel_btn": "⏪ Tu",
        "export_html_snap": "🌐 Snapshot HTML",
        "pl_cat_auto": "⚡ Automatyzacja, Trening & Udostępnianie",
        "pl_tab_invoice": "🧾 Faktury & Oferty",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 Kloner UI",
        "pl_tab_career": "📄 CV & Kariera",
        "pl_tab_mindmap": "🎨 Mapa Myśli",
        "pl_tab_receipts": "🧾 Paragony → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Dekoder Wideo",
        "pl_tab_finlab": "🧮 Lab. Finansowe",
        "pl_tab_travel": "🌍 Podróże & Eventy",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Raport Tygodnia",
        "pl_tab_roleplay": "🎭 Trener Roleplay",
        "pl_tab_snapshot": "🌐 Snapshot HTML",
        "inv_run": "🧾 Generuj Fakturę PDF",
        "inv_dl": "⬇️ Pobierz PDF",
        "soc_run": "📱 Generuj Kampanię Social",
        "uic_run": "📸 Zbuduj Prototyp UI",
        "car_run": "📄 Analizuj CV i Ofertę",
        "mm_run": "🎨 Generuj Infografikę",
        "rec_run": "🧾 Eksportuj Paragony do Excela",
        "res_run": "🕵️ Uruchom Deep Research",
        "vid_run": "🎬 Dekoduj Wideo / Podcast",
        "fin_run": "🧮 Oblicz Scenariusz",
        "trv_run": "🌍 Zaplanuj Plan + .ics",
        "pip_run": "🔗 Uruchom Pipeline",
        "cr_run": "💻 Audyt Kodu i Bezpieczeństwa",
        "dig_run": "📊 Generuj Raport Tygodnia",
        "rp_run": "🎭 Wyślij Odpowiedź",
        "snap_dl": "⬇️ Pobierz Stronę .html",
        "pl_tab_podcast": "🎙️ AI Podcast",
        "pod_run": "🎙️ Generuj Podcast 2 głosy",
        "pl_tab_scam": "🔐 Detektor Oszustw",
        "scam_run": "🔐 Oceń ryzyko phishingu",
        "pl_tab_shop": "🛍️ Doradca Zakupów",
        "shop_run": "🛍️ Porównaj i wybierz",
        "pl_tab_legal": "🧾 Umowy & RODO",
        "leg_run": "🧾 Generuj dokument",
        "pl_tab_langsim": "🌍 Trener Języków",
        "ls_run": "🌍 Wyślij odpowiedź",
        "pl_tab_markets": "📈 Kursy & Krypto",
        "mkt_run": "📈 Pobierz kursy i oceń",
        "pl_tab_tax2026": "🧮 Podatki 2026",
        "tax_run": "🧮 Oblicz netto i porady",
        "pl_tab_academic": "🔬 PDF Naukowe",
        "aca_run": "🔬 Analizuj z numerami stron",
        "pl_tab_moodboard": "🖼️ Moodboard Studio",
        "mb_run": "🖼️ Generuj warianty",
        "pl_tab_games": "🎮 Gry & Quizy",
        "gam_run": "🎮 Stwórz grę HTML",
        "pl_tab_coldseq": "📧 Cold-Email Sekwencja",
        "csq_run": "📧 Stwórz kampanię 4 kroki",
        "studio_zip_dl": "📦 Pobierz Web (.zip)",
        "kg_title": "🗂️ Graf Wiedzy",
        "kg_desc": "Wizualna sieć łącząca wątki, pamięć, zakładki i zadania.",
        "slash_title": "⚡ Własne skróty Slash (/cmd)",
        "slash_add_btn": "Zapisz skrót",
        "pom_toggle": "🍅 Fokus",
        "pom_title": "🍅 Timer Pomodoro",
        "pl_tab_vidgen": "🎥 Studio Wideo AI",
        "vidgen_run": "🎥 Wygeneruj wideo",
        "vidgen_dl": "⬇️ Pobierz wideo (.mp4)",
        "tut_open_btn": "🎓 Uruchom samouczek (20 kart)",
        "tut_badge": "Przewodnik Vesper",
        "tut_prev": "← Wstecz",
        "tut_next": "Dalej →",
        "tut_finish": "✅ Zakończ i zacznij",
        "tut_skip": "Pomiń",
        "tut_tip_lbl": "💡 Wskazówka",
        "bv_title": "💻 Lokalny zapis w przeglądarce (Dysk Windows)",
        "bv_desc": "Automatycznie zapisuje wątki, pamięć i ustawienia w IndexedDB + localStorage na Twoim dysku. Historia odtworzy się sama po restarcie serwera.",
        "bv_toggle": "Automatycznie zapisuj czaty w przeglądarce (IndexedDB)",
        "bv_pull_btn": "🔄 Przywróć z przeglądarki",
        "bv_push_btn": "💾 Zapisz w przeglądarce teraz",
        "bv_clear_btn": "🧹 Wyczyść dane w przeglądarce",
        "bv_status_on": "Aktywne · Obszar '{ws}' jest stale zapisywany w pamięci przeglądarki.",
        "bv_status_off": "Wstrzymane · Automatyczny zapis w przeglądarce jest wyłączony.",
        "bv_restored_toast": "💾 Rozmowy zostały automatycznie przywrócone z pamięci przeglądarki.",
        "pl_tab_clipsolve": "📸 Schowek (Ctrl+V)",
        "pl_tab_factcheck": "🔍 Weryfikator faktów",
        "pl_tab_cvstudio": "📄 CV i List",
        "pl_tab_fridge": "🍽️ Lodówka i Zakupy",
        "pl_tab_autohome": "🚗 Auto i Dom",
        "pl_tab_audiolab": "🎵 Audio i Focus",
        "pl_tab_qrstudio": "📱 QR i Wizytówki",
        "pl_tab_habits": "📅 Nawyki",
        "wf_win_title": "📁 Zapisz do folderu Windows (Chrome / Edge)",
        "wf_win_desc": "Zapisuje wszystkie wątki jako czytelne pliki .md oraz kopię .json bezpośrednio w wybranym folderze na dysku.",
        "diff_dl_html": "⬇️ Pobierz kolorowy Diff (.html)",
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
        "studio_chart_tab": "Diagram",
        "studio_run_tab": "Python futtatás",
        "studio_run_btn": "▶ Kód futtatása",
        "studio_run_ok": "Kimenet",
        "studio_run_empty": "(A szkript konzol kimenet nélkül lefutott)",
        "chart_type_lbl": "Diagram típusa",
        "chart_x_lbl": "X tengely",
        "chart_y_lbl": "Y tengely",
        "chart_no_num": "A CSV nem tartalmaz numerikus oszlopot.",
        "mermaid_dl_svg": "Diagram letöltése (.svg)",
        "url_loaded_lbl": "Betöltött linkek",
        "tts_read_btn": "🔊 Felolvasás",
        "tts_spinner": "Hanganyag készítése...",
        "tts_err": "Nem sikerült a hanganyag létrehozása.",
        "user_edit_btn": "✏️ Szerkesztés",
        "user_resend_btn": "Újraküldés",
        "regen_btn": "🔄 Újragenerálás",
        "branch_btn": "🌿 Elágaztatás",
        "branch_suffix": "Ág",
        "ab_toggle": "⚖️ A/B összevetés",
        "ab_model_b_lbl": "B modell",
        "ab_choose_btn": "✅ Ezt választom",
        "ab_banner": "Válaszd ki a jobb választ az előzményekhez:",
        "pl_tab_templates": "📚 Sablonok",
        "pl_tab_workflows": "⛓️ Mini-munkafolyamatok",
        "wf_input_lbl": "Bemeneti szöveg / feladat",
        "wf_input_ph": "Add meg a témát vagy célt...",
        "wf_run_btn": "▶ Munkafolyamat indítása",
        "wf_running": "{step}/{total}. lépés fut...",
        "wf_new_title": "Egyéni láncolt munkafolyamat",
        "wf_name_lbl": "Munkafolyamat neve",
        "wf_steps_lbl": "Lépések (soronként egy)",
        "wf_add_btn": "Mentés",
        "incognito_btn": "🕵️ Inkognitó",
        "incognito_banner": "🕵️ Inkognitó mód — ez a beszélgetés nem mentődik az előzményekbe és nem használja a projektmemóriát.",
        "incognito_exit": "Kilépés inkognitóból",
        "pl_tab_diff": "🔍 Összehasonlító (Diff)",
        "diff_a_lbl": "A verzió (eredeti)",
        "diff_b_lbl": "B verzió (új)",
        "diff_upload_lbl": "Fájl feltöltése (opcionális)",
        "diff_stats": "+{added} hozzáadva · -{removed} törölve · {unchanged} változatlan",
        "diff_empty": "Illessz be vagy tölts fel két szöveget a különbségek megtekintéséhez.",
        "diff_ai_btn": "🤖 Eltérések és kockázatok elemzése",
        "diff_ai_spinner": "Eltérések elemzése...",
        "pl_tab_briefing": "☀️ Napi összefoglaló",
        "brief_desc": "Ments el követett témákat vagy nyilvános linkeket, és készíts friss összefoglalót egy kattintással.",
        "brief_topic_lbl": "Téma vagy kérdés",
        "brief_url_lbl": "Figyelt URL (opcionális)",
        "brief_add_btn": "Hozzáadás az összefoglalóhoz",
        "brief_run_btn": "☀️ Összefoglaló készítése",
        "brief_empty": "Még nincs mentett téma az összefoglalóhoz.",
        "analytics_title": "Modellek sebessége és használata",
        "analytics_empty": "Még nincs rögzített modellválasz.",
        "analytics_total": "Válaszok",
        "analytics_avg_lat": "Átlag idő",
        "analytics_fast_lat": "Leggyorsabb",
        "analytics_top_model": "Legtöbbet használt",
        "analytics_chart_cnt": "Válaszok száma modellenként",
        "analytics_chart_lat": "Átlagos válaszidő (mp) modellenként",
        "analytics_recent": "Legutóbbi kérések",
        "zip_summary_lbl": "ZIP archívum ({n} fájl)",
        "pl_tab_translate": "🌐 Fordító",
        "trans_desc": "Töltsön fel dokumentumot (.docx, .pdf, .md, .txt) vagy illesszen be szöveget — Vesper szerkezetmegőrzéssel fordít.",
        "trans_upload_lbl": "Fordítandó dokumentum (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Vagy illessze be a szöveget",
        "trans_target_lbl": "Célnyelv",
        "trans_note_lbl": "Stílus / szószedet (opcionális)",
        "trans_run_btn": "🌐 Teljes dokumentum fordítása",
        "trans_spinner": "Dokumentum fordítása szerkezetmegőrzéssel...",
        "trans_dl_md": "Letöltés (.md)",
        "trans_dl_docx": "Letöltés (.docx)",
        "custom_personas_title": "Egyéni AI szerepek",
        "persona_name_lbl": "Szerep neve (pl. Jogász, Könyvelő)",
        "persona_prompt_lbl": "Rendszerszabályok és válaszstílus",
        "persona_add_btn": "Szerep mentése",
        "bm_btn": "★ Mentés",
        "bm_saved_btn": "★ Mentve",
        "bookmarks_title": "Kedvenc válaszok (Könyvjelzők)",
        "bookmarks_empty": "Még nincs mentett válasz.",
        "todo_btn": "✅ Feladatok",
        "todo_title": "Teendőlista",
        "todo_add_ph": "Új feladat hozzáadása...",
        "todo_clear_done": "Készek törlése",
        "pl_tab_audit": "📑 Szerződésaudit",
        "audit_doc_desc": "Töltsön fel szerződést vagy számlát — Vesper kinyeri az összegeket, határidőket és kockázatokat Excel exporttal.",
        "audit_doc_up_lbl": "Szerződés vagy számla (.pdf, .docx, .txt, kép)",
        "audit_doc_ta_lbl": "Vagy illessze be a dokumentum szövegét",
        "audit_doc_run_btn": "📑 Kockázat- és határidő-audit",
        "audit_doc_spinner": "Kockázatok, összegek és határidők ellenőrzése...",
        "audit_doc_dl_xlsx": "Táblázat (.xlsx)",
        "hero_sugg_1": "💻 UI tervezés",
        "hero_sugg_1_prompt": "/ui Tervezz modern reszponzív pénzügyi KPI irányítópultot tiszta HTML/CSS kódban.",
        "hero_sugg_2": "📊 2026 trendek",
        "hero_sugg_2_prompt": "Készíts összefoglalót a 2026-os év 5 fő technológiai trendjéről összehasonlító táblázattal.",
        "hero_sugg_3": "🐍 Python szkript",
        "hero_sugg_3_prompt": "/kod Írj tiszta Python szkriptet CSV riportok automatikus összegzéséhez.",
        "hero_sugg_4": "☀️ Webes hírek",
        "hero_sugg_4_prompt": "Keress rá és foglald össze az elmúlt 24 óra legfontosabb AI és gazdasági híreit forrásokkal.",
        "pl_cat_create": "✨ Promptok & Alkotás",
        "pl_cat_docs": "📊 Dokumentumok, Adatok & Web",
        "pl_cat_strategy": "🧠 Stratégia, Tervek & Tanulás",
        "pl_tab_slides": "🎞️ Prezentációk",
        "slides_desc": "Add meg a témát — a Vesper előadói jegyzetekkel és .pptx exporttal készít prezentációt.",
        "slides_topic_lbl": "Téma vagy forrásszöveg",
        "slides_count_lbl": "Diák száma",
        "slides_run_btn": "🎞️ Prezentáció készítése",
        "slides_spinner": "Diák és jegyzetek készítése...",
        "slides_dl_pptx": "Letöltés (.pptx)",
        "slides_notes_lbl": "Előadói jegyzetek",
        "pl_tab_meeting": "🎙️ Megbeszélések",
        "meet_desc": "Tölts fel hangot (.mp3, .wav, .m4a) vagy rögzíts — átirat, döntések, feladatok és follow-up e-mail.",
        "meet_up_lbl": "Megbeszélés hangfájlja",
        "meet_mic_lbl": "Vagy rögzíts mikrofonnal",
        "meet_run_btn": "🎙️ Megbeszélés elemzése",
        "meet_spinner": "Hang átírása és feladatok kinyerése...",
        "meet_push_todo_btn": "✅ Feladatok hozzáadása a chathez",
        "meet_pushed_ok": "Feladatok hozzáadva az aktív chat listájához.",
        "pl_tab_bi": "📊 Excel/CSV Elemzés",
        "bi_desc": "Tölts fel .csv vagy .xlsx táblázatot — statisztikák, grafikonok és kérdések.",
        "bi_up_lbl": "Adattábla (.csv, .xlsx)",
        "bi_q_lbl": "Kérdés az adatokhoz",
        "bi_run_btn": "📊 Adatok elemzése",
        "bi_spinner": "Oszlopok és anomáliák elemzése...",
        "bi_rows_lbl": "Sorok",
        "bi_cols_lbl": "Oszlopok",
        "bi_miss_lbl": "Hiányzó",
        "pl_tab_roundtable": "🗣️ AI Kerekasztal",
        "rt_desc": "Válassz 2–4 szakértőt — több nézőpontból vitatják meg az ötleted és tervet készítenek.",
        "rt_personas_lbl": "Résztvevők (2–4 szerep)",
        "rt_topic_lbl": "Téma vagy kihívás",
        "rt_run_btn": "🗣️ Kerekasztal indítása",
        "rt_spinner": "A szakértők vitáznak...",
        "rt_send_chat_btn": "💬 Átvitel új csevegésbe",
        "pl_tab_planner": "📅 Tervező (.ics)",
        "plan_desc": "Adj meg célt és kezdési dátumot — mérföldkövek, Gantt-diagram és .ics naptárfájl.",
        "plan_goal_lbl": "Projekt célja",
        "plan_start_lbl": "Kezdés dátuma",
        "plan_weeks_lbl": "Időtartam (hét)",
        "plan_run_btn": "📅 Ütemterv készítése",
        "plan_spinner": "Fázisok és dátumok tervezése...",
        "plan_dl_ics": "Naptár letöltése (.ics)",
        "pl_tab_study": "🧠 Tanulás",
        "study_desc": "Illessz be jegyzetet vagy tölts fel anyagot — interaktív tanulókártyák.",
        "study_up_lbl": "Tananyag (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Vagy illeszd be a jegyzetet",
        "study_run_btn": "🧠 Kártyák generálása",
        "study_spinner": "Tanulókártyák készítése...",
        "study_flip_btn": "👁️ Válasz mutatása / elrejtése",
        "study_know_btn": "✅ Tudom",
        "study_again_btn": "🔁 Gyakorlás",
        "study_only_todo": "Csak a még nem tudottak",
        "study_reset_btn": "🔄 Haladás törlése",
        "study_all_done": "🎉 Minden kártyát megtanultál!",
        "pl_tab_decision": "⚖️ Döntési Labor",
        "dec_desc": "Opciók összehasonlítása súlyozott mátrixszal és 3 forgatókönyvvel.",
        "dec_problem_lbl": "Milyen döntés előtt állsz?",
        "dec_options_lbl": "Opciók (vesszővel vagy soronként)",
        "dec_criteria_lbl": "Fő szempontok (pl. Ár, Minőség, Kockázat)",
        "dec_run_btn": "⚖️ Opciók értékelése",
        "dec_spinner": "Pontozás és forgatókönyvek számítása...",
        "pl_tab_reply": "✉️ Válaszíró",
        "rep_desc": "Illessz be üzenetet vagy képernyőképet — 3 kész válasz különböző hangnemben.",
        "rep_up_lbl": "Üzenet képernyőképe (opcionális)",
        "rep_ta_lbl": "Beérkezett e-mail / üzenet",
        "rep_goal_lbl": "Elérendő cél (opcionális)",
        "rep_run_btn": "✉️ 3 válasz készítése",
        "rep_spinner": "3 válaszváltozat készítése...",
        "pl_tab_watch": "🌐 Webfigyelő",
        "watch_desc": "Oldalak változásainak figyelése a legutóbbi mentett állapothoz képest.",
        "watch_name_lbl": "Figyelés neve",
        "watch_url_lbl": "Nyilvános URL (https://...)",
        "watch_add_btn": "Oldal hozzáadása",
        "watch_check_btn": "🔍 Változások ellenőrzése",
        "watch_spinner": "Oldal letöltése és összehasonlítása...",
        "watch_empty": "Nincs figyelt oldal.",
        "watch_init_snap": "Első pillanatkép elmentve.",
        "watch_no_diff": "Nincs változás az utolsó ellenőrzés óta.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Állítsd be a márka színeit és stílusát a Stúdióhoz és prezentációkhoz.",
        "brand_enable_lbl": "Brand Kit használata válaszokban és Stúdióban",
        "brand_name_lbl": "Márkanév",
        "brand_primary_lbl": "Elsődleges szín",
        "brand_accent_lbl": "Kiemelő szín",
        "brand_tone_lbl": "Hangnem és stílus",
        "brand_logo_lbl": "Logó feltöltése színkinyeréshez (opcionális)",
        "brand_extract_btn": "🎨 Színek és stílus kinyerése képből",
        "nav_feedback": "💬 Visszajelzés",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Visszajelzés és hibajelentés",
        "fb_desc": "Hibát találtál vagy ötleted van? Írj közvetlenül ide: tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Kategória",
        "fb_subj_lbl": "Tárgy",
        "fb_msg_lbl": "Részletes leírás",
        "fb_email_lbl": "E-mail címed (opcionális)",
        "fb_diag_chk": "Anonim diagnosztika csatolása (modell, nyelv — csevegés nélkül)",
        "fb_send_btn": "📨 Visszajelzés küldése",
        "fb_mailto_btn": "✉️ E-mail megnyitása: tomasgrno1@outlook.com",
        "fb_sent_ok": "Visszajelzés elküldve: tomasgrno1@outlook.com!",
        "fb_mailto_note": "Ha nincs SMTP beállítva, kattints alább a tomasgrno1@outlook.com címre előre kitöltött e-mailhez.",
        "help_title": "❓ Get Help — Hibaelhárítás",
        "help_desc": "Gyors megoldások gyakori gondokra. Ha továbbra sem működik, írj a Visszajelzés menüben.",
        "help_go_fb": "💬 Mégsem jó? Visszajelzés küldése (tomasgrno1@outlook.com)",
        "gsearch_lbl": "🔍 Keresés mindenhol",
        "gsearch_ph": "Keresés csevegésekben, könyvjelzőkben, memóriában...",
        "opt_prompt_btn": "✨ Finomítás",
        "opt_prompt_ph": "Írj egy rövid vázlatot...",
        "opt_apply_btn": "🚀 Finomított prompt küldése",
        "pii_toggle": "🛡️ Adatvédelem",
        "pii_help": "Elküldés előtt elrejti az e-mail, IBAN, telefon és kulcs adatokat.",
        "ab_persona_b_lbl": "Persona B (párbaj)",
        "timetravel_btn": "⏪ Ide",
        "export_html_snap": "🌐 HTML Pillanatkép",
        "pl_cat_auto": "⚡ Automatizálás, Tréning & Megosztás",
        "pl_tab_invoice": "🧾 Számlák & Ajánlatok",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 UI Klónozó",
        "pl_tab_career": "📄 CV & Karrier",
        "pl_tab_mindmap": "🎨 Gondolattérkép",
        "pl_tab_receipts": "🧾 Nyugták → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Videó Dekóder",
        "pl_tab_finlab": "🧮 Pénzügyi Labor",
        "pl_tab_travel": "🌍 Utazás & Esemény",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Heti Összegző",
        "pl_tab_roleplay": "🎭 Szerepjáték Tréner",
        "pl_tab_snapshot": "🌐 HTML Pillanatkép",
        "inv_run": "🧾 PDF Számla készítése",
        "inv_dl": "⬇️ PDF letöltése",
        "soc_run": "📱 Social kampány készítése",
        "uic_run": "📸 UI prototípus építése",
        "car_run": "📄 CV & Állás elemzése",
        "mm_run": "🎨 Infografika készítése",
        "rec_run": "🧾 Nyugták Excelbe",
        "res_run": "🕵️ Deep Research indítása",
        "vid_run": "🎬 Videó / Podcast dekódolása",
        "fin_run": "🧮 Számítás & Stratégia",
        "trv_run": "🌍 Útiterv + .ics",
        "pip_run": "🔗 Folyamat futtatása",
        "cr_run": "💻 Kód & Biztonsági Audit",
        "dig_run": "📊 Heti összesítő készítése",
        "rp_run": "🎭 Válasz küldése",
        "snap_dl": "⬇️ Megosztható .html letöltése",
        "pl_tab_podcast": "🎙️ AI Podcast",
        "pod_run": "🎙️ Kéthangú Podcast",
        "pl_tab_scam": "🔐 Csalás-detektor",
        "scam_run": "🔐 Kockázat elemzése",
        "pl_tab_shop": "🛍️ Vásárlási tanácsadó",
        "shop_run": "🛍️ Összehasonlítás",
        "pl_tab_legal": "🧾 Szerződés & GDPR",
        "leg_run": "🧾 Dokumentum készítése",
        "pl_tab_langsim": "🌍 Nyelvgyakorló",
        "ls_run": "🌍 Válasz küldése",
        "pl_tab_markets": "📈 Árfolyam & Kriptó",
        "mkt_run": "📈 Árfolyamok & elemzés",
        "pl_tab_tax2026": "🧮 Adó kalkulátor 2026",
        "tax_run": "🧮 Nettó & tippek számítása",
        "pl_tab_academic": "🔬 Tudományos PDF",
        "aca_run": "🔬 Oldalszámos hivatkozás",
        "pl_tab_moodboard": "🖼️ Moodboard Stúdió",
        "mb_run": "🖼️ Változatok generálása",
        "pl_tab_games": "🎮 Játék & Kvíz",
        "gam_run": "🎮 Játszható HTML játék",
        "pl_tab_coldseq": "📧 Cold-Email sorozat",
        "csq_run": "📧 4 lépéses kampány",
        "studio_zip_dl": "📦 Web letöltés (.zip)",
        "kg_title": "🗂️ Tudásgráf",
        "kg_desc": "Vizuális hálózat a szálak, szabályok, könyvjelzők és feladatok között.",
        "slash_title": "⚡ Egyéni Slash parancsok",
        "slash_add_btn": "Parancs mentése",
        "pom_toggle": "🍅 Fókusz",
        "pom_title": "🍅 Pomodoro időzítő",
        "pl_tab_vidgen": "🎥 AI Videó Stúdió",
        "vidgen_run": "🎥 Videó generálása",
        "vidgen_dl": "⬇️ Videó letöltése (.mp4)",
        "tut_open_btn": "🎓 Bemutató indítása (20 kártya)",
        "tut_badge": "Vesper útmutató",
        "tut_prev": "← Vissza",
        "tut_next": "Tovább →",
        "tut_finish": "✅ Befejezés",
        "tut_skip": "Kihagyás",
        "tut_tip_lbl": "💡 Tipp kipróbálásra",
        "bv_title": "💻 Helyi böngésző tárolás (Windows lemez)",
        "bv_desc": "Automatikusan menti a szálakat, memóriát és beállításokat az IndexedDB + localStorage tárolóba a lemezen. Szerver-újraindítás után automatikusan visszaáll.",
        "bv_toggle": "Beszélgetések automatikus mentése a böngészőbe (IndexedDB)",
        "bv_pull_btn": "🔄 Visszaállítás böngészőből",
        "bv_push_btn": "💾 Mentés a böngészőbe most",
        "bv_clear_btn": "🧹 Böngésző tár törlése",
        "bv_status_on": "Aktív · A(z) '{ws}' munkaterület folyamatosan mentésre kerül a böngészőbe.",
        "bv_status_off": "Szüneteltetve · Az automatikus böngésző-mentés ki van kapcsolva.",
        "bv_restored_toast": "💾 A beszélgetések automatikusan visszaálltak a böngésző tárolójából.",
        "pl_tab_clipsolve": "📸 Vágólap-megoldó",
        "pl_tab_factcheck": "🔍 Tényellenőrző",
        "pl_tab_cvstudio": "📄 Önéletrajz Stúdió",
        "pl_tab_fridge": "🍽️ Hűtő & Bevásárlás",
        "pl_tab_autohome": "🚗 Autó & Otthon",
        "pl_tab_audiolab": "🎵 Hang & Fókusz",
        "pl_tab_qrstudio": "📱 QR & Névjegy",
        "pl_tab_habits": "📅 Szokásnapló",
        "wf_win_title": "📁 Mentés Windows mappába (Chrome / Edge)",
        "wf_win_desc": "Minden szálat olvasható .md fájlként és .json mentésként közvetlenül a kiválasztott mappába ír a lemezen.",
        "diff_dl_html": "⬇️ Színes Diff (.html) letöltése",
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
        "studio_chart_tab": "Grafico",
        "studio_run_tab": "Esegui Python",
        "studio_run_btn": "▶ Esegui codice",
        "studio_run_ok": "Output esecuzione",
        "studio_run_empty": "(Script completato senza output in console)",
        "chart_type_lbl": "Tipo grafico",
        "chart_x_lbl": "Asse X",
        "chart_y_lbl": "Asse Y",
        "chart_no_num": "Il CSV non contiene colonne numeriche.",
        "mermaid_dl_svg": "Scarica diagramma (.svg)",
        "url_loaded_lbl": "Link caricati",
        "tts_read_btn": "🔊 Ascolta",
        "tts_spinner": "Generazione audio...",
        "tts_err": "Impossibile generare l'audio.",
        "user_edit_btn": "✏️ Modifica",
        "user_resend_btn": "Reinvia",
        "regen_btn": "🔄 Rigenera",
        "branch_btn": "🌿 Dirama",
        "branch_suffix": "Ramo",
        "ab_toggle": "⚖️ Confronta A/B",
        "ab_model_b_lbl": "Modello B",
        "ab_choose_btn": "✅ Scegli questa risposta",
        "ab_banner": "Scegli la risposta migliore da mantenere nella chat:",
        "pl_tab_templates": "📚 Modelli",
        "pl_tab_workflows": "⛓️ Mini-Workflow",
        "wf_input_lbl": "Testo o attività iniziale",
        "wf_input_ph": "Inserisci argomento, note o obiettivo...",
        "wf_run_btn": "▶ Avvia workflow",
        "wf_running": "Esecuzione passo {step}/{total}...",
        "wf_new_title": "Crea workflow personalizzato",
        "wf_name_lbl": "Nome workflow",
        "wf_steps_lbl": "Passaggi (uno per riga)",
        "wf_add_btn": "Salva workflow",
        "incognito_btn": "🕵️ Incognito",
        "incognito_banner": "🕵️ Modalità incognito — questa chat non viene salvata nella cronologia e non usa la memoria progetto.",
        "incognito_exit": "Esci da incognito",
        "pl_tab_diff": "🔍 Confronta (Diff)",
        "diff_a_lbl": "Versione A (originale)",
        "diff_b_lbl": "Versione B (nuova)",
        "diff_upload_lbl": "Carica file (opzionale)",
        "diff_stats": "+{added} aggiunte · -{removed} rimosse · {unchanged} invariate",
        "diff_empty": "Incolla o carica entrambe le versioni per vedere le differenze.",
        "diff_ai_btn": "🤖 Analizza differenze e rischi",
        "diff_ai_spinner": "Analisi delle differenze in corso...",
        "pl_tab_briefing": "☀️ Briefing quotidiano",
        "brief_desc": "Salva argomenti o URL pubblici e genera un riepilogo aggiornato in un clic.",
        "brief_topic_lbl": "Argomento o domanda",
        "brief_url_lbl": "URL da seguire (opzionale)",
        "brief_add_btn": "Aggiungi al briefing",
        "brief_run_btn": "☀️ Genera briefing ora",
        "brief_empty": "Nessun elemento salvato per il briefing.",
        "analytics_title": "Velocità e utilizzo dei modelli",
        "analytics_empty": "Nessuna risposta registrata finora.",
        "analytics_total": "Risposte",
        "analytics_avg_lat": "Latenza media",
        "analytics_fast_lat": "Più veloce",
        "analytics_top_model": "Più usato",
        "analytics_chart_cnt": "Risposte per modello",
        "analytics_chart_lat": "Latenza media (s) per modello",
        "analytics_recent": "Richieste recenti",
        "zip_summary_lbl": "Archivio ZIP ({n} file)",
        "pl_tab_translate": "🌐 Traduttore",
        "trans_desc": "Carica un documento (.docx, .pdf, .md, .txt) o incolla testo — Vesper traduce preservando titoli e tabelle.",
        "trans_upload_lbl": "Documento da tradurre (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Oppure incolla il testo",
        "trans_target_lbl": "Lingua di destinazione",
        "trans_note_lbl": "Stile / glossario (opzionale)",
        "trans_run_btn": "🌐 Traduci intero documento",
        "trans_spinner": "Traduzione strutturata del documento...",
        "trans_dl_md": "Scarica (.md)",
        "trans_dl_docx": "Scarica (.docx)",
        "custom_personas_title": "Ruoli IA personalizzati",
        "persona_name_lbl": "Nome ruolo (es. Avvocato, CFO)",
        "persona_prompt_lbl": "Regole di sistema e stile",
        "persona_add_btn": "Salva ruolo",
        "bm_btn": "★ Salva",
        "bm_saved_btn": "★ Salvato",
        "bookmarks_title": "Risposte preferite",
        "bookmarks_empty": "Nessuna risposta salvata finora.",
        "todo_btn": "✅ Attività",
        "todo_title": "Lista azioni",
        "todo_add_ph": "Aggiungi attività...",
        "todo_clear_done": "Rimuovi completate",
        "pl_tab_audit": "📑 Audit contratti",
        "audit_doc_desc": "Carica contratto o fattura — Vesper estrae importi, scadenze e rischi in tabella esportabile in Excel.",
        "audit_doc_up_lbl": "Contratto o fattura (.pdf, .docx, .txt, immagine)",
        "audit_doc_ta_lbl": "Oppure incolla testo documento",
        "audit_doc_run_btn": "📑 Avvia audit rischi e scadenze",
        "audit_doc_spinner": "Verifica clausole, importi e scadenze...",
        "audit_doc_dl_xlsx": "Scarica tabella (.xlsx)",
        "hero_sugg_1": "💻 Crea UI",
        "hero_sugg_1_prompt": "/ui Progetta una dashboard KPI finanziaria moderna e responsive in HTML/CSS pulito.",
        "hero_sugg_2": "📊 Trend 2026",
        "hero_sugg_2_prompt": "Prepara una panoramica sui 5 principali trend tech 2026 con tabella comparativa.",
        "hero_sugg_3": "🐍 Script Python",
        "hero_sugg_3_prompt": "/kod Scrivi uno script Python pulito per riassumere automaticamente report CSV.",
        "hero_sugg_4": "☀️ Notizie Web",
        "hero_sugg_4_prompt": "Cerca e riassumi le notizie IA ed economiche più importanti delle ultime 24 ore con fonti.",
        "pl_cat_create": "✨ Prompt e Creazione",
        "pl_cat_docs": "📊 Documenti, Dati e Web",
        "pl_cat_strategy": "🧠 Strategia, Piani e Studio",
        "pl_tab_slides": "🎞️ Presentazioni",
        "slides_desc": "Inserisci tema o appunti — Vesper crea slide con note del relatore ed export .pptx.",
        "slides_topic_lbl": "Tema o testo sorgente",
        "slides_count_lbl": "Numero di slide",
        "slides_run_btn": "🎞️ Crea presentazione",
        "slides_spinner": "Creazione slide e note...",
        "slides_dl_pptx": "Scarica (.pptx)",
        "slides_notes_lbl": "Note del relatore",
        "pl_tab_meeting": "🎙️ Riunioni",
        "meet_desc": "Carica audio (.mp3, .wav, .m4a) o registra — trascrizione, decisioni, attività ed e-mail.",
        "meet_up_lbl": "File audio riunione",
        "meet_mic_lbl": "Oppure registra dal microfono",
        "meet_run_btn": "🎙️ Analizza riunione",
        "meet_spinner": "Trascrizione ed estrazione attività...",
        "meet_push_todo_btn": "✅ Aggiungi attività alla chat attiva",
        "meet_pushed_ok": "Attività aggiunte alla checklist della chat attiva.",
        "pl_tab_bi": "📊 Analisi Excel/CSV",
        "bi_desc": "Carica .csv o .xlsx — statistiche, grafici e domande in linguaggio naturale.",
        "bi_up_lbl": "Tabella dati (.csv, .xlsx)",
        "bi_q_lbl": "Domanda sui dati",
        "bi_run_btn": "📊 Analizza dati",
        "bi_spinner": "Analisi colonne e anomalie...",
        "bi_rows_lbl": "Righe",
        "bi_cols_lbl": "Colonne",
        "bi_miss_lbl": "Mancanti",
        "pl_tab_roundtable": "🗣️ Tavola Rotonda IA",
        "rt_desc": "Scegli 2–4 esperti — discutono l'idea da più prospettive e creano un piano.",
        "rt_personas_lbl": "Partecipanti (2–4 ruoli)",
        "rt_topic_lbl": "Tema o sfida",
        "rt_run_btn": "🗣️ Avvia Tavola Rotonda",
        "rt_spinner": "Gli esperti stanno discutendo...",
        "rt_send_chat_btn": "💬 Porta riepilogo in nuova chat",
        "pl_tab_planner": "📅 Pianificatore (.ics)",
        "plan_desc": "Inserisci obiettivo e data di inizio — milestone, Gantt e file calendario .ics.",
        "plan_goal_lbl": "Obiettivo del progetto",
        "plan_start_lbl": "Data di inizio",
        "plan_weeks_lbl": "Durata (settimane)",
        "plan_run_btn": "📅 Crea roadmap",
        "plan_spinner": "Pianificazione fasi e date...",
        "plan_dl_ics": "Scarica calendario (.ics)",
        "pl_tab_study": "🧠 Studio",
        "study_desc": "Incolla appunti o carica un file — crea flashcard interattive.",
        "study_up_lbl": "Materiale di studio (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Oppure incolla appunti",
        "study_run_btn": "🧠 Genera flashcard",
        "study_spinner": "Generazione flashcard...",
        "study_flip_btn": "👁️ Mostra / Nascondi risposta",
        "study_know_btn": "✅ Lo so",
        "study_again_btn": "🔁 Ripassa",
        "study_only_todo": "Solo non padroneggiate",
        "study_reset_btn": "🔄 Reimposta progresso",
        "study_all_done": "🎉 Hai padroneggiato tutte le schede!",
        "pl_tab_decision": "⚖️ Lab Decisioni",
        "dec_desc": "Confronta opzioni con matrice ponderata e 3 scenari.",
        "dec_problem_lbl": "Quale decisione devi prendere?",
        "dec_options_lbl": "Opzioni (virgola o riga nuova)",
        "dec_criteria_lbl": "Criteri chiave (es. Prezzo, Qualità, Rischio)",
        "dec_run_btn": "⚖️ Valuta opzioni",
        "dec_spinner": "Calcolo punteggi e scenari...",
        "pl_tab_reply": "✉️ Risposte",
        "rep_desc": "Incolla e-mail, messaggio o screenshot — ottieni 3 risposte pronte in toni diversi.",
        "rep_up_lbl": "Screenshot messaggio (opzionale)",
        "rep_ta_lbl": "Testo ricevuto",
        "rep_goal_lbl": "Obiettivo desiderato (opzionale)",
        "rep_run_btn": "✉️ Prepara 3 risposte",
        "rep_spinner": "Preparazione di 3 varianti...",
        "pl_tab_watch": "🌐 Monitor Web",
        "watch_desc": "Controlla le modifiche sulle pagine pubbliche rispetto all'ultimo snapshot salvato.",
        "watch_name_lbl": "Nome monitor",
        "watch_url_lbl": "URL pubblico (https://...)",
        "watch_add_btn": "Aggiungi pagina",
        "watch_check_btn": "🔍 Controlla modifiche",
        "watch_spinner": "Scaricamento e confronto...",
        "watch_empty": "Nessuna pagina monitorata.",
        "watch_init_snap": "Primo snapshot salvato.",
        "watch_no_diff": "Nessuna modifica dall'ultimo controllo.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Configura colori, tono e stile del brand per Studio e presentazioni.",
        "brand_enable_lbl": "Usa Brand Kit nelle risposte e Studio",
        "brand_name_lbl": "Nome del brand",
        "brand_primary_lbl": "Colore primario",
        "brand_accent_lbl": "Colore accento",
        "brand_tone_lbl": "Tono e stile",
        "brand_logo_lbl": "Carica logo/campione per estrarre colori (opzionale)",
        "brand_extract_btn": "🎨 Estrai colori e tono dall'immagine",
        "nav_feedback": "💬 Feedback",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Feedback e segnalazioni",
        "fb_desc": "Hai trovato un errore o hai un'idea? Scrivici a tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Categoria",
        "fb_subj_lbl": "Oggetto",
        "fb_msg_lbl": "Descrizione dettagliata",
        "fb_email_lbl": "La tua email (opzionale)",
        "fb_diag_chk": "Allega diagnostica anonima (modello, lingua — senza chat)",
        "fb_send_btn": "📨 Invia Feedback",
        "fb_mailto_btn": "✉️ Apri email per tomasgrno1@outlook.com",
        "fb_sent_ok": "Feedback inviato a tomasgrno1@outlook.com!",
        "fb_mailto_note": "Se SMTP non è configurato, clicca sotto per aprire un'email precompilata per tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Risoluzione problemi",
        "help_desc": "Soluzioni rapide per i problemi comuni. Se persiste, scrivici nel Feedback.",
        "help_go_fb": "💬 Non funziona ancora? Invia feedback a tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Cerca ovunque",
        "gsearch_ph": "Cerca in chat, preferiti, memoria, attività...",
        "opt_prompt_btn": "✨ Ottimizza",
        "opt_prompt_ph": "Scrivi una breve bozza...",
        "opt_apply_btn": "🚀 Invia prompt ottimizzato",
        "pii_toggle": "🛡️ Scudo Privacy",
        "pii_help": "Maschera email, IBAN, telefoni e chiavi prima dell'invio.",
        "ab_persona_b_lbl": "Persona B (duello)",
        "timetravel_btn": "⏪ Qui",
        "export_html_snap": "🌐 Snapshot HTML",
        "pl_cat_auto": "⚡ Automazione, Training & Condivisione",
        "pl_tab_invoice": "🧾 Fatture & Preventivi",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 UI Cloner",
        "pl_tab_career": "📄 CV & Carriera",
        "pl_tab_mindmap": "🎨 Mind-Map & Info",
        "pl_tab_receipts": "🧾 Ricevute → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Decoder Video",
        "pl_tab_finlab": "🧮 Lab. Finanziario",
        "pl_tab_travel": "🌍 Viaggi & Eventi",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Digest Settimanale",
        "pl_tab_roleplay": "🎭 Coach Roleplay",
        "pl_tab_snapshot": "🌐 Snapshot HTML",
        "inv_run": "🧾 Crea Fattura PDF",
        "inv_dl": "⬇️ Scarica PDF",
        "soc_run": "📱 Genera Campagna Social",
        "uic_run": "📸 Crea Prototipo UI",
        "car_run": "📄 Analizza CV & Offerta",
        "mm_run": "🎨 Crea Infografica / Mappa",
        "rec_run": "🧾 Estrai Ricevute in Excel",
        "res_run": "🕵️ Avvia Deep Research",
        "vid_run": "🎬 Decodifica Video / Podcast",
        "fin_run": "🧮 Calcola Scenario",
        "trv_run": "🌍 Pianifica Itinerario + .ics",
        "pip_run": "🔗 Esegui Pipeline",
        "cr_run": "💻 Audit Codice & Sicurezza",
        "dig_run": "📊 Genera Digest Settimanale",
        "rp_run": "🎭 Invia Risposta",
        "snap_dl": "⬇️ Scarica Pagina .html",
        "pl_tab_podcast": "🎙️ Podcast IA",
        "pod_run": "🎙️ Genera Podcast duale",
        "pl_tab_scam": "🔐 Anti-Truffa",
        "scam_run": "🔐 Analizza rischio phishing",
        "pl_tab_shop": "🛍️ Guida Acquisti",
        "shop_run": "🛍️ Confronta e scegli",
        "pl_tab_legal": "🧾 Contratti & GDPR",
        "leg_run": "🧾 Genera documento",
        "pl_tab_langsim": "🌍 Coach Lingue",
        "ls_run": "🌍 Invia risposta",
        "pl_tab_markets": "📈 Valute & Crypto",
        "mkt_run": "📈 Carica tassi & analizza",
        "pl_tab_tax2026": "🧮 Fiscale 2026",
        "tax_run": "🧮 Calcola netto & consigli",
        "pl_tab_academic": "🔬 PDF Accademico",
        "aca_run": "🔬 Cita per numero pagina",
        "pl_tab_moodboard": "🖼️ Moodboard Studio",
        "mb_run": "🖼️ Genera varianti",
        "pl_tab_games": "🎮 Giochi & Quiz",
        "gam_run": "🎮 Crea gioco HTML",
        "pl_tab_coldseq": "📧 Sequenza Cold-Email",
        "csq_run": "📧 Crea sequenza 4 step",
        "studio_zip_dl": "📦 Scarica Web (.zip)",
        "kg_title": "🗂️ Knowledge Graph",
        "kg_desc": "Rete visiva tra chat, memoria, preferiti e attività.",
        "slash_title": "⚡ Comandi Slash (/cmd)",
        "slash_add_btn": "Salva comando",
        "pom_toggle": "🍅 Focus",
        "pom_title": "🍅 Timer Pomodoro",
        "pl_tab_vidgen": "🎥 Studio Video IA",
        "vidgen_run": "🎥 Genera video",
        "vidgen_dl": "⬇️ Scarica video (.mp4)",
        "tut_open_btn": "🎓 Avvia tutorial (20 schede)",
        "tut_badge": "Guida Vesper",
        "tut_prev": "← Indietro",
        "tut_next": "Avanti →",
        "tut_finish": "✅ Fine e inizia",
        "tut_skip": "Salta",
        "tut_tip_lbl": "💡 Consiglio pratico",
        "bv_title": "💻 Archiviazione locale browser (Disco Windows)",
        "bv_desc": "Salva automaticamente chat, memoria e impostazioni in IndexedDB + localStorage sul tuo disco. Le conversazioni si ripristinano da sole dopo un riavvio.",
        "bv_toggle": "Salva automaticamente le chat nel browser (IndexedDB)",
        "bv_pull_btn": "🔄 Ripristina dal browser",
        "bv_push_btn": "💾 Sincronizza ora nel browser",
        "bv_clear_btn": "🧹 Svuota dati nel browser",
        "bv_status_on": "Attivo · Lo spazio '{ws}' viene salvato continuamente nel browser su disco.",
        "bv_status_off": "In pausa · La sincronizzazione automatica nel browser è disattivata.",
        "bv_restored_toast": "💾 Le conversazioni sono state ripristinate automaticamente dal browser.",
        "pl_tab_clipsolve": "📸 Appunti (Ctrl+V)",
        "pl_tab_factcheck": "🔍 Fact-Checker",
        "pl_tab_cvstudio": "📄 CV & Lettera",
        "pl_tab_fridge": "🍽️ Frigo & Spesa",
        "pl_tab_autohome": "🚗 Auto & Casa",
        "pl_tab_audiolab": "🎵 Audio & Focus",
        "pl_tab_qrstudio": "📱 QR & Biglietti",
        "pl_tab_habits": "📅 Abitudini",
        "wf_win_title": "📁 Specchio su cartella locale (Chrome / Edge)",
        "wf_win_desc": "Salva tutte le chat in file .md leggibili e backup .json direttamente in una cartella sul tuo disco.",
        "diff_dl_html": "⬇️ Scarica Diff (.html)",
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
        "studio_chart_tab": "Графік",
        "studio_run_tab": "Запустити Python",
        "studio_run_btn": "▶ Виконати код",
        "studio_run_ok": "Результат виконання",
        "studio_run_empty": "(Скрипт завершився без виводу в консоль)",
        "chart_type_lbl": "Тип графіка",
        "chart_x_lbl": "Вісь X",
        "chart_y_lbl": "Вісь Y",
        "chart_no_num": "CSV не містить числових стовпців.",
        "mermaid_dl_svg": "Завантажити діаграму (.svg)",
        "url_loaded_lbl": "Завантажені посилання",
        "tts_read_btn": "🔊 Прочитати",
        "tts_spinner": "Готую озвучку...",
        "tts_err": "Не вдалося створити озвучку.",
        "user_edit_btn": "✏️ Редагувати",
        "user_resend_btn": "Надіслати знову",
        "regen_btn": "🔄 Спробувати ще",
        "branch_btn": "🌿 Відгалузити",
        "branch_suffix": "Гілка",
        "ab_toggle": "⚖️ Порівняти A/B",
        "ab_model_b_lbl": "Модель B",
        "ab_choose_btn": "✅ Обрати цю відповідь",
        "ab_banner": "Оберіть кращу відповідь для збереження в історії:",
        "pl_tab_templates": "📚 Шаблони",
        "pl_tab_workflows": "⛓️ Міні-сценарії",
        "wf_input_lbl": "Вхідний текст / завдання",
        "wf_input_ph": "Введіть тему, дані або мету...",
        "wf_run_btn": "▶ Запустити сценарій",
        "wf_running": "Виконую крок {step}/{total}...",
        "wf_new_title": "Створити власний ланцюжок",
        "wf_name_lbl": "Назва сценарію",
        "wf_steps_lbl": "Кроки (по одному на рядок)",
        "wf_add_btn": "Зберегти сценарій",
        "incognito_btn": "🕵️ Інкогніто",
        "incognito_banner": "🕵️ Режим інкогніто — цей чат не зберігається в історії та не використовує пам'ять проєкту.",
        "incognito_exit": "Вийти з інкогніто",
        "pl_tab_diff": "🔍 Порівняння (Diff)",
        "diff_a_lbl": "Версія A (оригінал)",
        "diff_b_lbl": "Версія B (нова)",
        "diff_upload_lbl": "Завантажити файл (необов'язково)",
        "diff_stats": "+{added} додано · -{removed} видалено · {unchanged} без змін",
        "diff_empty": "Вставте або завантажте обидві версії для перегляду відмінностей.",
        "diff_ai_btn": "🤖 Проаналізувати зміни та ризики",
        "diff_ai_spinner": "Аналізую відмінності між версіями...",
        "pl_tab_briefing": "☀️ Щоденний брифінг",
        "brief_desc": "Збережіть теми або публічні посилання та отримуйте свіжий підсумок одним кліком.",
        "brief_topic_lbl": "Тема або запитання",
        "brief_url_lbl": "URL для відстеження (необов'язково)",
        "brief_add_btn": "Додати до брифінгу",
        "brief_run_btn": "☀️ Згенерувати брифінг",
        "brief_empty": "Поки що немає тем для брифінгу.",
        "analytics_title": "Швидкість та використання моделей",
        "analytics_empty": "Поки що немає зафіксованих відповідей.",
        "analytics_total": "Відповіді",
        "analytics_avg_lat": "Середній час",
        "analytics_fast_lat": "Найшвидша",
        "analytics_top_model": "Найпопулярніша",
        "analytics_chart_cnt": "Відповіді за моделлю",
        "analytics_chart_lat": "Середній час (с) за моделлю",
        "analytics_recent": "Останні запити",
        "zip_summary_lbl": "ZIP-архів ({n} файлів)",
        "pl_tab_translate": "🌐 Перекладач",
        "trans_desc": "Завантажте документ (.docx, .pdf, .md, .txt) або вставте текст — Vesper перекладе зі збереженням структури.",
        "trans_upload_lbl": "Документ для перекладу (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Або вставте текст",
        "trans_target_lbl": "Цільова мова",
        "trans_note_lbl": "Стиль / глосарій (необов'язково)",
        "trans_run_btn": "🌐 Перекласти весь документ",
        "trans_spinner": "Перекладаю документ зі збереженням структури...",
        "trans_dl_md": "Завантажити (.md)",
        "trans_dl_docx": "Завантажити (.docx)",
        "custom_personas_title": "Власні ролі AI",
        "persona_name_lbl": "Назва ролі (напр. Юрист, Бухгалтер)",
        "persona_prompt_lbl": "Системні правила та стиль відповіді",
        "persona_add_btn": "Зберегти роль",
        "bm_btn": "★ Зберегти",
        "bm_saved_btn": "★ Збережено",
        "bookmarks_title": "Обрані відповіді (Закладки)",
        "bookmarks_empty": "Поки що немає збережених відповідей.",
        "todo_btn": "✅ Завдання",
        "todo_title": "Список дій",
        "todo_add_ph": "Додати завдання...",
        "todo_clear_done": "Видалити виконані",
        "pl_tab_audit": "📑 Аудит договорів",
        "audit_doc_desc": "Завантажте договір або рахунок — Vesper виділить суми, терміни та ризики у таблицю Excel.",
        "audit_doc_up_lbl": "Договір або рахунок (.pdf, .docx, .txt, фото)",
        "audit_doc_ta_lbl": "Або вставте текст документа",
        "audit_doc_run_btn": "📑 Запустити аудит ризиків",
        "audit_doc_spinner": "Перевіряю ризики, суми та терміни...",
        "audit_doc_dl_xlsx": "Завантажити (.xlsx)",
        "hero_sugg_1": "💻 Дизайн UI",
        "hero_sugg_1_prompt": "/ui Створи сучасний адаптивний фінансовий KPI-дашборд на чистому HTML/CSS.",
        "hero_sugg_2": "📊 Тренди 2026",
        "hero_sugg_2_prompt": "Підготуй огляд 5 ключових технологічних трендів 2026 року з порівняльною таблицею.",
        "hero_sugg_3": "🐍 Python-скрипт",
        "hero_sugg_3_prompt": "/kod Напиши чистий Python-скрипт для автоматичного зведення CSV-звітів.",
        "hero_sugg_4": "☀️ Новини Web",
        "hero_sugg_4_prompt": "Знайди та підсумуй найважливіші новини ШІ та економіки за останні 24 години з посиланнями.",
        "pl_cat_create": "✨ Промпти та Творчість",
        "pl_cat_docs": "📊 Документи, Дані та Веб",
        "pl_cat_strategy": "🧠 Стратегія, Плани та Навчання",
        "pl_tab_slides": "🎞️ Презентації",
        "slides_desc": "Введіть тему або нотатки — Vesper створить презентацію з нотатками спікера та експортом .pptx.",
        "slides_topic_lbl": "Тема або вихідний текст",
        "slides_count_lbl": "Кількість слайдів",
        "slides_run_btn": "🎞️ Створити презентацію",
        "slides_spinner": "Готую структуру слайдів і нотатки...",
        "slides_dl_pptx": "Завантажити (.pptx)",
        "slides_notes_lbl": "Нотатки спікера",
        "pl_tab_meeting": "🎙️ Зустрічі",
        "meet_desc": "Завантажте аудіо (.mp3, .wav, .m4a) або запишіть — розшифровка, рішення, завдання та follow-up лист.",
        "meet_up_lbl": "Аудіозапис зустрічі",
        "meet_mic_lbl": "Або запишіть з мікрофона",
        "meet_run_btn": "🎙️ Аналізувати зустріч",
        "meet_spinner": "Розшифровую запис і виділяю завдання...",
        "meet_push_todo_btn": "✅ Додати завдання до активного чату",
        "meet_pushed_ok": "Завдання додано до списку активного чату.",
        "pl_tab_bi": "📊 Аналіз Excel/CSV",
        "bi_desc": "Завантажте .csv або .xlsx — дивіться статистику, графіки та ставте запитання.",
        "bi_up_lbl": "Таблиця даних (.csv, .xlsx)",
        "bi_q_lbl": "Запитання до даних",
        "bi_run_btn": "📊 Аналізувати дані",
        "bi_spinner": "Аналізую стовпці та аномалії...",
        "bi_rows_lbl": "Рядки",
        "bi_cols_lbl": "Стовпці",
        "bi_miss_lbl": "Пропуски",
        "pl_tab_roundtable": "🗣️ Нарада ШІ",
        "rt_desc": "Оберіть 2–4 експертів — вони обговорять ідею з різних сторін та складуть план.",
        "rt_personas_lbl": "Учасники (2–4 ролі)",
        "rt_topic_lbl": "Тема або завдання",
        "rt_run_btn": "🗣️ Почати нараду",
        "rt_spinner": "Експерти дискутують...",
        "rt_send_chat_btn": "💬 Перенести підсумки в новий чат",
        "pl_tab_planner": "📅 Планувальник (.ics)",
        "plan_desc": "Вкажіть мету та дату старту — етапи, діаграма Ганта та файл календаря .ics.",
        "plan_goal_lbl": "Мета проєкту",
        "plan_start_lbl": "Дата старту",
        "plan_weeks_lbl": "Тривалість (тижні)",
        "plan_run_btn": "📅 Створити графік",
        "plan_spinner": "Планую етапи та дати...",
        "plan_dl_ics": "Завантажити календар (.ics)",
        "pl_tab_study": "🧠 Навчання",
        "study_desc": "Вставте конспект або завантажте файл — інтерактивні картки для запам'ятовування.",
        "study_up_lbl": "Матеріал (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Або вставте конспект",
        "study_run_btn": "🧠 Створити картки",
        "study_spinner": "Створюю картки...",
        "study_flip_btn": "👁️ Показати / Сховати відповідь",
        "study_know_btn": "✅ Знаю",
        "study_again_btn": "🔁 Повторити",
        "study_only_todo": "Лише невивчені",
        "study_reset_btn": "🔄 Скинути прогрес",
        "study_all_done": "🎉 Усі картки вивчено!",
        "pl_tab_decision": "⚖️ Рішення",
        "dec_desc": "Порівняйте варіанти через зважену матрицю та 3 сценарії.",
        "dec_problem_lbl": "Яке рішення приймаєте?",
        "dec_options_lbl": "Варіанти (через кому або рядок)",
        "dec_criteria_lbl": "Критерії (Ціна, Якість, Ризик...)",
        "dec_run_btn": "⚖️ Оцінити варіанти",
        "dec_spinner": "Рахую бали та сценарії...",
        "pl_tab_reply": "✉️ Відповіді",
        "rep_desc": "Вставте лист, повідомлення або скріншот — 3 готові відповіді в різних тонах.",
        "rep_up_lbl": "Скріншот повідомлення (необов'язково)",
        "rep_ta_lbl": "Текст вхідного повідомлення",
        "rep_goal_lbl": "Бажаний результат (необов'язково)",
        "rep_run_btn": "✉️ Підготувати 3 відповіді",
        "rep_spinner": "Готую 3 варіанти відповіді...",
        "pl_tab_watch": "🌐 Монітор сайтів",
        "watch_desc": "Відстежуйте зміни на публічних сторінках порівняно з останнім знімком.",
        "watch_name_lbl": "Назва моніторингу",
        "watch_url_lbl": "Публічна URL (https://...)",
        "watch_add_btn": "Додати сторінку",
        "watch_check_btn": "🔍 Перевірити зміни",
        "watch_spinner": "Завантажую та порівнюю зміни...",
        "watch_empty": "Поки немає сторінок для відстеження.",
        "watch_init_snap": "Перший знімок збережено.",
        "watch_no_diff": "Змін не виявлено.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Налаштуйте кольори, тон і стиль бренду для Студії та презентацій.",
        "brand_enable_lbl": "Використовувати Brand Kit у відповідях та Студії",
        "brand_name_lbl": "Назва бренду",
        "brand_primary_lbl": "Основний колір",
        "brand_accent_lbl": "Акцентний колір",
        "brand_tone_lbl": "Тон і стиль",
        "brand_logo_lbl": "Логотип/зразок для витягування кольорів (необов'язково)",
        "brand_extract_btn": "🎨 Витягти кольори й тон із зображення",
        "nav_feedback": "💬 Зворотний зв'язок",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Зворотний зв'язок та помилки",
        "fb_desc": "Знайшли помилку чи маєте ідею? Напишіть на tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Категорія",
        "fb_subj_lbl": "Тема",
        "fb_msg_lbl": "Детальний опис",
        "fb_email_lbl": "Ваш e-mail (необов'язково)",
        "fb_diag_chk": "Додати анонімну діагностику (модель, мова — без текстів чату)",
        "fb_send_btn": "📨 Надіслати відгук",
        "fb_mailto_btn": "✉️ Відкрити лист для tomasgrno1@outlook.com",
        "fb_sent_ok": "Відгук надіслано на tomasgrno1@outlook.com!",
        "fb_mailto_note": "Якщо авто-відправка не налаштована, натисніть нижче, щоб відкрити готовий лист на tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Допомога",
        "help_desc": "Швидкі рішення частых проблем. Якщо проблема лишається, напишіть у Зворотний зв'язок.",
        "help_go_fb": "💬 Не працює? Написати на tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Шукати всюди",
        "gsearch_ph": "Пошук у чатах, закладках, пам'яті, задачах...",
        "opt_prompt_btn": "✨ Покращити",
        "opt_prompt_ph": "Напишіть коротку чернетку...",
        "opt_apply_btn": "🚀 Надіслати покращений промпт",
        "pii_toggle": "🛡️ Анонімайзер",
        "pii_help": "Маскує e-mail, IBAN, телефони та ключі перед відправкою.",
        "ab_persona_b_lbl": "Персона B (дуель)",
        "timetravel_btn": "⏪ Сюди",
        "export_html_snap": "🌐 HTML Snapshot",
        "pl_cat_auto": "⚡ Автоматизація, Тренінг & Експорт",
        "pl_tab_invoice": "🧾 Рахунки & Оферти",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 UI Клонер",
        "pl_tab_career": "📄 CV & Кар'єра",
        "pl_tab_mindmap": "🎨 Mind-Map & Інфо",
        "pl_tab_receipts": "🧾 Чеки → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Відео Декодер",
        "pl_tab_finlab": "🧮 Фінансова Лаб.",
        "pl_tab_travel": "🌍 Подорожі & Події",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Тижневий Дайджест",
        "pl_tab_roleplay": "🎭 Roleplay Тренер",
        "pl_tab_snapshot": "🌐 HTML Snapshot",
        "inv_run": "🧾 Створити PDF рахунок",
        "inv_dl": "⬇️ Завантажити PDF",
        "soc_run": "📱 Згенерувати кампанію",
        "uic_run": "📸 Створити UI прототип",
        "car_run": "📄 Аналіз CV та вакансії",
        "mm_run": "🎨 Створити інфографіку",
        "rec_run": "🧾 Витягти чеки в Excel",
        "res_run": "🕵️ Запустити Deep Research",
        "vid_run": "🎬 Декодувати відео / подкаст",
        "fin_run": "🧮 Розрахувати сценарій",
        "trv_run": "🌍 Спланувати маршрут + .ics",
        "pip_run": "🔗 Запустити пайплайн",
        "cr_run": "💻 Аудит коду та безпеки",
        "dig_run": "📊 Зібрати тижневий дайджест",
        "rp_run": "🎭 Надіслати репліку",
        "snap_dl": "⬇️ Завантажити .html сторінку",
        "pl_tab_podcast": "🎙️ AI Подкаст",
        "pod_run": "🎙️ Створити подкаст",
        "pl_tab_scam": "🔐 Детектор шахрайства",
        "scam_run": "🔐 Перевірити ризик",
        "pl_tab_shop": "🛍️ Порадник покупок",
        "shop_run": "🛍️ Порівняти товари",
        "pl_tab_legal": "🧾 Договори & GDPR",
        "leg_run": "🧾 Створити документ",
        "pl_tab_langsim": "🌍 Мовний тренер",
        "ls_run": "🌍 Надіслати репліку",
        "pl_tab_markets": "📈 Курси & Крипто",
        "mkt_run": "📈 Завантажити курси",
        "pl_tab_tax2026": "🧮 Податки 2026",
        "tax_run": "🧮 Розрахувати дохід",
        "pl_tab_academic": "🔬 Науковий PDF",
        "aca_run": "🔬 Аналіз з номерами сторінок",
        "pl_tab_moodboard": "🖼️ Moodboard Студія",
        "mb_run": "🖼️ Згенерувати варіанти",
        "pl_tab_games": "🎮 Ігри & Квізи",
        "gam_run": "🎮 Створити HTML гру",
        "pl_tab_coldseq": "📧 Cold-Email Серія",
        "csq_run": "📧 Створити 4 листи",
        "studio_zip_dl": "📦 Завантажити (.zip)",
        "kg_title": "🗂️ Граф знань",
        "kg_desc": "Візуальна мережа чатів, пам'яті, закладок та завдань.",
        "slash_title": "⚡ Власні Slash команди",
        "slash_add_btn": "Зберегти команду",
        "pom_toggle": "🍅 Фокус",
        "pom_title": "🍅 Таймер Pomodoro",
        "pl_tab_vidgen": "🎥 AI Відео Студія",
        "vidgen_run": "🎥 Згенерувати відео",
        "vidgen_dl": "⬇️ Завантажити відео (.mp4)",
        "tut_open_btn": "🎓 Запустити туторіал (20 карток)",
        "tut_badge": "Гід по Vesper",
        "tut_prev": "← Назад",
        "tut_next": "Далі →",
        "tut_finish": "✅ Завершити",
        "tut_skip": "Пропустити",
        "tut_tip_lbl": "💡 Порада",
        "bv_title": "💻 Локальне збереження в браузері (Диск Windows)",
        "bv_desc": "Автоматично зберігає чати, пам'ять і налаштування в IndexedDB + localStorage на вашому диску. Після перезапуску сервера історія відновлюється сама.",
        "bv_toggle": "Автоматично зберігати чати в браузері (IndexedDB)",
        "bv_pull_btn": "🔄 Відновити з браузера",
        "bv_push_btn": "💾 Зберегти в браузер зараз",
        "bv_clear_btn": "🧹 Очистити дані в браузері",
        "bv_status_on": "Активно · Простір '{ws}' постійно зберігається на диск через браузер.",
        "bv_status_off": "Призупинено · Автоматичне збереження в браузер вимкнено.",
        "bv_restored_toast": "💾 Розмови автоматично відновлено з локального сховища браузера.",
        "pl_tab_clipsolve": "📸 Буфер (Ctrl+V)",
        "pl_tab_factcheck": "🔍 Фактчек",
        "pl_tab_cvstudio": "📄 Резюме і Лист",
        "pl_tab_fridge": "🍽️ Холодильник",
        "pl_tab_autohome": "🚗 Авто і Дім",
        "pl_tab_audiolab": "🎵 Аудіо і Фокус",
        "pl_tab_qrstudio": "📱 QR і Візитки",
        "pl_tab_habits": "📅 Звички",
        "wf_win_title": "📁 Зберегти в папку Windows (Chrome / Edge)",
        "wf_win_desc": "Зберігає всі чати як файли .md та копію .json безпосередньо в обрану папку на вашому диску.",
        "diff_dl_html": "⬇️ Завантажити Diff (.html)",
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
        "studio_chart_tab": "График",
        "studio_run_tab": "Запустить Python",
        "studio_run_btn": "▶ Выполнить код",
        "studio_run_ok": "Вывод выполнения",
        "studio_run_empty": "(Скрипт завершился без вывода в консоль)",
        "chart_type_lbl": "Тип графика",
        "chart_x_lbl": "Ось X",
        "chart_y_lbl": "Ось Y",
        "chart_no_num": "CSV не содержит числового столбца.",
        "mermaid_dl_svg": "Скачать диаграмму (.svg)",
        "url_loaded_lbl": "Загруженные ссылки",
        "tts_read_btn": "🔊 Озвучить",
        "tts_spinner": "Создаю озвучку...",
        "tts_err": "Не удалось создать озвучку.",
        "user_edit_btn": "✏️ Изменить",
        "user_resend_btn": "Отправить снова",
        "regen_btn": "🔄 Повторить",
        "branch_btn": "🌿 Ветвь",
        "branch_suffix": "Ветка",
        "ab_toggle": "⚖️ Сравнить A/B",
        "ab_model_b_lbl": "Модель B",
        "ab_choose_btn": "✅ Выбрать этот ответ",
        "ab_banner": "Выберите лучший ответ для сохранения в истории:",
        "pl_tab_templates": "📚 Шаблоны",
        "pl_tab_workflows": "⛓️ Мини-воркфлоу",
        "wf_input_lbl": "Входной текст / задача",
        "wf_input_ph": "Введите тему, заметки или цель...",
        "wf_run_btn": "▶ Запустить воркфлоу",
        "wf_running": "Выполняю шаг {step}/{total}...",
        "wf_new_title": "Создать свой цепочный воркфлоу",
        "wf_name_lbl": "Название воркфлоу",
        "wf_steps_lbl": "Шаги (один шаг на строку)",
        "wf_add_btn": "Сохранить воркфлоу",
        "incognito_btn": "🕵️ Инкогнито",
        "incognito_banner": "🕵️ Режим инкогнито — этот чат не сохраняется в истории и не использует память проекта.",
        "incognito_exit": "Выйти из инкогнито",
        "pl_tab_diff": "🔍 Сравнение (Diff)",
        "diff_a_lbl": "Версия A (оригинал)",
        "diff_b_lbl": "Версия B (новая)",
        "diff_upload_lbl": "Загрузить файл (необязательно)",
        "diff_stats": "+{added} добавлено · -{removed} удалено · {unchanged} без изменений",
        "diff_empty": "Вставьте или загрузите обе версии для просмотра различий.",
        "diff_ai_btn": "🤖 Проанализировать изменения и риски",
        "diff_ai_spinner": "Анализирую различия между версиями...",
        "pl_tab_briefing": "☀️ Дневной брифинг",
        "brief_desc": "Сохраните отслеживаемые темы или ссылки и получайте свежую сводку в один клик.",
        "brief_topic_lbl": "Тема или вопрос",
        "brief_url_lbl": "URL для отслеживания (необязательно)",
        "brief_add_btn": "Добавить в брифинг",
        "brief_run_btn": "☀️ Сформировать брифинг",
        "brief_empty": "Пока нет сохранённых тем для брифинга.",
        "analytics_title": "Скорость и использование моделей",
        "analytics_empty": "Пока нет зафиксированных ответов.",
        "analytics_total": "Ответы",
        "analytics_avg_lat": "Среднее время",
        "analytics_fast_lat": "Самый быстрый",
        "analytics_top_model": "Популярная",
        "analytics_chart_cnt": "Ответы по моделям",
        "analytics_chart_lat": "Средняя задержка (с) по моделям",
        "analytics_recent": "Недавние запросы",
        "zip_summary_lbl": "ZIP-архив ({n} файлов)",
        "pl_tab_translate": "🌐 Переводчик",
        "trans_desc": "Загрузите документ (.docx, .pdf, .md, .txt) или вставьте текст — Vesper переведёт с сохранением структуры.",
        "trans_upload_lbl": "Документ для перевода (.docx, .pdf, .md, .txt)",
        "trans_text_lbl": "Или вставьте текст",
        "trans_target_lbl": "Целевой язык",
        "trans_note_lbl": "Стиль / глоссарий (необязательно)",
        "trans_run_btn": "🌐 Перевести весь документ",
        "trans_spinner": "Перевожу документ с сохранением структуры...",
        "trans_dl_md": "Скачать (.md)",
        "trans_dl_docx": "Скачать (.docx)",
        "custom_personas_title": "Свои роли ИИ",
        "persona_name_lbl": "Название роли (напр. Юрист, Бухгалтер)",
        "persona_prompt_lbl": "Системные правила и стиль ответа",
        "persona_add_btn": "Сохранить роль",
        "bm_btn": "★ В избранное",
        "bm_saved_btn": "★ Сохранено",
        "bookmarks_title": "Избранные ответы (Закладки)",
        "bookmarks_empty": "Пока нет сохранённых ответов.",
        "todo_btn": "✅ Задачи",
        "todo_title": "Чек-лист действий",
        "todo_add_ph": "Добавить задачу...",
        "todo_clear_done": "Удалить выполненные",
        "pl_tab_audit": "📑 Аудит договоров",
        "audit_doc_desc": "Загрузите договор или счёт — Vesper выделит суммы, сроки и риски в таблицу с экспортом в Excel.",
        "audit_doc_up_lbl": "Договор или счёт (.pdf, .docx, .txt, фото)",
        "audit_doc_ta_lbl": "Или вставьте текст документа",
        "audit_doc_run_btn": "📑 Запустить аудит рисков",
        "audit_doc_spinner": "Проверяю риски, суммы и сроки...",
        "audit_doc_dl_xlsx": "Скачать (.xlsx)",
        "hero_sugg_1": "💻 Создать UI",
        "hero_sugg_1_prompt": "/ui Разработай современный адаптивный финансовый KPI-дашборд на чистом HTML/CSS.",
        "hero_sugg_2": "📊 Тренды 2026",
        "hero_sugg_2_prompt": "Подготовь обзор 5 ключевых технологических трендов 2026 года со сравнительной таблицей.",
        "hero_sugg_3": "🐍 Python-скрипт",
        "hero_sugg_3_prompt": "/kod Напиши чистый Python-скрипт для автоматической сводки CSV-отчётов.",
        "hero_sugg_4": "☀️ Новости Web",
        "hero_sugg_4_prompt": "Найди и кратко опиши главные новости ИИ и экономики за последние 24 часа со ссылками.",
        "pl_cat_create": "✨ Промпты и Создание",
        "pl_cat_docs": "📊 Документы, Данные и Веб",
        "pl_cat_strategy": "🧠 Стратегия, Планы и Учёба",
        "pl_tab_slides": "🎞️ Презентации",
        "slides_desc": "Введите тему или заметки — Vesper создаст презентацию с заметками спикера и экспортом .pptx.",
        "slides_topic_lbl": "Тема или исходный текст",
        "slides_count_lbl": "Количество слайдов",
        "slides_run_btn": "🎞️ Создать презентацию",
        "slides_spinner": "Готовлю слайды и заметки спикера...",
        "slides_dl_pptx": "Скачать (.pptx)",
        "slides_notes_lbl": "Заметки спикера",
        "pl_tab_meeting": "🎙️ Встречи",
        "meet_desc": "Загрузите аудио (.mp3, .wav, .m4a) или запишите — расшифровка, решения, задачи и follow-up письмо.",
        "meet_up_lbl": "Аудиозапись встречи",
        "meet_mic_lbl": "Или запишите с микрофона",
        "meet_run_btn": "🎙️ Анализировать встречу",
        "meet_spinner": "Расшифровываю запись и извлекаю задачи...",
        "meet_push_todo_btn": "✅ Добавить задачи в активный чат",
        "meet_pushed_ok": "Задачи добавлены в чек-лист активного чата.",
        "pl_tab_bi": "📊 Анализ Excel/CSV",
        "bi_desc": "Загрузите .csv или .xlsx — статистика, графики и вопросы обычным языком.",
        "bi_up_lbl": "Таблица данных (.csv, .xlsx)",
        "bi_q_lbl": "Вопрос к данным",
        "bi_run_btn": "📊 Анализировать данные",
        "bi_spinner": "Анализирую столбцы и аномалии...",
        "bi_rows_lbl": "Строки",
        "bi_cols_lbl": "Столбцы",
        "bi_miss_lbl": "Пропуски",
        "pl_tab_roundtable": "🗣️ Совет ИИ",
        "rt_desc": "Выберите 2–4 экспертов — они обсудят идею с разных сторон и составят план.",
        "rt_personas_lbl": "Участники (2–4 роли)",
        "rt_topic_lbl": "Тема или задача",
        "rt_run_btn": "🗣️ Начать совет экспертов",
        "rt_spinner": "Эксперты обсуждают...",
        "rt_send_chat_btn": "💬 Перенести итоги в новый чат",
        "pl_tab_planner": "📅 Планировщик (.ics)",
        "plan_desc": "Укажите цель и дату старта — этапы, диаграмма Ганта и файл календаря .ics.",
        "plan_goal_lbl": "Цель проекта",
        "plan_start_lbl": "Дата старта",
        "plan_weeks_lbl": "Длительность (недель)",
        "plan_run_btn": "📅 Создать график",
        "plan_spinner": "Планирую этапы и даты...",
        "plan_dl_ics": "Скачать календарь (.ics)",
        "pl_tab_study": "🧠 Учёба",
        "study_desc": "Вставьте конспект или загрузите файл — интерактивные карточки для запоминания.",
        "study_up_lbl": "Учебный материал (.pdf, .docx, .md, .txt)",
        "study_ta_lbl": "Или вставьте заметки",
        "study_run_btn": "🧠 Создать карточки",
        "study_spinner": "Создаю карточки...",
        "study_flip_btn": "👁️ Показать / Скрыть ответ",
        "study_know_btn": "✅ Знаю",
        "study_again_btn": "🔁 Повторить",
        "study_only_todo": "Только невыученные",
        "study_reset_btn": "🔄 Сбросить прогресс",
        "study_all_done": "🎉 Все карточки изучены!",
        "pl_tab_decision": "⚖️ Решения",
        "dec_desc": "Сравните варианты по взвешенной матрице и 3 сценариям.",
        "dec_problem_lbl": "Какое решение принимаете?",
        "dec_options_lbl": "Варианты (через запятую или строку)",
        "dec_criteria_lbl": "Критерии (Цена, Качество, Риск...)",
        "dec_run_btn": "⚖️ Оценить варианты",
        "dec_spinner": "Считаю баллы и сценарии...",
        "pl_tab_reply": "✉️ Ответы",
        "rep_desc": "Вставьте письмо, сообщение или скриншот — 3 готовых ответа в разных тонах.",
        "rep_up_lbl": "Скриншот сообщения (необязательно)",
        "rep_ta_lbl": "Текст входящего сообщения",
        "rep_goal_lbl": "Желаемый итог (необязательно)",
        "rep_run_btn": "✉️ Подготовить 3 ответа",
        "rep_spinner": "Готовлю 3 варианта ответа...",
        "pl_tab_watch": "🌐 Монитор сайтов",
        "watch_desc": "Отслеживайте изменения на публичных страницах относительно последнего снимка.",
        "watch_name_lbl": "Название отслеживания",
        "watch_url_lbl": "Публичный URL (https://...)",
        "watch_add_btn": "Добавить страницу",
        "watch_check_btn": "🔍 Проверить изменения",
        "watch_spinner": "Загружаю и сравниваю различия...",
        "watch_empty": "Пока нет отслеживаемых страниц.",
        "watch_init_snap": "Первый снимок сохранён.",
        "watch_no_diff": "Изменений нет.",
        "brand_title": "🎨 Brand Kit",
        "brand_desc": "Настройте цвета, тон и стиль бренда для Студии и презентаций.",
        "brand_enable_lbl": "Использовать Brand Kit в ответах и Студии",
        "brand_name_lbl": "Название бренда",
        "brand_primary_lbl": "Основной цвет",
        "brand_accent_lbl": "Акцентный цвет",
        "brand_tone_lbl": "Тон и стиль",
        "brand_logo_lbl": "Логотип/образец для извлечения цветов (необязательно)",
        "brand_extract_btn": "🎨 Извлечь цвета и тон из изображения",
        "nav_feedback": "💬 Обратная связь",
        "nav_help": "❓ Get Help",
        "fb_title": "💬 Обратная связь и ошибки",
        "fb_desc": "Нашли ошибку или есть идея? Напишите прямо на tomasgrno1@outlook.com.",
        "fb_cat_lbl": "Категория",
        "fb_subj_lbl": "Тема",
        "fb_msg_lbl": "Подробное описание",
        "fb_email_lbl": "Ваш e-mail (необязательно)",
        "fb_diag_chk": "Приложить анонимную диагностику (модель, язык — без чатов)",
        "fb_send_btn": "📨 Отправить отзыв",
        "fb_mailto_btn": "✉️ Открыть письмо для tomasgrno1@outlook.com",
        "fb_sent_ok": "Отзыв отправлен на tomasgrno1@outlook.com!",
        "fb_mailto_note": "Если авто-SMTP не настроен, нажмите ниже, чтобы открыть готовое письмо для tomasgrno1@outlook.com.",
        "help_title": "❓ Get Help — Помощь",
        "help_desc": "Быстрые решения частых проблем. Если не помогло, напишите в Обратную связь.",
        "help_go_fb": "💬 Не работает? Написать на tomasgrno1@outlook.com",
        "gsearch_lbl": "🔍 Искать везде",
        "gsearch_ph": "Поиск по чатам, закладкам, памяти, задачам...",
        "opt_prompt_btn": "✨ Улучшить",
        "opt_prompt_ph": "Короткий черновик...",
        "opt_apply_btn": "🚀 Отправить улучшенный промпт",
        "pii_toggle": "🛡️ Анонимайзер",
        "pii_help": "Скрывает e-mail, IBAN, телефоны и ключи перед отправкой.",
        "ab_persona_b_lbl": "Персона B (дуэль)",
        "timetravel_btn": "⏪ Сюда",
        "export_html_snap": "🌐 HTML Snapshot",
        "pl_cat_auto": "⚡ Автоматизация, Тренинг & Экспорт",
        "pl_tab_invoice": "🧾 Счета & Оферты",
        "pl_tab_social": "📱 Social Studio",
        "pl_tab_uiclone": "📸 UI Клонер",
        "pl_tab_career": "📄 CV & Карьера",
        "pl_tab_mindmap": "🎨 Mind-Map & Инфо",
        "pl_tab_receipts": "🧾 Чеки → Excel",
        "pl_tab_research": "🕵️ Deep Research",
        "pl_tab_video": "🎬 Видео Декодер",
        "pl_tab_finlab": "🧮 Финансовая Лаб.",
        "pl_tab_travel": "🌍 Путешествия & События",
        "pl_tab_pipeline": "🔗 Pipeline Studio",
        "pl_tab_coderev": "💻 Code Review",
        "pl_tab_digest": "📊 Недельный Дайджест",
        "pl_tab_roleplay": "🎭 Roleplay Тренер",
        "pl_tab_snapshot": "🌐 HTML Snapshot",
        "inv_run": "🧾 Создать PDF счёт",
        "inv_dl": "⬇️ Скачать PDF",
        "soc_run": "📱 Создать кампанию",
        "uic_run": "📸 Создать UI прототип",
        "car_run": "📄 Анализ CV и вакансии",
        "mm_run": "🎨 Создать инфографику",
        "rec_run": "🧾 Выгрузить чеки в Excel",
        "res_run": "🕵️ Запустить Deep Research",
        "vid_run": "🎬 Декодировать видео / подкаст",
        "fin_run": "🧮 Рассчитать сценарий",
        "trv_run": "🌍 Спланировать маршрут + .ics",
        "pip_run": "🔗 Запустить пайплайн",
        "cr_run": "💻 Аудит кода и безопасности",
        "dig_run": "📊 Собрать недельный дайджест",
        "rp_run": "🎭 Отправить реплику",
        "snap_dl": "⬇️ Скачать .html страницу",
        "pl_tab_podcast": "🎙️ AI Подкаст",
        "pod_run": "🎙️ Создать подкаст",
        "pl_tab_scam": "🔐 Анти-Скам",
        "scam_run": "🔐 Проверить риск",
        "pl_tab_shop": "🛍️ Гид по покупкам",
        "shop_run": "🛍️ Сравнить товары",
        "pl_tab_legal": "🧾 Договоры & GDPR",
        "leg_run": "🧾 Создать документ",
        "pl_tab_langsim": "🌍 Языковой тренер",
        "ls_run": "🌍 Отправить реплику",
        "pl_tab_markets": "📈 Курсы & Крипто",
        "mkt_run": "📈 Загрузить курсы",
        "pl_tab_tax2026": "🧮 Налоги 2026",
        "tax_run": "🧮 Рассчитать доход",
        "pl_tab_academic": "🔬 Научный PDF",
        "aca_run": "🔬 Анализ со страницами",
        "pl_tab_moodboard": "🖼️ Moodboard Студия",
        "mb_run": "🖼️ Сгенерировать варианты",
        "pl_tab_games": "🎮 Игры и Квизы",
        "gam_run": "🎮 Создать HTML игру",
        "pl_tab_coldseq": "📧 Cold-Email Серия",
        "csq_run": "📧 Создать 4 письма",
        "studio_zip_dl": "📦 Скачать (.zip)",
        "kg_title": "🗂️ Граф знаний",
        "kg_desc": "Визуальная сеть чатов, памяти, закладок и задач.",
        "slash_title": "⚡ Свои Slash команды",
        "slash_add_btn": "Сохранить команду",
        "pom_toggle": "🍅 Фокус",
        "pom_title": "🍅 Таймер Pomodoro",
        "pl_tab_vidgen": "🎥 AI Видео Студия",
        "vidgen_run": "🎥 Создать видео",
        "vidgen_dl": "⬇️ Скачать видео (.mp4)",
        "tut_open_btn": "🎓 Запустить туториал (20 карточек)",
        "tut_badge": "Гид по Vesper",
        "tut_prev": "← Назад",
        "tut_next": "Далее →",
        "tut_finish": "✅ Завершить",
        "tut_skip": "Пропустить",
        "tut_tip_lbl": "💡 Совет",
        "bv_title": "💻 Локальное хранение в браузере (Диск Windows)",
        "bv_desc": "Автоматически сохраняет переписки, память и настройки в IndexedDB + localStorage на вашем диске. После перезапуска сервера история восстанавливается сама.",
        "bv_toggle": "Автоматически сохранять переписки в браузере (IndexedDB)",
        "bv_pull_btn": "🔄 Восстановить из браузера",
        "bv_push_btn": "💾 Сохранить в браузер сейчас",
        "bv_clear_btn": "🧹 Очистить данные в браузере",
        "bv_status_on": "Активно · Пространство '{ws}' постоянно сохраняется на диск через браузер.",
        "bv_status_off": "Приостановлено · Автосохранение в браузер отключено.",
        "bv_restored_toast": "💾 Переписки автоматически восстановлены из локального хранилища браузера.",
        "pl_tab_clipsolve": "📸 Буфер (Ctrl+V)",
        "pl_tab_factcheck": "🔍 Фактчекинг",
        "pl_tab_cvstudio": "📄 Резюме и Письмо",
        "pl_tab_fridge": "🍽️ Холодильник",
        "pl_tab_autohome": "🚗 Авто и Дом",
        "pl_tab_audiolab": "🎵 Аудио и Фокус",
        "pl_tab_qrstudio": "📱 QR и Визитки",
        "pl_tab_habits": "📅 Привычки",
        "wf_win_title": "📁 Сохранить в папку Windows (Chrome / Edge)",
        "wf_win_desc": "Сохраняет все чаты в читаемых файлах .md и .json-копии прямо в выбранную папку на вашем диске.",
        "diff_dl_html": "⬇️ Скачать Diff (.html)",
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


def get_all_persona_keys() -> List[str]:
    """Vráti zoznam vstavaných aj používateľom vytvorených rolí."""
    custom_p = st.session_state.get("vesper_custom_personas", {})
    keys = list(PERSONAS.keys())
    if isinstance(custom_p, dict):
        for pid in custom_p.keys():
            if pid not in keys:
                keys.append(pid)
    return keys


def get_persona_meta(persona_key: str) -> Dict[str, Any]:
    """Vráti konfiguráciu pre vstavanú alebo vlastnú rolu s bezpečným fallbackom."""
    if persona_key in PERSONAS:
        return PERSONAS[persona_key]
    custom_p = st.session_state.get("vesper_custom_personas", {})
    if isinstance(custom_p, dict) and isinstance(custom_p.get(persona_key), dict):
        meta = custom_p[persona_key]
        return {
            "label_sk": str(meta.get("name") or persona_key),
            "label_en": str(meta.get("name") or persona_key),
            "folder": str(meta.get("folder") or "analysis"),
            "temperature": float(meta.get("temperature", 0.55)),
            "prompt": str(meta.get("prompt") or PERSONAS["general"]["prompt"]),
            "custom": True,
        }
    return PERSONAS["general"]


def get_persona_label(persona_key: str, locale: str) -> str:
    """Vráti lokalizovaný názov režimu asistenta (vrátane vlastných rolí)."""
    custom_p = st.session_state.get("vesper_custom_personas", {})
    if isinstance(custom_p, dict) and isinstance(custom_p.get(persona_key), dict):
        return f"🎭 {custom_p[persona_key].get('name', persona_key)}"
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
        if not isinstance(tdata, dict) or tdata.get("incognito"):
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
                "video_mime": m.get("video_mime"),
            }
            img_b = m.get("image_bytes")
            if isinstance(img_b, (bytes, bytearray)) and 0 < len(img_b) <= 1_800_000:
                entry["image_b64"] = base64.b64encode(bytes(img_b)).decode("ascii")
            elif isinstance(m.get("image_b64"), str):
                entry["image_b64"] = m["image_b64"]
            vid_b = m.get("video_bytes")
            if isinstance(vid_b, (bytes, bytearray)) and 0 < len(vid_b) <= 6_000_000:
                entry["video_b64"] = base64.b64encode(bytes(vid_b)).decode("ascii")
            elif isinstance(m.get("video_b64"), str):
                entry["video_b64"] = m["video_b64"]
            if m.get("ab_candidates"):
                entry["ab_candidates"] = m["ab_candidates"]
            clean_msgs.append(entry)

        serialized[tid] = {
            "id": tdata.get("id", tid),
            "title": tdata.get("title", "Nový rozhovor"),
            "persona": tdata.get("persona", "general"),
            "folder": tdata.get("folder", "analysis"),
            "pinned": bool(tdata.get("pinned", False)),
            "web_search": bool(tdata.get("web_search", False)),
            "todos": tdata.get("todos", []),
            "created_at": tdata.get("created_at", time.time()),
            "updated_at": tdata.get("updated_at", time.time()),
            "messages": clean_msgs,
        }
    return serialized


def _deserialize_threads_from_db(raw_threads: Any) -> Dict[str, Any]:
    """Obnoví vlákna zo SQLite JSON záznamu vrátane náhľadových obrázkov a videí."""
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
            vb64_val = item.pop("video_b64", None)
            if isinstance(vb64_val, str) and vb64_val:
                try:
                    item["video_bytes"] = base64.b64decode(vb64_val.encode("ascii"))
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
            "custom_workflows": st.session_state.get("vesper_custom_workflows", []),
            "custom_personas": st.session_state.get("vesper_custom_personas", {}),
            "bookmarks": st.session_state.get("vesper_bookmarks", [])[:200],
            "brand_kit": st.session_state.get("vesper_brand_kit", {}),
            "web_watches": st.session_state.get("vesper_web_watches", [])[:40],
            "flashcards": st.session_state.get("vesper_flashcards", [])[:200],
            "pipelines": st.session_state.get("vesper_pipelines", [])[:40],
            "slash_packs": st.session_state.get("vesper_slash_packs", [])[:60],
            "feedback_log": st.session_state.get("vesper_feedback_log", [])[-50:],
            "briefing_items": st.session_state.get("vesper_briefing_items", []),
            "usage_log": st.session_state.get("vesper_usage_log", [])[-500:],
            "habits": st.session_state.get("vesper_habits", [])[:80],
            "habit_logs": st.session_state.get("vesper_habit_logs", {}),
            "threads": _serialize_threads_for_db(st.session_state.get("vesper_threads", {})),
            "active_thread": (
                st.session_state.get("vesper_active_thread", "thread_welcome")
                if not st.session_state.get("vesper_threads", {}).get(
                    st.session_state.get("vesper_active_thread", ""), {}
                ).get("incognito")
                else "thread_welcome"
            ),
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
        "tutorial_done": False,
        "browser_vault_sync": True,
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
            saved_kn = saved_doc.get("knowledge")
            if isinstance(saved_kn, list):
                st.session_state.vesper_knowledge = saved_kn
            restored_threads = _deserialize_threads_from_db(saved_doc.get("threads"))
            if "tutorial_done" not in (saved_doc.get("prefs") or {}) and any(
                isinstance(th, dict) and th.get("messages") for th in (restored_threads or {}).values()
            ):
                merged_prefs["tutorial_done"] = True
            st.session_state.vesper_prefs = merged_prefs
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
            if isinstance(saved_doc.get("custom_workflows"), list):
                st.session_state["vesper_custom_workflows"] = saved_doc["custom_workflows"]
            if isinstance(saved_doc.get("custom_personas"), dict):
                st.session_state["vesper_custom_personas"] = saved_doc["custom_personas"]
            if isinstance(saved_doc.get("bookmarks"), list):
                st.session_state["vesper_bookmarks"] = saved_doc["bookmarks"]
            if isinstance(saved_doc.get("brand_kit"), dict):
                st.session_state["vesper_brand_kit"] = saved_doc["brand_kit"]
            if isinstance(saved_doc.get("web_watches"), list):
                st.session_state["vesper_web_watches"] = saved_doc["web_watches"]
            if isinstance(saved_doc.get("flashcards"), list):
                st.session_state["vesper_flashcards"] = saved_doc["flashcards"]
            if isinstance(saved_doc.get("pipelines"), list):
                st.session_state["vesper_pipelines"] = saved_doc["pipelines"]
            if isinstance(saved_doc.get("slash_packs"), list):
                st.session_state["vesper_slash_packs"] = saved_doc["slash_packs"]
            if isinstance(saved_doc.get("feedback_log"), list):
                st.session_state["vesper_feedback_log"] = saved_doc["feedback_log"]
            if isinstance(saved_doc.get("briefing_items"), list):
                st.session_state["vesper_briefing_items"] = saved_doc["briefing_items"]
            if isinstance(saved_doc.get("usage_log"), list):
                st.session_state["vesper_usage_log"] = saved_doc["usage_log"]
            if isinstance(saved_doc.get("habits"), list):
                st.session_state["vesper_habits"] = saved_doc["habits"]
            if isinstance(saved_doc.get("habit_logs"), dict):
                st.session_state["vesper_habit_logs"] = saved_doc["habit_logs"]

    if "vesper_prefs" not in st.session_state:
        st.session_state.vesper_prefs = _default_prefs()

    if "vesper_knowledge" not in st.session_state:
        st.session_state.vesper_knowledge = _default_knowledge()

    if "vesper_custom_folders" not in st.session_state or not isinstance(st.session_state.vesper_custom_folders, dict):
        st.session_state.vesper_custom_folders = {}

    if "vesper_custom_workflows" not in st.session_state or not isinstance(st.session_state.vesper_custom_workflows, list):
        st.session_state.vesper_custom_workflows = []

    if "vesper_custom_personas" not in st.session_state or not isinstance(st.session_state.vesper_custom_personas, dict):
        st.session_state.vesper_custom_personas = {}

    if "vesper_bookmarks" not in st.session_state or not isinstance(st.session_state.vesper_bookmarks, list):
        st.session_state.vesper_bookmarks = []

    if "vesper_brand_kit" not in st.session_state or not isinstance(st.session_state.vesper_brand_kit, dict):
        st.session_state.vesper_brand_kit = {
            "enabled": False,
            "name": "",
            "primary": "#1E293B",
            "accent": "#F59E0B",
            "tone": "Modern, crisp, executive",
        }

    if "vesper_web_watches" not in st.session_state or not isinstance(st.session_state.vesper_web_watches, list):
        st.session_state.vesper_web_watches = []

    if "vesper_flashcards" not in st.session_state or not isinstance(st.session_state.vesper_flashcards, list):
        st.session_state.vesper_flashcards = []

    if "vesper_pipelines" not in st.session_state or not isinstance(st.session_state.vesper_pipelines, list):
        st.session_state.vesper_pipelines = []

    if "vesper_slash_packs" not in st.session_state or not isinstance(st.session_state.vesper_slash_packs, list):
        st.session_state.vesper_slash_packs = [
            {"id": "sp_bug", "cmd": "/bug", "persona": "architect", "template": "Analyze this bug, identify root cause, and provide a minimal clean fix:\n"},
            {"id": "sp_rekl", "cmd": "/reklamacia", "persona": "writer", "template": "Draft a polite, legally strong consumer complaint / refund request:\n"},
            {"id": "sp_3pts", "cmd": "/zhrn3", "persona": "analyst", "template": "Summarize into 3 executive bullet points and 1 recommended next step:\n"},
        ]

    if "vesper_feedback_log" not in st.session_state or not isinstance(st.session_state.vesper_feedback_log, list):
        st.session_state.vesper_feedback_log = []

    if "vesper_briefing_items" not in st.session_state or not isinstance(st.session_state.vesper_briefing_items, list):
        st.session_state.vesper_briefing_items = [
            {"id": "br_ai", "topic": "Hlavné novinky v AI a softvérovom vývoji za posledných 24 hodín", "url": ""},
            {"id": "br_tech", "topic": "Dôležité technologické a ekonomické správy v Európe a vo svete", "url": ""},
        ]

    if "vesper_usage_log" not in st.session_state or not isinstance(st.session_state.vesper_usage_log, list):
        st.session_state.vesper_usage_log = []

    if "vesper_habits" not in st.session_state or not isinstance(st.session_state.vesper_habits, list):
        st.session_state.vesper_habits = [
            {"id": "hb_water", "icon": "💧", "name": "Pitný režim (2L vody)", "target": 7},
            {"id": "hb_focus", "icon": "🎯", "name": "Hlboká práca / Učenie (30 min)", "target": 5},
            {"id": "hb_move", "icon": "🏃", "name": "Pohyb / Prechádzka", "target": 5},
        ]

    if "vesper_habit_logs" not in st.session_state or not isinstance(st.session_state.vesper_habit_logs, dict):
        st.session_state.vesper_habit_logs = {}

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

    if "vesper_dead_tts_models" not in st.session_state:
        st.session_state.vesper_dead_tts_models = []

    if "vesper_live_turns" not in st.session_state:
        st.session_state.vesper_live_turns = []

    if "vesper_last_live_audio_hash" not in st.session_state:
        st.session_state.vesper_last_live_audio_hash = ""

    if "vesper_tts_cache" not in st.session_state:
        st.session_state.vesper_tts_cache = {}

    if "vesper_ab_mode" not in st.session_state:
        st.session_state.vesper_ab_mode = False

    if "vesper_ab_model_b" not in st.session_state:
        st.session_state.vesper_ab_model_b = "gemini-4-neon"

    if "vesper_tutorial_step" not in st.session_state:
        st.session_state.vesper_tutorial_step = 0

    if "vesper_tutorial_open" not in st.session_state:
        st.session_state.vesper_tutorial_open = not bool(
            st.session_state.vesper_prefs.get("tutorial_done", False)
        )

    if "vesper_boot_token" not in st.session_state:
        st.session_state.vesper_boot_token = str(uuid.uuid4())[:10]

    if "vesper_browser_pull_done" not in st.session_state:
        st.session_state.vesper_browser_pull_done = False

    if "vesper_browser_pending_clear" not in st.session_state:
        st.session_state.vesper_browser_pending_clear = False

    if "vesper_browser_manual_pull" not in st.session_state:
        st.session_state.vesper_browser_manual_pull = False

    if "vesper_browser_force_push" not in st.session_state:
        st.session_state.vesper_browser_force_push = False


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

        /* Primárne a sekundárne tlačidlá — presné horizontálne aj vertikálne centrovanie */
        .stButton > button,
        .stDownloadButton > button,
        .stLinkButton > a,
        button[data-testid="stPopoverButton"] {{
            background-color: var(--v-surface) !important;
            color: var(--v-text) !important;
            border: 1px solid var(--v-border) !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
            font-size: 0.84rem !important;
            line-height: 1.15 !important;
            padding: 0.42rem 0.75rem !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            transition: border-color 150ms ease, background-color 150ms ease, transform 150ms ease !important;
            box-shadow: none !important;
        }}
        .stButton > button > div,
        .stDownloadButton > button > div,
        .stLinkButton > a > div {{
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            margin: 0 !important;
            padding: 0 !important;
            width: 100% !important;
        }}
        button[data-testid="stPopoverButton"] > div {{
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            margin: 0 !important;
            padding: 0 !important;
            width: auto !important;
        }}
        .stButton > button p,
        .stDownloadButton > button p,
        .stLinkButton > a p,
        button[data-testid="stPopoverButton"] p {{
            display: block !important;
            margin: 0 !important;
            padding: 0 !important;
            line-height: 1.2 !important;
            text-align: center !important;
            width: 100% !important;
        }}

        /* Riadky bočného panela (vlákna aj pätička Spätná väzba / Get Help) */
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] {{
            gap: 0.28rem !important;
            align-items: center !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] .stButton > button {{
            padding: 0.4rem 0.45rem !important;
            min-width: 0 !important;
            min-height: 2.35rem !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"] .stButton > button p {{
            margin: 0 !important;
            padding: 0 !important;
            line-height: 1.2 !important;
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
            text-align: center !important;
        }}
        /* Ikony pripnutia a zmazania (★ / ✕) len v 3-stĺpcových riadkoch vlákien */
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(2) .stButton > button,
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(3) .stButton > button {{
            font-size: 0.96rem !important;
            padding: 0.4rem 0.08rem !important;
        }}
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(2) .stButton > button div,
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(3) .stButton > button div,
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(2) .stButton > button p,
        section[data-testid="stSidebar"] div[data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(3) .stButton > button p {{
            overflow: visible !important;
            text-overflow: clip !important;
            width: auto !important;
        }}

        /* Horná lišta: všetko v jednom riadku, kompaktné Get Help a Spätná väzba úplne vpravo */
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) {{
            align-items: center !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) div[data-testid="stElementContainer"]:has(.vesper-topnav-hook),
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) div.element-container:has(.vesper-topnav-hook) {{
            display: none !important;
        }}
        @media (min-width: 768px) {{
            div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) {{
                flex-wrap: nowrap !important;
                gap: 0.42rem !important;
                width: 100% !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div {{
                flex: 0 1 auto !important;
                width: auto !important;
                min-width: 0 !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(3) {{
                flex: 1 1 0 !important;
                width: 0 !important;
                min-width: 0.25rem !important;
            }}
            div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(1),
            div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(2) {{
                flex: 0 0 auto !important;
                width: auto !important;
                min-width: max-content !important;
                display: flex !important;
                justify-content: flex-end !important;
            }}
        }}
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:not(:nth-last-child(1)):not(:nth-last-child(2)):not(:nth-last-child(3)) .stButton > button,
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:not(:nth-last-child(1)):not(:nth-last-child(2)):not(:nth-last-child(3)) button[data-testid="stPopoverButton"] {{
            padding: 0.42rem 0.95rem !important;
            white-space: nowrap !important;
            width: auto !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(1) .stButton,
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(2) .stButton {{
            display: flex !important;
            justify-content: flex-end !important;
            width: auto !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(1) .stButton > button,
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(2) .stButton > button {{
            font-size: 0.73rem !important;
            padding: 0.22rem 0.52rem !important;
            min-height: 1.85rem !important;
            height: 1.85rem !important;
            border-radius: 8px !important;
            width: auto !important;
            min-width: 0 !important;
            white-space: nowrap !important;
        }}
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(1) .stButton > button > div,
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(2) .stButton > button > div,
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(1) .stButton > button p,
        div[data-testid="stHorizontalBlock"]:has(.vesper-topnav-hook) > div:nth-last-child(2) .stButton > button p {{
            width: auto !important;
            font-size: 0.73rem !important;
            white-space: nowrap !important;
        }}

        /* Neviditeľný most pre automatickú synchronizáciu s IndexedDB, schránkou a Windows priečinkom (iba samotné bridge elementy) */
        div[data-testid="stElementContainer"]:has(.vesper-idb-bridge-hook),
        div.element-container:has(.vesper-idb-bridge-hook),
        div[data-testid="stElementContainer"]:has(textarea[aria-label="__vesper_idb_bridge__"]),
        div.element-container:has(textarea[aria-label="__vesper_idb_bridge__"]),
        div[data-testid="stElementContainer"]:has(textarea[aria-label="__vesper_idb_bridge__"]) + div[data-testid="stElementContainer"],
        div.element-container:has(textarea[aria-label="__vesper_idb_bridge__"]) + div.element-container,
        div[data-testid="stElementContainer"]:has(.vesper-clip-bridge-hook),
        div.element-container:has(.vesper-clip-bridge-hook),
        div[data-testid="stElementContainer"]:has(textarea[aria-label="__vesper_clip_bridge__"]),
        div.element-container:has(textarea[aria-label="__vesper_clip_bridge__"]),
        div[data-testid="stElementContainer"]:has(textarea[aria-label="__vesper_clip_bridge__"]) + div[data-testid="stElementContainer"],
        div.element-container:has(textarea[aria-label="__vesper_clip_bridge__"]) + div.element-container,
        div[data-testid="stElementContainer"]:has(.vesper-winfs-bridge-hook),
        div.element-container:has(.vesper-winfs-bridge-hook),
        div[data-testid="stElementContainer"]:has(textarea[aria-label="__vesper_winfs_bridge__"]),
        div.element-container:has(textarea[aria-label="__vesper_winfs_bridge__"]),
        div[data-testid="stElementContainer"]:has(textarea[aria-label="__vesper_winfs_bridge__"]) + div[data-testid="stElementContainer"],
        div.element-container:has(textarea[aria-label="__vesper_winfs_bridge__"]) + div.element-container {{
            position: fixed !important;
            left: -99999px !important;
            top: 0 !important;
            width: 1px !important;
            height: 1px !important;
            overflow: hidden !important;
            opacity: 0 !important;
            pointer-events: none !important;
            margin: 0 !important;
            padding: 0 !important;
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
        elif lang in ("mermaid", "mmd") or re.match(
            r"^(?:graph\s+(?:TD|TB|BT|RL|LR)|flowchart\s+(?:TD|TB|BT|RL|LR)|sequenceDiagram|classDiagram|stateDiagram|erDiagram|gantt|pie|mindmap)\b",
            code.lstrip(),
        ):
            kind = "mermaid"
            title = f"Mermaid Diagram #{idx}"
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
        "mermaid": "mmd",
        "mmd": "mmd",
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
def create_new_thread(persona_id: str = "architect", locale: str = "sk", incognito: bool = False) -> str:
    """Vytvorí novú prázdnu konverzáciu (bežnú alebo inkognito) a vráti jej ID."""
    tid = f"{'incog' if incognito else 'thread'}_{int(time.time() * 1000)}"
    p_info = get_persona_meta(persona_id)
    default_title = get_i18n(locale)["incognito_btn"] if incognito else get_i18n(locale)["new_chat"]
    st.session_state.vesper_threads[tid] = {
        "id": tid,
        "title": default_title,
        "persona": persona_id,
        "folder": p_info["folder"],
        "pinned": False,
        "web_search": False,
        "incognito": bool(incognito),
        "created_at": time.time(),
        "updated_at": time.time(),
        "messages": [],
    }
    st.session_state.vesper_active_thread = tid
    st.session_state.vesper_active_view = "chat"
    if not incognito:
        _write_query_params(get_active_workspace_id(), tid)
        save_workspace_to_db()
    return tid


def record_model_usage(model_name: str, latency_sec: float, mode: str = "chat") -> None:
    """Zaznamená výkon a použitie modelu pre analytický prehľad."""
    try:
        log = st.session_state.setdefault("vesper_usage_log", [])
        log.append(
            {
                "ts": time.time(),
                "model": str(model_name or DEFAULT_MODEL),
                "latency_sec": round(max(0.05, float(latency_sec or 0.1)), 2),
                "mode": str(mode or "chat"),
            }
        )
        if len(log) > 500:
            st.session_state["vesper_usage_log"] = log[-500:]
    except Exception:
        pass


def compute_usage_analytics(threads: Dict[str, Any], usage_log: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Vypočíta štatistiky rýchlosti a využitia modelov z logu alebo histórie rozhovorov."""
    records: List[Dict[str, Any]] = [r for r in (usage_log or []) if isinstance(r, dict) and r.get("model")]
    if not records:
        for tdata in (threads or {}).values():
            if not isinstance(tdata, dict) or tdata.get("incognito"):
                continue
            for m in tdata.get("messages", []):
                if m.get("role") == "assistant" and m.get("used_model") and isinstance(m.get("latency_sec"), (int, float)):
                    records.append(
                        {
                            "ts": m.get("timestamp", time.time()),
                            "model": m["used_model"],
                            "latency_sec": float(m["latency_sec"]),
                            "mode": "chat",
                        }
                    )
    if not records:
        return {
            "total_count": 0,
            "avg_latency": 0.0,
            "min_latency": 0.0,
            "top_model": "-",
            "model_counts": [],
            "model_avg_latencies": [],
            "recent_rows": [],
        }

    counts: Dict[str, int] = {}
    lat_sums: Dict[str, float] = {}
    all_lats: List[float] = []
    for rec in records:
        m_id = str(rec.get("model", "unknown"))
        lat = float(rec.get("latency_sec", 0.0))
        counts[m_id] = counts.get(m_id, 0) + 1
        lat_sums[m_id] = lat_sums.get(m_id, 0.0) + lat
        all_lats.append(lat)

    sorted_counts = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    avg_lats = [(m_id, round(lat_sums[m_id] / counts[m_id], 2)) for m_id, _ in sorted_counts]
    recent = sorted(records, key=lambda r: float(r.get("ts", 0.0)), reverse=True)[:10]

    return {
        "total_count": len(records),
        "avg_latency": round(sum(all_lats) / len(all_lats), 2),
        "min_latency": round(min(all_lats), 2),
        "top_model": sorted_counts[0][0],
        "model_counts": sorted_counts,
        "model_avg_latencies": avg_lats,
        "recent_rows": recent,
    }


def _extract_uploaded_diff_text(up_file: Any) -> str:
    """Bezpečne načíta text z nahraného súboru (.txt, kód, .docx, .pdf) pre Diff porovnávač."""
    if up_file is None:
        return ""
    raw_b = up_file.getvalue()
    fname = (getattr(up_file, "name", "") or "").lower()
    if fname.endswith(".docx") and HAS_DOCX and _py_docx is not None:
        try:
            doc = _py_docx.Document(io.BytesIO(raw_b))
            return "\n".join(p.text for p in doc.paragraphs)
        except Exception:
            pass
    if fname.endswith(".pdf") or getattr(up_file, "type", "") == "application/pdf":
        extracted = _extract_pdf_pages_numbered(raw_b, max_chars=40000)
        if extracted.strip():
            return extracted
        # Čistý Python fallback pre jednoduché ne-komprimované PDF textové operátory
        raw_hits = re.findall(rb"\(([^()\r\n]{2,200})\)\s*T[jJ]", raw_b)
        if raw_hits:
            decoded = [h.decode("latin-1", errors="ignore").replace("\\(", "(").replace("\\)", ")") for h in raw_hits]
            joined = "\n".join(x.strip() for x in decoded if x.strip())
            if len(joined) > 20:
                return joined[:40000]
        # Ak je PDF skenované bez textovej vrstvy a je dostupný Gemini kľúč, vytiahne čistý text
        p_keys = get_all_gemini_api_keys()
        if p_keys and HAS_GENAI and genai is not None and types is not None:
            try:
                p_res = _pl_run_text(
                    p_keys,
                    "Extract the complete verbatim plain text from this PDF preserving line breaks and numbered clauses. Output ONLY the extracted text.",
                    pdf_bytes=raw_b,
                    persona="analyst",
                )
                if p_res.get("ok") and p_res.get("text", "").strip():
                    return p_res["text"].strip()[:40000]
            except Exception:
                pass
    return raw_b.decode("utf-8", errors="ignore")


def compute_diff_stats_and_html(text_a: str, text_b: str, theme: str = "dark") -> Tuple[int, int, int, str]:
    """Vypočíta rozdiely medzi dvoma textami a vykreslí prehľadný HTML diff."""
    lines_a = (text_a or "").splitlines()
    lines_b = (text_b or "").splitlines()
    sm = difflib.SequenceMatcher(None, lines_a, lines_b)

    added_n = 0
    removed_n = 0
    same_n = 0
    rows_html: List[str] = []

    bg = "#0B0D10" if theme == "dark" else "#FAF9F6"
    fg = "#F4F4F5" if theme == "dark" else "#1C1917"
    muted = "#71717A"
    border = "rgba(255,255,255,0.08)" if theme == "dark" else "rgba(0,0,0,0.08)"

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for off in range(i2 - i1):
                same_n += 1
                ln_a = i1 + off + 1
                ln_b = j1 + off + 1
                txt = html_lib.escape(lines_a[i1 + off]) or "&nbsp;"
                rows_html.append(
                    f"<tr><td class='ln'>{ln_a}</td><td class='ln'>{ln_b}</td><td class='sig'> </td><td class='code'>{txt}</td></tr>"
                )
        elif tag in ("replace", "delete"):
            for off in range(i2 - i1):
                removed_n += 1
                ln_a = i1 + off + 1
                txt = html_lib.escape(lines_a[i1 + off]) or "&nbsp;"
                rows_html.append(
                    f"<tr class='del'><td class='ln'>{ln_a}</td><td class='ln'></td><td class='sig'>-</td><td class='code'>{txt}</td></tr>"
                )
            if tag == "replace":
                for off in range(j2 - j1):
                    added_n += 1
                    ln_b = j1 + off + 1
                    txt = html_lib.escape(lines_b[j1 + off]) or "&nbsp;"
                    rows_html.append(
                        f"<tr class='add'><td class='ln'></td><td class='ln'>{ln_b}</td><td class='sig'>+</td><td class='code'>{txt}</td></tr>"
                    )
        elif tag == "insert":
            for off in range(j2 - j1):
                added_n += 1
                ln_b = j1 + off + 1
                txt = html_lib.escape(lines_b[j1 + off]) or "&nbsp;"
                rows_html.append(
                    f"<tr class='add'><td class='ln'></td><td class='ln'>{ln_b}</td><td class='sig'>+</td><td class='code'>{txt}</td></tr>"
                )

    doc_html = (
        "<!DOCTYPE html><html><head><meta charset='UTF-8' />"
        f"<style>body{{margin:0;background:{bg};color:{fg};font-family:'JetBrains Mono',ui-monospace,monospace;font-size:12px;}}"
        f"table{{width:100%;border-collapse:collapse;}}td{{padding:2px 8px;vertical-align:top;border-bottom:1px solid {border};}}"
        f"td.ln{{width:36px;text-align:right;color:{muted};user-select:none;}}td.sig{{width:18px;text-align:center;font-weight:700;user-select:none;}}"
        "td.code{white-space:pre-wrap;word-break:break-word;}"
        "tr.add{background:rgba(16,185,129,0.16);}tr.add td.sig{color:#34D399;}"
        "tr.del{background:rgba(239,68,68,0.16);}tr.del td.sig{color:#F87171;}"
        "</style></head><body><table>"
        + "".join(rows_html)
        + "</table></body></html>"
    )
    return added_n, removed_n, same_n, doc_html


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

    brand_ctx = build_brand_kit_context()
    if brand_ctx:
        blocks.append(brand_ctx)

    return "\n\n".join(blocks)


def build_brand_kit_context() -> str:
    """Vráti inštrukcie Firemného Brand Kitu pre HTML/SVG, texty a prezentácie, ak je aktívny."""
    bk = st.session_state.get("vesper_brand_kit", {})
    if not isinstance(bk, dict) or not bk.get("enabled"):
        return ""
    b_name = str(bk.get("name") or "Brand").strip()
    b_prim = str(bk.get("primary") or "#1E293B").strip()
    b_acc = str(bk.get("accent") or "#F59E0B").strip()
    b_tone = str(bk.get("tone") or "Modern, crisp, executive").strip()
    return (
        f"FIREMNÝ BRAND KIT (POVINNÝ DIZAJN A TÓN):\n"
        f"- Značka: {b_name}\n"
        f"- Primárna farba: {b_prim} | Akcentová farba: {b_acc}\n"
        f"- Tón a štýl: {b_tone}\n"
        f"Pri tvorbe akéhokoľvek HTML, CSS, SVG, grafov alebo textov používaj túto farebnú paletu a štýl komunikácie."
    )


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


def should_handle_as_video_request(prompt_text: str) -> bool:
    """Rozpozná explicitnú požiadavku na vygenerovanie videa (/video alebo príkaz na tvorbu klipu)."""
    low = (prompt_text or "").strip().lower()
    if not low:
        return False
    if re.match(r"^/(?:video|mp4|klip|animacia)\b", low):
        return True
    patterns = (
        r"\b(vytvor|vygeneruj|natoc|natoč|sprav|urob)\b.{0,24}\b(video|videoklip|animaciu|animáciu|reels|klip)\b",
        r"\b(create|generate|make|render)\b.{0,24}\b(video|video clip|animation|reel)\b",
        r"\b(vytvoř|vygeneruj|udělej)\b.{0,24}\b(video|videoklip|animaci)\b",
    )
    return any(re.search(pat, low) for pat in patterns)


def _extract_video_from_interaction_payload(payload: Dict[str, Any]) -> Tuple[Optional[bytes], str]:
    """Vytiahne binárne MP4 video a MIME typ z JSON odpovede Interactions API."""
    if not isinstance(payload, dict):
        return None, "video/mp4"
    cand_objs: List[Dict[str, Any]] = []
    if isinstance(payload.get("output_video"), dict):
        cand_objs.append(payload["output_video"])
    for key_arr in ("outputs", "steps", "content"):
        items = payload.get(key_arr)
        if isinstance(items, list):
            for it in items:
                if isinstance(it, dict):
                    cand_objs.append(it)
                    sub = it.get("content")
                    if isinstance(sub, list):
                        cand_objs.extend(s for s in sub if isinstance(s, dict))
    for obj in cand_objs:
        otype = str(obj.get("type") or "").lower()
        omime = str(obj.get("mime_type") or obj.get("mimeType") or "video/mp4")
        if otype == "video" or omime.startswith("video/"):
            b64_data = obj.get("data")
            if isinstance(b64_data, str) and b64_data.strip():
                try:
                    return base64.b64decode(b64_data), omime
                except Exception:
                    pass
            vid_uri = obj.get("uri")
            if isinstance(vid_uri, str) and vid_uri.startswith("http"):
                try:
                    req = urllib.request.Request(vid_uri, headers={"User-Agent": "VesperApp/1.0"})
                    with urllib.request.urlopen(req, timeout=30) as r:
                        return r.read(), omime
                except Exception:
                    pass
    return None, "video/mp4"


def generate_vesper_video(
    api_keys: List[str],
    prompt: str,
    source_image_bytes: Optional[bytes] = None,
    source_image_mime: Optional[str] = None,
    aspect_ratio: str = "16:9",
    duration_sec: int = 8,
    resolution: str = "720p",
    locale: str = "sk",
) -> Dict[str, Any]:
    """Vygeneruje MP4 video pomocou Gemini Interactions API (gemini-omni-1.2-flash) alebo Veo."""
    if not api_keys:
        return {"ok": False, "error": "Chýba platný API kľúč Gemini.", "needs_paid_key": False}

    clean_prompt = re.sub(r"^/(?:video|mp4|klip|animacia)\s*", "", prompt.strip(), flags=re.I).strip() or prompt.strip()
    dur_clamped = max(3, min(15, int(duration_sec or 8)))
    dur_str = f"{dur_clamped}s"
    ratio = aspect_ratio if aspect_ratio in ("16:9", "9:16") else "16:9"
    res_val = resolution if resolution in ("360p", "720p", "1080p") else "720p"
    errors: List[str] = []
    needs_paid = False
    t_start = time.perf_counter()

    # 1. Interactions API (gemini-omni-1.2-flash) cez v1beta REST endpoint
    if source_image_bytes:
        input_payload: Any = [
            {
                "type": "image",
                "mime_type": source_image_mime or "image/png",
                "data": base64.b64encode(source_image_bytes).decode("ascii"),
            },
            {"type": "text", "text": clean_prompt},
        ]
    else:
        input_payload = clean_prompt

    inter_body = json.dumps(
        {
            "model": "gemini-omni-1.2-flash",
            "input": input_payload,
            "background": False,
            "store": False,
            "stream": False,
            "response_format": {
                "type": "video",
                "aspect_ratio": ratio,
                "duration": dur_str,
                "resolution": res_val,
            },
        }
    ).encode("utf-8")

    for key in api_keys:
        try:
            req = urllib.request.Request(
                "https://generativelanguage.googleapis.com/v1beta/interactions",
                data=inter_body,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": key,
                    "User-Agent": "aistudio-build",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=240) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            # Ak odpoveď beží asynchrónne, krátko dopollujeme stav
            inter_id = data.get("id")
            status = str(data.get("status") or "").lower()
            poll_tries = 0
            while inter_id and status in ("in_progress", "pending", "queued") and poll_tries < 24:
                time.sleep(5)
                poll_tries += 1
                p_req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/interactions/{urllib.parse.quote(str(inter_id))}",
                    headers={"x-goog-api-key": key, "User-Agent": "aistudio-build"},
                )
                with urllib.request.urlopen(p_req, timeout=30) as p_resp:
                    data = json.loads(p_resp.read().decode("utf-8", errors="ignore"))
                status = str(data.get("status") or "").lower()
            vid_bytes, vid_mime = _extract_video_from_interaction_payload(data)
            if vid_bytes:
                return {
                    "ok": True,
                    "video_bytes": vid_bytes,
                    "video_mime": vid_mime,
                    "model": "gemini-omni-1.2-flash",
                    "latency_sec": round(max(0.1, time.perf_counter() - t_start), 2),
                }
            if status == "failed":
                errors.append(f"gemini-omni-1.2-flash: {data.get('error') or 'Video generation failed'}")
        except urllib.error.HTTPError as http_exc:
            err_body = ""
            try:
                err_body = http_exc.read().decode("utf-8", errors="ignore")[:320]
            except Exception:
                err_body = str(http_exc)
            low_e = err_body.lower()
            if http_exc.code in (402, 403, 429) or "billing" in low_e or "paid" in low_e or "quota" in low_e:
                needs_paid = True
            errors.append(f"gemini-omni-1.2-flash (HTTP {http_exc.code}): {err_body}")
        except Exception as exc:
            errors.append(f"gemini-omni-1.2-flash: {exc}")

    # 2. Záložná cesta cez Veo SDK (`client.models.generate_videos`), ak ju SDK podporuje
    if HAS_GENAI and genai is not None and types is not None:
        for veo_model in ("veo-3.0-generate-001", "veo-2.0-generate-001"):
            for key in api_keys:
                try:
                    client = get_cached_genai_client(key) or genai.Client(api_key=key)
                    if not hasattr(client.models, "generate_videos"):
                        break
                    gv_kwargs: Dict[str, Any] = {"model": veo_model, "prompt": clean_prompt}
                    if source_image_bytes and hasattr(types, "Image"):
                        gv_kwargs["image"] = types.Image(
                            image_bytes=source_image_bytes,
                            mime_type=source_image_mime or "image/png",
                        )
                    if hasattr(types, "GenerateVideosConfig"):
                        gv_kwargs["config"] = types.GenerateVideosConfig(
                            aspect_ratio=ratio,
                            number_of_videos=1,
                        )
                    op = client.models.generate_videos(**gv_kwargs)
                    polls = 0
                    while not getattr(op, "done", False) and polls < 30:
                        time.sleep(5)
                        polls += 1
                        op = client.operations.get(op)
                    op_res = getattr(op, "response", None) or getattr(op, "result", None)
                    gen_vids = getattr(op_res, "generated_videos", None) or []
                    if gen_vids:
                        v_obj = getattr(gen_vids[0], "video", None)
                        v_bytes = getattr(v_obj, "video_bytes", None)
                        if not v_bytes and v_obj is not None and hasattr(client, "files"):
                            v_bytes = client.files.download(file=v_obj)
                        if v_bytes:
                            return {
                                "ok": True,
                                "video_bytes": bytes(v_bytes),
                                "video_mime": "video/mp4",
                                "model": veo_model,
                                "latency_sec": round(max(0.1, time.perf_counter() - t_start), 2),
                            }
                except Exception as exc:
                    err_s = str(exc)
                    low_s = err_s.lower()
                    if "billing" in low_s or "403" in low_s or "429" in low_s or "quota" in low_s:
                        needs_paid = True
                    errors.append(f"{veo_model}: {err_s[:260]}")
                    if "404" in low_s or "not found" in low_s or "not supported" in low_s:
                        break

    return {
        "ok": False,
        "error": "\n".join(errors[:4]) or "Video generation failed.",
        "needs_paid_key": needs_paid,
    }


def _build_html5_video_studio_player(scene_spec: Dict[str, Any], aspect_ratio: str = "16:9") -> str:
    """Vytvorí plynulý 60fps HTML5 Canvas video prehrávač s časovou osou a exportom do .webm."""
    title = html_lib.escape(str(scene_spec.get("title") or "Vesper Motion Studio"))
    bg_hex = "#" + _norm_hex_no_hash(str(scene_spec.get("bg_hex") or "#090D16"), "090D16")
    accent_hex = "#" + _norm_hex_no_hash(str(scene_spec.get("accent_hex") or "#14B8A6"), "14B8A6")
    sec_hex = "#" + _norm_hex_no_hash(str(scene_spec.get("secondary_hex") or "#6366F1"), "6366F1")
    raw_scenes = scene_spec.get("scenes") if isinstance(scene_spec.get("scenes"), list) else []
    clean_scenes: List[Dict[str, Any]] = []
    for idx, sc in enumerate(raw_scenes[:8]):
        if not isinstance(sc, dict):
            continue
        clean_scenes.append(
            {
                "headline": str(sc.get("headline") or f"Scene {idx + 1}")[:70],
                "caption": str(sc.get("caption") or "")[:150],
                "motif": str(sc.get("motif") or ("orbit" if idx % 2 == 0 else "waves")).lower(),
                "duration_s": max(2.0, min(8.0, float(sc.get("duration_s") or 3.0))),
            }
        )
    if not clean_scenes:
        clean_scenes = [
            {"headline": str(scene_spec.get("title") or "Vesper Motion"), "caption": "Cinematic Storyboard", "motif": "orbit", "duration_s": 3.5},
            {"headline": "Dynamic Visual Flow", "caption": "Generated in HTML5 Canvas Studio", "motif": "waves", "duration_s": 3.5},
        ]

    is_vertical = aspect_ratio == "9:16"
    cw, ch = (540, 960) if is_vertical else (960, 540)
    scenes_json = json.dumps(clean_scenes, ensure_ascii=False)

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:#07090E; color:#F4F4F5; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; padding:12px; display:flex; flex-direction:column; align-items:center; }}
  .wrap {{ width:100%; max-width:{'420px' if is_vertical else '880px'}; background:#11151E; border:1px solid #262C3A; border-radius:14px; overflow:hidden; box-shadow:0 18px 40px rgba(0,0,0,0.45); }}
  canvas {{ display:block; width:100%; height:auto; background:{bg_hex}; }}
  .ctrl {{ display:flex; align-items:center; gap:8px; padding:10px 12px; background:#141923; border-top:1px solid #262C3A; flex-wrap:wrap; }}
  button {{ background:#1E2533; color:#F4F4F5; border:1px solid #323B4E; border-radius:8px; padding:6px 11px; font-size:12px; font-weight:600; cursor:pointer; }}
  button.prim {{ background:{accent_hex}; border-color:{accent_hex}; color:#071014; }}
  button.rec {{ background:#DC2626; border-color:#DC2626; color:#FFFFFF; }}
  input[type=range] {{ flex:1; min-width:110px; accent-color:{accent_hex}; }}
  .tc {{ font-family:ui-monospace,monospace; font-size:12px; color:#A1A1AA; }}
</style></head><body>
<div class="wrap">
  <canvas id="cv" width="{cw}" height="{ch}"></canvas>
  <div class="ctrl">
    <button class="prim" id="btnPlay">⏸ Pause</button>
    <button id="btnRestart">↺ Restart</button>
    <input type="range" id="scrub" min="0" max="1000" value="0">
    <span class="tc" id="tc">00:00 / 00:00</span>
    <button id="btnRec">⏺️ Export .webm</button>
  </div>
</div>
<script>
const scenes = {scenes_json};
const BG = {json.dumps(bg_hex)};
const ACC = {json.dumps(accent_hex)};
const SEC = {json.dumps(sec_hex)};
const W = {cw}, H = {ch};
const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
const btnPlay = document.getElementById('btnPlay');
const btnRestart = document.getElementById('btnRestart');
const btnRec = document.getElementById('btnRec');
const scrub = document.getElementById('scrub');
const tcEl = document.getElementById('tc');

let accTimes = [], totalDur = 0;
scenes.forEach(s => {{ accTimes.push(totalDur); totalDur += s.duration_s; }});
const particles = Array.from({{length: 36}}, (_, i) => ({{
  x: (i * 97) % W, y: (i * 61) % H, r: 1.5 + (i % 4), sp: 0.4 + (i % 5) * 0.25
}}));

let t = 0, playing = true, lastTs = performance.now();
function fmt(s) {{
  const m = Math.floor(s / 60), sec = Math.floor(s % 60);
  return String(m).padStart(2,'0') + ':' + String(sec).padStart(2,'0');
}}
function wrapLines(text, maxW) {{
  const words = (text || '').split(/\\s+/).filter(Boolean);
  const lines = []; let cur = '';
  for (const w of words) {{
    const test = cur ? cur + ' ' + w : w;
    if (ctx.measureText(test).width > maxW && cur) {{ lines.push(cur); cur = w; }}
    else cur = test;
  }}
  if (cur) lines.push(cur);
  return lines.slice(0, 4);
}}
function drawScene(nowT) {{
  let sIdx = 0;
  for (let i = scenes.length - 1; i >= 0; i--) {{
    if (nowT >= accTimes[i]) {{ sIdx = i; break; }}
  }}
  const sc = scenes[sIdx];
  const localT = nowT - accTimes[sIdx];
  const p = Math.min(1, localT / Math.max(0.1, sc.duration_s));
  const fade = Math.min(1, p * 4.5) * Math.min(1, (1 - p) * 5.0 + 0.15);

  ctx.fillStyle = BG;
  ctx.fillRect(0, 0, W, H);

  // Ambient glow gradient with gentle Ken-Burns drift
  const gx = W * (0.35 + 0.3 * Math.sin(nowT * 0.55));
  const gy = H * (0.38 + 0.2 * Math.cos(nowT * 0.42));
  const grd = ctx.createRadialGradient(gx, gy, 20, gx, gy, Math.max(W, H) * 0.65);
  grd.addColorStop(0, ACC + '3D');
  grd.addColorStop(0.5, SEC + '22');
  grd.addColorStop(1, 'transparent');
  ctx.fillStyle = grd;
  ctx.fillRect(0, 0, W, H);

  // Floating particles
  ctx.fillStyle = '#FFFFFF33';
  particles.forEach((pt, idx) => {{
    const px = (pt.x + nowT * 28 * pt.sp) % W;
    const py = (pt.y + Math.sin(nowT + idx) * 18 + H) % H;
    ctx.beginPath(); ctx.arc(px, py, pt.r, 0, Math.PI * 2); ctx.fill();
  }});

  // Animated background motif
  ctx.save();
  ctx.globalAlpha = 0.28 * fade;
  ctx.strokeStyle = ACC;
  ctx.lineWidth = 2.2;
  if (sc.motif.includes('wave')) {{
    for (let k = 0; k < 4; k++) {{
      ctx.beginPath();
      for (let x = 0; x <= W; x += 24) {{
        const y = H * 0.62 + k * 24 + Math.sin(x * 0.012 + nowT * 2.1 + k) * 34;
        if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.stroke();
    }}
  }} else if (sc.motif.includes('bar')) {{
    const cnt = 14, bw = W * 0.035;
    for (let b = 0; b < cnt; b++) {{
      const bh = (0.18 + 0.28 * Math.abs(Math.sin(nowT * 2.4 + b * 0.6))) * H;
      ctx.fillStyle = b % 2 === 0 ? ACC : SEC;
      ctx.fillRect(W * 0.14 + b * (bw * 1.45), H * 0.84 - bh, bw, bh);
    }}
  }} else {{
    for (let r = 1; r <= 3; r++) {{
      ctx.beginPath();
      ctx.arc(W * 0.5, H * 0.45, 75 * r + Math.sin(nowT * 1.6 + r) * 14, 0, Math.PI * 2);
      ctx.stroke();
    }}
  }}
  ctx.restore();

  // Kinetic Typography
  ctx.save();
  ctx.globalAlpha = Math.max(0.05, Math.min(1, fade));
  const slideY = (1 - Math.min(1, p * 3.5)) * 22;
  ctx.fillStyle = ACC;
  ctx.font = '700 ' + Math.round(W * 0.022) + 'px ui-monospace, monospace';
  ctx.textAlign = 'center';
  ctx.fillText('0' + (sIdx + 1) + ' / 0' + scenes.length, W / 2, H * 0.34 + slideY);

  ctx.fillStyle = '#FFFFFF';
  const headPx = Math.round(W * (W < H ? 0.072 : 0.052));
  ctx.font = '800 ' + headPx + 'px -apple-system, BlinkMacSystemFont, sans-serif';
  const hLines = wrapLines(sc.headline, W * 0.82);
  hLines.forEach((ln, li) => {{
    ctx.fillText(ln, W / 2, H * 0.45 + slideY + li * (headPx * 1.18));
  }});

  ctx.fillStyle = '#CBD5E1';
  const capPx = Math.round(W * (W < H ? 0.038 : 0.026));
  ctx.font = '400 ' + capPx + 'px -apple-system, BlinkMacSystemFont, sans-serif';
  const cLines = wrapLines(sc.caption, W * 0.78);
  const capStart = H * 0.45 + slideY + hLines.length * (headPx * 1.18) + 18;
  cLines.forEach((ln, li) => {{
    ctx.fillText(ln, W / 2, capStart + li * (capPx * 1.32));
  }});
  ctx.restore();

  // Bottom progress stripe inside frame
  ctx.fillStyle = ACC;
  ctx.fillRect(0, H - 5, W * (nowT / Math.max(0.1, totalDur)), 5);
}}
function loop(ts) {{
  const dt = Math.min(0.1, (ts - lastTs) / 1000);
  lastTs = ts;
  if (playing) {{
    t = (t + dt) % totalDur;
    scrub.value = Math.round((t / totalDur) * 1000);
    tcEl.textContent = fmt(t) + ' / ' + fmt(totalDur);
  }}
  drawScene(t);
  requestAnimationFrame(loop);
}}
btnPlay.onclick = () => {{ playing = !playing; btnPlay.textContent = playing ? '⏸ Pause' : '▶ Play'; }};
btnRestart.onclick = () => {{ t = 0; playing = true; btnPlay.textContent = '⏸ Pause'; }};
scrub.oninput = () => {{ t = (Number(scrub.value) / 1000) * totalDur; tcEl.textContent = fmt(t) + ' / ' + fmt(totalDur); drawScene(t); }};

let recorder = null;
btnRec.onclick = () => {{
  if (recorder && recorder.state === 'recording') return;
  if (typeof cv.captureStream !== 'function' || typeof MediaRecorder === 'undefined') {{
    btnRec.textContent = 'Not supported in browser'; return;
  }}
  const stream = cv.captureStream(30);
  const mime = MediaRecorder.isTypeSupported('video/webm;codecs=vp9') ? 'video/webm;codecs=vp9' : 'video/webm';
  recorder = new MediaRecorder(stream, {{ mimeType: mime }});
  const chunks = [];
  recorder.ondataavailable = (e) => {{ if (e.data && e.data.size) chunks.push(e.data); }};
  recorder.onstop = () => {{
    const blob = new Blob(chunks, {{ type: 'video/webm' }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'vesper_motion_video.webm'; a.click();
    btnRec.classList.remove('rec');
    btnRec.textContent = '⏺️ Export .webm';
  }};
  t = 0; playing = true; btnPlay.textContent = '⏸ Pause';
  btnRec.classList.add('rec');
  btnRec.textContent = '⏺️ Recording...';
  recorder.start();
  setTimeout(() => {{ if (recorder && recorder.state === 'recording') recorder.stop(); }}, Math.round(totalDur * 1000));
}};
requestAnimationFrame(loop);
</script></body></html>"""


def generate_vesper_animated_video_html(
    api_keys: List[str],
    prompt: str,
    aspect_ratio: str = "16:9",
    duration_sec: int = 12,
    locale: str = "sk",
) -> Dict[str, Any]:
    """Vygeneruje multi-scénové animované HTML5 video (s exportom do .webm) cez bežný Gemini textový model."""
    if not api_keys:
        return {"ok": False, "error": "Chýba platný API kľúč Gemini."}
    clean_prompt = re.sub(r"^/(?:video|mp4|klip|animacia)\s*", "", prompt.strip(), flags=re.I).strip() or prompt.strip()
    lang_name = get_language_name(locale)
    scene_dur = max(2.5, round(float(duration_sec or 12) / 4.0, 1))
    sys_prompt = (
        f"Create a 4-scene cinematic motion-graphics video storyboard in {lang_name} about: {clean_prompt[:3000]}.\n"
        f"Return ONLY valid JSON: "
        f"{{\"title\":\"...\",\"bg_hex\":\"#0B0F1A\",\"accent_hex\":\"#14B8A6\",\"secondary_hex\":\"#6366F1\","
        f"\"scenes\":[{{\"headline\":\"...\",\"caption\":\"...\",\"motif\":\"orbit|waves|bars\",\"duration_s\":{scene_dur}}}]}}"
    )
    res = _pl_run_text(api_keys, sys_prompt, persona="writer")
    if not res.get("ok"):
        return {"ok": False, "error": res.get("error", "Generation error")}
    parsed = _parse_json_from_llm(res["text"])
    if not isinstance(parsed, dict) or not isinstance(parsed.get("scenes"), list):
        parsed = {
            "title": clean_prompt[:48],
            "bg_hex": "#090D16",
            "accent_hex": "#14B8A6",
            "secondary_hex": "#6366F1",
            "scenes": [
                {"headline": clean_prompt[:55], "caption": res["text"][:130], "motif": "orbit", "duration_s": scene_dur},
                {"headline": "Vesper Motion Studio", "caption": "Interactive Animated Sequence", "motif": "waves", "duration_s": scene_dur},
            ],
        }
    html_code = _build_html5_video_studio_player(parsed, aspect_ratio=aspect_ratio)
    return {
        "ok": True,
        "html": html_code,
        "spec": parsed,
        "model": res.get("model", DEFAULT_MODEL),
        "latency_sec": res.get("latency_sec", 0.5),
    }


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


def _build_workspace_backup_dict(include_exported_at: bool = True) -> Dict[str, Any]:
    """Vytvorí serializovateľný slovník pracovného priestoru (bez veľkých binárnych súborov)."""
    serializable_threads: Dict[str, Any] = {}
    for tid, tdata in st.session_state.vesper_threads.items():
        if not isinstance(tdata, dict) or tdata.get("incognito"):
            continue
        clean_msgs = []
        for m in tdata.get("messages", []):
            if not isinstance(m, dict):
                continue
            item = {
                "id": m.get("id"),
                "role": m.get("role"),
                "content": m.get("content", ""),
                "timestamp": m.get("timestamp", time.time()),
                "persona": m.get("persona", "general"),
                "sources": m.get("sources", []),
                "file_name": m.get("file_name"),
            }
            if m.get("used_model"):
                item["used_model"] = m.get("used_model")
            if isinstance(m.get("latency_sec"), (int, float)):
                item["latency_sec"] = m.get("latency_sec")
            if m.get("ab_candidates"):
                item["ab_candidates"] = m.get("ab_candidates")
            clean_msgs.append(item)
        serializable_threads[tid] = {
            **tdata,
            "messages": clean_msgs,
        }

    active_t = st.session_state.get("vesper_active_thread", "thread_welcome")
    if active_t not in serializable_threads:
        active_t = next(iter(serializable_threads.keys()), "thread_welcome")

    doc: Dict[str, Any] = {
        "vesper_backup_version": 1,
        "prefs": st.session_state.vesper_prefs,
        "knowledge": st.session_state.vesper_knowledge,
        "custom_folders": st.session_state.get("vesper_custom_folders", {}),
        "custom_workflows": st.session_state.get("vesper_custom_workflows", []),
        "custom_personas": st.session_state.get("vesper_custom_personas", {}),
        "bookmarks": st.session_state.get("vesper_bookmarks", [])[:200],
        "brand_kit": st.session_state.get("vesper_brand_kit", {}),
        "web_watches": st.session_state.get("vesper_web_watches", [])[:40],
        "flashcards": st.session_state.get("vesper_flashcards", [])[:200],
        "pipelines": st.session_state.get("vesper_pipelines", [])[:40],
        "slash_packs": st.session_state.get("vesper_slash_packs", [])[:60],
        "feedback_log": st.session_state.get("vesper_feedback_log", [])[-50:],
        "briefing_items": st.session_state.get("vesper_briefing_items", []),
        "usage_log": st.session_state.get("vesper_usage_log", [])[-500:],
        "habits": st.session_state.get("vesper_habits", [])[:80],
        "habit_logs": st.session_state.get("vesper_habit_logs", {}),
        "dynamic_i18n": st.session_state.get("vesper_dynamic_i18n", {}),
        "active_thread": active_t,
        "threads": serializable_threads,
    }
    if include_exported_at:
        doc["exported_at"] = datetime.now().isoformat()
    return doc


def build_workspace_backup_json() -> str:
    """Exportuje vlákna, pamäť, vlastné priečinky aj nastavenia."""
    return json.dumps(_build_workspace_backup_dict(include_exported_at=True), ensure_ascii=False, indent=2)


def build_browser_vault_json() -> str:
    """Kompaktný deterministický JSON payload pre automatické ukladanie do IndexedDB prehliadača."""
    return json.dumps(_build_workspace_backup_dict(include_exported_at=False), ensure_ascii=False, separators=(",", ":"))


def _workspace_has_persistent_content() -> bool:
    """Zistí, či má aktuálny pracovný priestor reálne používateľské dáta na zálohu."""
    threads = st.session_state.get("vesper_threads", {})
    non_incog = [
        th for th in threads.values()
        if isinstance(th, dict) and not th.get("incognito")
    ]
    if len(non_incog) > 1:
        return True
    for th in non_incog:
        if th.get("messages") or th.get("todos"):
            return True
    if any(
        bool(st.session_state.get(k))
        for k in (
            "vesper_custom_folders",
            "vesper_custom_workflows",
            "vesper_custom_personas",
            "vesper_bookmarks",
            "vesper_web_watches",
            "vesper_flashcards",
            "vesper_pipelines",
            "vesper_feedback_log",
            "vesper_habit_logs",
        )
    ):
        return True
    habits = st.session_state.get("vesper_habits", [])
    if isinstance(habits, list) and (
        len(habits) > 3 or any(isinstance(h, dict) and not str(h.get("id", "")).startswith("hb_") for h in habits)
    ):
        return True
    kn = st.session_state.get("vesper_knowledge", [])
    default_kn_ids = {"kn_stack", "kn_clarity"}
    if any(isinstance(item, dict) and item.get("id") not in default_kn_ids for item in kn):
        return True
    prefs = st.session_state.get("vesper_prefs", {})
    if prefs.get("tutorial_done") or prefs.get("custom_instructions") or prefs.get("user_name"):
        return True
    return False


def restore_workspace_from_json(raw_json: str) -> Tuple[bool, str]:
    """Obnoví pracovný priestor z nahratého JSON súboru zálohy alebo z prehliadača."""
    try:
        data = json.loads(raw_json)
        if not isinstance(data, dict) or "threads" not in data:
            return False, "Neplatný formát zálohy Vesper."

        if isinstance(data.get("prefs"), dict):
            merged_p = _default_prefs()
            merged_p.update(data["prefs"])
            st.session_state.vesper_prefs = merged_p
        if isinstance(data.get("knowledge"), list):
            st.session_state.vesper_knowledge = data["knowledge"]
        if isinstance(data.get("custom_folders"), dict):
            st.session_state.vesper_custom_folders = data["custom_folders"]
        if isinstance(data.get("custom_workflows"), list):
            st.session_state.vesper_custom_workflows = data["custom_workflows"]
        if isinstance(data.get("custom_personas"), dict):
            st.session_state.vesper_custom_personas = data["custom_personas"]
        if isinstance(data.get("bookmarks"), list):
            st.session_state.vesper_bookmarks = data["bookmarks"]
        if isinstance(data.get("brand_kit"), dict):
            st.session_state.vesper_brand_kit = data["brand_kit"]
        if isinstance(data.get("web_watches"), list):
            st.session_state.vesper_web_watches = data["web_watches"]
        if isinstance(data.get("flashcards"), list):
            st.session_state.vesper_flashcards = data["flashcards"]
        if isinstance(data.get("pipelines"), list):
            st.session_state.vesper_pipelines = data["pipelines"]
        if isinstance(data.get("slash_packs"), list):
            st.session_state.vesper_slash_packs = data["slash_packs"]
        if isinstance(data.get("feedback_log"), list):
            st.session_state.vesper_feedback_log = data["feedback_log"]
        if isinstance(data.get("briefing_items"), list):
            st.session_state.vesper_briefing_items = data["briefing_items"]
        if isinstance(data.get("usage_log"), list):
            st.session_state.vesper_usage_log = data["usage_log"]
        if isinstance(data.get("habits"), list):
            st.session_state.vesper_habits = data["habits"]
        if isinstance(data.get("habit_logs"), dict):
            st.session_state.vesper_habit_logs = data["habit_logs"]
        if isinstance(data.get("dynamic_i18n"), dict):
            st.session_state["vesper_dynamic_i18n"] = data["dynamic_i18n"]
        if isinstance(data.get("threads"), dict) and data["threads"]:
            st.session_state.vesper_threads = data["threads"]
            saved_active = data.get("active_thread")
            first_id = saved_active if saved_active in data["threads"] else next(iter(data["threads"].keys()))
            st.session_state.vesper_active_thread = first_id
            if any(isinstance(th, dict) and th.get("messages") for th in data["threads"].values()):
                st.session_state.vesper_prefs["tutorial_done"] = True
        st.session_state.vesper_tutorial_open = not bool(
            st.session_state.vesper_prefs.get("tutorial_done", False)
        )
        save_workspace_to_db()
        return True, "Pracovný priestor bol úspešne obnovený."
    except Exception as exc:
        return False, f"Chyba pri obnove zálohy: {exc}"


def sync_browser_vault(locale: str) -> None:
    """Automatická obojsmerná synchronizácia do IndexedDB + localStorage na disku prehliadača."""
    t = get_i18n(locale)
    if st.session_state.pop("vesper_browser_restored_banner", False):
        if hasattr(st, "toast"):
            st.toast(t["bv_restored_toast"])
        else:
            st.info(t["bv_restored_toast"])

    ws_id = get_active_workspace_id()
    prefs = st.session_state.get("vesper_prefs", {})
    sync_enabled = bool(prefs.get("browser_vault_sync", True))
    boot_token = str(st.session_state.get("vesper_boot_token") or "v1")
    manual_pull = bool(st.session_state.get("vesper_browser_manual_pull", False))
    pending_clear = bool(st.session_state.get("vesper_browser_pending_clear", False))

    ws_js = json.dumps(ws_id)
    boot_js = json.dumps(boot_token)
    manual_js = "true" if manual_pull else "false"

    # 1. Vymazanie z prehliadača na žiadosť používateľa
    if pending_clear:
        st.session_state["vesper_browser_pending_clear"] = False
        st.session_state["vesper_browser_pull_done"] = True
        st.session_state.pop("vesper_browser_last_pushed_hash", None)
        clear_html = f"""<script>
        (() => {{
          const wsId = {ws_js};
          const hostWin = (() => {{
            try {{ if (window.parent && window.parent !== window && window.parent.localStorage) return window.parent; }} catch (e) {{}}
            return window;
          }})();
          try {{ hostWin.localStorage.removeItem("vesper_ws_vault_" + wsId); }} catch (e) {{}}
          try {{ hostWin.sessionStorage.removeItem("vesper_idb_pulled_" + wsId); }} catch (e) {{}}
          try {{
            const idb = hostWin.indexedDB || window.indexedDB;
            if (idb) {{
              const req = idb.open("VesperBrowserVault", 1);
              req.onupgradeneeded = () => {{
                const db = req.result;
                if (!db.objectStoreNames.contains("workspaces")) db.createObjectStore("workspaces", {{ keyPath: "id" }});
              }};
              req.onsuccess = () => {{
                try {{
                  const tx = req.result.transaction("workspaces", "readwrite");
                  tx.objectStore("workspaces").delete(wsId);
                }} catch (e) {{}}
              }};
            }}
          }} catch (e) {{}}
        }})();
        </script>"""
        components.html(clear_html, height=0)
        return

    # 2. Automatická alebo ručná obnova z prehliadača (keď je server prázdny alebo používateľ klikol Obnoviť)
    has_content = _workspace_has_persistent_content()
    bridge_armed = bool(st.session_state.get("vesper_browser_bridge_armed", False))
    should_pull = manual_pull or bridge_armed or (sync_enabled and not st.session_state.get("vesper_browser_pull_done", False) and not has_content)
    if should_pull:
        bridge_nonce = int(st.session_state.get("vesper_idb_bridge_nonce", 0))
        with st.container():
            st.markdown("<span class='vesper-idb-bridge-hook' style='display:none;'></span>", unsafe_allow_html=True)
            bridge_val = st.text_area(
                "__vesper_idb_bridge__",
                value="",
                key=f"vesper_idb_bridge_ta_{bridge_nonce}",
                label_visibility="collapsed",
            )
            apply_clicked = st.button(
                "__VESPER_IDB_APPLY__",
                key=f"vesper_idb_apply_btn_{bridge_nonce}",
            )

        if apply_clicked and (bridge_val or "").strip():
            ok_r, _ = restore_workspace_from_json(bridge_val.strip())
            st.session_state["vesper_browser_pull_done"] = True
            st.session_state["vesper_browser_manual_pull"] = False
            st.session_state["vesper_browser_bridge_armed"] = False
            st.session_state["vesper_idb_bridge_nonce"] = bridge_nonce + 1
            if ok_r:
                restored_compact = build_browser_vault_json()
                st.session_state["vesper_browser_last_pushed_hash"] = hashlib.sha256(
                    restored_compact.encode("utf-8")
                ).hexdigest()[:16]
                st.session_state["vesper_browser_restored_banner"] = True
                st.rerun()

        if manual_pull or not bridge_armed:
            st.session_state["vesper_browser_manual_pull"] = False
            st.session_state["vesper_browser_bridge_armed"] = True
        else:
            st.session_state["vesper_browser_bridge_armed"] = False
            st.session_state["vesper_browser_pull_done"] = True
            return

        pull_html = f"""<script>
        (() => {{
          const wsId = {ws_js};
          const bootTok = {boot_js};
          const forceManual = {manual_js};
          const hostWin = (() => {{
            try {{ if (window.parent && window.parent !== window && window.parent.localStorage) return window.parent; }} catch (e) {{}}
            return window;
          }})();
          const hostDoc = (() => {{
            try {{ if (window.parent && window.parent !== window && window.parent.document) return window.parent.document; }} catch (e) {{}}
            return document;
          }})();
          const guardKey = "vesper_idb_pulled_" + wsId;
          try {{
            if (!forceManual && hostWin.sessionStorage.getItem(guardKey) === bootTok) return;
          }} catch (e) {{}}

          const hasUsefulData = (raw) => {{
            if (!raw || typeof raw !== "string" || raw.length < 30) return false;
            try {{
              const obj = JSON.parse(raw);
              if (!obj || typeof obj !== "object" || !obj.threads) return false;
              const ths = Object.values(obj.threads);
              if (ths.length > 1) return true;
              for (const th of ths) {{
                if (th && Array.isArray(th.messages) && th.messages.length > 0) return true;
                if (th && Array.isArray(th.todos) && th.todos.length > 0) return true;
              }}
              if ((obj.knowledge && obj.knowledge.length > 2) || (obj.bookmarks && obj.bookmarks.length > 0)) return true;
              return false;
            }} catch (e) {{
              return false;
            }}
          }};

          const pushToBridge = (rawJson) => {{
            if (!hasUsefulData(rawJson)) return;
            try {{ hostWin.sessionStorage.setItem(guardKey, bootTok); }} catch (e) {{}}
            const findAndApply = (attempt) => {{
              const ta = hostDoc.querySelector('textarea[aria-label="__vesper_idb_bridge__"]');
              let btn = null;
              const btns = hostDoc.querySelectorAll("button");
              for (const b of btns) {{
                if ((b.textContent || "").trim() === "__VESPER_IDB_APPLY__") {{
                  btn = b;
                  break;
                }}
              }}
              if (!ta || !btn) {{
                if (attempt < 15) setTimeout(() => findAndApply(attempt + 1), 120);
                return;
              }}
              try {{
                const proto = hostWin.HTMLTextAreaElement ? hostWin.HTMLTextAreaElement.prototype : window.HTMLTextAreaElement.prototype;
                const setter = Object.getOwnPropertyDescriptor(proto, "value").set;
                setter.call(ta, rawJson);
                ta.dispatchEvent(new Event("input", {{ bubbles: true }}));
                ta.dispatchEvent(new Event("change", {{ bubbles: true }}));
                setTimeout(() => {{
                  try {{ btn.click(); }} catch (e) {{}}
                }}, 130);
              }} catch (e) {{}}
            }};
            findAndApply(0);
          }};

          const tryLocalStorageFallback = () => {{
            try {{
              const lsVal = hostWin.localStorage.getItem("vesper_ws_vault_" + wsId);
              if (lsVal) pushToBridge(lsVal);
            }} catch (e) {{}}
          }};

          try {{
            const idb = hostWin.indexedDB || window.indexedDB;
            if (!idb) {{
              tryLocalStorageFallback();
              return;
            }}
            const req = idb.open("VesperBrowserVault", 1);
            req.onupgradeneeded = () => {{
              const db = req.result;
              if (!db.objectStoreNames.contains("workspaces")) db.createObjectStore("workspaces", {{ keyPath: "id" }});
            }};
            req.onsuccess = () => {{
              try {{
                const tx = req.result.transaction("workspaces", "readonly");
                const getReq = tx.objectStore("workspaces").get(wsId);
                getReq.onsuccess = () => {{
                  const rec = getReq.result;
                  if (rec && rec.payload) {{
                    pushToBridge(rec.payload);
                  }} else {{
                    tryLocalStorageFallback();
                  }}
                }};
                getReq.onerror = () => tryLocalStorageFallback();
              }} catch (e) {{
                tryLocalStorageFallback();
              }}
            }};
            req.onerror = () => tryLocalStorageFallback();
          }} catch (e) {{
            tryLocalStorageFallback();
          }}
        }})();
        </script>"""
        components.html(pull_html, height=0)
        return

    # 3. Automatické ukladanie pri zmene dát do IndexedDB + localStorage na Windows disku
    force_push = bool(st.session_state.pop("vesper_browser_force_push", False))
    if sync_enabled and (has_content or force_push):
        vault_json = build_browser_vault_json()
        cur_hash = hashlib.sha256(vault_json.encode("utf-8")).hexdigest()[:16]
        if force_push or st.session_state.get("vesper_browser_last_pushed_hash") != cur_hash:
            st.session_state["vesper_browser_last_pushed_hash"] = cur_hash
            st.session_state["vesper_browser_pull_done"] = True
            b64_payload = base64.b64encode(vault_json.encode("utf-8")).decode("ascii")
            b64_js = json.dumps(b64_payload)
            push_html = f"""<script>
            (() => {{
              const wsId = {ws_js};
              const b64 = {b64_js};
              const hostWin = (() => {{
                try {{ if (window.parent && window.parent !== window && window.parent.localStorage) return window.parent; }} catch (e) {{}}
                return window;
              }})();
              let rawJson = "";
              try {{
                const bin = atob(b64);
                const bytes = new Uint8Array(bin.length);
                for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
                rawJson = new TextDecoder("utf-8").decode(bytes);
              }} catch (e) {{
                return;
              }}
              if (!rawJson) return;
              try {{
                hostWin.localStorage.setItem("vesper_ws_vault_" + wsId, rawJson);
              }} catch (e) {{}}
              try {{
                const idb = hostWin.indexedDB || window.indexedDB;
                if (idb) {{
                  const req = idb.open("VesperBrowserVault", 1);
                  req.onupgradeneeded = () => {{
                    const db = req.result;
                    if (!db.objectStoreNames.contains("workspaces")) db.createObjectStore("workspaces", {{ keyPath: "id" }});
                  }};
                  req.onsuccess = () => {{
                    try {{
                      const tx = req.result.transaction("workspaces", "readwrite");
                      tx.objectStore("workspaces").put({{
                        id: wsId,
                        updatedAt: Date.now(),
                        payload: rawJson,
                      }});
                    }} catch (e) {{}}
                  }};
                }}
              }} catch (e) {{}}
            }})();
            </script>"""
            components.html(push_html, height=0)


# ==============================================================================
# 10. GEMINI API STREAMING ENGINE (MULTI-KEY ROTÁCIA & FALLBACK)
# ==============================================================================
def expand_slash_command(prompt_text: str, active_persona: str) -> Tuple[str, str]:
    """Ak správa začína slash príkazom (/ui, /svg, /kod alebo vlastná skratka), rozbalí ho a prepne režim."""
    stripped = prompt_text.strip()
    low_s = stripped.lower()
    for sp in st.session_state.get("vesper_slash_packs", []):
        cmd = str(sp.get("cmd") or "").strip().lower()
        if not cmd.startswith("/"):
            continue
        if low_s == cmd or low_s.startswith(cmd + " "):
            rest = stripped[len(cmd):].strip()
            tpl = str(sp.get("template") or "").strip()
            expanded = f"{tpl}\n{rest}".strip() if (tpl and rest) else (tpl or rest)
            p_target = str(sp.get("persona") or active_persona)
            return expanded, (p_target if p_target in get_all_persona_keys() else active_persona)
    locale = st.session_state.vesper_prefs.get("locale", "sk")
    for cmd_def in SLASH_COMMANDS:
        cmd = cmd_def["cmd"]
        if low_s == cmd or low_s.startswith(cmd + " "):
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


def _extract_document_text_for_tool(up_file: Any) -> str:
    """Extrahuje štruktúrovaný text (vrátane tabuliek v .docx) pre Prekladač a Audit zmlúv."""
    if up_file is None:
        return ""
    raw_b = up_file.getvalue()
    fname = (getattr(up_file, "name", "") or "").lower()
    if fname.endswith(".docx") and HAS_DOCX and _py_docx is not None:
        try:
            doc = _py_docx.Document(io.BytesIO(raw_b))
            chunks: List[str] = []
            for p in doc.paragraphs:
                if p.text.strip():
                    style_name = (getattr(getattr(p, "style", None), "name", "") or "").lower()
                    if "heading 1" in style_name:
                        chunks.append(f"# {p.text.strip()}")
                    elif "heading 2" in style_name:
                        chunks.append(f"## {p.text.strip()}")
                    elif "heading" in style_name:
                        chunks.append(f"### {p.text.strip()}")
                    else:
                        chunks.append(p.text.strip())
            for tbl in getattr(doc, "tables", []):
                t_rows: List[List[str]] = []
                for row in tbl.rows:
                    t_rows.append([cell.text.strip().replace("\n", " ") for cell in row.cells])
                if t_rows:
                    hdr = t_rows[0]
                    chunks.append("| " + " | ".join(hdr) + " |")
                    chunks.append("| " + " | ".join(["---"] * len(hdr)) + " |")
                    for r in t_rows[1:]:
                        chunks.append("| " + " | ".join(r) + " |")
            return "\n\n".join(chunks)
        except Exception:
            pass
    return raw_b.decode("utf-8", errors="ignore")


def _markdown_to_docx_bytes(title: str, content_md: str) -> bytes:
    """Vytvorí čistý Word (.docx) súbor z preloženého Markdown textu."""
    pseudo_thread = {
        "title": title or "Vesper Document",
        "created_at": time.time(),
        "messages": [{"role": "assistant", "content": content_md, "timestamp": time.time()}],
    }
    return export_thread_docx(pseudo_thread)


def _markdown_to_pdf_bytes(title: str, content_md: str) -> bytes:
    """Vytvorí čistý PDF dokument z Markdown textu."""
    pseudo_thread = {
        "title": title or "Vesper Document",
        "created_at": time.time(),
        "messages": [{"role": "assistant", "content": content_md, "timestamp": time.time()}],
    }
    return export_thread_pdf(pseudo_thread)


def _extract_action_items(text: str) -> List[str]:
    """Deterministicky extrahuje konkrétne akčné úlohy (checklist) z odpovede modelu."""
    clean_src = split_thought_and_answer(text or "")[1] or (text or "")
    clean_src = re.sub(r"```[\s\S]*?```", "", clean_src)
    tasks: List[str] = []
    seen_low: set[str] = set()
    for ln in clean_src.splitlines():
        s = ln.strip()
        m = re.match(r"^(?:[-*•]\s+\[[ xX]\]\s+|[-*•]\s+|\d{1,2}[.)]\s+)(.+)$", s)
        if m:
            candidate = _strip_markdown_for_doc(m.group(1)).strip()
            if 6 <= len(candidate) <= 180 and candidate.lower() not in seen_low:
                seen_low.add(candidate.lower())
                tasks.append(candidate)
    if not tasks:
        for sent in re.split(r"(?<=[.!?])\s+", clean_src):
            cand = _strip_markdown_for_doc(sent).strip()
            if 12 <= len(cand) <= 160 and cand.lower() not in seen_low:
                seen_low.add(cand.lower())
                tasks.append(cand)
            if len(tasks) >= 6:
                break
    return tasks[:12]


def _process_uploaded_files(
    uploaded_items: Any,
    locale: str = "sk",
) -> Tuple[Optional[bytes], Optional[str], Optional[bytes], List[Dict[str, Any]], str, Optional[str]]:
    """
    Spracuje jeden alebo viac nahratých súborov (vrátane bezpečného rozbalenia .zip archívov).
    Vráti: (first_img_b, first_img_mime, first_pdf_b, extra_media_list, text_blocks_md, combined_names)
    """
    if not uploaded_items:
        return None, None, None, [], "", None
    files_list = list(uploaded_items) if isinstance(uploaded_items, (list, tuple)) else [uploaded_items]
    files_list = [f for f in files_list if f is not None]
    if not files_list:
        return None, None, None, [], "", None

    t = get_i18n(locale)
    first_img_b: Optional[bytes] = None
    first_img_mime: Optional[str] = None
    first_pdf_b: Optional[bytes] = None
    extra_media: List[Dict[str, Any]] = []
    text_blocks: List[str] = []
    names: List[str] = []
    text_exts = (".txt", ".md", ".py", ".ts", ".tsx", ".js", ".jsx", ".csv", ".json", ".sql", ".html", ".css", ".yml", ".yaml", ".toml")

    for uf in files_list[:12]:
        try:
            raw_b = uf.getvalue()
        except Exception:
            continue
        fname = getattr(uf, "name", "file") or "file"
        ftype = getattr(uf, "type", "") or ""
        flow = fname.lower()
        names.append(fname)

        if ftype.startswith("image/") or flow.endswith((".png", ".jpg", ".jpeg", ".webp")):
            mime = ftype or "image/png"
            if first_img_b is None:
                first_img_b = raw_b
                first_img_mime = mime
            else:
                extra_media.append({"kind": "image", "bytes": raw_b, "mime": mime, "name": fname})
        elif ftype == "application/pdf" or flow.endswith(".pdf"):
            if first_pdf_b is None:
                first_pdf_b = raw_b
            else:
                extra_media.append({"kind": "pdf", "bytes": raw_b, "mime": "application/pdf", "name": fname})
        elif flow.endswith(".docx"):
            extracted = _extract_document_text_for_tool(uf)[:24000]
            text_blocks.append(f"[{t['attachment_lbl']}: {fname}]\n```\n{extracted}\n```")
        elif flow.endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(raw_b), "r") as zf:
                    zip_chunks: List[str] = []
                    total_zip_chars = 0
                    file_cnt = 0
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        zname = info.filename
                        if ".." in zname or zname.startswith("/") or any(
                            seg in zname.lower() for seg in ("node_modules/", ".git/", "__pycache__/", ".venv/")
                        ):
                            continue
                        if info.file_size > 250_000:
                            continue
                        if zname.lower().endswith(text_exts):
                            try:
                                content_str = zf.read(info).decode("utf-8", errors="ignore")
                            except Exception:
                                continue
                            piece = content_str[:8000]
                            zip_chunks.append(f"--- {zname} ---\n{piece}")
                            total_zip_chars += len(piece)
                            file_cnt += 1
                            if file_cnt >= 20 or total_zip_chars >= 36000:
                                break
                    if zip_chunks:
                        summary_hdr = t["zip_summary_lbl"].format(n=file_cnt)
                        text_blocks.append(
                            f"[{t['attachment_lbl']}: {fname} · {summary_hdr}]\n```\n" + "\n\n".join(zip_chunks) + "\n```"
                        )
            except Exception:
                pass
        else:
            decoded = raw_b.decode("utf-8", errors="ignore")[:22000]
            text_blocks.append(f"[{t['attachment_lbl']}: {fname}]\n```\n{decoded}\n```")

    combined_names = ", ".join(names) if names else None
    combined_text = "\n\n".join(text_blocks)
    return first_img_b, first_img_mime, first_pdf_b, extra_media, combined_text, combined_names


def _parse_json_from_llm(raw_text: str) -> Any:
    """Bezpečne vytiahne JSON objekt alebo pole z odpovede modelu (aj v ```json blokoch)."""
    txt = (raw_text or "").strip()
    if not txt:
        return None
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", txt, flags=re.I)
    if fenced:
        txt = fenced.group(1).strip()
    try:
        return json.loads(txt)
    except Exception:
        pass
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        s_idx = txt.find(open_ch)
        e_idx = txt.rfind(close_ch)
        if s_idx != -1 and e_idx > s_idx:
            try:
                return json.loads(txt[s_idx : e_idx + 1])
            except Exception:
                continue
    return None


def _norm_hex_no_hash(hex_color: str, fallback: str = "1E293B") -> str:
    m = re.search(r"([0-9A-Fa-f]{6})", str(hex_color or ""))
    return m.group(1).upper() if m else fallback


def _export_slides_pptx_bytes(
    deck_title: str,
    slides: List[Dict[str, Any]],
    primary_hex: str = "#1E293B",
    accent_hex: str = "#F59E0B",
) -> bytes:
    """Vygeneruje plne validný 16:9 PowerPoint (.pptx) balík vrátane poznámok pre rečníka."""
    prim = _norm_hex_no_hash(primary_hex, "1E293B")
    acc = _norm_hex_no_hash(accent_hex, "F59E0B")
    safe_slides = slides[:20] if slides else [{"title": deck_title or "Vesper", "bullets": ["Summary"], "notes": ""}]

    content_types_entries = [
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
        '<Override PartName="/ppt/notesMasters/notesMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesMaster+xml"/>',
    ]

    pres_rels_xml = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="notesMasters/notesMaster1.xml"/>',
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>',
    ]
    sld_id_list_xml: List[str] = []

    theme_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="VesperTheme">'
        '<a:themeElements><a:clrScheme name="Vesper">'
        '<a:dk1><a:srgbClr val="0F172A"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
        f'<a:dk2><a:srgbClr val="{prim}"/></a:dk2><a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>'
        f'<a:accent1><a:srgbClr val="{acc}"/></a:accent1><a:accent2><a:srgbClr val="3B82F6"/></a:accent2>'
        '<a:accent3><a:srgbClr val="10B981"/></a:accent3><a:accent4><a:srgbClr val="8B5CF6"/></a:accent4>'
        '<a:accent5><a:srgbClr val="EC4899"/></a:accent5><a:accent6><a:srgbClr val="64748B"/></a:accent6>'
        '<a:hlink><a:srgbClr val="2563EB"/></a:hlink><a:folHlink><a:srgbClr val="7C3AED"/></a:folHlink>'
        '</a:clrScheme>'
        '<a:fontScheme name="VesperFonts"><a:majorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>'
        '<a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
        '<a:fmtScheme name="VesperFmt"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
        '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
        '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme>'
        '</a:themeElements></a:theme>'
    )

    slide_master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld>'
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
        'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        '</p:sldMaster>'
    )
    slide_master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        '</Relationships>'
    )
    slide_layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld></p:sldLayout>'
    )
    slide_layout_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        '</Relationships>'
    )
    notes_master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:notesMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld></p:notesMaster>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, sld in enumerate(safe_slides, start=1):
            s_title = xml_escape(_sanitize_xml_text(str(sld.get("title") or f"Slide {idx}")))
            s_sub = xml_escape(_sanitize_xml_text(str(sld.get("subtitle") or "")))
            raw_bullets = sld.get("bullets") or []
            if isinstance(raw_bullets, str):
                raw_bullets = [raw_bullets]
            bullet_paras = []
            for b_item in raw_bullets[:8]:
                b_clean = xml_escape(_sanitize_xml_text(str(b_item).strip()))
                if b_clean:
                    bullet_paras.append(
                        '<a:p><a:pPr marL="285750" indent="-285750"><a:buChar char="•"/></a:pPr>'
                        f'<a:r><a:rPr lang="en-US" sz="2000" dirty="0"><a:solidFill><a:srgbClr val="1E293B"/></a:solidFill></a:rPr>'
                        f'<a:t>{b_clean}</a:t></a:r></a:p>'
                    )
            if not bullet_paras:
                bullet_paras.append('<a:p><a:r><a:rPr lang="en-US" sz="2000"/><a:t> </a:t></a:r></a:p>')

            subtitle_para = (
                f'<a:p><a:r><a:rPr lang="en-US" sz="1500" i="1"><a:solidFill><a:srgbClr val="CBD5E1"/></a:solidFill></a:rPr>'
                f'<a:t>{s_sub}</a:t></a:r></a:p>'
                if s_sub
                else ""
            )

            slide_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="F8FAFC"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
                '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
                '<p:grpSpPr/>'
                # Header banner
                '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Banner"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="1480000"/></a:xfrm>'
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="{prim}"/></a:solidFill></p:spPr>'
                '<p:txBody><a:bodyPr wrap="square" lIns="548640" rIns="548640" tIns="220000" bIns="120000"/><a:lstStyle/>'
                f'<a:p><a:r><a:rPr lang="en-US" sz="2800" b="1"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:rPr>'
                f'<a:t>{s_title}</a:t></a:r></a:p>{subtitle_para}</p:txBody></p:sp>'
                # Accent bar
                '<p:sp><p:nvSpPr><p:cNvPr id="3" name="AccentBar"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="0" y="1480000"/><a:ext cx="12192000" cy="91440"/></a:xfrm>'
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="{acc}"/></a:solidFill></p:spPr>'
                '</p:sp>'
                # Body content box
                '<p:sp><p:nvSpPr><p:cNvPr id="4" name="Content"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="640080" y="1900000"/><a:ext cx="10911840" cy="4450000"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
                '<p:txBody><a:bodyPr wrap="square" lIns="91440" rIns="91440" tIns="91440" bIns="91440"/><a:lstStyle/>'
                + "".join(bullet_paras)
                + '</p:txBody></p:sp>'
                # Footer slide number
                '<p:sp><p:nvSpPr><p:cNvPr id="5" name="Footer"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="640080" y="6420000"/><a:ext cx="10911840" cy="300000"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
                '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="en-US" sz="1100">'
                '<a:solidFill><a:srgbClr val="64748B"/></a:solidFill></a:rPr>'
                f'<a:t>{xml_escape(_sanitize_xml_text(deck_title or "Vesper"))} · {idx}/{len(safe_slides)}</a:t>'
                '</a:r></a:p></p:txBody></p:sp>'
                '</p:spTree></p:cSld></p:sld>'
            )

            slide_rels_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{idx}.xml"/>'
                '</Relationships>'
            )

            s_notes = xml_escape(_sanitize_xml_text(str(sld.get("notes") or "")))
            notes_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
                '<p:grpSpPr/>'
                '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes"/><p:cNvSpPr/><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>'
                '<p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>'
                f'<a:p><a:r><a:rPr lang="en-US"/><a:t>{s_notes}</a:t></a:r></a:p>'
                '</p:txBody></p:sp></p:spTree></p:cSld></p:notes>'
            )
            notes_rels_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{idx}.xml"/>'
                '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="../notesMasters/notesMaster1.xml"/>'
                '</Relationships>'
            )

            zf.writestr(f"ppt/slides/slide{idx}.xml", slide_xml.encode("utf-8"))
            zf.writestr(f"ppt/slides/_rels/slide{idx}.xml.rels", slide_rels_xml.encode("utf-8"))
            zf.writestr(f"ppt/notesSlides/notesSlide{idx}.xml", notes_xml.encode("utf-8"))
            zf.writestr(f"ppt/notesSlides/_rels/notesSlide{idx}.xml.rels", notes_rels_xml.encode("utf-8"))

            content_types_entries.append(
                f'<Override PartName="/ppt/slides/slide{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            )
            content_types_entries.append(
                f'<Override PartName="/ppt/notesSlides/notesSlide{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>'
            )
            rid = 3 + idx
            pres_rels_xml.append(
                f'<Relationship Id="rId{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{idx}.xml"/>'
            )
            sld_id_list_xml.append(f'<p:sldId id="{255 + idx}" r:id="rId{rid}"/>')

        pres_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
            '<p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst>'
            f'<p:sldIdLst>{"".join(sld_id_list_xml)}</p:sldIdLst>'
            '<p:sldSz cx="12192000" cy="6858000"/>'
            '<p:notesSz cx="6858000" cy="9144000"/>'
            '</p:presentation>'
        )
        root_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
            '</Relationships>'
        )
        ct_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + "".join(content_types_entries)
            + '</Types>'
        ).replace(
            'Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"',
            'Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"',
        )

        zf.writestr("[Content_Types].xml", ct_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("ppt/presentation.xml", pres_xml.encode("utf-8"))
        zf.writestr(
            "ppt/_rels/presentation.xml.rels",
            (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + "".join(pres_rels_xml)
                + "</Relationships>"
            ).encode("utf-8"),
        )
        zf.writestr("ppt/theme/theme1.xml", theme_xml.encode("utf-8"))
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master_xml.encode("utf-8"))
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels.encode("utf-8"))
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout_xml.encode("utf-8"))
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels.encode("utf-8"))
        zf.writestr("ppt/notesMasters/notesMaster1.xml", notes_master_xml.encode("utf-8"))

    return buf.getvalue()


def _build_slides_preview_html(
    deck_title: str,
    slides: List[Dict[str, Any]],
    primary_hex: str = "#1E293B",
    accent_hex: str = "#F59E0B",
    notes_lbl: str = "Speaker notes",
) -> str:
    """Vykreslí interaktívny HTML carousel prezentácie priamo v rozhraní."""
    prim = "#" + _norm_hex_no_hash(primary_hex, "1E293B")
    acc = "#" + _norm_hex_no_hash(accent_hex, "F59E0B")
    cards_js = json.dumps(slides[:20], ensure_ascii=False)
    safe_title = html_lib.escape(deck_title or "Vesper Deck")
    safe_notes = html_lib.escape(notes_lbl)
    return f"""
    <!doctype html><html><head><meta charset="utf-8"><style>
      body{{margin:0;padding:8px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:transparent;color:#0F172A;}}
      .deck-wrap{{border-radius:14px;overflow:hidden;border:1px solid #334155;background:#F8FAFC;box-shadow:0 12px 30px rgba(0,0,0,0.35);}}
      .slide-head{{background:{prim};color:#FFF;padding:20px 26px;border-bottom:4px solid {acc};}}
      .slide-title{{font-size:22px;font-weight:700;margin:0;}}
      .slide-sub{{font-size:13px;color:#CBD5E1;margin-top:4px;}}
      .slide-body{{padding:22px 28px;min-height:190px;}}
      .slide-body ul{{margin:0;padding-left:20px;line-height:1.65;font-size:15px;}}
      .slide-notes{{background:#E2E8F0;padding:10px 24px;font-size:12.5px;color:#334155;border-top:1px solid #CBD5E1;}}
      .deck-bar{{display:flex;justify-content:space-between;align-items:center;padding:10px 18px;background:#0F172A;color:#E2E8F0;font-size:13px;}}
      button{{background:{acc};color:#0F172A;border:none;border-radius:8px;padding:6px 14px;font-weight:700;cursor:pointer;}}
    </style></head><body>
      <div class="deck-wrap">
        <div class="slide-head"><div class="slide-title" id="st">{safe_title}</div><div class="slide-sub" id="ss"></div></div>
        <div class="slide-body"><ul id="sb"></ul></div>
        <div class="slide-notes"><strong>{safe_notes}:</strong> <span id="sn"></span></div>
        <div class="deck-bar">
          <button onclick="go(-1)">← Prev</button>
          <span id="sc"></span>
          <button onclick="go(1)">Next →</button>
        </div>
      </div>
      <script>
        const slides = {cards_js};
        let idx = 0;
        function render() {{
          if (!slides.length) return;
          const s = slides[idx];
          document.getElementById('st').textContent = s.title || '{safe_title}';
          document.getElementById('ss').textContent = s.subtitle || '';
          const ul = document.getElementById('sb');
          ul.innerHTML = '';
          (s.bullets || []).forEach(b => {{ const li = document.createElement('li'); li.textContent = b; ul.appendChild(li); }});
          document.getElementById('sn').textContent = s.notes || '-';
          document.getElementById('sc').textContent = (idx + 1) + ' / ' + slides.length;
        }}
        function go(d) {{ idx = (idx + d + slides.length) % slides.length; render(); }}
        render();
      </script>
    </body></html>
    """


def _guess_audio_mime(filename: str, ftype: str = "") -> str:
    low = (filename or "").lower()
    if ftype and ftype.startswith("audio/"):
        return ftype
    if low.endswith(".mp3"):
        return "audio/mpeg"
    if low.endswith(".m4a") or low.endswith(".mp4"):
        return "audio/mp4"
    if low.endswith(".ogg"):
        return "audio/ogg"
    if low.endswith(".webm"):
        return "audio/webm"
    if low.endswith(".flac"):
        return "audio/flac"
    return "audio/wav"


def analyze_meeting_audio(
    api_keys: List[str],
    audio_bytes: bytes,
    audio_mime: str,
    locale: str = "sk",
) -> Dict[str, Any]:
    """Prepíše záznam zo stretnutia a extrahuje rozhodnutia, riziká, akčné úlohy a follow-up e-mail."""
    if not audio_bytes or not HAS_GENAI or genai is None or types is None or not api_keys:
        return {"ok": False, "error": "Missing audio bytes or Gemini API key."}
    lang_name = get_language_name(locale)
    prompt = (
        f"Listen carefully to this meeting or lecture audio recording and respond exclusively in {lang_name} (code: {locale}) "
        f"using crisp Markdown sections:\n"
        f"## 1. Executive Summary\nBrief 3-5 bullet overview.\n"
        f"## 2. Key Decisions\nConcrete decisions agreed upon.\n"
        f"## 3. Action Checklist\nConcrete tasks formatted strictly as `- [ ] Task — Owner / Deadline`.\n"
        f"## 4. Follow-Up Email Draft\nReady-to-send email summarizing outcomes & next steps.\n"
        f"## 5. Clean Transcript Highlights\nSpeaker-attributed clean transcript or key quotes."
    )
    t_start = time.perf_counter()
    errors: List[str] = []
    for m_name in ("gemini-2.5-flash", "gemini-3.1-flash-lite", "gemini-4-hydrogen"):
        for key in api_keys[:3]:
            try:
                client = get_cached_genai_client(key) or genai.Client(api_key=key)
                resp = client.models.generate_content(
                    model=m_name,
                    contents=[
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime or "audio/wav"),
                                types.Part.from_text(text=prompt),
                            ],
                        )
                    ],
                )
                txt = (getattr(resp, "text", None) or "").strip()
                if txt:
                    return {
                        "ok": True,
                        "text": txt,
                        "model": m_name,
                        "latency_sec": round(max(0.1, time.perf_counter() - t_start), 2),
                    }
            except Exception as exc:
                errors.append(f"{m_name}: {exc}")
                err_l = str(exc).lower()
                if any(tok in err_l for tok in ("429", "quota", "503", "unavailable")):
                    continue
                break
    return {"ok": False, "error": "\n".join(errors[:3]) or "Audio analysis failed."}


def _load_tabular_file(up_file: Any) -> Tuple[Optional[Any], List[str], List[Dict[str, Any]], str]:
    """Načíta .csv alebo .xlsx do DataFrame/zoznamu slovníkov a pripraví štatistický profil."""
    if up_file is None:
        return None, [], [], ""
    raw_b = up_file.getvalue()
    fname = (getattr(up_file, "name", "") or "").lower()
    headers: List[str] = []
    rows_dicts: List[Dict[str, Any]] = []
    df_obj: Any = None

    if fname.endswith(".xlsx") and HAS_PANDAS and pd is not None:
        try:
            df_obj = pd.read_excel(io.BytesIO(raw_b))
            headers = [str(c) for c in df_obj.columns]
            rows_dicts = df_obj.fillna("").to_dict(orient="records")
        except Exception:
            df_obj = None

    if df_obj is None and not fname.endswith(".xlsx"):
        txt = raw_b.decode("utf-8", errors="ignore")
        if txt.strip():
            try:
                dialect = csv.Sniffer().sniff(txt[:4096], delimiters=",;\t|")
                delim = dialect.delimiter
            except Exception:
                delim = ";" if txt.count(";") > txt.count(",") else ","
            reader = csv.reader(io.StringIO(txt), delimiter=delim)
            all_rows = [r for r in reader if any(str(c).strip() for c in r)]
            if all_rows:
                headers = [str(h).strip() or f"col_{i+1}" for i, h in enumerate(all_rows[0])]
                for r in all_rows[1:]:
                    padded = list(r) + [""] * max(0, len(headers) - len(r))
                    rows_dicts.append({headers[i]: padded[i] for i in range(len(headers))})
                if HAS_PANDAS and pd is not None:
                    try:
                        df_obj = pd.DataFrame(rows_dicts)
                    except Exception:
                        df_obj = None

    if not headers:
        return None, [], [], ""

    # Profilovanie dát (stĺpce, číselné súhrny, chýbajúce hodnoty, ukážka)
    missing_cnt = 0
    num_summaries: List[str] = []
    cat_chart_labels: List[str] = []
    cat_chart_vals: List[float] = []

    for h in headers[:18]:
        vals = [r.get(h, "") for r in rows_dicts]
        missing_cnt += sum(1 for v in vals if v is None or str(v).strip() == "")
        nums: List[float] = []
        for v in vals:
            s_v = str(v).strip().replace(" ", "").replace(",", ".")
            if re.match(r"^-?\d+(?:\.\d+)?$", s_v):
                try:
                    nums.append(float(s_v))
                except Exception:
                    pass
        if len(nums) >= max(2, len(rows_dicts) // 2):
            num_summaries.append(
                f"- `{h}` (numeric n={len(nums)}): sum={sum(nums):.2f}, avg={sum(nums)/len(nums):.2f}, min={min(nums):.2f}, max={max(nums):.2f}"
            )
            if not cat_chart_labels:
                cat_chart_labels = [str(rows_dicts[i].get(headers[0], f"Row {i+1}"))[:22] for i in range(min(10, len(rows_dicts)))]
                cat_chart_vals = [float(str(rows_dicts[i].get(h, 0)).replace(",", ".") or 0) if re.match(r"^-?\d+(?:[.,]\d+)?$", str(rows_dicts[i].get(h, "")).strip()) else 0.0 for i in range(min(10, len(rows_dicts)))]

    sample_lines = [" | ".join(headers)]
    for r in rows_dicts[:25]:
        sample_lines.append(" | ".join(str(r.get(h, ""))[:40] for h in headers))
    profile_txt = (
        f"Dataset: {getattr(up_file, 'name', 'data')} | Rows: {len(rows_dicts)} | Cols: {len(headers)} | Missing cells: {missing_cnt}\n"
        f"Numeric Stats:\n" + ("\n".join(num_summaries) or "(no dominant numeric columns)") + "\n\n"
        f"First rows sample:\n" + "\n".join(sample_lines)
    )
    meta_out = {
        "rows": len(rows_dicts),
        "cols": len(headers),
        "missing": missing_cnt,
        "chart_labels": cat_chart_labels,
        "chart_vals": cat_chart_vals,
        "profile_text": profile_txt,
    }
    return df_obj, headers, rows_dicts, json.dumps(meta_out, ensure_ascii=False)


def _ics_escape(txt: str) -> str:
    return (
        str(txt or "")
        .replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def _build_ics_calendar_bytes(
    project_title: str,
    start_date_obj: Any,
    milestones: List[Dict[str, Any]],
) -> bytes:
    """Vygeneruje platný RFC 5545 .ics súbor pre import míľnikov do Google/Apple Kalendára."""
    if isinstance(start_date_obj, datetime):
        base_d = start_date_obj.date()
    elif isinstance(start_date_obj, date):
        base_d = start_date_obj
    else:
        base_d = datetime.now().date()

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Vesper Workspace//Project Planner//EN",
        "CALSCALE:GREGORIAN",
    ]
    safe_milestones = milestones or [{"title": f"{project_title} Kickoff", "offset_days": 0, "duration_days": 1, "description": ""}]
    for idx, ms in enumerate(safe_milestones[:40], start=1):
        off_d = int(ms.get("offset_days", (idx - 1) * 7) or 0)
        dur_d = max(1, int(ms.get("duration_days", 1) or 1))
        ev_start = base_d + timedelta(days=off_d)
        ev_end = ev_start + timedelta(days=dur_d)
        summary = _ics_escape(f"[{project_title}] {ms.get('title', f'Milestone {idx}')}")
        desc = _ics_escape(ms.get("description", ""))
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:vesper-{int(time.time())}-{idx}@vesper.app",
                f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{ev_start.strftime('%Y%m%d')}",
                f"DTEND;VALUE=DATE:{ev_end.strftime('%Y%m%d')}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{desc}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines).encode("utf-8")


def _extract_brand_kit_from_image(api_keys: List[str], img_bytes: bytes, img_mime: str) -> Dict[str, str]:
    """Automaticky vytiahne primárnu/akcentovú hex farbu a tón komunikácie z obrázka/loga."""
    if not api_keys or not img_bytes or not HAS_GENAI or genai is None or types is None:
        return {}
    prompt = (
        "Analyze this brand logo/visual sample and return ONLY valid JSON with keys: "
        '{"primary":"#RRGGBB","accent":"#RRGGBB","tone":"3-5 word style description"}.'
    )
    for key in api_keys[:2]:
        try:
            client = get_cached_genai_client(key) or genai.Client(api_key=key)
            resp = client.models.generate_content(
                model="gemini-3.1-flash-lite",
                contents=[
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_bytes(data=img_bytes, mime_type=img_mime or "image/png"),
                            types.Part.from_text(text=prompt),
                        ],
                    )
                ],
            )
            parsed = _parse_json_from_llm(getattr(resp, "text", None) or "")
            if isinstance(parsed, dict):
                return {
                    "primary": "#" + _norm_hex_no_hash(str(parsed.get("primary") or "#1E293B"), "1E293B"),
                    "accent": "#" + _norm_hex_no_hash(str(parsed.get("accent") or "#F59E0B"), "F59E0B"),
                    "tone": str(parsed.get("tone") or "Modern, clean").strip()[:120],
                }
        except Exception:
            continue
    return {}


FEEDBACK_TARGET_EMAIL = "tomasgrno1@outlook.com"


def _anonymize_pii_text(text: str) -> Tuple[str, Dict[str, str]]:
    """Zamaskuje citlivé PII údaje (e-maily, IBAN, API kľúče, telefóny, IP) a vráti mapu na obnovenie."""
    if not text:
        return "", {}
    mapping: Dict[str, str] = {}
    counters: Dict[str, int] = {}
    out = text

    def _mask(pattern: str, tag: str, src_txt: str, flags: int = 0) -> str:
        def _repl(m: re.Match) -> str:
            val = m.group(0)
            for k_ex, v_ex in mapping.items():
                if v_ex == val:
                    return k_ex
            idx = counters.get(tag, 0) + 1
            counters[tag] = idx
            token = f"[{tag}_{idx}]"
            mapping[token] = val
            return token
        return re.sub(pattern, _repl, src_txt, flags=flags)

    out = _mask(r"\b(?:AIza[0-9A-Za-z_-]{20,}|sk-[0-9A-Za-z_-]{16,}|ghp_[0-9A-Za-z]{20,})\b", "API_KEY", out)
    out = _mask(r"\b[A-Z]{2}\d{2}(?:\s?[0-9A-Z]{4}){3,7}(?:\s?[0-9A-Z]{1,4})?\b", "IBAN", out)
    out = _mask(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "EMAIL", out)
    out = _mask(r"(?:\+\d{1,3}[\s-]?)?(?:\(?\d{3,4}\)?[\s-]?)\d{3}[\s-]?\d{3,4}\b", "TEL", out)
    out = _mask(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "IP", out)
    return out, mapping


def _restore_pii_text(text: str, mapping: Dict[str, str]) -> str:
    """Vráti zamaskované tokeny späť na pôvodné hodnoty v odpovedi."""
    if not text or not mapping:
        return text
    out = text
    for tok, orig in mapping.items():
        out = out.replace(tok, orig)
    return out


def _optimize_prompt_with_gemini(api_keys: List[str], draft_text: str, locale: str = "sk") -> str:
    """Rozvinie krátku otázku používateľa na precízny štruktúrovaný expertný prompt."""
    clean = (draft_text or "").strip()
    if not clean:
        return ""
    if not api_keys or not HAS_GENAI or genai is None:
        return clean
    lang_name = get_language_name(locale)
    prompt = (
        f"You are an expert Prompt Engineer. Rewrite the user's brief draft into a clear, actionable, high-precision prompt "
        f"in {lang_name} (code: {locale}) with explicit Role, Goal, Constraints, and Output Format. "
        f"Return ONLY the improved prompt text without preamble or quotes.\n\nDraft:\n{clean[:2000]}"
    )
    for key in api_keys[:2]:
        try:
            client = get_cached_genai_client(key) or genai.Client(api_key=key)
            resp = client.models.generate_content(model="gemini-3.1-flash-lite", contents=prompt)
            txt = (getattr(resp, "text", None) or "").strip()
            if txt:
                return txt
        except Exception:
            continue
    return clean


def _export_invoice_pdf_bytes(
    doc_type: str,
    doc_number: str,
    issue_date: str,
    due_date: str,
    supplier: str,
    client: str,
    currency: str,
    vat_rate: float,
    items: List[Dict[str, Any]],
    notes: str = "",
    primary_hex: str = "#1E293B",
    accent_hex: str = "#F59E0B",
) -> bytes:
    """Vygeneruje čistú PDF faktúru alebo cenovú ponuku vo farbách Brand Kitu."""
    prim_raw = _norm_hex_no_hash(primary_hex, "1E293B")
    acc_raw = _norm_hex_no_hash(accent_hex, "F59E0B")
    pr, pg, pb = int(prim_raw[0:2], 16), int(prim_raw[2:4], 16), int(prim_raw[4:6], 16)
    ar, ag, ab = int(acc_raw[0:2], 16), int(acc_raw[2:4], 16), int(acc_raw[4:6], 16)

    clean_items: List[Tuple[str, float, float, float]] = []
    subtotal = 0.0
    for it in items:
        desc = str(it.get("desc") or "").strip()
        if not desc:
            continue
        try:
            qty = float(it.get("qty", 1) or 1)
            unit_p = float(it.get("price", 0) or 0)
        except Exception:
            qty, unit_p = 1.0, 0.0
        line_tot = round(qty * unit_p, 2)
        subtotal += line_tot
        clean_items.append((desc, qty, unit_p, line_tot))

    subtotal = round(subtotal, 2)
    vat_amt = round(subtotal * (float(vat_rate or 0.0) / 100.0), 2)
    grand_total = round(subtotal + vat_amt, 2)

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

            def _sf(sz: int, style: str = "") -> None:
                if unicode_font:
                    pdf.set_font("VesperSans", "", sz)
                else:
                    pdf.set_font("Helvetica", style, sz)

            def _st(s: Any) -> str:
                txt = str(s or "")
                return txt if unicode_font else _to_ascii_latin(txt)

            if unicode_font:
                pdf.add_font("VesperSans", "", unicode_font)

            # Hlavičkový pásik vo farbe Brand Kitu
            pdf.set_fill_color(pr, pg, pb)
            pdf.rect(0, 0, 210, 32, "F")
            pdf.set_fill_color(ar, ag, ab)
            pdf.rect(0, 30, 210, 2.5, "F")
            pdf.set_text_color(255, 255, 255)
            pdf.set_xy(15, 8)
            _sf(18, "B")
            pdf.cell(120, 10, _st(f"{doc_type} #{doc_number}"))
            _sf(10)
            pdf.set_xy(15, 19)
            pdf.cell(180, 6, _st(f"Issue: {issue_date}   |   Due: {due_date}"))

            pdf.set_text_color(20, 25, 35)
            pdf.set_xy(15, 39)
            _sf(10, "B")
            pdf.cell(90, 6, _st("SUPPLIER / DODAVATEL"))
            pdf.cell(90, 6, _st("CLIENT / ODBERATEL"))
            pdf.ln(6)
            y_party = pdf.get_y()
            _sf(9)
            pdf.set_xy(15, y_party)
            pdf.multi_cell(86, 5, _st(supplier or "-"))
            y_end1 = pdf.get_y()
            pdf.set_xy(108, y_party)
            pdf.multi_cell(86, 5, _st(client or "-"))
            y_end2 = pdf.get_y()
            pdf.set_y(max(y_end1, y_end2) + 8)

            # Hlavička tabuľky položiek
            pdf.set_fill_color(241, 245, 249)
            _sf(9, "B")
            pdf.cell(96, 8, _st("Description"), border=1, fill=True)
            pdf.cell(22, 8, _st("Qty"), border=1, align="R", fill=True)
            pdf.cell(31, 8, _st(f"Unit ({currency})"), border=1, align="R", fill=True)
            pdf.cell(31, 8, _st(f"Total ({currency})"), border=1, align="R", fill=True)
            pdf.ln()

            _sf(9)
            for desc, qty, unit_p, line_tot in clean_items:
                pdf.cell(96, 7, _st(desc[:54]), border=1)
                pdf.cell(22, 7, f"{qty:g}", border=1, align="R")
                pdf.cell(31, 7, f"{unit_p:.2f}", border=1, align="R")
                pdf.cell(31, 7, f"{line_tot:.2f}", border=1, align="R")
                pdf.ln()

            pdf.ln(5)
            _sf(10)
            pdf.cell(149, 6, _st("Subtotal:"), align="R")
            pdf.cell(31, 6, _st(f"{subtotal:.2f} {currency}"), align="R")
            pdf.ln()
            pdf.cell(149, 6, _st(f"VAT / DPH ({vat_rate:g}%):"), align="R")
            pdf.cell(31, 6, _st(f"{vat_amt:.2f} {currency}"), align="R")
            pdf.ln()
            _sf(12, "B")
            pdf.set_text_color(pr, pg, pb)
            pdf.cell(149, 8, _st("TOTAL TO PAY:"), align="R")
            pdf.cell(31, 8, _st(f"{grand_total:.2f} {currency}"), align="R")
            pdf.ln(12)

            if notes.strip():
                pdf.set_text_color(70, 80, 95)
                _sf(9)
                _pdf_safe_multicell(pdf, 5, _st(notes.strip()))

            return bytes(pdf.output())
        except Exception:
            pass

    fallback_thread = {
        "title": f"{doc_type} #{doc_number}",
        "messages": [
            {
                "role": "assistant",
                "content": (
                    f"{doc_type} #{doc_number} | Issue: {issue_date} | Due: {due_date}\n\n"
                    f"Supplier:\n{supplier}\n\nClient:\n{client}\n\n"
                    + "\n".join(f"- {d}: {q:g} x {p:.2f} = {lt:.2f} {currency}" for d, q, p, lt in clean_items)
                    + f"\n\nSubtotal: {subtotal:.2f} {currency}\nVAT ({vat_rate:g}%): {vat_amt:.2f} {currency}\nTOTAL: {grand_total:.2f} {currency}\n\n{notes}"
                ),
            }
        ],
    }
    return export_thread_pdf(fallback_thread)


def _extract_receipts_data(api_keys: List[str], files: List[Any]) -> List[Dict[str, Any]]:
    """Extrahuje štruktúrované účtovné položky z viacerých fotiek bločkov alebo PDF faktúr."""
    results: List[Dict[str, Any]] = []
    if not files or not api_keys or not HAS_GENAI or genai is None or types is None:
        return results
    prompt = (
        "Extract accounting invoice/receipt fields from this document and return ONLY valid JSON: "
        '{"date":"YYYY-MM-DD","vendor":"Name","category":"Food/Travel/Software/Office/Services/Other",'
        '"currency":"EUR","net":0.0,"vat":0.0,"total":0.0,"note":"brief item summary"}.'
    )
    for f_obj in files[:15]:
        raw_b = f_obj.getvalue()
        fname = getattr(f_obj, "name", "receipt")
        mime = getattr(f_obj, "type", "") or ("application/pdf" if fname.lower().endswith(".pdf") else "image/png")
        row_out = {"file": fname, "date": "", "vendor": "Unknown", "category": "Other", "currency": "EUR", "net": 0.0, "vat": 0.0, "total": 0.0, "note": ""}
        for key in api_keys[:2]:
            try:
                client = get_cached_genai_client(key) or genai.Client(api_key=key)
                resp = client.models.generate_content(
                    model="gemini-3.1-flash-lite",
                    contents=[
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_bytes(data=raw_b, mime_type=mime),
                                types.Part.from_text(text=prompt),
                            ],
                        )
                    ],
                )
                parsed = _parse_json_from_llm(getattr(resp, "text", None) or "")
                if isinstance(parsed, dict):
                    row_out.update(
                        {
                            "date": str(parsed.get("date") or ""),
                            "vendor": str(parsed.get("vendor") or "Unknown"),
                            "category": str(parsed.get("category") or "Other"),
                            "currency": str(parsed.get("currency") or "EUR"),
                            "net": float(parsed.get("net") or 0.0),
                            "vat": float(parsed.get("vat") or 0.0),
                            "total": float(parsed.get("total") or 0.0),
                            "note": str(parsed.get("note") or ""),
                        }
                    )
                    break
            except Exception:
                continue
        results.append(row_out)
    return results


def _export_receipts_xlsx_bytes(rows: List[Dict[str, Any]]) -> bytes:
    """Vyexportuje spracované bločky a faktúry do čistého .xlsx zošita."""
    table_rows: List[List[str]] = [["File", "Date", "Vendor", "Category", "Currency", "Net", "VAT", "Total", "Note"]]
    tot_net = 0.0
    tot_vat = 0.0
    tot_sum = 0.0
    for r in rows:
        n_v = float(r.get("net", 0.0) or 0.0)
        v_v = float(r.get("vat", 0.0) or 0.0)
        t_v = float(r.get("total", 0.0) or 0.0)
        tot_net += n_v
        tot_vat += v_v
        tot_sum += t_v
        table_rows.append([
            str(r.get("file", "")),
            str(r.get("date", "")),
            str(r.get("vendor", "")),
            str(r.get("category", "")),
            str(r.get("currency", "EUR")),
            f"{n_v:.2f}",
            f"{v_v:.2f}",
            f"{t_v:.2f}",
            str(r.get("note", "")),
        ])
    table_rows.append(["TOTAL", "", "", "", "", f"{tot_net:.2f}", f"{tot_vat:.2f}", f"{tot_sum:.2f}", ""])
    return export_tables_xlsx([("Receipts", table_rows)])


def _compute_financial_lab(
    mode: str,
    principal: float,
    rate_pct: float,
    years: int,
    price_per_unit: float = 49.0,
    var_cost_unit: float = 12.0,
    fixed_cost_month: float = 2500.0,
    monthly_units: int = 120,
) -> Dict[str, Any]:
    """Deterministicky spočíta hypotéku/úver alebo firemný break-even model a grafy."""
    if mode == "loan":
        months = max(1, int(years) * 12)
        r_m = (float(rate_pct) / 100.0) / 12.0
        if r_m > 0:
            pmt = principal * (r_m * (1 + r_m) ** months) / ((1 + r_m) ** months - 1)
        else:
            pmt = principal / months
        total_paid = pmt * months
        total_interest = max(0.0, total_paid - principal)
        bal = float(principal)
        sched_labels: List[str] = []
        sched_vals: List[float] = []
        table: List[Dict[str, Any]] = []
        for yr in range(1, max(1, int(years)) + 1):
            yr_int = 0.0
            yr_prin = 0.0
            for _ in range(12):
                if bal <= 0:
                    break
                m_int = bal * r_m
                m_prin = min(bal, pmt - m_int)
                bal = max(0.0, bal - m_prin)
                yr_int += m_int
                yr_prin += m_prin
            sched_labels.append(f"Y{yr}")
            sched_vals.append(round(bal, 2))
            table.append({
                "Year": yr,
                "Principal Paid": round(yr_prin, 2),
                "Interest Paid": round(yr_int, 2),
                "Remaining Balance": round(bal, 2),
            })
        return {
            "kpis": [
                ("Monthly Payment", f"{pmt:,.2f}"),
                ("Total Interest", f"{total_interest:,.2f}"),
                ("Total Repaid", f"{total_paid:,.2f}"),
            ],
            "chart_labels": sched_labels,
            "chart_vals": sched_vals,
            "chart_title": "Remaining Balance",
            "table": table,
        }

    # Business Unit Economics & Break-Even
    margin = float(price_per_unit) - float(var_cost_unit)
    break_even_units = (float(fixed_cost_month) / margin) if margin > 0 else float("inf")
    m_rev = float(monthly_units) * float(price_per_unit)
    m_cost = float(fixed_cost_month) + float(monthly_units) * float(var_cost_unit)
    m_profit = m_rev - m_cost
    labels = [f"M{m}" for m in range(1, 13)]
    cum_profit = [round(m_profit * m, 2) for m in range(1, 13)]
    table_b = [
        {"Month": m, "Revenue": round(m_rev, 2), "Costs": round(m_cost, 2), "Net Profit": round(m_profit, 2), "Cumulative": round(m_profit * m, 2)}
        for m in range(1, 13)
    ]
    return {
        "kpis": [
            ("Monthly Net Profit", f"{m_profit:,.2f}"),
            ("Unit Margin", f"{margin:,.2f}"),
            ("Break-Even Units/mo", f"{break_even_units:,.1f}" if margin > 0 else "N/A"),
        ],
        "chart_labels": labels,
        "chart_vals": cum_profit,
        "chart_title": "12-Month Cumulative Profit",
        "table": table_b,
    }


def _export_thread_html_snapshot(thread: Dict[str, Any], brand_kit: Optional[Dict[str, Any]] = None) -> str:
    """Vytvorí samostatnú, zdieľateľnú interaktívnu HTML stránku (dark/light + vyhľadávanie) pre kolegu/klienta."""
    bk = brand_kit if isinstance(brand_kit, dict) and brand_kit.get("enabled") else {}
    prim = "#" + _norm_hex_no_hash(str(bk.get("primary") or "#1E293B"), "1E293B")
    acc = "#" + _norm_hex_no_hash(str(bk.get("accent") or "#2563EB"), "2563EB")
    title = html_lib.escape(str(thread.get("title") or "Vesper Snapshot"))
    ts_str = datetime.fromtimestamp(float(thread.get("updated_at") or time.time())).strftime("%Y-%m-%d %H:%M")

    msg_blocks: List[str] = []
    for idx, m in enumerate(thread.get("messages", []), start=1):
        role = m.get("role", "assistant")
        speaker = "User" if role == "user" else html_lib.escape(str(bk.get("name") or "Vesper"))
        cls = "msg-user" if role == "user" else "msg-bot"
        _, body = split_thought_and_answer(str(m.get("content") or ""))
        esc_body = html_lib.escape(body or str(m.get("content") or "")).replace("\n", "<br>")
        msg_blocks.append(
            f'<article class="msg {cls}" data-idx="{idx}"><div class="meta">{speaker}</div><div class="body">{esc_body}</div></article>'
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} — Vesper Snapshot</title>
<style>
  :root {{ --bg:#0B0D10; --fg:#F3F4F6; --card:#14171D; --border:#262B35; --muted:#9CA3AF; --prim:{prim}; --acc:{acc}; }}
  body.light {{ --bg:#F8FAFC; --fg:#0F172A; --card:#FFFFFF; --border:#E2E8F0; --muted:#475569; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; background:var(--bg); color:var(--fg); line-height:1.6; }}
  header {{ background:var(--prim); color:#fff; padding:20px 24px; border-bottom:3px solid var(--acc); display:flex; flex-wrap:wrap; gap:12px; align-items:center; justify-content:space-between; }}
  header h1 {{ margin:0; font-size:1.25rem; }}
  header .sub {{ font-size:0.8rem; opacity:0.85; }}
  .controls {{ display:flex; gap:8px; align-items:center; }}
  input {{ padding:7px 12px; border-radius:8px; border:1px solid rgba(255,255,255,0.25); background:rgba(0,0,0,0.25); color:#fff; }}
  button {{ padding:7px 12px; border-radius:8px; border:none; background:var(--acc); color:#fff; font-weight:600; cursor:pointer; }}
  main {{ max-width:920px; margin:24px auto; padding:0 16px 48px; }}
  .msg {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px 18px; margin-bottom:14px; }}
  .msg-user {{ border-left:4px solid var(--acc); }}
  .meta {{ font-size:0.75rem; text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); margin-bottom:6px; font-weight:700; }}
  .body {{ font-size:0.95rem; word-break:break-word; }}
  .hidden {{ display:none; }}
</style>
</head>
<body>
<header>
  <div><h1>{title}</h1><div class="sub">Exported {ts_str}</div></div>
  <div class="controls">
    <input id="q" type="search" placeholder="Filter messages..." oninput="filterMsgs(this.value)">
    <button onclick="document.body.classList.toggle('light')">Theme</button>
  </div>
</header>
<main id="msgs">{"".join(msg_blocks) or "<p>Empty thread.</p>"}</main>
<script>
function filterMsgs(v) {{
  const low = (v || "").toLowerCase();
  document.querySelectorAll('.msg').forEach(el => {{
    el.classList.toggle('hidden', low && !el.textContent.toLowerCase().includes(low));
  }});
}}
</script>
</body>
</html>"""


def _build_feedback_mailto_url(category: str, subject: str, message: str, reply_email: str, diag_text: str) -> str:
    """Vytvorí bezpečný mailto: odkaz predvyplnený na tomasgrno1@outlook.com."""
    full_subj = f"[Vesper {category}] {subject or 'Feedback'}"
    parts = [message.strip()]
    if reply_email.strip():
        parts.append(f"\nReply-to: {reply_email.strip()}")
    if diag_text.strip():
        parts.append(f"\n--- Diagnostics ---\n{diag_text.strip()}")
    body = "\n".join(p for p in parts if p)
    return (
        f"mailto:{FEEDBACK_TARGET_EMAIL}?"
        + urllib.parse.urlencode({"subject": full_subj, "body": body}, quote_via=urllib.parse.quote)
    )


def _send_feedback_email(category: str, subject: str, message: str, reply_email: str = "", diag_text: str = "") -> Dict[str, Any]:
    """Odošle spätnú väzbu na tomasgrno1@outlook.com cez voliteľný SMTP / Web3Forms ak je v secrets, inak bezpečne vráti mailto fallback."""
    full_subj = f"[Vesper {category}] {subject or 'Feedback'}"
    body_text = (
        f"Category: {category}\n"
        f"From: {reply_email or 'anonymous'}\n\n"
        f"{message.strip()}\n\n"
        + (f"--- Diagnostics ---\n{diag_text}" if diag_text else "")
    )
    # 1. Skús SMTP zo st.secrets alebo env (žiadne natvrdo uložené heslá)
    def _cfg(k: str) -> str:
        try:
            if hasattr(st, "secrets") and k in st.secrets:
                return str(st.secrets[k]).strip()
        except Exception:
            pass
        return str(os.environ.get(k, "")).strip()

    smtp_host = _cfg("SMTP_HOST")
    smtp_user = _cfg("SMTP_USER")
    smtp_pass = _cfg("SMTP_PASS")
    if smtp_host and smtp_user and smtp_pass:
        try:
            import smtplib
            from email.message import EmailMessage

            smtp_port = int(_cfg("SMTP_PORT") or "587")
            em = EmailMessage()
            em["Subject"] = full_subj
            em["From"] = smtp_user
            em["To"] = FEEDBACK_TARGET_EMAIL
            if reply_email.strip():
                em["Reply-To"] = reply_email.strip()
            em.set_content(body_text)
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as srv:
                srv.starttls()
                srv.login(smtp_user, smtp_pass)
                srv.send_message(em)
            return {"ok": True, "method": "smtp"}
        except Exception as exc:
            return {"ok": False, "method": "smtp_err", "error": str(exc)}

    # 2. Voliteľný Web3Forms / Webhook kľúč v secrets
    w3_key = _cfg("WEB3FORMS_ACCESS_KEY")
    if w3_key:
        try:
            payload = json.dumps(
                {
                    "access_key": w3_key,
                    "subject": full_subj,
                    "from_name": "Vesper User",
                    "email": reply_email.strip() or FEEDBACK_TARGET_EMAIL,
                    "message": body_text,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://api.web3forms.com/submit",
                data=payload,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 300:
                    return {"ok": True, "method": "web3forms"}
        except Exception as exc:
            return {"ok": False, "method": "web3forms_err", "error": str(exc)}

    return {"ok": False, "method": "mailto_required"}


def _global_search_workspace(query: str) -> List[Dict[str, str]]:
    """Prehľadá všetky vlákna, záložky, pamäť, úlohy a študijné kartičky."""
    q = (query or "").strip().lower()
    if not q:
        return []
    hits: List[Dict[str, str]] = []
    for tid, tdata in st.session_state.get("vesper_threads", {}).items():
        title = str(tdata.get("title") or "")
        if q in title.lower():
            hits.append({"kind": "chat", "id": tid, "title": title, "snippet": "Thread title"})
        for m in tdata.get("messages", []):
            mc = str(m.get("content") or "")
            if q in mc.lower():
                hits.append({"kind": "chat", "id": tid, "title": title or tid, "snippet": mc[:120]})
                break
        for td in tdata.get("todos") or []:
            tt = str(td.get("text") or "")
            if q in tt.lower():
                hits.append({"kind": "chat", "id": tid, "title": f"Task · {title}", "snippet": tt[:120]})
    for bm in st.session_state.get("vesper_bookmarks", []):
        snip = str(bm.get("snippet") or "")
        if q in snip.lower() or q in str(bm.get("thread_title") or "").lower():
            hits.append({"kind": "memory", "id": str(bm.get("id")), "title": f"★ {bm.get('thread_title', 'Bookmark')}", "snippet": snip[:120]})
    for kn in st.session_state.get("vesper_knowledge", []):
        kt = f"{kn.get('title', '')}: {kn.get('content', '')}"
        if q in kt.lower():
            hits.append({"kind": "memory", "id": str(kn.get("id")), "title": f"Memory · {kn.get('title', '')}", "snippet": kt[:120]})
    for deck in st.session_state.get("vesper_flashcards", []):
        dt = str(deck.get("title") or "")
        if q in dt.lower() or any(q in (c.get("q", "") + c.get("a", "")).lower() for c in deck.get("cards", [])):
            hits.append({"kind": "study", "id": str(deck.get("id")), "title": f"Study · {dt}", "snippet": f"{len(deck.get('cards', []))} cards"})
    return hits[:25]


def _concat_wav_segments(wav_list: List[bytes], pause_ms: int = 240) -> Optional[bytes]:
    """Spojí viacero WAV segmentov (16-bit PCM) s krátkou pauzou do jedného WAV súboru."""
    import wave

    valid_chunks: List[Tuple[int, int, int, bytes]] = []
    for raw in wav_list:
        if not raw:
            continue
        try:
            with wave.open(io.BytesIO(raw), "rb") as wr:
                nch = wr.getnchannels()
                sw = wr.getsampwidth()
                sr = wr.getframerate()
                frames = wr.readframes(wr.getnframes())
                if frames:
                    valid_chunks.append((nch, sw, sr, frames))
        except Exception:
            continue
    if not valid_chunks:
        return None
    base_nch, base_sw, base_sr, _ = valid_chunks[0]
    silence_frames = b"\x00" * int(base_sr * (pause_ms / 1000.0)) * base_nch * base_sw
    out_buf = io.BytesIO()
    with wave.open(out_buf, "wb") as ww:
        ww.setnchannels(base_nch)
        ww.setsampwidth(base_sw)
        ww.setframerate(base_sr)
        for idx, (nch, sw, sr, frames) in enumerate(valid_chunks):
            if nch == base_nch and sw == base_sw and sr == base_sr:
                ww.writeframes(frames)
                if idx < len(valid_chunks) - 1:
                    ww.writeframes(silence_frames)
    return out_buf.getvalue()


def _generate_podcast_audio_wav(
    api_keys: List[str],
    turns: List[Dict[str, Any]],
    voice_a: str = "Zephyr",
    voice_b: str = "Puck",
) -> Optional[bytes]:
    """Vygeneruje 2-hlasový podcast (Host + Expert) do jedného WAV súboru."""
    segments: List[bytes] = []
    for t_item in turns[:14]:
        line_txt = str(t_item.get("text") or "").strip()
        if not line_txt:
            continue
        spk = str(t_item.get("speaker") or "Host").lower()
        voice = voice_b if ("expert" in spk or "guest" in spk or "b" == spk) else voice_a
        wav_part = synthesize_reply_tts_across_keys(api_keys, line_txt[:900], voice)
        if wav_part:
            segments.append(wav_part)
    return _concat_wav_segments(segments)


def _export_artifact_zip_bytes(code_text: str, lang: str = "html", title: str = "Vesper Web App") -> bytes:
    """Zabalí vygenerovaný artefakt (HTML/SVG/kód) ako samostatný projekt do .zip archívu."""
    buf = io.BytesIO()
    clean_lang = (lang or "html").lower()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if clean_lang in ("html", "htm"):
            body = code_text
            if "<html" not in body.lower():
                body = f"<!doctype html>\n<html lang='en'>\n<head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{html_lib.escape(title)}</title></head>\n<body>\n{body}\n</body>\n</html>"
            zf.writestr("index.html", body.encode("utf-8"))
        elif clean_lang == "svg":
            zf.writestr("graphic.svg", code_text.encode("utf-8"))
            html_wrap = f"<!doctype html><html><body style='margin:0;display:flex;align-items:center;justify-content:center;min-height:100vh;background:#0b0d10;'>{code_text}</body></html>"
            zf.writestr("index.html", html_wrap.encode("utf-8"))
        else:
            ext = file_extension_for_lang(clean_lang)
            zf.writestr(f"main.{ext}", code_text.encode("utf-8"))
        zf.writestr("README.md", f"# {title}\n\nExported from Vesper Artifact Studio.\n".encode("utf-8"))
    return buf.getvalue()


def _export_moodboard_zip_bytes(items: List[Dict[str, Any]]) -> bytes:
    """Zabalí vygenerované obrázky z Moodboard štúdia do jedného .zip balíka."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, it in enumerate(items, start=1):
            raw = it.get("bytes")
            if raw:
                zf.writestr(f"concept_{idx}.png", raw)
    return buf.getvalue()


def _fetch_live_fx_crypto() -> Dict[str, Any]:
    """Načíta aktuálne kurzy mien (EUR základ) a vybraných kryptomien s bezpečným fallbackom."""
    fx_rates: Dict[str, float] = {"EUR": 1.0, "USD": 1.08, "CZK": 25.1, "GBP": 0.85, "CHF": 0.96, "PLN": 4.28, "HUF": 398.0}
    crypto_eur: Dict[str, float] = {"BTC": 88500.0, "ETH": 3100.0, "SOL": 185.0}
    is_live = False
    try:
        req = urllib.request.Request("https://open.er-api.com/v6/latest/EUR", headers={"User-Agent": "VesperApp/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            if isinstance(data.get("rates"), dict):
                for cur in ("EUR", "USD", "CZK", "GBP", "CHF", "PLN", "HUF", "JPY", "CAD", "AUD"):
                    if cur in data["rates"]:
                        fx_rates[cur] = float(data["rates"][cur])
                is_live = True
    except Exception:
        pass
    try:
        req_c = urllib.request.Request(
            "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum,solana&vs_currencies=eur",
            headers={"User-Agent": "VesperApp/1.0"},
        )
        with urllib.request.urlopen(req_c, timeout=5) as resp_c:
            dc = json.loads(resp_c.read().decode("utf-8", errors="ignore"))
            if isinstance(dc.get("bitcoin"), dict) and "eur" in dc["bitcoin"]:
                crypto_eur["BTC"] = float(dc["bitcoin"]["eur"])
                is_live = True
            if isinstance(dc.get("ethereum"), dict) and "eur" in dc["ethereum"]:
                crypto_eur["ETH"] = float(dc["ethereum"]["eur"])
            if isinstance(dc.get("solana"), dict) and "eur" in dc["solana"]:
                crypto_eur["SOL"] = float(dc["solana"]["eur"])
    except Exception:
        pass
    return {
        "fx": fx_rates,
        "crypto_eur": crypto_eur,
        "live": is_live,
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


def _compute_tax_comparison_2026(
    monthly_invoice: float,
    monthly_costs: float = 150.0,
    country: str = "SK",
    dependents: int = 0,
    pausal_mode: bool = True,
) -> Dict[str, Any]:
    """Orientačné porovnanie čistého mesačného príjmu 2026: TPP vs. Živnosť vs. s.r.o. (SK / CZ)."""
    rev_m = max(0.0, float(monthly_invoice or 0.0))
    cost_m = max(0.0, float(monthly_costs or 0.0))
    rev_y = rev_m * 12.0
    cost_y = cost_m * 12.0
    bonus_y = max(0, int(dependents)) * (1200.0 if country == "SK" else 630.0)

    if country == "CZ":
        # CZ orientačný model (v Kč alebo ekvivalentných jednotkách)
        tpp_gross = rev_m / 1.338
        tpp_net = max(0.0, tpp_gross * 0.745 - cost_m) + (bonus_y / 12.0)
        szco_exp = min(rev_y * 0.60, rev_y) if pausal_mode else cost_y
        szco_base = max(0.0, rev_y - szco_exp)
        szco_levies = max(szco_base * 0.50 * 0.427, 8500.0 * 12.0 if rev_y > 0 else 0.0)
        szco_tax = max(0.0, (szco_base - szco_levies) * 0.15 - 30840.0 - bonus_y)
        szco_net = max(0.0, (rev_y - cost_y - szco_levies - szco_tax) / 12.0)
        sro_profit = max(0.0, rev_y - cost_y)
        sro_cit = sro_profit * 0.21
        sro_div = (sro_profit - sro_cit) * 0.15
        sro_net = max(0.0, (sro_profit - sro_cit - sro_div) / 12.0)
    else:
        # SK 2026 orientačný model (EUR): superhrubá = hrubá * 1.362
        tpp_gross = rev_m / 1.362
        tpp_emp_levies = tpp_gross * 0.134
        tpp_nczd = 497.0
        tpp_tax_base = max(0.0, tpp_gross - tpp_emp_levies - tpp_nczd)
        tpp_tax = tpp_tax_base * 0.19
        tpp_net = max(0.0, tpp_gross - tpp_emp_levies - tpp_tax - cost_m) + (bonus_y / 12.0)

        # Živnosť (SK): 60% paušál max 20 000 EUR/rok alebo reálne náklady + odvody + daň 15%/19%
        szco_exp = min(rev_y * 0.60, 20000.0) if pausal_mode else cost_y
        szco_profit_before = max(0.0, rev_y - szco_exp)
        szco_levies = max((szco_profit_before / 1.486) * 0.4715, 420.0 * 12.0 if rev_y > 0 else 0.0)
        szco_tax_rate = 0.15 if rev_y <= 100000.0 else 0.19
        szco_tax_base = max(0.0, szco_profit_before - szco_levies - 5964.0)
        szco_tax = max(0.0, szco_tax_base * szco_tax_rate - bonus_y)
        szco_net = max(0.0, (rev_y - cost_y - szco_levies - szco_tax) / 12.0)

        # 1-osobová s.r.o. (SK 2026): daň PO 10% do 100k (21% nad) + daň z dividend 7%
        sro_profit = max(0.0, rev_y - cost_y - 1200.0)  # min. náklad na účtovníctvo/odvody konateľa
        cit_rate = 0.10 if rev_y <= 100000.0 else 0.21
        sro_cit = sro_profit * cit_rate
        sro_div_tax = max(0.0, (sro_profit - sro_cit) * 0.07)
        sro_net = max(0.0, (sro_profit - sro_cit - sro_div_tax) / 12.0)

    best_mode = max(
        [("TPP / Zamestnanec", tpp_net), ("Živnosť / SZČO", szco_net), ("1-osobová s.r.o.", sro_net)],
        key=lambda x: x[1],
    )[0]
    rows = [
        {"Režim": "TPP / Zamestnanec", "Čistý príjem / mes.": round(tpp_net, 2), "Ročne v čistom": round(tpp_net * 12.0, 2)},
        {"Režim": "Živnosť / SZČO", "Čistý príjem / mes.": round(szco_net, 2), "Ročne v čistom": round(szco_net * 12.0, 2)},
        {"Režim": "1-osobová s.r.o.", "Čistý príjem / mes.": round(sro_net, 2), "Ročne v čistom": round(sro_net * 12.0, 2)},
    ]
    return {
        "best_mode": best_mode,
        "tpp_net": round(tpp_net, 2),
        "szco_net": round(szco_net, 2),
        "sro_net": round(sro_net, 2),
        "chart_labels": ["TPP", "Živnosť", "s.r.o."],
        "chart_vals": [round(tpp_net, 2), round(szco_net, 2), round(sro_net, 2)],
        "table": rows,
    }


def _extract_pdf_pages_numbered(pdf_bytes: bytes, max_chars: int = 28000) -> str:
    """Vyťaží text z PDF súboru po stranách so značkami [Page N] na presné citovanie."""
    if not pdf_bytes:
        return ""
    pages_txt: List[str] = []
    try:
        import pypdf

        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        for p_idx, page in enumerate(reader.pages[:80], start=1):
            txt = (page.extract_text() or "").strip()
            if txt:
                pages_txt.append(f"[Page {p_idx}]\n{txt}")
    except Exception:
        try:
            import fitz

            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            for p_idx, page in enumerate(doc[:80], start=1):
                txt = (page.get_text() or "").strip()
                if txt:
                    pages_txt.append(f"[Page {p_idx}]\n{txt}")
        except Exception:
            pass
    joined = "\n\n".join(pages_txt)
    return joined[:max_chars]


def _inspect_scam_heuristics(text: str) -> Dict[str, Any]:
    """Deterministicky nájde typické technické znaky phishingu a scamu."""
    src = text or ""
    low = src.lower()
    flags: List[str] = []
    score = 0
    urls = re.findall(r"https?://[^\s<>\"']+", src, flags=re.IGNORECASE)
    shorteners = ("bit.ly", "tinyurl.com", "t.co", "rb.gy", "cutt.ly", "is.gd", "shorturl")
    for u in urls:
        u_low = u.lower()
        if any(sh in u_low for sh in shorteners):
            flags.append(f"URL shortener detected: {u[:48]}")
            score += 22
        if "xn--" in u_low:
            flags.append(f"Punycode / lookalike domain: {u[:48]}")
            score += 30
        if re.search(r"https?://\d{1,3}(?:\.\d{1,3}){3}", u_low):
            flags.append(f"Direct IP URL: {u[:48]}")
            score += 28
        if u_low.startswith("http://"):
            flags.append(f"Unencrypted HTTP link: {u[:48]}")
            score += 12
    urgency_words = ("urgent", "okamžite", "suspended", "zablokovan", "24 hod", "verify your account", "heslo", "pin", "otp", "cvv", "výhra", "prize", "dhl", "packeta", "colné")
    matched_urg = [w for w in urgency_words if w in low]
    if matched_urg:
        flags.append(f"Urgency / bait keywords: {', '.join(matched_urg[:5])}")
        score += min(35, len(matched_urg) * 10)
    return {"urls": urls[:10], "flags": flags, "heuristic_score": min(100, score)}


def _build_knowledge_graph_html(
    threads: Dict[str, Any],
    knowledge: List[Dict[str, Any]],
    bookmarks: List[Dict[str, Any]],
) -> str:
    """Vytvorí interaktívny SVG/Canvas Knowledge Graph prepájajúci vlákna, pamäť a záložky."""
    nodes: List[Dict[str, Any]] = []
    edges: List[Tuple[int, int]] = []
    node_words: List[set] = []

    def _toks(txt: str) -> set:
        return {w for w in re.findall(r"[a-záčďéíĺľňóôŕšťúýž0-9]{4,}", (txt or "").lower()) if w not in ("vesper", "nový", "rozhovor", "thread", "https")}

    for tid, tdata in list(threads.items())[:18]:
        if not isinstance(tdata, dict) or tdata.get("incognito"):
            continue
        lbl = str(tdata.get("title") or tid)[:28]
        snip = " ".join(str(m.get("content") or "")[:120] for m in tdata.get("messages", [])[:3])
        nodes.append({"id": len(nodes), "label": lbl, "kind": "chat", "color": "#2DD4BF"})
        node_words.append(_toks(f"{lbl} {tdata.get('folder', '')} {snip}"))

    for kn in knowledge[:12]:
        lbl = str(kn.get("title") or "Rule")[:28]
        nodes.append({"id": len(nodes), "label": f"🧠 {lbl}", "kind": "memory", "color": "#F59E0B"})
        node_words.append(_toks(f"{lbl} {kn.get('category', '')} {kn.get('content', '')}"))

    for bm in bookmarks[:10]:
        lbl = str(bm.get("thread_title") or "Bookmark")[:24]
        nodes.append({"id": len(nodes), "label": f"★ {lbl}", "kind": "bookmark", "color": "#818CF8"})
        node_words.append(_toks(f"{lbl} {bm.get('snippet', '')}"))

    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            if len(node_words[i] & node_words[j]) >= 1:
                edges.append((i, j))

    nodes_json = json.dumps(nodes, ensure_ascii=False)
    edges_json = json.dumps(edges)
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
body {{ margin:0; background:#0B0D10; color:#E5E7EB; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; overflow:hidden; }}
#bar {{ padding:8px 12px; display:flex; gap:10px; align-items:center; background:#14171D; border-bottom:1px solid #262B35; font-size:12px; }}
.dot {{ width:9px; height:9px; border-radius:50%; display:inline-block; margin-right:4px; }}
#tip {{ position:fixed; bottom:10px; left:12px; background:rgba(20,23,29,0.92); border:1px solid #2D3340; padding:6px 10px; border-radius:8px; font-size:12px; pointer-events:none; }}
canvas {{ display:block; width:100%; height:360px; cursor:grab; }}
</style></head><body>
<div id="bar">
  <span><span class="dot" style="background:#2DD4BF"></span>Chats</span>
  <span><span class="dot" style="background:#F59E0B"></span>Memory</span>
  <span><span class="dot" style="background:#818CF8"></span>Bookmarks</span>
  <span style="margin-left:auto;color:#9CA3AF;">{len(nodes)} nodes · {len(edges)} links</span>
</div>
<canvas id="c" width="900" height="360"></canvas>
<div id="tip">Hover a node to inspect connections</div>
<script>
const nodes = {nodes_json};
const edges = {edges_json};
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');
const tip = document.getElementById('tip');
const W = cv.width, H = cv.height;
nodes.forEach((n, i) => {{
  const a = (i / Math.max(1, nodes.length)) * Math.PI * 2;
  const r = 105 + (i % 3) * 32;
  n.x = W/2 + Math.cos(a) * r;
  n.y = H/2 + Math.sin(a) * (r * 0.72);
}});
let hov = -1;
function draw() {{
  ctx.clearRect(0, 0, W, H);
  edges.forEach(([a, b]) => {{
    const na = nodes[a], nb = nodes[b];
    if (!na || !nb) return;
    const hi = (hov === a || hov === b);
    ctx.strokeStyle = hi ? 'rgba(45,212,191,0.85)' : 'rgba(148,163,184,0.22)';
    ctx.lineWidth = hi ? 1.8 : 1;
    ctx.beginPath(); ctx.moveTo(na.x, na.y); ctx.lineTo(nb.x, nb.y); ctx.stroke();
  }});
  nodes.forEach((n, idx) => {{
    const hi = hov === idx;
    ctx.fillStyle = n.color;
    ctx.beginPath(); ctx.arc(n.x, n.y, hi ? 8 : 5.5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = hi ? '#FFFFFF' : '#CBD5E1';
    ctx.font = hi ? '600 11px sans-serif' : '10px sans-serif';
    ctx.fillText(n.label, n.x + 9, n.y + 3);
  }});
}}
cv.addEventListener('mousemove', (e) => {{
  const r = cv.getBoundingClientRect();
  const mx = (e.clientX - r.left) * (W / r.width);
  const my = (e.clientY - r.top) * (H / r.height);
  hov = -1;
  for (let i = 0; i < nodes.length; i++) {{
    if (Math.hypot(nodes[i].x - mx, nodes[i].y - my) < 16) {{ hov = i; break; }}
  }}
  if (hov >= 0) {{
    const deg = edges.filter(([a,b]) => a === hov || b === hov).length;
    tip.textContent = nodes[hov].label + ' (' + deg + ' connections)';
  }} else {{
    tip.textContent = 'Hover a node to inspect connections';
  }}
  draw();
}});
draw();
</script></body></html>"""


def _build_pomodoro_widget_html(todos: List[Dict[str, Any]], title: str = "Focus Sprint") -> str:
    """Vytvorí čistý interaktívny Pomodoro časovač (25/5/15) napojený na aktívne úlohy."""
    open_tasks = [str(td.get("text") or "")[:58] for td in (todos or []) if not td.get("done")][:4]
    task_items = "".join(f"<li>{html_lib.escape(t_txt)}</li>" for t_txt in open_tasks) or "<li>Deep Work Session</li>"
    safe_title = html_lib.escape(title)
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
body {{ margin:0; background:#14171D; color:#F3F4F6; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; padding:12px 14px; }}
.row {{ display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }}
.clock {{ font-size:2rem; font-weight:800; font-variant-numeric:tabular-nums; color:#2DD4BF; letter-spacing:0.03em; }}
.btns {{ display:flex; gap:6px; flex-wrap:wrap; }}
button {{ background:#1F242D; color:#F3F4F6; border:1px solid #303744; border-radius:8px; padding:6px 11px; font-size:12px; font-weight:600; cursor:pointer; }}
button.prim {{ background:#0F766E; border-color:#0F766E; color:#fff; }}
ul {{ margin:8px 0 0 18px; padding:0; font-size:12px; color:#A1A1AA; }}
</style></head><body>
<div class="row">
  <div>
    <div style="font-size:11px;color:#9CA3AF;font-weight:600;text-transform:uppercase;">{safe_title}</div>
    <div id="tm" class="clock">25:00</div>
  </div>
  <div class="btns">
    <button class="prim" onclick="toggle()" id="btnPlay">▶ Start</button>
    <button onclick="setMode(25)">25m</button>
    <button onclick="setMode(5)">5m</button>
    <button onclick="setMode(15)">15m</button>
    <button onclick="reset()">↺</button>
  </div>
</div>
<ul>{task_items}</ul>
<script>
let secs = 25 * 60, initSecs = 25 * 60, timer = null;
function fmt(s) {{ return String(Math.floor(s/60)).padStart(2,'0') + ':' + String(s%60).padStart(2,'0'); }}
function paint() {{ document.getElementById('tm').textContent = fmt(secs); }}
function chime() {{
  try {{
    const a = new (window.AudioContext || window.webkitAudioContext)();
    const o = a.createOscillator(), g = a.createGain();
    o.connect(g); g.connect(a.destination); o.frequency.value = 660;
    g.gain.setValueAtTime(0.15, a.currentTime);
    g.gain.exponentialRampToValueAtTime(0.001, a.currentTime + 0.6);
    o.start(); o.stop(a.currentTime + 0.6);
  }} catch(e) {{}}
}}
function toggle() {{
  if (timer) {{ clearInterval(timer); timer = null; document.getElementById('btnPlay').textContent = '▶ Start'; return; }}
  document.getElementById('btnPlay').textContent = '⏸ Pause';
  timer = setInterval(() => {{
    if (secs > 0) {{ secs--; paint(); }}
    else {{ clearInterval(timer); timer = null; document.getElementById('btnPlay').textContent = '▶ Start'; chime(); }}
  }}, 1000);
}}
function setMode(m) {{ if (timer) {{ clearInterval(timer); timer = null; document.getElementById('btnPlay').textContent = '▶ Start'; }} initSecs = m * 60; secs = initSecs; paint(); }}
function reset() {{ setMode(initSecs / 60); }}
</script></body></html>"""


def build_api_contents(messages: List[Dict[str, Any]], fast_mode: bool = True) -> List[Any]:
    """Zostaví zoznam types.Content z posledných správ vrátane viacerých príloh (optimalizované pre latenciu)."""
    window = 8 if fast_mode else 14
    recent = messages[-window:] if len(messages) > window else messages
    formatted: List[Any] = []
    total = len(recent)

    for idx, msg in enumerate(recent):
        text_val = msg.get("content", "")
        has_extra = bool(msg.get("extra_media"))
        if not text_val and not msg.get("image_bytes") and not msg.get("pdf_bytes") and not has_extra:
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
        if is_latest_attachments and has_extra:
            for xm in msg.get("extra_media", [])[:8]:
                xb = xm.get("bytes")
                xmime = xm.get("mime")
                if isinstance(xb, (bytes, bytearray)) and xmime:
                    parts.append(types.Part.from_bytes(data=bytes(xb), mime_type=xmime))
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


def _get_tts_genai_client(api_key: str) -> Any:
    """Vytvorí Gemini klienta s v1beta API (vyžadované pre speechConfig a TTS modely)."""
    if not HAS_GENAI or genai is None:
        return None
    if types is not None and hasattr(types, "HttpOptions"):
        try:
            return genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))
        except Exception:
            pass
    try:
        return genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    except Exception:
        pass
    try:
        return get_cached_genai_client(api_key) or genai.Client(api_key=api_key)
    except Exception:
        return None


def _clean_text_for_tts(raw_text: str) -> str:
    """Pripraví čistý plynulý text na hlasové prečítanie bez Markdown značiek a surového kódu."""
    txt = str(raw_text or "").strip()
    if not txt:
        return ""
    # Nahraď veľké bloky kódu stručnou pauzou, aby TTS nehalucinoval na syntaxi
    without_code = re.sub(r"```[\s\S]*?```", " ", txt)
    if not without_code.strip():
        without_code = _strip_markdown_for_doc(txt)
    cleaned = re.sub(r"\[([^\]]+)\]\((https?://[^\)]+)\)", r"\1", without_code)
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    cleaned = _strip_markdown_for_doc(cleaned)
    cleaned = re.sub(r"^[#>*|\-\s]+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:1800]


def _synthesize_tts_single(
    api_key: str,
    spoken_text: str,
    voice_name: str,
    model_name: str,
) -> Tuple[bytes, str]:
    """Jedno volanie Gemini TTS modelu; vráti (wav_bytes, error_str)."""
    if not spoken_text.strip() or not HAS_GENAI or genai is None or types is None:
        return b"", "Missing text or google-genai SDK"
    clients: List[Any] = []
    try:
        c_beta = _get_tts_genai_client(api_key)
        if c_beta is not None:
            clients.append(c_beta)
    except Exception as exc:
        return b"", f"{model_name}: {str(exc)[:180]}"
    try:
        c_def = get_cached_genai_client(api_key)
        if c_def is not None and c_def is not c_beta:
            clients.append(c_def)
    except Exception:
        pass
    if not clients:
        return b"", f"{model_name}: Failed to initialize Gemini client"

    last_err = ""
    for client in clients:
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=spoken_text[:1800],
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
                        raw_audio = _extract_inline_audio_bytes(inline.data)
                        if raw_audio:
                            if not raw_audio.startswith(b"RIFF"):
                                return pcm24k_to_wav_bytes(raw_audio, sample_rate=24000), ""
                            return raw_audio, ""
            last_err = f"{model_name}: empty audio payload"
        except Exception as exc:
            last_err = f"{model_name}: {str(exc)[:180]}"
            err_low = last_err.lower()
            # Ak model neexistuje alebo prekročil kvótu, netreba opakovať s druhým klientom
            if any(tok in err_low for tok in ("404", "not_found", "not found", "429", "quota", "resource_exhausted", "permission")):
                break
    return b"", last_err


def _synthesize_tts_wav(api_key: str, text_to_speak: str, voice_name: str) -> bytes:
    """Prevedie textovú odpoveď na prirodzený 24kHz WAV hlas s automatickým fallbackom TTS modelov."""
    spoken = _clean_text_for_tts(text_to_speak)
    if not spoken or not HAS_GENAI or genai is None or types is None:
        return b""
    dead_tts = set(st.session_state.get("vesper_dead_tts_models", []))
    candidates = [m for m in TTS_MODELS if m not in dead_tts] or list(TTS_MODELS)
    for m_name in candidates:
        wav_b, err_s = _synthesize_tts_single(api_key, spoken, voice_name, m_name)
        if wav_b:
            return wav_b
        err_l = err_s.lower()
        if "404" in err_l or "not_found" in err_l or "not found" in err_l or "is not supported" in err_l:
            dead_tts.add(m_name)
            st.session_state.vesper_dead_tts_models = list(dead_tts)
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


def _is_safe_public_url(url: str) -> bool:
    """Overí, či je URL verejná HTTP(S) adresa (ochrana pred SSRF na lokálne/privátne siete)."""
    try:
        parsed = urllib.parse.urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.lower().strip("[]")
        if host in ("localhost", "ip6-localhost") or host.endswith(".local"):
            return False
        try:
            ip_obj = ipaddress.ip_address(host)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
                return False
        except ValueError:
            try:
                infos = socket.getaddrinfo(host, None)
                for info in infos[:3]:
                    ip_str = info[4][0]
                    ip_obj = ipaddress.ip_address(ip_str)
                    if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                        return False
            except Exception:
                return True
        return True
    except Exception:
        return False


def is_youtube_url(url: str) -> bool:
    """Rozpozná YouTube video odkaz."""
    low = (url or "").lower()
    return any(dom in low for dom in ("youtube.com/watch", "youtu.be/", "youtube.com/shorts/"))


def extract_urls_from_text(text: str, limit: int = 3) -> List[str]:
    """Extrahuje jedinečné bezpečné HTTP(S) odkazy zo správy používateľa."""
    raw_urls = re.findall(r"https?://[^\s<>\]\)\"']+", text or "")
    out: List[str] = []
    seen = set()
    for raw_u in raw_urls:
        clean_u = raw_u.rstrip(".,;:!?)")
        if clean_u not in seen and _is_safe_public_url(clean_u):
            seen.add(clean_u)
            out.append(clean_u)
            if len(out) >= limit:
                break
    return out


class _ReadableHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t_low = tag.lower()
        if t_low in ("script", "style", "noscript", "svg"):
            self._skip_depth += 1
        elif t_low == "title":
            self._in_title = True
        elif t_low in ("p", "h1", "h2", "h3", "h4", "li", "br", "tr", "div"):
            self.text_parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t_low = tag.lower()
        if t_low in ("script", "style", "noscript", "svg") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif t_low == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
        else:
            txt = data.strip()
            if txt:
                self.text_parts.append(txt + " ")


def fetch_url_readable_text(url: str, max_chars: int = 9000) -> Dict[str, str]:
    """Stiahne a vyčistí text z webovej stránky (alebo metadáta YouTube videa)."""
    if not _is_safe_public_url(url):
        return {"url": url, "title": "", "text": "", "is_youtube": "0"}

    yt_flag = is_youtube_url(url)
    try:
        if yt_flag:
            oembed_url = f"https://www.youtube.com/oembed?url={urllib.parse.quote(url, safe='')}&format=json"
            req = urllib.request.Request(oembed_url, headers={"User-Agent": "VesperBot/1.0"})
            with urllib.request.urlopen(req, timeout=6.0) as resp:
                raw_json = json.loads(resp.read(120000).decode("utf-8", errors="ignore"))
            title = str(raw_json.get("title", "YouTube Video"))
            author = str(raw_json.get("author_name", ""))
            return {
                "url": url,
                "title": title,
                "text": f"YouTube Video: {title} | Autor/Kanál: {author} | URL: {url}",
                "is_youtube": "1",
            }
    except Exception:
        pass

    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; VesperAssistant/1.0)",
                "Accept-Language": "sk,en;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=7.0) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            raw_bytes = resp.read(650000)
        if "json" in ctype or "text/plain" in ctype or "markdown" in ctype:
            decoded = raw_bytes.decode("utf-8", errors="ignore")
            return {"url": url, "title": url, "text": decoded[:max_chars], "is_youtube": "1" if yt_flag else "0"}

        html_str = raw_bytes.decode("utf-8", errors="ignore")
        parser = _ReadableHTMLParser()
        parser.feed(html_str)
        title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip() or url
        body = re.sub(r"\n{3,}", "\n\n", "".join(parser.text_parts)).strip()
        return {
            "url": url,
            "title": title[:140],
            "text": body[:max_chars],
            "is_youtube": "1" if yt_flag else "0",
        }
    except Exception:
        return {"url": url, "title": url, "text": "", "is_youtube": "1" if yt_flag else "0"}


def enrich_prompt_with_urls(prompt_text: str) -> Tuple[str, List[Dict[str, str]], List[str]]:
    """Načíta prípadné URL / YouTube odkazy z textu a pripraví obohatený kontext pre model."""
    urls = extract_urls_from_text(prompt_text, limit=3)
    if not urls:
        return "", [], []

    ctx_blocks: List[str] = []
    loaded_meta: List[Dict[str, str]] = []
    yt_urls: List[str] = []

    for u in urls:
        info = fetch_url_readable_text(u)
        if info.get("is_youtube") == "1":
            yt_urls.append(u)
        txt = (info.get("text") or "").strip()
        if txt:
            title = info.get("title") or u
            loaded_meta.append({"url": u, "title": title})
            ctx_blocks.append(f"[OBSAH ODKAZU: {title} ({u})]\n{txt}")

    return "\n\n".join(ctx_blocks), loaded_meta, yt_urls


def execute_python_sandbox(code_str: str, timeout_sec: float = 5.0) -> Tuple[bool, str]:
    """Bezpečne spustí Python kód zo Štúdia v izolovanom prostredí bez sieťových/systémových volaní."""
    try:
        tree = ast.parse(code_str)
    except SyntaxError as syn_err:
        return False, f"SyntaxError (riadok {syn_err.lineno}): {syn_err.msg}"

    blocked_modules = {
        "os", "sys", "subprocess", "socket", "shutil", "pathlib", "ctypes",
        "importlib", "urllib", "requests", "http", "ftplib", "sqlite3", "pickle",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in blocked_modules:
                    return False, f"Bezpečnostné obmedzenie: modul `{root_mod}` nie je v pieskovisku povolený."
        elif isinstance(node, ast.ImportFrom):
            root_mod = (node.module or "").split(".")[0]
            if root_mod in blocked_modules:
                return False, f"Bezpečnostné obmedzenie: modul `{root_mod}` nie je v pieskovisku povolený."
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in ("open", "exec", "eval", "compile", "__import__", "input"):
                return False, f"Bezpečnostné obmedzenie: funkcia `{node.func.id}()` nie je v pieskovisku povolená."

    import collections
    import itertools
    import math
    import random
    import statistics

    allowed_mods: Dict[str, Any] = {
        "math": math,
        "statistics": statistics,
        "json": json,
        "csv": csv,
        "datetime": datetime,
        "re": re,
        "itertools": itertools,
        "collections": collections,
        "random": random,
    }
    if HAS_PANDAS and pd is not None:
        allowed_mods["pandas"] = pd
        allowed_mods["pd"] = pd

    def _safe_import(name: str, globals_arg: Any = None, locals_arg: Any = None, fromlist: Any = (), level: int = 0) -> Any:
        root = name.split(".")[0]
        if root in allowed_mods:
            return allowed_mods[root]
        raise ImportError(f"Modul `{name}` nie je v pieskovisku povolený.")

    safe_builtins: Dict[str, Any] = {
        "abs": abs, "all": all, "any": any, "bin": bin, "bool": bool, "chr": chr,
        "dict": dict, "divmod": divmod, "enumerate": enumerate, "filter": filter,
        "float": float, "format": format, "frozenset": frozenset, "hex": hex,
        "int": int, "isinstance": isinstance, "len": len, "list": list, "map": map,
        "max": max, "min": min, "next": next, "oct": oct, "ord": ord, "pow": pow,
        "print": print, "range": range, "repr": repr, "reversed": reversed,
        "round": round, "set": set, "slice": slice, "sorted": sorted, "str": str,
        "sum": sum, "tuple": tuple, "type": type, "zip": zip,
        "Exception": Exception, "ValueError": ValueError, "TypeError": TypeError,
        "KeyError": KeyError, "IndexError": IndexError, "ZeroDivisionError": ZeroDivisionError,
        "__import__": _safe_import,
    }
    exec_ns: Dict[str, Any] = {"__builtins__": safe_builtins, **allowed_mods}

    def _run_target() -> Tuple[bool, str]:
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                exec(compile(tree, "<vesper_studio>", "exec"), exec_ns, exec_ns)
            return True, buf.getvalue().strip()
        except Exception as run_exc:
            out_txt = buf.getvalue().strip()
            err_line = f"{type(run_exc).__name__}: {run_exc}"
            return False, (f"{out_txt}\n{err_line}".strip() if out_txt else err_line)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        fut = pool.submit(_run_target)
        try:
            return fut.result(timeout=timeout_sec)
        except concurrent.futures.TimeoutError:
            return False, f"Časový limit vykonávania ({timeout_sec:.0f}s) bol prekročený."


def build_csv_chart_html(
    labels: List[str],
    values: List[float],
    chart_type: str,
    y_label: str,
    theme: str,
) -> str:
    """Vykreslí čistý interaktívny vektorový SVG graf z CSV stĺpcov bez externých knižníc."""
    bg = "#0B0D10" if theme == "dark" else "#FAF9F6"
    fg = "#F4F4F5" if theme == "dark" else "#1C1917"
    muted = "#94A3B8" if theme == "dark" else "#57534E"
    grid_col = "rgba(255,255,255,0.1)" if theme == "dark" else "rgba(0,0,0,0.1)"
    palette = ["#2DD4BF", "#38BDF8", "#818CF8", "#F59E0B", "#F472B6", "#34D399", "#FB7185", "#A78BFA"]

    items = list(zip(labels[:24], values[:24]))
    if not items:
        return f"<html><body style='background:{bg};color:{fg};font-family:sans-serif;padding:20px;'>No numeric data</body></html>"

    w, h = 640, 340
    pad_l, pad_r, pad_t, pad_b = 58, 24, 28, 72
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    max_v = max(max(v for _, v in items), 0.0)
    min_v = min(min(v for _, v in items), 0.0)
    span = max(max_v - min_v, 1e-6)

    svg_parts: List[str] = []
    if chart_type == "pie":
        total_abs = sum(abs(v) for _, v in items) or 1.0
        cx, cy, r = 210, 165, 115
        angle = -90.0
        import math
        for idx, (lbl, val) in enumerate(items[:10]):
            frac = abs(val) / total_abs
            sweep = frac * 360.0
            a1 = math.radians(angle)
            a2 = math.radians(angle + sweep)
            x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
            x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
            large = 1 if sweep > 180 else 0
            col = palette[idx % len(palette)]
            if sweep >= 359.9:
                svg_parts.append(f"<circle cx='{cx}' cy='{cy}' r='{r}' fill='{col}'><title>{html_lib.escape(lbl)}: {val:g}</title></circle>")
            else:
                svg_parts.append(
                    f"<path d='M {cx} {cy} L {x1:.1f} {y1:.1f} A {r} {r} 0 {large} 1 {x2:.1f} {y2:.1f} Z' "
                    f"fill='{col}' stroke='{bg}' stroke-width='2'><title>{html_lib.escape(lbl)}: {val:g} ({frac*100:.1f}%)</title></path>"
                )
            ly = 40 + idx * 24
            svg_parts.append(f"<rect x='365' y='{ly-10}' width='12' height='12' rx='3' fill='{col}'/>")
            svg_parts.append(f"<text x='384' y='{ly}' fill='{fg}' font-size='12'>{html_lib.escape(lbl[:22])} ({val:g})</text>")
            angle += sweep
    else:
        for gi in range(5):
            gv = min_v + (span * gi / 4.0)
            gy = pad_t + plot_h - ((gv - min_v) / span) * plot_h
            svg_parts.append(f"<line x1='{pad_l}' y1='{gy:.1f}' x2='{w-pad_r}' y2='{gy:.1f}' stroke='{grid_col}' stroke-dasharray='3,3'/>")
            svg_parts.append(f"<text x='{pad_l-8}' y='{gy+4:.1f}' text-anchor='end' fill='{muted}' font-size='11'>{gv:.1f}</text>")

        zero_y = pad_t + plot_h - ((0.0 - min_v) / span) * plot_h
        n = len(items)
        step_x = plot_w / max(n, 1)

        if chart_type == "line":
            pts = []
            for idx, (lbl, val) in enumerate(items):
                px = pad_l + idx * step_x + step_x / 2.0
                py = pad_t + plot_h - ((val - min_v) / span) * plot_h
                pts.append((px, py, lbl, val))
            poly = " ".join(f"{px:.1f},{py:.1f}" for px, py, _, _ in pts)
            svg_parts.append(f"<polyline fill='none' stroke='#2DD4BF' stroke-width='3' points='{poly}'/>")
            for px, py, lbl, val in pts:
                svg_parts.append(f"<circle cx='{px:.1f}' cy='{py:.1f}' r='5' fill='#38BDF8' stroke='{bg}' stroke-width='2'><title>{html_lib.escape(lbl)}: {val:g}</title></circle>")
                svg_parts.append(f"<text x='{px:.1f}' y='{h-pad_b+18}' text-anchor='middle' fill='{muted}' font-size='10'>{html_lib.escape(lbl[:10])}</text>")
        else:
            bar_w = max(8.0, min(44.0, step_x * 0.66))
            for idx, (lbl, val) in enumerate(items):
                px = pad_l + idx * step_x + (step_x - bar_w) / 2.0
                val_y = pad_t + plot_h - ((val - min_v) / span) * plot_h
                by = min(val_y, zero_y)
                bh = max(2.0, abs(zero_y - val_y))
                col = palette[idx % len(palette)]
                svg_parts.append(
                    f"<rect x='{px:.1f}' y='{by:.1f}' width='{bar_w:.1f}' height='{bh:.1f}' rx='4' fill='{col}'>"
                    f"<title>{html_lib.escape(lbl)}: {val:g}</title></rect>"
                )
                svg_parts.append(f"<text x='{px+bar_w/2:.1f}' y='{h-pad_b+18}' text-anchor='middle' fill='{muted}' font-size='10'>{html_lib.escape(lbl[:10])}</text>")

    return (
        "<!DOCTYPE html><html><head><meta charset='UTF-8' />"
        f"<style>body{{margin:0;background:{bg};color:{fg};font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;padding:8px;}}"
        "svg{width:100%;max-width:680px;height:auto;}</style></head>"
        f"<body><div style='font-size:12px;color:{muted};margin-bottom:4px;'>{html_lib.escape(y_label)}</div>"
        f"<svg viewBox='0 0 {w} {h}' xmlns='http://www.w3.org/2000/svg'>{''.join(svg_parts)}</svg></body></html>"
    )


def synthesize_reply_tts_across_keys(api_keys: List[str], raw_text: str, voice_name: str = "Zephyr") -> bytes:
    """Na vyžiadanie používateľa prevedie hotovú odpoveď na WAV audio cez TTS modely alebo Live fallback."""
    st.session_state["vesper_last_tts_error"] = ""
    clean_spoken = _clean_text_for_tts(raw_text)
    if not clean_spoken or not api_keys or not HAS_GENAI or genai is None or types is None:
        st.session_state["vesper_last_tts_error"] = "Empty text or missing API key."
        return b""

    dead_tts = set(st.session_state.get("vesper_dead_tts_models", []))
    candidate_tts = [m for m in TTS_MODELS if m not in dead_tts] or list(TTS_MODELS)
    errs: List[str] = []

    # 1. Dedikované Gemini TTS modely (s v1beta a rotáciou kľúčov)
    for m_name in candidate_tts:
        for key in api_keys:
            audio_bytes, err_s = _synthesize_tts_single(key, clean_spoken, voice_name, m_name)
            if audio_bytes:
                return audio_bytes if audio_bytes.startswith(b"RIFF") else pcm24k_to_wav_bytes(audio_bytes, sample_rate=24000)
            if err_s:
                errs.append(err_s)
                err_l = err_s.lower()
                if "429" in err_l or "quota" in err_l or "resource_exhausted" in err_l:
                    continue
                if "404" in err_l or "not_found" in err_l or "not found" in err_l or "is not supported" in err_l:
                    dead_tts.add(m_name)
                    st.session_state.vesper_dead_tts_models = list(dead_tts)
                    break
                break

    # 2. Záložný pokus cez Gemini Live Audio, ak TTS modely nemajú na kľúči kvótu/prístup
    dead_live = set(st.session_state.get("vesper_dead_live_models", []))
    candidate_live = [m for m in LIVE_MODELS if m not in dead_live] or list(LIVE_MODELS)
    for live_m in candidate_live:
        for key in api_keys[:3]:
            try:
                res = _run_async_coro(
                    _async_gemini_live_exchange(
                        api_key=key,
                        model_name=live_m,
                        voice_name=voice_name,
                        system_instruction="You are a verbatim text-to-speech narrator. Read the user's text aloud accurately in its original language without adding commentary.",
                        pcm16k=None,
                        text_prompt=clean_spoken[:1400],
                    )
                )
                wav_live = res.get("wav_bytes") or b""
                if wav_live:
                    return wav_live if wav_live.startswith(b"RIFF") else pcm24k_to_wav_bytes(wav_live, sample_rate=24000)
            except Exception as exc:
                errs.append(f"{live_m}: {str(exc)[:140]}")
                err_l = str(exc).lower()
                if "429" in err_l or "quota" in err_l:
                    continue
                break

    if errs:
        st.session_state["vesper_last_tts_error"] = errs[-1]
    return b""


def run_single_gemini_reply(
    api_keys: List[str],
    model_name: str,
    api_contents: List[Any],
    system_instruction: str,
    web_search: bool,
    temperature: float,
    persona: str,
    fast_mode: bool = True,
    dead_models_snapshot: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Vykoná jeden kompletný ne-streamovaný dotaz (bezpečný aj pre paralelné A/B vlákna a workflow)."""
    if not HAS_GENAI or genai is None or types is None:
        return {"ok": False, "model": model_name, "text": "", "error": "Missing google-genai"}

    t0 = time.perf_counter()
    dead = set(dead_models_snapshot or [])
    fallback_order = [model_name, "gemini-3.1-flash-lite", "gemini-4-hydrogen", "gemini-2.5-flash", "gemini-4-neon"]
    candidates: List[str] = []
    for m in fallback_order:
        if m not in candidates and (m not in dead or m == model_name):
            candidates.append(m)

    tools = None
    if web_search:
        try:
            tools = [types.Tool(google_search=types.GoogleSearch())]
        except Exception:
            tools = [{"google_search": {}}]

    last_err = ""
    for m_cand in candidates:
        is_g4 = m_cand.startswith("gemini-4-")
        for key in api_keys:
            try:
                client = genai.Client(api_key=key)
                cfg_kw: Dict[str, Any] = {"system_instruction": system_instruction}
                if not is_g4:
                    cfg_kw["temperature"] = temperature
                if tools is not None:
                    cfg_kw["tools"] = tools
                if is_g4 and hasattr(types, "ThinkingConfig") and hasattr(types, "ThinkingLevel"):
                    try:
                        lvl = types.ThinkingLevel.LOW if fast_mode or persona != "thinker" else types.ThinkingLevel.MEDIUM
                        cfg_kw["thinking_config"] = types.ThinkingConfig(thinking_level=lvl)
                    except Exception:
                        pass
                elif not is_g4 and hasattr(types, "ThinkingConfig"):
                    try:
                        cfg_kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0 if persona != "thinker" else 512)
                    except Exception:
                        pass

                try:
                    resp = client.models.generate_content(
                        model=m_cand,
                        contents=api_contents,
                        config=types.GenerateContentConfig(**cfg_kw),
                    )
                except Exception as cfg_exc:
                    if any(tok in str(cfg_exc).lower() for tok in ("thinking", "unknown", "invalid_argument", "tool")):
                        cfg_kw.pop("thinking_config", None)
                        cfg_kw.pop("tools", None)
                        resp = client.models.generate_content(
                            model=m_cand,
                            contents=api_contents,
                            config=types.GenerateContentConfig(**cfg_kw),
                        )
                    else:
                        raise

                txt = (getattr(resp, "text", None) or "").strip()
                if txt:
                    return {
                        "ok": True,
                        "model": m_cand,
                        "text": txt,
                        "latency_sec": round(max(0.1, time.perf_counter() - t0), 2),
                        "error": "",
                    }
            except Exception as exc:
                last_err = str(exc)
                err_l = last_err.lower()
                if "429" in err_l or "quota" in err_l or "resource_exhausted" in err_l:
                    continue
                if "404" in err_l or "not_found" in err_l or "not found" in err_l:
                    break
                break
    return {
        "ok": False,
        "model": model_name,
        "text": "",
        "latency_sec": round(max(0.1, time.perf_counter() - t0), 2),
        "error": last_err or "Nepodarilo sa získať odpoveď.",
    }


# ==============================================================================
# 11. VYKRESĽOVANIE ŠTÚDIA ARTEFAKTOV (LIVE HTML / SVG / MERMAID / CSV / PYTHON)
# ==============================================================================
def build_sandbox_html(kind: str, code_str: str, theme: str) -> str:
    """Zabalí HTML, SVG alebo Mermaid artefakt do bezpečného responzívneho dokumentu."""
    bg = "#0B0D10" if theme == "dark" else "#FAF9F6"
    fg = "#F4F4F5" if theme == "dark" else "#1C1917"

    if kind == "svg":
        return (
            "<!DOCTYPE html><html><head><meta charset='UTF-8' />"
            f"<style>*{{box-sizing:border-box;margin:0;padding:0;}}body{{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;background:{bg};}}svg{{max-width:100%;height:auto;}}</style>"
            f"</head><body>{code_str}</body></html>"
        )

    if kind == "mermaid":
        m_theme = "dark" if theme == "dark" else "default"
        safe_code = html_lib.escape(code_str)
        return (
            "<!DOCTYPE html><html><head><meta charset='UTF-8' />"
            f"<style>*{{box-sizing:border-box;}}body{{margin:0;padding:14px;background:{bg};color:{fg};font-family:system-ui,sans-serif;}}"
            ".toolbar{display:flex;gap:8px;margin-bottom:10px;align-items:center;}"
            ".btn{background:#181D26;color:#F4F4F5;border:1px solid rgba(255,255,255,0.14);border-radius:8px;padding:4px 10px;cursor:pointer;font-size:12px;}"
            "#mwrap{overflow:auto;min-height:420px;display:flex;justify-content:center;align-items:flex-start;transform-origin:top center;}</style>"
            "<script type='module'>"
            "import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';"
            f"mermaid.initialize({{startOnLoad:true,theme:'{m_theme}',securityLevel:'loose'}});"
            "window._zoom=1;window.z=function(d){window._zoom=Math.max(0.4,Math.min(2.5,window._zoom+d));"
            "const el=document.getElementById('mwrap');if(el)el.style.transform='scale('+window._zoom+')';};"
            "window.dlSvg=function(){const s=document.querySelector('#mwrap svg');if(!s)return;"
            "const b=new Blob([s.outerHTML],{type:'image/svg+xml'});const a=document.createElement('a');"
            "a.href=URL.createObjectURL(b);a.download='vesper_diagram.svg';a.click();};"
            "</script></head><body>"
            "<div class='toolbar'>"
            "<button class='btn' onclick='z(0.15)'>＋ Zoom</button>"
            "<button class='btn' onclick='z(-0.15)'>－ Zoom</button>"
            "<button class='btn' onclick='dlSvg()'>SVG</button>"
            "</div>"
            f"<div id='mwrap'><pre class='mermaid'>{safe_code}</pre></div>"
            "</body></html>"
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
        if kind in ("html", "svg", "mermaid"):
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
                if st.button("⚡ Live Preview", key=f"live_ref_{art_key}"):
                    st.rerun()

        elif kind == "csv":
            tab_table, tab_chart, tab_editor = st.tabs([t["studio_data"], t["studio_chart_tab"], t["studio_editor"]])
            headers, rows = parse_csv_to_rows(current_code)
            with tab_table:
                if rows and HAS_PANDAS and pd is not None:
                    df = pd.DataFrame(rows)
                    st.dataframe(df, use_container_width=True, height=400)
                    st.caption(f"{t['studio_rows_lbl']}: {len(df)} · {t['studio_cols_lbl']}: {len(df.columns)}")
                elif rows:
                    st.table(rows)
                else:
                    st.code(current_code, language="csv")
            with tab_chart:
                if headers and rows:
                    numeric_cols: List[str] = []
                    for h_col in headers:
                        valid_cnt = 0
                        for r_item in rows:
                            raw_v = str(r_item.get(h_col, "")).strip().replace(" ", "").replace(",", ".")
                            try:
                                float(raw_v)
                                valid_cnt += 1
                            except ValueError:
                                pass
                        if valid_cnt > 0:
                            numeric_cols.append(h_col)
                    if numeric_cols:
                        c_ct, c_cx, c_cy = st.columns(3)
                        with c_ct:
                            c_type = st.selectbox(
                                t["chart_type_lbl"],
                                options=["bar", "line", "pie"],
                                format_func=lambda v: {"bar": "Bar", "line": "Line", "pie": "Pie"}[v],
                                key=f"ch_type_{art_key}",
                            )
                        with c_cx:
                            x_cands = [h for h in headers if h not in numeric_cols] or headers
                            x_col = st.selectbox(t["chart_x_lbl"], options=x_cands, key=f"ch_x_{art_key}")
                        with c_cy:
                            y_col = st.selectbox(t["chart_y_lbl"], options=numeric_cols, key=f"ch_y_{art_key}")

                        ch_labels: List[str] = []
                        ch_vals: List[float] = []
                        for r_item in rows:
                            raw_num = str(r_item.get(y_col, "")).strip().replace(" ", "").replace(",", ".")
                            try:
                                num_val = float(raw_num)
                                ch_labels.append(str(r_item.get(x_col, "")) or "-")
                                ch_vals.append(num_val)
                            except ValueError:
                                continue
                        if ch_vals:
                            chart_html = build_csv_chart_html(ch_labels, ch_vals, c_type, y_col, theme)
                            components.html(chart_html, height=380, scrolling=False)
                        else:
                            st.info(t["chart_no_num"])
                    else:
                        st.info(t["chart_no_num"])
                else:
                    st.info(t["chart_no_num"])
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

        elif kind == "code" and art["language"] in ("python", "py"):
            tab_code, tab_run, tab_editor = st.tabs([art["language"].upper(), t["studio_run_tab"], t["studio_editor"]])
            with tab_code:
                st.code(current_code, language="python")
            with tab_run:
                run_res_key = f"py_res_{art_key}"
                if st.button(t["studio_run_btn"], type="primary", use_container_width=True, key=f"run_py_{art_key}"):
                    ok_run, run_out = execute_python_sandbox(current_code)
                    st.session_state[run_res_key] = (ok_run, run_out)
                if run_res_key in st.session_state:
                    ok_r, out_r = st.session_state[run_res_key]
                    if ok_r:
                        st.success(t["studio_run_ok"])
                        st.code(out_r or t["studio_run_empty"], language="text")
                    else:
                        st.error(out_r)
            with tab_editor:
                updated_code = st.text_area(
                    "Code Editor",
                    value=current_code,
                    height=440,
                    key=f"ta_code_{art_key}",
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

        # Akčná lišta pod štúdiom (Stiahnuť + ZIP + XLSX pre CSV + Obnoviť)
        if kind == "csv":
            col_dl, col_xlsx, col_zip, col_reset = st.columns([1.2, 1.15, 1.15, 0.9])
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
            col_dl, col_zip, col_reset = st.columns([1.45, 1.35, 0.9])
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
        with col_zip:
            st.download_button(
                label=t["studio_zip_dl"],
                data=_export_artifact_zip_bytes(st.session_state[editor_state_key], art["language"], art["title"]),
                file_name=f"vesper_web_{current_idx + 1}.zip",
                mime="application/zip",
                use_container_width=True,
                key=f"dl_zip_{art_key}",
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

        # Tlačidlo nového rozhovoru + dočasné inkognito vlákno
        if st.button(f"+ {t['new_chat']}", type="primary", use_container_width=True, key="btn_new_thread"):
            default_persona = current_thread.get("persona", "architect") if current_thread else "architect"
            create_new_thread(default_persona, locale=locale)
            st.rerun()

        if st.button(t["incognito_btn"], use_container_width=True, key="btn_new_incognito"):
            default_persona = current_thread.get("persona", "architect") if current_thread else "architect"
            create_new_thread(default_persona, locale=locale, incognito=True)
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

        # #12 Globálne vyhľadávanie naprieč vláknami, záložkami, pamäťou, úlohami a kartičkami
        with st.expander(t["gsearch_lbl"], expanded=False):
            g_query = st.text_input(
                t["gsearch_lbl"],
                placeholder=t["gsearch_ph"],
                label_visibility="collapsed",
                key="sidebar_global_search",
            )
            if g_query.strip():
                g_hits = _global_search_workspace(g_query)
                if not g_hits:
                    st.caption("0 results")
                for h_i, hit in enumerate(g_hits[:8]):
                    lbl = f"{hit['title'][:28]} — {hit['snippet'][:26]}"
                    if st.button(lbl, key=f"ghit_{h_i}_{hit['id']}", use_container_width=True):
                        if hit["kind"] == "chat" and hit["id"] in threads:
                            st.session_state.vesper_active_thread = hit["id"]
                            st.session_state.vesper_active_view = "chat"
                        elif hit["kind"] == "study":
                            st.session_state.vesper_active_view = "prompts"
                        else:
                            st.session_state.vesper_active_view = "memory"
                        st.rerun()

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
        default_titles = {"Nový rozhovor", "New thread", t["new_chat"], t["incognito_btn"]}
        for item in filtered_threads[:18]:
            tid = item["id"]
            is_active = tid == active_id
            is_incog = bool(item.get("incognito", False))
            pin_prefix = "🕵️ " if is_incog else ("★ " if item.get("pinned") else "")
            raw_title = item.get("title", t["new_chat"])
            if not item.get("messages") and raw_title in default_titles:
                raw_title = t["incognito_btn"] if is_incog else t["new_chat"]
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
                    if not is_incog:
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
                    if not is_incog:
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
                            non_inc = [k for k, v in threads.items() if not v.get("incognito")]
                            next_tid = non_inc[0] if non_inc else next(iter(threads.keys()))
                            st.session_state.vesper_active_thread = next_tid
                            if not threads[next_tid].get("incognito"):
                                _write_query_params(get_active_workspace_id(), next_tid)
                        if not is_incog:
                            save_workspace_to_db()
                        st.rerun()
                    else:
                        item["messages"] = []
                        item["title"] = t["incognito_btn"] if is_incog else t["new_chat"]
                        if not is_incog:
                            save_workspace_to_db()
                        st.rerun()

        st.markdown("---")

        # Nastavenia aktuálnej relácie (Persona, Model, Web Search, Prílohy)
        if current_thread:
            cur_is_incog = bool(current_thread.get("incognito", False))
            persona_keys = get_all_persona_keys()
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
                    current_thread["folder"] = get_persona_meta(new_persona)["folder"]
                if not cur_is_incog:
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

            if model_changed or fast_on != old_fast or auto_st != old_auto_st or (web_on != old_web and not cur_is_incog):
                save_workspace_to_db()

        # Nahrávanie príloh (viacero súborov naraz + .zip / .docx)
        uploaded_file = st.file_uploader(
            t["attach_label"],
            type=["png", "jpg", "jpeg", "webp", "pdf", "docx", "zip", "txt", "md", "py", "ts", "tsx", "js", "csv", "json", "sql", "html"],
            accept_multiple_files=True,
            key="vesper_file_uploader",
        )

        # Premenovanie aktívneho vlákna, Priečinok, Odkaz, Priestor a API kľúč
        if current_thread:
            cur_is_incog = bool(current_thread.get("incognito", False))
            with st.expander(t["expander_tools"]):
                new_t_title = st.text_input(
                    t["thread_title_label"],
                    value=current_thread.get("title", ""),
                    key=f"rename_inp_{active_id}",
                )
                if new_t_title.strip() and new_t_title.strip() != current_thread.get("title"):
                    current_thread["title"] = new_t_title.strip()
                    if not cur_is_incog:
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
                    if not cur_is_incog:
                        save_workspace_to_db()

                cur_ws = get_active_workspace_id()
                if not cur_is_incog:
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
                        for clear_k in ("vesper_threads", "vesper_knowledge", "vesper_custom_folders", "vesper_custom_workflows", "vesper_custom_personas", "vesper_bookmarks", "vesper_brand_kit", "vesper_web_watches", "vesper_flashcards", "vesper_pipelines", "vesper_slash_packs", "vesper_feedback_log", "vesper_briefing_items", "vesper_usage_log", "vesper_habits", "vesper_habit_logs", "vesper_prefs", "vesper_active_thread", "vesper_last_saved_at", "vesper_tutorial_open", "vesper_tutorial_step", "vesper_browser_pull_done", "vesper_browser_last_pushed_hash", "vesper_browser_bridge_armed", "vesper_browser_manual_pull", "vesper_browser_force_push"):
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
def _render_pl_tab_slides(t: Dict[str, str], locale: str) -> None:
    st.caption(t["slides_desc"])
    sl_topic = st.text_area(t["slides_topic_lbl"], height=120, key="slides_topic_ta")
    sl_cnt = st.slider(t["slides_count_lbl"], min_value=3, max_value=14, value=7, key="slides_count_sl")
    if st.button(t["slides_run_btn"], type="primary", key="btn_slides_run"):
        s_keys = get_all_gemini_api_keys()
        if not s_keys:
            render_missing_key_banner(locale, "")
        elif sl_topic.strip():
            bk = st.session_state.get("vesper_brand_kit", {})
            prim_hex = bk.get("primary", "#1E293B") if bk.get("enabled") else "#1E293B"
            acc_hex = bk.get("accent", "#F59E0B") if bk.get("enabled") else "#F59E0B"
            brand_line = build_brand_kit_context()
            sl_prompt = (
                f"Create a crisp {sl_cnt}-slide presentation in {get_language_name(locale)} (code: {locale}) about:\n"
                f"{sl_topic.strip()[:16000]}\n\n"
                f"Return ONLY valid JSON matching:\n"
                f'{{"deck_title":"...","slides":[{{"title":"...","subtitle":"...","bullets":["point 1","point 2","point 3"],"notes":"speaker talking points"}}]}}'
            )
            with st.spinner(t["slides_spinner"]):
                res = run_single_gemini_reply(
                    api_keys=s_keys,
                    model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                    api_contents=build_api_contents([{"role": "user", "content": sl_prompt}], fast_mode=False),
                    system_instruction=f"You are an executive presentation designer. Output valid JSON only. {brand_line}".strip(),
                    web_search=False,
                    temperature=0.35,
                    persona="writer",
                    fast_mode=False,
                    dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                )
            if res.get("ok"):
                parsed = _parse_json_from_llm(res.get("text", ""))
                if isinstance(parsed, dict) and isinstance(parsed.get("slides"), list) and parsed["slides"]:
                    st.session_state["vesper_slides_deck"] = {
                        "title": str(parsed.get("deck_title") or "Vesper Deck"),
                        "slides": parsed["slides"][:16],
                        "primary": prim_hex,
                        "accent": acc_hex,
                    }
                    record_model_usage(
                        res.get("model", st.session_state.vesper_prefs.get("model", DEFAULT_MODEL)),
                        res.get("latency_sec", 0.5),
                        mode="slides",
                    )
                    save_workspace_to_db()
                else:
                    st.error("Nepodarilo sa načítať štruktúru slidov. Skúste to znova.")
            else:
                st.error(res.get("error", "Slide generation error"))

    deck = st.session_state.get("vesper_slides_deck")
    if isinstance(deck, dict) and deck.get("slides"):
        components.html(
            _build_slides_preview_html(
                deck.get("title", "Vesper"),
                deck["slides"],
                primary_hex=deck.get("primary", "#1E293B"),
                accent_hex=deck.get("accent", "#F59E0B"),
                notes_lbl=t["slides_notes_lbl"],
            ),
            height=410,
        )
        pptx_data = _export_slides_pptx_bytes(
            deck.get("title", "Vesper"),
            deck["slides"],
            primary_hex=deck.get("primary", "#1E293B"),
            accent_hex=deck.get("accent", "#F59E0B"),
        )
        st.download_button(
            label=t["slides_dl_pptx"],
            data=pptx_data,
            file_name="vesper_presentation.pptx",
            mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            use_container_width=True,
            key="dl_slides_pptx",
        )


def _render_pl_tab_reply(t: Dict[str, str], locale: str) -> None:
    st.caption(t["rep_desc"])
    up_rep = st.file_uploader(t["rep_up_lbl"], type=["png", "jpg", "jpeg", "webp"], key="rep_img_up")
    rep_ta = st.text_area(t["rep_ta_lbl"], height=130, key="rep_msg_ta")
    rep_goal = st.text_input(t["rep_goal_lbl"], placeholder="...", key="rep_goal_inp")
    if st.button(t["rep_run_btn"], type="primary", key="btn_rep_run"):
        r_keys = get_all_gemini_api_keys()
        if not r_keys:
            render_missing_key_banner(locale, "")
        elif up_rep is not None or rep_ta.strip():
            goal_note = f"\nUser goal: {rep_goal.strip()}" if rep_goal.strip() else ""
            prompt = (
                f"Draft 3 distinct, ready-to-send replies to this incoming message in {get_language_name(locale)} "
                f"(or match the exact language of the incoming message if different).{goal_note}\n"
                f"Incoming message:\n{rep_ta.strip()[:12000]}\n\n"
                f"Return ONLY valid JSON array of 3 objects:\n"
                f'[{{"tone":"Brief & Direct","subject":"...","body":"..."}},{{"tone":"Diplomatic & Warm","subject":"...","body":"..."}},{{"tone":"Firm Business","subject":"...","body":"..."}}]'
            )
            u_msg: Dict[str, Any] = {"role": "user", "content": prompt}
            if up_rep is not None:
                u_msg["image_bytes"] = up_rep.getvalue()
                u_msg["image_mime"] = up_rep.type or "image/png"
            with st.spinner(t["rep_spinner"]):
                res = run_single_gemini_reply(
                    api_keys=r_keys,
                    model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                    api_contents=build_api_contents([u_msg], fast_mode=False),
                    system_instruction=f"You are an executive communication strategist. {build_brand_kit_context()} Output valid JSON array only.".strip(),
                    web_search=False,
                    temperature=0.45,
                    persona="writer",
                    fast_mode=False,
                    dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                )
            if res.get("ok"):
                parsed = _parse_json_from_llm(res.get("text", ""))
                if isinstance(parsed, list) and parsed:
                    st.session_state["vesper_smart_replies"] = parsed[:3]
                    record_model_usage(
                        res.get("model", st.session_state.vesper_prefs.get("model", DEFAULT_MODEL)),
                        res.get("latency_sec", 0.5),
                        mode="smart_reply",
                    )
                    save_workspace_to_db()
                else:
                    st.markdown(res.get("text", ""))
            else:
                st.error(res.get("error", "Reply error"))

    variants = st.session_state.get("vesper_smart_replies") or []
    if variants:
        v_cols = st.columns(len(variants))
        for vi, var in enumerate(variants):
            with v_cols[vi]:
                with st.container(border=True):
                    st.markdown(f"**{html_lib.escape(str(var.get('tone', f'Variant {vi+1}')))}**")
                    subj = str(var.get("subject") or "").strip()
                    if subj:
                        st.caption(f"Subject: {subj}")
                    st.code(str(var.get("body") or ""), language="text")


def _render_pl_tab_bi(t: Dict[str, str], locale: str) -> None:
    st.caption(t["bi_desc"])
    up_bi = st.file_uploader(t["bi_up_lbl"], type=["csv", "xlsx"], key="bi_file_up")
    if up_bi is not None:
        raw_bi = up_bi.getvalue()
        h_bi = hashlib.sha256(raw_bi).hexdigest()
        if h_bi != st.session_state.get("vesper_bi_hash"):
            st.session_state["vesper_bi_hash"] = h_bi
            df_obj, hdrs, r_dicts, meta_json = _load_tabular_file(up_bi)
            st.session_state["vesper_bi_cache"] = {
                "df": df_obj,
                "headers": hdrs,
                "rows": r_dicts,
                "meta": json.loads(meta_json) if meta_json else {},
            }

    bi_c = st.session_state.get("vesper_bi_cache")
    if isinstance(bi_c, dict) and bi_c.get("headers"):
        meta = bi_c.get("meta") or {}
        bk1, bk2, bk3 = st.columns(3)
        for col, v, lbl in (
            (bk1, meta.get("rows", 0), t["bi_rows_lbl"]),
            (bk2, meta.get("cols", 0), t["bi_cols_lbl"]),
            (bk3, meta.get("missing", 0), t["bi_miss_lbl"]),
        ):
            with col:
                st.markdown(
                    f"<div class='vesper-metric-box'><div class='vesper-metric-value'>{v}</div><div class='vesper-metric-label'>{html_lib.escape(lbl)}</div></div>",
                    unsafe_allow_html=True,
                )
        if bi_c.get("df") is not None and hasattr(st, "dataframe"):
            st.dataframe(bi_c["df"].head(40), use_container_width=True, hide_index=True)
        else:
            st.table(bi_c["rows"][:25])

        ch_l = meta.get("chart_labels") or []
        ch_v = meta.get("chart_vals") or []
        if ch_l and ch_v:
            components.html(build_csv_chart_html(ch_l, ch_v, "bar", bi_c["headers"][0], "dark"), height=330)

        bi_q = st.text_input(t["bi_q_lbl"], placeholder="...", key="bi_question_inp")
        if st.button(t["bi_run_btn"], type="primary", key="btn_bi_run"):
            b_keys = get_all_gemini_api_keys()
            if not b_keys:
                render_missing_key_banner(locale, "")
            else:
                q_part = bi_q.strip() or "Identify the top KPIs, trends, anomalies, and actionable insights."
                prompt = (
                    f"Analyze the following tabular dataset profile in {get_language_name(locale)} (code: {locale}) "
                    f"and answer the user's question with exact numbers, anomalies, and a concise Markdown summary table:\n\n"
                    f"Question: {q_part}\n\n{meta.get('profile_text', '')[:24000]}"
                )
                with st.spinner(t["bi_spinner"]):
                    res = run_single_gemini_reply(
                        api_keys=b_keys,
                        model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                        api_contents=build_api_contents([{"role": "user", "content": prompt}], fast_mode=False),
                        system_instruction=f"You are a senior BI data analyst. Reply in {get_language_name(locale)} (code: {locale}).",
                        web_search=False,
                        temperature=0.2,
                        persona="analyst",
                        fast_mode=False,
                        dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                    )
                if res.get("ok"):
                    st.session_state["vesper_bi_answer"] = res.get("text", "")
                    record_model_usage(
                        res.get("model", st.session_state.vesper_prefs.get("model", DEFAULT_MODEL)),
                        res.get("latency_sec", 0.5),
                        mode="bi_data",
                    )
                    save_workspace_to_db()
                else:
                    st.error(res.get("error", "BI analysis error"))
        if st.session_state.get("vesper_bi_answer"):
            st.markdown(st.session_state["vesper_bi_answer"])


def _render_pl_tab_meeting(t: Dict[str, str], locale: str) -> None:
    st.caption(t["meet_desc"])
    up_meet = st.file_uploader(
        t["meet_up_lbl"],
        type=["mp3", "wav", "m4a", "ogg", "webm", "flac"],
        key="meet_audio_up",
    )
    mic_meet = st.audio_input(t["meet_mic_lbl"], key="meet_mic_rec") if hasattr(st, "audio_input") else None
    audio_src = up_meet or mic_meet
    if st.button(t["meet_run_btn"], type="primary", key="btn_meet_run"):
        m_keys = get_all_gemini_api_keys()
        if not m_keys:
            render_missing_key_banner(locale, "")
        elif audio_src is not None:
            raw_a = audio_src.getvalue()
            a_mime = _guess_audio_mime(getattr(audio_src, "name", "rec.wav"), getattr(audio_src, "type", ""))
            with st.spinner(t["meet_spinner"]):
                res = analyze_meeting_audio(m_keys, raw_a, a_mime, locale=locale)
            if res.get("ok"):
                st.session_state["vesper_meeting_result"] = res.get("text", "")
                record_model_usage(res.get("model", "gemini-2.5-flash"), res.get("latency_sec", 0.5), mode="meeting")
                save_workspace_to_db()
            else:
                st.error(res.get("error", "Meeting analysis error"))

    m_res = st.session_state.get("vesper_meeting_result")
    if m_res:
        st.markdown(m_res)
        if st.button(t["meet_push_todo_btn"], key="btn_meet_push_todos"):
            active_id = st.session_state.get("vesper_active_thread")
            th = st.session_state.vesper_threads.get(active_id)
            if isinstance(th, dict):
                tasks = _extract_action_items(m_res)
                td_list = th.setdefault("todos", [])
                seen_l = {str(x.get("text", "")).strip().lower() for x in td_list}
                base_t = int(time.time() * 1000)
                for idx_t, task_s in enumerate(tasks):
                    if task_s.strip() and task_s.strip().lower() not in seen_l:
                        seen_l.add(task_s.strip().lower())
                        td_list.append({"id": f"td_{base_t}_{idx_t}", "text": task_s.strip(), "done": False})
                if not th.get("incognito"):
                    save_workspace_to_db()
                st.success(t["meet_pushed_ok"])


def _render_pl_tab_watch(t: Dict[str, str], locale: str) -> None:
    st.caption(t["watch_desc"])
    watches = st.session_state.setdefault("vesper_web_watches", [])
    with st.form("form_add_web_watch", clear_on_submit=True):
        w_c1, w_c2 = st.columns([1.2, 2.0])
        with w_c1:
            w_name = st.text_input(t["watch_name_lbl"], placeholder="Competitor Pricing...")
        with w_c2:
            w_url = st.text_input(t["watch_url_lbl"], placeholder="https://...")
        if st.form_submit_button(t["watch_add_btn"], use_container_width=True):
            clean_u = w_url.strip()
            if clean_u and _is_safe_public_url(clean_u):
                watches.insert(
                    0,
                    {
                        "id": f"ww_{int(time.time() * 1000)}",
                        "name": w_name.strip() or clean_u,
                        "url": clean_u,
                        "last_snapshot": "",
                        "last_checked": 0.0,
                        "last_diff_summary": "",
                    },
                )
                save_workspace_to_db()
                st.rerun()

    if not watches:
        st.info(t["watch_empty"])
    else:
        for wi, w_item in enumerate(watches):
            wid = str(w_item.get("id") or f"w_{wi}")
            with st.container(border=True):
                wc1, wc2, wc3 = st.columns([3.0, 1.3, 0.7])
                with wc1:
                    chk_ts = w_item.get("last_checked") or 0.0
                    chk_lbl = format_relative_time(float(chk_ts), locale) if chk_ts else "-"
                    st.markdown(f"**🌐 {html_lib.escape(str(w_item.get('name', '')))}**")
                    st.caption(f"{w_item.get('url', '')} · {chk_lbl}")
                with wc2:
                    if st.button(t["watch_check_btn"], key=f"watch_chk_{wid}_{wi}", use_container_width=True):
                        with st.spinner(t["watch_spinner"]):
                            _, fresh_txt = fetch_url_text(w_item.get("url", ""), max_chars=16000)
                        if fresh_txt:
                            old_snap = w_item.get("last_snapshot", "")
                            w_item["last_checked"] = time.time()
                            if not old_snap:
                                w_item["last_snapshot"] = fresh_txt
                                w_item["last_diff_summary"] = t["watch_init_snap"]
                            elif old_snap.strip() == fresh_txt.strip():
                                w_item["last_diff_summary"] = t["watch_no_diff"]
                            else:
                                add_n, rem_n, _, _ = compute_diff_stats_and_html(old_snap, fresh_txt, theme="dark")
                                unified = "\n".join(difflib.unified_diff(old_snap.splitlines(), fresh_txt.splitlines(), lineterm=""))[:9000]
                                w_item["last_snapshot"] = fresh_txt
                                w_keys = get_all_gemini_api_keys()
                                if w_keys and unified.strip():
                                    s_res = run_single_gemini_reply(
                                        api_keys=w_keys,
                                        model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                                        api_contents=build_api_contents([{"role": "user", "content": f"Summarize key material changes (+{add_n}/-{rem_n}) on this monitored webpage:\n```diff\n{unified}\n```"}], fast_mode=True),
                                        system_instruction=f"Reply concisely in {get_language_name(locale)} (code: {locale}).",
                                        web_search=False,
                                        temperature=0.2,
                                        persona="analyst",
                                        fast_mode=True,
                                        dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                                    )
                                    w_item["last_diff_summary"] = s_res.get("text") or f"+{add_n} / -{rem_n}"
                                    if s_res.get("ok"):
                                        record_model_usage(s_res.get("model", DEFAULT_MODEL), s_res.get("latency_sec", 0.5), mode="web_watch")
                                else:
                                    w_item["last_diff_summary"] = f"+{add_n} / -{rem_n}"
                            save_workspace_to_db()
                            st.rerun()
                with wc3:
                    if st.button("✕", key=f"watch_del_{wid}_{wi}", use_container_width=True):
                        watches.pop(wi)
                        save_workspace_to_db()
                        st.rerun()
                if w_item.get("last_diff_summary"):
                    st.markdown(w_item["last_diff_summary"])


def _render_pl_tab_roundtable(t: Dict[str, str], locale: str) -> None:
    st.caption(t["rt_desc"])
    all_pk = get_all_persona_keys()
    def_roles = [k for k in ("architect", "analyst", "critic") if k in all_pk][:3]
    picked_roles = st.multiselect(
        t["rt_personas_lbl"],
        options=all_pk,
        default=def_roles,
        format_func=lambda k: get_persona_label(k, locale),
        max_selections=4,
        key="rt_roles_ms",
    )
    rt_topic = st.text_area(t["rt_topic_lbl"], height=100, key="rt_topic_ta")
    if st.button(t["rt_run_btn"], type="primary", key="btn_rt_run"):
        rt_keys = get_all_gemini_api_keys()
        if not rt_keys:
            render_missing_key_banner(locale, "")
        elif len(picked_roles) >= 2 and rt_topic.strip():
            turns: List[Dict[str, str]] = []
            prior_transcript = ""
            ok_rt = True
            with st.spinner(t["rt_spinner"]):
                for r_key in picked_roles:
                    r_meta = get_persona_meta(r_key)
                    r_lbl = get_persona_label(r_key, locale)
                    r_prompt = (
                        f"You are joining an executive roundtable as: {r_lbl}.\n"
                        f"Topic: {rt_topic.strip()}\n"
                        + (f"\nPrevious panelists said:\n{prior_transcript}\n\n" if prior_transcript else "")
                        + "Give your sharp, distinct 120-180 word perspective, critique blind spots, and propose concrete actions."
                    )
                    res = run_single_gemini_reply(
                        api_keys=rt_keys,
                        model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                        api_contents=build_api_contents([{"role": "user", "content": r_prompt}], fast_mode=True),
                        system_instruction=f"{r_meta['prompt']}\nReply exclusively in {get_language_name(locale)} (code: {locale}).",
                        web_search=False,
                        temperature=float(r_meta.get("temperature", 0.55)),
                        persona=r_key,
                        fast_mode=True,
                        dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                    )
                    if res.get("ok"):
                        txt = (res.get("text") or "").strip()
                        turns.append({"role": r_lbl, "text": txt})
                        prior_transcript += f"\n[{r_lbl}]:\n{txt}\n"
                        record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="roundtable")
                    else:
                        ok_rt = False
                        st.error(res.get("error", "Roundtable error"))
                        break

                verdict = ""
                if ok_rt and turns:
                    v_res = run_single_gemini_reply(
                        api_keys=rt_keys,
                        model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                        api_contents=build_api_contents([{"role": "user", "content": f"Topic: {rt_topic.strip()}\n\nPanel discussion:\n{prior_transcript}\n\nSynthesize consensus, unresolved trade-offs, and a numbered winning Action Plan."}], fast_mode=False),
                        system_instruction=f"You are the roundtable moderator. Reply exclusively in {get_language_name(locale)} (code: {locale}).",
                        web_search=False,
                        temperature=0.35,
                        persona="analyst",
                        fast_mode=False,
                        dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                    )
                    verdict = (v_res.get("text") or "").strip() if v_res.get("ok") else ""
                    if verdict:
                        record_model_usage(v_res.get("model", DEFAULT_MODEL), v_res.get("latency_sec", 0.5), mode="roundtable")

            if turns:
                st.session_state["vesper_roundtable_res"] = {"topic": rt_topic.strip(), "turns": turns, "verdict": verdict}
                save_workspace_to_db()

    rt_out = st.session_state.get("vesper_roundtable_res")
    if isinstance(rt_out, dict) and rt_out.get("turns"):
        for item in rt_out["turns"]:
            with st.container(border=True):
                st.markdown(f"**{html_lib.escape(item['role'])}**")
                st.markdown(item["text"])
        if rt_out.get("verdict"):
            st.markdown("---")
            st.markdown(rt_out["verdict"])
        if st.button(t["rt_send_chat_btn"], key="btn_rt_to_chat"):
            nid = create_new_thread("analyst", locale=locale, incognito=False)
            combined_md = "\n\n".join(f"### {x['role']}\n{x['text']}" for x in rt_out["turns"])
            if rt_out.get("verdict"):
                combined_md += f"\n\n---\n{rt_out['verdict']}"
            st.session_state.vesper_threads[nid]["title"] = rt_out.get("topic", "Roundtable")[:48]
            st.session_state.vesper_threads[nid]["messages"] = [
                {"id": f"u_rt_{int(time.time()*1000)}", "role": "user", "content": rt_out.get("topic", ""), "timestamp": time.time(), "persona": "analyst"},
                {"id": f"a_rt_{int(time.time()*1000)}", "role": "assistant", "content": combined_md, "timestamp": time.time(), "persona": "analyst"},
            ]
            save_workspace_to_db()
            st.rerun()


def _render_pl_tab_planner(t: Dict[str, str], locale: str) -> None:
    st.caption(t["plan_desc"])
    pl_goal = st.text_area(t["plan_goal_lbl"], height=100, key="plan_goal_ta")
    pl_c1, pl_c2 = st.columns(2)
    with pl_c1:
        pl_start = st.date_input(t["plan_start_lbl"], key="plan_start_dt")
    with pl_c2:
        pl_weeks = st.slider(t["plan_weeks_lbl"], min_value=1, max_value=24, value=6, key="plan_weeks_sl")
    if st.button(t["plan_run_btn"], type="primary", key="btn_plan_run"):
        p_keys = get_all_gemini_api_keys()
        if not p_keys:
            render_missing_key_banner(locale, "")
        elif pl_goal.strip():
            total_days = pl_weeks * 7
            prompt = (
                f"Create a realistic project roadmap in {get_language_name(locale)} (code: {locale}) starting {pl_start} "
                f"spanning {pl_weeks} weeks ({total_days} days) for:\n{pl_goal.strip()[:12000]}\n\n"
                f"Return ONLY valid JSON:\n"
                f'{{"project_title":"...","summary_md":"Markdown roadmap & risks","mermaid_gantt":"gantt\\n    title ...\\n    dateFormat  YYYY-MM-DD\\n    section Phase 1\\n    Task :2026-01-01, 5d","milestones":[{{"title":"...","offset_days":0,"duration_days":5,"description":"..."}}]}}'
            )
            with st.spinner(t["plan_spinner"]):
                res = run_single_gemini_reply(
                    api_keys=p_keys,
                    model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                    api_contents=build_api_contents([{"role": "user", "content": prompt}], fast_mode=False),
                    system_instruction=f"You are an expert project manager. Reply in {get_language_name(locale)}. Output valid JSON only.",
                    web_search=False,
                    temperature=0.3,
                    persona="architect",
                    fast_mode=False,
                    dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                )
            if res.get("ok"):
                parsed = _parse_json_from_llm(res.get("text", ""))
                if isinstance(parsed, dict) and parsed.get("milestones"):
                    st.session_state["vesper_planner_res"] = {
                        **parsed,
                        "start_date": pl_start.isoformat() if hasattr(pl_start, "isoformat") else str(pl_start),
                    }
                    record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="planner")
                    save_workspace_to_db()
                else:
                    st.markdown(res.get("text", ""))
            else:
                st.error(res.get("error", "Planner error"))

    plan_res = st.session_state.get("vesper_planner_res")
    if isinstance(plan_res, dict) and plan_res.get("milestones"):
        if plan_res.get("summary_md"):
            st.markdown(plan_res["summary_md"])
        gantt = str(plan_res.get("mermaid_gantt") or "").strip()
        if gantt:
            components.html(render_mermaid_html(gantt, "dark"), height=360, scrolling=True)
        try:
            s_date_obj = datetime.strptime(str(plan_res.get("start_date", "")), "%Y-%m-%d").date()
        except Exception:
            s_date_obj = datetime.now().date()
        ics_bytes = _build_ics_calendar_bytes(
            str(plan_res.get("project_title") or "Vesper Project"),
            s_date_obj,
            plan_res["milestones"],
        )
        st.download_button(
            label=t["plan_dl_ics"],
            data=ics_bytes,
            file_name="vesper_roadmap.ics",
            mime="text/calendar",
            use_container_width=True,
            key="dl_planner_ics",
        )


def _render_pl_tab_decision(t: Dict[str, str], locale: str) -> None:
    st.caption(t["dec_desc"])
    dec_prob = st.text_input(t["dec_problem_lbl"], placeholder="...", key="dec_prob_inp")
    dc1, dc2 = st.columns(2)
    with dc1:
        dec_opts = st.text_area(t["dec_options_lbl"], height=100, key="dec_opts_ta")
    with dc2:
        dec_crit = st.text_area(t["dec_criteria_lbl"], height=100, key="dec_crit_ta")
    if st.button(t["dec_run_btn"], type="primary", key="btn_dec_run"):
        d_keys = get_all_gemini_api_keys()
        if not d_keys:
            render_missing_key_banner(locale, "")
        elif dec_prob.strip() and dec_opts.strip():
            prompt = (
                f"Evaluate this decision in {get_language_name(locale)} (code: {locale}):\n"
                f"Decision: {dec_prob.strip()}\nOptions: {dec_opts.strip()}\nCriteria: {dec_crit.strip() or 'Impact, Cost, Risk, Speed'}\n\n"
                f"Return ONLY valid JSON:\n"
                f'{{"matrix":[{{"option":"...","score":8.5,"pros":"...","risks":"..."}}],"scenarios":{{"best":"...","base":"...","worst":"..."}},"winner":"...","recommendation":"..."}}'
            )
            with st.spinner(t["dec_spinner"]):
                res = run_single_gemini_reply(
                    api_keys=d_keys,
                    model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                    api_contents=build_api_contents([{"role": "user", "content": prompt}], fast_mode=False),
                    system_instruction=f"You are a quantitative decision analyst. Reply in {get_language_name(locale)}. Output valid JSON only.",
                    web_search=False,
                    temperature=0.25,
                    persona="analyst",
                    fast_mode=False,
                    dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                )
            if res.get("ok"):
                parsed = _parse_json_from_llm(res.get("text", ""))
                if isinstance(parsed, dict) and parsed.get("matrix"):
                    st.session_state["vesper_decision_res"] = parsed
                    record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="decision")
                    save_workspace_to_db()
                else:
                    st.markdown(res.get("text", ""))
            else:
                st.error(res.get("error", "Decision error"))

    dec_res = st.session_state.get("vesper_decision_res")
    if isinstance(dec_res, dict) and dec_res.get("matrix"):
        m_rows = dec_res["matrix"]
        labels = [str(r.get("option", ""))[:24] for r in m_rows]
        vals = [float(r.get("score", 0) or 0) for r in m_rows]
        components.html(build_csv_chart_html(labels, vals, "bar", "Score / 10", "dark"), height=300)
        if HAS_PANDAS and pd is not None and hasattr(st, "dataframe"):
            st.dataframe(pd.DataFrame(m_rows), use_container_width=True, hide_index=True)
        else:
            st.table(m_rows)
        scen = dec_res.get("scenarios") or {}
        if scen:
            sc1, sc2, sc3 = st.columns(3)
            for col, title_s, key_s in ((sc1, "Best Case", "best"), (sc2, "Base Case", "base"), (sc3, "Worst Case", "worst")):
                with col:
                    with st.container(border=True):
                        st.markdown(f"**{title_s}**")
                        st.caption(str(scen.get(key_s, "-")))
        if dec_res.get("recommendation"):
            st.success(f"**{dec_res.get('winner', '')}** — {dec_res['recommendation']}")


def _render_pl_tab_study(t: Dict[str, str], locale: str) -> None:
    st.caption(t["study_desc"])
    up_st = st.file_uploader(t["study_up_lbl"], type=["pdf", "docx", "md", "txt"], key="study_up_file")
    if up_st is not None:
        raw_s = up_st.getvalue()
        h_s = hashlib.sha256(raw_s).hexdigest()
        if h_s != st.session_state.get("vesper_study_last_hash"):
            st.session_state["vesper_study_last_hash"] = h_s
            if up_st.name.lower().endswith(".pdf") or up_st.type == "application/pdf":
                st.session_state["vesper_study_pdf"] = raw_s
                st.session_state["vesper_study_pdf_name"] = up_st.name
                st.session_state["study_notes_ta"] = f"[PDF: {up_st.name}]"
            else:
                st.session_state.pop("vesper_study_pdf", None)
                st.session_state["study_notes_ta"] = _extract_document_text_for_tool(up_st)

    st_notes = st.text_area(t["study_ta_lbl"], height=120, key="study_notes_ta")
    if st.button(t["study_run_btn"], type="primary", key="btn_study_run"):
        st_keys = get_all_gemini_api_keys()
        if not st_keys:
            render_missing_key_banner(locale, "")
        else:
            pdf_s = st.session_state.get("vesper_study_pdf")
            prompt = (
                f"Create 8 high-yield active-recall study flashcards in {get_language_name(locale)} (code: {locale}). "
                f'Return ONLY valid JSON array: [{{"q":"...","a":"...","hint":"..."}}]'
            )
            if pdf_s and st_notes.strip() == f"[PDF: {st.session_state.get('vesper_study_pdf_name', '')}]":
                msg_s = {"role": "user", "content": prompt, "pdf_bytes": pdf_s}
            elif st_notes.strip():
                msg_s = {"role": "user", "content": f"{prompt}\n\nMaterial:\n{st_notes[:24000]}"}
            else:
                msg_s = None
            if msg_s:
                with st.spinner(t["study_spinner"]):
                    res = run_single_gemini_reply(
                        api_keys=st_keys,
                        model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                        api_contents=build_api_contents([msg_s], fast_mode=False),
                        system_instruction=f"You are an expert tutor. Output valid JSON array only.",
                        web_search=False,
                        temperature=0.3,
                        persona="teacher",
                        fast_mode=False,
                        dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                    )
                if res.get("ok"):
                    parsed = _parse_json_from_llm(res.get("text", ""))
                    if isinstance(parsed, list) and parsed:
                        base_ts = int(time.time() * 1000)
                        st.session_state["vesper_flashcards"] = [
                            {
                                "id": f"fc_{base_ts}_{i}",
                                "q": str(item.get("q") or ""),
                                "a": str(item.get("a") or ""),
                                "hint": str(item.get("hint") or ""),
                                "mastered": False,
                            }
                            for i, item in enumerate(parsed[:20])
                            if isinstance(item, dict) and item.get("q")
                        ]
                        st.session_state["vesper_study_idx"] = 0
                        st.session_state["vesper_study_flipped"] = False
                        record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="study")
                        save_workspace_to_db()
                    else:
                        st.error("Nepodarilo sa vytvoriť kartičky.")
                else:
                    st.error(res.get("error", "Study error"))

    cards = st.session_state.setdefault("vesper_flashcards", [])
    if cards:
        mastered_n = sum(1 for c in cards if c.get("mastered"))
        sc_top1, sc_top2, sc_top3 = st.columns([2.0, 1.5, 1.2])
        with sc_top1:
            st.caption(f"Progress: **{mastered_n} / {len(cards)}**")
        with sc_top2:
            only_todo = st.checkbox(t["study_only_todo"], value=True, key="study_only_todo_chk")
        with sc_top3:
            if st.button(t["study_reset_btn"], key="btn_study_reset", use_container_width=True):
                for c in cards:
                    c["mastered"] = False
                st.session_state["vesper_study_idx"] = 0
                st.session_state["vesper_study_flipped"] = False
                save_workspace_to_db()
                st.rerun()

        pool = [c for c in cards if (not only_todo or not c.get("mastered"))]
        if not pool:
            st.success(t["study_all_done"])
        else:
            cur_i = int(st.session_state.get("vesper_study_idx", 0)) % len(pool)
            card = pool[cur_i]
            with st.container(border=True):
                st.markdown(f"#### {html_lib.escape(card.get('q', ''))}")
                if card.get("hint"):
                    st.caption(f"💡 {card['hint']}")
                if st.session_state.get("vesper_study_flipped", False):
                    st.info(card.get("a", ""))
                fb1, fb2, fb3 = st.columns(3)
                with fb1:
                    if st.button(t["study_flip_btn"], key="btn_study_flip", use_container_width=True):
                        st.session_state["vesper_study_flipped"] = not st.session_state.get("vesper_study_flipped", False)
                        st.rerun()
                with fb2:
                    if st.button(t["study_know_btn"], type="primary", key="btn_study_know", use_container_width=True):
                        card["mastered"] = True
                        st.session_state["vesper_study_idx"] = cur_i + 1
                        st.session_state["vesper_study_flipped"] = False
                        save_workspace_to_db()
                        st.rerun()
                with fb3:
                    if st.button(t["study_again_btn"], key="btn_study_again", use_container_width=True):
                        card["mastered"] = False
                        st.session_state["vesper_study_idx"] = cur_i + 1
                        st.session_state["vesper_study_flipped"] = False
                        save_workspace_to_db()
                        st.rerun()


# ------------------------------------------------------------------------------
# Čisté pomocné enginy pre nové nástroje (QR SVG, Focus Synth WAV, Clipboard, WinFS)
# ------------------------------------------------------------------------------
_QR_VER_INFO: Dict[int, Tuple[int, int, int, int, int]] = {
    # version: (total_codewords_M, ec_per_blk_M, g1_M, d1_M, align_coords) -> separátne L/M tabuľky nižšie
}

_QR_RS_L: Dict[int, Tuple[int, int, int, int, int]] = {
    # version: (ec_per_blk, g1_blocks, d1_cw, g2_blocks, d2_cw)
    1: (7, 1, 19, 0, 0),
    2: (10, 1, 34, 0, 0),
    3: (15, 1, 55, 0, 0),
    4: (20, 1, 80, 0, 0),
    5: (26, 1, 108, 0, 0),
    6: (18, 2, 68, 0, 0),
    7: (20, 2, 78, 0, 0),
    8: (24, 2, 97, 0, 0),
    9: (30, 2, 116, 0, 0),
    10: (18, 2, 68, 2, 69),
    11: (20, 4, 81, 0, 0),
    12: (24, 2, 92, 2, 93),
    13: (26, 4, 107, 0, 0),
    14: (30, 3, 115, 1, 116),
    15: (22, 5, 87, 1, 88),
}

_QR_RS_M: Dict[int, Tuple[int, int, int, int, int]] = {
    1: (10, 1, 16, 0, 0),
    2: (16, 1, 28, 0, 0),
    3: (26, 1, 44, 0, 0),
    4: (18, 2, 32, 0, 0),
    5: (24, 2, 43, 0, 0),
    6: (16, 4, 27, 0, 0),
    7: (18, 4, 31, 0, 0),
    8: (22, 2, 38, 2, 39),
    9: (22, 3, 36, 2, 37),
    10: (26, 4, 43, 1, 44),
    11: (30, 1, 50, 4, 51),
    12: (22, 6, 36, 2, 37),
    13: (22, 8, 37, 1, 38),
    14: (24, 4, 40, 5, 41),
    15: (24, 5, 41, 5, 42),
}

_QR_ALIGN: Dict[int, List[int]] = {
    1: [],
    2: [6, 18],
    3: [6, 22],
    4: [6, 26],
    5: [6, 30],
    6: [6, 34],
    7: [6, 22, 38],
    8: [6, 24, 42],
    9: [6, 26, 46],
    10: [6, 28, 50],
    11: [6, 30, 54],
    12: [6, 32, 58],
    13: [6, 34, 62],
    14: [6, 26, 46, 66],
    15: [6, 26, 48, 70],
}


def _qr_gf_tables() -> Tuple[List[int], List[int]]:
    exp_t = [0] * 512
    log_t = [0] * 256
    x = 1
    for i in range(255):
        exp_t[i] = x
        log_t[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        exp_t[i] = exp_t[i - 255]
    return exp_t, log_t


def _qr_rs_encode(data_cw: List[int], ec_count: int, exp_t: List[int], log_t: List[int]) -> List[int]:
    def _poly_mul(p: List[int], q: List[int]) -> List[int]:
        res = [0] * (len(p) + len(q) - 1)
        for i, a in enumerate(p):
            if a == 0:
                continue
            la = log_t[a]
            for j, b in enumerate(q):
                if b == 0:
                    continue
                res[i + j] ^= exp_t[la + log_t[b]]
        return res

    gen = [1]
    for i in range(ec_count):
        gen = _poly_mul(gen, [1, exp_t[i]])
    buf = list(data_cw) + [0] * ec_count
    for i in range(len(data_cw)):
        coef = buf[i]
        if coef != 0:
            lc = log_t[coef]
            for j in range(len(gen)):
                if gen[j] != 0:
                    buf[i + j] ^= exp_t[lc + log_t[gen[j]]]
    return buf[len(data_cw):]


def _qr_bch_format(data_5bit: int) -> int:
    d = data_5bit << 10
    poly = 0x537
    for i in range(14, 9, -1):
        if d & (1 << i):
            d ^= poly << (i - 10)
    return ((data_5bit << 10) | d) ^ 0x5412


def _qr_bch_version(ver: int) -> int:
    d = ver << 12
    poly = 0x1F25
    for i in range(17, 11, -1):
        if d & (1 << i):
            d ^= poly << (i - 12)
    return (ver << 12) | d


def generate_qr_matrix(data: str) -> List[List[bool]]:
    """Čistý Python generátor ISO 18004 QR matice (Byte mode, ECC M/L, verzia 1–15)."""
    raw_bytes = (data or "https://vesper.app").encode("utf-8")
    if len(raw_bytes) > 515:
        raw_bytes = raw_bytes[:515]

    chosen_ver = 15
    chosen_ec_char = "L"
    chosen_spec = _QR_RS_L[15]

    for ec_char, table in (("M", _QR_RS_M), ("L", _QR_RS_L)):
        found = False
        for ver in range(1, 16):
            ec_cw, g1, d1, g2, d2 = table[ver]
            cap_cw = g1 * d1 + g2 * d2
            cc_bits = 8 if ver < 10 else 16
            need_bits = 4 + cc_bits + len(raw_bytes) * 8
            if need_bits <= cap_cw * 8:
                chosen_ver = ver
                chosen_ec_char = ec_char
                chosen_spec = (ec_cw, g1, d1, g2, d2)
                found = True
                break
        if found:
            break

    ec_cw, g1, d1, g2, d2 = chosen_spec
    cap_cw = g1 * d1 + g2 * d2
    cc_bits = 8 if chosen_ver < 10 else 16

    bits: List[int] = [0, 1, 0, 0]  # Byte mode 0100
    for sh in range(cc_bits - 1, -1, -1):
        bits.append((len(raw_bytes) >> sh) & 1)
    for b in raw_bytes:
        for sh in range(7, -1, -1):
            bits.append((b >> sh) & 1)
    term_len = min(4, cap_cw * 8 - len(bits))
    bits.extend([0] * term_len)
    while len(bits) % 8 != 0:
        bits.append(0)
    data_cw: List[int] = []
    for i in range(0, len(bits), 8):
        val = 0
        for j in range(8):
            val = (val << 1) | bits[i + j]
        data_cw.append(val)
    pad_toggle = 0
    while len(data_cw) < cap_cw:
        data_cw.append(0xEC if pad_toggle % 2 == 0 else 0x11)
        pad_toggle += 1

    exp_t, log_t = _qr_gf_tables()
    data_blocks: List[List[int]] = []
    ec_blocks: List[List[int]] = []
    pos = 0
    for _ in range(g1):
        blk = data_cw[pos : pos + d1]
        pos += d1
        data_blocks.append(blk)
        ec_blocks.append(_qr_rs_encode(blk, ec_cw, exp_t, log_t))
    for _ in range(g2):
        blk = data_cw[pos : pos + d2]
        pos += d2
        data_blocks.append(blk)
        ec_blocks.append(_qr_rs_encode(blk, ec_cw, exp_t, log_t))

    final_cw: List[int] = []
    max_d = max(d1, d2)
    for i in range(max_d):
        for blk in data_blocks:
            if i < len(blk):
                final_cw.append(blk[i])
    for i in range(ec_cw):
        for eblk in ec_blocks:
            final_cw.append(eblk[i])

    final_bits: List[int] = []
    for cw in final_cw:
        for sh in range(7, -1, -1):
            final_bits.append((cw >> sh) & 1)
    # Remainder bits pre verzie 2-6: 7, 7-13: 0, 14-15: 3
    rem_bits = 7 if 2 <= chosen_ver <= 6 else (3 if chosen_ver >= 14 else 0)
    final_bits.extend([0] * rem_bits)

    size = 17 + 4 * chosen_ver
    grid: List[List[Optional[bool]]] = [[None] * size for _ in range(size)]
    func: List[List[bool]] = [[False] * size for _ in range(size)]

    def _set_func(r: int, c: int, val: bool) -> None:
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = val
            func[r][c] = True

    def _place_finder(r0: int, c0: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                rr, cc = r0 + dr, c0 + dc
                if not (0 <= rr < size and 0 <= cc < size):
                    continue
                if dr in (-1, 7) or dc in (-1, 7):
                    _set_func(rr, cc, False)
                elif dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                    _set_func(rr, cc, True)
                else:
                    _set_func(rr, cc, False)

    _place_finder(0, 0)
    _place_finder(0, size - 7)
    _place_finder(size - 7, 0)

    # Timing patterns
    for i in range(8, size - 8):
        bit_v = (i % 2) == 0
        if not func[6][i]:
            _set_func(6, i, bit_v)
        if not func[i][6]:
            _set_func(i, 6, bit_v)

    # Alignment patterns
    coords = _QR_ALIGN.get(chosen_ver, [])
    for ar in coords:
        for ac in coords:
            if (ar < 9 and ac < 9) or (ar < 9 and ac > size - 10) or (ar > size - 10 and ac < 9):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    _set_func(ar + dr, ac + dc, abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0))

    # Dark module + Format reserve
    _set_func(4 * chosen_ver + 9, 8, True)
    for i in range(9):
        if not func[8][i]:
            func[8][i] = True
            grid[8][i] = False
        if not func[i][8]:
            func[i][8] = True
            grid[i][8] = False
    for i in range(8):
        if not func[8][size - 1 - i]:
            func[8][size - 1 - i] = True
            grid[8][size - 1 - i] = False
        if not func[size - 1 - i][8]:
            func[size - 1 - i][8] = True
            grid[size - 1 - i][8] = False

    # Version info for V >= 7
    if chosen_ver >= 7:
        vbits = _qr_bch_version(chosen_ver)
        for i in range(18):
            bv = bool((vbits >> i) & 1)
            r = i // 3
            c = size - 11 + (i % 3)
            _set_func(r, c, bv)
            _set_func(c, r, bv)

    # Data bit zig-zag placement
    b_idx = 0
    col = size - 1
    up = True
    while col > 0:
        if col == 6:
            col -= 1
        rows_iter = range(size - 1, -1, -1) if up else range(size)
        for r in rows_iter:
            for dc in (0, -1):
                cc = col + dc
                if not func[r][cc]:
                    bit_on = bool(final_bits[b_idx]) if b_idx < len(final_bits) else False
                    grid[r][cc] = bit_on
                    b_idx += 1
        up = not up
        col -= 2

    def _mask_cond(m_id: int, r: int, c: int) -> bool:
        if m_id == 0:
            return (r + c) % 2 == 0
        if m_id == 1:
            return r % 2 == 0
        if m_id == 2:
            return c % 3 == 0
        if m_id == 3:
            return (r + c) % 3 == 0
        if m_id == 4:
            return ((r // 2) + (c // 3)) % 2 == 0
        if m_id == 5:
            return ((r * c) % 2 + (r * c) % 3) == 0
        if m_id == 6:
            return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
        return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0

    def _apply_format(mat: List[List[bool]], m_id: int) -> None:
        ec_bits = 1 if chosen_ec_char == "L" else 0  # L=01, M=00
        fmt = _qr_bch_format((ec_bits << 3) | m_id)
        for i in range(6):
            mat[8][i] = bool((fmt >> (14 - i)) & 1)
        mat[8][7] = bool((fmt >> 8) & 1)
        mat[8][8] = bool((fmt >> 7) & 1)
        mat[7][8] = bool((fmt >> 6) & 1)
        for i in range(6):
            mat[5 - i][8] = bool((fmt >> (5 - i)) & 1)
        for i in range(8):
            mat[size - 1 - i][8] = bool((fmt >> (14 - i)) & 1)
        for i in range(7):
            mat[8][size - 7 + i] = bool((fmt >> (6 - i)) & 1)

    def _penalty(mat: List[List[bool]]) -> int:
        pen = 0
        # N1 runs >= 5
        for r in range(size):
            run = 1
            for c in range(1, size):
                if mat[r][c] == mat[r][c - 1]:
                    run += 1
                else:
                    if run >= 5:
                        pen += 3 + (run - 5)
                    run = 1
            if run >= 5:
                pen += 3 + (run - 5)
        for c in range(size):
            run = 1
            for r in range(1, size):
                if mat[r][c] == mat[r - 1][c]:
                    run += 1
                else:
                    if run >= 5:
                        pen += 3 + (run - 5)
                    run = 1
            if run >= 5:
                pen += 3 + (run - 5)
        # N2 2x2 blocks
        for r in range(size - 1):
            for c in range(size - 1):
                v = mat[r][c]
                if v == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                    pen += 3
        # N4 dark balance
        dark = sum(1 for r in range(size) for c in range(size) if mat[r][c])
        pct = (dark * 100) // (size * size)
        pen += min(abs(pct - 50) // 5, abs(50 - pct) // 5) * 10
        return pen

    best_mat: List[List[bool]] = []
    best_pen = 10**9
    for m_id in range(8):
        cand: List[List[bool]] = []
        for r in range(size):
            row_b: List[bool] = []
            for c in range(size):
                val = bool(grid[r][c])
                if not func[r][c] and _mask_cond(m_id, r, c):
                    val = not val
                row_b.append(val)
            cand.append(row_b)
        _apply_format(cand, m_id)
        sc = _penalty(cand)
        if sc < best_pen:
            best_pen = sc
            best_mat = cand
    return best_mat


def generate_qr_svg(
    data: str,
    dark_color: str = "#0F172A",
    light_color: str = "#FFFFFF",
    accent_color: str = "#0D9488",
    style: str = "rounded",
    label: str = "",
) -> str:
    """Vytvorí ostrý vektorový QR kód (.svg) vo farbách Brand Kitu."""
    mat = generate_qr_matrix(data)
    n = len(mat)
    quiet = 4
    total = n + quiet * 2
    cell = 10
    w_px = total * cell
    extra_h = 34 if label.strip() else 0
    h_px = w_px + extra_h
    dark_c = "#" + _norm_hex_no_hash(dark_color, "0F172A")
    light_c = "#" + _norm_hex_no_hash(light_color, "FFFFFF")
    acc_c = "#" + _norm_hex_no_hash(accent_color, "0D9488")

    def _is_finder(r: int, c: int) -> bool:
        return (r < 7 and c < 7) or (r < 7 and c >= n - 7) or (r >= n - 7 and c < 7)

    rects: List[str] = [
        f'<rect width="{w_px}" height="{h_px}" rx="16" fill="{light_c}"/>'
    ]
    for r in range(n):
        for c in range(n):
            if not mat[r][c]:
                continue
            x = (c + quiet) * cell
            y = (r + quiet) * cell
            is_eye = _is_finder(r, c)
            fill_c = acc_c if (is_eye and 2 <= (r % max(1, n - 7) if r >= n - 7 else r) <= 4 and 2 <= (c % max(1, n - 7) if c >= n - 7 else c) <= 4) else dark_c
            if is_eye:
                # Finder centrum zvýraznené akcentom pre moderný look pri zachovaní čitateľnosti
                if (2 <= r <= 4 and 2 <= c <= 4) or (2 <= r <= 4 and n - 5 <= c <= n - 3) or (n - 5 <= r <= n - 3 and 2 <= c <= 4):
                    fill_c = acc_c
                else:
                    fill_c = dark_c
            if style == "dots" and not is_eye:
                rects.append(f'<circle cx="{x + cell/2:.1f}" cy="{y + cell/2:.1f}" r="{cell*0.43:.1f}" fill="{fill_c}"/>')
            elif style == "rounded":
                rects.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2.4" fill="{fill_c}"/>')
            else:
                rects.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{fill_c}"/>')
    if label.strip():
        safe_lbl = xml_escape(label.strip()[:42])
        rects.append(
            f'<text x="{w_px / 2:.1f}" y="{w_px + 18}" text-anchor="middle" '
            f'font-family="Inter,Arial,sans-serif" font-size="15" font-weight="700" fill="{dark_c}">{safe_lbl}</text>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w_px} {h_px}" width="{w_px}" height="{h_px}">'
        + "".join(rects)
        + "</svg>"
    )


def generate_vcard_card_svg(
    name: str,
    role: str,
    company: str,
    email: str,
    phone: str,
    website: str,
    qr_payload: str,
    primary_hex: str = "#0F172A",
    accent_hex: str = "#2DD4BF",
    style: str = "rounded",
) -> str:
    """Vygeneruje tlačovú vektorovú vizitku 850x500 (.svg) s vloženým QR kódom."""
    prim = "#" + _norm_hex_no_hash(primary_hex, "0F172A")
    acc = "#" + _norm_hex_no_hash(accent_hex, "2DD4BF")
    qr_svg = generate_qr_svg(qr_payload, dark_color=prim, light_color="#FFFFFF", accent_color=acc, style=style)
    # Extrahujeme viewBox a vnútro QR SVG
    vb_m = re.search(r'viewBox="0 0 (\d+) (\d+)"', qr_svg)
    qr_w = float(vb_m.group(1)) if vb_m else 330.0
    inner_m = re.search(r"<svg[^>]*>(.*)</svg>", qr_svg, flags=re.DOTALL)
    qr_inner = inner_m.group(1) if inner_m else ""
    scale = 260.0 / max(1.0, qr_w)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 850 500" width="850" height="500">'
        f'<defs><linearGradient id="vbg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{prim}"/><stop offset="100%" stop-color="#090D16"/></linearGradient></defs>'
        f'<rect width="850" height="500" rx="24" fill="url(#vbg)"/>'
        f'<rect x="0" y="0" width="12" height="500" fill="{acc}"/>'
        f'<circle cx="780" cy="60" r="140" fill="{acc}" fill-opacity="0.08"/>'
        f'<text x="58" y="88" font-family="Inter,Arial,sans-serif" font-size="16" font-weight="700" letter-spacing="2.5" fill="{acc}">{xml_escape((company or "VESPER STUDIO").upper()[:36])}</text>'
        f'<text x="58" y="168" font-family="Inter,Arial,sans-serif" font-size="40" font-weight="800" fill="#F8FAFC">{xml_escape((name or "Alex Novák")[:28])}</text>'
        f'<text x="58" y="210" font-family="Inter,Arial,sans-serif" font-size="20" font-weight="500" fill="#CBD5E1">{xml_escape((role or "Product Architect")[:40])}</text>'
        f'<line x1="58" y1="252" x2="430" y2="252" stroke="{acc}" stroke-opacity="0.45" stroke-width="2"/>'
        f'<text x="58" y="308" font-family="JetBrains Mono,monospace" font-size="17" fill="#E2E8F0">✉  {xml_escape((email or "")[:40])}</text>'
        f'<text x="58" y="346" font-family="JetBrains Mono,monospace" font-size="17" fill="#E2E8F0">☎  {xml_escape((phone or "")[:32])}</text>'
        f'<text x="58" y="384" font-family="JetBrains Mono,monospace" font-size="17" fill="{acc}">⌘  {xml_escape((website or "")[:40])}</text>'
        f'<g transform="translate(534,120) scale({scale:.4f})">{qr_inner}</g>'
        f'<text x="664" y="418" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="13" fill="#94A3B8">SCAN TO CONNECT</text>'
        f'</svg>'
    )


def synthesize_focus_wav(preset: str = "rain", duration_sec: int = 20, sample_rate: int = 22050) -> bytes:
    """Čistý Python PCM syntezátor fokus zvukov (Dážď, Brown Noise/Kaviareň, 40Hz Binaural, Kozmický Pad, Krb)."""
    dur = max(4, min(60, int(duration_sec)))
    n_samples = dur * sample_rate
    rng = random.Random(42)
    is_stereo = preset == "binaural40"
    fade_len = min(int(sample_rate * 0.8), n_samples // 6)

    samples_l: List[float] = [0.0] * n_samples
    samples_r: List[float] = [0.0] * n_samples if is_stereo else []

    if preset == "binaural40":
        # Stereo 40 Hz Gamma Focus: L=200 Hz, R=240 Hz + jemný teplý 100 Hz podtón
        for i in range(n_samples):
            t = i / sample_rate
            pad = 0.20 * math.sin(2.0 * math.pi * 100.0 * t)
            breath = 0.85 + 0.15 * math.sin(2.0 * math.pi * 0.12 * t)
            samples_l[i] = (0.55 * math.sin(2.0 * math.pi * 200.0 * t) + pad) * breath
            samples_r[i] = (0.55 * math.sin(2.0 * math.pi * 240.0 * t) + pad) * breath
    elif preset == "space":
        # Hlboký ambientný akord A2 + E3 + A3 + C#4 s pomalou moduláciou
        freqs = (110.0, 164.81, 220.0, 277.18)
        for i in range(n_samples):
            t = i / sample_rate
            lfo = 0.72 + 0.28 * math.sin(2.0 * math.pi * 0.08 * t)
            v = (
                0.40 * math.sin(2.0 * math.pi * freqs[0] * t)
                + 0.28 * math.sin(2.0 * math.pi * freqs[1] * t + 0.4)
                + 0.20 * math.sin(2.0 * math.pi * freqs[2] * t + 0.2 * math.sin(t * 0.7))
                + 0.12 * math.sin(2.0 * math.pi * freqs[3] * t)
            ) * lfo
            samples_l[i] = v
    elif preset == "fire":
        # Praskajúci krb: teplý nízky šum + náhodné krátke prasknutia
        lp = 0.0
        pop_env = 0.0
        for i in range(n_samples):
            w = rng.uniform(-1.0, 1.0)
            lp = 0.94 * lp + 0.06 * w
            if rng.random() < 0.00055:
                pop_env = rng.uniform(0.35, 0.85)
            pop_env *= 0.975
            samples_l[i] = lp * 1.9 + pop_env * rng.uniform(-0.7, 0.7)
    elif preset == "cafe":
        # Hrejivý hnedý šum / šum kaviarne (hlboký low-pass filtrácia)
        brown = 0.0
        smooth = 0.0
        for i in range(n_samples):
            w = rng.uniform(-1.0, 1.0)
            brown = max(-1.0, min(1.0, (brown + 0.035 * w) / 1.015))
            smooth = 0.86 * smooth + 0.14 * brown
            samples_l[i] = smooth * 1.35
    else:
        # "rain": mäkký dážď na okno (pink-like šum + jemné náhodné kvapky)
        b0 = b1 = b2 = 0.0
        drop_env = 0.0
        drop_freq = 900.0
        for i in range(n_samples):
            w = rng.uniform(-1.0, 1.0)
            b0 = 0.997 * b0 + w * 0.029
            b1 = 0.985 * b1 + w * 0.032
            b2 = 0.950 * b2 + w * 0.048
            if rng.random() < 0.0012:
                drop_env = rng.uniform(0.12, 0.28)
                drop_freq = rng.uniform(700.0, 1650.0)
            drop_env *= 0.992
            drop_sig = drop_env * math.sin(2.0 * math.pi * drop_freq * (i / sample_rate))
            samples_l[i] = (b0 + b1 + b2) * 0.72 + drop_sig

    # Normalizácia a plynulé fade-in / fade-out proti prasknutiu
    peak = max([abs(x) for x in samples_l] + ([abs(x) for x in samples_r] if is_stereo else [0.01]))
    gain = 0.78 / max(1e-6, peak)

    pcm = bytearray()
    for i in range(n_samples):
        env = 1.0
        if i < fade_len:
            env = i / max(1, fade_len)
        elif i >= n_samples - fade_len:
            env = (n_samples - 1 - i) / max(1, fade_len)
        vl = int(max(-32767, min(32767, samples_l[i] * gain * env * 32767)))
        if is_stereo:
            vr = int(max(-32767, min(32767, samples_r[i] * gain * env * 32767)))
            pcm.extend(struct.pack("<hh", vl, vr))
        else:
            pcm.extend(struct.pack("<h", vl))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2 if is_stereo else 1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))
    return buf.getvalue()


def _build_audiolab_webaudio_html(preset_name: str, bpm: int = 72) -> str:
    """Interaktívny HTML5 WebAudio Fokus & Lofi Beat prehrávač v štúdiu."""
    safe_name = html_lib.escape(preset_name)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"/>
    <style>
      body{{margin:0;background:#0F1117;color:#F8FAFC;font-family:Inter,system-ui,sans-serif;padding:14px;}}
      .box{{border:1px solid rgba(45,212,191,0.28);border-radius:14px;padding:14px 16px;background:linear-gradient(135deg,#111827,#0B0D10);display:flex;align-items:center;justify-content:space-between;gap:12px;}}
      .btn{{background:#0D9488;color:#fff;border:none;border-radius:10px;padding:9px 16px;font-weight:700;cursor:pointer;font-size:13px;}}
      .btn.stop{{background:#334155;}}
      .meta{{font-size:12px;color:#94A3B8;margin-top:3px;}}
      .title{{font-weight:700;font-size:14px;color:#2DD4BF;}}
    </style></head><body>
    <div class="box">
      <div>
        <div class="title">🎛️ Live WebAudio Synth · {safe_name}</div>
        <div class="meta" id="st">Klikni Spustiť pre nepretržitú ambientnú fokus slučku ({int(bpm)} BPM)</div>
      </div>
      <div style="display:flex;gap:8px;">
        <button class="btn" id="playBtn">▶ Spustiť Live Synth</button>
        <button class="btn stop" id="stopBtn">■ Stop</button>
      </div>
    </div>
    <script>
      let ctx = null, timer = null, master = null;
      const chords = [[220,261.63,329.63],[174.61,220,261.63],[196,246.94,293.66],[164.81,196,246.94]];
      let step = 0;
      function stopAudio(){{
        if (timer) {{ clearInterval(timer); timer = null; }}
        if (ctx) {{ try{{ ctx.close(); }}catch(e){{}} ctx = null; }}
        document.getElementById("st").textContent = "Zastavené";
      }}
      function playChord(){{
        if (!ctx) return;
        const now = ctx.currentTime;
        const notes = chords[step % chords.length];
        step++;
        notes.forEach((f, idx) => {{
          const osc = ctx.createOscillator();
          const g = ctx.createGain();
          osc.type = idx === 0 ? "triangle" : "sine";
          osc.frequency.setValueAtTime(f, now);
          g.gain.setValueAtTime(0.001, now);
          g.gain.exponentialRampToValueAtTime(0.08, now + 0.6);
          g.gain.exponentialRampToValueAtTime(0.001, now + 2.4);
          osc.connect(g); g.connect(master);
          osc.start(now); osc.stop(now + 2.5);
        }});
      }}
      document.getElementById("playBtn").onclick = () => {{
        stopAudio();
        const AC = window.AudioContext || window.webkitAudioContext;
        ctx = new AC();
        master = ctx.createGain();
        master.gain.value = 0.55;
        master.connect(ctx.destination);
        playChord();
        const ms = Math.max(1200, Math.round((60 / {max(40, min(140, int(bpm)))}) * 2000));
        timer = setInterval(playChord, ms);
        document.getElementById("st").textContent = "Hrá naživo (nekonečná fokus slučka)...";
      }};
      document.getElementById("stopBtn").onclick = stopAudio;
    </script></body></html>"""


def _build_clipboard_paste_html(nonce: int, label: str = "Ctrl+V / Paste") -> str:
    """Interaktívna zóna pre prilepenie obrázka zo schránky (Ctrl+V, tlačidlo alebo drag&drop)."""
    safe_lbl = html_lib.escape(label)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"/>
    <style>
      body{{margin:0;background:transparent;font-family:Inter,system-ui,sans-serif;color:#E2E8F0;}}
      .zone{{border:2px dashed rgba(45,212,191,0.48);border-radius:14px;background:rgba(15,23,42,0.72);
             padding:16px 18px;display:flex;align-items:center;justify-content:space-between;gap:14px;
             cursor:pointer;outline:none;transition:border-color .15s,background .15s;}}
      .zone:focus,.zone.over{{border-color:#2DD4BF;background:rgba(13,148,136,0.16);}}
      .t1{{font-size:14px;font-weight:700;color:#F8FAFC;}}
      .t2{{font-size:12px;color:#94A3B8;margin-top:3px;}}
      .btn{{background:#0D9488;color:#fff;border:none;border-radius:10px;padding:9px 14px;font-weight:700;cursor:pointer;font-size:12px;white-space:nowrap;}}
    </style></head><body>
    <div id="pz" class="zone" tabindex="0">
      <div>
        <div class="t1">📸 {safe_lbl}</div>
        <div class="t2" id="pstat">Klikni sem a stlač Ctrl+V (alebo pretiahni screenshot) — ihneď sa nahrá.</div>
      </div>
      <button type="button" class="btn" id="pbtn">📋 Zo schránky</button>
    </div>
    <script>
      const hostWin = (() => {{ try {{ if (window.parent && window.parent !== window) return window.parent; }} catch(e){{}} return window; }})();
      const hostDoc = (() => {{ try {{ if (window.parent && window.parent !== window && window.parent.document) return window.parent.document; }} catch(e){{}} return document; }})();
      const st = document.getElementById("pstat");
      const pz = document.getElementById("pz");

      const sendImageBlob = (blob) => {{
        if (!blob) return;
        const url = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {{
          try {{
            const maxW = 1600;
            const scale = img.width > maxW ? (maxW / img.width) : 1;
            const c = document.createElement("canvas");
            c.width = Math.max(1, Math.round(img.width * scale));
            c.height = Math.max(1, Math.round(img.height * scale));
            c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
            const dataUrl = c.toDataURL("image/png");
            URL.revokeObjectURL(url);
            const ta = hostDoc.querySelector('textarea[aria-label="__vesper_clip_bridge__"]');
            let btn = null;
            for (const b of hostDoc.querySelectorAll("button")) {{
              if ((b.textContent || "").trim() === "__VESPER_CLIP_APPLY__") {{ btn = b; break; }}
            }}
            if (!ta || !btn) {{ st.textContent = "Most sa inicializuje, skús Ctrl+V ešte raz."; return; }}
            const proto = hostWin.HTMLTextAreaElement ? hostWin.HTMLTextAreaElement.prototype : window.HTMLTextAreaElement.prototype;
            Object.getOwnPropertyDescriptor(proto, "value").set.call(ta, dataUrl);
            ta.dispatchEvent(new Event("input", {{ bubbles: true }}));
            ta.dispatchEvent(new Event("change", {{ bubbles: true }}));
            st.textContent = "✅ Obrázok načítaný (" + c.width + "×" + c.height + "), odosielam...";
            setTimeout(() => {{ try {{ btn.click(); }} catch(e){{}} }}, 120);
          }} catch (e) {{
            st.textContent = "Chyba spracovania obrázka: " + e;
          }}
        }};
        img.src = url;
      }};

      const handlePasteEvent = (e) => {{
        const items = (e.clipboardData || (e.originalEvent && e.originalEvent.clipboardData) || {{}}).items || [];
        for (const it of items) {{
          if (it.type && it.type.indexOf("image") !== -1) {{
            e.preventDefault();
            sendImageBlob(it.getAsFile());
            return;
          }}
        }}
      }};

      window.addEventListener("paste", handlePasteEvent);
      pz.addEventListener("click", () => pz.focus());
      pz.addEventListener("dragover", (e) => {{ e.preventDefault(); pz.classList.add("over"); }});
      pz.addEventListener("dragleave", () => pz.classList.remove("over"));
      pz.addEventListener("drop", (e) => {{
        e.preventDefault();
        pz.classList.remove("over");
        const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
        if (f && f.type.startsWith("image/")) sendImageBlob(f);
      }});

      document.getElementById("pbtn").onclick = async (ev) => {{
        ev.stopPropagation();
        try {{
          if (!navigator.clipboard || !navigator.clipboard.read) {{
            st.textContent = "Použi prosím kliknutie do poľa + Ctrl+V alebo nahratie súboru nižšie.";
            pz.focus();
            return;
          }}
          const items = await navigator.clipboard.read();
          for (const item of items) {{
            const imgType = item.types.find((t) => t.startsWith("image/"));
            if (imgType) {{
              const blob = await item.getType(imgType);
              sendImageBlob(blob);
              return;
            }}
          }}
          st.textContent = "V schránke sa nenašiel žiadny obrázok.";
        }} catch (err) {{
          st.textContent = "Prehliadač blokuje priame tlačidlo — klikni do boxu a stlač Ctrl+V.";
          pz.focus();
        }}
      }};
    </script></body></html>"""


def _build_windows_folder_zip_bytes(backup_json: str, threads_md: Dict[str, str]) -> bytes:
    """Vytvorí ZIP archív (vesper_backup.json + všetky vlákna v threads/*.md) ako univerzálnu zálohu pre disk."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("vesper_backup.json", backup_json.encode("utf-8"))
        for fname, md_body in threads_md.items():
            zf.writestr(f"threads/{fname}", md_body.encode("utf-8"))
    return buf.getvalue()


def _build_windows_folder_sync_html(backup_json: str, threads_md: Dict[str, str], nonce: int) -> str:
    """File System Access API widget (Chrome/Edge) pre priamy zápis a načítanie do reálneho Windows priečinka."""
    payload = {"backup_json": backup_json, "threads": threads_md}
    b64_payload = base64.b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode("ascii")
    b64_js = json.dumps(b64_payload)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"/>
    <style>
      body{{margin:0;background:transparent;font-family:Inter,system-ui,sans-serif;color:#E2E8F0;}}
      .card{{border:1px solid rgba(45,212,191,0.32);border-radius:14px;background:rgba(15,23,42,0.8);padding:14px 16px;}}
      .row{{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px;}}
      .btn{{background:#0D9488;color:#fff;border:none;border-radius:9px;padding:8px 13px;font-weight:700;cursor:pointer;font-size:12px;}}
      .btn.sec{{background:#1E293B;border:1px solid rgba(255,255,255,0.14);}}
      .status{{font-size:12px;color:#94A3B8;margin-top:9px;line-height:1.45;}}
      .hdr{{font-size:13px;font-weight:700;color:#2DD4BF;}}
    </style></head><body>
    <div class="card">
      <div class="hdr">📁 Priamy prístup k priečinku vo Windows (Chrome / Edge File System Access)</div>
      <div class="row">
        <button class="btn" id="btnSaveDir">📁 Vybrať priečinok a zapísať (.json + .md)</button>
        <button class="btn sec" id="btnLoadDir">📥 Obnoviť vesper_backup.json z priečinka</button>
      </div>
      <div class="status" id="winfsStat">Pripravené (#{nonce}): uloží celý JSON trezor aj čitateľné .md súbory všetkých rozhovorov do vybraného priečinka na disku C:\\ / D:\\.</div>
    </div>
    <script>
      const b64Data = {b64_js};
      const stat = document.getElementById("winfsStat");
      const hostWin = (() => {{ try {{ if (window.parent && window.parent !== window) return window.parent; }} catch(e){{}} return window; }})();
      const hostDoc = (() => {{ try {{ if (window.parent && window.parent !== window && window.parent.document) return window.parent.document; }} catch(e){{}} return document; }})();

      const getPicker = () => {{
        try {{ if (typeof hostWin.showDirectoryPicker === "function") return () => hostWin.showDirectoryPicker({{ mode: "readwrite" }}); }} catch(e){{}}
        if (typeof window.showDirectoryPicker === "function") return () => window.showDirectoryPicker({{ mode: "readwrite" }});
        return null;
      }};

      const decodePayload = () => {{
        const bin = atob(b64Data);
        const bytes = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        return JSON.parse(new TextDecoder("utf-8").decode(bytes));
      }};

      document.getElementById("btnSaveDir").onclick = async () => {{
        const picker = getPicker();
        if (!picker) {{
          stat.textContent = "⚠️ Tento prehliadač alebo iframe blokuje File System Access API (použi Chrome/Edge mimo prísneho sandboxu alebo tlačidlo ZIP nižšie).";
          return;
        }}
        try {{
          const dirHandle = await picker();
          const data = decodePayload();
          const jf = await dirHandle.getFileHandle("vesper_backup.json", {{ create: true }});
          const jw = await jf.createWritable();
          await jw.write(data.backup_json || "{{}}");
          await jw.close();

          const subDir = await dirHandle.getDirectoryHandle("threads", {{ create: true }});
          let count = 0;
          for (const [fname, content] of Object.entries(data.threads || {{}})) {{
            const fh = await subDir.getFileHandle(fname, {{ create: true }});
            const wr = await fh.createWritable();
            await wr.write(content);
            await wr.close();
            count++;
          }}
          stat.textContent = "✅ Zapísané do priečinka '" + dirHandle.name + "': vesper_backup.json + " + count + "× .md rozhovorov v podpriečinku threads/.";
        }} catch (err) {{
          if (err && err.name === "AbortError") {{
            stat.textContent = "Výber priečinka bol zrušený.";
          }} else {{
            stat.textContent = "⚠️ Zápis zablokovaný prehliadačom (" + (err && err.message ? err.message : err) + "). Použi ZIP export nižšie.";
          }}
        }}
      }};

      document.getElementById("btnLoadDir").onclick = async () => {{
        const picker = getPicker();
        if (!picker) {{
          stat.textContent = "⚠️ File System Access API nie je v tomto kontexte dostupné — nahraj súbor cez JSON zálohu nižšie.";
          return;
        }}
        try {{
          const dirHandle = await picker();
          const fh = await dirHandle.getFileHandle("vesper_backup.json");
          const file = await fh.getFile();
          const rawJson = await file.text();
          const ta = hostDoc.querySelector('textarea[aria-label="__vesper_winfs_bridge__"]');
          let btn = null;
          for (const b of hostDoc.querySelectorAll("button")) {{
            if ((b.textContent || "").trim() === "__VESPER_WINFS_APPLY__") {{ btn = b; break; }}
          }}
          if (!ta || !btn) {{ stat.textContent = "Most pre obnovu nenájdený."; return; }}
          const proto = hostWin.HTMLTextAreaElement ? hostWin.HTMLTextAreaElement.prototype : window.HTMLTextAreaElement.prototype;
          Object.getOwnPropertyDescriptor(proto, "value").set.call(ta, rawJson);
          ta.dispatchEvent(new Event("input", {{ bubbles: true }}));
          ta.dispatchEvent(new Event("change", {{ bubbles: true }}));
          stat.textContent = "✅ Načítané z '" + dirHandle.name + "/vesper_backup.json', obnovujem...";
          setTimeout(() => {{ try {{ btn.click(); }} catch(e){{}} }}, 120);
        }} catch (err) {{
          stat.textContent = "⚠️ Nepodarilo sa načítať vesper_backup.json: " + (err && err.message ? err.message : err);
        }}
      }};
    </script></body></html>"""


def _pl_run_text(
    api_keys: List[str],
    prompt: str,
    sys_instr: str = "",
    web_search: bool = False,
    model_name: Optional[str] = None,
    files: Optional[Any] = None,
    persona: str = "general",
    web: Optional[bool] = None,
    img_bytes: Optional[bytes] = None,
    img_mime: Optional[str] = None,
    pdf_bytes: Optional[bytes] = None,
    temperature: float = 0.45,
) -> Dict[str, Any]:
    """Jednotný pomocník pre nástroje Knižnice promptov."""
    prefs = st.session_state.vesper_prefs
    mdl = model_name or prefs.get("model", DEFAULT_MODEL)
    use_web = bool(web) if web is not None else bool(web_search)
    msg_obj: Dict[str, Any] = {"role": "user", "content": prompt}
    if img_bytes:
        msg_obj["image_bytes"] = img_bytes
        msg_obj["image_mime"] = img_mime or "image/png"
    if pdf_bytes:
        msg_obj["pdf_bytes"] = pdf_bytes
    if files is not None:
        img_b, img_m, pdf_b, x_m, f_txt, _ = _process_uploaded_files(files, locale=prefs.get("locale", "sk"))
        msg_obj.update({
            "content": f"{prompt}\n\n{f_txt}" if f_txt else prompt,
            "image_bytes": img_b or msg_obj.get("image_bytes"),
            "image_mime": img_m or msg_obj.get("image_mime"),
            "pdf_bytes": pdf_b or msg_obj.get("pdf_bytes"),
            "extra_media": x_m,
        })
    return run_single_gemini_reply(
        api_keys=api_keys,
        model_name=mdl,
        api_contents=build_api_contents([msg_obj], fast_mode=False),
        system_instruction=sys_instr or build_brand_kit_context(),
        web_search=use_web,
        temperature=temperature,
        persona=persona,
        fast_mode=False,
        dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
    )


def _render_pl_tab_invoice(t: Dict[str, str], locale: str) -> None:
    ic1, ic2, ic3 = st.columns([1.2, 1.2, 1.0])
    with ic1:
        doc_type = st.selectbox("Typ / Type", ["FAKTURA / INVOICE", "CENOVA PONUKA / QUOTE"], key="inv_type_sel")
        doc_no = st.text_input("Číslo / Number", value=f"{datetime.now().strftime('%Y')}-001", key="inv_no_inp")
    with ic2:
        issue_d = st.text_input("Vystavené / Issue", value=datetime.now().strftime("%Y-%m-%d"), key="inv_iss_inp")
        due_d = st.text_input("Splatnosť / Due", value=(datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d"), key="inv_due_inp")
    with ic3:
        cur = st.selectbox("Mena / Currency", ["EUR", "CZK", "USD", "GBP"], key="inv_cur_sel")
        vat_r = st.number_input("DPH / VAT %", min_value=0.0, max_value=40.0, value=20.0, step=1.0, key="inv_vat_num")
    ip1, ip2 = st.columns(2)
    with ip1:
        sup = st.text_area("Dodávateľ / Supplier", value="Moja firma s.r.o.\nICO: 12345678\nIBAN: SK00...", height=85, key="inv_sup_ta")
    with ip2:
        cli = st.text_area("Odberateľ / Client", value="Klient a.s.\nICO: 87654321", height=85, key="inv_cli_ta")
    raw_items = st.text_area("Položky (Názov | Počet | Cena za ks — každá na nový riadok)", value="AI Konzultácia & Vývoj | 10 | 85\nNasadenie a školenie | 1 | 450", height=100, key="inv_items_ta")
    inv_notes = st.text_input("Poznámka / Payment note", value="Ďakujeme za spoluprácu. Platba prevodom.", key="inv_notes_inp")
    if st.button(t["inv_run"], type="primary", key="btn_inv_run"):
        parsed_items: List[Dict[str, Any]] = []
        for ln in raw_items.splitlines():
            parts = [p.strip() for p in ln.split("|")]
            if not parts or not parts[0]:
                continue
            qty_v = float(parts[1].replace(",", ".")) if len(parts) > 1 and re.match(r"^-?\d+(?:[.,]\d+)?$", parts[1]) else 1.0
            prc_v = float(parts[2].replace(",", ".")) if len(parts) > 2 and re.match(r"^-?\d+(?:[.,]\d+)?$", parts[2]) else 0.0
            parsed_items.append({"desc": parts[0], "qty": qty_v, "price": prc_v})
        bk = st.session_state.get("vesper_brand_kit", {})
        st.session_state["vesper_invoice_pdf"] = _export_invoice_pdf_bytes(
            doc_type, doc_no, issue_d, due_d, sup, cli, cur, vat_r, parsed_items, inv_notes,
            primary_hex=str(bk.get("primary") or "#1E293B"),
            accent_hex=str(bk.get("accent") or "#F59E0B"),
        )
    if st.session_state.get("vesper_invoice_pdf"):
        st.download_button(t["inv_dl"], data=st.session_state["vesper_invoice_pdf"], file_name=f"vesper_{doc_no}.pdf", mime="application/pdf", use_container_width=True, key="dl_inv_pdf")


def _render_pl_tab_social(t: Dict[str, str], locale: str) -> None:
    soc_src = st.text_area("Téma, článok, URL alebo poznámka", height=120, key="soc_src_ta")
    soc_tone = st.text_input("Cieľové publikum & tón", value="Praktický, moderný, pútavý", key="soc_tone_inp")
    if st.button(t["soc_run"], type="primary", key="btn_soc_run"):
        keys = get_all_gemini_api_keys()
        if not keys or not soc_src.strip():
            st.warning(t["api_err_prefix"])
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Create a multi-platform social campaign in {lang_name} ({locale}) for tone '{soc_tone}'. "
                f"Include: 1) LinkedIn long post, 2) X/Twitter 5-tweet thread, 3) 5-slide Instagram Carousel outline, 4) 30s Reels/TikTok script.\n\nSource:\n{soc_src[:6000]}"
            )
            with st.spinner("Social Studio..."):
                res = _pl_run_text(keys, prompt, sys_instr=build_brand_kit_context(), web_search="http" in soc_src.lower())
            if res.get("ok"):
                st.session_state["vesper_social_res"] = res["text"]
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="social")
            else:
                st.error(res.get("error", "Social error"))
    if st.session_state.get("vesper_social_res"):
        st.markdown(st.session_state["vesper_social_res"])


def _render_pl_tab_uiclone(t: Dict[str, str], locale: str) -> None:
    up_ui = st.file_uploader("Screenshot UI / Webu (.png, .jpg, .webp)", type=["png", "jpg", "jpeg", "webp"], key="uic_img_up")
    ui_notes = st.text_area("Vlastný text, značka alebo úpravy", height=95, key="uic_notes_ta")
    if st.button(t["uic_run"], type="primary", key="btn_uic_run"):
        keys = get_all_gemini_api_keys()
        if not keys or (up_ui is None and not ui_notes.strip()):
            st.warning(t["api_err_prefix"])
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Clone and modernize this interface as a SINGLE self-contained responsive HTML5 file with inline CSS & vanilla JS. "
                f"Localize visible UI text into {lang_name}. Use user's notes: '{ui_notes}'. "
                f"Output ONLY raw HTML starting with <!doctype html>."
            )
            with st.spinner("UI Cloner..."):
                res = _pl_run_text(keys, prompt, sys_instr=build_brand_kit_context(), files=up_ui)
            if res.get("ok"):
                raw_html = re.sub(r"^```[a-zA-Z]*\n?|```$", "", res["text"].strip()).strip()
                st.session_state["vesper_uiclone_html"] = raw_html
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="uiclone")
            else:
                st.error(res.get("error", "UI Clone error"))
    if st.session_state.get("vesper_uiclone_html"):
        components.html(st.session_state["vesper_uiclone_html"], height=440, scrolling=True)
        st.download_button("⬇️ Download prototype.html", data=st.session_state["vesper_uiclone_html"], file_name="vesper_ui_prototype.html", mime="text/html", use_container_width=True, key="dl_uic_html")


def _render_pl_tab_career(t: Dict[str, str], locale: str) -> None:
    up_cv = st.file_uploader("Tvoje CV (.pdf, .docx, .txt)", type=["pdf", "docx", "txt", "md"], key="car_cv_up")
    cv_txt = st.text_area("Alebo vlož text svojho CV", height=100, key="car_cv_ta")
    job_txt = st.text_area("Text pracovnej ponuky (Job Description)", height=110, key="car_job_ta")
    if st.button(t["car_run"], type="primary", key="btn_car_run"):
        keys = get_all_gemini_api_keys()
        if not keys or (up_cv is None and not cv_txt.strip()) or not job_txt.strip():
            st.warning(t["api_err_prefix"])
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Act as Senior Tech Recruiter. Reply in {lang_name}. Analyze the candidate CV vs the Job Offer:\n"
                f"1) ATS Match Score (0-100%) + Missing Keywords\n2) Rewritten 5 impact bullet points for the CV\n"
                f"3) Tailored Cover Letter\n4) 5 tough interview questions with model answers.\n\n"
                f"CV TEXT:\n{cv_txt[:6000]}\n\nJOB OFFER:\n{job_txt[:5000]}"
            )
            with st.spinner("Career Booster..."):
                res = _pl_run_text(keys, prompt, files=up_cv)
            if res.get("ok"):
                st.session_state["vesper_career_res"] = res["text"]
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="career")
            else:
                st.error(res.get("error", "Career error"))
    if st.session_state.get("vesper_career_res"):
        st.markdown(st.session_state["vesper_career_res"])


def _render_pl_tab_mindmap(t: Dict[str, str], locale: str) -> None:
    mm_in = st.text_area("Poznámky, text alebo téma pre vizuálnu mapu", height=130, key="mm_src_ta")
    mm_kind = st.selectbox("Formát", ["SVG Mind-Map", "One-Page Infographic HTML"], key="mm_kind_sel")
    if st.button(t["mm_run"], type="primary", key="btn_mm_run"):
        keys = get_all_gemini_api_keys()
        if not keys or not mm_in.strip():
            st.warning(t["api_err_prefix"])
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Create a crisp, well-proportioned, high-contrast {mm_kind} in {lang_name} visualizing:\n{mm_in[:5000]}\n"
                f"Output ONLY valid self-contained {'<svg viewBox=...>' if 'SVG' in mm_kind else '<!doctype html>'} code."
            )
            with st.spinner("Mind-Map Studio..."):
                res = _pl_run_text(keys, prompt, sys_instr=build_brand_kit_context())
            if res.get("ok"):
                raw_v = re.sub(r"^```[a-zA-Z]*\n?|```$", "", res["text"].strip()).strip()
                st.session_state["vesper_mindmap_code"] = raw_v
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="mindmap")
            else:
                st.error(res.get("error", "Mind-Map error"))
    mm_code = st.session_state.get("vesper_mindmap_code", "")
    if mm_code:
        is_svg = mm_code.lstrip().startswith("<svg")
        view_html = f"<div style='background:#0B0D10;padding:12px;border-radius:12px;text-align:center;'>{mm_code}</div>" if is_svg else mm_code
        components.html(view_html, height=440, scrolling=True)
        st.download_button("⬇️ Download Visual", data=mm_code, file_name="vesper_visual.svg" if is_svg else "vesper_infographic.html", mime="image/svg+xml" if is_svg else "text/html", use_container_width=True, key="dl_mm_vis")


def _render_pl_tab_receipts(t: Dict[str, str], locale: str) -> None:
    up_recs = st.file_uploader("Nahraj fotky bločkov alebo PDF faktúry (viacero naraz)", type=["png", "jpg", "jpeg", "webp", "pdf"], accept_multiple_files=True, key="rec_files_up")
    if st.button(t["rec_run"], type="primary", key="btn_rec_run"):
        keys = get_all_gemini_api_keys()
        if not keys or not up_recs:
            st.warning(t["api_err_prefix"])
        else:
            with st.spinner("OCR & Extraction..."):
                st.session_state["vesper_receipts_rows"] = _extract_receipts_data(keys, up_recs)
    r_rows = st.session_state.get("vesper_receipts_rows") or []
    if r_rows:
        tot_sum = sum(float(r.get("total", 0.0) or 0.0) for r in r_rows)
        st.metric("Total Extracted", f"{tot_sum:,.2f}")
        if HAS_PANDAS and pd is not None:
            st.dataframe(pd.DataFrame(r_rows), use_container_width=True, hide_index=True)
        else:
            st.table(r_rows)
        st.download_button("⬇️ Export receipts.xlsx", data=_export_receipts_xlsx_bytes(r_rows), file_name="vesper_receipts.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True, key="dl_rec_xlsx")


def _render_pl_tab_research(t: Dict[str, str], locale: str) -> None:
    res_q = st.text_area("Téma pre hĺbkový výskum (Deep Research Dossier)", height=110, key="res_topic_ta")
    res_depth = st.slider("Počet výskumných podotázok", 2, 5, 3, key="res_depth_sl")
    if st.button(t["res_run"], type="primary", key="btn_res_run"):
        keys = get_all_gemini_api_keys()
        if not keys or not res_q.strip():
            st.warning(t["api_err_prefix"])
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Perform a structured Deep Research investigation in {lang_name} ({locale}) covering {res_depth} distinct analytical angles "
                f"using Google Search. Deliver an executive dossier with verified facts, comparisons, risks, and cited web sources.\n\nTopic:\n{res_q}"
            )
            with st.spinner("Deep Research..."):
                res = _pl_run_text(keys, prompt, web_search=True, model_name="gemini-4-neon")
            if res.get("ok"):
                st.session_state["vesper_research_res"] = res["text"]
                record_model_usage(res.get("model", "gemini-4-neon"), res.get("latency_sec", 0.5), mode="research")
            else:
                st.error(res.get("error", "Research error"))
    if st.session_state.get("vesper_research_res"):
        st.markdown(st.session_state["vesper_research_res"])
        st.download_button("⬇️ Download Dossier (.md)", data=st.session_state["vesper_research_res"], file_name="vesper_research.md", mime="text/markdown", key="dl_res_md")


def _render_pl_tab_video(t: Dict[str, str], locale: str) -> None:
    vid_url = st.text_input("YouTube / Podcast URL (nepovinné)", placeholder="https://www.youtube.com/watch?v=...", key="vid_url_inp")
    vid_txt = st.text_area("Alebo vlož prepis / poznámky z videa", height=120, key="vid_txt_ta")
    if st.button(t["vid_run"], type="primary", key="btn_vid_run"):
        keys = get_all_gemini_api_keys()
        if not keys or (not vid_url.strip() and not vid_txt.strip()):
            st.warning(t["api_err_prefix"])
        else:
            lang_name = get_language_name(locale)
            url_ctx, _, _ = enrich_prompt_with_urls(vid_url) if vid_url.strip() else ("", [], [])
            prompt = (
                f"Decode this video/podcast into {lang_name} ({locale}):\n"
                f"1) Executive TL;DR\n2) Chapter Timeline & Core Ideas\n3) Fact-Check of bold claims\n"
                f"4) Action Checklist (`- [ ] Task`)\n\n{url_ctx}\n\n{vid_txt[:10000]}"
            )
            with st.spinner("Video Decoder..."):
                res = _pl_run_text(keys, prompt, web_search=bool(vid_url.strip()))
            if res.get("ok"):
                st.session_state["vesper_video_res"] = res["text"]
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="video")
            else:
                st.error(res.get("error", "Video error"))
    if st.session_state.get("vesper_video_res"):
        st.markdown(st.session_state["vesper_video_res"])


def _render_pl_tab_finlab(t: Dict[str, str], locale: str) -> None:
    f_mode = st.radio("Model", ["loan", "business"], format_func=lambda m: "🏠 Hypotéka / Úver" if m == "loan" else "💼 Biznis & Break-Even", horizontal=True, key="fin_mode_rad")
    if f_mode == "loan":
        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            prin = st.slider("Istina / Principal", 10000, 500000, 150000, step=5000, key="fin_prin_sl")
        with fc2:
            rate = st.slider("Úrok % p.a.", 0.5, 15.0, 4.2, step=0.1, key="fin_rate_sl")
        with fc3:
            yrs = st.slider("Roky / Years", 1, 35, 25, key="fin_yrs_sl")
        calc = _compute_financial_lab("loan", prin, rate, yrs)
    else:
        fc1, fc2, fc3, fc4 = st.columns(4)
        with fc1:
            pr_u = st.number_input("Cena/ks", value=49.0, step=1.0, key="fin_pru_inp")
        with fc2:
            vc_u = st.number_input("Variab. náklad/ks", value=12.0, step=1.0, key="fin_vcu_inp")
        with fc3:
            fx_m = st.number_input("Fixné náklady/mes", value=2500.0, step=100.0, key="fin_fxm_inp")
        with fc4:
            mu = st.slider("Predaj ks/mes", 10, 1000, 120, key="fin_mu_sl")
        calc = _compute_financial_lab("business", 0, 0, 1, pr_u, vc_u, fx_m, mu)

    kc = st.columns(3)
    for idx_k, (kl, kv) in enumerate(calc["kpis"]):
        with kc[idx_k]:
            st.metric(kl, kv)
    components.html(build_csv_chart_html(calc["chart_labels"], calc["chart_vals"], "bar", calc["chart_title"], "dark"), height=330)
    if HAS_PANDAS and pd is not None:
        st.dataframe(pd.DataFrame(calc["table"]), use_container_width=True, hide_index=True)
    else:
        st.table(calc["table"])
    if st.button(t["fin_run"], type="primary", key="btn_fin_ai"):
        keys = get_all_gemini_api_keys()
        if keys:
            lang_name = get_language_name(locale)
            res = _pl_run_text(keys, f"Analyze these financial numbers in {lang_name} and propose 4 concrete optimization moves:\nKPIs: {calc['kpis']}\nSample: {calc['table'][:5]}")
            if res.get("ok"):
                st.session_state["vesper_fin_ai"] = res["text"]
    if st.session_state.get("vesper_fin_ai"):
        st.markdown(st.session_state["vesper_fin_ai"])


def _render_pl_tab_travel(t: Dict[str, str], locale: str) -> None:
    tc1, tc2, tc3 = st.columns(3)
    with tc1:
        dest = st.text_input("Destinácia alebo typ eventu", value="Rím, Taliansko", key="trv_dest_inp")
    with tc2:
        t_days = st.slider("Počet dní", 1, 14, 4, key="trv_days_sl")
    with tc3:
        t_start = st.date_input("Dátum odchodu", value=datetime.now().date() + timedelta(days=7), key="trv_start_dt")
    t_notes = st.text_input("Rozpočet a záujmy", value="Gastro, história, bez davov, stredný rozpočet", key="trv_notes_inp")
    if st.button(t["trv_run"], type="primary", key="btn_trv_run"):
        keys = get_all_gemini_api_keys()
        if keys and dest.strip():
            lang_name = get_language_name(locale)
            prompt = (
                f"Create a day-by-day travel/event itinerary for '{dest}' ({t_days} days, prefs: {t_notes}) in {lang_name}. "
                f"Return ONLY JSON: "
                f'{{"summary":"markdown guide + budget + packing list","events":[{{"title":"Day 1 highlight","offset_days":0,"duration_days":1,"description":"activities"}}]}}'
            )
            with st.spinner("Travel Architect..."):
                res = _pl_run_text(keys, prompt)
            if res.get("ok"):
                parsed = _parse_json_from_llm(res["text"])
                if isinstance(parsed, dict):
                    st.session_state["vesper_travel_res"] = {
                        "dest": dest, "start": t_start,
                        "summary": str(parsed.get("summary") or res["text"]),
                        "events": parsed.get("events") or [],
                    }
                else:
                    st.session_state["vesper_travel_res"] = {"dest": dest, "start": t_start, "summary": res["text"], "events": []}
    tr = st.session_state.get("vesper_travel_res")
    if isinstance(tr, dict):
        st.markdown(tr.get("summary", ""))
        ics_b = _build_ics_calendar_bytes(tr.get("dest", "Trip"), tr.get("start"), tr.get("events", []))
        st.download_button("⬇️ Download Itinerary (.ics)", data=ics_b, file_name="vesper_trip.ics", mime="text/calendar", use_container_width=True, key="dl_trv_ics")


def _render_pl_tab_pipeline(t: Dict[str, str], locale: str) -> None:
    pipes = st.session_state.setdefault("vesper_pipelines", [])
    with st.expander("➕ Vytvoriť / Uložiť nový Reťazec Úloh (Pipeline)", expanded=not pipes):
        p_name = st.text_input("Názov Pipeline", placeholder="Napr. Článok -> Preklad -> Newsletter", key="pip_new_name")
        p_s1 = st.text_input("Krok 1", value="Zhrň kľúčové body textu", key="pip_new_s1")
        p_s2 = st.text_input("Krok 2", value="Prelož do plynulej angličtiny", key="pip_new_s2")
        p_s3 = st.text_input("Krok 3 (nepovinné)", value="Priprav 3 pútavé predmety e-mailu", key="pip_new_s3")
        if st.button("💾 Uložiť Pipeline", key="btn_pip_save") and p_name.strip():
            steps_l = [s.strip() for s in (p_s1, p_s2, p_s3) if s.strip()]
            if steps_l:
                pipes.append({"id": f"pip_{int(time.time())}", "title": p_name.strip(), "steps": steps_l})
                save_workspace_to_db()
                st.rerun()
    if pipes:
        p_idx = st.selectbox("Vybrať Pipeline", options=list(range(len(pipes))), format_func=lambda i: f"{pipes[i]['title']} ({len(pipes[i]['steps'])} steps)", key="pip_sel")
        p_seed = st.text_area("Vstupný text pre Pipeline", height=110, key="pip_seed_ta")
        c_prun, c_pdel = st.columns([3.5, 1.0])
        with c_prun:
            if st.button(t["pip_run"], type="primary", key="btn_pip_run", use_container_width=True) and p_seed.strip():
                st.session_state["vesper_pending_workflow"] = {"title": pipes[p_idx]["title"], "persona": "general", "steps": pipes[p_idx]["steps"], "seed": p_seed.strip()}
                st.session_state.vesper_active_view = "chat"
                st.rerun()
        with c_pdel:
            if st.button(t["delete_lbl"], key="btn_pip_del", use_container_width=True):
                pipes.pop(p_idx)
                save_workspace_to_db()
                st.rerun()


def _render_pl_tab_coderev(t: Dict[str, str], locale: str) -> None:
    up_code = st.file_uploader("Nahraj .zip projekt alebo súbory kódu", type=["zip", "py", "ts", "tsx", "js", "sql", "html", "json", "md"], accept_multiple_files=True, key="cr_files_up")
    cr_paste = st.text_area("Alebo vlož úryvok kódu na audit", height=115, key="cr_paste_ta")
    if st.button(t["cr_run"], type="primary", key="btn_cr_run"):
        keys = get_all_gemini_api_keys()
        if not keys or (not up_code and not cr_paste.strip()):
            st.warning(t["api_err_prefix"])
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Act as Principal Security & Performance Engineer. Reply in {lang_name}. Audit this code for: "
                f"1) Critical Security Vulnerabilities (OWASP, injection, secrets)\n2) Performance bottlenecks\n"
                f"3) Concrete fixed code snippets\n4) Auto-generated unit tests (pytest/jest).\n\n{cr_paste[:9000]}"
            )
            with st.spinner("Security & Code Audit..."):
                res = _pl_run_text(keys, prompt, model_name="gemini-4-neon", files=up_code)
            if res.get("ok"):
                st.session_state["vesper_coderev_res"] = res["text"]
                record_model_usage(res.get("model", "gemini-4-neon"), res.get("latency_sec", 0.5), mode="codereview")
            else:
                st.error(res.get("error", "Code review error"))
    if st.session_state.get("vesper_coderev_res"):
        st.markdown(st.session_state["vesper_coderev_res"])


def _render_pl_tab_digest(t: Dict[str, str], locale: str) -> None:
    threads = st.session_state.get("vesper_threads", {})
    now_ts = time.time()
    week_ago = now_ts - 7 * 86400
    recent_msgs = sum(1 for th in threads.values() for m in th.get("messages", []) if float(m.get("timestamp", 0)) >= week_ago)
    todos_all = [td for th in threads.values() for td in (th.get("todos") or [])]
    todos_done = sum(1 for td in todos_all if td.get("done"))
    decks = st.session_state.get("vesper_flashcards", [])
    cards_all = [c for d in decks for c in d.get("cards", [])]
    cards_ok = sum(1 for c in cards_all if c.get("mastered"))

    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Správy (7d)", str(recent_msgs))
    d2.metric("Úlohy splnené", f"{todos_done}/{len(todos_all)}")
    d3.metric("Kartičky zvládnuté", f"{cards_ok}/{len(cards_all)}")
    d4.metric("Odhad úspory času", f"~{round(recent_msgs * 0.12, 1)} h")

    if st.button(t["dig_run"], type="primary", key="btn_dig_run"):
        keys = get_all_gemini_api_keys()
        if keys:
            lang_name = get_language_name(locale)
            topics = [str(th.get("title") or "") for th in list(threads.values())[:12]]
            res = _pl_run_text(keys, f"Write an encouraging Weekly Executive Productivity Digest in {lang_name} based on these stats: msgs_7d={recent_msgs}, todos={todos_done}/{len(todos_all)}, flashcards={cards_ok}/{len(cards_all)}, active topics={topics}. Give 3 actionable priorities for next week.")
            if res.get("ok"):
                st.session_state["vesper_digest_res"] = res["text"]
    if st.session_state.get("vesper_digest_res"):
        st.markdown(st.session_state["vesper_digest_res"])


def _render_pl_tab_roleplay(t: Dict[str, str], locale: str) -> None:
    scen = st.selectbox("Scenár / Scenario", ["Vyjednávanie vyššieho platu", "Nespokojný kľúčový klient", "Predajný B2B hovor", "Obhajoba projektu pred vedením"], key="rp_scen_sel")
    diff = st.selectbox("Náročnosť súpera", ["Stredná", "Tvrdá / Skeptická", "Priateľská"], key="rp_diff_sel")
    rp_hist = st.session_state.setdefault("vesper_roleplay_hist", [])
    if st.button("🔄 Nová simulácia", key="btn_rp_reset"):
        st.session_state["vesper_roleplay_hist"] = []
        st.rerun()
    for turn in rp_hist:
        st.markdown(f"**Ty:** {html_lib.escape(turn['user'])}")
        st.info(turn["ai"])
    u_say = st.text_input("Tvoja reakcia v rozhovore", placeholder="Dobrý deň, rád by som prediskutoval...", key="rp_user_inp")
    if st.button(t["rp_run"], type="primary", key="btn_rp_send") and u_say.strip():
        keys = get_all_gemini_api_keys()
        if keys:
            lang_name = get_language_name(locale)
            hist_txt = "\n".join(f"User: {h['user']}\nOpponent: {h['ai']}" for h in rp_hist[-4:])
            prompt = (
                f"You are roleplaying '{scen}' (difficulty: {diff}) in {lang_name}. Respond naturally in character in 2-4 sentences, "
                f"then add a concise line `📊 Score: X/10 — Coaching tip: ...`.\n\nHistory:\n{hist_txt}\n\nUser now says:\n{u_say}"
            )
            with st.spinner("Roleplay..."):
                res = _pl_run_text(keys, prompt)
            if res.get("ok"):
                rp_hist.append({"user": u_say.strip(), "ai": res["text"]})
                st.rerun()


def _render_pl_tab_snapshot(t: Dict[str, str], locale: str) -> None:
    threads = st.session_state.get("vesper_threads", {})
    tids = list(threads.keys())
    if tids:
        picked_tid = st.selectbox("Vyber konverzáciu na zdieľanie", options=tids, format_func=lambda k: f"{threads[k].get('title', k)} ({len(threads[k].get('messages', []))} msgs)", key="snap_tid_sel")
        snap_html = _export_thread_html_snapshot(threads[picked_tid], st.session_state.get("vesper_brand_kit"))
        st.download_button(t["snap_dl"], data=snap_html, file_name="vesper_shared_snapshot.html", mime="text/html", type="primary", use_container_width=True, key="dl_pl_snap_html")
        with st.expander("Náhľad HTML stránky", expanded=False):
            components.html(snap_html, height=400, scrolling=True)


def _render_pl_tab_podcast(t: Dict[str, str], locale: str) -> None:
    st.caption("Z PDF, článku alebo poznámok vytvorí 2-hlasovú audio epizódu (Moderátor + Expert) so stiahnutím .wav.")
    pod_up = st.file_uploader("Dokument / PDF / TXT (voliteľné)", type=["pdf", "docx", "txt", "md"], key="pod_up_file")
    if pod_up is not None:
        raw_p = pod_up.getvalue()
        h_p = hashlib.sha256(raw_p).hexdigest()
        if h_p != st.session_state.get("vesper_pod_hash"):
            st.session_state["vesper_pod_hash"] = h_p
            st.session_state["pod_src_ta"] = _extract_document_text_for_tool(pod_up)
    pod_src = st.text_area("Téma, článok alebo URL na spracovanie", height=130, key="pod_src_ta")
    pc1, pc2 = st.columns(2)
    with pc1:
        pod_style = st.selectbox("Štýl relácie", options=["Deep Dive", "Ranný prehľad", "Debata pro/proti", "Študijné opakovanie"], key="pod_style_sel")
    with pc2:
        pod_voice_a = st.selectbox("Hlas A / B", options=["Zephyr + Puck", "Aoede + Charon", "Kore + Fenrir"], key="pod_voices_sel")
    if st.button(t["pod_run"], type="primary", key="btn_pod_run") and pod_src.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            url_ctx, _, _ = enrich_prompt_with_urls(pod_src)
            full_src = f"{pod_src[:14000]}\n\n{url_ctx}".strip()
            prompt = (
                f"Write a natural 8-turn 2-speaker podcast script ({pod_style}) in {lang_name} about:\n{full_src}\n\n"
                f"Return ONLY valid JSON: {{\"title\":\"...\",\"turns\":[{{\"speaker\":\"Host\",\"text\":\"...\"}},{{\"speaker\":\"Expert\",\"text\":\"...\"}}]}}. "
                f"Keep each turn 1-3 crisp spoken sentences without stage directions."
            )
            with st.spinner("Writing script & synthesizing voices..."):
                res = _pl_run_text(keys, prompt, persona="writer")
            if res.get("ok"):
                parsed = _parse_json_from_llm(res["text"])
                turns = parsed.get("turns") if isinstance(parsed, dict) and isinstance(parsed.get("turns"), list) else []
                if turns:
                    va, vb = [v.strip() for v in pod_voice_a.split("+")]
                    wav_bytes = _generate_podcast_audio_wav(keys, turns, voice_a=va, voice_b=vb)
                    st.session_state["vesper_podcast_out"] = {"title": parsed.get("title", "Vesper Podcast"), "turns": turns, "wav": wav_bytes}
                else:
                    st.session_state["vesper_podcast_out"] = {"title": "Vesper Podcast", "turns": [{"speaker": "Host", "text": res["text"]}], "wav": None}
            else:
                st.error(res.get("error", "Error"))
    pod_out = st.session_state.get("vesper_podcast_out")
    if isinstance(pod_out, dict):
        st.markdown(f"### 🎙️ {pod_out.get('title', 'Vesper Podcast')}")
        if pod_out.get("wav"):
            st.audio(pod_out["wav"], format="audio/wav")
            st.download_button("⬇️ Stiahnuť Podcast (.wav)", data=pod_out["wav"], file_name="vesper_podcast.wav", mime="audio/wav", use_container_width=True, key="dl_pod_wav")
        else:
            st.info("Scenár je hotový nižšie (syntéza hlasu nevrátila WAV — skontrolujte TTS kvótu alebo skúste kratší text).")
        for tr in pod_out.get("turns") or []:
            st.markdown(f"**{html_lib.escape(str(tr.get('speaker', 'Host')))}:** {html_lib.escape(str(tr.get('text', '')))}")


def _render_pl_tab_scam(t: Dict[str, str], locale: str) -> None:
    st.caption("Vložte podozrivú SMS, e-mail, odkaz alebo nahrajte screenshot — Vesper vypočíta skóre rizika a odhalí triky.")
    sc_img = st.file_uploader("Screenshot podozrivej správy (voliteľné)", type=["png", "jpg", "jpeg", "webp"], key="scam_img_up")
    sc_txt = st.text_area("Text SMS / e-mailu / URL adresy", height=130, key="scam_inp_ta")
    if st.button(t["scam_run"], type="primary", key="btn_scam_run") and (sc_txt.strip() or sc_img is not None):
        heur = _inspect_scam_heuristics(sc_txt)
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"You are a cybersecurity phishing & scam analyst. Respond exclusively in {lang_name}.\n"
                f"Heuristic pre-scan flags: {heur['flags']} (base heuristic score {heur['heuristic_score']}/100).\n"
                f"Provide:\n1. **Risk Score (0-100%)** and Verdict (Safe / Suspicious / High-Risk Scam).\n"
                f"2. **Manipulative Tactics & Technical Red Flags** (spoofed domain, urgency, credential bait).\n"
                f"3. **Immediate Safe Steps** (what to do / NOT click).\n\nMessage:\n{sc_txt[:10000]}"
            )
            with st.spinner("Analyzing threat indicators..."):
                res = _pl_run_text(
                    keys,
                    prompt,
                    persona="analyst",
                    img_bytes=sc_img.getvalue() if sc_img is not None else None,
                    img_mime=(sc_img.type or "image/png") if sc_img is not None else None,
                )
            if res.get("ok"):
                st.session_state["vesper_scam_out"] = {"heur": heur, "text": res["text"]}
            else:
                st.error(res.get("error", "Error"))
    sc_out = st.session_state.get("vesper_scam_out")
    if isinstance(sc_out, dict):
        heur_d = sc_out.get("heur", {})
        if heur_d.get("flags"):
            st.warning("⚠️ Technical triggers: " + " · ".join(heur_d["flags"]))
        st.markdown(sc_out.get("text", ""))


def _render_pl_tab_shop(t: Dict[str, str], locale: str) -> None:
    st.caption("Vložte odkazy alebo názvy 2–5 produktov — AI porovná parametre, skryté nevýhody a vyberie jasného víťaza.")
    sh_items = st.text_area("Produkty / URL odkazy (po riadkoch)", height=130, placeholder="1. iPhone 16 Pro\n2. Samsung S25 Ultra\n3. Pixel 10 Pro", key="shop_items_ta")
    sh_c1, sh_c2 = st.columns(2)
    with sh_c1:
        sh_prio = st.text_input("Priorita (napr. kamera, batéria, pomer cena/výkon)", value="Pomer cena/výkon a spoľahlivosť", key="shop_prio_inp")
    with sh_c2:
        sh_web = st.checkbox("Overiť aktuálne ceny cez Google Search", value=True, key="shop_web_chk")
    if st.button(t["shop_run"], type="primary", key="btn_shop_run") and sh_items.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            url_ctx, _, _ = enrich_prompt_with_urls(sh_items)
            lang_name = get_language_name(locale)
            prompt = (
                f"Compare these products objectively in {lang_name} prioritizing '{sh_prio}':\n{sh_items}\n\n{url_ctx}\n\n"
                f"Output:\n1. Markdown pipe table (`| Product | Price Est. | Key Strengths | Hidden Weaknesses | Score /10 |`).\n"
                f"2. **🏆 Overall Winner** & **💰 Best Value Pick** with clear reasoning."
            )
            with st.spinner("Comparing products..."):
                res = _pl_run_text(keys, prompt, web=sh_web, persona="analyst")
            if res.get("ok"):
                st.session_state["vesper_shop_out"] = res["text"]
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_shop_out"):
        st.markdown(st.session_state["vesper_shop_out"])


def _render_pl_tab_legal(t: Dict[str, str], locale: str) -> None:
    st.caption("Sprievodca pre NDA, Zmluvu o dielo, Nájomnú zmluvu či GDPR pre e-shop s exportom do .docx a .pdf.")
    lc1, lc2, lc3 = st.columns(3)
    with lc1:
        leg_type = st.selectbox("Typ dokumentu", options=["NDA (Mlčanlivosť)", "Zmluva o dielo", "Nájomná zmluva", "GDPR & Cookies pre web", "VOP (Obchodné podmienky)"], key="leg_type_sel")
    with lc2:
        leg_jur = st.selectbox("Právny poriadok", options=["Slovensko (SK)", "Česko (CZ)", "EU / General"], key="leg_jur_sel")
    with lc3:
        leg_val = st.text_input("Odmena / Cena / Doba", value="12 mesiacov / 1 500 EUR", key="leg_val_inp")
    lp1, lp2 = st.columns(2)
    with lp1:
        leg_a = st.text_area("Strana A (Poskytovateľ / Prenajímateľ)", height=70, value="Moja firma s.r.o., IČO: ...", key="leg_a_ta")
    with lp2:
        leg_b = st.text_area("Strana B (Klient / Nájomca)", height=70, value="Klient a.s., IČO: ...", key="leg_b_ta")
    leg_notes = st.text_input("Špeciálne požiadavky (zmluvné pokuty, splatnosť, licencia)", key="leg_notes_inp")
    if st.button(t["leg_run"], type="primary", key="btn_leg_run"):
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Draft a complete, well-structured '{leg_type}' under jurisdiction '{leg_jur}' in {lang_name}.\n"
                f"Party A: {leg_a}\nParty B: {leg_b}\nCommercial terms: {leg_val}\nCustom clauses: {leg_notes or 'Standard protective clauses'}\n"
                f"Use clean numbered legal articles in Markdown and add a short bracketed `[POZNÁMKA PRE PRÁVNIKA]` checklist at the end."
            )
            with st.spinner("Drafting legal document..."):
                res = _pl_run_text(keys, prompt, persona="writer")
            if res.get("ok"):
                st.session_state["vesper_legal_out"] = res["text"]
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_legal_out"):
        leg_md = st.session_state["vesper_legal_out"]
        st.markdown(leg_md)
        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button("⬇️ Stiahnuť (.docx)", data=_markdown_to_docx_bytes(leg_type, leg_md), file_name="vesper_contract.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", use_container_width=True, key="dl_leg_docx")
        with dl2:
            v_th = {"title": leg_type, "messages": [{"role": "assistant", "content": leg_md, "timestamp": time.time()}]}
            st.download_button("⬇️ Stiahnuť (.pdf)", data=export_thread_pdf(v_th), file_name="vesper_contract.pdf", mime="application/pdf", use_container_width=True, key="dl_leg_pdf")


def _render_pl_tab_langsim(t: Dict[str, str], locale: str) -> None:
    st.caption("Trénujte cudzí jazyk v reálnych situáciách — AI odpovedá v cieľovom jazyku a hneď opraví gramatiku.")
    ls1, ls2, ls3 = st.columns(3)
    with ls1:
        ls_lang = st.selectbox("Cieľový jazyk", options=["English", "Deutsch", "Español", "Français", "Italiano", "Polski"], key="ls_lang_sel")
    with ls2:
        ls_lvl = st.selectbox("Úroveň", options=["A2 (Začiatočník)", "B1/B2 (Stredná)", "C1 (Pokročilý)"], key="ls_lvl_sel")
    with ls3:
        ls_scen = st.selectbox("Scénka", options=["Kaviareň & Reštaurácia", "Pracovný pohovor", "Letisko & Hotel", "Obchodné stretnutie", "U lekára"], key="ls_scen_sel")
    ls_hist = st.session_state.setdefault("vesper_langsim_history", [])
    if st.button("🔄 Resetovať rozhovor", key="btn_ls_reset"):
        st.session_state["vesper_langsim_history"] = []
        st.session_state.pop("vesper_langsim_wav", None)
        st.rerun()
    for h_i, turn in enumerate(ls_hist[-8:]):
        st.markdown(f"**You:** {html_lib.escape(turn['user'])}")
        st.info(turn["ai"])
    ls_inp = st.text_input(f"Napíšte svoju vetu v jazyku ({ls_lang})", placeholder="Hello, could I have a table for two?", key="ls_user_inp")
    if st.button(t["ls_run"], type="primary", key="btn_ls_run") and ls_inp.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            hist_s = "\n".join(f"User: {h['user']}\nTutor: {h['ai']}" for h in ls_hist[-4:])
            prompt = (
                f"Act as a native {ls_lang} conversation partner in scenario '{ls_scen}' at CEFR level {ls_lvl}.\n"
                f"1. Reply naturally in {ls_lang} (2-3 sentences + a follow-up question).\n"
                f"2. Below `---`, add `✏️ Feedback ({get_language_name(locale)})`: gently fix any grammar/vocabulary mistakes in the user's sentence and give 1 more natural native phrase.\n\n"
                f"History:\n{hist_s}\nUser says: {ls_inp}"
            )
            with st.spinner("Tutor replying..."):
                res = _pl_run_text(keys, prompt, persona="writer")
            if res.get("ok"):
                ls_hist.append({"user": ls_inp.strip(), "ai": res["text"]})
                main_reply = res["text"].split("---")[0].strip()
                wav_ls = synthesize_reply_tts_across_keys(keys, main_reply[:500], "Zephyr")
                if wav_ls:
                    st.session_state["vesper_langsim_wav"] = wav_ls
                st.rerun()
    if st.session_state.get("vesper_langsim_wav"):
        st.audio(st.session_state["vesper_langsim_wav"], format="audio/wav")


def _render_pl_tab_markets(t: Dict[str, str], locale: str) -> None:
    st.caption("Aktuálne kurzy mien a kryptomien + rýchly prevodník a AI vyhodnotenie rizika vášho portfólia.")
    if st.button("🔄 Načítať aktuálne kurzy teraz", key="btn_mkt_refresh") or "vesper_markets_data" not in st.session_state:
        st.session_state["vesper_markets_data"] = _fetch_live_fx_crypto()
    mkt = st.session_state["vesper_markets_data"]
    fx = mkt.get("fx", {"EUR": 1.0})
    cr = mkt.get("crypto_eur", {"BTC": 88500.0})
    st.caption(f"{'🟢 Live API' if mkt.get('live') else '🟡 Cached'} · {mkt.get('updated', '')}")
    mk1, mk2, mk3, mk4 = st.columns(4)
    with mk1:
        st.metric("EUR → USD", f"{fx.get('USD', 1.08):.4f}")
    with mk2:
        st.metric("EUR → CZK", f"{fx.get('CZK', 25.1):.2f}")
    with mk3:
        st.metric("BTC / EUR", f"{cr.get('BTC', 0):,.0f} €")
    with mk4:
        st.metric("ETH / EUR", f"{cr.get('ETH', 0):,.0f} €")
    cv1, cv2, cv3 = st.columns(3)
    with cv1:
        amt = st.number_input("Suma", min_value=0.0, value=1000.0, step=50.0, key="mkt_amt_num")
    with cv2:
        c_from = st.selectbox("Z meny", options=list(fx.keys()), index=0, key="mkt_from_sel")
    with cv3:
        c_to = st.selectbox("Do meny", options=list(fx.keys()), index=min(1, len(fx) - 1), key="mkt_to_sel")
    conv_val = (amt / max(1e-9, fx.get(c_from, 1.0))) * fx.get(c_to, 1.0)
    st.success(f"**{amt:,.2f} {c_from} = {conv_val:,.2f} {c_to}**")
    port_txt = st.text_area("Vaše portfólio (ETF, akcie, krypto, hotovosť) na AI posúdenie", height=95, placeholder="60% VWCE ETF, 20% hotovosť EUR, 10% BTC, 10% Zlato", key="mkt_port_ta")
    if st.button(t["mkt_run"], type="primary", key="btn_mkt_run") and port_txt.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            prompt = (
                f"Evaluate this portfolio in {get_language_name(locale)} using current FX (EUR/USD={fx.get('USD')}, BTC={cr.get('BTC')} EUR):\n{port_txt}\n"
                f"Assess currency exposure, concentration risk, inflation protection, and 3 practical diversification tweaks (educational, not financial advice)."
            )
            with st.spinner("Analyzing portfolio..."):
                res = _pl_run_text(keys, prompt, persona="analyst")
            if res.get("ok"):
                st.session_state["vesper_markets_ai"] = res["text"]
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_markets_ai"):
        st.markdown(st.session_state["vesper_markets_ai"])


def _render_pl_tab_tax2026(t: Dict[str, str], locale: str) -> None:
    st.caption("Orientačný prepočet čistého príjmu 2026: Zamestnanec (TPP) vs. Živnosť vs. 1-osobová s.r.o.")
    tc1, tc2, tc3, tc4 = st.columns(4)
    with tc1:
        tx_rev = st.number_input("Mesačná fakturácia / rozpočet", min_value=500.0, value=3500.0, step=100.0, key="tx_rev_num")
    with tc2:
        tx_cost = st.number_input("Reálne mesačné náklady", min_value=0.0, value=250.0, step=50.0, key="tx_cost_num")
    with tc3:
        tx_ctry = st.selectbox("Krajina", options=["SK", "CZ"], key="tx_ctry_sel")
    with tc4:
        tx_dep = st.number_input("Počet detí (bonus)", min_value=0, max_value=8, value=0, step=1, key="tx_dep_num")
    tx_pausal = st.checkbox("Pri živnosti použiť 60 % paušálne výdavky", value=True, key="tx_pausal_chk")
    calc = _compute_tax_comparison_2026(tx_rev, tx_cost, country=tx_ctry, dependents=int(tx_dep), pausal_mode=tx_pausal)
    k1, k2, k3 = st.columns(3)
    with k1:
        st.metric("TPP čistý / mes.", f"{calc['tpp_net']:,.2f}")
    with k2:
        st.metric("Živnosť čistý / mes.", f"{calc['szco_net']:,.2f}")
    with k3:
        st.metric("s.r.o. čistý / mes.", f"{calc['sro_net']:,.2f}")
    st.info(f"🏆 Najvyšší čistý príjem v tomto scenári: **{calc['best_mode']}**")
    components.html(build_csv_chart_html(calc["chart_labels"], calc["chart_vals"], "bar", "Net Monthly", "dark"), height=280)
    if HAS_PANDAS and pd is not None:
        st.dataframe(pd.DataFrame(calc["table"]), use_container_width=True, hide_index=True)
    if st.button(t["tax_run"], type="primary", key="btn_tax_run"):
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            prompt = (
                f"In {get_language_name(locale)}, explain the pros, cons, social security/pension impact, VAT thresholds, "
                f"and practical optimization tips for {tx_ctry} 2026 given: Monthly billing={tx_rev}, Costs={tx_cost}, "
                f"TPP Net={calc['tpp_net']}, SZČO Net={calc['szco_net']}, s.r.o. Net={calc['sro_net']}."
            )
            with st.spinner("Generating tax tips..."):
                res = _pl_run_text(keys, prompt, persona="analyst")
            if res.get("ok"):
                st.session_state["vesper_tax_ai"] = res["text"]
    if st.session_state.get("vesper_tax_ai"):
        st.markdown(st.session_state["vesper_tax_ai"])


def _render_pl_tab_academic(t: Dict[str, str], locale: str) -> None:
    st.caption("Nahrajte diplomovku, štúdiu alebo PDF — Vesper cituje presné čísla strán [Page N] a pripraví bibliografiu (APA / ISO 690 / BibTeX).")
    ac_up = st.file_uploader("Akademické PDF", type=["pdf"], key="aca_pdf_up")
    if ac_up is not None:
        raw_ac = ac_up.getvalue()
        h_ac = hashlib.sha256(raw_ac).hexdigest()
        if h_ac != st.session_state.get("vesper_aca_hash"):
            st.session_state["vesper_aca_hash"] = h_ac
            st.session_state["vesper_aca_bytes"] = raw_ac
            extracted_pages = _extract_pdf_pages_numbered(raw_ac)
            st.session_state["aca_pages_txt"] = extracted_pages
    ac_src = st.text_area("Extrahovaný text po stranách [Page N] alebo vložte citované zdroje / DOI", height=130, key="aca_pages_txt")
    ac1, ac2 = st.columns([2, 1])
    with ac1:
        ac_q = st.text_input("Výskumná otázka alebo požiadavka", value="Zhrň hlavnú hypotézu, metodiku a kľúčové zistenia s presným číslom strany.", key="aca_q_inp")
    with ac2:
        ac_cit = st.selectbox("Štýl citácie", options=["ISO 690", "APA 7", "BibTeX", "IEEE"], key="aca_cit_sel")
    if st.button(t["aca_run"], type="primary", key="btn_aca_run") and (ac_src.strip() or st.session_state.get("vesper_aca_bytes")):
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"You are an academic research assistant. Answer in {lang_name}.\n"
                f"Question: {ac_q}\nALWAYS cite exact page markers `[str. X]` / `[Page X]` when referencing claims.\n"
                f"At the end, generate a formatted **Bibliography ({ac_cit})** section.\n\nDocument text:\n{ac_src[:22000]}"
            )
            pdf_raw = st.session_state.get("vesper_aca_bytes") if not ac_src.strip() else None
            with st.spinner("Analyzing academic document..."):
                res = _pl_run_text(keys, prompt, persona="analyst", pdf_bytes=pdf_raw)
            if res.get("ok"):
                st.session_state["vesper_aca_out"] = res["text"]
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_aca_out"):
        st.markdown(st.session_state["vesper_aca_out"])


def _render_pl_tab_moodboard(t: Dict[str, str], locale: str) -> None:
    st.caption("Vygeneruje 2 až 4 vizuálne koncepty (logo, obal, plagát, UI moodboard) vo farbách Brand Kitu naraz.")
    mb_brief = st.text_area("Čo chcete navrhnúť (logo, obal produktu, plagát, kampaň)?", height=100, key="mb_brief_ta")
    mc1, mc2 = st.columns(2)
    with mc1:
        mb_style = st.selectbox("Vizuálny smer", options=["Minimalist & Swiss", "Luxury Editorial", "Bold 3D & Neon", "Organic Eco Craft"], key="mb_style_sel")
    with mc2:
        mb_cnt = st.slider("Počet variantov", min_value=2, max_value=4, value=3, key="mb_cnt_sl")
    if st.button(t["mb_run"], type="primary", key="btn_mb_run") and mb_brief.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            brand_ctx = build_brand_kit_context()
            angles = ["clean geometric composition", "bold typographic poster focus", "editorial lifestyle presentation", "modern isometric studio angle"]
            results_mb: List[Dict[str, Any]] = []
            with st.spinner(f"Generating {mb_cnt} visual concepts..."):
                for i in range(mb_cnt):
                    p_var = f"{mb_brief.strip()}. Style: {mb_style}, {angles[i % len(angles)]}. {brand_ctx}".strip()
                    img_res = generate_or_edit_vesper_image(api_keys=keys, prompt=p_var, locale=locale)
                    if img_res.get("ok") and img_res.get("image_bytes"):
                        results_mb.append({"idx": i + 1, "angle": angles[i % len(angles)], "bytes": img_res["image_bytes"], "mime": img_res.get("image_mime", "image/png")})
            if results_mb:
                st.session_state["vesper_moodboard_items"] = results_mb
            else:
                st.error("Nepodarilo sa vygenerovať koncepty — overte kľúč a kvótu pre generovanie obrázkov.")
    mb_items = st.session_state.get("vesper_moodboard_items") or []
    if mb_items:
        mb_cols = st.columns(len(mb_items))
        for i_m, m_it in enumerate(mb_items):
            with mb_cols[i_m]:
                st.image(m_it["bytes"], use_container_width=True)
                st.caption(f"#{m_it['idx']} · {m_it['angle']}")
                st.download_button(f"⬇️ PNG #{m_it['idx']}", data=m_it["bytes"], file_name=f"vesper_concept_{m_it['idx']}.png", mime=m_it["mime"], use_container_width=True, key=f"dl_mb_png_{i_m}")
        st.download_button("📦 Stiahnuť všetky koncepty (.zip)", data=_export_moodboard_zip_bytes(mb_items), file_name="vesper_moodboard.zip", mime="application/zip", use_container_width=True, key="dl_mb_zip")


def _render_pl_tab_games(t: Dict[str, str], locale: str) -> None:
    st.caption("Okamžite vytvorí hrateľnú HTML5 mini-hru alebo Kahoot-štýl kvíz s bodovaním priamo v okne.")
    gm1, gm2 = st.columns(2)
    with gm1:
        gm_mode = st.selectbox("Typ hry", options=["Interaktívny Kvíz (Kahoot štýl)", "Pexeso / Pamäťová hra", "Arkádová mini-hra (Canvas)", "Kartičková slovná hra"], key="gam_mode_sel")
    with gm2:
        gm_aud = st.selectbox("Cieľovka", options=["Deti / Škola", "Dospelí / Teambuilding", "Jazykové precvičovanie"], key="gam_aud_sel")
    gm_topic = st.text_input("Téma a pravidlá hry", placeholder="Slnečná sústava (8 otázok) alebo Anglické nepravidelné slovesá", key="gam_topic_inp")
    if st.button(t["gam_run"], type="primary", key="btn_gam_run") and gm_topic.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Create a complete, polished, self-contained single-file HTML5/CSS/JS '{gm_mode}' for '{gm_aud}' in {lang_name} on topic:\n{gm_topic}\n"
                f"Include score tracking, restart button, dark neon-teal aesthetic (#0B0D10 background, #2DD4BF accent), responsive layout, zero external CDN dependencies. "
                f"Return ONLY raw HTML inside a ```html ... ``` code block."
            )
            with st.spinner("Building playable HTML5 game..."):
                res = _pl_run_text(keys, prompt, persona="ui")
            if res.get("ok"):
                arts = extract_artifacts_from_text(res["text"])
                code_html = arts[0]["code"] if arts else res["text"]
                st.session_state["vesper_game_html"] = code_html
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_game_html"):
        g_html = st.session_state["vesper_game_html"]
        components.html(build_sandbox_html("html", g_html, "dark"), height=520, scrolling=True)
        st.download_button("⬇️ Stiahnuť hru (.html)", data=g_html, file_name="vesper_game.html", mime="text/html", use_container_width=True, key="dl_game_html")


def _render_pl_tab_coldseq(t: Dict[str, str], locale: str) -> None:
    st.caption("Pripraví kompletnú 4-krokovú B2B/B2C oslovovaciu kampaň (úvod, follow-up, námietka, posledný dotyk).")
    cs1, cs2 = st.columns(2)
    with cs1:
        cs_offer = st.text_area("Vaša ponuka / produkt", height=100, key="csq_offer_ta")
    with cs2:
        cs_icp = st.text_area("Cieľový klient a jeho problém", height=100, key="csq_icp_ta")
    cs_tone = st.selectbox("Tón komunikácie", options=["Krátky a vecný (Exec)", "Priateľský a osobný", "Konzultatívny B2B"], key="csq_tone_sel")
    if st.button(t["csq_run"], type="primary", key="btn_csq_run") and cs_offer.strip() and cs_icp.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"Write a high-converting 4-step Cold-Email & CRM Follow-up Sequence in {lang_name} (tone: {cs_tone}).\n"
                f"Offer: {cs_offer}\nTarget ICP & Pain Point: {cs_icp}\n\n"
                f"For each step (Day 1 Hook, Day 4 Value Follow-up, Day 9 Objection Handler, Day 14 Polite Break-up) provide:\n"
                f"- 2 A/B Subject lines\n- Concise body (<120 words) with `[FirstName]`/`[Company]` placeholders\n- Clear low-friction CTA."
            )
            with st.spinner("Writing 4-step campaign..."):
                res = _pl_run_text(keys, prompt, persona="writer")
            if res.get("ok"):
                st.session_state["vesper_coldseq_out"] = res["text"]
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_coldseq_out"):
        cs_md = st.session_state["vesper_coldseq_out"]
        st.markdown(cs_md)
        st.download_button("⬇️ Stiahnuť kampaň (.docx)", data=_markdown_to_docx_bytes("Cold-Email Sequence", cs_md), file_name="vesper_cold_sequence.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", use_container_width=True, key="dl_csq_docx")


def _render_pl_tab_vidgen(t: Dict[str, str], locale: str) -> None:
    st.caption("Vytvorí reálne MP4 video (Omni Flash / Veo pre platený API kľúč) alebo plynulú HTML5 animovanú scénu s exportom do .webm zdarma.")
    vc1, vc2, vc3, vc4 = st.columns([1.8, 1.0, 0.9, 0.9])
    with vc1:
        vg_engine = st.selectbox(
            "Video Engine",
            options=[
                "✨ Animovaná HTML5 Scéna + WebM (Zdarma)",
                "🎥 AI MP4 Video (Omni Flash / Veo — platený kľúč)",
            ],
            key="vidgen_engine_sel",
        )
    with vc2:
        vg_ratio = st.selectbox("Pomer strán", options=["16:9", "9:16"], key="vidgen_ratio_sel")
    with vc3:
        vg_dur = st.slider("Dĺžka (s)", min_value=4, max_value=15, value=8, key="vidgen_dur_sl")
    with vc4:
        vg_res = st.selectbox("Rozlíšenie", options=["720p", "1080p", "360p"], key="vidgen_res_sel")
    vg_img = st.file_uploader("Úvodný obrázok na rozpohybovanie (voliteľné)", type=["png", "jpg", "jpeg", "webp"], key="vidgen_ref_img")
    vg_prompt = st.text_area("Popíš scénu, pohyb kamery a dej videa", height=110, placeholder="Záber dronom ponad zasnežené Tatry pri východe slnka, jemná hmla v údolí, filmové farby...", key="vidgen_prompt_ta")
    if st.button(t["vidgen_run"], type="primary", key="btn_vidgen_run") and vg_prompt.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        elif "MP4" in vg_engine:
            with st.spinner("Generujem AI MP4 video (môže trvať 30–120s)..."):
                v_res = generate_vesper_video(
                    api_keys=keys,
                    prompt=vg_prompt.strip(),
                    source_image_bytes=vg_img.getvalue() if vg_img is not None else None,
                    source_image_mime=(vg_img.type or "image/png") if vg_img is not None else None,
                    aspect_ratio=vg_ratio,
                    duration_sec=int(vg_dur),
                    resolution=vg_res,
                    locale=locale,
                )
            if v_res.get("ok") and v_res.get("video_bytes"):
                st.session_state["vesper_vidgen_mp4"] = {
                    "bytes": v_res["video_bytes"],
                    "mime": v_res.get("video_mime", "video/mp4"),
                    "model": v_res.get("model", "gemini-omni-1.2-flash"),
                }
                st.session_state.pop("vesper_vidgen_html", None)
            else:
                st.error(v_res.get("error", "Video error"))
                if v_res.get("needs_paid_key"):
                    st.info("Pre priame MP4 cez Gemini Omni Flash / Veo je potrebný API kľúč so zapnutým billingom. Zatiaľ môžeš hneď použiť režim **Animovaná HTML5 Scéna + WebM (Zdarma)**.")
        else:
            with st.spinner("Vytváram animovanú HTML5 scénu a storyboard..."):
                h_res = generate_vesper_animated_video_html(
                    api_keys=keys,
                    prompt=vg_prompt.strip(),
                    aspect_ratio=vg_ratio,
                    duration_sec=int(vg_dur),
                    locale=locale,
                )
            if h_res.get("ok") and h_res.get("html"):
                st.session_state["vesper_vidgen_html"] = {"html": h_res["html"], "ratio": vg_ratio}
                st.session_state.pop("vesper_vidgen_mp4", None)
            else:
                st.error(h_res.get("error", "Video error"))

    mp4_out = st.session_state.get("vesper_vidgen_mp4")
    if isinstance(mp4_out, dict) and mp4_out.get("bytes"):
        if hasattr(st, "video"):
            st.video(mp4_out["bytes"])
        st.download_button(
            t["vidgen_dl"],
            data=mp4_out["bytes"],
            file_name="vesper_video.mp4",
            mime=mp4_out.get("mime", "video/mp4"),
            use_container_width=True,
            key="dl_pl_vidgen_mp4",
        )
    html_out = st.session_state.get("vesper_vidgen_html")
    if isinstance(html_out, dict) and html_out.get("html"):
        h_px = 620 if html_out.get("ratio") == "9:16" else 520
        components.html(html_out["html"], height=h_px, scrolling=False)
        st.download_button(
            "⬇️ Stiahnuť interaktívny video prehrávač (.html)",
            data=html_out["html"],
            file_name="vesper_motion_video.html",
            mime="text/html",
            use_container_width=True,
            key="dl_pl_vidgen_html",
        )


def _render_pl_tab_clipsolve(t: Dict[str, str], locale: str) -> None:
    st.caption("Vlož screenshot z Windows/Mac cez Ctrl+V, pretiahni ho alebo nahraj súbor — Vesper vyrieši rovnicu, opraví chybu v kóde či prepíše tabuľku.")
    c_nonce = int(st.session_state.get("vesper_clip_bridge_nonce", 0))
    with st.container():
        st.markdown("<span class='vesper-clip-bridge-hook' style='display:none;'></span>", unsafe_allow_html=True)
        clip_raw = st.text_area(
            "__vesper_clip_bridge__",
            value="",
            key=f"vesper_clip_bridge_ta_{c_nonce}",
            label_visibility="collapsed",
        )
        clip_apply = st.button("__VESPER_CLIP_APPLY__", key=f"vesper_clip_apply_btn_{c_nonce}")

    if clip_apply and (clip_raw or "").strip().startswith("data:image"):
        try:
            hdr, b64_part = clip_raw.strip().split(",", 1)
            mime_m = re.match(r"data:(image/[a-zA-Z0-9.+-]+);base64", hdr)
            c_mime = mime_m.group(1) if mime_m else "image/png"
            st.session_state["vesper_clipsolve_img"] = {
                "bytes": base64.b64decode(b64_part),
                "mime": c_mime,
                "name": "clipboard_paste.png",
            }
            st.session_state["vesper_clip_bridge_nonce"] = c_nonce + 1
            st.rerun()
        except Exception:
            pass

    components.html(_build_clipboard_paste_html(c_nonce, label=t["pl_tab_clipsolve"]), height=96)
    up_clip = st.file_uploader("Alebo vyber obrázok zo súboru (.png, .jpg, .webp)", type=["png", "jpg", "jpeg", "webp"], key="clip_file_up")
    if up_clip is not None:
        raw_cb = up_clip.getvalue()
        h_cb = hashlib.sha256(raw_cb).hexdigest()
        if h_cb != st.session_state.get("vesper_clip_last_hash"):
            st.session_state["vesper_clip_last_hash"] = h_cb
            st.session_state["vesper_clipsolve_img"] = {
                "bytes": raw_cb,
                "mime": up_clip.type or "image/png",
                "name": up_clip.name,
            }

    clip_state = st.session_state.get("vesper_clipsolve_img")
    if isinstance(clip_state, dict) and clip_state.get("bytes"):
        p_c1, p_c2 = st.columns([1.4, 2.0])
        with p_c1:
            st.image(clip_state["bytes"], caption=clip_state.get("name", "Screenshot"), use_container_width=True)
            if st.button("🗑️ Vymazať obrázok", key="btn_clip_clear", use_container_width=True):
                st.session_state.pop("vesper_clipsolve_img", None)
                st.session_state.pop("vesper_clipsolve_out", None)
                st.rerun()
        with p_c2:
            cs_mode = st.selectbox(
                "Čo mám so screenshotom urobiť?",
                options=[
                    "Automaticky rozpoznať & vyriešiť (Auto)",
                    "Matematika / Fyzika / Príklad krok za krokom",
                    "Opraviť chybu kódu / Stacktrace / Terminál",
                    "Prepis tabuľky alebo textu (OCR → Markdown)",
                    "Vysvetliť graf, schému alebo UI obrazovku",
                ],
                key="clip_mode_sel",
            )
            cs_q = st.text_input("Doplňujúca otázka (voliteľné)", placeholder="Napr. Vysvetli to jednoducho a uveď len finálny SQL dopyt", key="clip_q_inp")
            if st.button("✨ Analyzovať & Vyriešiť", type="primary", use_container_width=True, key="btn_clip_run"):
                keys = get_all_gemini_api_keys()
                if not keys:
                    render_missing_key_banner(locale, "")
                else:
                    lang_name = get_language_name(locale)
                    prompt = (
                        f"You are Vesper Vision Solver. Reply strictly in {lang_name} ({locale}).\n"
                        f"Mode: {cs_mode}\n"
                        f"Extra instruction: {cs_q.strip() or 'Solve thoroughly, clearly structured with step-by-step reasoning and crisp final answer.'}"
                    )
                    with st.spinner("Analyzujem obrázok zo schránky..."):
                        res = _pl_run_text(
                            keys,
                            prompt,
                            persona="analyst",
                            img_bytes=clip_state["bytes"],
                            img_mime=clip_state.get("mime", "image/png"),
                        )
                    if res.get("ok"):
                        st.session_state["vesper_clipsolve_out"] = res["text"]
                        record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="clipsolve")
                    else:
                        st.error(res.get("error", "Error"))

    if st.session_state.get("vesper_clipsolve_out"):
        out_txt = st.session_state["vesper_clipsolve_out"]
        st.markdown(out_txt)
        st.download_button("⬇️ Stiahnuť riešenie (.md)", data=out_txt, file_name="vesper_clipboard_solution.md", mime="text/markdown", key="dl_clip_md")


def _render_pl_tab_factcheck(t: Dict[str, str], locale: str) -> None:
    st.caption("Vlož tvrdenie, správu zo sociálnej siete alebo odkaz na článok — Vesper rozbije jednotlivé fakty a overí ich cez Google Search.")
    fc_inp = st.text_area("Tvrdenie, text správy alebo URL adresa na overenie", height=130, placeholder="Napr.: 'Od mája 2026 sa mení DPH na elektrinu na 5 %' alebo vlož URL článku...", key="fc_inp_ta")
    fc_c1, fc_c2 = st.columns([1.6, 1.0])
    with fc_c1:
        fc_depth = st.selectbox("Režim overenia", options=["Štandardné overenie (Verdikt + Zdroje)", "Prísny novinársky Fact-Check (Claim-by-Claim)"], key="fc_depth_sel")
    with fc_c2:
        fc_ctx = st.text_input("Kontext / Krajina (voliteľné)", value="SK / EU", key="fc_ctx_inp")
    if st.button("🔍 Overiť fakty cez Web", type="primary", key="btn_fc_run") and fc_inp.strip():
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            url_ctx, url_srcs, _ = enrich_prompt_with_urls(fc_inp)
            lang_name = get_language_name(locale)
            prompt = (
                f"Perform an objective {fc_depth} using live Google Search grounding. Respond exclusively in {lang_name} ({locale}). Region context: {fc_ctx}.\n"
                f"Structure your response strictly as:\n"
                f"1. **🛡️ Celkový Verdikt & Skóre dôveryhodnosti (0–100 %)** (Pravda / Prevažne pravda / Polopravda / Zavádzajúce / Nepravda / Neoveriteľné)\n"
                f"2. **📋 Rozbor tvrdení** as a clean Markdown table: `| Tvrdenie | Verdikt | Vysvetlenie & Overený fakt |`\n"
                f"3. **🔗 Použité overené zdroje** (titles & URLs found via search).\n\n"
                f"INPUT TO VERIFY:\n{fc_inp.strip()[:8000]}\n\n{url_ctx}"
            )
            with st.spinner("Overujem tvrdenia na webe..."):
                res = _pl_run_text(keys, prompt, web_search=True, persona="analyst", temperature=0.2)
            if res.get("ok"):
                st.session_state["vesper_factcheck_out"] = {"text": res["text"], "urls": url_srcs}
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="factcheck")
            else:
                st.error(res.get("error", "Error"))
    fc_out = st.session_state.get("vesper_factcheck_out")
    if isinstance(fc_out, dict) and fc_out.get("text"):
        st.markdown(fc_out["text"])
        st.download_button("⬇️ Stiahnuť Fact-Check report (.md)", data=fc_out["text"], file_name="vesper_factcheck.md", mime="text/markdown", key="dl_fc_md")


def _render_pl_tab_cvstudio(t: Dict[str, str], locale: str) -> None:
    st.caption("Vytvorí uhladené ATS životopis + cielený motivačný list na mieru pracovnej ponuke s priamym exportom do PDF a DOCX.")
    cv_up = st.file_uploader("Nahraj existujúce CV (.pdf, .docx, .txt — voliteľné)", type=["pdf", "docx", "txt", "md"], key="cvst_up_file")
    if cv_up is not None:
        raw_cv = cv_up.getvalue()
        h_cv = hashlib.sha256(raw_cv).hexdigest()
        if h_cv != st.session_state.get("vesper_cvst_hash"):
            st.session_state["vesper_cvst_hash"] = h_cv
            if cv_up.name.lower().endswith(".pdf"):
                st.session_state["cvst_exp_ta"] = _extract_pdf_pages_numbered(raw_cv) or ""
            else:
                st.session_state["cvst_exp_ta"] = _extract_document_text_for_tool(cv_up)

    cv1, cv2, cv3 = st.columns([1.2, 1.2, 1.0])
    with cv1:
        cv_name = st.text_input("Meno a priezvisko", value=st.session_state.vesper_prefs.get("user_name", ""), placeholder="Ing. Ján Novák", key="cvst_name_inp")
        cv_contact = st.text_input("Kontakt (e-mail · telefón · mesto / LinkedIn)", placeholder="jan@example.sk · +421 900... · Bratislava", key="cvst_contact_inp")
    with cv2:
        cv_role = st.text_input("Cieľová pozícia", value=st.session_state.vesper_prefs.get("user_role", ""), placeholder="Senior Product Manager / Python Developer", key="cvst_role_inp")
        cv_lang = st.selectbox("Jazyk výsledného CV a listu", options=["Slovenčina", "English", "Čeština", "Deutsch"], key="cvst_lang_sel")
    with cv3:
        cv_style = st.selectbox("Štýl štruktúry", options=["Moderný Exec (Impact metriky)", "Technický Senior (Stack & Projekty)", "Univerzálny ATS Clean"], key="cvst_style_sel")

    cv_exp = st.text_area("Tvoje skúsenosti, projekty, vzdelanie a zručnosti", height=130, placeholder="5 rokov praxe v B2B SaaS, Python, FastAPI, vedenie 4-členného tímu...", key="cvst_exp_ta")
    cv_job = st.text_area("Inzerát / Pracovná ponuka na prispôsobenie (voliteľné)", height=95, key="cvst_job_ta")

    if st.button("📄 Vygenerovať CV & Motivačný list", type="primary", key="btn_cvst_run") and (cv_exp.strip() or cv_up is not None):
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            prompt = (
                f"Create an ATS-optimized professional CV AND a tailored Cover Letter in {cv_lang} (style: {cv_style}).\n"
                f"Candidate: {cv_name or 'Candidate'} | Contact: {cv_contact or 'email / phone'} | Target Role: {cv_role or 'Specialist'}\n\n"
                f"BACKGROUND & EXPERIENCE:\n{cv_exp[:12000]}\n\n"
                f"TARGET JOB DESCRIPTION:\n{cv_job[:6000] or 'General target role optimization'}\n\n"
                f"Format cleanly in Markdown with two clear H1 sections separated by `===COVER_LETTER===`:\n"
                f"Part 1 (before `===COVER_LETTER===`): Full structured CV with Summary, Core Skills, Quantified Experience Bullets, Education.\n"
                f"Part 2 (after `===COVER_LETTER===`): Persuasive 3-paragraph Cover Letter + 3 likely interview questions with crisp answers."
            )
            with st.spinner("Pripravujem CV a motivačný list..."):
                res = _pl_run_text(keys, prompt, persona="writer", temperature=0.4)
            if res.get("ok"):
                parts = res["text"].split("===COVER_LETTER===")
                cv_md = parts[0].strip()
                cl_md = parts[1].strip() if len(parts) > 1 else ""
                st.session_state["vesper_cvstudio_out"] = {
                    "cv_md": cv_md,
                    "cl_md": cl_md,
                    "title": f"CV - {cv_name or cv_role or 'Candidate'}",
                }
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="cvstudio")
            else:
                st.error(res.get("error", "Error"))

    cv_out = st.session_state.get("vesper_cvstudio_out")
    if isinstance(cv_out, dict) and cv_out.get("cv_md"):
        t_cv, t_cl = st.tabs(["📄 Životopis (CV)", "✉️ Motivačný list & Pohovor"])
        with t_cv:
            st.markdown(cv_out["cv_md"])
            d1, d2, d3 = st.columns(3)
            with d1:
                st.download_button("⬇️ CV (.pdf)", data=_markdown_to_pdf_bytes(cv_out["title"], cv_out["cv_md"]), file_name="vesper_cv.pdf", mime="application/pdf", use_container_width=True, key="dl_cv_pdf")
            with d2:
                st.download_button("⬇️ CV (.docx)", data=_markdown_to_docx_bytes(cv_out["title"], cv_out["cv_md"]), file_name="vesper_cv.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", use_container_width=True, key="dl_cv_docx")
            with d3:
                st.download_button("⬇️ CV (.md)", data=cv_out["cv_md"], file_name="vesper_cv.md", mime="text/markdown", use_container_width=True, key="dl_cv_md")
        with t_cl:
            cl_txt = cv_out.get("cl_md") or cv_out["cv_md"]
            st.markdown(cl_txt)
            c1, c2 = st.columns(2)
            with c1:
                st.download_button("⬇️ Motivačný list (.pdf)", data=_markdown_to_pdf_bytes("Motivačný list", cl_txt), file_name="vesper_cover_letter.pdf", mime="application/pdf", use_container_width=True, key="dl_cl_pdf")
            with c2:
                st.download_button("⬇️ Motivačný list (.docx)", data=_markdown_to_docx_bytes("Motivačný list", cl_txt), file_name="vesper_cover_letter.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", use_container_width=True, key="dl_cl_docx")


def _render_pl_tab_fridge(t: Dict[str, str], locale: str) -> None:
    st.caption("Odfoť otvorenú chladničku alebo napíš suroviny — Vesper navrhne rýchle recepty s makrami a chýbajúce veci roztriedi do nákupného zoznamu.")
    fr_img = st.file_uploader("Fotka chladničky / surovín (voliteľné)", type=["png", "jpg", "jpeg", "webp"], key="fridge_img_up")
    fr_txt = st.text_area("Alebo vypíš suroviny doma", height=95, placeholder="3 vajcia, cuketa, kuracie prsia, ryža, mozzarella, cesnak...", key="fridge_txt_ta")
    fr1, fr2, fr3 = st.columns([1.4, 1.0, 0.8])
    with fr1:
        fr_goal = st.selectbox("Cieľ & Štýl", options=["Rýchla večera do 20 min", "Fitness / High-Protein", "Low-Carb / Chudnutie", "Vegetariánske", "Úsporné rodinné varenie"], key="fridge_goal_sel")
    with fr2:
        fr_allergy = st.text_input("Alergie / bez čoho?", placeholder="napr. bez laktózy, bez lepku", key="fridge_allergy_inp")
    with fr3:
        fr_serv = st.slider("Porcie", min_value=1, max_value=6, value=2, key="fridge_serv_sl")
    if st.button("🍽️ Navrhnúť recepty & nákupný zoznam", type="primary", key="btn_fridge_run") and (fr_img is not None or fr_txt.strip()):
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"You are a practical chef & nutrition coach. Respond in {lang_name} ({locale}).\n"
                f"Goal: {fr_goal} | Servings: {fr_serv} | Restrictions: {fr_allergy or 'None'}.\n"
                f"Listed ingredients: {fr_txt or 'Identify everything visible in the fridge photo!'}\n\n"
                f"Deliver:\n"
                f"1. **🥗 3 Concrete Recipes** using mostly available items (Time, Ingredients, Short Steps, Estimated kcal / Protein / Carbs / Fat per portion).\n"
                f"2. **🛒 Smart Categorized Shopping List** (`- [ ] Item`) ONLY for any extra staples needed (grouped by Produce, Dairy/Meat, Pantry)."
            )
            with st.spinner("Vymýšľam recepty z chladničky..."):
                res = _pl_run_text(keys, prompt, persona="general", files=fr_img)
            if res.get("ok"):
                st.session_state["vesper_fridge_out"] = res["text"]
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="fridge")
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_fridge_out"):
        st.markdown(st.session_state["vesper_fridge_out"])
        st.download_button("⬇️ Stiahnuť recepty & zoznam (.md)", data=st.session_state["vesper_fridge_out"], file_name="vesper_fridge_plan.md", mime="text/markdown", key="dl_fridge_md")


def _render_pl_tab_autohome(t: Dict[str, str], locale: str) -> None:
    st.caption("Odfoť kontrolku na palubovke auta, chybový kód na práčke či problém v byte — Vesper určí závažnosť, príčinu a odhad ceny opravy.")
    ah_cat = st.selectbox("Oblasť problému", options=["🚗 Auto & Palubná doska", "🧺 Spotrebič (práčka, umývačka, kotol)", "🔧 Domácnosť (elektro, voda, stena)"], key="ah_cat_sel")
    ah_img = st.file_uploader("Fotka kontrolky, displeja s chybou alebo závady (voliteľné)", type=["png", "jpg", "jpeg", "webp"], key="ah_img_up")
    ah_sym = st.text_area("Popíš príznak, značku/model alebo chybový kód", height=105, placeholder="Škoda Octavia 2.0 TDI — svieti oranžová kontrolka motora a auto stratilo ťah... / Práčka Bosch chyba E18", key="ah_sym_ta")
    if st.button("🔧 Diagnostikovať problém", type="primary", key="btn_ah_run") and (ah_img is not None or ah_sym.strip()):
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            prompt = (
                f"You are an experienced master mechanic and home appliance technician. Reply in {lang_name} ({locale}).\n"
                f"Category: {ah_cat}\nDetails: {ah_sym.strip() or 'Inspect the uploaded photo closely.'}\n\n"
                f"Structure clearly:\n"
                f"1. **🚦 Stupeň závažnosti** (🟢 Bezpečné / 🟡 Pozor — riešiť čoskoro / 🔴 STOP — ihneď vypnúť alebo nepokračovať v jazde!)\n"
                f"2. **🔍 Najpravdepodobnejšie príčiny (zoradené od najčastejšej)**\n"
                f"3. **🛠️ Čo vieš bezpečne skontrolovať sám (DIY Checklist)** + jasné upozornenie na bezpečnosť\n"
                f"4. **💶 Orientačný férový odhad opravy v servise (EUR)** a na čo si dať pozor."
            )
            with st.spinner("Diagnostikujem závadu..."):
                res = _pl_run_text(keys, prompt, persona="analyst", files=ah_img)
            if res.get("ok"):
                st.session_state["vesper_autohome_out"] = res["text"]
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="autohome")
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_autohome_out"):
        st.markdown(st.session_state["vesper_autohome_out"])


def _render_pl_tab_audiolab(t: Dict[str, str], locale: str) -> None:
    st.caption("Vstavaný generátor fokus zvukov bez internetu aj živý WebAudio ambientný syntezátor so stiahnutím čistého .wav súboru.")
    presets = {
        "rain": "🌧️ Mäkký dážď na okno (Rain)",
        "cafe": "☕ Kaviareň & Hnedý šum (Deep Brown Noise)",
        "binaural40": "🧠 40 Hz Gamma Binaural Focus (Slúchadlá)",
        "space": "🌌 Hlboký kozmický pad (Ambient)",
        "fire": "🔥 Praskajúci krb (Fireplace)",
    }
    au1, au2, au3 = st.columns([1.6, 0.9, 0.9])
    with au1:
        au_preset = st.selectbox("Zvukový profil", options=list(presets.keys()), format_func=lambda k: presets[k], key="au_preset_sel")
    with au2:
        au_dur = st.slider("Dĺžka .wav (s)", min_value=6, max_value=45, value=18, key="au_dur_sl")
    with au3:
        au_bpm = st.slider("Tempo Live Synth (BPM)", min_value=48, max_value=120, value=72, key="au_bpm_sl")

    if st.button("🎵 Vygenerovať .wav stopu", type="primary", key="btn_au_gen"):
        with st.spinner("Syntetizujem bezstratové PCM .wav..."):
            wav_b = synthesize_focus_wav(au_preset, duration_sec=int(au_dur))
            st.session_state["vesper_audiolab_wav"] = {
                "bytes": wav_b,
                "name": f"vesper_focus_{au_preset}_{au_dur}s.wav",
                "label": presets[au_preset],
            }
    wav_state = st.session_state.get("vesper_audiolab_wav")
    if isinstance(wav_state, dict) and wav_state.get("bytes"):
        st.caption(f"🔊 {wav_state['label']}")
        st.audio(wav_state["bytes"], format="audio/wav")
        st.download_button("⬇️ Stiahnuť zvuk (.wav)", data=wav_state["bytes"], file_name=wav_state["name"], mime="audio/wav", use_container_width=True, key="dl_au_wav")

    st.markdown("#### 🎛️ Nekonečná živá ambientná slučka v prehliadači")
    components.html(_build_audiolab_webaudio_html(presets[au_preset], bpm=int(au_bpm)), height=98)


def _render_pl_tab_qrstudio(t: Dict[str, str], locale: str) -> None:
    st.caption("Vektorový ISO QR kód (URL, Wi-Fi prihlásenie alebo digitálna vizitka) vo farbách tvojho Brand Kitu + tlačová SVG vizitka.")
    bk = st.session_state.get("vesper_brand_kit", {})
    def_dark = "#" + _norm_hex_no_hash(str(bk.get("primary") or "#0F172A"), "0F172A")
    def_acc = "#" + _norm_hex_no_hash(str(bk.get("accent") or "#0D9488"), "0D9488")

    qr_kind = st.radio(
        "Typ QR obsahu",
        options=["URL / Text", "Wi-Fi Prihlásenie", "Vizitka (vCard + Tlačová karta)"],
        horizontal=True,
        key="qr_kind_rad",
    )

    payload = "https://vesper.app"
    card_svg: Optional[str] = None
    v_name = v_role = v_comp = v_mail = v_tel = v_web = ""

    if qr_kind == "URL / Text":
        payload = st.text_input("Odkaz (URL) alebo ľubovoľný text", value="https://vesper.app", key="qr_url_inp")
    elif qr_kind == "Wi-Fi Prihlásenie":
        w1, w2, w3 = st.columns(3)
        with w1:
            w_ssid = st.text_input("Názov siete (SSID)", value="Vesper_Office", key="qr_wifi_ssid")
        with w2:
            w_pass = st.text_input("Heslo Wi-Fi", type="password", value="tajneheslo", key="qr_wifi_pass")
        with w3:
            w_enc = st.selectbox("Šifrovanie", options=["WPA", "WEP", "nopass"], key="qr_wifi_enc")
        esc_ssid = w_ssid.replace(";", r"\;").replace(":", r"\:")
        esc_pass = w_pass.replace(";", r"\;").replace(":", r"\:")
        payload = f"WIFI:T:{w_enc};S:{esc_ssid};P:{esc_pass};;"
    else:
        vc1, vc2 = st.columns(2)
        with vc1:
            v_name = st.text_input("Meno a priezvisko", value=st.session_state.vesper_prefs.get("user_name") or "Alex Novák", key="qr_vc_name")
            v_role = st.text_input("Pozícia / Rola", value=st.session_state.vesper_prefs.get("user_role") or "Product Architect", key="qr_vc_role")
            v_comp = st.text_input("Firma", value=str(bk.get("name") or "Vesper Studio"), key="qr_vc_comp")
        with vc2:
            v_mail = st.text_input("E-mail", value="alex@vesper.studio", key="qr_vc_mail")
            v_tel = st.text_input("Telefón", value="+421 900 123 456", key="qr_vc_tel")
            v_web = st.text_input("Web", value="https://vesper.app", key="qr_vc_web")
        payload = (
            "BEGIN:VCARD\nVERSION:3.0\n"
            f"FN:{v_name}\nORG:{v_comp}\nTITLE:{v_role}\n"
            f"TEL;TYPE=CELL:{v_tel}\nEMAIL:{v_mail}\nURL:{v_web}\nEND:VCARD"
        )

    sc1, sc2, sc3, sc4 = st.columns([1.2, 1.0, 0.8, 0.8])
    with sc1:
        qr_label = st.text_input("Popis pod QR kódom (voliteľné)", value="", key="qr_lbl_inp")
    with sc2:
        qr_style = st.selectbox("Tvar bodov", options=["rounded", "dots", "square"], key="qr_style_sel")
    with sc3:
        if hasattr(st, "color_picker"):
            qr_dark = st.color_picker("Hlavná farba", value=def_dark, key="qr_dark_cp")
        else:
            qr_dark = st.text_input("Hlavná farba", value=def_dark, key="qr_dark_cp")
    with sc4:
        if hasattr(st, "color_picker"):
            qr_acc = st.color_picker("Akcent rohov", value=def_acc, key="qr_acc_cp")
        else:
            qr_acc = st.text_input("Akcent rohov", value=def_acc, key="qr_acc_cp")

    qr_svg = generate_qr_svg(payload, dark_color=qr_dark, light_color="#FFFFFF", accent_color=qr_acc, style=qr_style, label=qr_label)
    if qr_kind.startswith("Vizitka"):
        card_svg = generate_vcard_card_svg(v_name, v_role, v_comp, v_mail, v_tel, v_web, payload, primary_hex=qr_dark, accent_hex=qr_acc, style=qr_style)

    pv_c1, pv_c2 = st.columns([1.0, 1.5]) if card_svg else (st.container(), None)
    with pv_c1:
        components.html(f"<div style='display:flex;justify-content:center;padding:8px;background:#0F1117;border-radius:14px;'>{qr_svg}</div>", height=320)
        st.download_button("⬇️ Stiahnuť QR kód (.svg)", data=qr_svg, file_name="vesper_qr.svg", mime="image/svg+xml", use_container_width=True, key="dl_qr_svg")
    if pv_c2 is not None and card_svg is not None:
        with pv_c2:
            components.html(f"<div style='display:flex;justify-content:center;padding:8px;background:#0F1117;border-radius:14px;'>{card_svg}</div>", height=320)
            st.download_button("⬇️ Stiahnuť tlačovú vizitku (.svg)", data=card_svg, file_name="vesper_business_card.svg", mime="image/svg+xml", use_container_width=True, key="dl_vcard_svg")


def _render_pl_tab_habits(t: Dict[str, str], locale: str) -> None:
    st.caption("Denné sledovanie návykov s 7-dňovým prehľadom, poznámkou dňa a AI týždenným koučingom (ukladá sa automaticky do trezoru).")
    habits = st.session_state.setdefault("vesper_habits", [])
    logs = st.session_state.setdefault("vesper_habit_logs", {})
    today_d = date.today()
    today_iso = today_d.isoformat()
    today_rec = logs.setdefault(today_iso, {"done": [], "note": ""})
    if not isinstance(today_rec, dict):
        today_rec = {"done": [], "note": ""}
        logs[today_iso] = today_rec
    done_set = set(today_rec.get("done") or [])

    # Pridanie nového návyku
    with st.form("form_add_habit", clear_on_submit=True):
        hc1, hc2 = st.columns([3.2, 1.0])
        with hc1:
            new_hb_title = st.text_input("Nový návyk", placeholder="Napr. 10 000 krokov / Čítanie 20 min / Žiadny cukor", label_visibility="collapsed", key="hb_new_inp")
        with hc2:
            add_hb_ok = st.form_submit_button("➕ Pridať návyk", use_container_width=True)
        if add_hb_ok and new_hb_title.strip():
            habits.append({"id": f"hbc_{int(time.time() * 1000)}", "title": new_hb_title.strip()})
            save_workspace_to_db()
            st.rerun()

    st.markdown(f"#### Dnešný check-in ({today_iso})")
    changed = False
    new_done: List[str] = []
    for hb_idx, hb in enumerate(list(habits)):
        hb_id = str(hb.get("id") or f"hb_{hb_idx}")
        hb_title = str(hb.get("title") or "Návyk")
        # Výpočet aktuálneho streaku
        streak = 0
        for d_off in range(0, 60):
            d_k = (today_d - timedelta(days=d_off)).isoformat()
            d_done = set((logs.get(d_k) or {}).get("done") or [])
            if hb_id in d_done:
                streak += 1
            elif d_off == 0:
                continue
            else:
                break

        r1, r2, r3 = st.columns([3.0, 0.9, 0.5])
        with r1:
            chk = st.checkbox(hb_title, value=(hb_id in done_set), key=f"hb_chk_{today_iso}_{hb_id}")
            if chk:
                new_done.append(hb_id)
            if chk != (hb_id in done_set):
                changed = True
        with r2:
            st.caption(f"🔥 {streak}d séria")
        with r3:
            if st.button("✕", key=f"hb_del_{hb_id}", use_container_width=True):
                st.session_state["vesper_habits"] = [x for x in habits if str(x.get("id")) != hb_id]
                save_workspace_to_db()
                st.rerun()

    old_note = str(today_rec.get("note") or "")
    new_note = st.text_input("Krátka večerná / denná poznámka (ako sa darilo?)", value=old_note, key=f"hb_note_{today_iso}")
    if new_note != old_note:
        today_rec["note"] = new_note
        changed = True
    if changed:
        today_rec["done"] = new_done
        logs[today_iso] = today_rec
        save_workspace_to_db()

    # 7-dňový graf plnenia
    last7_labels: List[str] = []
    last7_vals: List[float] = []
    tot_h = max(1, len(habits))
    summary_lines: List[str] = []
    for d_off in range(6, -1, -1):
        d_obj = today_d - timedelta(days=d_off)
        d_k = d_obj.isoformat()
        rec = logs.get(d_k) or {}
        d_cnt = len([hid for hid in (rec.get("done") or []) if any(str(h.get("id")) == hid for h in habits)])
        pct = round((d_cnt / tot_h) * 100.0, 1)
        last7_labels.append(d_obj.strftime("%d.%m"))
        last7_vals.append(pct)
        summary_lines.append(f"{d_k}: {d_cnt}/{len(habits)} ({pct}%) | note: {rec.get('note', '')}")

    components.html(build_csv_chart_html(last7_labels, last7_vals, "bar", "% Plnenie návykov (7 dní)", "dark"), height=285)

    if st.button("🧠 AI Týždenná bilancia & koučing", type="primary", key="btn_hb_ai"):
        keys = get_all_gemini_api_keys()
        if not keys:
            render_missing_key_banner(locale, "")
        else:
            lang_name = get_language_name(locale)
            hb_names = [str(h.get("title")) for h in habits]
            prompt = (
                f"You are an encouraging, pragmatic personal habit coach. Reply in {lang_name} ({locale}).\n"
                f"Tracked habits: {hb_names}\n"
                f"Last 7 days logs:\n" + "\n".join(summary_lines) + "\n\n"
                f"Give:\n1) **📊 Zhodnotenie týždňa** (highlights & weakest pattern)\n"
                f"2) **🎯 3 malé konkrétne úpravy na budúci týždeň** (zero fluff)."
            )
            with st.spinner("Pripravujem týždenný koučing..."):
                res = _pl_run_text(keys, prompt, persona="writer")
            if res.get("ok"):
                st.session_state["vesper_habit_ai_out"] = res["text"]
                record_model_usage(res.get("model", DEFAULT_MODEL), res.get("latency_sec", 0.5), mode="habits")
            else:
                st.error(res.get("error", "Error"))
    if st.session_state.get("vesper_habit_ai_out"):
        st.markdown(st.session_state["vesper_habit_ai_out"])


def render_prompt_library_view(locale: str) -> None:
    """Vykreslí organizované pracovné nástroje v 4 prehľadných kategóriách."""
    t = get_i18n(locale)
    st.markdown(f"## {t['tab_prompts']}")
    st.caption(t["prompts_subtitle"])

    cat_create, cat_docs, cat_strategy, cat_auto = st.tabs(
        [t["pl_cat_create"], t["pl_cat_docs"], t["pl_cat_strategy"], t["pl_cat_auto"]]
    )
    with cat_create:
        tab_tpl, tab_wf, tab_slides, tab_vidgen, tab_reply, tab_invoice, tab_social, tab_uiclone, tab_mindmap, tab_moodboard, tab_games, tab_coldseq, tab_audiolab, tab_qrstudio = st.tabs(
            [t["pl_tab_templates"], t["pl_tab_workflows"], t["pl_tab_slides"], t["pl_tab_vidgen"], t["pl_tab_reply"],
             t["pl_tab_invoice"], t["pl_tab_social"], t["pl_tab_uiclone"], t["pl_tab_mindmap"],
             t["pl_tab_moodboard"], t["pl_tab_games"], t["pl_tab_coldseq"], t["pl_tab_audiolab"], t["pl_tab_qrstudio"]]
        )
    with cat_docs:
        tab_clipsolve, tab_factcheck, tab_diff, tab_trans, tab_audit, tab_bi, tab_meeting, tab_watch, tab_receipts, tab_research, tab_video, tab_coderev, tab_scam, tab_academic = st.tabs(
            [t["pl_tab_clipsolve"], t["pl_tab_factcheck"], t["pl_tab_diff"], t["pl_tab_translate"], t["pl_tab_audit"], t["pl_tab_bi"],
             t["pl_tab_meeting"], t["pl_tab_watch"], t["pl_tab_receipts"], t["pl_tab_research"],
             t["pl_tab_video"], t["pl_tab_coderev"], t["pl_tab_scam"], t["pl_tab_academic"]]
        )
    with cat_strategy:
        tab_roundtable, tab_planner, tab_decision, tab_brief, tab_finlab, tab_travel, tab_career, tab_cvstudio, tab_shop, tab_legal, tab_markets, tab_tax2026 = st.tabs(
            [t["pl_tab_roundtable"], t["pl_tab_planner"], t["pl_tab_decision"], t["pl_tab_briefing"],
             t["pl_tab_finlab"], t["pl_tab_travel"], t["pl_tab_career"], t["pl_tab_cvstudio"], t["pl_tab_shop"],
             t["pl_tab_legal"], t["pl_tab_markets"], t["pl_tab_tax2026"]]
        )
    with cat_auto:
        tab_habits, tab_fridge, tab_autohome, tab_study, tab_pipeline, tab_digest, tab_roleplay, tab_langsim, tab_podcast, tab_snapshot = st.tabs(
            [t["pl_tab_habits"], t["pl_tab_fridge"], t["pl_tab_autohome"], t["pl_tab_study"], t["pl_tab_pipeline"], t["pl_tab_digest"], t["pl_tab_roleplay"],
             t["pl_tab_langsim"], t["pl_tab_podcast"], t["pl_tab_snapshot"]]
        )

    with tab_slides:
        _render_pl_tab_slides(t, locale)
    with tab_vidgen:
        _render_pl_tab_vidgen(t, locale)
    with tab_reply:
        _render_pl_tab_reply(t, locale)
    with tab_invoice:
        _render_pl_tab_invoice(t, locale)
    with tab_social:
        _render_pl_tab_social(t, locale)
    with tab_uiclone:
        _render_pl_tab_uiclone(t, locale)
    with tab_mindmap:
        _render_pl_tab_mindmap(t, locale)
    with tab_moodboard:
        _render_pl_tab_moodboard(t, locale)
    with tab_games:
        _render_pl_tab_games(t, locale)
    with tab_coldseq:
        _render_pl_tab_coldseq(t, locale)
    with tab_bi:
        _render_pl_tab_bi(t, locale)
    with tab_meeting:
        _render_pl_tab_meeting(t, locale)
    with tab_watch:
        _render_pl_tab_watch(t, locale)
    with tab_receipts:
        _render_pl_tab_receipts(t, locale)
    with tab_research:
        _render_pl_tab_research(t, locale)
    with tab_video:
        _render_pl_tab_video(t, locale)
    with tab_coderev:
        _render_pl_tab_coderev(t, locale)
    with tab_scam:
        _render_pl_tab_scam(t, locale)
    with tab_academic:
        _render_pl_tab_academic(t, locale)
    with tab_roundtable:
        _render_pl_tab_roundtable(t, locale)
    with tab_planner:
        _render_pl_tab_planner(t, locale)
    with tab_decision:
        _render_pl_tab_decision(t, locale)
    with tab_finlab:
        _render_pl_tab_finlab(t, locale)
    with tab_travel:
        _render_pl_tab_travel(t, locale)
    with tab_career:
        _render_pl_tab_career(t, locale)
    with tab_shop:
        _render_pl_tab_shop(t, locale)
    with tab_legal:
        _render_pl_tab_legal(t, locale)
    with tab_markets:
        _render_pl_tab_markets(t, locale)
    with tab_tax2026:
        _render_pl_tab_tax2026(t, locale)
    with tab_study:
        _render_pl_tab_study(t, locale)
    with tab_pipeline:
        _render_pl_tab_pipeline(t, locale)
    with tab_digest:
        _render_pl_tab_digest(t, locale)
    with tab_roleplay:
        _render_pl_tab_roleplay(t, locale)
    with tab_langsim:
        _render_pl_tab_langsim(t, locale)
    with tab_podcast:
        _render_pl_tab_podcast(t, locale)
    with tab_snapshot:
        _render_pl_tab_snapshot(t, locale)
    with tab_clipsolve:
        _render_pl_tab_clipsolve(t, locale)
    with tab_factcheck:
        _render_pl_tab_factcheck(t, locale)
    with tab_cvstudio:
        _render_pl_tab_cvstudio(t, locale)
    with tab_fridge:
        _render_pl_tab_fridge(t, locale)
    with tab_autohome:
        _render_pl_tab_autohome(t, locale)
    with tab_audiolab:
        _render_pl_tab_audiolab(t, locale)
    with tab_qrstudio:
        _render_pl_tab_qrstudio(t, locale)
    with tab_habits:
        _render_pl_tab_habits(t, locale)

    lang_key = "sk" if locale == "sk" else "en"

    with tab_tpl:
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
        else:
            cols = st.columns(2)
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

    with tab_wf:
        custom_wfs = st.session_state.get("vesper_custom_workflows", [])
        all_wfs = list(BUILTIN_WORKFLOWS) + list(custom_wfs)

        with st.expander(t["wf_new_title"], expanded=False):
            with st.form("wf_create_form", clear_on_submit=True):
                wf_name = st.text_input(t["wf_name_lbl"], placeholder="Audit -> Návrh -> E-mail")
                wf_steps_raw = st.text_area(t["wf_steps_lbl"], height=110)
                wf_persona = st.selectbox(
                    t["persona_label"],
                    options=get_all_persona_keys(),
                    format_func=lambda k: get_persona_label(k, locale),
                )
                if st.form_submit_button(t["wf_add_btn"], type="primary", use_container_width=True):
                    steps_clean = [s.strip() for s in wf_steps_raw.splitlines() if s.strip()]
                    if wf_name.strip() and steps_clean:
                        st.session_state.vesper_custom_workflows.append(
                            {
                                "id": f"wf_c_{int(time.time() * 1000)}",
                                "persona": wf_persona,
                                "title_sk": wf_name.strip(),
                                "title_en": wf_name.strip(),
                                "desc_sk": f"{len(steps_clean)} krokov",
                                "desc_en": f"{len(steps_clean)} steps",
                                "steps_sk": steps_clean,
                                "steps_en": steps_clean,
                                "custom": True,
                            }
                        )
                        save_workspace_to_db()
                        st.rerun()

        wf_cols = st.columns(2)
        for w_idx, wf in enumerate(all_wfs):
            w_id = wf["id"]
            w_title = wf.get(f"title_{lang_key}") or wf.get("title_sk", "Workflow")
            w_desc = wf.get(f"desc_{lang_key}") or wf.get("desc_sk", "")
            w_steps = wf.get(f"steps_{lang_key}") or wf.get("steps_sk", [])
            with wf_cols[w_idx % 2]:
                st.markdown(
                    f"""
                    <div class="vesper-card" style="margin-bottom:10px;">
                        <div style="font-size:0.95rem; font-weight:700; margin-bottom:4px;">{w_title}</div>
                        <div style="font-size:0.82rem; color:var(--v-text-sec); margin-bottom:6px; line-height:1.5;">{w_desc}</div>
                        <div class="font-mono" style="font-size:0.73rem; color:var(--v-accent-text);">{len(w_steps)} · {get_persona_label(wf.get('persona', 'general'), locale)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                with st.expander(t["wf_run_btn"]):
                    for s_i, s_txt in enumerate(w_steps, start=1):
                        st.caption(f"{s_i}. {s_txt}")
                    wf_seed = st.text_area(
                        t["wf_input_lbl"],
                        placeholder=t["wf_input_ph"],
                        height=90,
                        key=f"wf_seed_{w_id}",
                    )
                    c_run, c_del = st.columns([3, 1]) if wf.get("custom") else (st.container(), None)
                    with c_run:
                        if st.button(
                            t["wf_run_btn"],
                            type="primary",
                            use_container_width=True,
                            key=f"wf_go_{w_id}",
                        ):
                            if wf_seed.strip():
                                create_new_thread(wf.get("persona", "general"), locale=locale)
                                st.session_state["vesper_pending_workflow"] = {
                                    "title": w_title,
                                    "persona": wf.get("persona", "general"),
                                    "steps": list(w_steps),
                                    "seed": wf_seed.strip(),
                                }
                                st.session_state.vesper_active_view = "chat"
                                st.rerun()
                    if c_del is not None:
                        with c_del:
                            if st.button("✕", use_container_width=True, key=f"wf_rm_{w_id}"):
                                st.session_state.vesper_custom_workflows = [
                                    x for x in st.session_state.vesper_custom_workflows if x["id"] != w_id
                                ]
                                save_workspace_to_db()
                                st.rerun()

    with tab_diff:
        d_col_a, d_col_b = st.columns(2)
        with d_col_a:
            up_a = st.file_uploader(
                t["diff_upload_lbl"],
                type=["txt", "md", "py", "ts", "tsx", "js", "json", "csv", "sql", "html", "docx", "pdf"],
                key="diff_up_a",
            )
            if up_a is not None:
                raw_a = up_a.getvalue()
                h_a = hashlib.sha256(raw_a).hexdigest()
                if h_a != st.session_state.get("vesper_diff_last_hash_a"):
                    st.session_state["vesper_diff_last_hash_a"] = h_a
                    st.session_state["diff_ta_a"] = _extract_uploaded_diff_text(up_a)
            val_a = st.text_area(t["diff_a_lbl"], height=210, key="diff_ta_a")
        with d_col_b:
            up_b = st.file_uploader(
                t["diff_upload_lbl"],
                type=["txt", "md", "py", "ts", "tsx", "js", "json", "csv", "sql", "html", "docx", "pdf"],
                key="diff_up_b",
            )
            if up_b is not None:
                raw_b = up_b.getvalue()
                h_b = hashlib.sha256(raw_b).hexdigest()
                if h_b != st.session_state.get("vesper_diff_last_hash_b"):
                    st.session_state["vesper_diff_last_hash_b"] = h_b
                    st.session_state["diff_ta_b"] = _extract_uploaded_diff_text(up_b)
            val_b = st.text_area(t["diff_b_lbl"], height=210, key="diff_ta_b")

        if not (val_a.strip() or val_b.strip()):
            st.info(t["diff_empty"])
        else:
            added_n, removed_n, same_n, diff_html = compute_diff_stats_and_html(val_a, val_b, theme="dark")
            st.caption(t["diff_stats"].format(added=added_n, removed=removed_n, unchanged=same_n))
            components.html(diff_html, height=400, scrolling=True)
            st.download_button(
                t["diff_dl_html"],
                data=diff_html,
                file_name="vesper_diff_report.html",
                mime="text/html",
                use_container_width=True,
                key="dl_diff_html_btn",
            )

            if st.button(t["diff_ai_btn"], type="primary", key="btn_diff_ai_analyze"):
                d_keys = get_all_gemini_api_keys()
                if not d_keys:
                    render_missing_key_banner(locale, "")
                else:
                    unified_txt = "\n".join(
                        difflib.unified_diff(
                            val_a.splitlines(),
                            val_b.splitlines(),
                            fromfile="Version A",
                            tofile="Version B",
                            lineterm="",
                        )
                    )[:14000]
                    if not unified_txt.strip():
                        unified_txt = f"No line differences.\n\n[Excerpt A]:\n{val_a[:3000]}"
                    diff_prompt = (
                        f"Compare Version A vs Version B below. Summarize key functional, textual, or legal changes, "
                        f"potential risks or regressions, and actionable recommendations.\n\n```diff\n{unified_txt}\n```"
                    )
                    with st.spinner(t["diff_ai_spinner"]):
                        d_res = run_single_gemini_reply(
                            api_keys=d_keys,
                            model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                            api_contents=build_api_contents([{"role": "user", "content": diff_prompt}], fast_mode=False),
                            system_instruction=f"Reply exclusively in {get_language_name(locale)} (code: {locale}).",
                            web_search=False,
                            temperature=0.3,
                            persona="analyst",
                            fast_mode=False,
                            dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                        )
                    if d_res.get("ok"):
                        record_model_usage(
                            d_res.get("model", st.session_state.vesper_prefs.get("model", DEFAULT_MODEL)),
                            d_res.get("latency_sec", 0.5),
                            mode="diff",
                        )
                        save_workspace_to_db()
                        st.session_state["vesper_diff_ai_result"] = d_res.get("text", "")
                    else:
                        st.error(d_res.get("error", "Diff analysis error"))
            if st.session_state.get("vesper_diff_ai_result"):
                st.markdown(st.session_state["vesper_diff_ai_result"])

    with tab_trans:
        st.caption(t["trans_desc"])
        up_tr = st.file_uploader(
            t["trans_upload_lbl"],
            type=["docx", "pdf", "md", "txt"],
            key="doc_trans_up",
        )
        if up_tr is not None:
            raw_tr = up_tr.getvalue()
            h_tr = hashlib.sha256(raw_tr).hexdigest()
            if h_tr != st.session_state.get("vesper_trans_last_hash"):
                st.session_state["vesper_trans_last_hash"] = h_tr
                if up_tr.name.lower().endswith(".pdf") or up_tr.type == "application/pdf":
                    st.session_state["vesper_trans_pdf_bytes"] = raw_tr
                    st.session_state["vesper_trans_pdf_name"] = up_tr.name
                    st.session_state["doc_trans_ta"] = f"[PDF: {up_tr.name}]"
                else:
                    st.session_state.pop("vesper_trans_pdf_bytes", None)
                    st.session_state.pop("vesper_trans_pdf_name", None)
                    st.session_state["doc_trans_ta"] = _extract_document_text_for_tool(up_tr)

        tr_text = st.text_area(t["trans_text_lbl"], height=190, key="doc_trans_ta")
        lang_codes_tr = list(LANGUAGE_NAMES.keys())
        def_tr_idx = lang_codes_tr.index("en") if (locale == "sk" and "en" in lang_codes_tr) else (lang_codes_tr.index("sk") if "sk" in lang_codes_tr else 0)
        tr_c1, tr_c2 = st.columns([1.0, 1.8])
        with tr_c1:
            target_lang_code = st.selectbox(
                t["trans_target_lbl"],
                options=lang_codes_tr,
                index=def_tr_idx,
                format_func=lambda c: LANGUAGE_NAMES.get(c, c),
                key="doc_trans_lang",
            )
        with tr_c2:
            tr_note = st.text_input(
                t["trans_note_lbl"],
                placeholder="SaaS / Legal / B2B...",
                key="doc_trans_note",
            )

        if st.button(t["trans_run_btn"], type="primary", key="btn_doc_trans_run"):
            tr_keys = get_all_gemini_api_keys()
            if not tr_keys:
                render_missing_key_banner(locale, "")
            else:
                target_lang_name = get_language_name(target_lang_code)
                note_part = f"\nGlossary / Style Instructions: {tr_note.strip()}" if tr_note.strip() else ""
                sys_tr = (
                    f"You are an expert native literary and technical translator. Translate faithfully into {target_lang_name} "
                    f"(code: {target_lang_code}). Preserve Markdown headings, bullet lists, tables, numbers, and code blocks intact. "
                    f"Return ONLY the translated document without preamble or commentary.{note_part}"
                )
                pdf_raw_tr = st.session_state.get("vesper_trans_pdf_bytes")
                pdf_name_tr = st.session_state.get("vesper_trans_pdf_name", "")
                if pdf_raw_tr and tr_text.strip() == f"[PDF: {pdf_name_tr}]":
                    with st.spinner(t["trans_spinner"]):
                        tr_res = run_single_gemini_reply(
                            api_keys=tr_keys,
                            model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                            api_contents=build_api_contents(
                                [
                                    {
                                        "role": "user",
                                        "content": f"Translate the entire attached PDF document into {target_lang_name}.{note_part}",
                                        "pdf_bytes": pdf_raw_tr,
                                    }
                                ],
                                fast_mode=False,
                            ),
                            system_instruction=sys_tr,
                            web_search=False,
                            temperature=0.25,
                            persona="writer",
                            fast_mode=False,
                            dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                        )
                    if tr_res.get("ok"):
                        record_model_usage(
                            tr_res.get("model", st.session_state.vesper_prefs.get("model", DEFAULT_MODEL)),
                            tr_res.get("latency_sec", 0.5),
                            mode="translate",
                        )
                        save_workspace_to_db()
                        st.session_state["vesper_doc_trans_result"] = tr_res.get("text", "")
                        st.session_state["vesper_doc_trans_target"] = target_lang_code
                    else:
                        st.error(tr_res.get("error", "Translation error"))
                elif tr_text.strip():
                    paragraphs = tr_text.split("\n\n")
                    chunks: List[str] = []
                    cur_chunk = ""
                    for para in paragraphs:
                        if len(cur_chunk) + len(para) + 2 <= 11000:
                            cur_chunk = f"{cur_chunk}\n\n{para}".strip() if cur_chunk else para
                        else:
                            if cur_chunk:
                                chunks.append(cur_chunk)
                            if len(para) <= 11000:
                                cur_chunk = para
                            else:
                                for i_c in range(0, len(para), 11000):
                                    chunks.append(para[i_c : i_c + 11000])
                                cur_chunk = ""
                    if cur_chunk:
                        chunks.append(cur_chunk)

                    out_parts: List[str] = []
                    ok_all = True
                    err_msg_tr = ""
                    with st.spinner(t["trans_spinner"]):
                        for ch_txt in chunks:
                            tr_res = run_single_gemini_reply(
                                api_keys=tr_keys,
                                model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                                api_contents=build_api_contents([{"role": "user", "content": ch_txt}], fast_mode=False),
                                system_instruction=sys_tr,
                                web_search=False,
                                temperature=0.25,
                                persona="writer",
                                fast_mode=False,
                                dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                            )
                            if tr_res.get("ok"):
                                out_parts.append((tr_res.get("text") or "").strip())
                                record_model_usage(
                                    tr_res.get("model", st.session_state.vesper_prefs.get("model", DEFAULT_MODEL)),
                                    tr_res.get("latency_sec", 0.5),
                                    mode="translate",
                                )
                            else:
                                ok_all = False
                                err_msg_tr = tr_res.get("error", "Translation error")
                                break
                    if ok_all and out_parts:
                        save_workspace_to_db()
                        st.session_state["vesper_doc_trans_result"] = "\n\n".join(out_parts)
                        st.session_state["vesper_doc_trans_target"] = target_lang_code
                    elif err_msg_tr:
                        st.error(err_msg_tr)

        if st.session_state.get("vesper_doc_trans_result"):
            res_tr_md = st.session_state["vesper_doc_trans_result"]
            st.markdown(res_tr_md)
            dl_tgt = st.session_state.get("vesper_doc_trans_target", "doc")
            tr_dl1, tr_dl2 = st.columns(2)
            with tr_dl1:
                st.download_button(
                    label=t["trans_dl_md"],
                    data=res_tr_md,
                    file_name=f"vesper_translation_{dl_tgt}.md",
                    mime="text/markdown",
                    use_container_width=True,
                    key="dl_trans_md",
                )
            with tr_dl2:
                st.download_button(
                    label=t["trans_dl_docx"],
                    data=_markdown_to_docx_bytes(f"Vesper ({dl_tgt})", res_tr_md),
                    file_name=f"vesper_translation_{dl_tgt}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True,
                    key="dl_trans_docx",
                )

    with tab_audit:
        st.caption(t["audit_doc_desc"])
        up_aud = st.file_uploader(
            t["audit_doc_up_lbl"],
            type=["pdf", "docx", "txt", "md", "png", "jpg", "jpeg", "webp"],
            key="doc_audit_up",
        )
        if up_aud is not None:
            raw_au = up_aud.getvalue()
            h_au = hashlib.sha256(raw_au).hexdigest()
            if h_au != st.session_state.get("vesper_audit_last_hash"):
                st.session_state["vesper_audit_last_hash"] = h_au
                au_low = up_aud.name.lower()
                au_type = up_aud.type or ""
                is_pdf_au = au_type == "application/pdf" or au_low.endswith(".pdf")
                is_img_au = au_type.startswith("image/") or au_low.endswith((".png", ".jpg", ".jpeg", ".webp"))
                if is_pdf_au or is_img_au:
                    st.session_state["vesper_audit_media"] = {
                        "bytes": raw_au,
                        "mime": au_type or ("application/pdf" if is_pdf_au else "image/png"),
                        "name": up_aud.name,
                        "is_pdf": is_pdf_au,
                    }
                    st.session_state["doc_audit_ta"] = f"[FILE: {up_aud.name}]"
                else:
                    st.session_state.pop("vesper_audit_media", None)
                    st.session_state["doc_audit_ta"] = _extract_document_text_for_tool(up_aud)

        aud_txt = st.text_area(t["audit_doc_ta_lbl"], height=160, key="doc_audit_ta")
        if st.button(t["audit_doc_run_btn"], type="primary", key="btn_doc_audit_run"):
            au_keys = get_all_gemini_api_keys()
            if not au_keys:
                render_missing_key_banner(locale, "")
            else:
                au_prompt = (
                    f"Perform a thorough legal and financial risk audit of this contract/invoice. "
                    f"Respond exclusively in {get_language_name(locale)} (code: {locale}) using clean Markdown:\n"
                    f"1. **Key Entities, Amounts & Deadlines** as a Markdown pipe table (`| Field | Value | Notes |`).\n"
                    f"2. **Risks, Penalties & Red Flags** as a Markdown pipe table (`| Severity | Clause / Item | Risk | Recommendation |`).\n"
                    f"3. **Negotiation & Verification Checklist** of concrete next steps."
                )
                media_au = st.session_state.get("vesper_audit_media")
                msg_au: Optional[Dict[str, Any]] = None
                if media_au and aud_txt.strip() == f"[FILE: {media_au['name']}]":
                    if media_au.get("is_pdf"):
                        msg_au = {"role": "user", "content": au_prompt, "pdf_bytes": media_au["bytes"]}
                    else:
                        msg_au = {
                            "role": "user",
                            "content": au_prompt,
                            "image_bytes": media_au["bytes"],
                            "image_mime": media_au["mime"],
                        }
                elif aud_txt.strip():
                    msg_au = {"role": "user", "content": f"{au_prompt}\n\n---\n{aud_txt[:28000]}"}

                if msg_au is not None:
                    with st.spinner(t["audit_doc_spinner"]):
                        au_res = run_single_gemini_reply(
                            api_keys=au_keys,
                            model_name=st.session_state.vesper_prefs.get("model", DEFAULT_MODEL),
                            api_contents=build_api_contents([msg_au], fast_mode=False),
                            system_instruction=(
                                f"You are an expert legal and financial contract auditor. "
                                f"Reply exclusively in {get_language_name(locale)} (code: {locale}) and include structured Markdown tables."
                            ),
                            web_search=False,
                            temperature=0.2,
                            persona="analyst",
                            fast_mode=False,
                            dead_models_snapshot=list(st.session_state.get("vesper_dead_models", [])),
                        )
                    if au_res.get("ok"):
                        record_model_usage(
                            au_res.get("model", st.session_state.vesper_prefs.get("model", DEFAULT_MODEL)),
                            au_res.get("latency_sec", 0.5),
                            mode="contract_audit",
                        )
                        save_workspace_to_db()
                        st.session_state["vesper_doc_audit_result"] = au_res.get("text", "")
                    else:
                        st.error(au_res.get("error", "Audit error"))

        if st.session_state.get("vesper_doc_audit_result"):
            res_au_md = st.session_state["vesper_doc_audit_result"]
            st.markdown(res_au_md)
            au_vthread = {
                "title": "Vesper Contract Audit",
                "messages": [{"role": "assistant", "content": res_au_md, "timestamp": time.time()}],
            }
            au_dl1, au_dl2 = st.columns(2)
            with au_dl1:
                st.download_button(
                    label=t["audit_doc_dl_xlsx"],
                    data=export_thread_xlsx(au_vthread),
                    file_name="vesper_contract_audit.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key="dl_audit_xlsx",
                )
            with au_dl2:
                st.download_button(
                    label=t["trans_dl_md"],
                    data=res_au_md,
                    file_name="vesper_contract_audit.md",
                    mime="text/markdown",
                    use_container_width=True,
                    key="dl_audit_md",
                )

    with tab_brief:
        st.caption(t["brief_desc"])
        brief_items = st.session_state.setdefault("vesper_briefing_items", [])
        if st.button(t["brief_run_btn"], type="primary", use_container_width=True, key="btn_run_briefing"):
            if brief_items:
                b_tid = create_new_thread("analyst", locale=locale, incognito=False)
                st.session_state.vesper_threads[b_tid]["web_search"] = True
                st.session_state["vesper_pending_briefing"] = {"items": [dict(x) for x in brief_items]}
                st.session_state.vesper_active_view = "chat"
                save_workspace_to_db()
                st.rerun()
            else:
                st.info(t["brief_empty"])

        with st.form("brief_add_form", clear_on_submit=True):
            br_topic = st.text_input(t["brief_topic_lbl"], placeholder="...")
            br_url = st.text_input(t["brief_url_lbl"], placeholder="https://...")
            if st.form_submit_button(t["brief_add_btn"], use_container_width=True):
                clean_u = br_url.strip()
                if clean_u and not _is_safe_public_url(clean_u):
                    clean_u = ""
                if br_topic.strip() or clean_u:
                    brief_items.append(
                        {
                            "id": f"br_{int(time.time() * 1000)}",
                            "topic": br_topic.strip() or clean_u,
                            "url": clean_u,
                        }
                    )
                    save_workspace_to_db()
                    st.rerun()

        if not brief_items:
            st.info(t["brief_empty"])
        else:
            for b_idx, b_it in enumerate(brief_items):
                b_c1, b_c2 = st.columns([4.5, 1.0])
                b_id = b_it.get("id", f"b{b_idx}")
                with b_c1:
                    u_part = f" · `{b_it['url']}`" if b_it.get("url") else ""
                    st.markdown(f"- **{html_lib.escape(str(b_it.get('topic', '')))}**{u_part}")
                with b_c2:
                    if st.button(t["delete_lbl"], key=f"br_del_{b_id}_{b_idx}", use_container_width=True):
                        brief_items.pop(b_idx)
                        save_workspace_to_db()
                        st.rerun()


def render_memory_and_data_view(locale: str) -> None:
    """Vykreslí správu Projektovej Pamäte, profilu, štatistík, analytiky modelov a JSON zálohovania."""
    t = get_i18n(locale)
    prefs = st.session_state.vesper_prefs
    threads = st.session_state.vesper_threads
    knowledge = st.session_state.vesper_knowledge

    # Súhrnné metriky (bez inkognito vlákien)
    persist_threads = {k: th for k, th in threads.items() if isinstance(th, dict) and not th.get("incognito")}
    total_msgs = sum(len(th.get("messages", [])) for th in persist_threads.values())
    total_arts = sum(len(collect_thread_artifacts(th)) for th in persist_threads.values())
    active_rules = sum(1 for k in knowledge if k.get("enabled", True))

    m1, m2, m3, m4 = st.columns(4)
    metrics_data = [
        (m1, len(persist_threads), t["stats_threads"]),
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
        st.markdown(f"### {t['custom_personas_title']}")
        custom_personas = st.session_state.setdefault("vesper_custom_personas", {})
        with st.form("form_add_custom_persona", clear_on_submit=True):
            cp_name = st.text_input(t["persona_name_lbl"], placeholder="Legal Counsel / CTO...")
            cp_c1, cp_c2 = st.columns([1.2, 1.0])
            with cp_c1:
                cp_folder = st.selectbox(
                    t["thread_folder_lbl"],
                    options=list(all_f_map.keys()),
                    format_func=lambda fid: all_f_map.get(fid, fid),
                    key="cp_folder_sel",
                )
            with cp_c2:
                cp_temp = st.slider(
                    t["temp_lbl"],
                    min_value=0.0,
                    max_value=1.0,
                    value=0.45,
                    step=0.05,
                    key="cp_temp_sl",
                )
            cp_prompt = st.text_area(t["persona_prompt_lbl"], placeholder="...", height=72)
            if st.form_submit_button(t["persona_add_btn"], use_container_width=True) and cp_name.strip() and cp_prompt.strip():
                cp_id = f"cp_{int(time.time() * 1000)}"
                custom_personas[cp_id] = {
                    "name": cp_name.strip(),
                    "folder": cp_folder,
                    "temperature": float(cp_temp),
                    "prompt": cp_prompt.strip(),
                }
                save_workspace_to_db()
                st.rerun()

        if custom_personas:
            for cp_id, cp_meta in list(custom_personas.items()):
                c_pn, c_pd = st.columns([3.2, 1])
                with c_pn:
                    st.caption(f"🎭 **{cp_meta.get('name', cp_id)}** — {cp_meta.get('prompt', '')[:90]}")
                with c_pd:
                    if st.button(t["delete_lbl"], key=f"del_cp_{cp_id}", use_container_width=True):
                        custom_personas.pop(cp_id, None)
                        save_workspace_to_db()
                        st.rerun()

        st.markdown("---")
        st.markdown(f"### {t['slash_title']}")
        slash_packs = st.session_state.setdefault("vesper_slash_packs", [])
        with st.form("form_add_slash_pack", clear_on_submit=True):
            sp_c1, sp_c2 = st.columns([1.0, 1.3])
            with sp_c1:
                sp_cmd = st.text_input("/cmd", placeholder="/bug /invoice", key="sp_cmd_inp")
            with sp_c2:
                sp_persona = st.selectbox(
                    t["persona_label"],
                    options=get_all_persona_keys(),
                    format_func=lambda pk: get_persona_label(pk, locale),
                    key="sp_persona_sel",
                )
            sp_tpl = st.text_area(t["persona_prompt_lbl"], placeholder="...", height=68, key="sp_tpl_ta")
            if st.form_submit_button(t["slash_add_btn"], use_container_width=True) and sp_cmd.strip() and sp_tpl.strip():
                norm_cmd = sp_cmd.strip().lower().split()[0]
                if not norm_cmd.startswith("/"):
                    norm_cmd = f"/{norm_cmd}"
                slash_packs.insert(
                    0,
                    {
                        "id": f"sp_{int(time.time() * 1000)}",
                        "cmd": norm_cmd,
                        "persona": sp_persona,
                        "template": sp_tpl.strip(),
                    },
                )
                save_workspace_to_db()
                st.rerun()

        if slash_packs:
            for sp_idx, sp in enumerate(list(slash_packs)):
                sp_id = str(sp.get("id") or f"sp_{sp_idx}")
                s_c1, s_c2 = st.columns([3.2, 1])
                with s_c1:
                    st.caption(
                        f"⚡ `{html_lib.escape(str(sp.get('cmd', '/cmd')))}` ({get_persona_label(str(sp.get('persona', 'general')), locale)}) — {html_lib.escape(str(sp.get('template', ''))[:85])}"
                    )
                with s_c2:
                    if st.button(t["delete_lbl"], key=f"del_sp_{sp_id}_{sp_idx}", use_container_width=True):
                        slash_packs.pop(sp_idx)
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
        mem_p1, mem_p2 = st.columns(2)
        with mem_p1:
            if st.button(t["clear_history_btn"], use_container_width=True, key="btn_clear_server_db"):
                clear_workspace_in_db()
                st.session_state.vesper_threads = _default_threads()
                st.session_state.vesper_active_thread = "thread_welcome"
                st.session_state.pop("vesper_last_saved_at", None)
                st.session_state.pop("vesper_browser_last_pushed_hash", None)
                st.session_state["vesper_browser_pending_clear"] = True
                st.rerun()
        with mem_p2:
            if st.button(t["tut_open_btn"], use_container_width=True, key="btn_mem_open_tutorial"):
                st.session_state["vesper_tutorial_step"] = 0
                st.session_state["vesper_tutorial_open"] = True
                st.session_state.vesper_active_view = "chat"
                st.rerun()

        st.markdown("---")
        st.markdown(f"### {t['bv_title']}")
        st.caption(t["bv_desc"])
        old_bv = bool(prefs.get("browser_vault_sync", True))
        new_bv = st.toggle(t["bv_toggle"], value=old_bv, key="toggle_browser_vault_sync")
        prefs["browser_vault_sync"] = new_bv
        if new_bv != old_bv:
            save_workspace_to_db()
            if new_bv:
                st.session_state["vesper_browser_force_push"] = True
            st.rerun()
        st.caption((t["bv_status_on"] if new_bv else t["bv_status_off"]).format(ws=get_active_workspace_id()))
        bv_c1, bv_c2, bv_c3 = st.columns(3)
        with bv_c1:
            if st.button(t["bv_push_btn"], use_container_width=True, key="btn_bv_push"):
                st.session_state["vesper_browser_force_push"] = True
                st.session_state.pop("vesper_browser_last_pushed_hash", None)
                st.rerun()
        with bv_c2:
            if st.button(t["bv_pull_btn"], use_container_width=True, key="btn_bv_pull"):
                st.session_state["vesper_browser_manual_pull"] = True
                st.session_state["vesper_browser_pull_done"] = False
                st.session_state["vesper_browser_bridge_armed"] = False
                st.rerun()
        with bv_c3:
            if st.button(t["bv_clear_btn"], use_container_width=True, key="btn_bv_clear"):
                st.session_state["vesper_browser_pending_clear"] = True
                st.rerun()

        st.markdown("---")
        st.markdown(f"### {t['wf_win_title']}")
        st.caption(t["wf_win_desc"])
        w_nonce = int(st.session_state.get("vesper_winfs_nonce", 0))
        with st.container():
            st.markdown("<span class='vesper-winfs-bridge-hook' style='display:none;'></span>", unsafe_allow_html=True)
            winfs_raw = st.text_area(
                "__vesper_winfs_bridge__",
                value="",
                key=f"vesper_winfs_bridge_ta_{w_nonce}",
                label_visibility="collapsed",
            )
            winfs_apply = st.button("__VESPER_WINFS_APPLY__", key=f"vesper_winfs_apply_btn_{w_nonce}")

        if winfs_apply and (winfs_raw or "").strip():
            ok_w, msg_w = restore_workspace_from_json(winfs_raw.strip())
            st.session_state["vesper_winfs_nonce"] = w_nonce + 1
            if ok_w:
                st.session_state["vesper_browser_restored_banner"] = True
                st.success(msg_w)
                st.rerun()
            else:
                st.error(msg_w)

        backup_str = build_workspace_backup_json()
        threads_md_map: Dict[str, str] = {}
        for tid_m, th_m in persist_threads.items():
            raw_t = str(th_m.get("title") or tid_m)
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", _to_ascii_latin(raw_t)).strip("_")[:48] or "chat"
            fname_md = f"{slug}_{re.sub(r'[^a-zA-Z0-9_-]+', '', str(tid_m))[:12]}.md"
            threads_md_map[fname_md] = export_thread_markdown(th_m)

        components.html(_build_windows_folder_sync_html(backup_str, threads_md_map, w_nonce), height=146)
        st.download_button(
            label="📦 Stiahnuť kompletný balík pre Windows priečinok (.zip s .json + .md)",
            data=_build_windows_folder_zip_bytes(backup_str, threads_md_map),
            file_name=f"vesper_windows_mirror_{datetime.now().strftime('%Y%m%d_%H%M')}.zip",
            mime="application/zip",
            use_container_width=True,
            key="dl_win_mirror_zip",
        )

        st.markdown("---")
        st.markdown(f"### {t['backup_title']}")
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

    # Firemný Brand Kit (#10)
    st.markdown("---")
    st.markdown(f"### {t['brand_title']}")
    st.caption(t["brand_desc"])
    bk = st.session_state.setdefault(
        "vesper_brand_kit",
        {"enabled": False, "name": "", "primary": "#1E293B", "accent": "#F59E0B", "tone": "Modern, crisp, executive"},
    )
    old_bk = dict(bk)
    bk_c1, bk_c2, bk_c3, bk_c4 = st.columns([1.4, 1.4, 0.8, 0.8])
    with bk_c1:
        bk["enabled"] = st.checkbox(t["brand_enable_lbl"], value=bool(bk.get("enabled", False)), key="bk_enabled_chk")
    with bk_c2:
        bk["name"] = st.text_input(t["brand_name_lbl"], value=str(bk.get("name") or ""), key="bk_name_inp")
    with bk_c3:
        if hasattr(st, "color_picker"):
            bk["primary"] = st.color_picker(t["brand_primary_lbl"], value="#" + _norm_hex_no_hash(str(bk.get("primary") or "#1E293B"), "1E293B"), key="bk_prim_cp")
        else:
            bk["primary"] = st.text_input(t["brand_primary_lbl"], value=str(bk.get("primary") or "#1E293B"), key="bk_prim_cp")
    with bk_c4:
        if hasattr(st, "color_picker"):
            bk["accent"] = st.color_picker(t["brand_accent_lbl"], value="#" + _norm_hex_no_hash(str(bk.get("accent") or "#F59E0B"), "F59E0B"), key="bk_acc_cp")
        else:
            bk["accent"] = st.text_input(t["brand_accent_lbl"], value=str(bk.get("accent") or "#F59E0B"), key="bk_acc_cp")

    bk["tone"] = st.text_input(t["brand_tone_lbl"], value=str(bk.get("tone") or "Modern, crisp, executive"), key="bk_tone_inp")
    if bk != old_bk:
        save_workspace_to_db()

    bk_logo_up = st.file_uploader(t["brand_logo_lbl"], type=["png", "jpg", "jpeg", "webp"], key="bk_logo_up")
    if bk_logo_up is not None and st.button(t["brand_extract_btn"], key="btn_bk_extract"):
        ex_keys = get_all_gemini_api_keys()
        if ex_keys:
            extracted = _extract_brand_kit_from_image(ex_keys, bk_logo_up.getvalue(), bk_logo_up.type or "image/png")
            if extracted:
                bk.update(extracted)
                bk["enabled"] = True
                save_workspace_to_db()
                st.rerun()

    # Obľúbené uložené odpovede (Bookmarks)
    st.markdown("---")
    st.markdown(f"### ★ {t['bookmarks_title']}")
    bookmarks = st.session_state.setdefault("vesper_bookmarks", [])
    if not bookmarks:
        st.info(t["bookmarks_empty"])
    else:
        for bm_idx, bm in enumerate(bookmarks):
            bm_id = str(bm.get("id") or f"bm_{bm_idx}")
            bm_c1, bm_c2 = st.columns([4.4, 0.9])
            with bm_c1:
                st.markdown(
                    f"""
                    <div class="vesper-card" style="margin-bottom:8px;">
                        <div style="font-size:0.86rem; font-weight:700;">★ {html_lib.escape(str(bm.get('thread_title', 'Vesper')))} <span class="font-mono" style="font-size:0.74rem; color:var(--v-accent-text);">· {get_persona_label(str(bm.get('persona', 'general')), locale)}</span></div>
                        <div style="font-size:0.82rem; color:var(--v-text-sec); margin-top:4px; line-height:1.45;">{html_lib.escape(str(bm.get('snippet', ''))[:320])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with bm_c2:
                if st.button(t["delete_lbl"], key=f"del_bm_{bm_id}_{bm_idx}", use_container_width=True):
                    bookmarks.pop(bm_idx)
                    save_workspace_to_db()
                    st.rerun()

    # Smart Knowledge Graph (#13)
    st.markdown("---")
    st.markdown(f"### {t['kg_title']}")
    st.caption(t["kg_desc"])
    components.html(
        _build_knowledge_graph_html(persist_threads, knowledge, bookmarks),
        height=415,
    )

    # Analytika rýchlosti a používania modelov
    st.markdown("---")
    st.markdown(f"### {t['analytics_title']}")
    usage_stats = compute_usage_analytics(threads, st.session_state.get("vesper_usage_log", []))
    if usage_stats["total_count"] == 0:
        st.info(t["analytics_empty"])
    else:
        ak1, ak2, ak3, ak4 = st.columns(4)
        a_cards = [
            (ak1, str(usage_stats["total_count"]), t["analytics_total"]),
            (ak2, f"{usage_stats['avg_latency']:.2f}s", t["analytics_avg_lat"]),
            (ak3, f"{usage_stats['min_latency']:.2f}s", t["analytics_fast_lat"]),
            (ak4, str(usage_stats["top_model"])[:22], t["analytics_top_model"]),
        ]
        for col, val, label in a_cards:
            with col:
                st.markdown(
                    f"""
                    <div class="vesper-metric-box">
                        <div class="vesper-metric-value" style="font-size:1.25rem;">{html_lib.escape(val)}</div>
                        <div class="vesper-metric-label">{html_lib.escape(label)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        ch_c1, ch_c2 = st.columns(2)
        with ch_c1:
            st.caption(t["analytics_chart_cnt"])
            cnt_labels = [m for m, _ in usage_stats["model_counts"]]
            cnt_vals = [float(c) for _, c in usage_stats["model_counts"]]
            components.html(
                build_csv_chart_html(cnt_labels, cnt_vals, "bar", t["analytics_total"], "dark"),
                height=355,
            )
        with ch_c2:
            st.caption(t["analytics_chart_lat"])
            lat_labels = [m for m, _ in usage_stats["model_avg_latencies"]]
            lat_vals = [float(v) for _, v in usage_stats["model_avg_latencies"]]
            components.html(
                build_csv_chart_html(lat_labels, lat_vals, "bar", "s", "dark"),
                height=355,
            )

        st.caption(t["analytics_recent"])
        recent_rows = [
            {
                "Time": datetime.fromtimestamp(float(r.get("ts", time.time()))).strftime("%Y-%m-%d %H:%M"),
                "Model": str(r.get("model", "")),
                "Latency (s)": float(r.get("latency_sec", 0.0)),
                "Mode": str(r.get("mode", "chat")),
            }
            for r in usage_stats["recent_rows"]
        ]
        if HAS_PANDAS and pd is not None and hasattr(st, "dataframe"):
            st.dataframe(pd.DataFrame(recent_rows), use_container_width=True, hide_index=True)
        else:
            st.table(recent_rows)


def render_feedback_view(locale: str) -> None:
    """Pohľad Spätnej väzby s odoslaním na tomasgrno1@outlook.com a zálohou mailto/txt."""
    t = get_i18n(locale)
    st.markdown(f"<h2 class='vesper-display'>{t['fb_title']}</h2>", unsafe_allow_html=True)
    st.caption(t["fb_desc"])

    with st.container(border=True):
        fb_cat = st.selectbox(
            t["fb_cat_lbl"],
            options=["Bug / Chyba", "Nápad / Feature", "Výkon / Audio TTS", "UI / Dizajn", "Iné / Other"],
            key="fb_cat_sel",
        )
        fb_subj = st.text_input(t["fb_subj_lbl"], key="fb_subj_inp")
        fb_msg = st.text_area(t["fb_msg_lbl"], height=160, key="fb_msg_ta")
        fb_email = st.text_input(t["fb_email_lbl"], placeholder="name@example.com", key="fb_email_inp")
        fb_diag = st.checkbox(t["fb_diag_chk"], value=True, key="fb_diag_chk_box")

        diag_text = ""
        if fb_diag:
            diag = inspect_secrets_diagnostics()
            prefs = st.session_state.get("vesper_prefs", {})
            diag_text = (
                f"model={prefs.get('model', DEFAULT_MODEL)} | fast={prefs.get('fast_mode', True)} | "
                f"locale={locale} | keys={diag.get('total_keys', 0)} | "
                f"tts_err={st.session_state.get('vesper_last_tts_error', 'none')}"
            )

        if st.button(t["fb_send_btn"], type="primary", use_container_width=True, key="btn_fb_send"):
            if not fb_msg.strip():
                st.warning(t["fb_msg_lbl"])
            else:
                res = _send_feedback_email(fb_cat, fb_subj, fb_msg, fb_email, diag_text)
                log_list = st.session_state.setdefault("vesper_feedback_log", [])
                log_list.insert(
                    0,
                    {
                        "ts": time.time(),
                        "category": fb_cat,
                        "subject": fb_subj.strip() or "Feedback",
                        "message": fb_msg.strip()[:1200],
                        "method": res.get("method", "mailto"),
                        "target": FEEDBACK_TARGET_EMAIL,
                    },
                )
                st.session_state["vesper_feedback_log"] = log_list[:30]
                save_workspace_to_db()
                if res.get("ok"):
                    st.success(t["fb_sent_ok"])
                else:
                    st.info(t["fb_mailto_note"])

        st.markdown("---")
        mailto_url = _build_feedback_mailto_url(fb_cat, fb_subj, fb_msg, fb_email, diag_text)
        fc1, fc2 = st.columns([2.2, 1.0])
        with fc1:
            if hasattr(st, "link_button"):
                st.link_button(t["fb_mailto_btn"], url=mailto_url, use_container_width=True)
            else:
                st.markdown(f"[{t['fb_mailto_btn']}]({mailto_url})")
        with fc2:
            txt_backup = (
                f"To: {FEEDBACK_TARGET_EMAIL}\n"
                f"Category: {fb_cat}\nSubject: {fb_subj}\nFrom: {fb_email}\n\n"
                f"{fb_msg}\n\n{diag_text}"
            ).encode("utf-8")
            st.download_button(
                label="⬇️ .txt",
                data=txt_backup,
                file_name="vesper_feedback.txt",
                mime="text/plain",
                use_container_width=True,
                key="dl_fb_txt",
            )

    fb_history = st.session_state.get("vesper_feedback_log") or []
    if fb_history:
        st.markdown("---")
        with st.expander(f"📋 Sent log ({len(fb_history)})", expanded=False):
            for item in fb_history[:10]:
                ts_lbl = datetime.fromtimestamp(float(item.get("ts", time.time()))).strftime("%Y-%m-%d %H:%M")
                st.markdown(
                    f"**[{item.get('category', '')}] {item.get('subject', '')}** · `{ts_lbl}` · `{item.get('method', '')}`\n\n"
                    f"{str(item.get('message', ''))[:260]}"
                )
                st.markdown("---")


def get_tutorial_cards(locale: str) -> List[Dict[str, str]]:
    """Vráti presne 20 interaktívnych kartičiek úvodného tutoriálu Vesperu."""
    sk_cards: List[Dict[str, str]] = [
        {
            "icon": "👋",
            "cat": "1 · Základ",
            "title": "Vitajte vo Vespere",
            "desc": "Vesper je váš jednotný AI pracovný priestor poháňaný modelmi Gemini. Automaticky rozpozná jazyk vašej správy (11+ jazykov) a prispôsobí mu celé rozhranie aj odpovede.",
            "tip": "Napíšte prvú správu v slovenčine, češtine alebo angličtine a rozhranie sa plynule prispôsobí.",
        },
        {
            "icon": "🗂️",
            "cat": "2 · Organizácia",
            "title": "Vlákna, pripínanie a priečinky",
            "desc": "V ľavom bočnom paneli vytvoríte nové vlákna, pripnete dôležité rozhovory hviezdičkou ★ a zatriedite ich do tematických priečinkov s vyhľadávaním.",
            "tip": "V časti Pamäť a dáta si vytvoríte vlastné projektové priečinky so špecifickými pravidlami.",
        },
        {
            "icon": "🎭",
            "cat": "3 · Odborníci",
            "title": "AI Persóny na mieru",
            "desc": "Prepínajte medzi Univerzálnou AI, Architektom kódu, Kreatívnym spisovateľom, Analytikom alebo Hĺbkovým mysliteľom — alebo si vytvorte vlastné persóny.",
            "tip": "V rozbaľovacom menu priamo v chatovacom poli zmeníte persónu pre nasledujúcu odpoveď.",
        },
        {
            "icon": "🕵️",
            "cat": "4 · Súkromie",
            "title": "Inkognito režim & PII štít",
            "desc": "Inkognito vlákno sa nikdy neukladá do lokálnej databázy. Štít PII pred odoslaním automaticky zamaskuje e-maily, telefóny, IBAN aj rodné čísla.",
            "tip": "Zapnite Štít PII v ponuke ＋ pri posielaní citlivých faktúr či osobných textov.",
        },
        {
            "icon": "🌐",
            "cat": "5 · Aktuálne dáta",
            "title": "Webové vyhľadávanie & URL linky",
            "desc": "Aktivujte Webové vyhľadávanie v bočnom paneli alebo vložte odkaz na web či YouTube video priamo do správy. Vesper načíta obsah a uvedie klikateľné zdroje.",
            "tip": "Stačí prilepiť verejnú URL adresu článku k otázke — Vesper ho prečíta za vás.",
        },
        {
            "icon": "⚖️",
            "cat": "6 · Porovnanie",
            "title": "A/B Duel dvoch modelov",
            "desc": "Zapnite režim A/B a pošlite jeden prompt dvom rôznym modelom alebo persónam súčasne. Výsledky uvidíte vedľa seba a jedným klikom vyberiete víťaza.",
            "tip": "Ideálne pri náročnom programovaní, prekladoch alebo porovnaní štýlu dvoch textov.",
        },
        {
            "icon": "⚡",
            "cat": "7 · Rýchlosť",
            "title": "Prompt Optimizer & /Príkazy",
            "desc": "Rozviňte krátku myšlienku na detailný prompt cez Prompt Optimizer, alebo používajte skratky /kod, /ui, /analyza, /video či vlastné /balíčky.",
            "tip": "Napíšte pred text skratku /zhrn3 a dostanete bleskové zhrnutie v 3 presných bodoch.",
        },
        {
            "icon": "📎",
            "cat": "8 · Súbory",
            "title": "Viacero príloh: PDF, DOCX, ZIP, kód",
            "desc": "Nahrajte naraz viacero dokumentov, obrázkov, Excel/CSV tabuliek, zdrojových kódov alebo .zip archívov cez tlačidlo ＋ alebo bočný panel.",
            "tip": "Nahranú CSV tabuľku vie Vesper okamžite premeniť na prehľadný graf priamo v odpovedi.",
        },
        {
            "icon": "🎨",
            "cat": "9 · Grafika",
            "title": "Generovanie a úprava obrázkov",
            "desc": "Vytvárajte obrázky, ilustrácie a koncepty priamo v chate alebo priložte fotku a napíšte, čo na nej treba upraviť.",
            "tip": "Zapnite Režim obrázkov v menu ＋ alebo využite AI Fotolaboratórium v Knižnici promptov.",
        },
        {
            "icon": "🎥",
            "cat": "10 · Video",
            "title": "AI Video Štúdio (/video)",
            "desc": "Vytvárajte videá cez Gemini Omni / Veo alebo plynulé 60fps HTML5 animované scény s možnosťou stiahnutia do .webm videa zadarmo v prehliadači.",
            "tip": "Napíšte v chate /video a opíšte scénu, pohyb kamery a náladu, alebo otvorte Knižnicu promptov.",
        },
        {
            "icon": "🖥️",
            "cat": "11 · Artefakty",
            "title": "Štúdio Artefaktov & HTML/ZIP Export",
            "desc": "Vygenerované weby, SVG grafiky, diagramy a kód sa zobrazia v pravom paneli so živým náhľadom a exportom do .html alebo kompletného .zip projektu.",
            "tip": "Kliknutím na tlačidlo Štúdio v hornej lište kedykoľvek otvoríte alebo skryjete bočný náhľad.",
        },
        {
            "icon": "🎙️",
            "cat": "12 · Hlas",
            "title": "Vesper Live & Diktovanie hlasom",
            "desc": "Hovorte s AI naživo cez hlasovú sféru Vesper Live, diktujte správy mikrofónom alebo si dajte akúkoľvek odpoveď prečítať nahlas.",
            "tip": "Tlačidlo 🎙 Live hneď v chatovacom poli otvorí plnohodnotný hlasový rozhovor.",
        },
        {
            "icon": "🎧",
            "cat": "13 · Audio",
            "title": "Podcast Štúdio & Dabing",
            "desc": "V Knižnici promptov premeníte akýkoľvek článok či poznámky na pútavý dvojhlasný podcastový dialóg alebo profesionálny dabing skript s audiom.",
            "tip": "Skvelé na rýchle zopakovanie učiva alebo spracovanie dlhých reportov do uší.",
        },
        {
            "icon": "📊",
            "cat": "14 · Práca",
            "title": "Prezentácie (.pptx) & BI Analytik",
            "desc": "Získajte hotovú PowerPoint prezentáciu na stiahnutie na ľubovoľnú tému alebo nahrajte dáta do BI analytika pre automatické trendy a grafy.",
            "tip": "Celý rozhovor aj tabuľky môžete kedykoľvek exportovať do .pdf, .docx, .xlsx alebo .html.",
        },
        {
            "icon": "🧾",
            "cat": "15 · Financie",
            "title": "Bločky → Excel & Dane 2026",
            "desc": "Odfoťte pokladničný blok na automatické vytiahnutie položiek a súm do Excel tabuľky, alebo využite mzdovú a daňovú kalkulačku v Knižnici promptov.",
            "tip": "Vhodné na mesačné vyúčtovanie výdavkov bez ručného prepisovania súm.",
        },
        {
            "icon": "🛡️",
            "cat": "16 · Bezpečnosť",
            "title": "Anti-Scam Detektor & Audit zmlúv",
            "desc": "Skontrolujte podozrivú SMS, e-mail alebo pracovnú ponuku na znaky podvodu, alebo nahrajte zmluvu na odhalenie skrytých pokút a rizík.",
            "tip": "Pred podpísaním nájomnej zmluvy či kliknutím na platobný link ju najprv nechajte preveriť Vesperom.",
        },
        {
            "icon": "🎓",
            "cat": "17 · Vzdelávanie",
            "title": "Jazykový simulátor & Kartičky",
            "desc": "Precvičujte cudzí jazyk v realistických scenároch s okamžitými opravami, tvorte študijné kartičky alebo analyzujte zdroje v akademickom výskume.",
            "tip": "Vyskúšajte rolovú hru na letisku, pracovný pohovor alebo kaviareň v 6 svetových jazykoch.",
        },
        {
            "icon": "🎮",
            "cat": "18 · Fokus & Tvorba",
            "title": "Mini-Hry, Moodboard & To-Do Checklist",
            "desc": "Vytvorte si hrateľnú HTML5 mini-hru jedným klikom, dizajnový moodboard s farbami alebo si pod chatom organizujte úlohy s Pomodoro časovačom.",
            "tip": "Každé vlákno má vlastný ✅ zoznam úloh a 25-minútový sústredený Pomodoro časovač.",
        },
        {
            "icon": "🧠",
            "cat": "19 · Pamäť",
            "title": "Projektová pamäť, Graf & Brand Kit",
            "desc": "V sekcii Pamäť a dáta uložíte trvalé inštrukcie pre AI, nastavíte firemné farby v Brand Kite a preskúmate interaktívny Znalostný graf prepojení.",
            "tip": "Zapnutý Brand Kit automaticky ovplyvní paletu farieb v generovaných weboch aj prezentáciách.",
        },
        {
            "icon": "❓",
            "cat": "20 · Podpora",
            "title": "Get Help, Spätná väzba & Zálohy",
            "desc": "Vpravo hore máte rýchlu pomoc (Get Help) s riešením častých situácií a tlačidlo Spätná väzba. V Pamäť a dáta si stiahnete plnú zálohu do .json.",
            "tip": "Tento sprievodca je vždy po ruke v hornom menu Get Help alebo v časti Pamäť a dáta!",
        },
    ]

    cs_cards: List[Dict[str, str]] = [
        {
            "icon": "👋",
            "cat": "1 · Základ",
            "title": "Vítejte ve Vesperu",
            "desc": "Vesper je váš jednotný AI pracovní prostor poháněný modely Gemini. Automaticky rozpozná jazyk zprávy (11+ jazyků) a přizpůsobí celé rozhraní i odpovědi.",
            "tip": "Napište první zprávu česky, slovensky nebo anglicky a rozhraní se plynule přizpůsobí.",
        },
        {
            "icon": "🗂️",
            "cat": "2 · Organizace",
            "title": "Vlákna, připínání a složky",
            "desc": "V levém bočním panelu vytvoříte nová vlákna, připnete důležité konverzace hvězdičkou ★ a roztřídíte je do složek s vyhledáváním.",
            "tip": "V sekci Paměť a data si vytvoříte vlastní projektové složky se specifickými pravidly.",
        },
        {
            "icon": "🎭",
            "cat": "3 · Odborníci",
            "title": "AI Persóny na míru",
            "desc": "Přepínejte mezi Univerzální AI, Architektem kódu, Spisovatelem, Analytikem nebo Hloubkovým myslitelem — případně si vytvořte vlastní persóny.",
            "tip": "V nabídce přímo v chatovacím poli změníte persónu pro další odpověď.",
        },
        {
            "icon": "🕵️",
            "cat": "4 · Soukromí",
            "title": "Inkognito režim & PII štít",
            "desc": "Inkognito vlákno se nikdy neukládá do databáze. Štít PII před odesláním automaticky zamaskuje e-maily, telefony, IBAN i rodná čísla.",
            "tip": "Zapněte Štít PII v menu ＋ při práci s citlivými fakturami nebo osobními údaji.",
        },
        {
            "icon": "🌐",
            "cat": "5 · Aktuální data",
            "title": "Webové vyhledávání & URL odkazy",
            "desc": "Aktivujte Webové vyhledávání nebo vložte odkaz na článek či YouTube video přímo do zprávy. Vesper obsah načte a přidá zdroje.",
            "tip": "Stačí vložit veřejnou URL adresu k otázce — Vesper ji přečte za vás.",
        },
        {
            "icon": "⚖️",
            "cat": "6 · Porovnání",
            "title": "A/B Duel dvou modelů",
            "desc": "Zapněte režim A/B a pošlete jeden dotaz dvěma modelům nebo persónám současně. Výsledky uvidíte vedle sebe a vyberete vítěze.",
            "tip": "Skvělé při náročném programování, překladech nebo porovnání stylu dvou textů.",
        },
        {
            "icon": "⚡",
            "cat": "7 · Rychlost",
            "title": "Prompt Optimizer & /Příkazy",
            "desc": "Rozviňte krátkou poznámku na detailní prompt přes Prompt Optimizer nebo používejte zkratky /kod, /ui, /analyza, /video a vlastní /balíčky.",
            "tip": "Napište před text zkratku /zhrn3 a získáte okamžité shrnutí ve 3 bodech.",
        },
        {
            "icon": "📎",
            "cat": "8 · Soubory",
            "title": "Více příloh: PDF, DOCX, ZIP, kód",
            "desc": "Nahrajte najednou více dokumentů, obrázků, Excel/CSV tabulek, kódů nebo .zip archivů přes tlačítko ＋ nebo boční panel.",
            "tip": "Nahranou CSV tabulku umí Vesper hned proměnit v přehledný graf.",
        },
        {
            "icon": "🎨",
            "cat": "9 · Grafika",
            "title": "Tvorba a úprava obrázků",
            "desc": "Vytvářejte ilustrace a vizuály přímo v chatu nebo přiložte fotku a popište, jak ji upravit.",
            "tip": "Zapněte Režim obrázků v menu ＋ nebo využijte AI Fotolaboratoř v Knihovně promptů.",
        },
        {
            "icon": "🎥",
            "cat": "10 · Video",
            "title": "AI Video Studio (/video)",
            "desc": "Vytvářejte videa přes Gemini Omni / Veo nebo plynulé 60fps HTML5 animované scény s exportem do .webm zdarma v prohlížeči.",
            "tip": "Napište v chatu /video a popište scénu, kameru a atmosféru.",
        },
        {
            "icon": "🖥️",
            "cat": "11 · Artefakty",
            "title": "Studio Artefaktů & HTML/ZIP Export",
            "desc": "Vygenerované weby, SVG grafiky a kód se otevřou v pravém panelu se živým náhledem a stažením do .html nebo .zip projektu.",
            "tip": "Kliknutím na Studio v horní liště kdykoli otevřete nebo skryjete boční náhled.",
        },
        {
            "icon": "🎙️",
            "cat": "12 · Hlas",
            "title": "Vesper Live & Diktování hlasem",
            "desc": "Mluvte s AI živě přes hlasovou sféru Vesper Live, diktujte zprávy mikrofonem nebo si nechte odpověď přečíst nahlas.",
            "tip": "Tlačítko 🎙 Live v chatovacím poli vás okamžitě přepne do hlasového režimu.",
        },
        {
            "icon": "🎧",
            "cat": "13 · Audio",
            "title": "Podcast Studio & Dabing",
            "desc": "V Knihovně promptů proměníte článek nebo poznámky ve dvouhlasý podcastový dialog či voiceover skript s audiem.",
            "tip": "Ideální na rychlé zopakování látky nebo poslech dlouhých souhrnů.",
        },
        {
            "icon": "📊",
            "cat": "14 · Práce",
            "title": "Prezentace (.pptx) & BI Analytik",
            "desc": "Získejte hotovou PowerPoint prezentaci ke stažení nebo nahrajte tabulky do BI analytika pro automatické trendy a grafy.",
            "tip": "Celou konverzaci snadno exportujete do .pdf, .docx, .xlsx nebo .html.",
        },
        {
            "icon": "🧾",
            "cat": "15 · Finance",
            "title": "Účtenky → Excel & Daně 2026",
            "desc": "Vyfoťte účtenku pro automatický převod položek do Excelu nebo využijte mzdového a daňového asistenta v Knihovně promptů.",
            "tip": "Skvělé pro měsíční vyúčtování výdajů bez ručního přepisování.",
        },
        {
            "icon": "🛡️",
            "cat": "16 · Bezpečnost",
            "title": "Anti-Scam Detektor & Audit smluv",
            "desc": "Prověřte podezřelou SMS či e-mail proti phishingu, nebo nahrajte smlouvu ke kontrole skrytých pokut a rizik.",
            "tip": "Než kliknete na neznámou výzvu k platbě, nechte ji ověřit Vesperem.",
        },
        {
            "icon": "🎓",
            "cat": "17 · Vzdělávání",
            "title": "Jazykový simulátor & Kartičky",
            "desc": "Procvičujte cizí jazyk v reálných rolových dialozích s opravami, tvořte kartičky nebo pracujte s akademickou literaturou.",
            "tip": "Vyzkoušejte scénář letiště, pohovor nebo restauraci v 6 jazycích.",
        },
        {
            "icon": "🎮",
            "cat": "18 · Fokus & Tvorba",
            "title": "Mini-Hry, Moodboard & Úkoly",
            "desc": "Vytvořte hratelnou HTML5 mini-hru jedním klikem, designový moodboard nebo sledujte úkoly pod chatem s Pomodoro časovačem.",
            "tip": "Každé vlákno má vlastní ✅ seznam úkolů a 25minutový Pomodoro časovač.",
        },
        {
            "icon": "🧠",
            "cat": "19 · Paměť",
            "title": "Projektová paměť, Graf & Brand Kit",
            "desc": "V Paměť a data uložíte trvalá pravidla pro AI, nastavíte firemní Brand Kit a prozkoumáte interaktivní Znalostní graf.",
            "tip": "Zapnutý Brand Kit automaticky sladí barvy generovaných webů i prezentací.",
        },
        {
            "icon": "❓",
            "cat": "20 · Podpora",
            "title": "Get Help, Zpětná vazba & Zálohy",
            "desc": "Vpravo nahoře najdete nápovědu (Get Help) a formulář Zpětné vazby. V Paměť a data si stáhnete kompletní .json zálohu.",
            "tip": "Tento průvodce můžete kdykoli znovu spustit z Get Help nebo Paměť a data!",
        },
    ]

    en_cards: List[Dict[str, str]] = [
        {
            "icon": "👋",
            "cat": "1 · Basics",
            "title": "Welcome to Vesper",
            "desc": "Vesper is your unified AI workspace powered by Gemini. It automatically detects the language of your message (11+ languages) and adapts both the UI and replies.",
            "tip": "Send your first message in any language — Vesper switches smoothly on the fly.",
        },
        {
            "icon": "🗂️",
            "cat": "2 · Organization",
            "title": "Threads, Pinning & Folders",
            "desc": "Create conversations in the left sidebar, pin important threads with ★, search across history, and organize work into folders.",
            "tip": "Create custom project folders with dedicated system instructions inside Memory & Data.",
        },
        {
            "icon": "🎭",
            "cat": "3 · Specialists",
            "title": "Custom AI Personas",
            "desc": "Switch between General AI, Code Architect, Writer, Analyst, and Deep Thinker — or build your own specialized personas.",
            "tip": "Use the persona selector right inside the chat bar to switch roles for the next reply.",
        },
        {
            "icon": "🕵️",
            "cat": "4 · Privacy",
            "title": "Incognito Mode & PII Shield",
            "desc": "Incognito threads are never written to the local database. The PII Shield automatically masks emails, phone numbers, IBANs, and IDs before sending.",
            "tip": "Enable PII Shield under the ＋ menu whenever working with sensitive invoices or client records.",
        },
        {
            "icon": "🌐",
            "cat": "5 · Live Research",
            "title": "Web Search & URL / YouTube Links",
            "desc": "Toggle Web Search in the sidebar or paste article and YouTube links directly into your message. Vesper reads them and cites clickable sources.",
            "tip": "Paste a public URL next to your question — no manual copy-pasting needed.",
        },
        {
            "icon": "⚖️",
            "cat": "6 · Compare",
            "title": "A/B Dual-Model Duel",
            "desc": "Turn on A/B mode to run two models or personas side-by-side on the same prompt, then pick the winning answer with one click.",
            "tip": "Great for comparing code quality, translations, or tone across models.",
        },
        {
            "icon": "⚡",
            "cat": "7 · Speed",
            "title": "Prompt Optimizer & /Commands",
            "desc": "Expand rough notes into structured prompts with Prompt Optimizer, or use shortcuts like /code, /ui, /analyze, /video, and custom /packs.",
            "tip": "Prefix any long text with /bug or a custom slash command for instant structure.",
        },
        {
            "icon": "📎",
            "cat": "8 · Files",
            "title": "Multi-File Upload: PDF, DOCX, ZIP, Code",
            "desc": "Attach multiple PDFs, Word docs, spreadsheets, source code files, images, or .zip archives at once via ＋ or the sidebar.",
            "tip": "Upload a CSV file and ask Vesper for an interactive chart right inside the chat.",
        },
        {
            "icon": "🎨",
            "cat": "9 · Visuals",
            "title": "Image Generation & Editing",
            "desc": "Create illustrations, icons, and concepts directly in chat, or attach a photo and describe the edits you want.",
            "tip": "Toggle Image Mode in the ＋ menu or open AI Photo Lab in the Prompt Library.",
        },
        {
            "icon": "🎥",
            "cat": "10 · Video",
            "title": "AI Video Studio (/video)",
            "desc": "Generate videos via Gemini Omni / Veo or build smooth 60fps HTML5 animated scenes with free browser-side .webm video export.",
            "tip": "Type /video followed by your scene description, camera motion, and mood.",
        },
        {
            "icon": "🖥️",
            "cat": "11 · Artifacts",
            "title": "Artifact Studio & HTML/ZIP Export",
            "desc": "Generated websites, SVG graphics, Mermaid diagrams, and code open in the right-hand Studio with live preview and .html or .zip download.",
            "tip": "Click Studio in the top bar at any time to toggle the split-screen preview.",
        },
        {
            "icon": "🎙️",
            "cat": "12 · Voice",
            "title": "Vesper Live & Voice Dictation",
            "desc": "Talk naturally in real time via Vesper Live, dictate messages with your microphone, or listen to any reply read aloud.",
            "tip": "Hit the 🎙 Live button right inside the input bar to enter the voice orb.",
        },
        {
            "icon": "🎧",
            "cat": "13 · Audio",
            "title": "Podcast Studio & Voiceover",
            "desc": "Turn articles or notes into a two-host podcast dialogue or studio voiceover script with playable audio in the Prompt Library.",
            "tip": "Perfect for reviewing long reports or learning while commuting.",
        },
        {
            "icon": "📊",
            "cat": "14 · Productivity",
            "title": "Slide Decks (.pptx) & BI Analyst",
            "desc": "Generate downloadable PowerPoint presentations on any topic or upload business spreadsheets to the BI Analyst for instant charts.",
            "tip": "Export any thread cleanly to .pdf, .docx, .xlsx, or offline HTML Snapshot.",
        },
        {
            "icon": "🧾",
            "cat": "15 · Finance",
            "title": "Receipts → Excel & Tax Assistant",
            "desc": "Snap a receipt photo to extract line items into Excel automatically, or calculate salary & tax scenarios in the Prompt Library.",
            "tip": "Ideal for monthly expense tracking without manual data entry.",
        },
        {
            "icon": "🛡️",
            "cat": "16 · Security",
            "title": "Anti-Scam Detector & Contract Audit",
            "desc": "Check suspicious SMS messages, emails, or offers for phishing red flags, or audit contracts for hidden penalties and risks.",
            "tip": "Always run unfamiliar payment links or rental clauses through Vesper first.",
        },
        {
            "icon": "🎓",
            "cat": "17 · Learning",
            "title": "Language Simulator & Flashcards",
            "desc": "Practice foreign languages in realistic roleplay scenarios with instant corrections, build study flashcards, or organize academic research.",
            "tip": "Try airport check-in, job interview, or café roleplay in 6 world languages.",
        },
        {
            "icon": "🎮",
            "cat": "18 · Focus & Play",
            "title": "Mini-Games, Moodboard & To-Do Checklist",
            "desc": "Build playable HTML5 mini-games in one click, curate design moodboards, and track thread tasks with a built-in Pomodoro timer.",
            "tip": "Each thread includes its own ✅ To-Do checklist and a 25-minute focus timer.",
        },
        {
            "icon": "🧠",
            "cat": "19 · Memory",
            "title": "Project Memory, Knowledge Graph & Brand Kit",
            "desc": "Save persistent AI rules, configure your company Brand Kit colors, and explore your workspace via an interactive Knowledge Graph.",
            "tip": "An active Brand Kit automatically styles generated websites and slide decks.",
        },
        {
            "icon": "❓",
            "cat": "20 · Support",
            "title": "Get Help, Feedback & JSON Backups",
            "desc": "Find quick troubleshooting steps in Get Help (top right), send Feedback anytime, and download full .json backups from Memory & Data.",
            "tip": "You can replay this 20-card tour anytime from Get Help or Memory & Data!",
        },
    ]

    if locale == "sk":
        return sk_cards
    if locale == "cs":
        return cs_cards
    return en_cards


def render_onboarding_tutorial(locale: str) -> None:
    """Vykreslí interaktívny 20-kartový tutoriál pre nových používateľov s klikaním Ďalej/Späť."""
    t = get_i18n(locale)
    cards = get_tutorial_cards(locale)
    total = len(cards)
    if total == 0:
        return

    step = int(st.session_state.get("vesper_tutorial_step", 0))
    step = max(0, min(total - 1, step))
    st.session_state["vesper_tutorial_step"] = step
    card = cards[step]
    pct = int(round(((step + 1) / total) * 100))

    dots_html_parts: List[str] = []
    for i in range(total):
        if i == step:
            dots_html_parts.append(
                "<span style='display:inline-block;width:16px;height:5px;border-radius:99px;background:#2DD4BF;margin:0 2px;'></span>"
            )
        elif i < step:
            dots_html_parts.append(
                "<span style='display:inline-block;width:5px;height:5px;border-radius:50%;background:rgba(45,212,191,0.55);margin:0 2px;'></span>"
            )
        else:
            dots_html_parts.append(
                "<span style='display:inline-block;width:5px;height:5px;border-radius:50%;background:rgba(255,255,255,0.18);margin:0 2px;'></span>"
            )
    dots_html = "".join(dots_html_parts)

    _, tut_center, _ = st.columns([0.45, 4.1, 0.45])
    with tut_center:
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;">
                    <span style="font-size:0.74rem;font-weight:700;text-transform:uppercase;letter-spacing:0.08em;color:#2DD4BF;">
                        {html_lib.escape(t['tut_badge'])} · {html_lib.escape(card['cat'])}
                    </span>
                    <span class="font-mono" style="font-size:0.78rem;font-weight:600;color:#2DD4BF;">
                        {step + 1} / {total}
                    </span>
                </div>
                <div style="width:100%;height:4px;border-radius:99px;background:rgba(255,255,255,0.08);overflow:hidden;margin-bottom:14px;">
                    <div style="width:{pct}%;height:100%;background:linear-gradient(90deg,#0F766E,#2DD4BF);border-radius:99px;transition:width 0.2s ease;"></div>
                </div>
                <div style="display:flex;align-items:flex-start;gap:14px;">
                    <div style="font-size:2.1rem;line-height:1.1;flex-shrink:0;margin-top:2px;">{card['icon']}</div>
                    <div style="min-width:0;flex:1;">
                        <div class="vesper-display" style="font-size:1.22rem;font-weight:700;color:var(--v-text);margin-bottom:6px;">
                            {html_lib.escape(card['title'])}
                        </div>
                        <div style="font-size:0.92rem;line-height:1.58;color:var(--v-text-sec);">
                            {html_lib.escape(card['desc'])}
                        </div>
                    </div>
                </div>
                <div style="margin-top:13px;padding:10px 13px;border-radius:10px;border:1px solid rgba(45,212,191,0.28);background:rgba(15,118,110,0.12);font-size:0.84rem;line-height:1.48;color:var(--v-text);">
                    <strong style="color:#2DD4BF;">{html_lib.escape(t['tut_tip_lbl'])}:</strong> {html_lib.escape(card['tip'])}
                </div>
                <div style="text-align:center;margin:10px 0 6px 0;line-height:1;">
                    {dots_html}
                </div>
                """,
                unsafe_allow_html=True,
            )

            tc_prev, tc_skip, tc_next = st.columns([1.15, 1.0, 1.45])
            with tc_prev:
                if st.button(
                    t["tut_prev"],
                    disabled=(step <= 0),
                    use_container_width=True,
                    key="tut_btn_prev",
                ):
                    st.session_state["vesper_tutorial_step"] = max(0, step - 1)
                    st.rerun()
            with tc_skip:
                if st.button(
                    t["tut_skip"],
                    use_container_width=True,
                    key="tut_btn_skip",
                ):
                    st.session_state.vesper_prefs["tutorial_done"] = True
                    st.session_state["vesper_tutorial_open"] = False
                    st.session_state["vesper_tutorial_step"] = 0
                    save_workspace_to_db()
                    st.rerun()
            with tc_next:
                if step < total - 1:
                    if st.button(
                        t["tut_next"],
                        type="primary",
                        use_container_width=True,
                        key="tut_btn_next",
                    ):
                        st.session_state["vesper_tutorial_step"] = min(total - 1, step + 1)
                        st.rerun()
                else:
                    if st.button(
                        t["tut_finish"],
                        type="primary",
                        use_container_width=True,
                        key="tut_btn_finish",
                    ):
                        st.session_state.vesper_prefs["tutorial_done"] = True
                        st.session_state["vesper_tutorial_open"] = False
                        st.session_state["vesper_tutorial_step"] = 0
                        save_workspace_to_db()
                        st.rerun()


def render_help_view(locale: str) -> None:
    """Pohľad Get Help s prípadmi riešenia problémov a preklikom na Spätnú väzbu."""
    t = get_i18n(locale)
    st.markdown(f"<h2 class='vesper-display'>{t['help_title']}</h2>", unsafe_allow_html=True)
    st.caption(t["help_desc"])

    h_top1, h_top2 = st.columns(2)
    with h_top1:
        if st.button(t["help_go_fb"], type="primary", use_container_width=True, key="btn_help_to_fb_top"):
            st.session_state.vesper_active_view = "feedback"
            st.rerun()
    with h_top2:
        if st.button(t["tut_open_btn"], use_container_width=True, key="btn_help_open_tutorial"):
            st.session_state["vesper_tutorial_step"] = 0
            st.session_state["vesper_tutorial_open"] = True
            st.session_state.vesper_active_view = "chat"
            st.rerun()

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    help_cases = [
        (
            "🔑 Chýba API kľúč / Chyba kvóty (429) alebo preťaženie (503)",
            "1. Skontrolujte v bočnom paneli sekciu **Nástroje**, či je aktívny aspoň 1 kľúč (`AIzaSy...`).\n"
            "2. V Streamlit Secrets odporúčame nastaviť `GEMINI_API_KEYS` s 2–3 záložnými kľúčmi (oddelené čiarkou) — Vesper sa pri 429/503 automaticky prepne.\n"
            "3. Pri dočasnom preťažení zvoľte rýchlejší model (**Gemini Flash**) alebo zapnite **Rýchlu odpoveď (< 5s)**.",
        ),
        (
            "🔊 Chyba hlasu: \"Nepodarilo sa vytvoriť hlasovú nahrávku\"",
            "1. Hlasové čítanie používa Gemini Audio TTS model, ktorý má prísnejší denný limit.\n"
            "2. Skúste najprv kratšiu odpoveď alebo prepnite hlas v sekcii **🎙 Live**.\n"
            "3. Ak tlačidlo **Prečítať** hlási túto chybu opakovane aj na inom kľúči, odošlite nám detail cez **Spätnú väzbu** (diagnostika automaticky priloží presný kód TTS chyby).",
        ),
        (
            "📎 Nahraný súbor (.pdf, .docx, .xlsx, .zip, obrázok) sa nespracoval",
            "1. Skenované PDF bez textovej vrstvy nahrajte buď priamo ako obrázok (`.png`/`.jpg`), alebo cez nástroj **Bločky → Excel** / **Audit zmlúv**.\n"
            "2. Veľké `.zip` archívy spracúvajú textové a kódové súbory po častiach — rozbaľte ich alebo nahrajte len kľúčové súbory.\n"
            "3. Pri Excel/CSV analytike používajte štandardné tabuľky s hlavičkou v prvom riadku.",
        ),
        (
            "💾 Stratila sa história rozhovorov alebo pracujem na inom zariadení",
            "1. Vlákna sa ukladajú podľa názvu pracovného priestoru (`?ws=...` v URL adrese).\n"
            "2. Režim **Inkognito** sa zámerne nikdy neukladá do databázy — po zatvorení karty zmizne.\n"
            "3. Pre istotu si v pohľade **Pamäť & Dáta** raz týždenne stiahnite zálohu celého priestoru (`.json`).",
        ),
        (
            "⚡ Pomalá odpoveď alebo sa neotvorilo Štúdio Artefaktov",
            "1. Zapnite prepínač **Rýchla odpoveď (< 5s)** v bočnom paneli a vypnite **Webové vyhľadávanie**, ak nepotrebujete čerstvé dáta z internetu.\n"
            "2. Ak chcete vidieť HTML/SVG/kód vedľa chatu, kliknite na tlačidlo **Štúdio** v hornej lište.\n"
            "3. Pri tvorbe dlhého kódu alebo webu použite v chate príkaz `/ui` alebo `/kod`.",
        ),
        (
            "📥 Export do .pptx, .xlsx, .pdf, .ics alebo HTML Snapshotu nefunguje",
            "1. Skontrolujte, či prehliadač neblokuje automatické sťahovanie súborov z vloženého okna.\n"
            "2. Pre zdieľanie celého rozhovoru bez špeciálnych programov použite **🌐 HTML Snapshot** — otvorí sa offline v každom prehliadači.\n"
            "3. Ak konkrétny export spadne, pošlite nám typ súboru a prehliadač cez **Spätnú väzbu**.",
        ),
    ]

    for title_h, body_h in help_cases:
        with st.expander(title_h, expanded=False):
            st.markdown(body_h)

    st.markdown("---")
    st.info(f"📬 {t['fb_desc']}")
    if st.button(t["help_go_fb"], use_container_width=True, key="btn_help_to_fb_bot"):
        st.session_state.vesper_active_view = "feedback"
        st.rerun()


# ==============================================================================
# 14. HLAVNÝ PRACOVNÝ PRIESTOR (KONVERZÁCIA + SPLIT-SCREEN ŠTÚDIO)
# ==============================================================================
def render_top_navigation(locale: str, active_thread: Dict[str, Any]) -> None:
    """Vykreslí čistú hornú lištu na prepínanie pohľadov, export a Štúdio Artefaktov."""
    t = get_i18n(locale)
    active_view = st.session_state.vesper_active_view
    artifacts = collect_thread_artifacts(active_thread)
    has_msgs = bool(active_thread.get("messages"))
    has_studio = active_view == "chat" and (has_msgs or bool(artifacts))

    col_weights: List[float] = [1.05, 1.15, 1.05]
    if has_msgs:
        col_weights.append(0.82)
    if has_studio:
        col_weights.append(1.02)
    spacer_w = max(0.55, 7.6 - sum(col_weights) - 1.1)
    col_weights.extend([spacer_w, 0.52, 0.62])

    nav_cols = st.columns(col_weights, gap="small")
    idx_c = 0
    c_nav1, c_nav2, c_nav3 = nav_cols[0], nav_cols[1], nav_cols[2]
    idx_c = 3
    c_exp = nav_cols[idx_c] if has_msgs else None
    if has_msgs:
        idx_c += 1
    c_studio = nav_cols[idx_c] if has_studio else None
    if has_studio:
        idx_c += 1
    c_spacer, c_help, c_fb = nav_cols[idx_c], nav_cols[idx_c + 1], nav_cols[idx_c + 2]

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
    if c_exp is not None:
        with c_exp:
            snap_html = _export_thread_html_snapshot(active_thread, st.session_state.get("vesper_brand_kit"))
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
                    st.download_button(
                        label=t["export_html_snap"],
                        data=snap_html,
                        file_name="vesper_snapshot.html",
                        mime="text/html",
                        use_container_width=True,
                        key="btn_export_thread_snap_html",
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
    if c_studio is not None:
        with c_studio:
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
    with c_spacer:
        st.markdown("<span class='vesper-topnav-hook' style='display:none;'></span>", unsafe_allow_html=True)
    with c_help:
        if st.button(
            t["nav_help"],
            type="primary" if active_view == "help" else "secondary",
            use_container_width=False,
            key="nav_help",
        ):
            st.session_state.vesper_active_view = "help"
            st.rerun()
    with c_fb:
        if st.button(
            t["nav_feedback"],
            type="primary" if active_view == "feedback" else "secondary",
            use_container_width=False,
            key="nav_feedback",
        ):
            st.session_state.vesper_active_view = "feedback"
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
            if not active_thread.get("incognito"):
                record_model_usage(turn_record["model"], turn_record["latency_sec"], mode="live")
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
                if pending_prompt:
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
    sync_browser_vault(locale)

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
    if active_view == "feedback":
        render_feedback_view(locale)
        return
    if active_view == "help":
        render_help_view(locale)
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
            h_files = st.session_state.get("vesper_hero_file_uploader")
            if h_files:
                st.session_state["vesper_pending_hero_files"] = h_files

    hero_uploaded_file = None
    dictated_audio_clip = None

    # 1. Vykreslenie uvítacej obrazovky alebo histórie správ
    is_incognito = bool(current_thread.get("incognito", False))
    with chat_col:
        if is_incognito:
            inc_c1, inc_c2 = st.columns([4.2, 1.3])
            with inc_c1:
                st.info(t["incognito_banner"])
            with inc_c2:
                if st.button(t["incognito_exit"], use_container_width=True, key=f"btn_exit_incog_{active_id}"):
                    threads.pop(active_id, None)
                    non_incog = [k for k, v in threads.items() if not v.get("incognito")]
                    if non_incog:
                        next_tid = non_incog[0]
                        st.session_state.vesper_active_thread = next_tid
                        _write_query_params(get_active_workspace_id(), next_tid)
                        save_workspace_to_db()
                    else:
                        create_new_thread("general", locale=locale, incognito=False)
                    st.rerun()

        has_pending_turn = bool(
            str(st.session_state.get("auto_prompt") or "").strip()
            or st.session_state.get("vesper_pending_workflow")
            or st.session_state.get("vesper_pending_briefing")
        )
        tutorial_open = bool(st.session_state.get("vesper_tutorial_open", False))
        if tutorial_open and not has_pending_turn:
            render_onboarding_tutorial(locale)

        if not messages and not has_pending_turn:
            spacer_h = "3vh" if tutorial_open else "18vh"
            st.markdown(f"<div style='height: {spacer_h};'></div>", unsafe_allow_html=True)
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
                                    type=["png", "jpg", "jpeg", "webp", "pdf", "docx", "zip", "txt", "md", "py", "ts", "tsx", "js", "csv", "json", "sql", "html"],
                                    accept_multiple_files=True,
                                    key="vesper_hero_file_uploader",
                                )
                                st.checkbox(
                                    t["img_mode_toggle"],
                                    value=bool(st.session_state.get("vesper_force_image_mode", False)),
                                    key="vesper_force_image_mode",
                                )
                                ab_on_hero = st.checkbox(
                                    t["ab_toggle"],
                                    value=bool(st.session_state.get("vesper_ab_mode", False)),
                                    key="vesper_hero_ab_chk",
                                )
                                st.session_state["vesper_ab_mode"] = ab_on_hero
                                if ab_on_hero:
                                    m_ids = [m["id"] for m in SUPPORTED_MODELS]
                                    cur_b = st.session_state.get("vesper_ab_model_b", "gemini-4-neon")
                                    if cur_b not in m_ids:
                                        cur_b = "gemini-4-neon"
                                    st.session_state["vesper_ab_model_b"] = st.selectbox(
                                        t["ab_model_b_lbl"],
                                        options=m_ids,
                                        index=m_ids.index(cur_b),
                                        format_func=lambda mid: next(
                                            (m["label"] for m in SUPPORTED_MODELS if m["id"] == mid), mid
                                        ),
                                        key="vesper_hero_ab_model_b",
                                    )
                                    pb_opts = ["__same__"] + get_all_persona_keys()
                                    cur_pb = st.session_state.get("vesper_ab_persona_b", "__same__")
                                    if cur_pb not in pb_opts:
                                        cur_pb = "__same__"
                                    st.session_state["vesper_ab_persona_b"] = st.selectbox(
                                        t["ab_persona_b_lbl"],
                                        options=pb_opts,
                                        index=pb_opts.index(cur_pb),
                                        format_func=lambda pk: "Same" if pk == "__same__" else get_persona_label(pk, locale),
                                        key="vesper_hero_ab_persona_b",
                                    )
                                pii_h = st.checkbox(
                                    t["pii_toggle"],
                                    value=bool(st.session_state.get("vesper_pii_shield", False)),
                                    help=t["pii_help"],
                                    key="vesper_hero_pii_chk",
                                )
                                st.session_state["vesper_pii_shield"] = pii_h
                                h_opt_in = st.text_input(
                                    t["opt_prompt_btn"],
                                    placeholder=t["opt_prompt_ph"],
                                    key="hero_opt_draft",
                                )
                                if st.button(t["opt_apply_btn"], use_container_width=True, key="btn_hero_opt_go") and h_opt_in.strip():
                                    o_keys = get_all_gemini_api_keys()
                                    expanded_o = _optimize_prompt_with_gemini(o_keys, h_opt_in.strip(), locale=locale) if o_keys else h_opt_in.strip()
                                    st.session_state["auto_prompt"] = expanded_o or h_opt_in.strip()
                                    st.rerun()
                                if hasattr(st, "audio_input"):
                                    dictated_audio_clip = st.audio_input(
                                        t["dictate_lbl"],
                                        key="vesper_hero_dictate_mic",
                                    )
                                if st.checkbox(t["pom_title"], value=False, key="hero_pom_chk"):
                                    components.html(
                                        _build_pomodoro_widget_html(
                                            current_thread.get("todos") or [],
                                            str(current_thread.get("title") or "Focus Sprint"),
                                        ),
                                        height=195,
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
                        p_keys = get_all_persona_keys()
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
                                current_thread["folder"] = get_persona_meta(picked_p)["folder"]
                            if not is_incognito:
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

                st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
                sc_cols = st.columns(4, gap="small")
                for s_num in range(1, 5):
                    with sc_cols[s_num - 1]:
                        if st.button(t[f"hero_sugg_{s_num}"], key=f"hero_chip_{s_num}", use_container_width=True):
                            if s_num == 4:
                                current_thread["web_search"] = True
                                if not is_incognito:
                                    save_workspace_to_db()
                            st.session_state["auto_prompt"] = t[f"hero_sugg_{s_num}_prompt"]
                            st.rerun()

                if st.session_state.get("hero_show_attach", False) and not hasattr(st, "popover"):
                    hero_uploaded_file = st.file_uploader(
                        t["attach_label"],
                        type=["png", "jpg", "jpeg", "webp", "pdf", "docx", "zip", "txt", "md", "py", "ts", "tsx", "js", "csv", "json", "sql", "html"],
                        accept_multiple_files=True,
                        key="vesper_hero_file_uploader",
                    )
        else:
            # Výpis správ vo vlákne
            running_art_offset = 0
            supports_audio_autoplay = "autoplay" in inspect.signature(st.audio).parameters
            for m_idx, msg in enumerate(messages):
                is_user = msg.get("role") == "user"
                msg_content = msg.get("content", "")
                msg_uid = msg.get("id", f"m{m_idx}")
                ts_label = format_relative_time(msg.get("timestamp", time.time()), locale)

                if is_user:
                    with st.chat_message("user"):
                        if msg.get("image_bytes"):
                            st.image(msg["image_bytes"], width=280)
                        for xm in msg.get("extra_media") or []:
                            if xm.get("kind") == "image" and xm.get("bytes"):
                                st.image(xm["bytes"], width=240)
                        if msg.get("file_name") and (not msg.get("image_bytes") or msg.get("extra_media") or "," in str(msg.get("file_name", ""))):
                            st.caption(f"{t['attachment_lbl']}: {msg['file_name']}")
                        st.markdown(
                            f"<div class='vesper-user-card'>{html_lib.escape(msg_content)}</div>",
                            unsafe_allow_html=True,
                        )
                        u_cap_col, u_ed_col = st.columns([4.4, 1.0])
                        with u_cap_col:
                            st.caption(ts_label)
                        with u_ed_col:
                            if st.button(
                                t["user_edit_btn"],
                                key=f"ued_tog_{active_id}_{m_idx}",
                                use_container_width=True,
                            ):
                                ed_flag_key = f"ued_open_{active_id}_{msg_uid}"
                                st.session_state[ed_flag_key] = not st.session_state.get(ed_flag_key, False)
                        if st.session_state.get(f"ued_open_{active_id}_{msg_uid}", False):
                            edited_user_txt = st.text_area(
                                t["user_edit_btn"],
                                value=msg_content,
                                height=96,
                                key=f"ued_ta_{active_id}_{msg_uid}",
                                label_visibility="collapsed",
                            )
                            if st.button(
                                t["user_resend_btn"],
                                type="primary",
                                key=f"ued_send_{active_id}_{msg_uid}",
                            ):
                                clean_edited = edited_user_txt.strip()
                                if clean_edited:
                                    st.session_state[f"ued_open_{active_id}_{msg_uid}"] = False
                                    if msg.get("image_bytes") or msg.get("pdf_bytes") or msg.get("extra_media"):
                                        st.session_state["vesper_resend_media"] = {
                                            "image_bytes": msg.get("image_bytes"),
                                            "image_mime": msg.get("image_mime"),
                                            "pdf_bytes": msg.get("pdf_bytes"),
                                            "extra_media": list(msg.get("extra_media") or []),
                                            "file_name": msg.get("file_name"),
                                        }
                                    current_thread["messages"] = messages[:m_idx]
                                    current_thread["updated_at"] = time.time()
                                    if not is_incognito:
                                        save_workspace_to_db()
                                    st.session_state["auto_prompt"] = clean_edited
                                    st.rerun()
                            if st.button(
                                f"{t['timetravel_btn']} ({m_idx + 1}/{len(messages)})",
                                key=f"tt_u_{active_id}_{m_idx}",
                            ):
                                current_thread["messages"] = messages[: m_idx + 1]
                                current_thread["updated_at"] = time.time()
                                st.session_state[f"ued_open_{active_id}_{msg_uid}"] = False
                                if not is_incognito:
                                    save_workspace_to_db()
                                st.rerun()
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

                        ab_cands = msg.get("ab_candidates") or []
                        if ab_cands:
                            st.info(t["ab_banner"])
                            ab_cols = st.columns(len(ab_cands))
                            for c_i, cand in enumerate(ab_cands):
                                with ab_cols[c_i]:
                                    cand_model = cand.get("model", f"Model {c_i + 1}")
                                    cand_lat = cand.get("latency_sec", 0.0)
                                    cand_txt = cand.get("content", "")
                                    cand_p = cand.get("persona")
                                    p_tag = f" · {get_persona_label(cand_p, locale)}" if cand_p and cand_p != p_key else ""
                                    with st.container(border=True):
                                        st.caption(f"**{'A' if c_i == 0 else 'B'} · {cand_model}{p_tag}** · {cand_lat:.1f}s")
                                        st.markdown(cand_txt or "-")
                                        if st.button(
                                            t["ab_choose_btn"],
                                            type="primary" if c_i == 0 else "secondary",
                                            use_container_width=True,
                                            key=f"ab_pick_{active_id}_{m_idx}_{c_i}",
                                        ):
                                            msg["content"] = cand_txt
                                            msg["used_model"] = cand_model
                                            msg["latency_sec"] = cand_lat
                                            if cand_p:
                                                msg["persona"] = cand_p
                                            msg.pop("ab_candidates", None)
                                            current_thread["updated_at"] = time.time()
                                            if not is_incognito:
                                                save_workspace_to_db()
                                            updated_arts = collect_thread_artifacts(current_thread)
                                            if updated_arts:
                                                st.session_state.vesper_active_artifact_idx = len(updated_arts) - 1
                                                new_msg_arts = extract_artifacts_from_text(cand_txt)
                                                if prefs.get("auto_studio", True) and any(
                                                    a["kind"] in ("html", "svg", "csv", "mermaid")
                                                    for a in new_msg_arts
                                                ):
                                                    st.session_state.vesper_show_studio = True
                                            st.rerun()
                        else:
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

                            if msg.get("video_bytes"):
                                if hasattr(st, "video"):
                                    st.video(msg["video_bytes"])
                                st.download_button(
                                    label=t["vidgen_dl"],
                                    data=msg["video_bytes"],
                                    file_name=f"vesper_video_{m_idx + 1}.mp4",
                                    mime=msg.get("video_mime") or "video/mp4",
                                    key=f"dl_gen_vid_{m_idx}",
                                )

                            st.markdown(answer_txt or msg_content)

                            # Citované webové zdroje a načítané URL odkazy
                            sources = msg.get("sources") or []
                            if sources:
                                links_html = "".join(
                                    f"<a class='vesper-source-link' href='{s.get('url', '#')}' target='_blank' rel='noopener noreferrer'>[{i + 1}] {html_lib.escape(s.get('title', 'Web')[:34])}</a>"
                                    for i, s in enumerate(sources)
                                )
                                st.markdown(
                                    f"<div style='margin-top:8px; font-size:0.74rem; color:var(--v-text-sec); font-weight:600;'>{t['sources_title']}</div>{links_html}",
                                    unsafe_allow_html=True,
                                )

                            # Ak správa obsahuje artefakty, pridáme tlačidlo na otvorenie v Štúdiu
                            msg_arts = extract_artifacts_from_text(msg_content, msg_id=msg_uid)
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

                            # Rýchle následné akcie pod dokončenou odpoveďou (2 čisté riadky)
                            if msg_content.strip():
                                a1, a2, a3, a4 = st.columns([0.95, 1.0, 1.35, 1.0])
                                with a1:
                                    if st.button(t["copy_btn"], use_container_width=True, key=f"cp_{m_idx}"):
                                        k_show = f"show_raw_{m_idx}"
                                        st.session_state[k_show] = not st.session_state.get(k_show, False)
                                with a2:
                                    if st.button(t["simp_btn"], use_container_width=True, key=f"sim_{m_idx}"):
                                        st.session_state.auto_prompt = t["simp_prompt"]
                                        st.rerun()
                                with a3:
                                    if st.button(t["audit_btn"], use_container_width=True, key=f"audit_{m_idx}"):
                                        st.session_state.auto_prompt = t["audit_prompt"]
                                        st.session_state["audit_next_turn"] = True
                                        st.rerun()
                                with a4:
                                    if st.button(t["todo_btn"], use_container_width=True, key=f"todo_btn_{active_id}_{m_idx}"):
                                        extracted_tasks = _extract_action_items(answer_txt or msg_content)
                                        todo_list = current_thread.setdefault("todos", [])
                                        existing_low = {str(td.get("text", "")).strip().lower() for td in todo_list}
                                        base_ts = int(time.time() * 1000)
                                        for t_i, t_txt in enumerate(extracted_tasks):
                                            if t_txt.strip() and t_txt.strip().lower() not in existing_low:
                                                existing_low.add(t_txt.strip().lower())
                                                todo_list.append({"id": f"td_{base_ts}_{t_i}", "text": t_txt.strip(), "done": False})
                                        if not is_incognito:
                                            save_workspace_to_db()
                                        st.rerun()

                                b1, b2, b3, b4, b5 = st.columns([0.95, 1.15, 1.0, 1.05, 0.95])
                                with b1:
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
                                            st.markdown("---")
                                            if st.button(
                                                f"{t['timetravel_btn']} ({m_idx + 1}/{len(messages)})",
                                                use_container_width=True,
                                                key=f"tt_a_{active_id}_{m_idx}",
                                            ):
                                                current_thread["messages"] = messages[: m_idx + 1]
                                                current_thread["updated_at"] = time.time()
                                                if not is_incognito:
                                                    save_workspace_to_db()
                                                st.rerun()
                                with b2:
                                    prev_u_idx = None
                                    for rev_i in range(m_idx - 1, -1, -1):
                                        if messages[rev_i].get("role") == "user":
                                            prev_u_idx = rev_i
                                            break
                                    if prev_u_idx is not None and st.button(
                                        t["regen_btn"],
                                        use_container_width=True,
                                        key=f"regen_{active_id}_{m_idx}",
                                    ):
                                        prev_u = messages[prev_u_idx]
                                        if prev_u.get("image_bytes") or prev_u.get("pdf_bytes") or prev_u.get("extra_media"):
                                            st.session_state["vesper_resend_media"] = {
                                                "image_bytes": prev_u.get("image_bytes"),
                                                "image_mime": prev_u.get("image_mime"),
                                                "pdf_bytes": prev_u.get("pdf_bytes"),
                                                "extra_media": list(prev_u.get("extra_media") or []),
                                                "file_name": prev_u.get("file_name"),
                                            }
                                        current_thread["messages"] = messages[:prev_u_idx]
                                        current_thread["updated_at"] = time.time()
                                        if not is_incognito:
                                            save_workspace_to_db()
                                        st.session_state["auto_prompt"] = prev_u.get("content", "")
                                        st.rerun()
                                with b3:
                                    if st.button(
                                        t["branch_btn"],
                                        use_container_width=True,
                                        key=f"branch_{active_id}_{m_idx}",
                                    ):
                                        new_bid = f"{'incog' if is_incognito else 'thread'}_{int(time.time() * 1000)}"
                                        base_title = current_thread.get("title", "Vesper")[:36]
                                        st.session_state.vesper_threads[new_bid] = {
                                            "id": new_bid,
                                            "title": f"{base_title} ({t['branch_suffix']})",
                                            "persona": current_thread.get("persona", "general"),
                                            "folder": current_thread.get("folder", "engineering"),
                                            "pinned": False,
                                            "web_search": bool(current_thread.get("web_search", False)),
                                            "incognito": is_incognito,
                                            "created_at": time.time(),
                                            "updated_at": time.time(),
                                            "messages": [dict(m_item) for m_item in messages[: m_idx + 1]],
                                        }
                                        st.session_state.vesper_active_thread = new_bid
                                        st.session_state.vesper_active_view = "chat"
                                        if not is_incognito:
                                            _write_query_params(get_active_workspace_id(), new_bid)
                                            save_workspace_to_db()
                                        st.rerun()
                                with b4:
                                    tts_cache_key = f"{active_id}:{msg_uid}"
                                    if st.button(
                                        t["tts_read_btn"],
                                        use_container_width=True,
                                        key=f"tts_btn_{active_id}_{m_idx}",
                                    ):
                                        tts_keys = get_all_gemini_api_keys()
                                        if not tts_keys:
                                            st.warning(t["tts_err"])
                                        else:
                                            with st.spinner(t["tts_spinner"]):
                                                wav_data = synthesize_reply_tts_across_keys(
                                                    tts_keys,
                                                    answer_txt or msg_content,
                                                    prefs.get("live_voice", "Zephyr"),
                                                )
                                            if wav_data:
                                                st.session_state.vesper_tts_cache[tts_cache_key] = wav_data
                                            else:
                                                st.warning(t["tts_err"])
                                                last_tts_err = st.session_state.get("vesper_last_tts_error", "")
                                                if last_tts_err:
                                                    st.caption(last_tts_err)
                                with b5:
                                    bm_key = f"{active_id}:{msg_uid}"
                                    bm_list = st.session_state.setdefault("vesper_bookmarks", [])
                                    is_bm = any(str(item.get("id")) == bm_key for item in bm_list)
                                    if st.button(
                                        t["bm_saved_btn"] if is_bm else t["bm_btn"],
                                        use_container_width=True,
                                        key=f"bm_btn_{active_id}_{m_idx}",
                                    ):
                                        if is_bm:
                                            st.session_state.vesper_bookmarks = [
                                                item for item in bm_list if str(item.get("id")) != bm_key
                                            ]
                                        else:
                                            snippet = _strip_markdown_for_doc(answer_txt or msg_content)[:400]
                                            bm_list.insert(
                                                0,
                                                {
                                                    "id": bm_key,
                                                    "thread_id": active_id,
                                                    "thread_title": current_thread.get("title", "Vesper"),
                                                    "persona": p_key,
                                                    "snippet": snippet,
                                                    "ts": time.time(),
                                                },
                                            )
                                        if not is_incognito:
                                            save_workspace_to_db()
                                        st.rerun()

                                if st.session_state.get(f"show_raw_{m_idx}", False):
                                    st.code(answer_txt or msg_content, language="markdown")

                                # Prehrávač hlasu sa zobrazí VÝHRADNE po tom, čo si používateľ klikne na Prečítať
                                cached_tts_wav = st.session_state.vesper_tts_cache.get(f"{active_id}:{msg_uid}")
                                if cached_tts_wav:
                                    tts_audio_kw: Dict[str, Any] = {"format": "audio/wav"}
                                    if supports_audio_autoplay:
                                        tts_audio_kw["autoplay"] = False
                                    st.audio(cached_tts_wav, **tts_audio_kw)

            # Akčný Checklist úloh vlákna (ak existujú extrahované alebo pridané úlohy)
            thread_todos = current_thread.get("todos") or []
            if thread_todos:
                done_n = sum(1 for td in thread_todos if td.get("done"))
                with st.expander(f"{t['todo_title']} ({done_n}/{len(thread_todos)})", expanded=True):
                    td_changed = False
                    for ti, td in enumerate(thread_todos):
                        prev_d = bool(td.get("done", False))
                        new_d = st.checkbox(
                            str(td.get("text", "")),
                            value=prev_d,
                            key=f"td_chk_{active_id}_{td.get('id', ti)}_{ti}",
                        )
                        if new_d != prev_d:
                            td["done"] = new_d
                            td_changed = True
                    if td_changed and not is_incognito:
                        save_workspace_to_db()
                    add_c1, add_c2, add_c3 = st.columns([3.2, 0.9, 1.3])
                    with add_c1:
                        new_td_txt = st.text_input(
                            t["todo_add_ph"],
                            placeholder=t["todo_add_ph"],
                            label_visibility="collapsed",
                            key=f"td_new_inp_{active_id}",
                        )
                    with add_c2:
                        if st.button("＋", key=f"td_add_go_{active_id}", use_container_width=True) and new_td_txt.strip():
                            thread_todos.append(
                                {
                                    "id": f"td_{int(time.time() * 1000)}",
                                    "text": new_td_txt.strip(),
                                    "done": False,
                                }
                            )
                            if not is_incognito:
                                save_workspace_to_db()
                            st.rerun()
                    with add_c3:
                        if st.button(t["todo_clear_done"], key=f"td_clr_{active_id}", use_container_width=True):
                            current_thread["todos"] = [td for td in thread_todos if not td.get("done")]
                            if not is_incognito:
                                save_workspace_to_db()
                            st.rerun()
                    if st.checkbox(t["pom_title"], value=False, key=f"td_pom_chk_{active_id}"):
                        components.html(
                            _build_pomodoro_widget_html(
                                thread_todos,
                                str(current_thread.get("title") or "Focus Sprint"),
                            ),
                            height=195,
                        )

            # Lišta rýchlych nástrojov tesne nad písacím poľom: A/B duel + Obrázok + Anonymizér + Optimizer + Pomodoro + Diktovanie + Live
            c_chat_ab, c_chat_ab_b, c_chat_img, c_chat_pii, c_chat_opt, c_chat_pom, c_chat_dict, c_chat_live = st.columns([0.9, 1.25, 1.0, 1.1, 0.9, 0.85, 0.85, 0.9])
            with c_chat_ab:
                ab_on_chat = st.checkbox(
                    t["ab_toggle"],
                    value=bool(st.session_state.get("vesper_ab_mode", False)),
                    key="vesper_chat_ab_chk",
                )
                st.session_state["vesper_ab_mode"] = ab_on_chat
            with c_chat_ab_b:
                if ab_on_chat:
                    m_ids = [m["id"] for m in SUPPORTED_MODELS]
                    cur_b = st.session_state.get("vesper_ab_model_b", "gemini-4-neon")
                    if cur_b not in m_ids:
                        cur_b = "gemini-4-neon"
                    st.session_state["vesper_ab_model_b"] = st.selectbox(
                        t["ab_model_b_lbl"],
                        options=m_ids,
                        index=m_ids.index(cur_b),
                        format_func=lambda mid: next(
                            (m["label"] for m in SUPPORTED_MODELS if m["id"] == mid), mid
                        ),
                        label_visibility="collapsed",
                        key="vesper_chat_ab_model_b",
                    )
                    pb_opts_c = ["__same__"] + get_all_persona_keys()
                    cur_pb_c = st.session_state.get("vesper_ab_persona_b", "__same__")
                    if cur_pb_c not in pb_opts_c:
                        cur_pb_c = "__same__"
                    st.session_state["vesper_ab_persona_b"] = st.selectbox(
                        t["ab_persona_b_lbl"],
                        options=pb_opts_c,
                        index=pb_opts_c.index(cur_pb_c),
                        format_func=lambda pk: f"B: Same" if pk == "__same__" else f"B: {get_persona_label(pk, locale)}",
                        label_visibility="collapsed",
                        key="vesper_chat_ab_persona_b",
                    )
            with c_chat_img:
                st.checkbox(
                    t["img_mode_toggle"],
                    value=bool(st.session_state.get("vesper_force_image_mode", False)),
                    key="vesper_force_image_mode",
                )
            with c_chat_pii:
                pii_chat = st.checkbox(
                    t["pii_toggle"],
                    value=bool(st.session_state.get("vesper_pii_shield", False)),
                    help=t["pii_help"],
                    key="vesper_chat_pii_chk",
                )
                st.session_state["vesper_pii_shield"] = pii_chat
            with c_chat_opt:
                if hasattr(st, "popover"):
                    with st.popover(t["opt_prompt_btn"], use_container_width=True):
                        c_opt_draft = st.text_area(
                            t["opt_prompt_ph"],
                            height=85,
                            key="chat_opt_draft",
                            label_visibility="collapsed",
                        )
                        if st.button(t["opt_prompt_btn"], use_container_width=True, key="btn_chat_opt_expand") and c_opt_draft.strip():
                            o_keys_c = get_all_gemini_api_keys()
                            st.session_state["vesper_opt_preview"] = (
                                _optimize_prompt_with_gemini(o_keys_c, c_opt_draft.strip(), locale=locale)
                                if o_keys_c
                                else c_opt_draft.strip()
                            )
                        opt_prev = st.session_state.get("vesper_opt_preview", "")
                        if opt_prev:
                            opt_edited = st.text_area(
                                "Optimized",
                                value=opt_prev,
                                height=110,
                                key="chat_opt_preview_ta",
                                label_visibility="collapsed",
                            )
                            if st.button(t["opt_apply_btn"], type="primary", use_container_width=True, key="btn_chat_opt_send"):
                                st.session_state["auto_prompt"] = opt_edited.strip() or opt_prev
                                st.session_state.pop("vesper_opt_preview", None)
                                st.rerun()
            with c_chat_pom:
                if hasattr(st, "popover"):
                    with st.popover(t["pom_toggle"], use_container_width=True):
                        st.caption(t["pom_title"])
                        components.html(
                            _build_pomodoro_widget_html(
                                thread_todos,
                                str(current_thread.get("title") or "Focus Sprint"),
                            ),
                            height=195,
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

    # 2C. Spracovanie reťazeného mini-workflowu z Knižnice promptov
    pending_wf = st.session_state.get("vesper_pending_workflow")
    if pending_wf:
        wf_keys = get_all_gemini_api_keys()
        if not wf_keys:
            with chat_col:
                render_missing_key_banner(locale, "")
            st.stop()
        st.session_state.pop("vesper_pending_workflow", None)
        wf_seed_raw = str(pending_wf.get("seed", "")).strip()
        wf_steps = [str(s).strip() for s in (pending_wf.get("steps") or []) if str(s).strip()]
        wf_persona = pending_wf.get("persona") or current_thread.get("persona", "general")
        if wf_persona not in get_all_persona_keys():
            wf_persona = "general"
        wf_pmeta = get_persona_meta(wf_persona)
        wf_title = str(pending_wf.get("title") or "Workflow")
        current_thread["persona"] = wf_persona
        if wf_seed_raw and wf_steps:
            detected_wf_loc = detect_language_from_text(wf_seed_raw, fallback_locale=locale)
            if detected_wf_loc != locale:
                locale = detected_wf_loc
                prefs["locale"] = detected_wf_loc
                ensure_dynamic_locale_pack(detected_wf_loc, wf_keys)
                t = get_i18n(detected_wf_loc)

            url_ctx_wf, url_meta_wf, _ = enrich_prompt_with_urls(wf_seed_raw)
            prev_output = ""
            dead_snap_wf = list(st.session_state.get("vesper_dead_models", []))
            wf_model = prefs.get("model", DEFAULT_MODEL)
            wf_temp = float(prefs.get("temperature", wf_pmeta["temperature"]))
            wf_memory = "" if is_incognito else build_knowledge_context(folder_id=current_thread.get("folder"))
            wf_lang_dir = (
                f"MANDATORY RESPONSE LANGUAGE / POVINNÝ JAZYK ODPOVEDE: "
                f"Reply EXCLUSIVELY in {get_language_name(locale)} (code: {locale})."
            )
            wf_sys = "\n\n".join(
                p for p in (wf_pmeta["prompt"], wf_lang_dir, wf_memory) if p
            )

            with chat_col:
                total_s = len(wf_steps)
                for s_idx, step_instr in enumerate(wf_steps, start=1):
                    step_user_txt = (
                        f"[{wf_title} · {s_idx}/{total_s}] {step_instr}"
                        + (f"\n\n{wf_seed_raw}" if s_idx == 1 else "")
                    )
                    step_api_txt = step_user_txt
                    if s_idx == 1 and url_ctx_wf:
                        step_api_txt = f"{step_user_txt}\n\n{url_ctx_wf}"
                    elif s_idx > 1 and prev_output:
                        step_api_txt = (
                            f"{step_user_txt}\n\n"
                            f"[INITIAL INPUT]:\n{wf_seed_raw[:1500]}\n\n"
                            f"[OUTPUT FROM PREVIOUS STEP]:\n{prev_output}"
                        )

                    u_wf_msg = {
                        "id": f"wfu_{int(time.time() * 1000)}_{s_idx}",
                        "role": "user",
                        "content": step_user_txt,
                        "timestamp": time.time(),
                        "persona": wf_persona,
                    }
                    messages.append(u_wf_msg)
                    api_wf_msgs = list(messages[:-1]) + [{**u_wf_msg, "content": step_api_txt}]
                    with st.spinner(t["wf_running"].format(step=s_idx, total=total_s)):
                        wf_res = run_single_gemini_reply(
                            api_keys=wf_keys,
                            model_name=wf_model,
                            api_contents=build_api_contents(api_wf_msgs, fast_mode=False),
                            system_instruction=wf_sys,
                            web_search=bool(current_thread.get("web_search", False)),
                            temperature=wf_temp,
                            persona=wf_persona,
                            fast_mode=False,
                            dead_models_snapshot=dead_snap_wf,
                        )
                    if not wf_res.get("ok"):
                        st.error(f"**{t['api_err_prefix']}**\n\n{wf_res.get('error', '')}")
                        break
                    prev_output = wf_res.get("text", "")
                    if not is_incognito:
                        record_model_usage(
                            wf_res.get("model", wf_model),
                            wf_res.get("latency_sec", 0.0),
                            mode="workflow",
                        )
                    messages.append(
                        {
                            "id": f"wfa_{int(time.time() * 1000)}_{s_idx}",
                            "role": "assistant",
                            "content": prev_output,
                            "timestamp": time.time(),
                            "persona": wf_persona,
                            "used_model": wf_res.get("model", wf_model),
                            "latency_sec": wf_res.get("latency_sec", 0.0),
                            "sources": url_meta_wf if s_idx == 1 else [],
                        }
                    )
                if current_thread.get("title") in ("Nový rozhovor", "New thread", t["new_chat"], ""):
                    current_thread["title"] = f"{wf_title}: {generate_smart_title(wf_seed_raw, wf_keys)}"[:52]
                current_thread["updated_at"] = time.time()
                if not is_incognito:
                    save_workspace_to_db()
                st.rerun()

    # 2D. Spracovanie jednoklikového Denného / Týždenného briefingu
    pending_briefing = st.session_state.pop("vesper_pending_briefing", None)
    briefing_api_extra = ""
    briefing_pre_sources: List[Dict[str, str]] = []
    if pending_briefing and not st.session_state.get("auto_prompt"):
        b_keys = get_all_gemini_api_keys()
        if not b_keys:
            with chat_col:
                render_missing_key_banner(locale, "")
            st.stop()
        b_items = pending_briefing.get("items") or []
        current_thread["web_search"] = True
        topic_lines: List[str] = []
        urls_to_fetch: List[str] = []
        for idx_b, b_it in enumerate(b_items, start=1):
            tp = str(b_it.get("topic") or "").strip()
            u_str = str(b_it.get("url") or "").strip()
            if tp and u_str:
                topic_lines.append(f"{idx_b}. {tp} ({u_str})")
            elif tp:
                topic_lines.append(f"{idx_b}. {tp}")
            elif u_str:
                topic_lines.append(f"{idx_b}. {u_str}")
            if u_str:
                urls_to_fetch.append(u_str)
        if urls_to_fetch:
            url_ctx_b, url_meta_b, _ = enrich_prompt_with_urls(" ".join(urls_to_fetch))
            if url_ctx_b:
                briefing_api_extra = url_ctx_b
            briefing_pre_sources.extend(url_meta_b)
        if topic_lines:
            st.session_state["auto_prompt"] = (
                "Daily Briefing — research with Google Search and summarize the latest verified updates "
                "and concrete key takeaways for these watched topics and sources:\n"
                + "\n".join(topic_lines)
            )
            st.session_state["force_reply_locale"] = locale

    # 3. Spracovanie nového vstupu používateľa + automatické prepnutie jazyka
    chat_val = st.chat_input(t["chat_placeholder"]) if messages else None
    auto_val = st.session_state.pop("auto_prompt", None)
    forced_locale = st.session_state.pop("force_reply_locale", None)
    is_audit_turn = bool(st.session_state.pop("audit_next_turn", False))
    resend_media = st.session_state.pop("vesper_resend_media", None)
    pending_hero_files = st.session_state.pop("vesper_pending_hero_files", None)
    raw_prompt = chat_val or auto_val
    effective_uploaded_file = (
        (hero_uploaded_file if hero_uploaded_file else None)
        or (pending_hero_files if pending_hero_files else None)
        or (uploaded_file if uploaded_file else None)
    )

    if raw_prompt:
        available_keys = get_all_gemini_api_keys()
        if not available_keys:
            if resend_media:
                st.session_state["vesper_resend_media"] = resend_media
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
            current_thread["folder"] = get_persona_meta(target_persona)["folder"]

        # Spracovanie jedného alebo viacerých priložených súborov / .zip archívov (alebo opätovne odoslanej prílohy)
        img_bytes: Optional[bytes] = None
        img_mime: Optional[str] = None
        pdf_bytes: Optional[bytes] = None
        extra_media: List[Dict[str, Any]] = []
        attached_name: Optional[str] = None
        final_user_prompt = expanded_prompt

        if effective_uploaded_file is not None:
            img_bytes, img_mime, pdf_bytes, extra_media, file_text_blocks, attached_name = _process_uploaded_files(
                effective_uploaded_file,
                locale=locale,
            )
            if file_text_blocks:
                final_user_prompt = f"{expanded_prompt}\n\n{file_text_blocks}"
        elif isinstance(resend_media, dict):
            img_bytes = resend_media.get("image_bytes")
            img_mime = resend_media.get("image_mime")
            pdf_bytes = resend_media.get("pdf_bytes")
            extra_media = list(resend_media.get("extra_media") or [])
            attached_name = resend_media.get("file_name")

        # Automatické načítanie verejných webových odkazov a YouTube videí z textu
        url_context_text, url_loaded_sources, _ = enrich_prompt_with_urls(expanded_prompt)
        if briefing_pre_sources:
            seen_b_u = {s.get("url") for s in url_loaded_sources}
            for bs in briefing_pre_sources:
                if bs.get("url") and bs.get("url") not in seen_b_u:
                    url_loaded_sources.append(bs)
        extra_blocks = [b for b in (url_context_text, briefing_api_extra) if b]
        model_user_prompt = (
            f"{final_user_prompt}\n\n" + "\n\n".join(extra_blocks)
            if extra_blocks
            else final_user_prompt
        )
        pii_map: Dict[str, str] = {}
        if st.session_state.get("vesper_pii_shield", False):
            model_user_prompt, pii_map = _anonymize_pii_text(model_user_prompt)

        user_msg = {
            "id": f"u_{int(time.time() * 1000)}",
            "role": "user",
            "content": final_user_prompt,
            "timestamp": time.time(),
            "persona": target_persona,
            "image_bytes": img_bytes,
            "image_mime": img_mime,
            "pdf_bytes": pdf_bytes,
            "extra_media": extra_media,
            "file_name": attached_name,
        }
        messages.append(user_msg)
        current_thread["updated_at"] = time.time()

        # Automatický názov nového vlákna
        if len(messages) <= 2 or current_thread.get("title") in ("Nový rozhovor", "New thread", t["new_chat"], t["incognito_btn"], ""):
            current_thread["title"] = generate_smart_title(expanded_prompt, available_keys)

        if not is_incognito:
            _write_query_params(get_active_workspace_id(), active_id)
            save_workspace_to_db()

        force_img = bool(st.session_state.pop("vesper_force_image_mode", False))
        is_video_req = should_handle_as_video_request(raw_prompt)
        is_image_req = False if is_video_req else should_handle_as_image_request(raw_prompt, force_flag=force_img)

        with chat_col:
            with st.chat_message("user"):
                if img_bytes:
                    st.image(img_bytes, width=280)
                for xm in extra_media:
                    if xm.get("kind") == "image" and xm.get("bytes"):
                        st.image(xm["bytes"], width=240)
                if attached_name and (not img_bytes or extra_media or "," in str(attached_name)):
                    st.caption(f"{t['attachment_lbl']}: {attached_name}")
                st.markdown(f"<div class='vesper-user-card'>{html_lib.escape(final_user_prompt)}</div>", unsafe_allow_html=True)
                if url_loaded_sources:
                    loaded_titles = ", ".join(s.get("title", s.get("url", ""))[:32] for s in url_loaded_sources)
                    st.caption(f"🌐 {t['url_loaded_lbl']}: {loaded_titles}")
                if pii_map:
                    st.caption(f"🛡️ PII Shield: {', '.join(pii_map.keys())}")

            # Vetva 0: Generovanie videa priamo v chate (/video alebo príkaz na tvorbu videa)
            if is_video_req:
                with st.chat_message("assistant"):
                    with st.spinner("Generujem video..."):
                        vid_res = generate_vesper_video(
                            api_keys=available_keys,
                            prompt=raw_prompt,
                            source_image_bytes=img_bytes,
                            source_image_mime=img_mime,
                            locale=locale,
                        )
                    if vid_res.get("ok") and vid_res.get("video_bytes"):
                        bot_msg = {
                            "id": f"a_{int(time.time() * 1000)}",
                            "role": "assistant",
                            "content": f"🎥 Video vygenerované ({vid_res.get('model', 'gemini-omni-1.2-flash')}).",
                            "timestamp": time.time(),
                            "persona": target_persona,
                            "used_model": vid_res.get("model", "gemini-omni-1.2-flash"),
                            "latency_sec": vid_res.get("latency_sec", 0.0),
                            "sources": list(url_loaded_sources),
                            "video_bytes": vid_res["video_bytes"],
                            "video_mime": vid_res.get("video_mime", "video/mp4"),
                        }
                        messages.append(bot_msg)
                        current_thread["updated_at"] = time.time()
                        if not is_incognito:
                            record_model_usage(bot_msg["used_model"], bot_msg["latency_sec"], mode="video")
                            save_workspace_to_db()
                        st.rerun()
                    else:
                        st.warning(f"MP4 Video API ({vid_res.get('error', '')[:220]})")
                        anim_res = generate_vesper_animated_video_html(
                            api_keys=available_keys,
                            prompt=raw_prompt,
                            locale=locale,
                        )
                        if anim_res.get("ok") and anim_res.get("html"):
                            bot_msg = {
                                "id": f"a_{int(time.time() * 1000)}",
                                "role": "assistant",
                                "content": f"Priame `.mp4` video vyžaduje platený API kľúč (Omni Flash / Veo), preto som ti vytvoril interaktívnu HTML5 animáciu s možnosťou **Export .webm**:\n\n```html\n{anim_res['html']}\n```",
                                "timestamp": time.time(),
                                "persona": "architect",
                                "used_model": anim_res.get("model", DEFAULT_MODEL),
                                "latency_sec": anim_res.get("latency_sec", 0.0),
                                "sources": list(url_loaded_sources),
                            }
                            messages.append(bot_msg)
                            current_thread["updated_at"] = time.time()
                            st.session_state.vesper_show_studio = True
                            if not is_incognito:
                                record_model_usage(bot_msg["used_model"], bot_msg["latency_sec"], mode="video")
                                save_workspace_to_db()
                            st.rerun()
                        else:
                            st.error(vid_res.get("error", "Video error"))
                            if messages and messages[-1]["role"] == "user":
                                messages.pop()
                                if not is_incognito:
                                    save_workspace_to_db()
                            st.stop()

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
                            "sources": list(url_loaded_sources),
                            "image_bytes": img_res.get("image_bytes"),
                            "image_mime": img_res.get("image_mime", "image/png"),
                        }
                        messages.append(bot_msg)
                        current_thread["updated_at"] = time.time()
                        if not is_incognito:
                            record_model_usage(bot_msg["used_model"], bot_msg["latency_sec"], mode="image")
                            save_workspace_to_db()
                        st.rerun()
                    else:
                        st.error(f"**{t['img_err_prefix']}**\n\n{img_res.get('error', '')}")
                        if messages and messages[-1]["role"] == "user":
                            messages.pop()
                            if not is_incognito:
                                save_workspace_to_db()
                        st.stop()

            # Spoločná príprava kontextu pre textovú / A/B odpoveď
            used_model_name = "gemini-4-neon" if is_audit_turn else prefs.get("model", DEFAULT_MODEL)
            is_fast = False if is_audit_turn else bool(prefs.get("fast_mode", True))
            web_enabled = bool(current_thread.get("web_search", False))
            api_messages_for_turn = list(messages[:-1]) + [{**user_msg, "content": model_user_prompt}]
            api_contents = build_api_contents(api_messages_for_turn, fast_mode=is_fast)
            target_pmeta = get_persona_meta(target_persona)
            persona_prompt = target_pmeta["prompt"]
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
            memory_ctx = "" if is_incognito else build_knowledge_context(folder_id=current_thread.get("folder"))
            instr_parts = [p for p in (persona_prompt, lang_directive, speed_hint, memory_ctx) if p]
            full_instruction = "\n\n".join(instr_parts)
            temp_val = float(prefs.get("temperature", target_pmeta["temperature"]))

            # Vetva B1: Paralelné porovnanie dvoch modelov / persón A/B vedľa seba
            if st.session_state.get("vesper_ab_mode", False) and not is_audit_turn:
                model_a = prefs.get("model", DEFAULT_MODEL)
                model_b = st.session_state.get("vesper_ab_model_b", "gemini-4-neon")
                pb_pick = st.session_state.get("vesper_ab_persona_b", "__same__")
                persona_b = pb_pick if pb_pick and pb_pick != "__same__" and pb_pick in get_all_persona_keys() else target_persona
                if persona_b != target_persona:
                    pb_meta = get_persona_meta(persona_b)
                    instr_b = "\n\n".join(p for p in (pb_meta["prompt"], lang_directive, memory_ctx) if p)
                    temp_b = float(prefs.get("temperature", pb_meta["temperature"]))
                else:
                    instr_b = full_instruction
                    temp_b = temp_val
                dead_snap = list(st.session_state.get("vesper_dead_models", []))
                with st.chat_message("assistant"):
                    with st.spinner(f"⚖️ {model_a} vs {model_b}..."):
                        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ab_pool:
                            fut_a = ab_pool.submit(
                                run_single_gemini_reply,
                                available_keys,
                                model_a,
                                api_contents,
                                full_instruction,
                                web_enabled,
                                temp_val,
                                target_persona,
                                is_fast,
                                dead_snap,
                            )
                            fut_b = ab_pool.submit(
                                run_single_gemini_reply,
                                available_keys,
                                model_b,
                                api_contents,
                                instr_b,
                                web_enabled,
                                temp_b,
                                persona_b,
                                False,
                                dead_snap,
                            )
                            res_a = fut_a.result()
                            res_b = fut_b.result()

                    ok_cands: List[Dict[str, Any]] = []
                    for r_item, m_def, p_def in ((res_a, model_a, target_persona), (res_b, model_b, persona_b)):
                        if r_item.get("ok") and r_item.get("text"):
                            restored_ab = _restore_pii_text(r_item["text"], pii_map) if pii_map else r_item["text"]
                            ok_cands.append(
                                {
                                    "model": r_item.get("model", m_def),
                                    "content": restored_ab,
                                    "latency_sec": r_item.get("latency_sec", 0.0),
                                    "persona": p_def,
                                }
                            )
                    if ok_cands:
                        if len(ok_cands) == 1:
                            bot_msg = {
                                "id": f"a_{int(time.time() * 1000)}",
                                "role": "assistant",
                                "content": ok_cands[0]["content"],
                                "timestamp": time.time(),
                                "persona": ok_cands[0].get("persona", target_persona),
                                "used_model": ok_cands[0]["model"],
                                "latency_sec": ok_cands[0]["latency_sec"],
                                "sources": list(url_loaded_sources),
                            }
                        else:
                            bot_msg = {
                                "id": f"a_{int(time.time() * 1000)}",
                                "role": "assistant",
                                "content": ok_cands[0]["content"],
                                "timestamp": time.time(),
                                "persona": target_persona,
                                "used_model": ok_cands[0]["model"],
                                "latency_sec": ok_cands[0]["latency_sec"],
                                "sources": list(url_loaded_sources),
                                "ab_candidates": ok_cands,
                            }
                        messages.append(bot_msg)
                        current_thread["updated_at"] = time.time()
                        if not is_incognito:
                            for cand_rec in ok_cands:
                                record_model_usage(cand_rec["model"], cand_rec["latency_sec"], mode="ab")
                            save_workspace_to_db()
                        st.rerun()
                    else:
                        err_txt = res_a.get("error") or res_b.get("error") or "A/B error"
                        st.error(f"**{t['api_err_prefix']}**\n\n{err_txt}")
                        if messages and messages[-1]["role"] == "user":
                            messages.pop()
                            if not is_incognito:
                                save_workspace_to_db()
                        st.stop()

            # Vetva B2: Blesková streamovaná textová/kódová/audit odpoveď
            with st.chat_message("assistant"):
                placeholder = st.empty()
                accumulated = ""
                sources: List[Dict[str, str]] = list(url_loaded_sources)
                fallback_notice: Optional[str] = None
                t_req_start = time.perf_counter()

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
                            if not is_incognito:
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

                    final_acc = _restore_pii_text(accumulated, pii_map) if pii_map else accumulated
                    bot_msg = {
                        "id": f"a_{int(time.time() * 1000)}",
                        "role": "assistant",
                        "content": final_acc,
                        "timestamp": time.time(),
                        "persona": target_persona,
                        "used_model": used_model_name,
                        "latency_sec": elapsed_sec,
                        "sources": dedup_sources,
                    }
                    messages.append(bot_msg)
                    current_thread["updated_at"] = time.time()
                    if not is_incognito:
                        record_model_usage(
                            used_model_name,
                            elapsed_sec,
                            mode="briefing" if pending_briefing else "chat",
                        )
                        save_workspace_to_db()

                    updated_arts = collect_thread_artifacts(current_thread)
                    if updated_arts:
                        st.session_state.vesper_active_artifact_idx = len(updated_arts) - 1
                        new_msg_arts = extract_artifacts_from_text(accumulated)
                        if prefs.get("auto_studio", True) and any(
                            a["kind"] in ("html", "svg", "csv", "mermaid") for a in new_msg_arts
                        ):
                            st.session_state.vesper_show_studio = True

                    st.rerun()


if __name__ == "__main__":
    main()
