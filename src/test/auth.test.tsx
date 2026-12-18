import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AuthProvider, useAuth } from "@/lib/auth";

function TestConsumer() {
  const { isLoading, user } = useAuth();
  return (
    <div>
      <span data-testid="loading">{String(isLoading)}</span>
      <span data-testid="user">{user ? "logged-in" : "anonymous"}</span>
    </div>
  );
}

describe("Auth context", () => {
  it("throws error when useAuth is consumed outside AuthProvider", () => {
    // Suppress console.error in React for expected boundary error
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(() => render(<TestConsumer />)).toThrow("useAuth must be used within an AuthProvider");
    spy.mockRestore();
  });

  it("renders AuthProvider and initializes with loading state", async () => {
    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    );

    expect(screen.getByTestId("loading")).toBeDefined();
    // After initialization completes, loading becomes false and user is anonymous
    await waitFor(() => {
      expect(screen.getByTestId("loading").textContent).toBe("false");
    });
    expect(screen.getByTestId("user").textContent).toBe("anonymous");
  });
});
