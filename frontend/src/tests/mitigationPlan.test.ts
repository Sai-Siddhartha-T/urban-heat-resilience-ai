import { it, expect } from "vitest";
import { assess, empty } from "../components/simulation/plan";
it("withholds totals for missing inputs", () => {
  const d = empty();
  d.share.trees = 20;
  expect(assess(d).total).toBeNull();
  d.space.Ground = "100";
  expect(assess(d).total).toBeNull();
});
it("prices eligible surfaces separately and checks readiness", () => {
  const d = {
    ...empty(),
    name: "Test",
    owner: "Works",
    checked: true,
    share: { trees: 20, cool_roofs: 50 },
    space: { Ground: "1000", Roof: "200" },
    rate: { trees: "15", cool_roofs: "20" },
    budget: "5000",
  };
  expect(assess(d).total).toBe(5000);
  expect(assess(d).issues).toEqual([]);
  d.budget = "4999";
  expect(assess(d).issues).toContain("Cost exceeds budget.");
});
it("rejects double allocation", () => {
  const d = empty();
  d.share = { green_roofs: 60, cool_roofs: 50 };
  expect(assess(d).issues).toContain("Roof allocation exceeds 100%.");
});
