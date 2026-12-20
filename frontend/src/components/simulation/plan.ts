export const interventions = [
  {
    key: "trees",
    label: "Tree planting",
    group: "Ground",
    max: 50,
    check:
      "Survey walking routes, roots, utilities and irrigation. Allow time for canopy growth.",
  },
  {
    key: "parks",
    label: "Pocket parks",
    group: "Ground",
    max: 40,
    check: "Confirm public access, land ownership and maintenance capacity.",
  },
  {
    key: "green_corridors",
    label: "Green corridors",
    group: "Ground",
    max: 40,
    check: "Connect shaded routes without blocking emergency access.",
  },
  {
    key: "reflective_pavements",
    label: "Reflective paving",
    group: "Ground",
    max: 50,
    check:
      "Pilot a small section and check glare, slip resistance and pedestrian heat exposure.",
  },
  {
    key: "cool_roofs",
    label: "Cool roofs",
    group: "Roof",
    max: 60,
    check:
      "Verify roof condition, reflectance, glare and permission from owners.",
  },
  {
    key: "green_roofs",
    label: "Green roofs",
    group: "Roof",
    max: 60,
    check:
      "Obtain structural review and confirm waterproofing, drainage and water supply.",
  },
];
export type Draft = {
  name: string;
  owner: string;
  notes: string;
  budget: string;
  space: Record<string, string>;
  rate: Record<string, string>;
  share: Record<string, number>;
  water: boolean;
  checked: boolean;
};
export function empty(): Draft {
  return {
    name: "",
    owner: "",
    notes: "",
    budget: "",
    space: {},
    rate: {},
    share: {},
    water: false,
    checked: false,
  };
}
function positive(v: string) {
  const n = Number(v);
  return Number.isFinite(n) && n > 0 ? n : null;
}
export function assess(d: Draft) {
  const issues: string[] = [];
  const groups = ["Ground", "Roof"].map((group) => {
    const used = interventions
      .filter((v) => v.group === group)
      .reduce((s, v) => s + (d.share[v.key] ?? 0), 0);
    const space = positive(d.space[group]);
    if (used > 100) issues.push(group + " allocation exceeds 100%.");
    if (used && !space)
      issues.push("Enter eligible " + group.toLowerCase() + " area.");
    return { group, used, space };
  });
  const items = interventions
    .filter((v) => d.share[v.key] > 0)
    .map((v) => {
      const share = d.share[v.key],
        base = positive(d.space[v.group]),
        rate = positive(d.rate[v.key]);
      const area = base ? (base * share) / 100 : null;
      const cost = area && rate ? area * rate : null;
      if (!rate)
        issues.push("Add a local rate for " + v.label.toLowerCase() + ".");
      if (share > v.max || !Number.isInteger(share))
        issues.push("Invalid allocation for " + v.label + ".");
      return { ...v, share, area, rate, cost };
    });
  if (!items.length) issues.push("Choose at least one intervention.");
  const total =
    items.length && items.every((i) => i.cost != null)
      ? items.reduce((s, i) => s + i.cost!, 0)
      : null;
  const budget = positive(d.budget);
  if (!budget) issues.push("Enter a budget.");
  if (total != null && budget != null && total > budget)
    issues.push("Cost exceeds budget.");
  if (!d.name.trim() || !d.owner.trim())
    issues.push("Name the plan and responsible team.");
  if (!d.checked) issues.push("Confirm site checks before review.");
  return { issues, total, budget, items, groups };
}
