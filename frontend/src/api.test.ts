import { describe, expect, it } from "vitest";
import { cameraBusy, historyQuery, monthCells, shiftMonth } from "./api";
describe("UTC calendar and attendance filters", () => {
  it("keeps leap-day and Monday-first calendar alignment", () => {
    const cells = monthCells("2028-02");
    expect(cells[0]).toBeNull();
    expect(cells[1]).toBe("2028-02-01");
    expect(cells).toContain("2028-02-29");
    expect(cells.filter(Boolean)).toHaveLength(29);
  });
  it("crosses year boundaries without local timezone drift", () => {
    expect(shiftMonth("2026-12", 1)).toBe("2027-01");
    expect(shiftMonth("2027-01", -1)).toBe("2026-12");
  });
  it("preserves the actual source and special characters in export/search filters", () => {
    const query = new URLSearchParams(
      historyQuery(
        {
          start: "2026-01-01",
          end: "2026-01-31",
          source: "synthetic_demo",
          search: "A&B + person",
        },
        2,
      ),
    );
    expect(query.get("source")).toBe("synthetic_demo");
    expect(query.get("search")).toBe("A&B + person");
    expect(query.get("page")).toBe("2");
  });
});

describe('truthful camera lifecycle',()=>{
 it('waits for confirmed driver release after cancellation',()=>{
  expect(cameraBusy({status:'running'})).toBe(true);
  expect(cameraBusy({status:'cancelled',camera_released:false})).toBe(true);
  expect(cameraBusy({status:'cancelled',camera_released:true})).toBe(false);
  expect(cameraBusy({status:'failed',camera_released:true})).toBe(false);
 });
});
