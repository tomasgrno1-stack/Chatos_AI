import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import {
  PanelLeftOpen,
  PanelRightOpen,
  PanelRightClose,
  Download,
  Menu,
} from 'lucide-react';
import {
  AttachmentItem,
  ChatMessage,
  CodeArtifact,
  ConversationThread,
  GroundingSource,
  KnowledgeSnippet,
  VesperPersona,
  VesperPreferences,
} from './types/vesper';
import {
  DEFAULT_KNOWLEDGE,
  DEFAULT_PREFERENCES,
  INITIAL_THREADS,
  UI_COPY,
  VESPER_PERSONAS,
} from './data/vesperDefaults';
import {
  exportThreadAsMarkdown,
  extractArtifactsFromThread,
  loadKnowledge,
  loadPreferences,
  loadThreads,
  saveKnowledge,
  savePreferences,
  saveThreads,
} from './utils/vesperStorage';
import { Sidebar } from './components/vesper/Sidebar';
import { MessageThread } from './components/vesper/MessageThread';
import { Composer } from './components/vesper/Composer';
import { ArtifactCanvas } from './components/vesper/ArtifactCanvas';
import { PromptLibraryModal } from './components/vesper/PromptLibraryModal';
import { KnowledgeVaultModal } from './components/vesper/KnowledgeVaultModal';

export default function App() {
  const [threads, setThreads] = useState<ConversationThread[]>(() => loadThreads());
  const [activeThreadId, setActiveThreadId] = useState<string | null>(
    () => loadThreads()[0]?.id || null
  );
  const [knowledge, setKnowledge] = useState<KnowledgeSnippet[]>(() => loadKnowledge());
  const [preferences, setPreferences] = useState<VesperPreferences>(() =>
    loadPreferences()
  );

  const [sidebarOpen, setSidebarOpen] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 1024 : true
  );
  const [studioOpen, setStudioOpen] = useState<boolean>(true);
  const [activeArtifactId, setActiveArtifactId] = useState<string | null>(null);
  const [adHocArtifact, setAdHocArtifact] = useState<CodeArtifact | null>(null);

  const [persona, setPersona] = useState<VesperPersona>('architect');
  const [webSearch, setWebSearch] = useState<boolean>(
    () => loadPreferences().webSearchDefault
  );
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [draftText, setDraftText] = useState<string>('');

  const [promptsModalOpen, setPromptsModalOpen] = useState<boolean>(false);
  const [vaultModalOpen, setVaultModalOpen] = useState<boolean>(false);

  const abortRef = useRef<AbortController | null>(null);

  const locale = preferences.locale;
  const copy = UI_COPY[locale];

  // Sync dark/light class on <html>
  useEffect(() => {
    const root = document.documentElement;
    if (preferences.theme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    root.lang = locale;
  }, [preferences.theme, locale]);

  // Sync persistence
  useEffect(() => {
    saveThreads(threads);
  }, [threads]);

  useEffect(() => {
    saveKnowledge(knowledge);
  }, [knowledge]);

  useEffect(() => {
    savePreferences(preferences);
  }, [preferences]);

  const activeThread = useMemo(
    () => threads.find((t) => t.id === activeThreadId) || threads[0],
    [threads, activeThreadId]
  );

  const threadArtifacts = useMemo(
    () => extractArtifactsFromThread(activeThread),
    [activeThread]
  );

  const allArtifacts = useMemo(() => {
    if (!adHocArtifact) return threadArtifacts;
    const exists = threadArtifacts.some((a) => a.code === adHocArtifact.code);
    return exists ? threadArtifacts : [...threadArtifacts, adHocArtifact];
  }, [threadArtifacts, adHocArtifact]);

  // Keep studio closed cleanly if active thread has zero artifacts
  useEffect(() => {
    setAdHocArtifact(null);
    const firstOrLast = threadArtifacts[threadArtifacts.length - 1];
    if (firstOrLast) {
      setActiveArtifactId(firstOrLast.id);
    } else {
      setActiveArtifactId(null);
      setStudioOpen(false);
    }
  }, [activeThread?.id]);

  // Sync active persona with thread persona when switching
  useEffect(() => {
    if (activeThread) {
      setPersona(activeThread.persona);
    }
  }, [activeThread?.id]);

  const activeKnowledgeContext = useMemo(() => {
    return knowledge
      .filter((k) => k.enabled)
      .map((k) => `- ${k.title}: ${k.content}`)
      .join('\n');
  }, [knowledge]);

  const handleNewThread = useCallback(() => {
    if (isGenerating && abortRef.current) {
      abortRef.current.abort();
      setIsGenerating(false);
    }
    const personaDef = VESPER_PERSONAS.find((p) => p.id === persona);
    const id = `thread_${Date.now()}`;
    const newThread: ConversationThread = {
      id,
      title: copy.newThread,
      folder: personaDef?.folder || 'analysis',
      pinned: false,
      persona,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      messages: [],
    };
    setThreads((prev) => [newThread, ...prev]);
    setActiveThreadId(id);
    setStudioOpen(false);
  }, [isGenerating, persona, copy.newThread]);

  const streamAssistantReply = useCallback(
    async (
      targetThreadId: string,
      historyMessages: ChatMessage[],
      usedPersona: VesperPersona,
      usedWebSearch: boolean
    ) => {
      const assistantId = `msg_${Date.now() + 1}`;
      const placeholder: ChatMessage = {
        id: assistantId,
        role: 'assistant',
        text: '',
        timestamp: Date.now(),
        persona: usedPersona,
      };

      setThreads((prev) =>
        prev.map((t) =>
          t.id === targetThreadId
            ? {
                ...t,
                updatedAt: Date.now(),
                messages: [...historyMessages, placeholder],
              }
            : t
        )
      );

      setIsGenerating(true);
      const controller = new AbortController();
      abortRef.current = controller;

      let accumulated = '';
      let sources: GroundingSource[] = [];

      try {
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: controller.signal,
          body: JSON.stringify({
            messages: historyMessages,
            persona: usedPersona,
            webSearch: usedWebSearch,
            customInstruction: preferences.customInstruction,
            knowledgeContext: activeKnowledgeContext,
            temperature: preferences.temperature,
            locale,
          }),
        });

        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }

        const reader = res.body?.getReader();
        if (!reader) throw new Error('Readable stream unavailable');

        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          let currentEvent = 'message';
          for (const line of lines) {
            if (line.startsWith('event:')) {
              currentEvent = line.replace('event:', '').trim();
            } else if (line.startsWith('data:')) {
              const rawData = line.replace('data:', '').trim();
              if (!rawData) continue;
              try {
                const payload = JSON.parse(rawData);
                if (currentEvent === 'chunk' && payload.text) {
                  accumulated += payload.text;
                  setThreads((prev) =>
                    prev.map((t) =>
                      t.id === targetThreadId
                        ? {
                            ...t,
                            updatedAt: Date.now(),
                            messages: t.messages.map((m) =>
                              m.id === assistantId
                                ? { ...m, text: accumulated }
                                : m
                            ),
                          }
                        : t
                    )
                  );
                } else if (currentEvent === 'grounding' && payload.sources) {
                  sources = payload.sources;
                  setThreads((prev) =>
                    prev.map((t) =>
                      t.id === targetThreadId
                        ? {
                            ...t,
                            messages: t.messages.map((m) =>
                              m.id === assistantId
                                ? { ...m, groundingSources: sources }
                                : m
                            ),
                          }
                        : t
                    )
                  );
                } else if (currentEvent === 'error') {
                  setThreads((prev) =>
                    prev.map((t) =>
                      t.id === targetThreadId
                        ? {
                            ...t,
                            messages: t.messages.map((m) =>
                              m.id === assistantId
                                ? { ...m, error: payload.message }
                                : m
                            ),
                          }
                        : t
                    )
                  );
                }
              } catch {
                // Ignore partial SSE JSON chunks
              }
            }
          }
        }

        // Auto-open Studio if assistant emitted previewable HTML/SVG artifact
        if (
          preferences.autoOpenCanvas &&
          /```(html|svg)\n/i.test(accumulated)
        ) {
          setStudioOpen(true);
        }
      } catch (err: any) {
        if (err?.name !== 'AbortError') {
          setThreads((prev) =>
            prev.map((t) =>
              t.id === targetThreadId
                ? {
                    ...t,
                    messages: t.messages.map((m) =>
                      m.id === assistantId
                        ? {
                            ...m,
                            error:
                              err?.message ||
                              (locale === 'sk'
                                ? 'Chyba spojenia so serverom.'
                                : 'Server connection failed.'),
                          }
                        : m
                    ),
                  }
                : t
            )
          );
        }
      } finally {
        setIsGenerating(false);
        abortRef.current = null;
      }
    },
    [
      preferences.customInstruction,
      preferences.temperature,
      preferences.autoOpenCanvas,
      activeKnowledgeContext,
      locale,
    ]
  );

  const handleSend = async (text: string, attachments: AttachmentItem[]) => {
    if (!text && attachments.length === 0) return;

    let targetId = activeThread?.id;
    let existingMessages = activeThread?.messages || [];
    const isFirstMessage = existingMessages.length === 0;

    if (!targetId) {
      const personaDef = VESPER_PERSONAS.find((p) => p.id === persona);
      targetId = `thread_${Date.now()}`;
      const created: ConversationThread = {
        id: targetId,
        title: text.slice(0, 42) || copy.newThread,
        folder: personaDef?.folder || 'analysis',
        pinned: false,
        persona,
        createdAt: Date.now(),
        updatedAt: Date.now(),
        messages: [],
      };
      setThreads((prev) => [created, ...prev]);
      setActiveThreadId(targetId);
      existingMessages = [];
    }

    const userMsg: ChatMessage = {
      id: `msg_${Date.now()}`,
      role: 'user',
      text,
      timestamp: Date.now(),
      persona,
      attachments: attachments.length > 0 ? attachments : undefined,
    };

    const nextHistory = [...existingMessages, userMsg];

    setThreads((prev) =>
      prev.map((t) =>
        t.id === targetId
          ? { ...t, persona, updatedAt: Date.now(), messages: nextHistory }
          : t
      )
    );

    if (isFirstMessage && text) {
      fetch('/api/title', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: text }),
      })
        .then((r) => r.json())
        .then((data) => {
          if (data?.title) {
            setThreads((prev) =>
              prev.map((t) =>
                t.id === targetId ? { ...t, title: data.title } : t
              )
            );
          }
        })
        .catch(() => {});
    }

    await streamAssistantReply(targetId, nextHistory, persona, webSearch);
  };

  const handleStop = () => {
    if (abortRef.current) {
      abortRef.current.abort();
      setIsGenerating(false);
    }
  };

  const handleRegenerateLast = async () => {
    if (!activeThread || isGenerating) return;
    const msgs = [...activeThread.messages];
    if (msgs.length === 0) return;

    // Remove trailing assistant messages
    while (msgs.length > 0 && msgs[msgs.length - 1].role === 'assistant') {
      msgs.pop();
    }
    if (msgs.length === 0) return;

    await streamAssistantReply(activeThread.id, msgs, persona, webSearch);
  };

  const handleEditUserMessage = async (messageId: string, newText: string) => {
    if (!activeThread || isGenerating) return;
    const idx = activeThread.messages.findIndex((m) => m.id === messageId);
    if (idx === -1) return;

    const sliced = activeThread.messages.slice(0, idx + 1).map((m, i) =>
      i === idx ? { ...m, text: newText, timestamp: Date.now() } : m
    );

    await streamAssistantReply(activeThread.id, sliced, persona, webSearch);
  };

  const handleInspectCode = (language: string, code: string) => {
    const matching = threadArtifacts.find((a) => a.code === code.trim());
    if (matching) {
      setActiveArtifactId(matching.id);
    } else {
      const adHoc: CodeArtifact = {
        id: `adhoc_${Date.now()}`,
        title: `${language.toUpperCase()} Snippet`,
        language,
        code: code.trim(),
        createdAt: Date.now(),
        messageId: 'adhoc',
      };
      setAdHocArtifact(adHoc);
      setActiveArtifactId(adHoc.id);
    }
    setStudioOpen(true);
  };

  const handleDeleteThread = (id: string) => {
    setThreads((prev) => {
      const remaining = prev.filter((t) => t.id !== id);
      if (activeThreadId === id) {
        setActiveThreadId(remaining[0]?.id || null);
      }
      return remaining;
    });
  };

  const handleResetWorkspace = () => {
    setThreads(INITIAL_THREADS);
    setActiveThreadId(INITIAL_THREADS[0]?.id || null);
    setKnowledge(DEFAULT_KNOWLEDGE);
    setPreferences(DEFAULT_PREFERENCES);
  };

  const activeKnowledgeCount = knowledge.filter((k) => k.enabled).length;

  return (
    <div className="h-screen w-screen overflow-hidden flex bg-[#FAF9F6] dark:bg-[#0B0D10] text-stone-900 dark:text-zinc-100">
      {/* Left Navigation Sidebar */}
      <Sidebar
        threads={threads}
        activeThreadId={activeThread?.id || null}
        isOpen={sidebarOpen}
        onCloseMobile={() => {
          if (window.innerWidth < 1024) setSidebarOpen(false);
        }}
        onToggleCollapse={() => setSidebarOpen(false)}
        onSelectThread={(id) => setActiveThreadId(id)}
        onNewThread={handleNewThread}
        onDeleteThread={handleDeleteThread}
        onRenameThread={(id, title) =>
          setThreads((prev) =>
            prev.map((t) => (t.id === id ? { ...t, title } : t))
          )
        }
        onTogglePin={(id) =>
          setThreads((prev) =>
            prev.map((t) =>
              t.id === id ? { ...t, pinned: !t.pinned } : t
            )
          )
        }
        onOpenPrompts={() => setPromptsModalOpen(true)}
        onOpenVault={() => setVaultModalOpen(true)}
        theme={preferences.theme}
        onToggleTheme={() =>
          setPreferences((p) => ({
            ...p,
            theme: p.theme === 'dark' ? 'light' : 'dark',
          }))
        }
        locale={locale}
        onToggleLocale={() =>
          setPreferences((p) => ({
            ...p,
            locale: p.locale === 'sk' ? 'en' : 'sk',
          }))
        }
        activeKnowledgeCount={activeKnowledgeCount}
      />

      {/* Main Conversation & Studio Area */}
      <div className="flex-1 min-w-0 flex h-full overflow-hidden">
        <main className="flex-1 min-w-0 flex flex-col h-full">
          {/* Clean Top Header Bar */}
          <header className="h-14 px-4 md:px-6 border-b border-stone-200/80 dark:border-zinc-800/80 flex items-center justify-between gap-4 shrink-0 bg-[#FAF9F6]/85 dark:bg-[#0B0D10]/85 backdrop-blur-md">
            <div className="flex items-center gap-3 min-w-0">
              <button
                onClick={() => setSidebarOpen(true)}
                className={`p-2 rounded-lg text-stone-500 hover:text-stone-900 dark:text-zinc-400 dark:hover:text-zinc-100 hover:bg-stone-200/60 dark:hover:bg-zinc-800/70 transition-colors cursor-pointer shrink-0 ${
                  sidebarOpen ? 'lg:hidden' : ''
                }`}
                title="Open sidebar"
              >
                <PanelLeftOpen className="w-4 h-4 hidden lg:block" />
                <Menu className="w-4 h-4 lg:hidden" />
              </button>

              <div className="min-w-0 flex items-center gap-2 text-xs">
                <span className="font-display font-semibold text-sm text-stone-900 dark:text-zinc-100 whitespace-nowrap">
                  {copy.brand}
                </span>
                {activeThread && (
                  <>
                    <span className="text-stone-400 dark:text-zinc-600" aria-hidden="true">
                      /
                    </span>
                    <span className="text-stone-600 dark:text-zinc-400 truncate max-w-[260px] md:max-w-md font-medium">
                      {activeThread.title}
                    </span>
                  </>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              {activeThread && activeThread.messages.length > 0 && (
                <button
                  type="button"
                  onClick={() => exportThreadAsMarkdown(activeThread)}
                  className="px-3 py-1.5 rounded-lg border border-stone-200 dark:border-zinc-800 hover:bg-stone-100 dark:hover:bg-zinc-800 text-xs font-medium text-stone-700 dark:text-zinc-300 flex items-center gap-1.5 transition-colors cursor-pointer whitespace-nowrap"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">{copy.exportMarkdown}</span>
                </button>
              )}

              {allArtifacts.length > 0 && (
                <button
                  type="button"
                  onClick={() => setStudioOpen((v) => !v)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 transition-colors cursor-pointer whitespace-nowrap border ${
                    studioOpen
                      ? 'bg-teal-700 border-teal-700 text-white'
                      : 'border-stone-200 dark:border-zinc-800 text-stone-700 dark:text-zinc-200 hover:bg-stone-100 dark:hover:bg-zinc-800'
                  }`}
                >
                  {studioOpen ? (
                    <>
                      <PanelRightClose className="w-3.5 h-3.5" />
                      <span>{copy.closeStudio}</span>
                    </>
                  ) : (
                    <>
                      <PanelRightOpen className="w-3.5 h-3.5" />
                      <span>
                        {copy.openStudio} ({allArtifacts.length})
                      </span>
                    </>
                  )}
                </button>
              )}
            </div>
          </header>

          {/* Scrollable Message Thread */}
          <MessageThread
            messages={activeThread?.messages || []}
            isGenerating={isGenerating}
            locale={locale}
            compactDensity={preferences.compactDensity}
            onSelectStarterPrompt={(promptText, targetPersona) => {
              setPersona(targetPersona);
              setDraftText(promptText);
            }}
            onRegenerateLast={handleRegenerateLast}
            onEditUserMessage={handleEditUserMessage}
            onInspectCode={handleInspectCode}
          />

          {/* Bottom Command Composer */}
          <Composer
            onSend={handleSend}
            onStop={handleStop}
            isGenerating={isGenerating}
            persona={persona}
            onChangePersona={setPersona}
            webSearch={webSearch}
            onToggleWebSearch={() => setWebSearch((w) => !w)}
            locale={locale}
            draftText={draftText}
            onConsumeDraft={() => setDraftText('')}
          />
        </main>

        {/* Right Split-Screen Artifact Studio */}
        {studioOpen && allArtifacts.length > 0 && (
          <ArtifactCanvas
            artifacts={allArtifacts}
            activeArtifactId={activeArtifactId}
            onSelectArtifact={setActiveArtifactId}
            onClose={() => setStudioOpen(false)}
            locale={locale}
          />
        )}
      </div>

      {/* Modals */}
      <PromptLibraryModal
        isOpen={promptsModalOpen}
        onClose={() => setPromptsModalOpen(false)}
        onInsertTemplate={(templateText, targetPersona) => {
          setPersona(targetPersona);
          setDraftText(templateText);
        }}
        locale={locale}
      />

      <KnowledgeVaultModal
        isOpen={vaultModalOpen}
        onClose={() => setVaultModalOpen(false)}
        knowledge={knowledge}
        onUpdateKnowledge={setKnowledge}
        preferences={preferences}
        onUpdatePreferences={setPreferences}
        onResetWorkspace={handleResetWorkspace}
        locale={locale}
      />
    </div>
  );
}
