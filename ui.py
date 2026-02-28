import logging
from datetime import date

import pandas as pd
import streamlit as st

import services


logger = logging.getLogger(__name__)


def render_auth():
    st.subheader("Giris / Kayit")
    tab_login, tab_register = st.tabs(["Giris", "Kayit Ol"])

    with tab_login:
        login_user = st.text_input("Kullanici Adi", key="login_user")
        login_pass = st.text_input("Sifre", type="password", key="login_pass")
        if st.button("Giris Yap", type="primary", use_container_width=True):
            user = services.authenticate_user(login_user, login_pass)
            if user:
                st.session_state["user"] = user
                st.rerun()
            st.error("Kullanici adi veya sifre hatali.")

    with tab_register:
        reg_user = st.text_input("Yeni Kullanici Adi", key="reg_user")
        reg_pass = st.text_input("Yeni Sifre", type="password", key="reg_pass")
        if st.button("Kayit Ol", use_container_width=True):
            ok, msg = services.register_user(reg_user, reg_pass)
            if ok:
                st.success(msg)
            else:
                st.warning(msg)


def render_app():
    st.set_page_config(page_title="Kisisel Finans Pro", page_icon="💼", layout="wide")
    st.title("Kisisel Finans Yonetimi - Pro")
    st.caption("Login, butce, tekrarlayan islemler, tasarruf hedefi, PDF/CSV raporlama")

    if "user" not in st.session_state:
        render_auth()
        return

    user = st.session_state["user"]
    user_id = user["id"]
    today = date.today()

    try:
        auto_count = services.process_recurring_transactions(user_id, today)
        all_df = services.fetch_user_transactions(user_id)
    except Exception as exc:
        logger.exception("Startup data load failed: %s", exc)
        st.error("Veriler yuklenirken hata olustu.")
        return

    if auto_count > 0:
        st.success(f"Bu ay icin {auto_count} otomatik tekrarlayan islem olusturuldu.")

    with st.sidebar:
        st.header("Hesap")
        st.write(f"Aktif kullanici: `{user['username']}`")
        if st.button("Cikis", use_container_width=True):
            st.session_state.pop("user", None)
            st.rerun()

        st.divider()
        st.header("Yeni Islem")
        trans_date = st.date_input("Tarih", value=today)
        trans_type = st.selectbox("Tur", ["Gelir", "Gider"])
        category = st.selectbox("Kategori", services.DEFAULT_CATEGORIES[trans_type])
        amount = st.number_input("Tutar", min_value=0.0, step=50.0, format="%.2f")
        note = st.text_input("Not")

        if st.button("Islemi Kaydet", type="primary", use_container_width=True):
            try:
                if amount <= 0:
                    st.warning("Tutar 0'dan buyuk olmali.")
                else:
                    services.add_transaction(user_id, str(trans_date), trans_type, category, float(amount), note.strip())
                    st.success("Islem eklendi.")
                    st.rerun()
            except Exception as exc:
                logger.exception("Add transaction failed: %s", exc)
                st.error("Islem kaydedilemedi.")

        st.divider()
        st.header("Butce Ekle / Guncelle")
        budget_month_text = st.text_input("Ay (YYYY-MM)", value=today.strftime("%Y-%m"))
        budget_category = st.selectbox("Butce Kategorisi", services.DEFAULT_CATEGORIES["Gider"])
        budget_limit = st.number_input("Aylik Limit", min_value=0.0, step=100.0, format="%.2f")
        if st.button("Butceyi Kaydet", use_container_width=True):
            month_value = services.normalize_month(budget_month_text)
            if not month_value:
                st.warning("Ay formati YYYY-MM olmali.")
            else:
                services.upsert_budget(user_id, month_value, budget_category, float(budget_limit))
                st.success("Butce kaydedildi.")
                st.rerun()

        st.divider()
        st.header("Tekrarlayan Islem")
        r_type = st.selectbox("Tekrarlayan Tur", ["Gelir", "Gider"])
        r_category = st.selectbox("Tekrarlayan Kategori", services.DEFAULT_CATEGORIES[r_type])
        r_amount = st.number_input("Tekrarlayan Tutar", min_value=0.0, step=50.0, format="%.2f")
        r_day = st.slider("Ayin Kacinci Gunu", min_value=1, max_value=31, value=1)
        r_start = st.date_input("Baslangic Tarihi", value=today, key="rec_start")
        has_end = st.checkbox("Bitis Tarihi Olsun")
        r_end = st.date_input("Bitis Tarihi", value=today, key="rec_end") if has_end else None
        r_note = st.text_input("Tekrarlayan Not", key="rec_note")

        if st.button("Tekrarlayan Kaydet", use_container_width=True):
            if r_amount <= 0:
                st.warning("Tekrarlayan tutar 0'dan buyuk olmali.")
            elif has_end and r_end < r_start:
                st.warning("Bitis tarihi baslangic tarihinden once olamaz.")
            else:
                services.add_recurring_transaction(
                    user_id=user_id,
                    trans_type=r_type,
                    category=r_category,
                    amount=float(r_amount),
                    note=r_note.strip(),
                    day_of_month=int(r_day),
                    start_date=r_start,
                    end_date=r_end if has_end else None,
                )
                st.success("Tekrarlayan islem kaydedildi.")
                st.rerun()

    st.subheader("Gelismis Filtreler")
    month_start = today.replace(day=1)
    f1, f2, f3, f4, f5 = st.columns(5)
    filter_start = f1.date_input("Baslangic", value=month_start)
    filter_end = f2.date_input("Bitis", value=today)
    selected_types = f3.multiselect("Tur", ["Gelir", "Gider"], default=["Gelir", "Gider"])
    category_options = sorted(
        set(
            services.DEFAULT_CATEGORIES["Gelir"]
            + services.DEFAULT_CATEGORIES["Gider"]
            + all_df["category"].tolist()
        )
    )
    selected_categories = f4.multiselect("Kategori", options=category_options, default=[])
    max_existing = float(all_df["amount"].max()) if not all_df.empty else 10000.0
    amount_range = f5.slider(
        "Tutar Araligi",
        min_value=0.0,
        max_value=max(10000.0, max_existing),
        value=(0.0, max(10000.0, max_existing)),
    )

    filtered_df = services.fetch_filtered_transactions(
        user_id=user_id,
        start_date=filter_start,
        end_date=filter_end,
        selected_types=selected_types,
        selected_categories=selected_categories,
        min_amount=amount_range[0],
        max_amount=amount_range[1],
    )

    income, expense, balance = services.compute_totals(filtered_df)
    m1, m2, m3 = st.columns(3)
    m1.metric("Toplam Gelir", f"TL {income:,.2f}")
    m2.metric("Toplam Gider", f"TL {expense:,.2f}")
    m3.metric("Net Bakiye", f"TL {balance:,.2f}")

    st.divider()
    st.subheader("Dashboard")
    c1, c2 = st.columns(2)

    with c1:
        st.markdown("**Gunluk Nakit Akisi**")
        if filtered_df.empty:
            st.info("Filtreye uygun veri yok.")
        else:
            flow_df = filtered_df.copy()
            flow_df["signed_amount"] = flow_df.apply(
                lambda row: row["amount"] if row["trans_type"] == "Gelir" else -row["amount"], axis=1
            )
            daily = flow_df.groupby("trans_date", as_index=False)["signed_amount"].sum()
            st.line_chart(daily.set_index("trans_date"))

    with c2:
        st.markdown("**Kategori Bazli Gider**")
        expense_df = filtered_df[filtered_df["trans_type"] == "Gider"]
        if expense_df.empty:
            st.info("Gider verisi yok.")
        else:
            category_spend = expense_df.groupby("category", as_index=False)["amount"].sum().sort_values(
                "amount", ascending=False
            )
            st.bar_chart(category_spend.set_index("category"))

    st.divider()
    st.subheader("Butce Durumu")
    budget_month = st.text_input("Rapor Ayi (YYYY-MM)", value=today.strftime("%Y-%m"))
    month_value = services.normalize_month(budget_month)
    budgets_df = pd.DataFrame(columns=["category", "limit_amount"])

    if not month_value:
        st.warning("Butce raporu icin ay formati YYYY-MM olmali.")
    else:
        budgets_df = services.fetch_monthly_budgets(user_id, month_value)
        month_expense = all_df[(all_df["trans_type"] == "Gider") & (all_df["trans_date"].str.startswith(month_value))]
        spent_df = month_expense.groupby("category", as_index=False)["amount"].sum().rename(columns={"amount": "spent_amount"})
        if budgets_df.empty:
            st.info("Bu ay icin tanimli butce yok.")
        else:
            budget_status = budgets_df.merge(spent_df, on="category", how="left").fillna({"spent_amount": 0.0})
            budget_status["remaining"] = budget_status["limit_amount"] - budget_status["spent_amount"]
            budget_status["usage_pct"] = (
                budget_status["spent_amount"] / budget_status["limit_amount"].replace(0, pd.NA) * 100
            ).fillna(0).round(1)
            budget_status["status"] = budget_status["usage_pct"].apply(
                lambda value: "Asim" if value > 100 else ("Kritik" if value >= 80 else "Normal")
            )
            st.dataframe(
                budget_status.rename(
                    columns={
                        "category": "Kategori",
                        "limit_amount": "Limit",
                        "spent_amount": "Harcama",
                        "remaining": "Kalan",
                        "usage_pct": "Kullanim %",
                        "status": "Durum",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

    st.divider()
    st.subheader("Hedef ve Tasarruf")
    g1, g2 = st.columns(2)
    goal_month_text = g1.text_input("Hedef Ayi (YYYY-MM)", value=today.strftime("%Y-%m"))
    valid_goal_month = services.normalize_month(goal_month_text)

    if valid_goal_month:
        existing_target = services.fetch_savings_goal(user_id, valid_goal_month)
        default_target = float(existing_target) if existing_target is not None else 5000.0
        goal_target = g2.number_input("Aylik Tasarruf Hedefi", min_value=0.0, step=500.0, value=default_target)

        if st.button("Tasarruf Hedefini Kaydet", use_container_width=True):
            services.upsert_savings_goal(user_id, valid_goal_month, float(goal_target))
            st.success("Tasarruf hedefi kaydedildi.")
            st.rerun()

        target_amount = services.fetch_savings_goal(user_id, valid_goal_month)
        if target_amount is not None:
            _, _, month_net = services.month_savings(all_df, valid_goal_month)
            progress_pct = (month_net / target_amount * 100) if target_amount > 0 else 0.0
            days_left = services.days_left_for_month(valid_goal_month, today)
            remaining = max(target_amount - month_net, 0.0)
            daily_need = (remaining / days_left) if days_left > 0 else 0.0

            h1, h2, h3, h4 = st.columns(4)
            h1.metric("Hedef", f"TL {target_amount:,.2f}")
            h2.metric("Net Tasarruf", f"TL {month_net:,.2f}")
            h3.metric("Gerceklesme", f"%{progress_pct:.1f}")
            h4.metric("Kalan Gun", str(days_left))
            st.progress(min(max(progress_pct / 100, 0.0), 1.0))

            if remaining > 0 and days_left > 0:
                st.info(f"Hedef icin gunluk ortalama TL {daily_need:,.2f} tasarruf gerekli.")
            elif remaining <= 0:
                st.success("Aylik tasarruf hedefi yakalandi.")
        else:
            st.info("Bu ay icin hedef tanimli degil.")
    else:
        st.warning("Hedef ayi icin format YYYY-MM olmali.")

    st.divider()
    st.subheader("Tekrarlayan Islem Listesi")
    recurring_df = services.fetch_recurring_transactions(user_id)
    if recurring_df.empty:
        st.info("Tanimli tekrarlayan islem yok.")
    else:
        st.dataframe(recurring_df, use_container_width=True, hide_index=True)
        rec_delete_id = st.selectbox("Silinecek tekrarlayan islem ID", recurring_df["id"].tolist())
        if st.button("Secili Tekrarlayan Islemi Sil", use_container_width=True):
            services.delete_recurring_transaction(user_id, int(rec_delete_id))
            st.success(f"Tekrarlayan islem ID {rec_delete_id} silindi.")
            st.rerun()

    st.divider()
    st.subheader("Raporlama")
    r1, r2 = st.columns(2)
    if not month_value:
        r1.info("PDF raporu icin once gecerli rapor ayi girin.")
    else:
        report_pdf = services.create_monthly_pdf_report(
            username=user["username"],
            month_value=month_value,
            df=all_df,
            budgets_df=budgets_df,
            goal_amount=services.fetch_savings_goal(user_id, month_value),
        )
        r1.download_button(
            "PDF Aylik Rapor",
            data=report_pdf,
            file_name=f"aylik_rapor_{user['username']}_{month_value}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

    csv_data = filtered_df.to_csv(index=False).encode("utf-8")
    r2.download_button(
        "CSV Disa Aktar",
        data=csv_data,
        file_name=f"islemler_{today.isoformat()}.csv",
        mime="text/csv",
        use_container_width=True,
    )

    st.divider()
    st.subheader("Islem Listesi")
    if filtered_df.empty:
        st.info("Filtreye uygun islem yok.")
    else:
        st.dataframe(filtered_df, use_container_width=True, hide_index=True)
        delete_id = st.selectbox("Silinecek islem ID", filtered_df["id"].tolist())
        if st.button("Secili Islemi Sil", use_container_width=True):
            services.delete_transaction(user_id, int(delete_id))
            st.success(f"ID {delete_id} silindi.")
            st.rerun()
