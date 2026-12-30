import type { Viewport } from "next";
import AvailabilityGrid from "../../../components/AvailabilityGrid";
import { getSchedule } from "../../../lib/api";
import { weekLabel } from "../../../lib/week";
import s from "./availability.module.css";

export const metadata = {
  title: "Đăng ký lịch rảnh · ShiftSync",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export const viewport: Viewport = {
  viewportFit: "cover",
  interactiveWidget: "resizes-content",
};

function CalendarArt() {
  return (
    <svg className={s.art} viewBox="0 0 144 108" fill="none" aria-hidden="true">
      <g transform="rotate(8 72 54)" stroke="#12483e" strokeWidth="2.6" strokeLinejoin="round">
        <rect x="30" y="19" width="88" height="76" rx="11" fill="#12483e" />
        <rect x="26" y="15" width="88" height="76" rx="11" fill="#fff" />
        <path d="M26 39V26a11 11 0 0 1 11-11h66a11 11 0 0 1 11 11v13Z" fill="#50d3ab" />
        <path d="M47 8v15m46-15v15" strokeWidth="6" strokeLinecap="round" />
        <path d="M42 53h7m13 0h7m13 0h7M42 71h7m13 0h7" stroke="#9ecfc1" strokeWidth="7" strokeLinecap="round" />
        <path d="m96 54 8 13 16 2-11 12 3 16-16-7-14 8 2-17-12-11 16-3Z" fill="#ffcb54" />
      </g>
      <path d="m12 28 5 3m-2-17 6 8m102 23 9-4m-8 12 5 1" stroke="#008261" strokeWidth="3.2" strokeLinecap="round" />
    </svg>
  );
}

export default async function SchedulePage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const { data, error } = await getSchedule(token);
  const header = (
    <header className={s.header}>
      <div className={s.brand}>
        <svg width="30" height="30" viewBox="0 0 34 34" fill="none" aria-hidden="true">
          <rect width="34" height="34" rx="10" fill="currentColor" />
          <path
            d="M25 13a9 9 0 0 0-16 0l-1 2m0 0V9m0 6h6m-5 6a9 9 0 0 0 16 0l1-2m0 0v6m0-6h-6"
            stroke="white" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round"
          />
        </svg>
        ShiftSync
      </div>
      {data && (
        <span className={s.store}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
            strokeWidth="1.8" strokeLinejoin="round" aria-hidden="true">
            <path d="M4 11v10h16V11M2 8l2-5h16l2 5a3.33 3.33 0 0 1-6.67 0 3.33 3.33 0 0 1-6.66 0A3.33 3.33 0 0 1 2 8Zm7 13v-6h6v6" />
          </svg>
          {data.workspace_name}
        </span>
      )}
    </header>
  );

  if (!data?.shift_templates.length) {
    return (
      <main className={s.page}>
        <div className={s.content}>
          {header}
          <section className={s.notice} role="alert">
            <h1>Chưa thể đăng ký lịch</h1>
            <p>{error ?? "Cửa hàng chưa có ca làm việc. Hãy liên hệ quản lý."}</p>
          </section>
        </div>
      </main>
    );
  }

  const deadline = new Date(data.deadline_at);
  const timeZone = data.timezone;
  const hour = deadline.toLocaleTimeString("vi-VN", { timeZone, hour: "2-digit", minute: "2-digit" });
  const date = deadline.toLocaleDateString("vi-VN", { timeZone, day: "2-digit", month: "2-digit" });

  return (
    <main className={s.page}>
      <AvailabilityGrid key={token} token={token} schedule={data}>
        {header}
        <div className={s.intro}>
          <div>
            <h1>Đăng ký lịch rảnh</h1>
            <p>Tuần {weekLabel(data.week_start_date)}</p>
            <time dateTime={data.deadline_at} title={data.timezone}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                strokeWidth="2" strokeLinecap="round" aria-hidden="true">
                <circle cx="12" cy="12" r="9" />
                <path d="M12 7v5l3 2" />
              </svg>
              Hạn gửi {hour} ngày {date}
            </time>
          </div>
          <CalendarArt />
        </div>
      </AvailabilityGrid>
    </main>
  );
}
