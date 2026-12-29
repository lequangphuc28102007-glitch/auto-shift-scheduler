"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import { saveTemplates } from "../../../lib/api";
import type { Template } from "../../../types";

const sample: Template[] = [
  { name: "Sáng", start_time: "07:00", end_time: "12:00" },
  { name: "Chiều", start_time: "12:00", end_time: "17:00" },
  { name: "Tối", start_time: "18:00", end_time: "23:00" },
].map((row) => ({ ...row, required_staff: 1, is_active: true }));

export default function TemplateEditor({ storeId, initial }: { storeId: number; initial: Template[] }) {
  const [rows, setRows] = useState(initial.length ? initial : sample);
  const [pending, start] = useTransition();
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  function change(next: Template[]) {
    setRows(next);
    setError("");
    setSaved(false);
  }
  function update(index: number, patch: Partial<Template>) {
    change(rows.map((r, i) => (index === i ? { ...r, ...patch } : r)));
  }
  function submit() {
    const data = rows.map(({ id, name, start_time, end_time, required_staff, is_active }) => ({
      id,
      name: name.trim(),
      start_time,
      end_time,
      required_staff,
      is_active,
    }));
    if (data.some((r) => !r.name || r.start_time === r.end_time))
      return setError("Nhập tên và chọn hai mốc giờ khác nhau.");
    if (new Set(data.map((r) => r.name)).size !== data.length)
      return setError("Tên các ca phải khác nhau.");
    start(async () => {
      const result = await saveTemplates(storeId, data);
      if (!result.data) return setError(result.error);
      setRows(result.data);
      setSaved(true);
      setError("");
    });
  }
  return (
    <form
      className="panel editor"
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <h2>Khung giờ làm việc</h2>
      <p>
        {initial.length || saved
          ? "Tắt ca để ngừng nhận đăng ký cho ca đó."
          : "Đây là ba ca gợi ý. Điều chỉnh và lưu để áp dụng cho cửa hàng."}
      </p>
      <fieldset disabled={pending}>
        {rows.map((row, i) => (
          <div className="template" key={row.id ?? "new" + i}>
            <label>
              Tên ca
              <input
                required
                maxLength={200}
                value={row.name}
                onChange={(e) => update(i, { name: e.target.value })}
              />
            </label>
            <label>
              Bắt đầu
              <input
                required
                type="time"
                value={row.start_time.slice(0, 5)}
                onChange={(e) => update(i, { start_time: e.target.value })}
              />
            </label>
            <label>
              Kết thúc
              <input
                required
                type="time"
                value={row.end_time.slice(0, 5)}
                onChange={(e) => update(i, { end_time: e.target.value })}
              />
            </label>
            <label>
              Số người
              <input
                type="number"
                min="1"
                required
                value={row.required_staff || ""}
                onChange={(e) => update(i, { required_staff: Number(e.target.value) })}
              />
            </label>
            <label className="switch">
              <input
                type="checkbox"
                checked={row.is_active}
                onChange={(e) => update(i, { is_active: e.target.checked })}
              />
              {row.is_active ? "Đang bật" : "Đã tắt"}
            </label>
            {!row.id && (
              <button
                type="button"
                className="plain"
                onClick={() => change(rows.filter((_, j) => j !== i))}
              >
                Bỏ ca
              </button>
            )}
          </div>
        ))}
        <button
          type="button"
          className="plain"
          onClick={() => change([...rows, { ...sample[0], name: "" }])}
        >
          ＋ Thêm ca
        </button>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      {saved && <p role="status">Đã lưu mẫu ca.</p>}
      <div className="tools">
        <Link className="outline" href={"/dashboard?workspace=" + storeId}>
          Về lịch tuần
        </Link>
        <button className="primary" disabled={pending || !rows.length}>
          {pending ? "Đang lưu…" : "Lưu mẫu ca"}
        </button>
      </div>
    </form>
  );
}
