export type User = { id: string; email: string; display_name: string };
export type Workspace = {
  id: string;
  name: string;
  slug: string;
  role: "owner" | "admin" | "editor" | "viewer";
};
export type Collection = {
  id: string;
  workspace_id: string;
  name: string;
  description: string;
};
export type DocumentItem = {
  id: string;
  collection_id: string;
  title: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  status: "queued" | "parsing" | "chunking" | "embedding" | "ready" | "failed";
  error_message: string | null;
  created_at: string;
};
export type Citation = {
  id: string;
  document_id: string;
  document_title: string;
  locator: Record<string, unknown>;
  excerpt: string;
};
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  streaming?: boolean;
};
