from contextvars import ContextVar

import frappe
from frappe.core.doctype.report.report import Report, get_report_module_dotted_path
from frappe.utils import cint


_allow_long_attendance_range = ContextVar("allow_long_attendance_range", default=False)


class CustomReport(Report):
	def execute_module(self, filters):
		filters = frappe._dict(filters or {})
		if self.name == "Monthly Attendance Sheet" and cint(filters.get("summarized_view")):
			module = self.module or frappe.db.get_value("DocType", self.ref_doctype, "module")
			report_module = frappe.get_module(get_report_module_dotted_path(module, self.name))
			original_date_diff = report_module.date_diff

			def date_diff_without_limit(*args, **kwargs):
				if _allow_long_attendance_range.get():
					return 0
				return original_date_diff(*args, **kwargs)

			report_module.date_diff = date_diff_without_limit
			token = _allow_long_attendance_range.set(True)
			try:
				return super().execute_module(filters)
			finally:
				_allow_long_attendance_range.reset(token)
				report_module.date_diff = original_date_diff

		return super().execute_module(filters)
