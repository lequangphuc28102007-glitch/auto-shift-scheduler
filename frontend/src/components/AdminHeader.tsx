"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { logout } from "../lib/api";
import type { Workspace } from "../types";
import "./admin.css";

export function Brand() {
  return (
    <span className="wordmark">
      <svg width="34" height="34" viewBox="0 0 34 34" fill="none" aria-hidden="true">
        <rect width="34" height="34" rx="10" fill="#087969" />
        <path
          d="M25 13a9 9 0 0 0-16 0l-1 2m0 0V9m0 6h6m-5 6a9 9 0 0 0 16 0l1-2m0 0v6m0-6h-6"
          stroke="white"
          strokeWidth="2.3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      ShiftSync
    </span>
  );
}

export function AdminHeader({ store, stores }: { store?: Workspace; stores?: Workspace[] }) {
  const router = useRouter();
  const settings = usePathname() === "/dashboard/settings";
  const query = store ? "?workspace=" + store.id : "";
  return (
    <header>
      <div className="nav">
        <Link href={"/dashboard" + query}>
          <Brand />
        </Link>
        <nav>
          <Link aria-current={!settings ? "page" : undefined} href={"/dashboard" + query}>
            Lịch tuần
          </Link>
          {store && (
            <Link aria-current={settings ? "page" : undefined} href={"/dashboard/settings" + query}>
              Mẫu ca
            </Link>
          )}
        </nav>
        {stores && store ? (
          <select
            aria-label="Cửa hàng"
            value={store.id}
            onChange={(e) =>
              router.push(
                (settings ? "/dashboard/settings" : "/dashboard") + "?workspace=" + e.target.value,
              )
            }
          >
            {stores.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
        ) : (
          <strong>{store?.name}</strong>
        )}
        <form action={logout}>
          <button className="plain exit" aria-label="Đăng xuất" title="Đăng xuất">
            <svg
              width="19"
              height="19"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M10 4H4v16h6M10 12h11m-5-5 5 5-5 5" />
            </svg>
          </button>
        </form>
      </div>
    </header>
  );
}

export function CopyLink({ token }: { token: string }) {
  const [message, setMessage] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const field = useRef<HTMLInputElement>(null);

  async function copy() {
    const url = new URL("/s/" + encodeURIComponent(token), window.location.origin).href;
    const modal = dialog.current;
    const input = field.current;
    if (!modal || !input) return;

    const selectLink = () => {
      input.value = url;
      modal.showModal();
      input.select();
    };

    try {
      if (navigator.clipboard) {
        await navigator.clipboard.writeText(url);
      } else {
        // HTTP on the local network has no Clipboard API.
        selectLink();
        if (!document.execCommand?.("copy")) return;
        modal.close();
      }
    } catch {
      if (modal.isConnected && !modal.open) selectLink();
      return;
    }
    setMessage("Đã sao chép");
    setTimeout(() => setMessage(""), 2500);
  }
  return (
    <>
      <button type="button" className="outline" onClick={copy} aria-live="polite">
        <svg
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <rect x="8" y="8" width="13" height="13" rx="3" />
          <path d="M15 5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2" />
        </svg>
        {message || "Sao chép link Zalo"}
      </button>
      <dialog ref={dialog} aria-label="Sao chép link Zalo">
        <h2>Sao chép link Zalo</h2>
        <p>Nhấn Ctrl+C hoặc nhấn giữ liên kết và chọn Sao chép.</p>
        <label>
          Liên kết đăng ký
          <input ref={field} readOnly onClick={(e) => e.currentTarget.select()} />
        </label>
        <form method="dialog" className="tools">
          <button className="outline">Đóng</button>
        </form>
      </dialog>
    </>
  );
}
