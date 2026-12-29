"use server";

import type { AvailabilityInput, AvailabilityReceipt, PublicSchedule } from "../types";

const base =
  process.env.API_URL ??
  (process.env.NODE_ENV === "production" ? "http://api:8000" : "http://127.0.0.1:8000");

const errors: Record<number, string> = {
  403: "Mã sửa không đúng. Hãy kiểm tra lại tên và mã của bạn.",
  404: "Liên kết không hợp lệ. Hãy xin quản lý đường dẫn mới.",
  409: "Tên này đã đăng ký. Nhập mã sửa để cập nhật hoặc dùng tên khác nếu trùng tên.",
  410: "Đợt đăng ký đã đóng. Hãy liên hệ quản lý nếu cần thay đổi.",
  422: "Thông tin chưa hợp lệ. Hãy kiểm tra số giờ và các ca đã chọn.",
  429: "Có quá nhiều lượt gửi. Vui lòng thử lại sau một phút.",
};

async function request<T>(token: string, data?: AvailabilityInput) {
  if (!/^[\w-]+$/.test(token)) return { error: errors[404] };
  const path = `/public/schedules/${token}${data ? "/availabilities" : ""}`;
  try {
    const response = await fetch(base + path, {
      cache: "no-store",
      signal: AbortSignal.timeout(12000),
      ...(data && {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      }),
    });
    if (!response.ok)
      return { error: errors[response.status] ?? "Dịch vụ đang bận. Hãy thử lại sau." };
    return { data: (await response.json()) as T };
  } catch {
    return { error: "Không thể kết nối. Hãy kiểm tra mạng và thử lại." };
  }
}

export async function getSchedule(token: string) {
  return request<PublicSchedule>(token);
}

export async function saveAvailability(token: string, data: AvailabilityInput) {
  return request<AvailabilityReceipt>(token, data);
}
