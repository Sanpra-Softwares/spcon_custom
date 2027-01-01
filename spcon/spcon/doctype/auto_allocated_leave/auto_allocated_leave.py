
# Copyright (c) 2026, Sanpra and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import getdate, flt, add_years
from hrms.hr.doctype.leave_allocation.leave_allocation import get_carry_forwarded_leaves


class AutoAllocatedLeave(Document):

    def on_submit(self):
        create_leave_allocations(self)


def create_leave_allocations(doc):

    if not doc.from_date or not doc.to_date:
        frappe.throw("Please select From Date and To Date.")

    # Next Year Leave Allocation Dates
    allocation_from_date = add_years(
        getdate(doc.from_date), 1
    )

    allocation_to_date = add_years(
        getdate(doc.to_date), 1
    )

    for row in doc.presenty_setting:

        employee_id = row.emp_id

        if not employee_id:
            frappe.throw(
                f"Please select Employee ID for row {row.idx}."
            )

        if not frappe.db.exists("Employee", employee_id):
            frappe.throw(
                f"Employee not found: {employee_id}"
            )

        # Find Employee using Employee ID
        employee = frappe.get_doc(
            "Employee",
            employee_id
        )

        employee_name = employee.employee_name

        # Check Existing Leave Allocation
        existing_allocation = frappe.db.exists(
            "Leave Allocation",
            {
                "employee": employee.name,
                "leave_type": "Allocated Leave",
                "from_date": allocation_from_date,
                "to_date": allocation_to_date,
                "docstatus": ["!=", 2]
            }
        )

        if existing_allocation:
            frappe.throw(
                f"Leave Allocation already exists for "
                f"{employee_name} for "
                f"{allocation_from_date} to {allocation_to_date}. "
                f"Existing Allocation: {existing_allocation}"
            )

        # Get Unused Leaves from Previous Allocation
        unused_leaves = flt(
            get_carry_forwarded_leaves(
                employee.name,
                "Allocated Leave",
                allocation_from_date,
                1
            )
        )

        # Maximum Total Leaves = 45
        maximum_total_leaves = 45

        # Calculate Maximum New Leaves
        maximum_new_leaves = max(
            0,
            maximum_total_leaves - unused_leaves
        )

        # Apply Maximum Leave Limit
        new_leaves = min(
            flt(row.allow_leave),
            maximum_new_leaves
        )

        # Create Leave Allocation
        leave_allocation = frappe.get_doc({
            "doctype": "Leave Allocation",
            "employee": employee.name,
            "employee_name": employee.employee_name,
            "department": employee.department,
            "company": employee.company,
            "leave_type": "Allocated Leave",
            "from_date": allocation_from_date,
            "to_date": allocation_to_date,
            "new_leaves_allocated": new_leaves,
            "carry_forward": 1
        })

        # Save as Draft Only
        leave_allocation.insert()


@frappe.whitelist()
def get_data(from_date, to_date):

    if not from_date:
        frappe.throw("Please select From Date.")

    if not to_date:
        frappe.throw("Please select To Date.")

    from_date = getdate(from_date)
    to_date = getdate(to_date)

    current_year = from_date.year

    current_year_start = getdate(f"{current_year}-01-01")

    employees = frappe.get_all(
        "Employee",
        filters={
            "status": "Active",
            "date_of_joining": ["<=", to_date]
        },
        fields=[
            "name",
            "employee_name",
            "date_of_joining",
            "holiday_list",
            "company"
        ],
        order_by="employee_name asc"
    )

    result = []

    for employee in employees:

        joining_date = getdate(employee.date_of_joining)

        employee_from_date = max(
            current_year_start,
            joining_date
        )

        if employee_from_date <= to_date:

            total_present = calculate_presenty(
                employee.name,
                employee.company,
                employee_from_date,
                to_date
            )

            allocated_leaves = calculate_allocated_leaves(
                employee.name,
                employee.company,
                employee_from_date,
                to_date
            )

            total_add_hd_holidays = calculate_add_hd_holidays(
                employee.holiday_list,
                employee_from_date,
                to_date
            )

            # Expired Allocated Leaves not used by To Date
            expired_allocated_leaves = calculate_expired_allocated_leaves(
                employee.name,
                to_date
            )

        else:
            total_present = 0
            allocated_leaves = 0
            total_add_hd_holidays = 0
            expired_allocated_leaves = 0

        # Total Presenty + Expired Unused Allocated Leaves
        last_year_presenty = (
            total_present
            + allocated_leaves
            + total_add_hd_holidays
            + expired_allocated_leaves
        )

        if last_year_presenty > 240:
            current_year_leave = 20
        else:
            current_year_leave = last_year_presenty / 20

        allow_leave = float(int(current_year_leave + 0.5))

        result.append({
            "emp_id": employee.name,
            "employee_name": employee.employee_name,
            "last_year_presenty": round(last_year_presenty, 2),
            "current_year_leave": round(current_year_leave, 2),
            "allow_leave": allow_leave
        })

    return result


def calculate_presenty(employee, company, from_date, to_date):

    attendance_summary = frappe.db.sql(
        """
        SELECT
            IFNULL(SUM(
                CASE
                    WHEN status IN ('Present', 'Work From Home')
                    THEN 1
                    ELSE 0
                END
            ), 0) AS total_present,

            IFNULL(SUM(
                CASE
                    WHEN status = 'Half Day'
                         AND IFNULL(leave_application, '') = ''
                    THEN 0.5
                    ELSE 0
                END
            ), 0) AS total_half_day_worked,

            IFNULL(SUM(
                CASE
                    WHEN status = 'Half Day'
                         AND IFNULL(half_day_status, '') != 'Absent'
                    THEN 0.5
                    ELSE 0
                END
            ), 0) AS total_half_day_present

        FROM `tabAttendance`
        WHERE employee = %s
          AND company = %s
          AND attendance_date BETWEEN %s AND %s
          AND docstatus = 1
        """,
        (employee, company, from_date, to_date),
        as_dict=True
    )[0]

    return (
        flt(attendance_summary.total_present)
        + flt(attendance_summary.total_half_day_worked)
        + flt(attendance_summary.total_half_day_present)
    )


def calculate_allocated_leaves(employee, company, from_date, to_date):

    allocated_leaves = frappe.db.sql(
        """
        SELECT
            IFNULL(
                SUM(
                    CASE
                        WHEN status = 'Half Day' THEN 0.5
                        ELSE 1
                    END
                ),
                0
            )
        FROM `tabAttendance`
        WHERE employee = %s
          AND company = %s
          AND docstatus = 1
          AND attendance_date BETWEEN %s AND %s
          AND leave_type = %s
        """,
        (
            employee,
            company,
            from_date,
            to_date,
            "Allocated Leave"
        )
    )[0][0] or 0

    return flt(allocated_leaves)


def calculate_expired_allocated_leaves(employee, to_date):

    expired_leaves = frappe.db.sql(
        """
        SELECT
            IFNULL(SUM(ABS(leaves)), 0) AS expired_unused_leaves

        FROM `tabLeave Ledger Entry`

        WHERE employee = %s
          AND leave_type = %s
          AND transaction_type = 'Leave Allocation'
          AND is_expired = 1
          AND is_carry_forward = 0
          AND docstatus = 1
          AND to_date <= %s
        """,
        (
            employee,
            "Allocated Leave",
            to_date
        ),
        as_dict=True
    )

    return flt(expired_leaves[0].expired_unused_leaves)


def calculate_add_hd_holidays(holiday_list, from_date, to_date):

    if not holiday_list:
        return 0

    total_holidays = frappe.db.count(
        "Holiday",
        filters={
            "parent": holiday_list,
            "parenttype": "Holiday List",
            "parentfield": "holidays",
            "holiday_date": ["between", [from_date, to_date]],
            "custom_add_hd_in_sp": 1
        }
    )

    return total_holidays
