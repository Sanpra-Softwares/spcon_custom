// Copyright (c) 2026, Sanpra and contributors
// For license information, please see license.txt

frappe.ui.form.on("Auto Allocated Leave", {
    from_date(frm) {
        if (frm.doc.from_date) {
            const year = frm.doc.from_date.split("-")[0];

            frm.set_value("to_date", `${year}-12-31`);
        } else {
            frm.set_value("to_date", "");
        }
    },

    refresh(frm) {
        frm.set_df_property("to_date", "read_only", 1);
    }
});
