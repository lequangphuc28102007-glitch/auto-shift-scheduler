import { redirect } from "next/navigation";
import { AdminHeader } from "../../../components/AdminHeader";
import { templates, workspaces } from "../../../lib/api";
import TemplateEditor from "./TemplateEditor";

export default async function Settings({
  searchParams,
}: {
  searchParams: Promise<{ workspace?: string }>;
}) {
  const { workspace } = await searchParams;
  const stores = await workspaces();
  if (!stores.data)
    return (
      <div className="admin">
        <AdminHeader />
        <main>
          <p role="alert">{stores.error}</p>
        </main>
      </div>
    );
  const store = stores.data.find((w) => w.id === Number(workspace)) ?? stores.data[0];
  if (!store) redirect("/dashboard");
  const shifts = await templates(store.id);
  return (
    <div className="admin">
      <AdminHeader store={store} stores={stores.data} />
      <main>
        <div className="heading">
          <div>
            <h1>Mẫu ca</h1>
            <p>
              {store.name} · {store.opens_at.slice(0, 5)} – {store.closes_at.slice(0, 5)} ·{" "}
              {store.timezone}
            </p>
          </div>
        </div>
        {shifts.data ? (
          <TemplateEditor key={store.id} storeId={store.id} initial={shifts.data} />
        ) : (
          <p role="alert">{shifts.error}</p>
        )}
      </main>
    </div>
  );
}
