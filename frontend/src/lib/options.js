// Shared option lists for forms. Keys match the backend (backend/pricing.py, backend/schemas.py).

export const TOWNS = [
  "Barrie",
  "Innisfil",
  "Springwater",
  "Oro-Medonte",
  "Essa",
  "Orillia",
  "Bradford West Gwillimbury",
  "New Tecumseth",
  "Collingwood",
  "Wasaga Beach",
  "Midland",
  "Penetanguishene",
  "Clearview",
  "Severn",
  "Tay",
  "Tiny",
  "Ramara",
  "Adjala-Tosorontio",
  "Other",
].map((t) => ({ value: t, label: t }));

export const PROJECT_TYPES = [
  { value: "kitchen", label: "Kitchen" },
  { value: "bathroom", label: "Bathroom" },
  { value: "basement", label: "Basement" },
  { value: "roofing", label: "Roofing" },
  { value: "deck", label: "Deck" },
  { value: "windows_doors", label: "Windows & doors" },
  { value: "furnace_ac", label: "Furnace & A/C" },
  { value: "addition", label: "Addition" },
];

export const PROJECT_TYPE_LABEL = Object.fromEntries(PROJECT_TYPES.map((p) => [p.value, p.label]));

export const TRADES = [
  { value: "electrical", label: "Electrical" },
  { value: "plumbing", label: "Plumbing" },
  { value: "hvac_gas", label: "HVAC & gas" },
  { value: "framing_carpentry", label: "Framing & carpentry" },
  { value: "drywall_taping", label: "Drywall & taping" },
  { value: "tile_flooring", label: "Tile & flooring" },
  { value: "painting", label: "Painting" },
  { value: "roofing", label: "Roofing" },
  { value: "concrete_excavation", label: "Concrete & excavation" },
  { value: "other", label: "Other" },
];

export const CONTRACTOR_TRADES = [{ value: "general", label: "General contractor / renovator" }, ...TRADES];

export const BUDGET_RANGES = [
  { value: "0-10000", label: "Under $10,000", low: 0, high: 10_000 },
  { value: "10000-25000", label: "$10,000–$25,000", low: 10_000, high: 25_000 },
  { value: "25000-50000", label: "$25,000–$50,000", low: 25_000, high: 50_000 },
  { value: "50000-75000", label: "$50,000–$75,000", low: 50_000, high: 75_000 },
  { value: "75000-100000", label: "$75,000–$100,000", low: 75_000, high: 100_000 },
  { value: "100000-150000", label: "$100,000–$150,000", low: 100_000, high: 150_000 },
  { value: "150000-", label: "Over $150,000", low: 150_000, high: null },
  { value: "unsure", label: "Not sure yet", low: null, high: null },
];

export const TIMELINES = ["As soon as possible", "Within 3 months", "3–6 months", "6–12 months", "Just planning"].map(
  (t) => ({ value: t, label: t }),
);

export const BADGE_LABEL = {
  business: "Business",
  insurance: "Insurance",
  licence: "Licence",
  wsib: "WSIB",
  reviews: "Reviews",
};

export const SUPPLIER_CATEGORIES = [
  "Cabinets & countertops",
  "Appliances",
  "Plumbing fixtures",
  "Tile & stone",
  "Flooring",
  "Lumber & building supply",
  "Decking & railings",
  "Roofing materials",
  "Windows & doors",
  "Heating & cooling equipment",
  "Lighting & electrical",
  "Home improvement financing",
];

/** Placeholder sponsor slots per project type, shown when fewer than three real partners exist. */
export const SPONSOR_SLOTS = {
  kitchen: [
    ["Cabinets & countertops", "Free in-home design visit"],
    ["Appliances", "Package pricing on a full set"],
    ["Home renovation financing", "Pre-approval in minutes"],
  ],
  bathroom: [
    ["Plumbing fixtures", "Showroom pricing for HomeLynk homeowners"],
    ["Tile & stone", "Free take-off from your drawings"],
    ["Home renovation financing", "Pre-approval in minutes"],
  ],
  basement: [
    ["Flooring", "Free measure and quote"],
    ["Lumber & building supply", "Delivery across Simcoe County"],
    ["Home renovation financing", "Pre-approval in minutes"],
  ],
  roofing: [
    ["Roofing materials", "Colour samples delivered to your door"],
    ["Lumber & building supply", "Delivery across Simcoe County"],
    ["Home renovation financing", "Pre-approval in minutes"],
  ],
  deck: [
    ["Decking & railings", "Composite samples to take home"],
    ["Lumber & building supply", "Delivery across Simcoe County"],
    ["Home renovation financing", "Pre-approval in minutes"],
  ],
  windows_doors: [
    ["Windows & doors", "Free in-home measure"],
    ["Lumber & building supply", "Trim and millwork to match"],
    ["Home renovation financing", "Pre-approval in minutes"],
  ],
  furnace_ac: [
    ["Heating & cooling equipment", "Rebate paperwork handled for you"],
    ["Lighting & electrical", "Smart thermostats in stock"],
    ["Home renovation financing", "Pre-approval in minutes"],
  ],
  addition: [
    ["Lumber & building supply", "Delivery across Simcoe County"],
    ["Windows & doors", "Free take-off from your drawings"],
    ["Home renovation financing", "Pre-approval in minutes"],
  ],
};
