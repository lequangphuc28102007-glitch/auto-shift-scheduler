"use client";

import { useActionState, useRef } from "react";
import { createSchedule, createWorkspace } from "../../lib/api";
import type { Workspace } from "../../types";

export default function CreateForm({ store, primary }: { store?: Workspace; primary?: boolean }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [error, action, pending] = useActionState(store ? createSchedule : createWorkspace, "");
  const title = store ? "Tạo lịch tuần" : "Thêm cửa hàng";
  return (
    <>
      <button
        className={store || primary ? "primary" : "outline"}
        onClick={() => dialog.current?.showModal()}
      >
        ＋ {title}
      </button>
      <dialog ref={dialog} aria-label={title}>
        <form action={action}>
          <h2>{title}</h2>
          {store ? (
            <>
              <p>
                {store.name} · {store.timezone}
              </p>
              <input type="hidden" name="workspace_id" value={store.id} />
              <label>
                Ngày bắt đầu tuần
                <input name="week_start_date" type="date" required />
              </label>
              <label>
                Hạn đăng ký theo giờ cửa hàng
                <input name="deadline_at" type="datetime-local" required />
              </label>
            </>
          ) : (
            <>
              <label>
                Tên cửa hàng
                <input name="name" required maxLength={200} placeholder="VD: Cà phê Sân Vườn" />
              </label>
              <label>
                Múi giờ
                <input name="timezone" required defaultValue="Asia/Ho_Chi_Minh" />
              </label>
              <div className="pair">
                <label>
                  Giờ mở cửa
                  <input type="time" name="opens_at" required defaultValue="07:00" />
                </label>
                <label>
                  Giờ đóng cửa
                  <input type="time" name="closes_at" required defaultValue="23:00" />
                </label>
              </div>
            </>
          )}
          {error && <p role="alert">{error}</p>}
          <div className="tools">
            <button className="outline" type="button" onClick={() => dialog.current?.close()}>
              Hủy
            </button>
            <button className="primary" disabled={pending}>
              {pending ? "Đang tạo…" : title}
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
}
