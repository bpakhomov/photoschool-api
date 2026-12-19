from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import AccessSource, ApplicationStatus
from app.db.models.application import format_group_code
from app.repositories.application_repo import ApplicationRepository
from app.schemas.application import ApplicationExportQuery

STATUS_LABELS: dict[ApplicationStatus, str] = {
    ApplicationStatus.NEW: "Новая",
    ApplicationStatus.IN_PROGRESS: "Обрабатывается",
    ApplicationStatus.CONFIRMED: "Подтверждена",
    ApplicationStatus.REJECTED: "Отклонена",
    ApplicationStatus.COMPLETED: "Завершена",
}

SOURCE_LABELS: dict[AccessSource, str] = {
    AccessSource.WEB: "Админ-панель",
    AccessSource.MAX_BOT: "MAX-бот",
    AccessSource.CLI: "CLI",
}

EXPORT_HEADERS: tuple[str, ...] = (
    "ID",
    "Дата создания",
    "Филиал",
    "Статус",
    "Возрастная группа",
    "Имя ребёнка",
    "Возраст ребёнка",
    "Имя родителя",
    "Телефон родителя",
    "Дата пробного занятия",
    "Комментарий",
    "Источник",
    "Кто создал",
)


class ExportService:
    def __init__(self, session: AsyncSession) -> None:
        self._applications = ApplicationRepository(session)

    async def export_applications_xlsx(self, filters: ApplicationExportQuery) -> bytes:
        items, _ = await self._applications.list_filtered(
            branch=filters.branch,
            age_group=filters.age_group,
            trial_date=filters.trial_date,
            status=filters.status,
            created_from=filters.created_from,
            created_to=filters.created_to,
            limit=None,
            offset=0,
        )

        workbook = Workbook()
        worksheet = workbook.active
        if not isinstance(worksheet, Worksheet):
            raise RuntimeError("Failed to initialize Excel worksheet")

        worksheet.title = "Заявки"
        self._write_header(worksheet)

        for row_idx, app in enumerate(items, start=2):
            author = ""
            if app.created_by is not None:
                author = app.created_by.full_name or app.created_by.login or str(app.created_by.id)

            target_date = app.trial_date or app.created_at
            group_code = (
                format_group_code(app.branch.code, app.age_group_ref.code, target_date)
                if app.age_group_ref is not None
                else ""
            )

            row_values: tuple[object, ...] = (
                app.id,
                app.created_at.strftime("%Y-%m-%d %H:%M"),
                app.branch.name,
                STATUS_LABELS.get(app.status, app.status.value),
                group_code,
                app.child_name,
                app.child_age,
                app.parent_name,
                app.parent_phone,
                app.trial_date.isoformat() if app.trial_date else "",
                app.comment,
                SOURCE_LABELS.get(app.created_via, app.created_via.value),
                author,
            )
            for col_idx, value in enumerate(row_values, start=1):
                worksheet.cell(row=row_idx, column=col_idx, value=value)

        self._auto_fit_columns(worksheet)
        worksheet.freeze_panes = "A2"

        buffer = BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    def _write_header(self, worksheet: Worksheet) -> None:
        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        header_alignment = Alignment(horizontal="center", vertical="center")

        for col_idx, title in enumerate(EXPORT_HEADERS, start=1):
            cell = worksheet.cell(row=1, column=col_idx, value=title)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_alignment

    def _auto_fit_columns(self, worksheet: Worksheet) -> None:
        for col_idx in range(1, len(EXPORT_HEADERS) + 1):
            max_length = len(EXPORT_HEADERS[col_idx - 1])
            for row_idx in range(2, worksheet.max_row + 1):
                cell_value = worksheet.cell(row=row_idx, column=col_idx).value
                if cell_value is not None:
                    max_length = max(max_length, len(str(cell_value)))
            column_letter = get_column_letter(col_idx)
            worksheet.column_dimensions[column_letter].width = min(max_length + 4, 50)
