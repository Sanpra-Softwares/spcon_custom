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
			("supplier_name", "Supplier Name", "Data", None, 200),
			("invoice_date", "Invoice Date", "Date", None, 110),
			("invoice_no", "Invoice No", "Link", "Purchase Invoice", 180),
			("invoice_amount", "Invoice Amount", "Currency", "currency", 140),
			("paid_amount", "Paid Amount", "Currency", "currency", 140),
			("payment_date", "Payment Paid Date", "Date", None, 155),
			("credit_days", "Credit Days", "Int", None, 100),
			("paid_days", "Amount Paid Days", "Int", None, 165),
		]
	]
	conditions = []
	for field, condition in {
		"company": "ple.company = %(company)s",
		"supplier": "ple.party = %(supplier)s",
		"from_date": "ple.posting_date >= %(from_date)s",
		"to_date": "ple.posting_date <= %(to_date)s",
	}.items():
		if filters.get(field):
			conditions.append(condition)

	data = frappe.db.sql(
		f"""
		SELECT pi.supplier_name, pi.posting_date AS invoice_date,
			pi.name AS invoice_no, pi.base_grand_total AS invoice_amount,
			-SUM(ple.amount) AS paid_amount, ple.posting_date AS payment_date,
			COALESCE(MAX(pt.credit_days), 0) AS credit_days,
			DATEDIFF(ple.posting_date, pi.posting_date) AS paid_days,
			company.default_currency AS currency
		FROM `tabPayment Ledger Entry` ple
		INNER JOIN `tabPurchase Invoice` pi ON pi.name = ple.against_voucher_no
			AND pi.supplier = ple.party AND pi.company = ple.company
		INNER JOIN `tabPayment Entry` pe ON pe.name = ple.voucher_no
			AND pe.docstatus = 1 AND pe.payment_type = 'Pay'
		LEFT JOIN `tabPayment Schedule` ps ON ps.parent = pi.name
			AND ps.parenttype = 'Purchase Invoice' AND ps.parentfield = 'payment_schedule'
		LEFT JOIN `tabPayment Term` pt ON pt.name = ps.payment_term
		INNER JOIN `tabCompany` company ON company.name = ple.company
		WHERE ple.delinked = 0 AND ple.account_type = 'Payable'
			AND ple.party_type = 'Supplier' AND ple.amount < 0
			AND ple.voucher_type = 'Payment Entry'
			AND ple.against_voucher_type = 'Purchase Invoice'
			AND pi.docstatus = 1 AND pi.is_return = 0
			{"AND " + " AND ".join(conditions) if conditions else ""}
		GROUP BY pi.name, pi.supplier_name, pi.posting_date, pi.base_grand_total,
			ple.voucher_no, ple.posting_date, company.default_currency
		ORDER BY pi.posting_date, pi.name, ple.posting_date, ple.voucher_no
		""",
		filters,
		as_dict=True,
	)
	return columns, data
