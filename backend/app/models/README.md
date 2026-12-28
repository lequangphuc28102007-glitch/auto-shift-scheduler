# Quan hệ dữ liệu ShiftSync

```mermaid
erDiagram
    users ||--o{ workspaces : owner_id
    workspaces ||--o{ shift_templates : workspace_id
    workspaces ||--o{ schedules : workspace_id
    schedules ||--o{ availabilities : "workspace_id, schedule_id"
    schedules ||--o{ solver_jobs : "workspace_id, schedule_id"
    availabilities ||--o{ assignments : "workspace_id, schedule_id, availability_id"
    shift_templates ||--o{ assignments : "workspace_id, shift_template_id"
```

Mỗi bản đăng ký đại diện cho một nhân viên trong một tuần. Cột `slots` lưu trạng thái theo khóa `YYYY-MM-DD:shift_template_id`.
