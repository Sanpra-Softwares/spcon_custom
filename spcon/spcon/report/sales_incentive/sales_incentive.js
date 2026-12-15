
// Copyright (c) 2026, Sanpra and contributors
// For license information, please see license.txt

frappe.query_reports["Sales Incentive"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			reqd: 1
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			reqd: 1
		},
		{
			fieldname: "sales_person",
			label: __("Sales Person"),
			fieldtype: "Link",
			options: "Sales Person",
			reqd: 0
		},

		{
			fieldname: "three_months",
			label: __("3 Months Calculation"),
			fieldtype: "Check",
			default: 0
		}

	],

	formatter: function (value, row, column, data, default_formatter) {
		let formatted_value = default_formatter(value, row, column, data);

		if (column.fieldname === "incentive" && data) {
			let incentive = Number(data.incentive || 0);
			let background = "";
			let color = "";

			if (incentive === 0) {
				background = "#fee2e2";
				color = "#b91c1c";
			} else if (incentive === 10) {
				background = "#dcfce7";
				color = "#16a34a";
			} else if (incentive === 20) {
				background = "#bbf7d0";
				color = "#166534";
			} else if (incentive === 30) {
				background = "#14532d";
				color = "#ffffff";
			}

			return `<div style="
                background:${background};
                color:${color};
                font-weight:700;
                text-align:center;
                padding:5px 8px;
                border-radius:5px;
                width:100%;
                box-sizing:border-box;
            ">${formatted_value}</div>`;
		}

		return formatted_value;
	}
};
