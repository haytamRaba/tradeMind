export const CASABLANCA_SNAPSHOT_DATE = "2026-12-15";

export const CASABLANCA_MARKET_CAP = 951_738_964_302.07;

export const CASABLANCA_SECTORS = [
  { name: "Banks", share: 28.3, color: "#2563eb" },
  { name: "Mining", share: 16.5, color: "#7c3aed" },
  { name: "Construction & Building Materials", share: 12.7, color: "#0891b2" },
  { name: "Telecommunications", share: 7.9, color: "#059669" },
  { name: "Transportation Services", share: 5.9, color: "#d97706" },
  { name: "Others", share: 28.6, color: "#94a3b8" },
] as const;

export const CASABLANCA_TOP_STOCKS = [
  { ticker: "MNG", name: "MANAGEM", sector: "Mining", marketCap: 144_986_340_720 },
  { ticker: "ATW", name: "ATTIJARIWAFA BANK", sector: "Banks", marketCap: 142_638_376_257 },
  { ticker: "IAM", name: "ITISSALAT AL-MAGHRIB", sector: "Telecommunications", marketCap: 75_602_199_240 },
  { ticker: "MSA", name: "SODEP MARSA MAROC", sector: "Transportation Services", marketCap: 56_367_820_800 },
  { ticker: "BCP", name: "BCP", sector: "Banks", marketCap: 49_730_230_895.8 },
  { ticker: "BOA", name: "BANK OF AFRICA", sector: "Banks", marketCap: 40_122_039_270 },
  { ticker: "HOL", name: "HOLCIM MAROC", sector: "Construction & Building Materials", marketCap: 36_318_422_000 },
  { ticker: "TQM", name: "TAQA MOROCCO", sector: "Electricity", marketCap: 35_382_813_000 },
  { ticker: "SGTM", name: "SGTM", sector: "Construction & Building Materials", marketCap: 32_820_000_000 },
  { ticker: "TGCC", name: "TGCC", sector: "Construction & Building Materials", marketCap: 20_111_112_560 },
] as const;
