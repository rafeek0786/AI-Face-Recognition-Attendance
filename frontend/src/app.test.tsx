import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import App from "./app";

const state = {
  csrf_token: "test-csrf",
  mode: "demo",
  profiles: [
    {
      code: "DEMO-A",
      name: "Demo profile A",
      sample_count: 5,
      consented_at: "2026-12-12T00:00:00Z",
    },
  ],
  summary: { profiles: 1, today: 0, total: 0 },
  calendar: [],
  job: null,
};
beforeEach(() => {
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value: function (this: HTMLDialogElement) {
      this.setAttribute("open", "");
    },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value: function (this: HTMLDialogElement) {
      this.removeAttribute("open");
    },
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, options?: RequestInit) => {
      if (path === "/api/workspace")
        return { ok: true, json: async () => ({ ...state, mode: "private" }) };
      if (path.startsWith("/api/history"))
        return {
          ok: true,
          json: async () => ({
            items: [],
            total: 0,
            page: 1,
            page_size: 8,
            pages: 0,
          }),
        };
      if(path.startsWith("/api/calendar"))return {ok:true,json:async()=>({items:[],month:new URLSearchParams(path.split("?")[1]).get("month"),timezone:"UTC"})};
      if (path === "/api/state") return { ok: true, json: async () => state };
      throw new Error(
        "Unexpected request " + path + " " + (options?.method || "GET"),
      );
    }),
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
describe("biometric consent boundaries", () => {
  it("loads only synthetic state and history; never starts a camera automatically", async () => {
    render(<App />);
    await screen.findByRole("button", { name: "Record demo check-in" });
    expect(screen.getByText("A demonstration. No camera.")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Generated texture profiles · synthetic UI events only.",
      ),
    ).toBeInTheDocument();
    expect(
      vi
        .mocked(fetch)
        .mock.calls.every(
          ([path]) =>
            String(path).startsWith("/api/state") ||
            String(path).startsWith("/api/history")||String(path).startsWith("/api/calendar"),
        ),
    ).toBe(true);
  });
  it("requires explicit private workspace consent and sends the CSRF header", async () => {
    render(<App />);
    await screen.findByRole("button", { name: "Record demo check-in" });
    fireEvent.click(screen.getByRole("button", { name: /Switch/ }));
    const dialog = screen.getByRole("dialog");
    const open = within(dialog).getByRole("button", {
      name: "Open private workspace",
    });
    expect(open).toBeDisabled();
    fireEvent.click(within(dialog).getByRole("checkbox"));
    expect(open).toBeEnabled();
    fireEvent.click(open);
    await waitFor(() =>
      expect(
        vi.mocked(fetch).mock.calls.some(([path]) => path === "/api/workspace"),
      ).toBe(true),
    );
    const call = vi
      .mocked(fetch)
      .mock.calls.find(([path]) => path === "/api/workspace")!;
    expect(JSON.parse(String(call[1]?.body))).toEqual({
      mode: "private",
      consent: true,
    });
    expect(new Headers(call[1]?.headers).get("X-CSRF-Token")).toBe("test-csrf");
  });
  it('loads previous-month counts from the complete calendar endpoint, not the state preview',async()=>{
    const previous=new Date();previous.setUTCDate(1);previous.setUTCMonth(previous.getUTCMonth()-1);const month=previous.toISOString().slice(0,7);
    const original=fetch;
    vi.stubGlobal('fetch',vi.fn(async(path:string,options?:RequestInit)=>path.startsWith('/api/calendar')?{ok:true,json:async()=>({items:path.includes(month)?[{utc_day:month+'-01',count:7}]:[],month,timezone:'UTC'})}:original(path,options)));
    render(<App/>);await screen.findByRole('button',{name:'Record demo check-in'});
    fireEvent.click(screen.getByRole('button',{name:'Previous month'}));
    expect(await screen.findByRole('button',{name:month+'-01, 7 recorded entries'})).toBeEnabled();
  });

  it('reports duplicate prevention from the actual result flag even when detail is generic',async()=>{
    const original=fetch;vi.stubGlobal('fetch',vi.fn(async(path:string,options?:RequestInit)=>path==='/api/demo/check-in'?{ok:true,json:async()=>({created:false,detail:'Synthetic check-in; no face recognition performed.',source:'synthetic_demo'})}:original(path,options)));
    render(<App/>);fireEvent.click(await screen.findByRole('button',{name:'Record demo check-in'}));
    expect(await screen.findByText('Already recorded today. Duplicate prevented.')).toBeVisible();
  });

});
