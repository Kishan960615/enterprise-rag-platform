import type { Collection, DocumentItem, User, Workspace } from "./types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1";

export class ApiClient {
  token = sessionStorage.getItem("atlasrag_token") ?? "";
  refreshToken = sessionStorage.getItem("atlasrag_refresh_token") ?? "";

  setTokens(token: string, refreshToken: string) {
    this.token = token;
    this.refreshToken = refreshToken;
    sessionStorage.setItem("atlasrag_token", token);
    sessionStorage.setItem("atlasrag_refresh_token", refreshToken);
  }

  clearToken() {
    this.token = "";
    this.refreshToken = "";
    sessionStorage.removeItem("atlasrag_token");
    sessionStorage.removeItem("atlasrag_refresh_token");
  }

  async request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
    const response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...(this.token ? { Authorization: `Bearer ${this.token}` } : {}),
        ...init.headers,
      },
    });
    if (
      response.status === 401 &&
      retry &&
      this.refreshToken &&
      !["/auth/login", "/auth/register", "/auth/refresh", "/auth/logout"].includes(path)
    ) {
      const refreshed = await this.refresh();
      if (refreshed) return this.request<T>(path, init, false);
    }
    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      throw new Error(payload?.detail ?? `Request failed (${response.status})`);
    }
    return response.status === 204 ? (undefined as T) : response.json();
  }

  async login(email: string, password: string, register = false, displayName = "") {
    const payload = await this.request<{
      access_token: string;
      refresh_token: string;
      user: User;
    }>(`/auth/${register ? "register" : "login"}`, {
      method: "POST",
      body: JSON.stringify({
        email,
        password,
        ...(register ? { display_name: displayName } : {}),
      }),
    });
    this.setTokens(payload.access_token, payload.refresh_token);
    return payload.user;
  }

  async refresh() {
    const response = await fetch(`${API_URL}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: this.refreshToken }),
    });
    if (!response.ok) {
      this.clearToken();
      return false;
    }
    const payload = await response.json();
    this.setTokens(payload.access_token, payload.refresh_token);
    return true;
  }

  async logout() {
    if (this.refreshToken) {
      await fetch(`${API_URL}/auth/logout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: this.refreshToken }),
      }).catch(() => undefined);
    }
    this.clearToken();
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
    retry = true,
  ): Promise<void> {
    const response = await fetch(`${API_URL}/conversations/${conversationId}/messages`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${this.token}`,
        Accept: "text/event-stream",
      },
      body: JSON.stringify({ content, collection_ids: collectionIds }),
    });
    if (response.status === 401 && retry && (await this.refresh())) {
      return this.streamMessage(conversationId, content, collectionIds, onEvent, false);
    }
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
