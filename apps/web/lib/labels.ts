export const SECTION_STATUS: Record<string, string> = {
  DRAFT: "Bản nháp", IN_REVIEW: "Chờ duyệt", NEEDS_REVISION: "Cần sửa", NEEDS_DECISION: "Cần quyết định",
  APPROVED: "Đã duyệt", STALE: "Lỗi thời (dữ liệu đổi)", NOT_STARTED: "Chưa viết",
};
export const TASK_STATUS: Record<string, string> = {
  READY: "Chờ chạy", RUNNING: "Đang chạy", WAITING_INPUT: "Chờ đầu vào", FAILED: "Lỗi", CANCELLED: "Đã huỷ", SUCCEEDED: "Xong",
};
export const STAGE: Record<string, string> = {
  draft: "Viết bản nháp", review_content: "Phản biện nội dung", visual: "Đề xuất hình/bảng", calc: "Tính toán kiểm tra",
  machine_check: "Kiểm máy", review_consolidated: "Phản biện tổng hợp", revise: "Sửa theo phản biện", recheck: "Tái kiểm",
  research_official: "Tra cứu nguồn chính thức", research_studies: "Nghiên cứu đối chứng", counter_evidence: "Tìm phản chứng",
  propose_gpt: "Đề xuất phương án (ChatGPT)", propose_claude: "Đề xuất phương án (Claude)", spatial_check: "Kiểm không gian", chat: "Trao đổi",
};
export const ROLE: Record<string, string> = {
  project_lead: "Chủ nhiệm", specialist: "Chuyên gia bộ môn", reviewer: "Người phản biện", viewer: "Người xem",
  system_admin: "Quản trị hệ thống", company_admin: "Quản trị công ty",
};
export const ISSUE_STATUS: Record<string, string> = {
  OPEN: "Mở", RESPONDED: "Đã phản hồi", REOPENED: "Mở lại", CLOSED: "Đã đóng", WONTFIX: "Không sửa (có lý do)",
};
export const SEVERITY: Record<string, string> = { BLOCKER: "Chặn", MAJOR: "Lớn", MINOR: "Nhỏ" };
export const PROVIDER: Record<string, string> = {
  openai: "ChatGPT", anthropic: "Claude", gemini: "Gemini", perplexity: "Perplexity", local: "Máy (cục bộ)", mock: "Nội bộ (không gọi AI)",
};
export function providerLabel(p?: string | null) {
  if (!p) return "-";
  if (p.startsWith("mock:")) return `MÔ PHỎNG (${PROVIDER[p.slice(5)] || p.slice(5)})`;
  return PROVIDER[p] || p;
}
export function tone(status?: string): string {
  switch (status) {
    case "ok": case "APPROVED": case "SUCCEEDED": case "CLOSED": case "verified": case "EXPORTED": return "ok";
    case "bad": case "NEEDS_DECISION": case "FAILED": case "BLOCKER": case "BLOCKED": case "STALE": case "conflict": case "rejected": return "bad";
    case "warn": case "IN_REVIEW": case "RUNNING": case "MAJOR": case "WAITING_INPUT": case "NEEDS_REVISION": case "candidate": return "warn";
    default: return "muted";
  }
}
export function fmtTime(s?: string | null) {
  if (!s) return "-";
  return new Date(s).toLocaleString("vi-VN", { hour12: false });
}
export function fmtUsd(n?: number | string | null) {
  return n === null || n === undefined ? "-" : `${Number(n).toLocaleString("vi-VN", { maximumFractionDigits: 4 })} USD`;
}
