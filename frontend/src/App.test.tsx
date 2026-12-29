// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { System } from "@/features/System";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

test("shows an actionable message when the API is down", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("down")));
  render(<System />);
  expect((await screen.findByRole("alert")).textContent).toContain("Start the backend");
});
