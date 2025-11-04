import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# ==============================
# PAGE CONFIG & STYLES
# ==============================
st.set_page_config(page_title="Customer Retention Dashboard", layout="wide")

st.markdown("""
<style>
.title {
    background: linear-gradient(90deg, #1e3a8a, #3b82f6);
    padding: 18px;
    border-radius: 10px;
    font-size: 28px;
    text-align: center;
    color: white;
    font-weight: 700;
}
.metric-card {
    background: white;
    padding: 15px;
    border-radius: 12px;
    box-shadow: 0 2px 6px rgba(0,0,0,0.07);
}
.section-title {
    font-size: 22px;
    font-weight: 700;
    margin-top: 20px;
    padding-bottom: 8px;
    border-bottom: 2px solid #e5e7eb;
}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="title"> 🛒 Grocery Customer Retention & Churn Dashboard </div>', unsafe_allow_html=True)
st.caption("Executive business insights — powered by predictive churn engine (backend)")

# ==============================
# SIMULATED KPI DATA (PLACEHOLDER — replace with API later)
# ==============================
current_churn = 18.4
prev_churn = 22.3
churn_reduction = prev_churn - current_churn
total_users = 50000
at_risk_users = 7400
recovered_users = 1200
uplift = 12.5

# ==============================
# KPIs
# ==============================
k1, k2, k3, k4 = st.columns(4)

with k1: st.metric("Current Churn Rate", f"{current_churn:.2f}%", f"{churn_reduction:+.2f}% vs last quarter")
with k2: st.metric("At-Risk Users", f"{at_risk_users:,}", "-5.2% vs last month")
with k3: st.metric("Recovered Users", f"{recovered_users:,}", "+8.1% growth")
with k4: st.metric("Revenue Uplift from Retention", f"{uplift:.1f}%", "+2.4%")

st.markdown("")

# ==============================
# CHART SECTION
# ==============================

st.markdown('<div class="section-title">📉 Churn Trend</div>', unsafe_allow_html=True)

churn_data = pd.DataFrame({
    "Quarter": ["Q3 '23","Q4 '23","Q1 '24","Q2 '24","Q3 '24"],
    "Churn %": [25.0, 23.4, 22.9, 20.2, current_churn]
})
fig_churn = px.line(churn_data, x="Quarter", y="Churn %", markers=True, title="")
fig_churn.update_layout(height=280)
st.plotly_chart(fig_churn, use_container_width=True)

# ==============================
# SEGMENT ANALYSIS & TOP DRIVERS
# ==============================
colA, colB = st.columns(2)

with colA:
    st.markdown('<div class="section-title">🎯 Top Risk Segments</div>', unsafe_allow_html=True)
    seg_data = pd.DataFrame({
        "Segment":["Low Orders","Low App Usage","No Coupons Used","High Complaints","Price Sensitive"],
        "Churn Risk %":[42, 38, 35, 33, 29]
    })
    fig_seg = px.bar(seg_data, x="Churn Risk %", y="Segment", orientation="h",
                     color="Churn Risk %", color_continuous_scale="Reds")
    fig_seg.update_layout(height=300)
    st.plotly_chart(fig_seg, use_container_width=True)

with colB:
    st.markdown('<div class="section-title">🧠 Key Churn Drivers</div>', unsafe_allow_html=True)
    
    drivers = pd.DataFrame({
        "Feature": ["Days Since Last Order", "Order Frequency", "App Opens", "Coupon Usage", "Avg Order Value"],
        "Importance": [0.35, 0.25, 0.18, 0.12, 0.10]
    })
    fig_imp = px.pie(drivers, names="Feature", values="Importance",
                     color_discrete_sequence=px.colors.qualitative.Bold)
    fig_imp.update_layout(height=300)
    st.plotly_chart(fig_imp, use_container_width=True)

# ==============================
# COUPON STRATEGY IMPACT
# ==============================
st.markdown('<div class="section-title">🎁 Coupon Strategy Performance</div>', unsafe_allow_html=True)

coupon_perf = pd.DataFrame({
    "Coupon Type":["10% OFF","20% OFF","Free Delivery","BOGO","Flash Sale"],
    "Conversion Rate":[8, 12, 10, 14, 9]
})

fig_coupon = px.bar(coupon_perf, x="Coupon Type", y="Conversion Rate",
                    color="Conversion Rate", color_continuous_scale="Blues")
fig_coupon.update_layout(height=250)
st.plotly_chart(fig_coupon, use_container_width=True)

# ==============================
# AT-RISK TABLE
# ==============================
st.markdown('<div class="section-title">🚨 Top At-Risk Customer Segments</div>', unsafe_allow_html=True)

sample_table = pd.DataFrame({
    "Segment":["Low Frequency","Dormant 30+ days","No Coupon Users","Low Basket Value"],
    "Users": [2600, 1800, 1500, 1200],
    "Recommended Action": ["Send discount", "Push reminder", "Give welcome coupon", "Bundle offers"]
})

st.dataframe(sample_table, use_container_width=True, height=200)

# ==============================
# ACTION INSIGHTS
# ==============================
st.markdown('<div class="section-title">🧩 Recommended Actions</div>', unsafe_allow_html=True)

st.write("""
✅ Increase re-order nudges for dormant users  
✅ Personalized coupons for price-sensitive customers  
✅ Free delivery for high-value at-risk users  
✅ Focus app re-engagement push notifications  
✅ Gamified loyalty program to boost retention  
""")

st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-d %H:%M:%S')}")
