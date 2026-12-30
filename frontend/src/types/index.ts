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

export type Workspace = {
  id: number;
  name: string;
  timezone: string;
  opens_at: string;
  closes_at: string;
};

export type Template = Omit<ShiftTemplate, "id"> & { id?: number; is_active: boolean };
export type Schedule = {
  id: number;
  workspace_id: number;
  week_start_date: string;
  deadline_at: string;
  share_token: string;
  registration_open: boolean;
  status: "collecting" | "processing" | "draft" | "published";
};
export type Assignment = {
  id: number;
  shift_date: string;
  shift_template_id: number;
  availability_id: number;
  is_locked: boolean;
};
export type Job = {
  job_id: number;
  status: "queued" | "running" | "failed" | "completed";
  solver_status: string | null;
};
export type ScheduleDetail = {
  workspace: Workspace;
  schedule: Schedule;
  shift_templates: (ShiftTemplate & { is_active: boolean })[];
  employees: (Omit<AvailabilityInput, "edit_code"> & { id: number })[];
  assignments: Assignment[];
  pending_swaps: {
    id: number;
    assignment_id: number;
    target_assignment_id: number;
    requester_id: number;
    target_id: number;
  }[];
  job: Job | null;
  warnings: { shift_date: string; shift_template_id: number; missing: number }[];
};
