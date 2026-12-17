# Copyright (c) 2026, Sanpra and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if filters.from_date and filters.to_date and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date cannot be after To Date"))

	columns = [
		{"fieldname": field, "label": _(label), "fieldtype": kind, "options": options, "width": width}
		for field, label, kind, options, width in [
			("customer_name", "Customer Name", "Data", None, 200),
			("invoice_date", "Invoice Date", "Date", None, 110),
			("invoice_no", "Invoice No", "Link", "Sales Invoice", 180),
			("invoice_amount", "Invoice Amount", "Currency", "currency", 140),
			("received_amount", "Received Amount", "Currency", "currency", 140),
			("payment_date", "Payment Receive Date", "Date", None, 155),
			("credit_days", "Credit Days", "Int", None, 100),
			("received_days", "Amount Received Days", "Int", None, 165),
		]
	]
	conditions = []
	for field, condition in {
		"company": "ple.company = %(company)s",
		"customer": "ple.party = %(customer)s",
		"from_date": "ple.posting_date >= %(from_date)s",
		"to_date": "ple.posting_date <= %(to_date)s",
	}.items():
		if filters.get(field):
			conditions.append(condition)

	data = frappe.db.sql(
		f"""
		SELECT si.customer_name, si.posting_date AS invoice_date,
			si.name AS invoice_no, si.base_grand_total AS invoice_amount,
			-SUM(ple.amount) AS received_amount, ple.posting_date AS payment_date,
			COALESCE(MAX(pt.credit_days), 0) AS credit_days,
			DATEDIFF(ple.posting_date, si.posting_date) AS received_days,
			company.default_currency AS currency
		FROM `tabPayment Ledger Entry` ple
		INNER JOIN `tabSales Invoice` si ON si.name = ple.against_voucher_no
			AND si.customer = ple.party AND si.company = ple.company
		INNER JOIN `tabPayment Entry` pe ON pe.name = ple.voucher_no
			AND pe.docstatus = 1 AND pe.payment_type = 'Receive'
		LEFT JOIN `tabPayment Schedule` ps ON ps.parent = si.name
			AND ps.parenttype = 'Sales Invoice' AND ps.parentfield = 'payment_schedule'
		LEFT JOIN `tabPayment Term` pt ON pt.name = ps.payment_term
		INNER JOIN `tabCompany` company ON company.name = ple.company
		WHERE ple.delinked = 0 AND ple.account_type = 'Receivable'
			AND ple.party_type = 'Customer' AND ple.amount < 0
			AND ple.voucher_type = 'Payment Entry'
			AND ple.against_voucher_type = 'Sales Invoice'
			AND si.docstatus = 1 AND si.is_return = 0
			{"AND " + " AND ".join(conditions) if conditions else ""}
		GROUP BY si.name, si.customer_name, si.posting_date, si.base_grand_total,
			ple.voucher_no, ple.posting_date, company.default_currency
		ORDER BY si.posting_date, si.name, ple.posting_date, ple.voucher_no
		""",
		filters,
		as_dict=True,
	)
	return columns, data
