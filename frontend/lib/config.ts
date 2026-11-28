// Đọc cấu hình lúc build (NEXT_PUBLIC_* được nhúng vào mã trình duyệt). Xem .env.local.example.
export type ApiMode = "mock" | "live";

export const API_MODE: ApiMode = process.env.NEXT_PUBLIC_API_MODE === "live" ? "live" : "mock";
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");

/** Trang tuyển sinh chính thức (đã có trong source_url của dữ liệu). */
export const OFFICIAL_URL = "https://ts.hust.edu.vn";
