import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
import io
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="AR Automation Platform", page_icon="💼", layout="wide")

# -----------------------------
# Seed / Helpers
# -----------------------------
def seed_data():
    if "users" not in st.session_state:
        st.session_state.users = pd.DataFrame(
            [
                {"username": "admin", "role": "Admin"},
                {"username": "collector1", "role": "Collector"},
                {"username": "finance1", "role": "Finance"},
                {"username": "viewer1", "role": "Viewer"},
            ]
        )

    if "customers" not in st.session_state:
        st.session_state.customers = pd.DataFrame(
            [
                {"customer_id": "CUST-001", "name": "Northwind Retail", "region": "East", "email": "ap@northwind.com", "risk_segment": "Low", "credit_limit": 150000},
                {"customer_id": "CUST-002", "name": "Atlas Manufacturing", "region": "West", "email": "finance@atlasmfg.com", "risk_segment": "Medium", "credit_limit": 80000},
                {"customer_id": "CUST-003", "name": "BlueWave Logistics", "region": "South", "email": "billing@bluewave.com", "risk_segment": "High", "credit_limit": 50000},
                {"customer_id": "CUST-004", "name": "Summit Health Group", "region": "North", "email": "payables@summithealth.com", "risk_segment": "Low", "credit_limit": 200000},
            ]
        )

    if "invoices" not in st.session_state:
        today = date.today()
        st.session_state.invoices = pd.DataFrame(
            [
                {"invoice_id": "INV-1001", "customer_id": "CUST-001", "invoice_date": today - timedelta(days=45), "due_date": today - timedelta(days=15), "amount": 25000.0, "paid_amount": 10000.0, "status": "Partial", "dispute_status": "None", "promise_date": None, "promise_amount": None},
                {"invoice_id": "INV-1002", "customer_id": "CUST-002", "invoice_date": today - timedelta(days=20), "due_date": today + timedelta(days=10), "amount": 12000.0, "paid_amount": 0.0, "status": "Open", "dispute_status": "None", "promise_date": None, "promise_amount": None},
                {"invoice_id": "INV-1003", "customer_id": "CUST-003", "invoice_date": today - timedelta(days=75), "due_date": today - timedelta(days=30), "amount": 32000.0, "paid_amount": 5000.0, "status": "Partial", "dispute_status": "Under Review", "promise_date": today + timedelta(days=7), "promise_amount": 10000.0},
                {"invoice_id": "INV-1004", "customer_id": "CUST-004", "invoice_date": today - timedelta(days=10), "due_date": today + timedelta(days=20), "amount": 54000.0, "paid_amount": 0.0, "status": "Open", "dispute_status": "None", "promise_date": None, "promise_amount": None},
                {"invoice_id": "INV-1005", "customer_id": "CUST-001", "invoice_date": today - timedelta(days=95), "due_date": today - timedelta(days=60), "amount": 18000.0, "paid_amount": 0.0, "status": "Overdue", "dispute_status": "None", "promise_date": None, "promise_amount": None},
            ]
        )

    if "communications" not in st.session_state:
        st.session_state.communications = pd.DataFrame(
            columns=["timestamp", "invoice_id", "customer_id", "channel", "subject", "message", "status"]
        )

    if "workflows" not in st.session_state:
        st.session_state.workflows = pd.DataFrame(
            [
                {"invoice_id": "INV-1001", "stage": "Reminder Sent", "owner": "collector1", "next_action_date": date.today() + timedelta(days=2), "notes": "Follow-up for remaining balance"},
                {"invoice_id": "INV-1003", "stage": "Dispute / Review", "owner": "collector1", "next_action_date": date.today() + timedelta(days=3), "notes": "Coordinate with sales + finance"},
                {"invoice_id": "INV-1005", "stage": "Escalation", "owner": "admin", "next_action_date": date.today() + timedelta(days=1), "notes": "Final notice before collection partner"},
            ]
        )

    if "customer_notes" not in st.session_state:
        st.session_state.customer_notes = pd.DataFrame(
            columns=["timestamp", "customer_id", "author", "note"]
        )

    if "disputes" not in st.session_state:
        st.session_state.disputes = pd.DataFrame(
            [
                {"dispute_id": "DSP-001", "invoice_id": "INV-1003", "customer_id": "CUST-003", "reason": "Pricing mismatch", "status": "Open", "opened_date": date.today() - timedelta(days=4), "resolution_notes": ""},
            ]
        )

def role_permissions(role):
    perms = {
        "Admin": ["view", "edit", "send_reminders", "manage_users", "export", "integrations"],
        "Collector": ["view", "edit", "send_reminders", "export"],
        "Finance": ["view", "edit", "export", "integrations"],
        "Viewer": ["view"],
    }
    return perms.get(role, ["view"])

def with_customer_fields(inv_df, cust_df):
    merged = inv_df.merge(cust_df[["customer_id", "name", "region", "risk_segment", "email"]], on="customer_id", how="left")
    merged["outstanding"] = merged["amount"] - merged["paid_amount"]
    merged["days_overdue"] = (pd.to_datetime(date.today()) - pd.to_datetime(merged["due_date"])).dt.days
    merged["days_overdue"] = merged["days_overdue"].apply(lambda x: x if x > 0 else 0)
    merged["is_overdue"] = merged["outstanding"] > 0
    merged["is_overdue"] &= pd.to_datetime(merged["due_date"]).dt.date < date.today()
    return merged

def aging_bucket(days):
    if days <= 0:
        return "Current"
    elif days <= 30:
        return "1-30"
    elif days <= 60:
        return "31-60"
    elif days <= 90:
        return "61-90"
    return "90+"

def to_csv_download(df, filename):
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f"⬇️ Download {filename}",
        data=csv,
        file_name=filename,
        mime="text/csv",
    )

def log_communication(invoice_id, customer_id, subject, message, channel="Email", status="Sent"):
    row = {
        "timestamp": datetime.now(),
        "invoice_id": invoice_id,
        "customer_id": customer_id,
        "channel": channel,
        "subject": subject,
        "message": message,
        "status": status,
    }
    st.session_state.communications = pd.concat(
        [st.session_state.communications, pd.DataFrame([row])], ignore_index=True
    )

# -----------------------------
# App Init
# -----------------------------
seed_data()

st.title("💼 Accounts Receivable Automation System")
st.caption("For All Region-based companies: invoices, collections, communication, risk, analytics, and finance reporting.")

# Sidebar: Auth simulation + integrations
st.sidebar.header("User & Access")
usernames = st.session_state.users["username"].tolist()
selected_user = st.sidebar.selectbox("Login as", usernames)
user_role = st.session_state.users.loc[st.session_state.users["username"] == selected_user, "role"].values[0]
st.sidebar.success(f"Role: {user_role}")
permissions = role_permissions(user_role)

st.sidebar.header("Integrations")
st.sidebar.checkbox("QuickBooks Connected", value=True, disabled=True)
st.sidebar.checkbox("Xero Connected", value=True, disabled=True)
st.sidebar.checkbox("Stripe Connected", value=True, disabled=True)
st.sidebar.info("No API key required in this demo app.")

tab_dashboard, tab_invoices, tab_reminders, tab_collections, tab_disputes, tab_notes, tab_reports = st.tabs(
    ["Dashboard", "Invoices", "Email Reminders", "Collections", "Disputes", "Customer Notes", "Reports"]
)

# Data prep
inv = st.session_state.invoices.copy()
cust = st.session_state.customers.copy()
df = with_customer_fields(inv, cust)

# -----------------------------
# Dashboard
# -----------------------------
with tab_dashboard:
    st.subheader("Dashboard Analytics")

    total_ar = df["outstanding"].sum()
    overdue_ar = df.loc[df["is_overdue"], "outstanding"].sum()
    open_invoices = (df["outstanding"] > 0).sum()
    high_risk_overdue = df.loc[(df["risk_segment"] == "High") & (df["is_overdue"]), "outstanding"].sum()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Outstanding AR", f"${total_ar:,.2f}")
    c2.metric("Overdue Balance", f"${overdue_ar:,.2f}")
    c3.metric("Open Invoices", int(open_invoices))
    c4.metric("High-Risk Overdue", f"${high_risk_overdue:,.2f}")

    # Aging report view
    aging_df = df.copy()
    aging_df["aging_bucket"] = aging_df["days_overdue"].apply(aging_bucket)
    aging_summary = aging_df.groupby("aging_bucket", as_index=False)["outstanding"].sum()
    bucket_order = ["Current", "1-30", "31-60", "61-90", "90+"]
    aging_summary["aging_bucket"] = pd.Categorical(aging_summary["aging_bucket"], categories=bucket_order, ordered=True)
    aging_summary = aging_summary.sort_values("aging_bucket")

    col_a, col_b = st.columns(2)
    with col_a:
        fig_aging = px.bar(
            aging_summary,
            x="aging_bucket",
            y="outstanding",
            title="Aging Buckets",
            labels={"outstanding": "Outstanding Amount", "aging_bucket": "Bucket"},
        )
        st.plotly_chart(fig_aging, use_container_width=True)

    with col_b:
        risk_summary = df.groupby("risk_segment", as_index=False)["outstanding"].sum()
        fig_risk = px.pie(risk_summary, values="outstanding", names="risk_segment", title="Outstanding by Risk Segment")
        st.plotly_chart(fig_risk, use_container_width=True)

    st.markdown("### Regional Exposure")
    regional = df.groupby("region", as_index=False).agg(outstanding=("outstanding", "sum"), overdue=("is_overdue", "sum"))
    fig_region = px.bar(regional, x="region", y="outstanding", color="overdue", barmode="group", title="Outstanding by Region")
    st.plotly_chart(fig_region, use_container_width=True)

# -----------------------------
# Invoices
# -----------------------------
with tab_invoices:
    st.subheader("Invoice Tracking")
    filter_region = st.selectbox("Filter by Region", ["All"] + sorted(cust["region"].unique().tolist()))
    filter_risk = st.selectbox("Filter by Risk Segment", ["All"] + sorted(cust["risk_segment"].unique().tolist()))
    filter_overdue = st.selectbox("Filter by Status", ["All", "Overdue Only", "Open (Not Overdue)", "Paid/Closed"])

    view_df = df.copy()
    if filter_region != "All":
        view_df = view_df[view_df["region"] == filter_region]
    if filter_risk != "All":
        view_df = view_df[view_df["risk_segment"] == filter_risk]
    if filter_overdue == "Overdue Only":
        view_df = view_df[view_df["is_overdue"]]
    elif filter_overdue == "Open (Not Overdue)":
        view_df = view_df[(view_df["outstanding"] > 0) & (~view_df["is_overdue"])]
    elif filter_overdue == "Paid/Closed":
        view_df = view_df[view_df["outstanding"] <= 0]

    st.dataframe(
        view_df[
            [
                "invoice_id", "name", "region", "risk_segment", "invoice_date", "due_date",
                "amount", "paid_amount", "outstanding", "days_overdue", "status", "dispute_status",
                "promise_date", "promise_amount"
            ]
        ],
        use_container_width=True
    )

    if "edit" in permissions:
        st.markdown("#### Update Payment / Promise to Pay")
        invoice_ids = df["invoice_id"].tolist()
        selected_invoice = st.selectbox("Invoice", invoice_ids, key="inv_update_select")
        row = st.session_state.invoices[st.session_state.invoices["invoice_id"] == selected_invoice].iloc[0]

        col1, col2, col3 = st.columns(3)
        with col1:
            add_payment = st.number_input("Add Payment Amount", min_value=0.0, value=0.0, step=100.0)
        with col2:
            promise_amount = st.number_input("Promise Amount", min_value=0.0, value=float(row["promise_amount"] or 0), step=100.0)
        with col3:
            promise_date = st.date_input("Promise Date", value=(row["promise_date"] if pd.notnull(row["promise_date"]) else date.today()))

        if st.button("Save Invoice Update"):
            idx = st.session_state.invoices.index[st.session_state.invoices["invoice_id"] == selected_invoice][0]
            current_paid = st.session_state.invoices.at[idx, "paid_amount"]
            amount = st.session_state.invoices.at[idx, "amount"]

            st.session_state.invoices.at[idx, "paid_amount"] = float(current_paid) + float(add_payment)
            st.session_state.invoices.at[idx, "promise_amount"] = float(promise_amount) if promise_amount > 0 else None
            st.session_state.invoices.at[idx, "promise_date"] = promise_date if promise_amount > 0 else None

            new_outstanding = st.session_state.invoices.at[idx, "amount"] - st.session_state.invoices.at[idx, "paid_amount"]
            if new_outstanding <= 0:
                st.session_state.invoices.at[idx, "status"] = "Paid"
                st.session_state.invoices.at[idx, "paid_amount"] = amount
            elif st.session_state.invoices.at[idx, "due_date"] < date.today():
                st.session_state.invoices.at[idx, "status"] = "Overdue"
            else:
                st.session_state.invoices.at[idx, "status"] = "Partial" if st.session_state.invoices.at[idx, "paid_amount"] > 0 else "Open"

            st.success("Invoice updated successfully.")

# -----------------------------
# Email Reminders
# -----------------------------
with tab_reminders:
    st.subheader("Automated Email Reminders")
    overdue_df = with_customer_fields(st.session_state.invoices.copy(), st.session_state.customers.copy())
    overdue_df = overdue_df[(overdue_df["is_overdue"]) & (overdue_df["outstanding"] > 0)]

    st.write(f"Overdue invoices requiring attention: **{len(overdue_df)}**")
    st.dataframe(
        overdue_df[["invoice_id", "name", "email", "due_date", "outstanding", "days_overdue", "risk_segment"]],
        use_container_width=True
    )

    reminder_type = st.selectbox("Reminder Template", ["Friendly Reminder", "Second Notice", "Final Notice"])
    if reminder_type == "Friendly Reminder":
        template = "Hello {name}, this is a friendly reminder that invoice {invoice_id} with balance ${amount:,.2f} was due on {due_date}. Please confirm payment date."
    elif reminder_type == "Second Notice":
        template = "Dear {name}, invoice {invoice_id} remains unpaid. Outstanding amount is ${amount:,.2f}, due on {due_date}. Please remit payment or share an expected payment date."
    else:
        template = "Final notice: Invoice {invoice_id} is significantly overdue. Outstanding ${amount:,.2f} (due {due_date}). Please resolve immediately to avoid escalation."

    if "send_reminders" in permissions:
        if st.button("Send Reminders (Simulated)"):
            count = 0
            for _, r in overdue_df.iterrows():
                subject = f"{reminder_type} - {r['invoice_id']}"
                message = template.format(
                    name=r["name"],
                    invoice_id=r["invoice_id"],
                    amount=r["outstanding"],
                    due_date=r["due_date"]
                )
                log_communication(r["invoice_id"], r["customer_id"], subject, message, channel="Email", status="Sent")
                count += 1
            st.success(f"{count} reminder emails sent (simulated).")
    else:
        st.warning("Your role does not allow sending reminders.")

    st.markdown("#### Communication Log")
    st.dataframe(st.session_state.communications.sort_values("timestamp", ascending=False), use_container_width=True)

# -----------------------------
# Collections Workflow
# -----------------------------
with tab_collections:
    st.subheader("Collection Workflow & Promise Tracking")
    st.dataframe(st.session_state.workflows, use_container_width=True)

    if "edit" in permissions:
        st.markdown("#### Update Workflow Stage")
        inv_ids = st.session_state.invoices["invoice_id"].tolist()
        wf_invoice = st.selectbox("Invoice for Workflow", inv_ids)
        wf_stage = st.selectbox("Stage", ["New", "Reminder Sent", "Promise to Pay", "Dispute / Review", "Escalation", "Legal"])
        wf_owner = st.text_input("Owner", value=selected_user)
        wf_next = st.date_input("Next Action Date", value=date.today() + timedelta(days=2))
        wf_note = st.text_area("Workflow Note", value="")

        if st.button("Add / Update Workflow"):
            existing = st.session_state.workflows["invoice_id"] == wf_invoice
            row = {
                "invoice_id": wf_invoice,
                "stage": wf_stage,
                "owner": wf_owner,
                "next_action_date": wf_next,
                "notes": wf_note
            }
            if existing.any():
                idx = st.session_state.workflows.index[existing][0]
                for k, v in row.items():
                    st.session_state.workflows.at[idx, k] = v
            else:
                st.session_state.workflows = pd.concat([st.session_state.workflows, pd.DataFrame([row])], ignore_index=True)
            st.success("Workflow saved.")

# -----------------------------
# Disputes
# -----------------------------
with tab_disputes:
    st.subheader("Dispute Tracking")
    st.dataframe(st.session_state.disputes, use_container_width=True)

    if "edit" in permissions:
        st.markdown("#### Log / Update Dispute")
        disp_invoice = st.selectbox("Invoice", st.session_state.invoices["invoice_id"].tolist(), key="disp_invoice")
        invoice_row = st.session_state.invoices[st.session_state.invoices["invoice_id"] == disp_invoice].iloc[0]
        disp_customer = invoice_row["customer_id"]

        disp_reason = st.text_input("Dispute Reason")
        disp_status = st.selectbox("Status", ["Open", "Under Review", "Resolved", "Rejected"])
        disp_resolution = st.text_area("Resolution Notes")

        if st.button("Save Dispute"):
            if disp_reason.strip() == "":
                st.error("Please enter a dispute reason.")
            else:
                dispute_id = f"DSP-{len(st.session_state.disputes) + 1:03d}"
                row = {
                    "dispute_id": dispute_id,
                    "invoice_id": disp_invoice,
                    "customer_id": disp_customer,
                    "reason": disp_reason,
                    "status": disp_status,
                    "opened_date": date.today(),
                    "resolution_notes": disp_resolution
                }
                st.session_state.disputes = pd.concat([st.session_state.disputes, pd.DataFrame([row])], ignore_index=True)

                idx = st.session_state.invoices.index[st.session_state.invoices["invoice_id"] == disp_invoice][0]
                st.session_state.invoices.at[idx, "dispute_status"] = disp_status if disp_status != "Resolved" else "None"
                st.success("Dispute recorded.")

# -----------------------------
# Customer Notes
# -----------------------------
with tab_notes:
    st.subheader("Customer Notes")
    note_customer = st.selectbox(
        "Customer",
        st.session_state.customers["customer_id"].tolist(),
        format_func=lambda c: f"{c} - {st.session_state.customers.loc[st.session_state.customers['customer_id'] == c, 'name'].values[0]}"
    )
    note_text = st.text_area("Add Note")

    if "edit" in permissions:
        if st.button("Save Note"):
            if note_text.strip():
                row = {
                    "timestamp": datetime.now(),
                    "customer_id": note_customer,
                    "author": selected_user,
                    "note": note_text.strip()
                }
                st.session_state.customer_notes = pd.concat([st.session_state.customer_notes, pd.DataFrame([row])], ignore_index=True)
                st.success("Note added.")
            else:
                st.error("Note cannot be empty.")
    else:
        st.info("You have view-only access.")

    notes_view = st.session_state.customer_notes.copy()
    notes_view = notes_view[notes_view["customer_id"] == note_customer] if len(notes_view) else notes_view
    st.dataframe(notes_view.sort_values("timestamp", ascending=False), use_container_width=True)

# -----------------------------
# Reports
# -----------------------------
with tab_reports:
    st.subheader("Downloadable Finance Reports")

    report_df = with_customer_fields(st.session_state.invoices.copy(), st.session_state.customers.copy())
    report_df["aging_bucket"] = report_df["days_overdue"].apply(aging_bucket)

    st.markdown("#### Available Reports")
    r1, r2, r3 = st.columns(3)

    with r1:
        st.write("**1) Detailed AR Ledger**")
        to_csv_download(
            report_df[
                ["invoice_id", "customer_id", "name", "region", "risk_segment", "invoice_date", "due_date", "amount", "paid_amount", "outstanding", "status", "dispute_status", "promise_date", "promise_amount"]
            ],
            "ar_ledger.csv"
        )

    with r2:
        st.write("**2) Aging Summary**")
        aging_export = report_df.groupby("aging_bucket", as_index=False)["outstanding"].sum()
        to_csv_download(aging_export, "aging_summary.csv")

    with r3:
        st.write("**3) Customer Risk Exposure**")
        risk_export = report_df.groupby(["customer_id", "name", "risk_segment"], as_index=False)["outstanding"].sum()
        to_csv_download(risk_export, "risk_exposure.csv")

    st.markdown("#### Integration Export Notes")
    st.info(
        "QuickBooks/Xero/Stripe integration points are represented in this demo.\n"
        "In production, map invoice/customer/payment objects to each provider's API schema and implement sync jobs."
    )

st.markdown("---")
st.caption("Demo system for AR automation: invoice tracking, reminders, collections workflows, disputes, notes, risk segmentation, analytics, and reporting.")