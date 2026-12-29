import AvailabilityGrid from "../../../components/AvailabilityGrid";
import styles from "../../../components/AvailabilityGrid.module.css";
import { getSchedule } from "../../../lib/api";

export const metadata = {
  title: "Đăng ký lịch rảnh · ShiftSync",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default async function SchedulePage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const { data, error } = await getSchedule(token);
  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <div className={styles.brand}>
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
        </div>
        {data && (
          <span className={styles.store}>
            <svg
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M4 11v10h16V11M2 8l2-5h16l2 5a3.33 3.33 0 0 1-6.67 0 3.33 3.33 0 0 1-6.66 0A3.33 3.33 0 0 1 2 8Zm7 13v-6h6v6" />
            </svg>
            {data.workspace_name}
          </span>
        )}
      </header>
      {data?.shift_templates.length ? (
        <AvailabilityGrid key={token} token={token} schedule={data} />
      ) : (
        <section className={styles.notice} role="alert">
          <h1>Đăng ký lịch rảnh</h1>
          <p>{error ?? "Cửa hàng chưa có ca làm việc. Hãy liên hệ quản lý."}</p>
        </section>
      )}
    </main>
  );
}
