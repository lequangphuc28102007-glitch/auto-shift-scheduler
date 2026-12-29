"use client";

import { useState } from "react";
import { weekLabel } from "../lib/week";

async function renderBoard(table: HTMLTableElement, store: string, start: string) {
  const { toBlob } = await import("html-to-image");
  await document.fonts.ready;

  // Measure the entire table outside the scrolling viewport without moving the live board.
  const host = document.createElement("div");
  host.className = "admin";
  host.inert = true;
  host.style.cssText = "position:fixed;right:100%;top:0;min-height:0;margin:0";
  const sheet = document.createElement("section");
  sheet.className = "scheduleExport";
  const title = document.createElement("h2");
  title.textContent = store;
  const week = document.createElement("p");
  week.textContent = `Lịch làm việc · ${weekLabel(start)}`;
  const copy = table.cloneNode(true) as HTMLTableElement;
  copy.querySelectorAll("button[aria-pressed]").forEach((button) => button.remove());
  sheet.append(title, week, copy);
  host.append(sheet);
  document.body.append(host);

  try {
    const width = sheet.scrollWidth;
    const height = sheet.scrollHeight;
    // Keep large weeks within mobile canvas limits.
    const pixelRatio = Math.min(2, Math.sqrt(16_000_000 / (width * height)), 16000 / height);
    const blob = await toBlob(sheet, {
      width,
      height,
      pixelRatio,
      backgroundColor: "#fff",
      skipFonts: true,
    });
    if (!blob) throw new Error("PNG encoding failed");
    return blob;
  } finally {
    host.remove();
  }
}

export default function ExportPngButton({ store, start }: { store: string; start: string }) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function download() {
    setBusy(true);
    setFailed(false);
    try {
      const table = document.querySelector<HTMLTableElement>("#schedule-board table");
      if (!table) throw new Error("Missing schedule");
      const blob = await renderBoard(table, store, start);
      const link = document.createElement("a");
      link.download = `ShiftSync-${start}.png`;
      link.href = URL.createObjectURL(blob);
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button className="primary" type="button" onClick={download} disabled={busy}>
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          stroke="currentColor"
          fill="none"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5" />
        </svg>
        {busy ? "Đang tạo ảnh…" : "Xuất PNG"}
      </button>
      {failed && <p role="alert">Không tạo được ảnh. Hãy thử lại hoặc sao chép tóm tắt.</p>}
    </>
  );
}

export function CopyScheduleButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const [manual, setManual] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setManual(false);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setManual(true);
    }
  }

  return (
    <>
      <button type="button" className="outline" onClick={copy} aria-live="polite">
        <svg
          width="17"
          height="17"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <rect x="8" y="8" width="13" height="13" rx="3" />
          <path d="M15 5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2" />
        </svg>
        {copied ? "Đã sao chép" : "Sao chép tóm tắt"}
      </button>
      {manual && (
        <label>
          Chọn và sao chép lịch bên dưới
          <textarea rows={6} readOnly value={text} onFocus={(e) => e.currentTarget.select()} />
        </label>
      )}
    </>
  );
}
