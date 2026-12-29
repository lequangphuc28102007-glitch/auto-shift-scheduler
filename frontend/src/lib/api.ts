"use server";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import type {
  Assignment,
  AvailabilityInput,
  AvailabilityReceipt,
  Job,
  PublicSchedule,
  Schedule,
  ScheduleDetail,
  Template,
  Workspace,
} from "../types";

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
    if (!response.ok) return { error: errors[response.status] ?? "Dịch vụ đang bận. Hãy thử lại sau." };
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

type Result<T> = { data: T; error?: never } | { error: string; data?: never };

async function admin<T>(path: string, method = "GET", body?: unknown): Promise<Result<T>> {
  const auth = path.startsWith("/auth/");
  const token = (await cookies()).get("shiftsync")?.value;
  if (!auth && !token) redirect("/login");
  let response: Response;
  try {
    response = await fetch(base + path, {
      method,
      cache: "no-store",
      signal: AbortSignal.timeout(12000),
      headers: {
        "Content-Type": "application/json",
        ...(!auth && { Authorization: `Bearer ${token}` }),
      },
      body: JSON.stringify(body),
    });
  } catch {
    return { error: "Không kết nối được máy chủ. Hãy thử lại." };
  }
  if (response.status === 401 && !auth) redirect("/login");
  if (response.ok) return { data: await response.json() };
  const messages: Record<number, string> = {
    401: "Email hoặc mật khẩu không đúng.",
    404: "Không tìm thấy dữ liệu hoặc bạn không có quyền truy cập.",
    409: auth
      ? "Email này đã được đăng ký."
      : path === "/schedules"
        ? "Tuần này đã có lịch."
        : method === "PATCH"
          ? "Không thể đổi ca. Kiểm tra lịch bận, trùng ca, giới hạn giờ và khóa ca."
          : "Lịch đã thay đổi. Hãy tải lại trang.",
    422:
      path === "/schedules"
        ? "Kiểm tra ngày bắt đầu và chọn hạn gửi trong tương lai."
        : "Thông tin chưa hợp lệ. Hãy kiểm tra lại.",
    429: "Đã xếp lịch quá nhiều lần. Vui lòng thử lại sau một phút.",
  };
  return { error: messages[response.status] ?? "Không thể thực hiện. Hãy thử lại sau." };
}

export async function authenticate(_: string, form: FormData) {
  const credentials = { email: form.get("email"), password: form.get("password") };
  if (form.get("mode") === "register") {
    const registration = await admin("/auth/register", "POST", credentials);
    if (registration.error) return registration.error;
  }
  const result = await admin<{ access_token: string }>("/auth/login", "POST", credentials);
  if (!result.data) return result.error;
  (await cookies()).set("shiftsync", result.data.access_token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: (await headers()).get("x-forwarded-proto") === "https",
  });
  redirect("/dashboard");
}

export async function logout() {
  (await cookies()).delete("shiftsync");
  redirect("/login");
}

export async function workspaces() {
  return admin<Workspace[]>("/workspaces");
}

export async function createWorkspace(_: string, form: FormData) {
  const result = await admin<Workspace>("/workspaces", "POST", {
    name: form.get("name"),
    timezone: form.get("timezone"),
    opens_at: form.get("opens_at"),
    closes_at: form.get("closes_at"),
  });
  if (!result.data) return result.error;
  redirect(`/dashboard/settings?workspace=${result.data.id}`);
}

export async function schedules(id: number) {
  return admin<Schedule[]>(`/workspaces/${Number(id)}/schedules`);
}

export async function createSchedule(_: string, form: FormData) {
  const result = await admin<Schedule>("/schedules", "POST", {
    workspace_id: Number(form.get("workspace_id")),
    week_start_date: form.get("week_start_date"),
    deadline_at: form.get("deadline_at"),
  });
  if (!result.data) return result.error;
  redirect(`/dashboard?workspace=${result.data.workspace_id}&created=${result.data.id}`);
}

export async function templates(id: number) {
  return admin<Template[]>(`/workspaces/${Number(id)}/shift-templates`);
}

export async function saveTemplates(id: number, rows: Template[]) {
  return admin<Template[]>(`/workspaces/${Number(id)}/shift-templates`, "PUT", rows);
}

export async function scheduleDetail(id: number) {
  return admin<ScheduleDetail>(`/schedules/${Number(id)}`);
}

export async function solve(id: number) {
  return admin<{ job_id: number }>(`/schedules/${Number(id)}/solve`, "POST");
}

export async function jobStatus(id: number) {
  return admin<Job>(`/solver-jobs/${Number(id)}`);
}

export async function patchAssignment(
  id: number,
  change: { is_locked: boolean } | { availability_id: number },
) {
  return admin<Assignment>(`/assignments/${Number(id)}`, "PATCH", change);
}

export async function publish(id: number) {
  return admin<{ status: "published" }>(`/schedules/${Number(id)}/publish`, "POST");
}
