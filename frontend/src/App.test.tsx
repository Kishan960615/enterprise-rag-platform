import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { App } from "./App";

describe("App", () => {
  it("presents the evidence-first sign-in experience", () => {
    sessionStorage.clear();
    render(<App />);
    expect(screen.getByText(/Answers your team can trace/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });
});
