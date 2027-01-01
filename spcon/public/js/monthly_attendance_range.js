(() => {
	function allow_summarized_long_range() {
		const report = frappe.query_reports?.["Monthly Attendance Sheet"];
		if (!report || report.__spcon_long_range_patch) return;

		for (const filter of report.filters || []) {
			if (!["start_date", "end_date"].includes(filter.fieldname)) continue;
			const original_on_change = filter.on_change;
			filter.on_change = function (query_report) {
				if (frappe.query_report?.get_filter_value("summarized_view")) {
					return query_report.refresh();
				}
				return original_on_change?.call(this, query_report);
			};
		}
		report.__spcon_long_range_patch = true;
		if (retry_timer) clearInterval(retry_timer);
	}

	let retry_count = 0;
	let retry_timer = setInterval(() => {
		allow_summarized_long_range();
		if (++retry_count >= 300) clearInterval(retry_timer);
	}, 100);
	frappe.router.on("change", () => setTimeout(allow_summarized_long_range, 0));
	setTimeout(allow_summarized_long_range, 0);
})();
