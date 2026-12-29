export const statusLabels = {
  collecting: "Đang nhận lịch",
  processing: "Đang xếp lịch",
  draft: "Bản nháp",
  published: "Đã chốt",
};

export function weekDays(start: string) {
  const date = new Date(start + "T00:00:00Z");
  return Array.from({ length: 7 }, () => {
    const iso = date.toISOString().slice(0, 10);
    const day = {
      iso,
      name: ["CN", "Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"][date.getUTCDay()],
      label: iso.slice(5).split("-").reverse().join("/"),
    };
    date.setUTCDate(date.getUTCDate() + 1);
    return day;
  });
}

export function weekLabel(start: string) {
  const days = weekDays(start);
  const year = days[6].iso.slice(0, 4);
  return (
    days[0].label +
    (start.startsWith(year) ? "" : "/" + start.slice(0, 4)) +
    " – " +
    days[6].label +
    "/" +
    year
  );
}
