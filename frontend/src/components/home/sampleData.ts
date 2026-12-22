// Made-up figures for the homepage previews. They are deliberately generic:
// AutoInsight works with any database, so nothing here names an industry.

export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const KPIS = [
  { label: "Total value", value: "2.48M", change: 12.4 },
  { label: "Records", value: "8,640", change: 8.1 },
  { label: "Average value", value: "287", change: -2.3 },
  { label: "Open items", value: "134" },
];

/** Chart measures; values for Jan to Dec. */
export const SERIES = [
  { label: "Value", values: [152, 181, 214, 168, 176, 195, 208, 232, 204, 262, 236, 252].map((v) => v * 1000) },
  { label: "Records", values: [540, 610, 730, 590, 620, 680, 720, 800, 710, 910, 830, 900] },
];

export const RANKING = [
  { name: "Item A", count: 1240, value: "412K" },
  { name: "Item B", count: 980, value: "356K" },
  { name: "Item C", count: 760, value: "241K" },
  { name: "Item D", count: 640, value: "198K" },
  { name: "Item E", count: 510, value: "153K" },
];
