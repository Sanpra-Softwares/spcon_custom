from erpnext.buying.doctype.purchase_order.purchase_order import PurchaseOrder


class CustomPurchaseOrder(PurchaseOrder):
    def check_overflow_with_allowance(self, item, args):
        """Allow purchase orders to exceed the linked Material Request quantity."""
        if (
            args.get("source_dt") == "Purchase Order Item"
            and args.get("target_dt") == "Material Request Item"
            and args.get("target_field") == "ordered_qty"
            and args.get("target_ref_field") == "stock_qty"
        ):
            return

        return super().check_overflow_with_allowance(item, args)
