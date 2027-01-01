function set_maximum_total_leaves(frm) {
    const maximum_total_leaves = 45;

    const new_leaves = flt(frm.doc.new_leaves_allocated);
    const unused_leaves = flt(frm.doc.unused_leaves);

    const total_leaves = Math.min(
        new_leaves + unused_leaves,
        maximum_total_leaves
    );

    if (flt(frm.doc.total_leaves_allocated) !== total_leaves) {
        frm.set_value("total_leaves_allocated", total_leaves);
    }
}

frappe.ui.form.on("Leave Allocation", {
    refresh: function (frm) {
        set_maximum_total_leaves(frm);
    },
    new_leaves_allocated: function (frm) {
        set_maximum_total_leaves(frm);
    },
    unused_leaves: function (frm) {
        set_maximum_total_leaves(frm);
    }
});