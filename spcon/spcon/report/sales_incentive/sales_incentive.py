
# Copyright (c) 2026, Sanpra and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import getdate, flt, add_months, add_days


def execute(filters=None):
    filters = frappe._dict(filters or {})

    columns = [
        {
            "label": _("Sales Person"),
            "fieldname": "sales_person",
            "fieldtype": "Link",
            "options": "Sales Person",
            "width": 180
        },
        {
            "label": _("Target Projects"),
            "fieldname": "target_projects",
            "fieldtype": "Float",
            "precision": 2,
            "width": 110
        },
        {
            "label": _("Projects"),
            "fieldname": "projects",
            "fieldtype": "Float",
            "precision": 2,
            "width": 100
        },
        {
            "label": _("Target Conversion"),
            "fieldname": "target_conversion",
            "fieldtype": "Float",
            "precision": 2,
            "width": 130
        },
        {
            "label": _("Conversion"),
            "fieldname": "conversion",
            "fieldtype": "Float",
            "precision": 2,
            "width": 100
        },
        {
            "label": _("Target Sale"),
            "fieldname": "target_sale",
            "fieldtype": "Currency",
            "precision": 2,
            "width": 130
        },
        {
            "label": _("Sales Value"),
            "fieldname": "sales_value",
            "fieldtype": "Currency",
            "precision": 2,
            "width": 130
        },
        {
            "label": _("Project Score"),
            "fieldname": "project_score",
            "fieldtype": "Percent",
            "precision": 2,
            "width": 120
        },
        {
            "label": _("Conversion Score"),
            "fieldname": "conversion_score",
            "fieldtype": "Percent",
            "precision": 2,
            "width": 130
        },
        {
            "label": _("Sales Score"),
            "fieldname": "sales_score",
            "fieldtype": "Percent",
            "precision": 2,
            "width": 110
        },
        {
            "label": _("Total Score"),
            "fieldname": "total_score",
            "fieldtype": "Percent",
            "precision": 2,
            "width": 110
        },
        {
            "label": _("Incentive"),
            "fieldname": "incentive",
            "fieldtype": "Float",
            "precision": 2,
            "width": 110
        }
    ]

    data = []

    if not filters.get("from_date"):
        return columns, data

    from_date = getdate(filters.from_date)

    # ---------------------------------------------------------
    # THREE MONTHS CALCULATION
    # From Date च्या महिन्यापासून सलग 3 महिने
    # ---------------------------------------------------------

    three_months = 1 if filters.get("three_months") else 0

    if three_months:
        from_date = getdate(
            f"{from_date.year}-{from_date.month:02d}-01"
        )

        to_date = add_days(
            add_months(from_date, 3),
            -1
        )

    else:
        if not filters.get("to_date"):
            return columns, data

        to_date = getdate(filters.to_date)

    if from_date > to_date:
        frappe.throw(
            _("From Date cannot be greater than To Date")
        )

    # ---------------------------------------------------------
    # SALES PERSONS
    # ---------------------------------------------------------

    conditions = {"enabled": 1}

    if filters.get("sales_person"):
        conditions["name"] = filters.sales_person

    sales_persons = frappe.get_all(
        "Sales Person",
        filters=conditions,
        fields=[
            "name",
            "employee",
            "incentive_target"
        ],
        order_by="name asc"
    )

    sales_person_names = {
        person.name for person in sales_persons
    }

    # ---------------------------------------------------------
    # USER ID TO SALES PERSON MAPPING
    # OLD MAPPING FALLBACK
    # Employee Link नसलेल्या Sales Person साठी
    # ---------------------------------------------------------

    user_sales_person_map = {
        "sunil.gonde@spconcare.com": "Sunil Gonde",
        "rajkumar.bhargo@spconcare.com": "Rajkumar Bhargo",
        "prateek.bhosale@spconcare.com": "Prateek Krishna Bhosale",
        "shahid.karol@spconcare.com": "SHAHID KAROL",
        "akshay.jadhav@spconcare.com": "Akshay Jadhav",
        "vedant.sawant@spconcare.com": "Vedant Sandeep Sawant",
        "apurva.shah@spconcare.com": "Apurva Ajitkumar Shah",
        "ayush.tiwari@spconcare.com": "Ayush Narendra Tiwari",
        "abhishek.shedge@spconcare.com": "Abhishek Dyaneshwar Shedge",
        "venkoba.rao@spconcare.com": "Venkoba Rao",
        "y.vasagdekar@spconcare.com": "Yashvant Vasagdekar",
        "nikhil.rajput@spconcare.com": "Nikhil Narayan Rajput"
    }

    # ---------------------------------------------------------
    # DYNAMIC EMPLOYEE TO USER MAPPING
    # Employee.user_id वरून mapping आपोआप तयार होईल
    # ---------------------------------------------------------

    employee_names = [
        person.employee
        for person in sales_persons
        if person.employee
    ]

    if employee_names:

        employee_rows = frappe.get_all(
            "Employee",
            filters={
                "name": ["in", employee_names]
            },
            fields=[
                "name",
                "user_id"
            ]
        )

        employee_user_map = {
            row.name: row.user_id
            for row in employee_rows
            if row.user_id
        }

        # Dynamic mapping जुन्या fallback पेक्षा प्राधान्याने वापरा
        for person in sales_persons:

            if not person.employee:
                continue

            user_id = employee_user_map.get(
                person.employee
            )

            if user_id:
                user_sales_person_map[user_id] = person.name

    # फक्त enabled Sales Person ची mapping ठेवा
    user_sales_person_map = {
        user_id: sales_person
        for user_id, sales_person in user_sales_person_map.items()
        if sales_person in sales_person_names
    }

    # ---------------------------------------------------------
    # PROJECTS
    # ---------------------------------------------------------

    project_count = {}

    project_rows = frappe.db.sql("""
        SELECT
            lead_owner,
            COUNT(DISTINCT name) AS total_projects
        FROM
            `tabLead`
        WHERE
            custom_lead_type = 'Project'
            AND creation >= %s
            AND creation < DATE_ADD(%s, INTERVAL 1 DAY)
            AND lead_owner IS NOT NULL
            AND lead_owner != ''
            AND lead_owner != 'rutuja@sanpra.co.in'
        GROUP BY
            lead_owner
    """, (from_date, to_date), as_dict=True)

    for row in project_rows:

        sales_person = user_sales_person_map.get(
            row.lead_owner
        )

        if sales_person:
            project_count[sales_person] = (
                project_count.get(sales_person, 0)
                + flt(row.total_projects)
            )

    # ---------------------------------------------------------
    # CONVERSION
    # ---------------------------------------------------------

    conversion_count = {}

    converted_projects = frappe.db.sql("""
        SELECT DISTINCT
            l.name,
            l.lead_owner
        FROM
            `tabLead` l
        INNER JOIN
            `tabEvent Participants` ep
            ON ep.reference_docname = l.name
            AND ep.reference_doctype = 'Lead'
        INNER JOIN
            `tabEvent` e
            ON e.name = ep.parent
        WHERE
            l.custom_lead_type = 'Project'
            AND l.status = 'Converted'
            AND e.subject = 'Lead Status Changed'
            AND e.starts_on >= %s
            AND e.starts_on < DATE_ADD(%s, INTERVAL 1 DAY)
            AND e.description LIKE %s
            AND l.lead_owner IS NOT NULL
            AND l.lead_owner != ''
            AND l.lead_owner != 'rutuja@sanpra.co.in'
    """, (
        from_date,
        to_date,
        "%to Converted%"
    ), as_dict=True)

    for row in converted_projects:

        sales_person = user_sales_person_map.get(
            row.lead_owner
        )

        if sales_person:
            conversion_count[sales_person] = (
                conversion_count.get(sales_person, 0) + 1
            )

    # ---------------------------------------------------------
    # SALES VALUE
    # ---------------------------------------------------------

    sales_value_map = {}

    sales_values = frappe.db.sql("""
        SELECT
            sales_person,
            SUM(net_total) AS sales_value
        FROM (
            SELECT DISTINCT
                so.name,
                st.sales_person,
                so.net_total
            FROM
                `tabSales Order` so
            INNER JOIN
                `tabSales Team` st
                ON st.parent = so.name
                AND st.parenttype = 'Sales Order'
                AND st.parentfield = 'sales_team'
            WHERE
                so.docstatus = 1
                AND so.transaction_date >= %s
                AND so.transaction_date <= %s
                AND st.sales_person IS NOT NULL
                AND st.sales_person != ''
        ) AS order_sales
        GROUP BY
            sales_person
    """, (
        from_date,
        to_date
    ), as_dict=True)

    for row in sales_values:
        sales_value_map[row.sales_person] = flt(
            row.sales_value
        )

    # ---------------------------------------------------------
    # PREPARE REPORT DATA AND CALCULATE SCORES
    # प्रत्येक Sales Person च्या स्वतःच्या Setting नुसार
    # ---------------------------------------------------------

    for person in sales_persons:

        projects = flt(
            project_count.get(person.name, 0)
        )

        conversions = flt(
            conversion_count.get(person.name, 0)
        )

        sales_value = flt(
            sales_value_map.get(person.name, 0)
        )

        # Default values
        # Incentive Target नसेल तर target/score/incentive blank

        target_projects = None
        target_conversion = None
        target_sale = None

        project_score = None
        conversion_score = None
        sales_score = None
        total_score = None
        incentive = None

        # -----------------------------------------------------
        # INDIVIDUAL INCENTIVE TARGET
        # -----------------------------------------------------

        incentive_target = person.incentive_target

        if incentive_target:

            settings = frappe.db.get_value(
                "Sales Incentive Setting",
                incentive_target,
                [
                    "project",
                    "conversion",
                    "sale_value",
                    "project_score",
                    "conversion_score",
                    "score",
                    "below_60",
                    "60_to_80",
                    "80_to_100",
                    "above_100"
                ],
                as_dict=True
            )

            if settings:

                # Monthly Targets
                target_projects = flt(
                    settings.project
                )

                target_conversion = flt(
                    settings.conversion
                )

                target_sale = flt(
                    settings.sale_value
                )

                # Maximum Scores
                MAX_PROJECT_SCORE = flt(
                    settings.project_score
                )

                MAX_CONVERSION_SCORE = flt(
                    settings.conversion_score
                )

                MAX_SALES_SCORE = flt(
                    settings.score
                )

                # Quarterly Targets = Monthly Target x 3
                if three_months:
                    target_projects *= 3
                    target_conversion *= 3
                    target_sale *= 3

                # -------------------------------------------------
                # PROJECT SCORE
                # -------------------------------------------------

                project_score = 0

                if target_projects > 0:
                    project_score = min(
                        (projects / target_projects)
                        * MAX_PROJECT_SCORE,
                        MAX_PROJECT_SCORE
                    )

                # -------------------------------------------------
                # CONVERSION SCORE
                # -------------------------------------------------

                conversion_score = 0

                if target_conversion > 0:
                    conversion_score = min(
                        (conversions / target_conversion)
                        * MAX_CONVERSION_SCORE,
                        MAX_CONVERSION_SCORE
                    )

                # -------------------------------------------------
                # SALES SCORE
                # -------------------------------------------------

                sales_score = 0

                if target_sale > 0:
                    sales_score = min(
                        (sales_value / target_sale)
                        * MAX_SALES_SCORE,
                        MAX_SALES_SCORE
                    )

                # -------------------------------------------------
                # TOTAL SCORE
                # -------------------------------------------------

                total_score = round(
                    project_score
                    + conversion_score
                    + sales_score,
                    2
                )

                # -------------------------------------------------
                # INCENTIVE SLAB
                # Selected Setting मधील values वापरल्या जातील
                # -------------------------------------------------

                if total_score < 60:
                    incentive = flt(
                        settings.below_60
                    )

                elif total_score < 80:
                    incentive = flt(
                        settings["60_to_80"]
                    )

                elif total_score < 100:
                    incentive = flt(
                        settings["80_to_100"]
                    )

                else:
                    incentive = flt(
                        settings.above_100
                    )

        # -----------------------------------------------------
        # APPEND REPORT ROW
        # -----------------------------------------------------

        data.append({
            "sales_person": person.name,
            "target_projects": target_projects,
            "projects": projects,
            "target_conversion": target_conversion,
            "conversion": conversions,
            "target_sale": target_sale,
            "sales_value": sales_value,
            "project_score": (
                round(project_score, 2)
                if project_score is not None else None
            ),
            "conversion_score": (
                round(conversion_score, 2)
                if conversion_score is not None else None
            ),
            "sales_score": (
                round(sales_score, 2)
                if sales_score is not None else None
            ),
            "total_score": total_score,
            "incentive": incentive
        })

    # ---------------------------------------------------------
    # INCENTIVE SLAB NOTE
    # ---------------------------------------------------------

    message = """
    <div style="
        padding: 10px 15px;
        margin-bottom: 12px;
        background: #f5f3ff;
        border: 1px solid #ddd6fe;
        border-radius: 6px;
        color: #4c1d95;
        font-size: 13px;
    ">
        <b>Incentive Slab:</b>
        &nbsp; Below 60% = Selected Setting Value
        &nbsp; | &nbsp; 60% to below 80% = Selected Setting Value
        &nbsp; | &nbsp; 80% to below 100% = Selected Setting Value
        &nbsp; | &nbsp; 100% and above = Selected Setting Value
        <br>
        <small>
            Targets, maximum scores and incentive amounts are taken
            from each Sales Person's selected Incentive Target.
        </small>
    </div>
    """

    return columns, data, message
