# Privacy Policy — Vesper AI

**Effective Date:** December 9, 2026  
**Application:** Vesper AI (`https://polaris--ai.streamlit.app/`)  
**Contact:** `radogrno@gmail.com`

---

## 1. Overview

Vesper AI ("Vesper", "we", "our") is an AI workspace and productivity assistant powered by the Google Gemini API. We are committed to protecting your privacy and giving you full transparency and control over your data.

---

## 2. Information We Process

### A. User Prompts, Files, and Audio Input
* **What you send:** Text messages, pasted screenshots/images, uploaded documents (`.pdf`, `.docx`, `.txt`, `.csv`, `.xlsx`, `.zip`), and optional voice recordings submitted inside the chat or studio tools.
* **How it is used:** Submitted content is sent over encrypted HTTPS exclusively to the **Google Gemini API** (and, when explicitly enabled by you, **Google Search Grounding** or public URL fetching) in order to generate the responses, exports, and artifacts you request.
* **No ad tracking or resale:** Vesper does **not** sell your personal data, run third-party advertising SDKs, or build behavioral ad profiles.

### B. Chat History, Workspace Data & Local Storage
* **Workspace Isolation:** Each browser session or authenticated user receives an isolated workspace identifier (`p_...` or `u_...`) so conversations and settings are never shared across unrelated users or accounts.
* **Browser Vault (`IndexedDB` / `localStorage`):** When enabled, Vesper mirrors your threads, project memory, habits, and preferences locally in your own browser storage on your device so your work persists across cloud restarts.
* **Incognito Mode:** Threads started in **Incognito** mode are kept strictly in temporary runtime memory and are **never** written to disk, database tables, or browser storage.

### C. Device Permissions (Android & Web)
* **Internet Access (`INTERNET`, `ACCESS_NETWORK_STATE`):** Required to communicate with AI models, load the Vesper web workspace, and detect offline connectivity.
* **Microphone (`RECORD_AUDIO` — Optional):** Requested **only** when you tap the microphone button or open Live Voice mode. Audio is never captured in the background.
* **Camera / Photos / Files (Optional):** Accessed **only** when you explicitly choose an image or file to attach, or when you export generated files (`.pdf`, `.docx`, `.xlsx`, `.svg`, `.html`, `.json`).

### D. Optional API Keys
If you enter your own Gemini API key in the sidebar, it is stored solely for your active session (or your isolated local browser vault if local sync is enabled) and is never exposed publicly.

---

## 3. Third-Party Services

Vesper relies on the following core infrastructure providers to operate:
* **Google Gemini API (Google LLC):** Processes prompts, attachments, and audio to produce AI responses ([Google Privacy Policy](https://policies.google.com/privacy)).
* **Streamlit Community Cloud (Snowflake Inc.):** Hosts the live web application runtime ([Streamlit Privacy Notice](https://streamlit.io/privacy-policy)).

---

## 4. Data Retention & Your Rights

You are in full control of your data:
* **Delete anytime:** Delete individual threads, clear memory entries, or click **Clear browser data** inside **Memory & Data** to wipe all locally stored browser records.
* **Export anytime:** Download individual threads as Markdown/HTML/PDF or export your entire workspace backup as `.json`.
* **Request removal:** If you have any questions or wish to request deletion of server-side workspace records associated with your account, contact `radogrno@gmail.com`.

---

## 5. Children's Privacy

Vesper AI is not directed to children under the age of 13 (or the minimum age required in your jurisdiction without verifiable parental consent), and we do not knowingly collect personal information from children.

---

## 6. Changes to This Policy

We may update this Privacy Policy as new features are added. Any updates will be published at this page with a revised effective date.

---

## 🇸🇰 Súhrn v slovenčine (Zásady ochrany osobných údajov)

* **Čo spracúvame:** Textové správy, obrázky, dokumenty a voliteľné hlasové vstupy, ktoré dobrovoľne odošlete do aplikácie, sa cez šifrované HTTPS posielajú výhradne do **Google Gemini API** na vygenerovanie odpovede.
* **Žiadne reklamy ani predaj dát:** Vaše konverzácie nepredávame tretím stranám a aplikácia neobsahuje reklamné sledovače.
* **Oddelené priestory a lokálna záloha:** Každý používateľ/prehliadač má vlastný izolovaný pracovný priestor. História sa ukladá lokálne vo vašom prehliadači (`IndexedDB`) a pri režime **Inkognito** sa neukladá vôbec nikam.
* **Oprávnenia zariadenia:** Mikrofón a súbory sa použijú iba vtedy, keď na ne sami kliknete (hlasový vstup, priloženie súboru alebo export).
* **Kontakt:** V prípade otázok alebo žiadosti o vymazanie dát nás kontaktujte na `radogrno@gmail.com` alebo cez sekciu **Spätná väzba** priamo v aplikácii.
