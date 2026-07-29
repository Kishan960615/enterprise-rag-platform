import type { Collection, DocumentItem, User, Workspace } from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1";

export class ApiClient {
  token = sessionStorage.getItem("atlasrag_token") ?? "";

  setToken(token: string) {
    this.token = token;
    sessionStorage.setItem("atlasrag_token", token);
  }

  clearToken() {
    this.token = "";
    sessionStorage.removeItem("atlasrag_token");
  }

  async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...(this.token ? { Authorization: `Bearer ${this.token}` } : {}),
        ...init.headers,
      },
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      throw new Error(payload?.detail ?? `Request failed (${response.status})`);
    }
    return response.status === 204 ? (undefined as T) : response.json();
  }

  async login(email: string, password: string, register = false, displayName = "") {
    const payload = await this.request<{
      access_token: string;
      user: User;
    }>(`/auth/${register ? "register" : "login"}`, {
      method: "POST",
      body: JSON.stringify({
        email,
        password,
        ...(register ? { display_name: displayName } : {}),
      }),
    });
    this.setToken(payload.access_token);
    return payload.user;
  }

  me = () => this.request<User>("/auth/me");
  workspaces = () => this.request<Workspace[]>("/workspaces");
  createWorkspace = (name: string) =>
    this.request<Workspace>("/workspaces", { method: "POST", body: JSON.stringify({ name }) });
  collections = (workspaceId: string) =>
    this.request<Collection[]>(`/workspaces/${workspaceId}/collections`);
  createCollection = (workspaceId: string, name: string, description: string) =>
    this.request<Collection>(`/workspaces/${workspaceId}/collections`, {
      method: "POST",
      body: JSON.stringify({ name, description }),
    });
  documents = (collectionId: string) =>
    this.request<DocumentItem[]>(`/collections/${collectionId}/documents`);
  upload = (collectionId: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return this.request<DocumentItem>(`/collections/${collectionId}/documents`, {
      method: "POST",
      body,
    });
  };
  createConversation = (workspaceId: string) =>
    this.request<{ id: string }>("/conversations", {
      method: "POST",
      body: JSON.stringify({ workspace_id: workspaceId, title: "Knowledge inquiry" }),
    });

  async streamMessage(
    conversationId: string,
    content: string,
    collectionIds: string[],
    onEvent: (name: string, data: Record<string, unknown>) => void,
  ) {
    const response = await fetch(`${API_URL}/conversations/${conversationId}/messages`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${this.token}`,
        Accept: "text/event-stream",
      },
      body: JSON.stringify({ content, collection_ids: collectionIds }),
    });
    if (!response.ok || !response.body) throw new Error("Unable to start the answer stream");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const event = frame.match(/^event: (.+)$/m)?.[1];
        const data = frame.match(/^data: (.+)$/m)?.[1];
        if (event && data) onEvent(event, JSON.parse(data));
      }
    }
  }
}

export const api = new ApiClient();
