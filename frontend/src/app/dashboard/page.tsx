import Link from "next/link";
import { AdminHeader, CopyLink } from "../../components/AdminHeader";
import { schedules, workspaces } from "../../lib/api";
import { statusLabels, weekLabel } from "../../lib/week";
import CreateForm from "./CreateForm";

export default async function Dashboard({
  searchParams,
}: {
  searchParams: Promise<{ workspace?: string; created?: string }>;
}) {
  const { workspace, created } = await searchParams;
  const stores = await workspaces();
  const store = stores.data?.find((w) => w.id === Number(workspace)) ?? stores.data?.[0];
  const weeks = store ? await schedules(store.id) : null;
  const error = stores.error || weeks?.error;
  return (
    <div className="admin">
      <AdminHeader store={store} stores={stores.data} />
      <main>
        <div className="heading">
          <div>
            <h1>Lịch tuần</h1>
            <p>{store ? store.name : "Quản lý ca làm việc theo cửa hàng"}</p>
          </div>
          {store && (
            <div className="tools">
              <CreateForm key={store.id} />
              <CreateForm key={store.id + "-" + created} store={store} />
            </div>
          )}
        </div>
        {error ? (
          <p role="alert">{error}</p>
        ) : !store ? (
          <section className="panel empty">
            <h2>Tạo cửa hàng đầu tiên</h2>
            <p>Đặt giờ mở cửa và múi giờ trước khi thiết lập các ca làm việc.</p>
            <CreateForm primary />
          </section>
        ) : !weeks?.data?.length ? (
          <section className="panel empty">
            <h2>Chưa có lịch tuần</h2>
            <p>Kiểm tra mẫu ca rồi mở đăng ký để nhân viên gửi lịch rảnh.</p>
            <Link className="outline" href={"/dashboard/settings?workspace=" + store.id}>
              Cấu hình mẫu ca →
            </Link>
          </section>
        ) : (
          <section className="panel weeks">
            {weeks.data.map((w) => (
              <article key={w.id}>
                <div className="dateTile" aria-hidden="true">
                  <b>{w.week_start_date.slice(8)}</b>Thg {w.week_start_date.slice(5, 7)}
                </div>
                <div className="weekText">
                  <Link href={"/dashboard/schedules/" + w.id}>{weekLabel(w.week_start_date)}</Link>
                  <p>
                    Hạn gửi{" "}
                    {new Date(w.deadline_at).toLocaleString("vi-VN", {
                      timeZone: store.timezone,
                      dateStyle: "short",
                      timeStyle: "short",
                    })}
                  </p>
                </div>
                <span className={"badge " + w.status}>
                  {w.status === "collecting" && !w.registration_open
                    ? "Đã hết hạn"
                    : statusLabels[w.status]}
                </span>
                <div className="tools">
                  {w.registration_open && <CopyLink token={w.share_token} />}
                  <Link className="plain" href={"/dashboard/schedules/" + w.id}>
                    Mở lịch →
                  </Link>
                </div>
              </article>
            ))}
          </section>
        )}
      </main>
    </div>
  );
}
