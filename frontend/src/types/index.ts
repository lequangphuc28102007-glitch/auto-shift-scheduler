export type SlotState = "free" | "preferred" | "busy_hard";

export type ShiftTemplate = {
  id: number;
  name: string;
  start_time: string;
  end_time: string;
  required_staff: number;
};

export type PublicSchedule = {
  workspace_name: string;
  timezone: string;
  week_start_date: string;
  deadline_at: string;
  shift_templates: ShiftTemplate[];
};

export type AvailabilityInput = {
  employee_name: string;
  target_hours: number;
  max_hours: number;
  slots: Record<string, SlotState>;
  edit_code?: string;
};

export type AvailabilityReceipt = {
  id: number;
  edit_code?: string;
};
