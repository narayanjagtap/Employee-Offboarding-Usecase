import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { apiFetch, getCookieValue, SimulatorApiError } from "../api/http";
import { ConfirmDialog } from "../components/ConfirmDialog";
import {
  CapabilityUnavailablePanel,
  ExceptionPanel,
  OperationResultBanner,
} from "../components/FeedbackPanels";
import { StatusBadge, toneForOperationStatus } from "../components/StatusBadge";

describe("HTTP BFF & CSRF helper", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    document.cookie = "entra_ui_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
  });

  it("extracts CSRF cookie and sets X-CSRF-Token on POST mutations", async () => {
    document.cookie = "entra_ui_csrf=csrf-tok-abc123; path=/";
    expect(getCookieValue("entra_ui_csrf")).toBe("csrf-tok-abc123");

    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", mockFetch);

    await apiFetch("/v1/apps/entra/accounts/acc-1/disable", {
      method: "POST",
      body: JSON.stringify({ case_id: "C1" }),
    });

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [, init] = mockFetch.mock.calls[0] as [string, RequestInit];
    const hdrs = init.headers as Headers;
    expect(hdrs.get("X-CSRF-Token")).toBe("csrf-tok-abc123");
    expect(init.credentials).toBe("same-origin");
  });

  it("raises SimulatorApiError with DEC-02 envelope details on 409 conflict", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            status: "CONFLICT",
            outcome: "exception",
            message_code: "DEFAULT_MFA_PHONE_PROTECTED",
            exception_record_id: "exc-99",
            detail: "Cannot delete default Azure MFA phone",
          }),
          { status: 409, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );

    await expect(
      apiFetch("/v1/apps/entra/accounts/acc-1/auth-methods/m-1/remove", { method: "POST" }),
    ).rejects.toMatchObject({
      httpStatus: 409,
      envelope: {
        message_code: "DEFAULT_MFA_PHONE_PROTECTED",
        exception_record_id: "exc-99",
      },
    } satisfies Partial<SimulatorApiError>);
  });
});

describe("Feedback Panels, Badges & ConfirmDialog", () => {
  it("renders CapabilityUnavailablePanel and ExceptionPanel cleanly", () => {
    render(
      <div>
        <CapabilityUnavailablePanel capabilityName="sign_in_telemetry" />
        <ExceptionPanel
          exceptionRecordId="exc-dec02-1"
          messageCode="DEFAULT_MFA_PHONE_PROTECTED"
          detail="Default MFA mobile blocked."
        />
      </div>,
    );
    expect(screen.getByTestId("capability-unavailable-panel")).toHaveTextContent("sign_in_telemetry");
    expect(screen.getByTestId("dec02-exception-panel")).toHaveTextContent("exc-dec02-1");
    expect(screen.getByTestId("dec02-exception-panel")).toHaveTextContent(
      "DEFAULT_MFA_PHONE_PROTECTED",
    );
  });

  it("shows Poll Operation button when OperationResultBanner is ACCEPTED", () => {
    const onPoll = vi.fn();
    render(
      <OperationResultBanner
        result={{
          execution_id: "exec-1",
          operation_id: "op-delayed-1",
          status: "ACCEPTED",
          outcome: "none",
          request_id: "req-1",
          observed_at: "2026-12-14T09:00:00Z",
          message_code: "DELAY_PROPAGATION",
          detail: "Propagation pending until clock advances.",
          error_provenance: "SIM-FAULT",
          exception_record_id: null,
          limitations: ["Visible after effective_at"],
        }}
        onPoll={onPoll}
      />,
    );
    fireEvent.click(screen.getByText("Poll Operation"));
    expect(onPoll).toHaveBeenCalledWith("op-delayed-1");
    expect(toneForOperationStatus("COMPLETED")).toBe("green");
    expect(toneForOperationStatus("ACCEPTED")).toBe("amber");
  });

  it("handles ConfirmDialog Escape and Confirm callbacks", () => {
    const onCancel = vi.fn();
    const onConfirm = vi.fn();
    render(
      <ConfirmDialog
        open
        title="Block Sign-In"
        description="Sets sign_in_allowed=false"
        confirmLabel="Block Now"
        onCancel={onCancel}
        onConfirm={onConfirm}
      >
        <StatusBadge tone="amber">Test Child</StatusBadge>
      </ConfirmDialog>,
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onCancel).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByTestId("confirm-dialog-submit"));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});
