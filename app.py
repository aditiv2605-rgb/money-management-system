import streamlit as st
import pandas as pd
import calendar
import io
import re
from datetime import date, datetime, timedelta
from collections import Counter

try:
    from supabase import create_client
except Exception:
    create_client = None

# ============================================================
# MONEY MANAGER - Streamlit + Supabase
# Existing transaction table remains compatible:
# money_transactions(id, transaction_type, category, amount,
#                    transaction_date, note)
# ============================================================

st.set_page_config(
    page_title="My Finance | Money Manager",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -------------------- DESIGN --------------------
st.markdown("""
<style>
.stApp { background: #F5F7FB; color: #263238; }
[data-testid="stSidebar"] { background: #EAF0FA; }
.block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
[data-testid="stMetric"] {
    background: white; padding: 18px; border-radius: 14px;
    border: 1px solid #E2E8F0; box-shadow: 0 2px 8px rgba(25,45,75,.04);
}
h1,h2,h3 { color: #243B65; }
.stButton button, .stDownloadButton button {
    border-radius: 9px; font-weight: 600;
}
div[data-testid="stForm"] {
    background: white; padding: 18px; border-radius: 12px;
    border: 1px solid #E2E8F0;
}
.small-muted { color: #64748B; font-size: .88rem; }
/* Fix sidebar text visibility */
[data-testid="stSidebar"] {
    background: #EAF0FA !important;
}

[data-testid="stSidebar"] * {
    color: #263238 !important;
    opacity: 1 !important;
    visibility: visible !important;
}

[data-testid="stSidebar"] label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span {
    color: #263238 !important;
    opacity: 1 !important;
}

/* Dashboard colour-cycle effect */
@keyframes dashboardColourCycle {
    0%   { background-position: 0% 50%; }
    50%  { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}
.dashboard-hero {
    padding: 22px 26px;
    margin: 8px 0 22px 0;
    border-radius: 18px;
    color: #ffffff !important;
    background: linear-gradient(120deg, #4361ee, #7209b7, #f72585, #4cc9f0, #4361ee);
    background-size: 300% 300%;
    animation: dashboardColourCycle 14s ease infinite;
    box-shadow: 0 8px 24px rgba(67, 97, 238, .18);
}
.dashboard-hero h2, .dashboard-hero p {
    color: #ffffff !important;
    margin: 0;
}
.dashboard-hero p { opacity: .92; margin-top: 5px; }
[data-testid="stMetric"] {
    background: linear-gradient(135deg, #ffffff, #edf4ff, #f9edff, #ffffff);
    background-size: 250% 250%;
    animation: dashboardColourCycle 18s ease infinite;
    transition: transform .2s ease, box-shadow .2s ease;
}
[data-testid="stMetric"]:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 20px rgba(67, 97, 238, .13);
}
/* Solid colourful dashboard cards */
div[data-testid="stMetric"] {
    background: linear-gradient(135deg, #fff0f5, #e6f0ff) !important;
    border: 1px solid #d6c5ff !important;
    border-radius: 16px !important;
    padding: 20px !important;
    opacity: 1 !important;
    box-shadow: 0 4px 12px rgba(50, 80, 150, 0.12) !important;
}

div[data-testid="stMetric"] label,
div[data-testid="stMetric"] [data-testid="stMetricValue"],
div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
    color: #243b63 !important;
    opacity: 1 !important;
}

div[data-testid="stPlotlyChart"] {
    background: #ffffff !important;
    border-radius: 16px !important;
    padding: 12px !important;
    opacity: 1 !important;
}
st.markdown("""
<style>

# YOUR EXISTING CSS — KEEP IT

# NEW CSS — PASTE HERE
.stApp label,
.stApp [data-testid="stWidgetLabel"] p {
    color: #202938 !important;
    opacity: 1 !important;
    font-weight: 600 !important;
}

.stApp button[kind="primary"] {
    background-color: #2563EB !important;
    color: white !important;
    opacity: 1 !important;
}

.stApp button[kind="primary"] p {
    color: white !important;
}
/* Make form labels visible */
.stApp [data-testid="stWidgetLabel"],
.stApp [data-testid="stWidgetLabel"] p {
    color: #202938 !important;
    opacity: 1 !important;
    font-weight: 700 !important;
}

/* Make buttons visible */
.stApp button {
    color: #ffffff !important;
    opacity: 1 !important;
}
</style>
""", unsafe_allow_html=True)
</style>
""", unsafe_allow_html=True)

# -------------------- SETTINGS --------------------
INCOME_CATEGORIES = [
    "Salary", "Pocket Money", "Freelancing", "Business",
    "Investment", "Gift", "Other Income"
]
EXPENSE_CATEGORIES = [
    "Food", "Groceries", "Transport", "Shopping", "Education",
    "Bills", "Rent", "Entertainment", "Healthcare", "Travel",
    "Personal Care", "Subscriptions", "Other Expense"
]
ALL_CATEGORIES = INCOME_CATEGORIES + EXPENSE_CATEGORIES

def get_secret(*keys, default=None):
    for key in keys:
        try:
            value = st.secrets
            for part in key.split("."):
                value = value[part]
            if value:
                return str(value)
        except Exception:
            pass
    return default

@st.cache_resource
def connect_supabase():
    url = get_secret("SUPABASE_URL", "supabase.url")
    key = get_secret("SUPABASE_KEY", "supabase.key", "SUPABASE_ANON_KEY")
    if not url or not key:
        return None, "Supabase credentials are missing."
    if create_client is None:
        return None, "The supabase package is not installed."
    try:
        return create_client(url, key), None
    except Exception as exc:
        return None, f"Could not connect to Supabase: {exc}"

supabase, connection_error = connect_supabase()

def money(value):
    try:
        return f"₹{float(value):,.2f}"
    except Exception:
        return "₹0.00"

def safe_date(value):
    try:
        return pd.to_datetime(value).date()
    except Exception:
        return date.today()

def fetch_table(table, order_col=None, descending=True):
    try:
        q = supabase.table(table).select("*")
        if order_col:
            q = q.order(order_col, desc=descending)
        result = q.execute()
        return pd.DataFrame(result.data or [])
    except Exception:
        return pd.DataFrame()

def insert_row(table, row):
    return supabase.table(table).insert(row).execute()

def update_row(table, row_id, values):
    return supabase.table(table).update(values).eq("id", row_id).execute()

def delete_row(table, row_id):
    return supabase.table(table).delete().eq("id", row_id).execute()

def load_transactions():
    try:
        result = (supabase.table("money_transactions")
                  .select("*")
                  .order("transaction_date", desc=True)
                  .order("id", desc=True)
                  .execute())
        df = pd.DataFrame(result.data or [])
        if df.empty:
            return pd.DataFrame(columns=[
                "id", "transaction_type", "category", "amount",
                "transaction_date", "note"
            ])
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0)
        df["transaction_date"] = pd.to_datetime(
            df["transaction_date"], errors="coerce"
        ).dt.date
        return df
    except Exception as exc:
        st.error(f"Could not load transactions: {exc}")
        return pd.DataFrame(columns=[
            "id", "transaction_type", "category", "amount",
            "transaction_date", "note"
        ])

def add_transaction(txn_type, category, amount, txn_date, note):
    payload = {
        "transaction_type": txn_type,
        "category": category,
        "amount": float(amount),
        "transaction_date": txn_date.isoformat(),
        "note": note or ""
    }
    supabase.table("money_transactions").insert(payload).execute()

def delete_transaction(txn_id):
    supabase.table("money_transactions").delete().eq("id", txn_id).execute()

def edit_transaction(txn_id, txn_type, category, amount, txn_date, note):
    payload = {
        "transaction_type": txn_type,
        "category": category,
        "amount": float(amount),
        "transaction_date": txn_date.isoformat(),
        "note": note or ""
    }
    supabase.table("money_transactions").update(payload).eq("id", txn_id).execute()

def ensure_data_access():
    if supabase is None:
        st.error(connection_error)
        st.info("Add SUPABASE_URL and SUPABASE_KEY to .streamlit/secrets.toml, then restart Streamlit.")
        st.stop()

ensure_data_access()


# -------------------- DATA --------------------
df = load_transactions()
today = date.today()
current_month = today.month
current_year = today.year

if not df.empty:
    df["month"] = pd.to_datetime(df["transaction_date"]).dt.month
    df["year"] = pd.to_datetime(df["transaction_date"]).dt.year
    df["month_label"] = pd.to_datetime(df["transaction_date"]).dt.strftime("%b %Y")

def totals(data):
    if data.empty:
        return 0.0, 0.0
    inc = data.loc[data.transaction_type == "Income", "amount"].sum()
    exp = data.loc[data.transaction_type == "Expense", "amount"].sum()
    return float(inc), float(exp)

def current_month_df():
    if df.empty:
        return df.copy()
    return df[(df["month"] == current_month) & (df["year"] == current_year)].copy()

month_df = current_month_df()
total_income, total_expense = totals(df)
balance = total_income - total_expense
month_income, month_expense = totals(month_df)

# -------------------- NAVIGATION --------------------
st.sidebar.title("💰 My Finance")
st.sidebar.caption("Personal Money Management System")
pages = [
    "Dashboard", "Add Transaction", "Transaction History",
    "Budgets", "Savings Goals", "Analytics & Insights",
    "Recurring Payments", "No-Spend Challenge",
    "Group Expense Split", "Reminders & Tips",
    "Calculators", "Settings"
]
page = st.sidebar.radio("Navigation", pages)
st.sidebar.markdown("---")
st.sidebar.metric("Overall Balance", money(balance))
st.sidebar.caption(f"Today: {today.strftime('%d %B %Y')}")


# -------------------- DASHBOARD --------------------
if page == "Dashboard":
    st.markdown("""
    <div class="dashboard-hero">
        <h2>👋 Welcome to My Finance</h2>
        <p>Your money, organised in one place. Watch your dashboard colours gently cycle.</p>
    </div>
    """, unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Income", money(total_income))
    c2.metric("Total Expenses", money(total_expense))
    c3.metric("Available Balance", money(balance))
    c4.metric("This Month's Spending", money(month_expense))

    st.subheader("📅 Monthly Overview")
    m1, m2, m3 = st.columns(3)
    m1.metric("Monthly Income", money(month_income))
    m2.metric("Monthly Expenses", money(month_expense))
    m3.metric("Monthly Savings", money(month_income - month_expense))

    left, right = st.columns(2)
    with left:
        st.subheader("Expense Breakdown")
        expenses = df[df.transaction_type == "Expense"] if not df.empty else df
        if not expenses.empty:
            cat = expenses.groupby("category")["amount"].sum().sort_values(ascending=False)
            st.bar_chart(cat)
        else:
            st.info("Add expenses to see your category breakdown.")
    with right:
        st.subheader("Income Breakdown")
        incomes = df[df.transaction_type == "Income"] if not df.empty else df
        if not incomes.empty:
            cat = incomes.groupby("category")["amount"].sum().sort_values(ascending=False)
            st.bar_chart(cat)
        else:
            st.info("Add income to see your income breakdown.")

    st.subheader("📌 Recent Transactions")
    if not df.empty:
        st.dataframe(df[["transaction_date", "transaction_type", "category", "amount", "note"]].head(8),
                     use_container_width=True, hide_index=True)
    else:
        st.info("No transactions yet. Add your first transaction.")

    # Financial health score: simple transparent rule-based estimate
    savings_rate = (month_income - month_expense) / month_income if month_income > 0 else 0
    score = 50
    if month_income > 0:
        score += max(-20, min(25, int(savings_rate * 50)))
    if month_expense <= month_income:
        score += 15
    score = max(0, min(100, score))
    st.subheader("💚 Financial Health Score")
    st.progress(score / 100)
    st.metric("Your score", f"{score}/100")
    if score >= 80:
        st.success("Excellent! You're maintaining a healthy balance.")
    elif score >= 60:
        st.info("Good progress. Try increasing your monthly savings.")
    else:
        st.warning("Review spending and set a realistic monthly budget.")

# -------------------- ADD TRANSACTION --------------------
elif page == "Add Transaction":
    st.title("➕ Add New Transaction")
    st.caption("Record income or expenses.")
    with st.form("add_transaction_form", clear_on_submit=True):
        txn_type = st.selectbox("Transaction Type", ["Expense", "Income"])
        categories = INCOME_CATEGORIES if txn_type == "Income" else EXPENSE_CATEGORIES
        category = st.selectbox("Category", categories)
        amount = st.number_input("Amount (₹)", min_value=0.01, value=100.0, step=50.0)
        txn_date = st.date_input("Transaction Date", value=today)
        note = st.text_input("Description / Note", placeholder="Enter transaction details")
        submitted = st.form_submit_button("Save Transaction", use_container_width=True)
    if submitted:
        try:
            add_transaction(txn_type, category, amount, txn_date, note)
            st.success("Transaction saved successfully!")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not save transaction: {exc}")

    st.markdown("---")
    st.subheader("🧾 Receipt Scanning (OCR)")
    receipt = st.file_uploader("Upload a receipt image", type=["png", "jpg", "jpeg"])
    if receipt:
        st.image(receipt, caption="Uploaded receipt", width=350)
        if st.button("Read receipt text"):
            try:
                import pytesseract
                from PIL import Image
                img = Image.open(receipt)
                extracted = pytesseract.image_to_string(img)
                st.text_area("Extracted text (check before using)", extracted, height=180)
                amounts = re.findall(r"(?:₹|Rs\.?|INR)?\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", extracted)
                if amounts:
                    st.info("Possible amounts found: " + ", ".join(amounts[:8]))
            except Exception as exc:
                st.warning("OCR is optional. Install Tesseract OCR and pytesseract to use this feature.")
                st.caption(str(exc))

    st.subheader("🎙️ Voice Expense Entry")
    st.caption("Record audio here. Voice-to-text needs the optional SpeechRecognition and audio conversion setup.")
    audio = st.audio_input("Record an expense description")
    if audio is not None:
        st.audio(audio)
        st.info("Audio captured. For automatic transcription, install and configure SpeechRecognition + PyAudio/FFmpeg. You can still enter the recognised text in the form above.")

# -------------------- TRANSACTION HISTORY --------------------
elif page == "Transaction History":
    st.title("📜 Transaction History")
    st.caption("View, filter, edit and delete your transactions.")
    if df.empty:
        st.info("No transactions available yet.")
    else:
        f1, f2 = st.columns(2)
        with f1:
            filter_type = st.selectbox("Filter Transactions", ["All", "Income", "Expense"])
        with f2:
            category_filter = st.selectbox("Category", ["All"] + sorted(df.category.dropna().unique().tolist()))
        filtered = df.copy()
        if filter_type != "All":
            filtered = filtered[filtered.transaction_type == filter_type]
        if category_filter != "All":
            filtered = filtered[filtered.category == category_filter]
        st.dataframe(filtered[["id", "transaction_date", "transaction_type", "category", "amount", "note"]],
                     use_container_width=True, hide_index=True)
        csv_bytes = filtered.drop(columns=["month", "year", "month_label"], errors="ignore").to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download transactions as CSV", csv_bytes,
                           "money_transactions.csv", "text/csv", use_container_width=True)

        st.markdown("---")
        st.subheader("Edit or Delete a Transaction")
        options = {
            f"ID {row.id} | {row.transaction_type} | {row.category} | {money(row.amount)} | {row.transaction_date}":
            row for row in filtered.itertuples()
        }
        if options:
            selected_label = st.selectbox("Select transaction", list(options.keys()))
            selected = options[selected_label]
            with st.form("edit_transaction_form"):
                etype = st.selectbox("Type", ["Income", "Expense"],
                                     index=0 if selected.transaction_type == "Income" else 1)
                ecats = INCOME_CATEGORIES if etype == "Income" else EXPENSE_CATEGORIES
                default_cat = selected.category if selected.category in ecats else ecats[0]
                ecat = st.selectbox("Category", ecats, index=ecats.index(default_cat))
                eamount = st.number_input("Amount (₹)", min_value=0.01,
                                          value=max(0.01, float(selected.amount)), step=50.0)
                edate = st.date_input("Date", value=safe_date(selected.transaction_date))
                enote = st.text_input("Note", value=str(selected.note or ""))
                save_edit = st.form_submit_button("Save Changes")
            if save_edit:
                try:
                    edit_transaction(selected.id, etype, ecat, eamount, edate, enote)
                    st.success("Transaction updated.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Update failed: {exc}")
            confirm_delete = st.checkbox("I understand this permanently deletes the selected transaction.")
            if st.button("🗑️ Delete Selected Transaction", type="primary", disabled=not confirm_delete):
                try:
                    delete_transaction(selected.id)
                    st.success("Transaction deleted.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Delete failed: {exc}")

# -------------------- BUDGETS --------------------
elif page == "Budgets":
    st.title("🎯 Monthly Budgets")
    st.caption("Set spending limits by category and monitor alerts.")
    budgets = fetch_table("money_budgets")
    with st.form("budget_form"):
        bcat = st.selectbox("Expense category", EXPENSE_CATEGORIES)
        blimit = st.number_input("Monthly limit (₹)", min_value=1.0, value=3000.0, step=250.0)
        bmonth = st.date_input("Month", value=today.replace(day=1))
        save_budget = st.form_submit_button("Save / Update Budget")
    if save_budget:
        try:
            existing = budgets[(budgets.category == bcat) &
                               (budgets.month == bmonth.strftime("%Y-%m"))] if not budgets.empty else pd.DataFrame()
            payload = {"category": bcat, "monthly_limit": float(blimit),
                       "month": bmonth.strftime("%Y-%m")}
            if not existing.empty:
                update_row("money_budgets", int(existing.iloc[0]["id"]), payload)
            else:
                insert_row("money_budgets", payload)
            st.success("Budget saved.")
            st.rerun()
        except Exception as exc:
            st.error(f"Budget save failed. Check the SQL setup: {exc}")

    if not budgets.empty:
        st.subheader("Budget status")
        for row in budgets.itertuples():
            spent = 0.0
            if not df.empty:
                spent = df[(df.transaction_type == "Expense") &
                           (df.category == row.category) &
                           (pd.to_datetime(df.transaction_date).dt.strftime("%Y-%m") == row.month)]["amount"].sum()
            limit = float(row.monthly_limit)
            pct = min(1.0, spent / limit) if limit else 0
            st.write(f"**{row.category} — {row.month}**: {money(spent)} / {money(limit)}")
            st.progress(pct)
            if spent > limit:
                st.error(f"Budget exceeded by {money(spent-limit)}")
            elif pct >= .8:
                st.warning("You have used 80% or more of this budget.")
            else:
                st.success("Within budget.")

# -------------------- SAVINGS GOALS --------------------
elif page == "Savings Goals":
    st.title("🏆 Savings Goals")
    with st.form("goal_form"):
        gname = st.text_input("Goal name", placeholder="Example: New laptop")
        target = st.number_input("Target amount (₹)", min_value=1.0, value=10000.0, step=500.0)
        saved = st.number_input("Already saved (₹)", min_value=0.0, value=0.0, step=250.0)
        deadline = st.date_input("Target date", value=today + timedelta(days=90))
        save_goal = st.form_submit_button("Add Savings Goal")
    if save_goal:
        try:
            insert_row("money_goals", {"goal_name": gname, "target_amount": float(target),
                                       "saved_amount": float(saved), "target_date": deadline.isoformat()})
            st.success("Goal added.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not add goal: {exc}")
    goals = fetch_table("money_goals")
    if not goals.empty:
        for row in goals.itertuples():
            st.markdown(f"**{row.goal_name}**")
            pct = min(1.0, float(row.saved_amount) / float(row.target_amount)) if row.target_amount else 0
            st.progress(pct)
            st.write(f"{money(row.saved_amount)} saved of {money(row.target_amount)} · Target: {row.target_date}")
            with st.form(f"goal_update_{row.id}"):
                new_saved = st.number_input("Update saved amount (₹)", min_value=0.0,
                                            value=float(row.saved_amount), key=f"saved_{row.id}")
                update_goal_btn = st.form_submit_button("Update progress")
            if update_goal_btn:
                try:
                    update_row("money_goals", row.id, {"saved_amount": float(new_saved)})
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

# -------------------- ANALYTICS & INSIGHTS --------------------
elif page == "Analytics & Insights":
    st.title("📊 Analytics & Spending Insights")
    if df.empty:
        st.info("Add transactions to unlock analytics.")
    else:
        expenses = df[df.transaction_type == "Expense"].copy()
        incomes = df[df.transaction_type == "Income"].copy()
        if not expenses.empty:
            expenses["month"] = pd.to_datetime(expenses.transaction_date).dt.to_period("M").astype(str)
            monthly = expenses.groupby("month")["amount"].sum()
            st.subheader("Monthly expense trend")
            st.line_chart(monthly)
            st.subheader("Spending by category")
            st.bar_chart(expenses.groupby("category")["amount"].sum().sort_values(ascending=False))
            st.subheader("Money Leakage Detector")
            avg = expenses.groupby("category")["amount"].mean().sort_values(ascending=False)
            top = expenses.groupby("category")["amount"].sum().sort_values(ascending=False)
            if not top.empty:
                topcat = top.index[0]
                st.warning(f"Your highest-spending category is **{topcat}** at {money(top.iloc[0])}. Review whether some spending can be reduced.")
            st.subheader("Spending Behaviour Analysis")
            if len(monthly) >= 2:
                change = monthly.iloc[-1] - monthly.iloc[-2]
                if change > 0:
                    st.warning(f"Your latest recorded month is {money(change)} higher than the previous month.")
                else:
                    st.success(f"Your latest recorded month is {money(abs(change))} lower than the previous month.")
            else:
                st.info("Add another month of transactions to compare spending behaviour.")
            st.subheader("End-of-Month Expense Prediction")
            current_days = today.day
            days_in_month = calendar.monthrange(today.year, today.month)[1]
            if month_expense > 0:
                projected = month_expense / max(1, current_days) * days_in_month
                st.metric("Estimated total spending this month", money(projected))
                st.caption("Simple run-rate estimate based on spending recorded so far; not a guaranteed forecast.")
        else:
            st.info("No expense transactions available yet.")
        if not incomes.empty:
            st.subheader("Income by category")
            st.bar_chart(incomes.groupby("category")["amount"].sum())

# -------------------- RECURRING PAYMENTS --------------------
elif page == "Recurring Payments":
    st.title("🔁 Recurring Payments")
    with st.form("recurring_form"):
        rname = st.text_input("Payment / subscription name", placeholder="Internet, Netflix, rent...")
        ramount = st.number_input("Amount (₹)", min_value=0.01, value=499.0, step=50.0)
        rcategory = st.selectbox("Category", ["Subscriptions", "Bills", "Rent", "Other Expense"])
        rfrequency = st.selectbox("Frequency", ["Weekly", "Monthly", "Yearly"])
        rnext = st.date_input("Next payment date", value=today + timedelta(days=30))
        rsave = st.form_submit_button("Add recurring payment")
    if rsave:
        try:
            insert_row("money_recurring", {"payment_name": rname, "amount": float(ramount),
                                           "category": rcategory, "frequency": rfrequency,
                                           "next_payment": rnext.isoformat(), "active": True})
            st.success("Recurring payment saved.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not save recurring payment: {exc}")
    recurring = fetch_table("money_recurring", "next_payment", True)
    if not recurring.empty:
        st.dataframe(recurring, use_container_width=True, hide_index=True)
        for row in recurring.itertuples():
            if str(row.next_payment)[:10] <= (today + timedelta(days=7)).isoformat() and row.active:
                st.warning(f"Upcoming: {row.payment_name} — {money(row.amount)} on {row.next_payment}")

# -------------------- NO-SPEND CHALLENGE --------------------
elif page == "No-Spend Challenge":
    st.title("🚫 No-Spend Challenge")
    st.write("Choose a period and try to avoid non-essential expenses.")
    with st.form("challenge_form"):
        start = st.date_input("Start date", value=today)
        days = st.selectbox("Challenge duration", [3, 7, 14, 30], index=1)
        cnote = st.text_input("Personal challenge", value="Avoid unnecessary spending")
        csave = st.form_submit_button("Start challenge")
    if csave:
        try:
            insert_row("money_challenges", {"start_date": start.isoformat(), "duration_days": int(days),
                                            "description": cnote, "active": True})
            st.success("Challenge started!")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not save challenge: {exc}")
    challenges = fetch_table("money_challenges", "id", False)
    if not challenges.empty:
        for row in challenges.itertuples():
            end_date = safe_date(row.start_date) + timedelta(days=int(row.duration_days))
            st.info(f"**{row.description}** · {row.start_date} to {end_date} · " +
                    ("Active" if today <= end_date else "Completed"))

# -------------------- GROUP EXPENSE SPLIT --------------------
elif page == "Group Expense Split":
    st.title("👥 Group Expense Split")
    st.caption("Record a shared expense and calculate an equal split.")
    with st.form("group_expense_form"):
        description = st.text_input("Expense description", placeholder="Dinner, trip, groceries...")
        total = st.number_input("Total amount (₹)", min_value=0.01, value=1000.0, step=100.0)
        people_text = st.text_input("People (comma-separated)", placeholder="Aditi, Rahul, Priya")
        paid_by = st.text_input("Paid by")
        group_save = st.form_submit_button("Save group expense")
    if group_save:
        people = [p.strip() for p in people_text.split(",") if p.strip()]
        if len(people) < 2:
            st.error("Enter at least two people.")
        else:
            try:
                insert_row("money_group_expenses", {
                    "description": description, "total_amount": float(total),
                    "people": people, "paid_by": paid_by,
                    "per_person": float(total) / len(people),
                    "created_at": datetime.now().isoformat()
                })
                st.success(f"Saved. Each person's share is {money(float(total)/len(people))}.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save group expense: {exc}")
    groups = fetch_table("money_group_expenses", "id", True)
    if not groups.empty:
        st.dataframe(groups, use_container_width=True, hide_index=True)

# -------------------- REMINDERS & TIPS --------------------
elif page == "Reminders & Tips":
    st.title("🔔 Bill Reminders & Financial Tips")
    with st.form("reminder_form"):
        bill = st.text_input("Bill / reminder name")
        bill_amount = st.number_input("Expected amount (₹)", min_value=0.0, value=0.0)
        due = st.date_input("Due date", value=today + timedelta(days=7))
        reminder_save = st.form_submit_button("Save reminder")
    if reminder_save:
        try:
            insert_row("money_reminders", {"title": bill, "amount": float(bill_amount),
                                           "due_date": due.isoformat(), "completed": False})
            st.success("Reminder saved.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not save reminder: {exc}")
    reminders = fetch_table("money_reminders", "due_date", True)
    if not reminders.empty:
        for row in reminders.itertuples():
            due_date = safe_date(row.due_date)
            if not row.completed:
                if due_date < today:
                    st.error(f"Overdue: {row.title} — {money(row.amount)} · {due_date}")
                elif due_date <= today + timedelta(days=7):
                    st.warning(f"Due soon: {row.title} — {money(row.amount)} · {due_date}")
                else:
                    st.info(f"{row.title} — {money(row.amount)} · {due_date}")
                if st.button(f"Mark completed: {row.title}", key=f"rem_{row.id}"):
                    try:
                        update_row("money_reminders", row.id, {"completed": True})
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
    st.markdown("---")
    st.subheader("💡 Financial Literacy Tips")
    tips = [
        "Track every expense, even small purchases.",
        "Try to save a fixed amount as soon as you receive income.",
        "Build an emergency fund for essential expenses.",
        "Review subscriptions and cancel services you no longer use.",
        "Compare planned spending with actual spending every week.",
        "Avoid borrowing for non-essential purchases.",
        "Set clear, measurable savings goals."
    ]
    for tip in tips:
        st.markdown(f"- {tip}")

# -------------------- CALCULATORS --------------------
elif page == "Calculators":
    st.title("🧮 Financial Calculators")
    st.subheader("Emergency Fund Calculator")
    monthly_essentials = st.number_input("Essential monthly expenses (₹)", min_value=0.0, value=15000.0, step=500.0)
    months = st.slider("Months of emergency cover", 1, 12, 6)
    emergency_target = monthly_essentials * months
    st.metric("Recommended emergency fund", money(emergency_target))
    st.caption("Calculation = essential monthly expenses × selected months.")
    st.markdown("---")
    st.subheader("Savings Goal Calculator")
    goal_target = st.number_input("Your savings target (₹)", min_value=1.0, value=50000.0, step=1000.0)
    goal_current = st.number_input("Amount already saved (₹)", min_value=0.0, value=5000.0, step=500.0)
    remaining = max(0, goal_target - goal_current)
    months_to_save = st.slider("Months to reach goal", 1, 36, 6)
    st.metric("Amount to save each month", money(remaining / months_to_save))
    st.markdown("---")
    st.subheader("Budget affordability")
    monthly_income_input = st.number_input("Expected monthly income (₹)", min_value=0.0, value=30000.0, step=1000.0)
    desired_saving = st.number_input("Desired monthly savings (₹)", min_value=0.0, value=5000.0, step=500.0)
    st.metric("Maximum suggested spending", money(max(0, monthly_income_input - desired_saving)))

# -------------------- SETTINGS --------------------
elif page == "Settings":
    st.title("⚙️ Settings")
    st.subheader("Application information")
    st.write("**Application:** My Finance – Money Management System")
    st.write("**Database:** Supabase online database")
    st.write("**Currency:** Indian Rupee (₹)")
    st.markdown("**Shared access:** Public — no login or password required.")
    st.subheader("Data export")
    if not df.empty:
        export_df = df.drop(columns=["month", "year", "month_label"], errors="ignore")
        st.download_button("Download full transaction backup",
                           export_df.to_csv(index=False).encode("utf-8"),
                           "money_manager_backup.csv", "text/csv")
    st.warning("Do not share your Supabase service-role key or secrets.toml file. Use the anon/public key with appropriate Row Level Security policies.")

st.sidebar.markdown("---")
st.sidebar.caption("My Finance · Track wisely. Save consistently.")
