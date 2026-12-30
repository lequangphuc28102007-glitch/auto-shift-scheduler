import { fetchAdmin } from "../../../../../lib/backend";

export async function GET(_: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[1-9]\d{0,9}$/.test(id)) return new Response(null, { status: 404 });
  const file = await fetchAdmin(`/schedules/${id}/export-xlsx`);
  if (!file?.ok) {
    return new Response("Không thể tải bảng chấm công.", { status: file?.status ?? 502 });
  }
  return new Response(file.body, {
    headers: {
      "Content-Type": file.headers.get("Content-Type") ?? "application/octet-stream",
      "Content-Disposition": file.headers.get("Content-Disposition") ?? "attachment",
      "Cache-Control": "no-store",
    },
  });
}
