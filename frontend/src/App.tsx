import {
  ArrowUp,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  FileText,
  FolderOpen,
  Library,
  LogOut,
  Menu,
  MessageSquareText,
  PanelRightClose,
  PanelRightOpen,
  Plus,
  Search,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type {
  ChatMessage,
  Citation,
  Collection,
  DocumentItem,
  User,
  Workspace,
} from "./types";

type View = "chat" | "library" | "search";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [booting, setBooting] = useState(Boolean(api.token));

  useEffect(() => {
    if (!api.token) return;
    api
      .me()
      .then(setUser)
      .catch(() => api.clearToken())
      .finally(() => setBooting(false));
  }, []);

  if (booting) return <FullPageStatus label="Opening your workspace" />;
  if (!user) return <AuthScreen onAuthenticated={setUser} />;
  return (
    <WorkspaceApp
      user={user}
      onLogout={() => {
        void api.logout();
        setUser(null);
      }}
    />
  );
}

function AuthScreen({ onAuthenticated }: { onAuthenticated: (user: User) => void }) {
  const [register, setRegister] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setError("");
    setSubmitting(true);
    try {
      const user = await api.login(
        String(form.get("email")),
        String(form.get("password")),
        register,
        String(form.get("displayName") ?? ""),
      );
      onAuthenticated(user);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-layout">
      <section className="auth-story">
        <div className="brand">
          <BrandMark />
          <span>AtlasRAG</span>
        </div>
        <div>
          <p className="eyebrow">Evidence-first knowledge retrieval</p>
          <h1>Answers your team can trace back to the source.</h1>
          <p className="auth-copy">
            Build a private knowledge workspace from your approved documents. Search semantically,
            ask precise questions, and verify every answer through source-level citations.
          </p>
        </div>
        <div className="trust-note">
          <ShieldCheck size={20} />
          <div>
            <strong>Private by default</strong>
            <span>Workspace-scoped access and self-hosted infrastructure.</span>
          </div>
        </div>
      </section>
      <section className="auth-form-wrap">
        <form className="auth-form" onSubmit={submit}>
          <div>
            <p className="eyebrow">{register ? "Create an account" : "Welcome back"}</p>
            <h2>{register ? "Start your knowledge workspace" : "Sign in to AtlasRAG"}</h2>
          </div>
          {register && (
            <Field label="Display name" name="displayName" autoComplete="name" required />
          )}
          <Field label="Email" name="email" type="email" autoComplete="email" required />
          <Field
            label="Password"
            name="password"
            type="password"
            autoComplete={register ? "new-password" : "current-password"}
            minLength={12}
            required
          />
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="button primary full" disabled={submitting}>
            {submitting ? "Please wait…" : register ? "Create account" : "Sign in"}
          </button>
          <button
            type="button"
            className="text-button"
            onClick={() => { setRegister(!register); setError(""); }}
          >
            {register ? "Already have an account? Sign in" : "New to AtlasRAG? Create an account"}
          </button>
        </form>
      </section>
    </main>
  );
}

function WorkspaceApp({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [collection, setCollection] = useState<Collection | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [view, setView] = useState<View>("chat");
  const [navOpen, setNavOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadWorkspaces = useCallback(async () => {
    const items = await api.workspaces();
    setWorkspaces(items);
    setWorkspace((current) => current ?? items[0] ?? null);
    setLoading(false);
  }, []);

  useEffect(() => { loadWorkspaces().catch((reason) => setError(String(reason))); }, [loadWorkspaces]);
  useEffect(() => {
    if (!workspace) return;
    api.collections(workspace.id).then((items) => {
      setCollections(items);
      setCollection(items[0] ?? null);
    });
  }, [workspace]);
  useEffect(() => {
    if (!collection) { setDocuments([]); return; }
    const refresh = () => api.documents(collection.id).then(setDocuments);
    refresh();
    const timer = window.setInterval(refresh, 4000);
    return () => window.clearInterval(timer);
  }, [collection]);

  if (loading) return <FullPageStatus label="Loading AtlasRAG" />;
  if (!workspace) return <Onboarding user={user} onCreated={loadWorkspaces} />;

  return (
    <div className="app-shell">
      <button className="mobile-menu icon-button" onClick={() => setNavOpen(true)} aria-label="Open navigation">
        <Menu />
      </button>
      <aside className={`sidebar ${navOpen ? "open" : ""}`}>
        <div className="sidebar-top">
          <div className="brand compact"><BrandMark /><span>AtlasRAG</span></div>
          <button className="icon-button mobile-only" onClick={() => setNavOpen(false)} aria-label="Close navigation"><X /></button>
        </div>
        <WorkspacePicker workspaces={workspaces} workspace={workspace} onSelect={setWorkspace} />
        <nav aria-label="Primary">
          <NavButton active={view === "chat"} icon={<MessageSquareText />} onClick={() => setView("chat")}>Ask</NavButton>
          <NavButton active={view === "library"} icon={<Library />} onClick={() => setView("library")}>Library</NavButton>
          <NavButton active={view === "search"} icon={<Search />} onClick={() => setView("search")}>Search</NavButton>
        </nav>
        <div className="collection-nav">
          <div className="nav-section-label"><span>Collections</span><span>{collections.length}</span></div>
          {collections.map((item) => (
            <button key={item.id} className={collection?.id === item.id ? "collection-link active" : "collection-link"} onClick={() => setCollection(item)}>
              <FolderOpen size={16} /><span>{item.name}</span>
            </button>
          ))}
          <CreateCollection workspace={workspace} onCreated={(item) => { setCollections([...collections, item]); setCollection(item); }} />
        </div>
        <div className="account">
          <div className="avatar">{initials(user.display_name)}</div>
          <div><strong>{user.display_name}</strong><span>{user.email}</span></div>
          <button className="icon-button" onClick={onLogout} aria-label="Sign out"><LogOut size={18} /></button>
        </div>
      </aside>
      <main className="workspace-main">
        {error && <div className="global-error">{error}</div>}
        {view === "chat" && <ChatWorkspace workspace={workspace} collection={collection} documents={documents} />}
        {view === "library" && <LibraryView collection={collection} documents={documents} onUploaded={(item) => setDocuments([item, ...documents])} />}
        {view === "search" && <SearchView workspace={workspace} collection={collection} />}
      </main>
      {navOpen && <button className="nav-scrim" onClick={() => setNavOpen(false)} aria-label="Close navigation" />}
    </div>
  );
}

function ChatWorkspace({ workspace, collection, documents }: { workspace: Workspace; collection: Collection | null; documents: DocumentItem[] }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [evidenceOpen, setEvidenceOpen] = useState(true);
  const [sending, setSending] = useState(false);
  const readyCount = documents.filter((item) => item.status === "ready").length;

  async function ask(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || !collection || sending) return;
    const content = question.trim();
    const assistantId = crypto.randomUUID();
    setMessages((items) => [...items, { id: crypto.randomUUID(), role: "user", content }, { id: assistantId, role: "assistant", content: "", streaming: true }]);
    setQuestion("");
    setCitations([]);
    setSending(true);
    try {
      let activeConversation = conversationId;
      if (!activeConversation) {
        activeConversation = (await api.createConversation(workspace.id)).id;
        setConversationId(activeConversation);
      }
      await api.streamMessage(activeConversation, content, [collection.id], (name, data) => {
        if (name === "citation") {
          setCitations((items) => [...items, data as Citation]);
          setEvidenceOpen(true);
        }
        if (name === "token") {
          setMessages((items) => items.map((message) => message.id === assistantId ? { ...message, content: message.content + String(data.delta) } : message));
        }
        if (name === "message.completed") {
          setMessages((items) => items.map((message) => message.id === assistantId ? { ...message, streaming: false } : message));
        }
      });
    } catch (reason) {
      setMessages((items) => items.map((message) => message.id === assistantId ? { ...message, content: reason instanceof Error ? reason.message : "The answer could not be generated.", streaming: false } : message));
    } finally {
      setSending(false);
    }
  }

  return (
    <div className={`chat-layout ${evidenceOpen ? "with-evidence" : ""}`}>
      <section className="chat-main">
        <header className="workspace-header">
          <div>
            <p className="eyebrow">{collection?.name ?? "No collection selected"}</p>
            <h1>Ask your knowledge base</h1>
          </div>
          <button className="button secondary" onClick={() => setEvidenceOpen(!evidenceOpen)}>
            {evidenceOpen ? <PanelRightClose size={17} /> : <PanelRightOpen size={17} />}
            Sources
          </button>
        </header>
        <div className="conversation" aria-live="polite">
          {messages.length === 0 ? (
            <div className="chat-empty">
              <div className="empty-symbol"><BookOpen /></div>
              <h2>What would you like to verify?</h2>
              <p>AtlasRAG retrieves evidence from your selected collection before it answers.</p>
              <div className="suggestions">
                {["Summarize the main policy", "What are the key requirements?", "Find details about data retention"].map((prompt) => (
                  <button key={prompt} onClick={() => setQuestion(prompt)}>{prompt}<ArrowUp size={15} /></button>
                ))}
              </div>
            </div>
          ) : messages.map((message) => <MessageBubble key={message.id} message={message} />)}
        </div>
        <form className="composer" onSubmit={ask}>
          <textarea value={question} onChange={(event) => setQuestion(event.target.value)} placeholder={collection ? "Ask a question grounded in this collection…" : "Create or select a collection first"} disabled={!collection || readyCount === 0} rows={2} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} />
          <div className="composer-footer">
            <span><CheckCircle2 size={14} /> {readyCount} indexed {readyCount === 1 ? "document" : "documents"}</span>
            <button className="send-button" disabled={!question.trim() || sending || readyCount === 0} aria-label="Send question"><ArrowUp size={18} /></button>
          </div>
        </form>
        <p className="disclaimer">AI answers can be incomplete. Verify important details in the cited source.</p>
      </section>
      {evidenceOpen && <EvidencePanel citations={citations} onClose={() => setEvidenceOpen(false)} />}
    </div>
  );
}

function EvidencePanel({ citations, onClose }: { citations: Citation[]; onClose: () => void }) {
  return (
    <aside className="evidence-panel">
      <header><div><p className="eyebrow">Retrieved evidence</p><h2>Sources</h2></div><button className="icon-button" onClick={onClose} aria-label="Close sources"><X size={18} /></button></header>
      {citations.length === 0 ? (
        <div className="evidence-empty"><FileText /><p>Citations and source excerpts will appear here when you ask a question.</p></div>
      ) : (
        <div className="source-list">
          {citations.map((citation) => (
            <article className="source-item" key={citation.id}>
              <div className="source-heading"><span className="citation-key">{citation.id}</span><strong>{citation.document_title}</strong></div>
              <p>{citation.excerpt}</p>
              <span className="source-locator">{Object.entries(citation.locator).map(([key, value]) => `${key} ${value}`).join(" · ")}</span>
            </article>
          ))}
        </div>
      )}
    </aside>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  return (
    <article className={`message ${message.role}`}>
      <div className="message-label">{message.role === "user" ? "You" : "AtlasRAG"}</div>
      <div className="message-content">{message.content || <span className="typing">Retrieving evidence</span>}</div>
    </article>
  );
}

function LibraryView({ collection, documents, onUploaded }: { collection: Collection | null; documents: DocumentItem[]; onUploaded: (item: DocumentItem) => void }) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  async function upload(file: File) {
    if (!collection) return;
    setUploading(true); setError("");
    try { onUploaded(await api.upload(collection.id, file)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Upload failed"); }
    finally { setUploading(false); }
  }
  return (
    <div className="standard-view">
      <header className="workspace-header">
        <div><p className="eyebrow">{collection?.name ?? "Knowledge library"}</p><h1>Documents</h1><p className="header-copy">Manage the source material available to retrieval and chat.</p></div>
        <button className="button primary" disabled={!collection || uploading} onClick={() => fileRef.current?.click()}><Upload size={17} />{uploading ? "Uploading…" : "Upload document"}</button>
        <input ref={fileRef} hidden type="file" accept=".pdf,.docx,.md,.txt,.html" onChange={(event) => { const file = event.target.files?.[0]; if (file) upload(file); }} />
      </header>
      {error && <p className="form-error">{error}</p>}
      {!collection ? <EmptyCollection /> : documents.length === 0 ? (
        <button className="drop-zone" onClick={() => fileRef.current?.click()}>
          <Upload /><strong>Add the first source</strong><span>PDF, DOCX, Markdown, TXT, or HTML. Maximum 25 MiB.</span>
        </button>
      ) : (
        <div className="document-table">
          <div className="table-row table-head"><span>Document</span><span>Status</span><span>Size</span><span>Added</span></div>
          {documents.map((document) => (
            <div className="table-row" key={document.id}>
              <div className="document-name"><FileText size={18} /><div><strong>{document.title}</strong><span>{document.original_filename}</span></div></div>
              <Status status={document.status} />
              <span>{formatBytes(document.size_bytes)}</span>
              <span>{new Date(document.created_at).toLocaleDateString()}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function SearchView({ workspace, collection }: { workspace: Workspace; collection: Collection | null }) {
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"hybrid" | "semantic" | "keyword">("hybrid");
  const [results, setResults] = useState<Array<{ chunk_id: string; document_title: string; text: string; locator: Record<string, unknown>; score: number }>>([]);
  const [traceId, setTraceId] = useState("");
  const [tookMs, setTookMs] = useState(0);
  const [searching, setSearching] = useState(false);
  async function search(event: FormEvent) {
    event.preventDefault(); if (!collection || !query.trim()) return;
    setSearching(true);
    try {
      const payload = await api.request<{ results: typeof results; trace_id: string; took_ms: number }>("/search", { method: "POST", body: JSON.stringify({ workspace_id: workspace.id, collection_ids: [collection.id], query, mode }) });
      setResults(payload.results);
      setTraceId(payload.trace_id);
      setTookMs(payload.took_ms);
    } finally { setSearching(false); }
  }
  return (
    <div className="standard-view search-view">
      <header className="workspace-header"><div><p className="eyebrow">{collection?.name ?? "Knowledge search"}</p><h1>Inspect retrieval</h1><p className="header-copy">See the exact evidence AtlasRAG ranks before generation.</p></div></header>
      <form className="search-box" onSubmit={search}>
        <Search />
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search concepts, clauses, or exact terms" />
        <button className="button primary" disabled={searching || !collection}>{searching ? "Searching…" : "Search"}</button>
        <div className="mode-picker" aria-label="Retrieval mode">
          {(["hybrid", "semantic", "keyword"] as const).map((item) => <button type="button" className={mode === item ? "active" : ""} key={item} onClick={() => setMode(item)}>{item}</button>)}
        </div>
      </form>
      {traceId && <div className="trace-summary"><span>{results.length} results in {tookMs} ms</span><code>Trace {traceId}</code></div>}
      <div className="search-results">
        {results.map((result, index) => <article key={result.chunk_id}><div className="result-meta"><span>#{index + 1}</span><strong>{result.document_title}</strong><span>{Math.round(result.score * 100)}% match</span></div><p>{result.text}</p><span className="source-locator">{Object.entries(result.locator).map(([key, value]) => `${key} ${value}`).join(" · ")}</span></article>)}
      </div>
    </div>
  );
}

function Onboarding({ user, onCreated }: { user: User; onCreated: () => Promise<void> }) {
  const [name, setName] = useState(`${user.display_name}'s workspace`);
  const [submitting, setSubmitting] = useState(false);
  return (
    <main className="onboarding">
      <div className="brand"><BrandMark /><span>AtlasRAG</span></div>
      <section>
        <p className="eyebrow">One quick setup step</p><h1>Create your knowledge workspace</h1><p>Workspaces keep documents, conversations, and access controls isolated.</p>
        <form onSubmit={async (event) => { event.preventDefault(); setSubmitting(true); await api.createWorkspace(name); await onCreated(); }}>
          <Field label="Workspace name" name="workspace" value={name} onChange={(event) => setName(event.target.value)} required />
          <button className="button primary" disabled={submitting}>{submitting ? "Creating…" : "Create workspace"}</button>
        </form>
      </section>
    </main>
  );
}

function CreateCollection({ workspace, onCreated }: { workspace: Workspace; onCreated: (item: Collection) => void }) {
  const [creating, setCreating] = useState(false);
  if (creating) return <form className="inline-create" onSubmit={async (event) => { event.preventDefault(); const input = new FormData(event.currentTarget).get("name"); if (input) { onCreated(await api.createCollection(workspace.id, String(input), "")); setCreating(false); } }}><input name="name" autoFocus placeholder="Collection name" /><button aria-label="Create"><CheckCircle2 /></button></form>;
  return <button className="new-collection" onClick={() => setCreating(true)}><Plus size={16} />New collection</button>;
}

function WorkspacePicker({ workspaces, workspace, onSelect }: { workspaces: Workspace[]; workspace: Workspace; onSelect: (item: Workspace) => void }) {
  return <label className="workspace-picker"><span>Workspace</span><div><select value={workspace.id} onChange={(event) => onSelect(workspaces.find((item) => item.id === event.target.value) ?? workspace)}>{workspaces.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select><ChevronDown size={15} /></div></label>;
}

function NavButton({ active, icon, children, onClick }: { active: boolean; icon: React.ReactNode; children: React.ReactNode; onClick: () => void }) {
  return <button className={`nav-button ${active ? "active" : ""}`} onClick={onClick}>{icon}<span>{children}</span></button>;
}

function Status({ status }: { status: DocumentItem["status"] }) {
  const label = status === "ready" ? "Indexed" : status[0].toUpperCase() + status.slice(1);
  return <span className={`status ${status}`}>{status === "ready" && <CheckCircle2 size={13} />}{label}</span>;
}

function BrandMark() { return <span className="brand-mark"><span /><span /><span /></span>; }
function FullPageStatus({ label }: { label: string }) { return <main className="full-status"><BrandMark /><p>{label}</p></main>; }
function EmptyCollection() { return <div className="empty-basic"><FolderOpen /><h2>Select a collection</h2><p>Choose a collection from the navigation, or create a new one.</p></div>; }
function Field(props: React.InputHTMLAttributes<HTMLInputElement> & { label: string }) { const { label, ...input } = props; return <label className="field"><span>{label}</span><input {...input} /></label>; }
function initials(name: string) { return name.split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase(); }
function formatBytes(value: number) { return value > 1024 * 1024 ? `${(value / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(value / 1024))} KB`; }
