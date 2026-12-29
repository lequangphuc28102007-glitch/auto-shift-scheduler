import Link from "next/link";
import { AdminHeader } from "../../../../components/AdminHeader";
import ScheduleBoard from "../../../../components/ScheduleBoard";
import { scheduleDetail } from "../../../../lib/api";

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
        {data ? <ScheduleBoard key={id} initial={data} /> : <p role="alert">{error}</p>}
      </main>
    </div>
  );
}
