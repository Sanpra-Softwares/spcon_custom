
// Copyright (c) 2026, Sanpra and contributors
// For license information, please see license.txt

frappe.ui.form.on("Auto Allocated Leave", {

    refresh(frm) {

        frm.set_df_property("to_date", "read_only", 1);

        if (frm.fields_dict.get_data && frm.fields_dict.get_data.$input) {

            frm.fields_dict.get_data.$input
                .off("click.auto_allocated_leave")
                .on("click.auto_allocated_leave", function () {

                    load_employee_data(frm);

                });
        }
    },

    from_date(frm) {

        if (frm.doc.from_date) {

            const year = frm.doc.from_date.split("-")[0];

            frm.set_value("to_date", `${year}-12-31`);

        } else {

            frm.set_value("to_date", "");

        }
    }

});


function load_employee_data(frm) {

    if (!frm.doc.from_date) {

        frappe.msgprint("Please select From Date first.");
        return;

    }

    if (!frm.doc.to_date) {

        frappe.msgprint("Please select To Date first.");
        return;

    }

    frappe.call({

        method: "spcon.spcon.doctype.auto_allocated_leave.auto_allocated_leave.get_data",

        args: {
            from_date: frm.doc.from_date,
            to_date: frm.doc.to_date
        },

        freeze: true,

        freeze_message: "Calculating Employee Presenty...",

        callback: function (r) {

            if (r.message) {

                frm.clear_table("presenty_setting");

                r.message.forEach(function (data) {

                    let row = frm.add_child("presenty_setting");

                    row.emp_id = data.emp_id;
                    row.employee_name = data.employee_name;
                    row.last_year_presenty = data.last_year_presenty;
                    row.current_year_leave = data.current_year_leave;
                    row.allow_leave = data.allow_leave;

                });

                frm.refresh_field("presenty_setting");

                frappe.msgprint(
                    "Employee Presenty Data Loaded Successfully."
                );

            }

        }

    });

}
