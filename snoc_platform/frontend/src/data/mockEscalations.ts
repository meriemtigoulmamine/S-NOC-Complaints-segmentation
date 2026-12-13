// Mock escalation data for development: sample human-review tickets with a
// mix of statuses (pending / in_review / resolved), priorities, and reasons
// matching real workflow failure modes (parsing failures, timeouts, etc.).
export const escalationStats = {
  // Counters and trends shown in the escalations header cards.
  total: 47,
  pending: 28,
  inReview: 12,
  resolvedToday: 7,
  pendingTrend: "+8.2%",
  inReviewTrend: "+15.3%",
  resolvedTrend: "-2.1%",
};

// Shape of one escalation ticket.
export interface Escalation {
  id: string;
  requestId: string;
  posCode: string;
  type: "Unlock Account" | "OTP Update" | "VPN Access" | "Password Reset";
  reason: string;
  priority: "high" | "medium" | "low";
  status: "pending" | "in_review" | "resolved";
  escalatedAt: string;
  elapsed: string;
  assignedTo: string | null;
  notes?: string;
}

// Sample escalation tickets (one per representative scenario).
export const escalations: Escalation[] = [
  { id: "ESC-001", requestId: "REQ-8842", posCode: "87452369", type: "Unlock Account", reason: "Accented character parsing failed in customer name", priority: "high", status: "pending", escalatedAt: "2026-07-21 09:15", elapsed: "3h 12m", assignedTo: null, notes: "Customer requested escalation after 3 failed AI attempts" },
  { id: "ESC-002", requestId: "REQ-8791", posCode: "52146982", type: "OTP Update", reason: "POS terminal not found in database", priority: "high", status: "in_review", escalatedAt: "2026-07-21 07:30", elapsed: "4h 57m", assignedTo: "Amira R.", notes: "Regional manager asked for manual review" },
  { id: "ESC-003", requestId: "REQ-8765", posCode: "214756987", type: "VPN Access", reason: "Multiple failed validation attempts", priority: "medium", status: "in_review", escalatedAt: "2026-07-21 10:45", elapsed: "1h 42m", assignedTo: "Nacer M." },
  { id: "ESC-004", requestId: "REQ-8723", posCode: "369852147", type: "Password Reset", reason: "Business API returned timeout error", priority: "low", status: "resolved", escalatedAt: "2026-07-20 14:20", elapsed: "1d 2h", assignedTo: "Ahmed K.", notes: "Requires supervisor approval for override" },
  { id: "ESC-005", requestId: "REQ-8698", posCode: "987456321", type: "Unlock Account", reason: "Customer ID mismatch across systems", priority: "medium", status: "pending", escalatedAt: "2026-07-21 08:00", elapsed: "4h 27m", assignedTo: null },
  { id: "ESC-006", requestId: "REQ-8654", posCode: "741852963", type: "OTP Update", reason: "Unsupported document format in attachment", priority: "high", status: "pending", escalatedAt: "2026-07-21 11:30", elapsed: "57m", assignedTo: null, notes: "Pending documentation from customer" },
  { id: "ESC-007", requestId: "REQ-8621", posCode: "852147369", type: "VPN Access", reason: "Region code not recognized by validation schema", priority: "low", status: "resolved", escalatedAt: "2026-07-19 16:00", elapsed: "2d 1h", assignedTo: "Fatima B." },
  { id: "ESC-008", requestId: "REQ-8597", posCode: "87452369", type: "Password Reset", reason: "Duplicate request detected within 24h window", priority: "medium", status: "in_review", escalatedAt: "2026-07-21 06:15", elapsed: "6h 12m", assignedTo: "Youcef M.", notes: "Awaiting confirmation from store manager" },
  { id: "ESC-009", requestId: "REQ-8563", posCode: "369852147", type: "Unlock Account", reason: "Accented character parsing failed in customer name", priority: "high", status: "pending", escalatedAt: "2026-07-21 12:00", elapsed: "27m", assignedTo: null },
  { id: "ESC-010", requestId: "REQ-8532", posCode: "52146982", type: "OTP Update", reason: "Business API returned timeout error", priority: "low", status: "pending", escalatedAt: "2026-07-20 09:45", elapsed: "1d 7h", assignedTo: null },
];
