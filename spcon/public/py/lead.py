# from erpnext.crm.doctype.lead.lead import Lead

# class CustomLead(Lead):
#     def set_status(self, update=False):
#         # DO NOTHING → disable ERPNext logic
#         pass
#     # def set_status(self, update=False):
#     #     return super().set_status(update=update)


from erpnext.crm.doctype.lead.lead import Lead
import frappe
from frappe.utils import getdate, today


class CustomLead(Lead):

    def set_status(self, update=False):
        # Existing logic unchanged
        pass

    def validate(self):
        # Standard Buying Price List मधून Rate fetch
        price_list = "Standard Buying"
        current_date = getdate(today())

        for row in self.get("custom_project_items") or []:

            if not row.item_code:
                continue

            item_prices = frappe.get_all(
                "Item Price",
                filters={
                    "item_code": row.item_code,
                    "price_list": price_list,
                    "buying": 1
                },
                fields=[
                    "price_list_rate",
                    "valid_from",
                    "valid_upto"
                ],
                order_by="valid_from desc",
                limit_page_length=100
            )

            for price in item_prices:

                valid_from = (
                    getdate(price.valid_from)
                    if price.valid_from
                    else None
                )

                valid_upto = (
                    getdate(price.valid_upto)
                    if price.valid_upto
                    else None
                )

                # Price validity check
                if valid_from and valid_from > current_date:
                    continue

                if valid_upto and valid_upto < current_date:
                    continue

                row.rate = price.price_list_rate* (row.total_qty or 1)
                break



import json

import frappe
from frappe.desk.form import assign_to
from frappe.utils import now_datetime


def _make_lead_event(lead, subject, description=None, reference_doctype=None, reference_name=None):
    if not lead:
        return

    try:
        event = frappe.new_doc("Event")
        event.subject = subject
        event.starts_on = now_datetime()
        event.event_type = "Public"
        event.description = description or subject
        event.append("event_participants", {
            "reference_doctype": "Lead",
            "reference_docname": lead,
        })
        if reference_doctype and reference_name:
            event.append("event_participants", {
                "reference_doctype": reference_doctype,
                "reference_docname": reference_name,
            })
        event.insert(ignore_permissions=True)
    except Exception:
        frappe.log_error(frappe.get_traceback(), f"Lead Event creation failed for {lead}")


def create_initial_lead_handover_event(doc, method=None):
    if not doc.get("custom_handover_to_project_lead"):
        return

    _make_lead_event(
        doc.name,
        "Lead Handover Selected",
        f"Handover to Project/Lead selected as {doc.custom_handover_to_project_lead} for Lead {doc.name}.",
    )


def create_lead_change_events(doc, method=None):
    if doc.is_new():
        return

    tracked_fields = {
        "status": "Lead Status Changed",
        "custom_lead_type": "Lead Type Changed",
        "custom_handover_to_project_lead": "Lead Handover Changed",
    }

    for fieldname, subject in tracked_fields.items():
        if not doc.has_value_changed(fieldname):
            continue

        old_value = doc.get_doc_before_save().get(fieldname) if doc.get_doc_before_save() else None
        new_value = doc.get(fieldname)
        if not old_value and not new_value:
            continue

        label = doc.meta.get_label(fieldname) or fieldname
        _make_lead_event(
            doc.name,
            subject,
            f"{label} changed from {old_value or '-'} to {new_value or '-'} for Lead {doc.name}.",
        )


def create_quotation_from_lead_event(doc, method=None):
    if doc.get("quotation_to") != "Lead" or not doc.get("party_name"):
        return

    _make_lead_event(
        doc.party_name,
        "Quotation Created from Lead",
        f"Quotation {doc.name} created from Lead {doc.party_name}.",
        "Quotation",
        doc.name,
    )


def _get_lead_from_sales_order(doc):
    quotation = doc.get("quotation")
    if quotation:
        lead = frappe.db.get_value("Quotation", {"name": quotation, "quotation_to": "Lead"}, "party_name")
        if lead:
            return lead

    quotation_names = []
    for row in doc.get("items") or []:
        for fieldname in ("prevdoc_docname", "quotation"):
            if row.get(fieldname):
                quotation_names.append(row.get(fieldname))

    quotation_names = list(dict.fromkeys(quotation_names))
    if quotation_names:
        return frappe.db.get_value(
            "Quotation",
            {"name": ["in", quotation_names], "quotation_to": "Lead"},
            "party_name",
        )

    return None


def create_sales_order_from_lead_event(doc, method=None):
    lead = _get_lead_from_sales_order(doc)
    if not lead:
        return

    _make_lead_event(
        lead,
        "Sales Order Created from Lead",
        f"Sales Order {doc.name} created from Lead {lead}.",
        "Sales Order",
        doc.name,
    )

def create_lead_chat(doc, method=None):
    if isinstance(doc, str):
        doc = frappe.get_doc("Lead", doc)

    if frappe.db.exists("Lead Chat", {"lead": doc.name}):
        return

    user = doc.owner or frappe.session.user
    user_name = frappe.db.get_value("User", user, "full_name") or user
    try:
        lead_chat = frappe.new_doc("Lead Chat")
        lead_chat.lead = doc.name
        lead_chat.append("chat_history", {
            "message": f"This Lead generated by {user_name}",
            "user": user,
            "date": frappe.utils.now_datetime(),
        })
        lead_chat.insert(ignore_permissions=True)
    except Exception:
        frappe.log_error(frappe.get_traceback(), f"Lead Chat creation failed for {doc.name}")
        raise

def delete_lead_chat(doc, method=None):
    if isinstance(doc, str):
        doc = frappe.get_doc("Lead", doc)

    try:
        for lead_chat in frappe.get_all("Lead Chat", filters={"lead": doc.name}, pluck="name"):
            frappe.delete_doc("Lead Chat", lead_chat, ignore_permissions=True, force=True)
    except Exception:
        frappe.log_error(frappe.get_traceback(), f"Lead Chat deletion failed for {doc.name}")
        raise

@frappe.whitelist()
def search_mention_users(txt=""):
    txt = (txt or "").strip()
    filters = {"enabled": 1, "user_type": "System User"}
    or_filters = None

    if txt:
        or_filters = {
            "name": ["like", f"%{txt}%"],
            "full_name": ["like", f"%{txt}%"],
        }

    return frappe.get_all(
        "User",
        fields=["name", "full_name"],
        filters=filters,
        or_filters=or_filters,
        order_by="full_name asc",
        limit_page_length=10,
    )


def _coerce_mentioned_users(mentioned_users):
    if not mentioned_users:
        return []

    if isinstance(mentioned_users, str):
        try:
            mentioned_users = json.loads(mentioned_users)
        except Exception:
            mentioned_users = [mentioned_users]

    if not isinstance(mentioned_users, (list, tuple, set)):
        return []

    clean_users = []
    for user in mentioned_users:
        user = (user or "").strip()
        if user and frappe.db.exists("User", {"name": user, "enabled": 1}):
            clean_users.append(user)

    return list(dict.fromkeys(clean_users))


def _assign_mentioned_users(lead, mentioned_users):
    for user in _coerce_mentioned_users(mentioned_users):
        assign_to.add({
            "assign_to": [user],
            "doctype": "Lead",
            "name": lead,
            "description": f"Mentioned in Lead chat by {frappe.session.user}",
        })


def _latest_submitted_quotation_for_lead(lead):
    return frappe.db.get_value(
        "Quotation",
        {"quotation_to": "Lead", "party_name": lead, "docstatus": 1},
        "name",
        order_by="modified desc",
    )


def _existing_customer_for_lead(lead):
    return frappe.db.get_value("Customer", {"lead_name": lead}, "name")


def _copy_child_rows(source_rows, fields):
    rows = []
    for source in source_rows or []:
        row = {field: source.get(field) for field in fields if source.get(field) is not None}
        if row:
            rows.append(row)
    return rows


@frappe.whitelist()
def get_sales_order_from_lead(lead):
    if not lead:
        frappe.throw("Lead is required")

    if not frappe.has_permission("Lead", "read", lead):
        frappe.throw("Not permitted", frappe.PermissionError)

    lead_doc = frappe.get_doc("Lead", lead)
    quotation_name = _latest_submitted_quotation_for_lead(lead)
    sales_order = frappe.new_doc("Sales Order")
    sales_order.order_type = "Sales"

    existing_customer = lead_doc.get("customer") or _existing_customer_for_lead(lead)
    if existing_customer:
        sales_order.customer = existing_customer
        sales_order.customer_name = frappe.db.get_value("Customer", existing_customer, "customer_name")
    else:
        sales_order.customer_name = lead_doc.get("lead_name") or lead_doc.get("company_name")

    if quotation_name:
        quotation = frappe.get_doc("Quotation", quotation_name)
        header_fields = [
            "company", "transaction_date", "valid_till", "order_type", "currency",
            "conversion_rate", "selling_price_list", "price_list_currency",
            "plc_conversion_rate", "ignore_pricing_rule", "taxes_and_charges",
            "tax_category", "customer_address", "shipping_address_name", "contact_person",
            "contact_display", "contact_email", "contact_mobile", "payment_terms_template",
            "tc_name", "terms", "letter_head", "campaign", "source", "territory",
            "customer_group", "cost_center", "company_address",
        ]
        for field in header_fields:
            if quotation.get(field) is not None:
                sales_order.set(field, quotation.get(field))

        if not sales_order.customer:
            sales_order.customer_name = quotation.get("customer_name") or sales_order.customer_name

        item_fields = [
            "item_code", "customer_item_code", "delivery_date", "item_name", "description",
            "gst_hsn_code", "item_group", "brand", "image", "qty", "stock_uom", "uom",
            "conversion_factor", "price_list_rate", "discount_percentage", "discount_amount",
            "rate", "amount", "item_tax_template", "gst_treatment", "base_rate",
            "base_amount", "net_rate", "net_amount", "base_net_rate", "base_net_amount",
            "warehouse", "against_blanket_order", "blanket_order", "blanket_order_rate",
            "bom_no", "cost_center", "project",
        ]
        for quotation_item in quotation.items:
            row = {field: quotation_item.get(field) for field in item_fields if quotation_item.get(field) is not None}
            row.update({
                "prevdoc_doctype": "Quotation",
                "prevdoc_docname": quotation.name,
                "quotation_item": quotation_item.name,
            })
            sales_order.append("items", row)

        tax_fields = [
            "charge_type", "row_id", "account_head", "description", "included_in_print_rate",
            "included_in_paid_amount", "cost_center", "rate", "account_currency",
            "tax_amount", "total", "tax_amount_after_discount_amount", "base_tax_amount",
            "base_total", "base_tax_amount_after_discount_amount", "item_wise_tax_detail",
            "dont_recompute_tax",
        ]
        for row in _copy_child_rows(quotation.taxes, tax_fields):
            sales_order.append("taxes", row)

        sales_team_fields = ["sales_person", "allocated_percentage", "commission_rate", "allocated_amount", "incentives"]
        for row in _copy_child_rows(quotation.get("sales_team"), sales_team_fields):
            sales_order.append("sales_team", row)

        sales_order.set("quotation", quotation.name) if sales_order.meta.has_field("quotation") else None

    sales_order.flags.ignore_permissions = True
    sales_order.run_method("set_missing_values")
    sales_order.run_method("calculate_taxes_and_totals")

    return {"sales_order": sales_order.as_dict(), "quotation": quotation_name}


def _get_user_from_email(email):
    email = (email or "").strip()
    if not email:
        return None

    return frappe.db.get_value(
        "User",
        {"email": email, "enabled": 1},
        "name",
    ) or frappe.db.get_value(
        "User",
        {"name": email, "enabled": 1},
        "name",
    )


def _get_receiver_users(doc):
    users = []
    for row in doc.get("custom_receiver_user_id") or []:
        user = (row.get("user") or "").strip()
        if user and frappe.db.exists("User", {"name": user, "enabled": 1}):
            users.append(user)

    return list(dict.fromkeys(users))


@frappe.whitelist()
def send_create_sales_order_notification(lead):
    if not lead:
        frappe.throw("Lead is required")

    if not frappe.has_permission("Lead", "write", lead):
        frappe.throw("Not permitted", frappe.PermissionError)

    doc = frappe.get_doc("Lead", lead)
    receivers = _get_receiver_users(doc)
    if not receivers:
        frappe.throw("Please select at least one enabled Receiver User.")

    if doc.custom_is_generate_sales_order:
        return {"status": "already_sent"}

    subject = "Create New Sales Order"
    content = f"Create New Sales Order request for Lead ID: {doc.name}"

    for receiver in receivers:
        frappe.get_doc({
            "doctype": "Notification Log",
            "subject": subject,
            "email_content": content,
            "for_user": receiver,
            "type": "Alert",
            "document_type": "Lead",
            "document_name": doc.name,
            "from_user": frappe.session.user,
        }).insert(ignore_permissions=True)

    doc.db_set("custom_is_generate_sales_order", 1, update_modified=True)
    frappe.db.commit()

    return {"status": "sent", "receivers": receivers}


@frappe.whitelist()
def add_lead_chat_message(lead, message, mentioned_users=None):
    if not lead:
        frappe.throw("Lead is required")

    message = (message or "").strip()
    if not message:
        frappe.throw("Message is required")

    if not frappe.has_permission("Lead", "read", lead):
        frappe.throw("Not permitted", frappe.PermissionError)

    lead_chat_name = frappe.db.get_value("Lead Chat", {"lead": lead}, "name")
    if lead_chat_name:
        lead_chat = frappe.get_doc("Lead Chat", lead_chat_name)
    else:
        lead_chat = frappe.new_doc("Lead Chat")
        lead_chat.lead = lead

    lead_chat.append("chat_history", {
        "message": message,
        "user": frappe.session.user,
        "date": frappe.utils.now_datetime(),
    })
    lead_chat.save(ignore_permissions=True)
    _assign_mentioned_users(lead, mentioned_users)

    return lead_chat.name


@frappe.whitelist()
def set_firm_name(firm_name):
    frim_name = frappe.get_value("Firm Name SPC", firm_name, ["architecture", "contractor", "applicator", "consultant"], as_dict=True)
    if frim_name.architecture == 1:
        custom_architecture == custom_firm_name_lead 

    
@frappe.whitelist()
def set_title_field(doc,method=None):
    doc.title = doc.custom_firm_name_lead




#*************************************************************************************************************************

def update_project_lead_todo(doc, method=None):
    new_sales_person = doc.get("custom_handover_to_project_lead")

    old_doc = doc.get_doc_before_save()
    old_sales_person = old_doc.get("custom_handover_to_project_lead") if old_doc else None

    # Handover बदलला नसेल तर काही करू नका
    if old_sales_person == new_sales_person:
        return

    def get_user_from_sales_person(sales_person):
        if not sales_person:
            return None

        employee = frappe.db.get_value(
            "Sales Person",
            sales_person,
            "employee"
        )

        if not employee:
            frappe.throw(
                f"Please map an Employee for Sales Person: {sales_person}"
            )

        user = frappe.db.get_value(
            "Employee",
            employee,
            "user_id"
        )

        if not user:
            frappe.throw(
                f"Please map a User ID for Employee: {employee}"
            )

        return user

    old_user = get_user_from_sales_person(old_sales_person)
    new_user = get_user_from_sales_person(new_sales_person)

    # फक्त आधीच्या Handover मुळे तयार केलेला ToDo delete करा.
    # Team मधील इतर ToDos delete करू नका.
    if old_user and old_user != new_user:
        frappe.db.delete("ToDo", {
            "reference_type": "Lead",
            "reference_name": doc.name,
            "allocated_to": old_user,
            "description": ["in", [
                f"Lead Handover: {doc.name}",
                doc.name,
            ]],
        })

    if not new_sales_person or not new_user:
        return

    frappe.share.add_docshare(
        "Lead",
        doc.name,
        user=new_user,
        read=1,
        write=1,
        flags={"ignore_share_permission": True},
    )

    handover_description = f"Lead Handover: {doc.name}"

    # Duplicate Handover ToDo तयार होऊ देऊ नका.
    if not frappe.db.exists("ToDo", {
        "reference_type": "Lead",
        "reference_name": doc.name,
        "allocated_to": new_user,
        "description": handover_description,
        "status": ["!=", "Cancelled"],
    }):
        frappe.get_doc({
            "doctype": "ToDo",
            "allocated_to": new_user,
            "reference_type": "Lead",
            "reference_name": doc.name,
            "description": handover_description,
            "assigned_by": frappe.session.user,
        }).insert(ignore_permissions=True)

    
    
    
    



# ============================================================
# LEAD INCENTIVE SALES
# ============================================================


def get_incentive_sales_person(user):
    if not user:
        return None

    employee = frappe.db.get_value(
        "Employee",
        {"user_id": user},
        "name"
    )

    if not employee:
        return None

    return frappe.db.get_value(
        "Sales Person",
        {"employee": employee},
        "name"
    )


def get_incentive_user_from_sales_person(sales_person):
    if not sales_person:
        return None

    employee = frappe.db.get_value(
        "Sales Person",
        sales_person,
        "employee"
    )

    if not employee:
        return None

    return frappe.db.get_value(
        "Employee",
        employee,
        "user_id"
    )


def get_incentive_weightages(count, has_creator=True):
    if count <= 0:
        return []

    if count == 1:
        return [100.0]

    # Creator नसेल तर Team Members मध्ये समान वाटप
    if not has_creator:
        each = round(100.0 / count, 2)
        values = [each] * count
        values[-1] = round(100.0 - sum(values[:-1]), 2)
        return values

    if count == 2:
        return [75.0, 25.0]

    if count == 3:
        return [50.0, 25.0, 25.0]

    remaining = 50.0 / (count - 1)

    values = [50.0] + [
        round(remaining, 2)
        for _ in range(count - 1)
    ]

    values[-1] = round(
        100.0 - sum(values[:-1]),
        2
    )

    return values


def sync_lead_incentive_sales(lead_name):

    if not lead_name or not frappe.db.exists("Lead", lead_name):
        return

    lead = frappe.get_doc("Lead", lead_name)

    # --------------------------------------------------------
    # 1. Lead Creator आणि Handover Sales Person
    # --------------------------------------------------------

    handover_sales_person = lead.get(
        "custom_handover_to_project_lead"
    )

    lead_creator_sales_person = get_incentive_sales_person(
        lead.owner
    )

    sales_persons = []
    added_sales_persons = []

    # Creator Row
    if lead_creator_sales_person:

        sales_persons.append({
            "sales_person": lead_creator_sales_person,
            "check_pgyo": 1,
        })

        added_sales_persons.append(
            lead_creator_sales_person
        )

    # Handover Row
    if (
        handover_sales_person
        and handover_sales_person not in added_sales_persons
    ):

        sales_persons.append({
            "sales_person": handover_sales_person,
            "check_pgyo": 1,
        })

        added_sales_persons.append(
            handover_sales_person
        )

    # --------------------------------------------------------
    # 2. Team Assigned Users
    # --------------------------------------------------------

    assigned_users = frappe.get_all(
        "ToDo",
        filters={
            "reference_type": "Lead",
            "reference_name": lead_name,
            "status": ["!=", "Cancelled"],
        },
        pluck="allocated_to",
    )

    assigned_users = list(dict.fromkeys(
        user for user in assigned_users if user
    ))

    for user in assigned_users:

        sales_person = get_incentive_sales_person(user)

        if not sales_person:
            continue

        if sales_person in added_sales_persons:
            continue

        sales_persons.append({
            "sales_person": sales_person,
            "check_pgyo": 0,
        })

        added_sales_persons.append(
            sales_person
        )

    # --------------------------------------------------------
    # 3. Weightage Calculation
    # --------------------------------------------------------

    new_rows = []

    if handover_sales_person:

        # Handover व्यक्तीची Row तपासा
        handover_exists = any(
            row["sales_person"] == handover_sales_person
            for row in sales_persons
        )

        if not handover_exists:
            return

        # Handover सोडून बाकी सर्व व्यक्ती
        # Creator + Team Members
        other_rows = [
            row for row in sales_persons
            if row["sales_person"] != handover_sales_person
        ]

        other_count = len(other_rows)

        weightage_map = {}

        # ----------------------------------------------------
        # Case 1: Creator + Handover फक्त 2 व्यक्ती
        # Creator = 25%
        # Handover = 75%
        # ----------------------------------------------------

        if other_count == 1:

            weightage_map[
                other_rows[0]["sales_person"]
            ] = 25.0

            weightage_map[
                handover_sales_person
            ] = 75.0

        # ----------------------------------------------------
        # Case 2: फक्त Handover Person
        # Handover = 100%
        # ----------------------------------------------------

        elif other_count == 0:

            weightage_map[
                handover_sales_person
            ] = 100.0

        # ----------------------------------------------------
        # Case 3: Creator + Team Members + Handover
        # Handover = 50%
        # Remaining 50% equally divide
        # ----------------------------------------------------

        else:

            remaining_weightage = 50.0

            each_weightage = round(
                remaining_weightage / other_count,
                2
            )

            other_weightages = [
                each_weightage
                for _ in other_rows
            ]

            # Rounding Adjustment
            other_weightages[-1] = round(
                remaining_weightage
                - sum(other_weightages[:-1]),
                2
            )

            # Handover Fixed 50%
            weightage_map[
                handover_sales_person
            ] = 50.0

            # Remaining 50% divide
            for index, row in enumerate(other_rows):

                weightage_map[
                    row["sales_person"]
                ] = other_weightages[index]

        # ----------------------------------------------------
        # Final Rows
        # ----------------------------------------------------

        for row in sales_persons:

            new_rows.append({
                "sales_person": row["sales_person"],
                "check_pgyo": row["check_pgyo"],
                "weightage": weightage_map[
                    row["sales_person"]
                ],
            })

    else:

        # ----------------------------------------------------
        # Handover नसल्यास जुनी Logic कायम
        # ----------------------------------------------------

        has_weightage_creator = bool(
            lead_creator_sales_person
        )

        weightages = get_incentive_weightages(
            len(sales_persons),
            has_creator=has_weightage_creator,
        )

        for index, row in enumerate(sales_persons):

            new_rows.append({
                "sales_person": row["sales_person"],
                "check_pgyo": row["check_pgyo"],
                "weightage": weightages[index],
            })

    # --------------------------------------------------------
    # 4. Existing Rows आणि New Rows Comparison
    # --------------------------------------------------------

    old_rows = [
        {
            "sales_person": row.get("sales_person"),
            "check_pgyo": int(row.get("check_pgyo") or 0),
            "weightage": round(
                float(row.get("weightage") or 0),
                2
            ),
        }
        for row in lead.get("custom_incentive_sales") or []
    ]

    normalized_new_rows = [
        {
            "sales_person": row["sales_person"],
            "check_pgyo": int(row["check_pgyo"]),
            "weightage": round(
                float(row["weightage"]),
                2
            ),
        }
        for row in new_rows
    ]

    if old_rows == normalized_new_rows:
        return

    # --------------------------------------------------------
    # 5. Update Incentive Sales Child Table
    # --------------------------------------------------------

    lead.set("custom_incentive_sales", [])

    for row in new_rows:

        lead.append(
            "custom_incentive_sales",
            row
        )

    lead.flags.skip_incentive_sync_enqueue = True

    lead.save(ignore_permissions=True)


# ------------------------------------------------------------
# 6. ToDo Automatic Sync
# ------------------------------------------------------------

def enqueue_lead_incentive_sync(doc, method=None):

    if (
        doc.get("reference_type") != "Lead"
        or not doc.get("reference_name")
    ):
        return

    frappe.enqueue(
        "spcon.public.py.lead.sync_lead_incentive_sales",
        queue="short",
        lead_name=doc.reference_name,
        enqueue_after_commit=True,
    )


# ------------------------------------------------------------
# 7. Lead Automatic Sync
# ------------------------------------------------------------

def enqueue_lead_incentive_sync_after_lead_save(doc, method=None):

    if not doc.name or doc.flags.get(
        "skip_incentive_sync_enqueue"
    ):
        return

    frappe.enqueue(
        "spcon.public.py.lead.sync_lead_incentive_sales",
        queue="short",
        lead_name=doc.name,
        enqueue_after_commit=True,
    )