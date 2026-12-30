import { cookies } from "next/headers";
import { redirect } from "next/navigation";

export const apiBase =
  process.env.API_URL ??
  (process.env.NODE_ENV === "production" ? "http://api:8000" : "http://127.0.0.1:8000");

export async function fetchAdmin(path: string, method = "GET", body?: unknown) {
  const auth = path.startsWith("/auth/");
  const token = (await cookies()).get("shiftsync")?.value;
  if (!auth && !token) redirect("/login");
  let response: Response;
  try {
    response = await fetch(apiBase + path, {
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
    return null;
  }
  if (response.status === 401 && !auth) redirect("/login");
  return response;
}
