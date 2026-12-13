// Mock POS account data for development, used until the backend is fully
// wired into the POS accounts pages. Realistic values (Djezzy-style POS
// codes, Algerian regions, phone numbers) allow UI work without an API.
export const accountStats = {
  // High-level account statistics shown in the accounts header cards.
  total: 1247,
  unlocked: { count: 1180, trend: "5.2%", direction: "up" as const },
  locked: { count: 67, trend: "3.4%", direction: "up" as const },
};

// Display shape of one POS terminal used by the mock list.
export interface POSAccount {
  id: string;
  posCode: string;
  status: "locked" | "unlocked";
  region: string;
  lastActivity: string;
  activityLevel: "recent" | "moderate" | "old";
  owner: string;
  phone: string;
  email: string;
  createdAt: string;
  firmwareVersion: string;
  lastMaintenance: string;
  complaints: number;
}

// The four regions used across the mock data and filters.
export const REGIONS = ["centre", "est", "ouest", "sud"];

// Sample POS accounts covering every status/region/activity combination so
// all table filters and badges can be exercised during development.
export const posAccounts: POSAccount[] = [
  { id: "1", posCode: "87452369", status: "unlocked", region: "centre", lastActivity: "2 min ago", activityLevel: "recent", owner: "Ahmed K.", phone: "+213 555 012 345", email: "ahmed.k@s-noc.dz", createdAt: "2024-03-15", firmwareVersion: "v3.2.1", lastMaintenance: "2026-06-20", complaints: 3 },
  { id: "2", posCode: "52146982", status: "locked", region: "ouest", lastActivity: "1 hour ago", activityLevel: "moderate", owner: "Fatima B.", phone: "+213 555 098 765", email: "fatima.b@s-noc.dz", createdAt: "2023-11-08", firmwareVersion: "v3.1.4", lastMaintenance: "2026-05-10", complaints: 0 },
  { id: "3", posCode: "214756987", status: "unlocked", region: "est", lastActivity: "5 min ago", activityLevel: "recent", owner: "Youcef M.", phone: "+213 555 111 222", email: "youcef.m@s-noc.dz", createdAt: "2024-01-22", firmwareVersion: "v3.2.1", lastMaintenance: "2026-07-01", complaints: 12 },
  { id: "4", posCode: "369852147", status: "locked", region: "centre", lastActivity: "2 days ago", activityLevel: "old", owner: "Nadia L.", phone: "+213 555 333 444", email: "nadia.l@s-noc.dz", createdAt: "2023-08-14", firmwareVersion: "v3.0.8", lastMaintenance: "2026-03-15", complaints: 1 },
  { id: "5", posCode: "987456321", status: "unlocked", region: "centre", lastActivity: "10 min ago", activityLevel: "recent", owner: "Samir T.", phone: "+213 555 555 666", email: "samir.t@s-noc.dz", createdAt: "2024-06-01", firmwareVersion: "v3.2.1", lastMaintenance: "2026-07-10", complaints: 2 },
  { id: "6", posCode: "741852963", status: "locked", region: "est", lastActivity: "3 hours ago", activityLevel: "moderate", owner: "Karim D.", phone: "+213 555 777 888", email: "karim.d@s-noc.dz", createdAt: "2023-05-20", firmwareVersion: "v3.1.4", lastMaintenance: "2026-04-22", complaints: 8 },
  { id: "7", posCode: "852147369", status: "locked", region: "ouest", lastActivity: "5 days ago", activityLevel: "old", owner: "Amine R.", phone: "+213 555 999 000", email: "amine.r@s-noc.dz", createdAt: "2023-09-30", firmwareVersion: "v3.0.8", lastMaintenance: "2026-02-18", complaints: 0 },
];

export interface OperationHistory {
  id: string;
  date: string;
  operation: string;
  status: "success" | "failed" | "pending";
  performed_by: string;
  details?: string;
}
