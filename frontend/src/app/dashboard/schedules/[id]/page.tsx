import Link from "next/link";
import { AdminHeader } from "../../../../components/AdminHeader";
import ExportPngButton, { CopyScheduleButton } from "../../../../components/ExportPngButton";
import ScheduleBoard from "../../../../components/ScheduleBoard";
import { scheduleDetail } from "../../../../lib/api";
import { formatScheduleText } from "../../../../lib/formatters";
import SwapRequests from "./SwapRequests";

export default async function SchedulePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { data, error } = await scheduleDetail(Number(id));
  return (
    <div className="admin">
      <AdminHeader store={data?.workspace} />
      <main>
        <Link href={data ? "/dashboard?workspace=" + data.workspace.id : "/dashboard"} className="plain">
          ← Lịch tuần
        </Link>
        {data?.pending_swaps.length ? <SwapRequests board={data} /> : null}
        {data ? (
          <ScheduleBoard key={id + data.schedule.status} initial={data}>
            {data.schedule.status === "published" && (
              <a className="outline" href={`/dashboard/schedules/${data.schedule.id}/export-xlsx`}>
                Tải Excel
              </a>
            )}
            {data.schedule.status === "published" && data.employees.length > 0 && (
              <>
                <CopyScheduleButton text={formatScheduleText(data)} />
                <ExportPngButton store={data.workspace.name} start={data.schedule.week_start_date} />
              </>
            )}
          </ScheduleBoard>
        ) : (
          <p role="alert">{error}</p>
        )}
      </main>
    </div>
  );
}
