import frappe
from frappe.utils import flt


def set_maximum_total_leaves(doc, method=None):

    maximum_total_leaves = 45

    new_leaves = flt(doc.new_leaves_allocated)
    unused_leaves = flt(doc.unused_leaves)

    total_leaves = new_leaves + unused_leaves

    doc.total_leaves_allocated = min(
        total_leaves,
        maximum_total_leaves
    )