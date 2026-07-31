import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { api } from "./api";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("App", () => {
  beforeEach(() => {
    api.clearToken();
    vi.restoreAllMocks();
  });

  afterEach(() => cleanup());

  it("presents the evidence-first sign-in experience", () => {
    render(<App />);
    expect(screen.getByText(/Answers your team can trace/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });

  it("switches retrieval modes and renders an inspectable search trace", async () => {
    api.setTokens("access-token", "refresh-token");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: string | URL | Request) => {
        const path = String(input);
        if (path.endsWith("/auth/me")) {
          return jsonResponse({
            id: "user-1",
            email: "atlas@example.com",
            display_name: "Atlas Tester",
          });
        }
        if (path.endsWith("/workspaces")) {
          return jsonResponse([
            {
              id: "workspace-1",
              name: "Knowledge Lab",
              slug: "knowledge-lab",
              role: "owner",
              created_at: "2026-01-01T00:00:00Z",
            },
          ]);
        }
        if (path.endsWith("/workspaces/workspace-1/collections")) {
          return jsonResponse([
            {
              id: "collection-1",
              workspace_id: "workspace-1",
              name: "Operations",
              description: "",
              created_at: "2026-01-01T00:00:00Z",
            },
          ]);
        }
        if (path.endsWith("/collections/collection-1/documents")) {
          return jsonResponse([
            {
              id: "document-1",
              collection_id: "collection-1",
              title: "operations-handbook",
              original_filename: "operations-handbook.md",
              content_type: "text/markdown",
              size_bytes: 1024,
              status: "ready",
              error_message: null,
              created_at: "2026-01-01T00:00:00Z",
              ready_at: "2026-01-01T00:00:01Z",
            },
          ]);
        }
        if (path.endsWith("/search")) {
          return jsonResponse({
            query: "retention",
            took_ms: 4,
            trace_id: "trace-123",
            results: [
              {
                chunk_id: "chunk-1",
                document_id: "document-1",
                document_title: "operations-handbook",
                text: "Production application logs are retained for 30 days.",
                locator: { section: "Document" },
                score: 0.82,
              },
            ],
          });
        }
        return jsonResponse({ detail: `Unhandled request: ${path}` }, 500);
      }),
    );

    render(<App />);
    await screen.findByText("Knowledge Lab");
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    const query = screen.getByPlaceholderText("Search concepts, clauses, or exact terms");
    fireEvent.change(query, { target: { value: "retention" } });
    fireEvent.click(screen.getByRole("button", { name: "keyword" }));
    fireEvent.click(within(screen.getByRole("main")).getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByText("Trace trace-123")).toBeInTheDocument();
    });
    expect(screen.getByText(/retained for 30 days/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "keyword" })).toHaveClass("active");
  });
});
