import streamlit as st
import requests
from contextlib import suppress
import textwrap
import html


# ---------------- CONFIGURATION ----------------

API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="Student Management Portal",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ---------------- SESSION STATE ----------------

defaults = {
    "logged_in": False,
    "token": None,
    "refresh_token": None,
    "student": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


def save_auth_response(data):
    """Save JWT tokens and the signed-in user's profile in Streamlit."""
    user = data["user"]
    profile = user.get("student") or {}

    st.session_state.token = data["access_token"]
    st.session_state.refresh_token = data.get("refresh_token")
    st.session_state.student = {
        "id": user["id"],
        "student_id": profile.get("id"),
        "name": profile.get("full_name") or user["username"],
        "username": user["username"],
        "email": user["email"],
        "phone": profile.get("phone"),
        "course": profile.get("course"),
        "role": user["role"]
    }
    st.session_state.logged_in = True


def logout():
    # Revoke the refresh token on the backend before clearing local state.
    if refresh_token := st.session_state.get("refresh_token"):
        with suppress(requests.RequestException):
            requests.post(
                f"{API_URL}/logout",
                json={"refresh_token": refresh_token},
                timeout=8
            )

    st.session_state.logged_in = False
    st.session_state.token = None
    st.session_state.refresh_token = None
    st.session_state.student = None
    st.rerun()


def handle_google_callback():
    """Exchange the one-time Google callback code for application JWTs."""
    code = st.query_params.get("google_code")
    if not code:
        return

    # Remove the one-time code from the visible URL before exchanging it.
    st.query_params.clear()
    try:
        response = requests.post(
            f"{API_URL}/auth/google/exchange",
            json={"code": code},
            timeout=15
        )
        if response.status_code == 200:
            save_auth_response(response.json())
            st.success("Google sign-in successful!")
            st.rerun()
        else:
            show_api_error(response)
    except requests.RequestException:
        st.error("Could not connect to the authentication server. Please try again.")


def go_to_profile():
    st.session_state["main_navigation"] = "My Profile"


def go_to_details():
    st.session_state["main_navigation"] = "Student Details"


def get_headers():
    return {
        "Authorization": f"Bearer {st.session_state.token}"
    }


def show_api_error(response):
    try:
        payload = response.json()
        detail = payload.get("detail", response.text)

        # FastAPI validation errors can return a list of details.
        if isinstance(detail, list):
            detail = "; ".join(
                str(item.get("msg", item)) if isinstance(item, dict)
                else str(item)
                for item in detail
            )
    except (ValueError, AttributeError):
        detail = response.text or "An unexpected API error occurred."

    st.error(f"Error {response.status_code}: {detail}")


# ---------------- CUSTOM CSS ----------------

st.markdown(textwrap.dedent("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background-color: #F8FAFC;
    background-image: 
        radial-gradient(at 0% 0%, rgba(37, 99, 235, 0.04) 0px, transparent 50%),
        radial-gradient(at 100% 100%, rgba(14, 165, 233, 0.04) 0px, transparent 50%);
}

.block-container {
    max-width: 1240px;
    padding-top: 2.2rem;
    padding-bottom: 3rem;
}

/* Sidebar Styling */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0F172A 0%, #1E293B 100%);
    border-right: 1px solid rgba(255, 255, 255, 0.08);
}

[data-testid="stSidebar"] * {
    color: #F8FAFC;
}

.sidebar-brand {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 8px 4px 16px 4px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    margin-bottom: 18px;
}

.sidebar-brand-icon {
    width: 40px;
    height: 40px;
    background: linear-gradient(135deg, #3B82F6, #2563EB);
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 20px;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.35);
}

.sidebar-brand-text h2 {
    font-size: 17px !important;
    font-weight: 700 !important;
    margin: 0 !important;
    color: #FFFFFF !important;
    letter-spacing: -0.3px;
}

.sidebar-brand-text span {
    font-size: 11px;
    color: #94A3B8;
    font-weight: 500;
}

.sidebar-section-label {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #94A3B8 !important;
    margin: 12px 0 8px 4px;
    text-transform: uppercase;
}

.sidebar-user-card {
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 12px;
    padding: 12px 14px;
    margin: 14px 0;
    display: flex;
    align-items: center;
    gap: 12px;
}

.user-avatar {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    background: linear-gradient(135deg, #2563EB, #0EA5E9);
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 15px;
    color: white;
    flex-shrink: 0;
}

.user-meta-name {
    font-size: 14px;
    font-weight: 600;
    color: #FFFFFF !important;
    line-height: 1.2;
}

.user-meta-role {
    font-size: 11px;
    color: #38BDF8 !important;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 2px;
}

/* Auth Page Left Hero */
.welcome-section {
    background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 55%, #2563EB 100%);
    padding: 46px 40px;
    border-radius: 22px;
    color: #FFFFFF;
    min-height: 410px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 20px 40px -15px rgba(15, 23, 42, 0.25);
    position: relative;
    overflow: hidden;
}

.welcome-section::before {
    content: "";
    position: absolute;
    top: -60px;
    right: -60px;
    width: 240px;
    height: 240px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(255,255,255,0.12) 0%, transparent 70%);
}

.welcome-tag {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    width: fit-content;
    background: rgba(255, 255, 255, 0.12);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(255, 255, 255, 0.2);
    border-radius: 999px;
    padding: 7px 14px;
    margin-bottom: 22px;
    color: #E0F2FE;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.06em;
}

.welcome-section h1 {
    font-size: clamp(32px, 3.6vw, 46px);
    line-height: 1.12;
    color: #FFFFFF !important;
    font-weight: 800;
    letter-spacing: -0.02em;
    margin: 0 0 16px 0;
}

.welcome-section p {
    font-size: 15.5px;
    color: #CBD5E1 !important;
    line-height: 1.7;
    margin-bottom: 12px;
}

.welcome-footer-quote {
    margin-top: 24px;
    padding-top: 18px;
    border-top: 1px solid rgba(255, 255, 255, 0.15);
}

.welcome-footer-quote h3 {
    font-size: 18px;
    font-weight: 700;
    color: #FFFFFF !important;
    margin: 0 0 4px 0;
}

.welcome-footer-quote span {
    font-size: 13.5px;
    color: #93C5FD;
}

.feature-grid {
    display: grid;
    grid-template-columns: 1fr;
    gap: 10px;
    margin-top: 14px;
}

.feature-card {
    background-color: #FFFFFF;
    padding: 15px 18px;
    border-radius: 14px;
    border: 1px solid #E2E8F0;
    display: flex;
    align-items: center;
    gap: 14px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.02);
    transition: transform 0.2s ease, border-color 0.2s ease;
}

.feature-card:hover {
    transform: translateX(4px);
    border-color: #CBD5E1;
}

.feature-icon {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    background: #EFF6FF;
    color: #2563EB;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 17px;
    flex-shrink: 0;
}

.feature-text-title {
    font-size: 14px;
    font-weight: 700;
    color: #0F172A;
    margin: 0;
}

.feature-text-sub {
    font-size: 12.5px;
    color: #64748B;
    margin: 0;
}

/* Auth Right Panel */
.auth-header {
    margin-bottom: 14px;
}

.auth-title {
    font-size: 28px;
    font-weight: 800;
    color: #0F172A;
    letter-spacing: -0.02em;
}

.auth-subtitle {
    color: #64748B;
    font-size: 14.5px;
    margin-top: 2px;
}

/* Buttons & Inputs Polish */
.stButton button, .stLinkButton a {
    border-radius: 10px !important;
    min-height: 44px !important;
    font-weight: 600 !important;
    font-size: 14.5px !important;
    transition: all 0.2s ease !important;
}

.stFormSubmitButton button {
    background: linear-gradient(135deg, #2563EB, #1D4ED8) !important;
    color: #FFFFFF !important;
    border: none !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25) !important;
}

.stFormSubmitButton button:hover {
    background: linear-gradient(135deg, #1D4ED8, #1E40AF) !important;
    box-shadow: 0 6px 16px rgba(37, 99, 235, 0.35) !important;
    transform: translateY(-1px);
}

div[data-testid="stForm"] {
    background-color: #FFFFFF;
    padding: 24px;
    border-radius: 16px;
    border: 1px solid #E2E8F0;
    box-shadow: 0 4px 20px rgba(15, 23, 42, 0.03);
}

/* Dashboard Hero & Cards */
@keyframes fadeUp {
    from { opacity: 0; transform: translateY(14px); }
    to { opacity: 1; transform: translateY(0); }
}

.dashboard-hero {
    position: relative;
    overflow: hidden;
    padding: 34px 36px;
    border-radius: 20px;
    color: #FFFFFF;
    background: linear-gradient(120deg, #0F172A 0%, #1E3A8A 50%, #2563EB 100%);
    box-shadow: 0 16px 32px -12px rgba(30, 58, 138, 0.3);
    margin: 4px 0 24px 0;
    animation: fadeUp 0.5s ease-out both;
}

.dashboard-hero::after {
    content: "🎓";
    position: absolute;
    right: 36px;
    bottom: -14px;
    font-size: 115px;
    opacity: 0.1;
    pointer-events: none;
}

.dashboard-pill {
    display: inline-block;
    padding: 5px 12px;
    margin-bottom: 12px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.22);
    color: #E0F2FE;
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.06em;
}

.dashboard-hero h1 {
    color: #FFFFFF !important;
    font-size: clamp(26px, 3vw, 36px);
    font-weight: 800;
    letter-spacing: -0.02em;
    margin: 0 0 8px 0;
}

.dashboard-hero p {
    color: #CBD5E1 !important;
    font-size: 15px;
    margin: 0;
    max-width: 600px;
}

.kpi-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 16px;
    padding: 20px 22px;
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.025);
    animation: fadeUp 0.6s ease-out both;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.kpi-card:hover {
    transform: translateY(-3px);
    box-shadow: 0 10px 24px rgba(15, 23, 42, 0.06);
}

.kpi-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
}

.kpi-label {
    color: #64748B;
    font-size: 13px;
    font-weight: 600;
}

.kpi-badge {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
}

.kpi-value {
    color: #0F172A;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: -0.02em;
}

.kpi-sub {
    color: #94A3B8;
    font-size: 12px;
    margin-top: 4px;
}

.section-heading {
    color: #0F172A;
    font-size: 19px;
    font-weight: 800;
    letter-spacing: -0.01em;
    margin: 26px 0 4px 0;
}

.section-sub {
    color: #64748B;
    font-size: 13.5px;
    margin-bottom: 14px;
}

.quick-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 16px;
    padding: 20px 22px;
    min-height: 112px;
    margin-bottom: 10px;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.02);
    transition: border-color 0.2s ease;
}

.quick-card:hover {
    border-color: #93C5FD;
}

.quick-card h4 {
    color: #0F172A !important;
    margin: 0 0 6px 0;
    font-size: 16px;
    font-weight: 700;
}

.quick-card p {
    color: #64748B !important;
    margin: 0;
    font-size: 13.5px;
    line-height: 1.55;
}

.info-banner {
    margin-top: 22px;
    padding: 16px 20px;
    border-radius: 14px;
    background: #EFF6FF;
    border: 1px solid #BFDBFE;
    color: #1E3A8A;
    font-size: 13.5px;
    display: flex;
    align-items: center;
    gap: 12px;
}

/* Student Details & Profile Cards */
.page-header-box {
    margin-bottom: 20px;
    padding-bottom: 14px;
    border-bottom: 1px solid #E2E8F0;
}

.page-header-box h1 {
    font-size: 28px !important;
    font-weight: 800 !important;
    color: #0F172A !important;
    margin: 0 0 4px 0 !important;
    letter-spacing: -0.02em;
}

.page-header-box p {
    color: #64748B !important;
    font-size: 14.5px;
    margin: 0;
}

.details-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 18px;
    padding: 28px;
    box-shadow: 0 6px 20px rgba(15, 23, 42, 0.03);
}

.details-header {
    display: flex;
    align-items: center;
    gap: 16px;
    padding-bottom: 22px;
    margin-bottom: 22px;
    border-bottom: 1px solid #F1F5F9;
}

.details-avatar {
    width: 60px;
    height: 60px;
    border-radius: 16px;
    background: linear-gradient(135deg, #1E3A8A, #2563EB);
    color: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    font-weight: 800;
    box-shadow: 0 8px 16px rgba(37, 99, 235, 0.2);
}

.details-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 18px;
}

.detail-item {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 14px 16px;
}

.detail-item-label {
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #64748B;
    margin-bottom: 4px;
}

.detail-item-value {
    font-size: 15.5px;
    font-weight: 600;
    color: #0F172A;
    word-break: break-word;
}

.role-pill {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    background: #DBEAFE;
    color: #1D4ED8;
    text-transform: uppercase;
}
</style>
"""), unsafe_allow_html=True)


# Process the one-time Google OAuth callback before rendering the app.
handle_google_callback()

# A password-reset link from Gmail opens this Streamlit page with reset_token.
reset_token_from_url = st.query_params.get("reset_token")

# ==================================================
#                 LOGIN / REGISTER
# ==================================================

if reset_token_from_url and not st.session_state.logged_in:
    _, center_col, _ = st.columns([1, 1.4, 1])
    with center_col:
        st.markdown("""
        <div class="page-header-box">
            <h1>🔐 Reset Your Password</h1>
            <p>Choose a strong new password for your Student Portal account.</p>
        </div>
        """, unsafe_allow_html=True)

        with st.form("reset_password_form"):
            new_password = st.text_input("New Password", type="password", placeholder="Minimum 8 characters")
            confirm_new_password = st.text_input("Confirm New Password", type="password", placeholder="Re-enter password")
            reset_submit = st.form_submit_button("Update Password", use_container_width=True)

        if reset_submit:
            if len(new_password) < 8:
                st.warning("Password must contain at least 8 characters.")
            elif new_password != confirm_new_password:
                st.error("Passwords do not match.")
            else:
                try:
                    reset_response = requests.post(
                        f"{API_URL}/reset-password",
                        json={"token": reset_token_from_url, "new_password": new_password},
                        timeout=15
                    )
                    if reset_response.status_code == 200:
                        st.success("Password updated successfully. You can now log in.")
                        st.query_params.clear()
                        st.rerun()
                    else:
                        show_api_error(reset_response)
                except requests.RequestException:
                    st.error("Could not connect to the FastAPI backend.")

elif not st.session_state.logged_in:

    left, right = st.columns([1.08, 0.92], gap="large")

    # ---------------- LEFT SIDE ----------------

    with left:

        st.markdown(textwrap.dedent("""
        <div class="welcome-section">
            <div>
                <div class="welcome-tag">
                    🎓 STUDENT MANAGEMENT SYSTEM
                </div>
                <h1>Welcome to<br>Student Portal.</h1>
                <p>
                    Your centralized academic workspace. Manage your student profile,
                    access verified enrollment records, and stay connected seamlessly.
                </p>
            </div>
            <div class="welcome-footer-quote">
                <h3>Learn. Grow. Achieve.</h3>
                <span>One unified platform built for your student journey.</span>
            </div>
        </div>
        """), unsafe_allow_html=True)

        st.markdown(textwrap.dedent("""
        <div class="feature-grid">
            <div class="feature-card">
                <div class="feature-icon">🔐</div>
                <div>
                    <p class="feature-text-title">Secure Authentication</p>
                    <p class="feature-text-sub">Protected JWT sessions and single-click Google Sign-In</p>
                </div>
            </div>
            <div class="feature-card">
                <div class="feature-icon">📊</div>
                <div>
                    <p class="feature-text-title">Personalized Dashboard</p>
                    <p class="feature-text-sub">Instant overview of your academic standing and account status</p>
                </div>
            </div>
            <div class="feature-card">
                <div class="feature-icon">👤</div>
                <div>
                    <p class="feature-text-title">Real-Time Profile Control</p>
                    <p class="feature-text-sub">Keep your contact and course details accurate anytime</p>
                </div>
            </div>
        </div>
        """), unsafe_allow_html=True)

    # ---------------- RIGHT SIDE ----------------

    with right:

        st.markdown("""
        <div class="auth-header">
            <div class="auth-title">Student Account</div>
            <div class="auth-subtitle">Sign in or create an account to continue.</div>
        </div>
        """, unsafe_allow_html=True)

        login_tab, register_tab = st.tabs(
            ["🔐 Sign In", "📝 Create Account"]
        )

        # ==========================================
        #                  LOGIN
        # ==========================================

        with login_tab:

            with st.form("login_form"):

                st.markdown("#### Welcome Back")
                st.caption("Enter your registered credentials to access your portal.")

                email = st.text_input(
                    "Email Address",
                    placeholder="student@example.com"
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password"
                )

                st.write("")
                login_submit = st.form_submit_button(
                    "Sign In →",
                    use_container_width=True
                )

            if login_submit:

                if not email or not password:
                    st.warning("Please enter email and password.")
                else:
                    try:
                        response = requests.post(
                            f"{API_URL}/login",
                            json={
                                "email": email,
                                "password": password
                            },
                            timeout=10
                        )

                        if response.status_code == 200:
                            save_auth_response(response.json())
                            st.success("Login successful!")
                            st.rerun()
                        else:
                            show_api_error(response)

                    except requests.exceptions.ConnectionError:
                        st.error("FastAPI server is not running.")
                    except requests.exceptions.Timeout:
                        st.error("Request timed out. Try again.")

            st.write("")
            st.link_button(
                "🌐 Continue with Google",
                f"{API_URL}/auth/google/login",
                use_container_width=True
            )

            st.write("")
            with st.expander("Forgot your password?"):
                st.caption("We will send a password reset link to your registered email.")
                with st.form("forgot_password_form"):
                    forgot_email = st.text_input(
                        "Registered Email Address",
                        key="forgot_email",
                        placeholder="student@example.com"
                    )
                    forgot_submit = st.form_submit_button(
                        "Send Reset Link",
                        use_container_width=True
                    )

                if forgot_submit:
                    if not forgot_email.strip():
                        st.warning("Enter your registered email address.")
                    else:
                        try:
                            forgot_response = requests.post(
                                f"{API_URL}/forgot-password",
                                json={"email": forgot_email.strip()},
                                timeout=15
                            )
                            if forgot_response.status_code == 200:
                                st.success(forgot_response.json().get("message", "If the account exists, a reset email will be sent."))
                            else:
                                show_api_error(forgot_response)
                        except requests.RequestException:
                            st.error("Could not connect to the FastAPI backend.")

        # ==========================================
        #                REGISTRATION
        # ==========================================

        with register_tab:

            with st.form("registration_form"):

                st.markdown("#### Student Registration")
                st.caption("Fill in your details below to create your student profile.")

                col_a, col_b = st.columns(2)
                with col_a:
                    full_name = st.text_input(
                        "Full Name *",
                        placeholder="John Doe"
                    )
                with col_b:
                    username = st.text_input(
                        "Username *",
                        placeholder="johndoe24"
                    )

                reg_email = st.text_input(
                    "Email Address *",
                    placeholder="student@example.com"
                )

                col_c, col_d = st.columns(2)
                with col_c:
                    phone = st.text_input(
                        "Phone Number",
                        placeholder="+91 98765 43210"
                    )
                with col_d:
                    course = st.text_input(
                        "Course",
                        placeholder="B.Tech CSE"
                    )

                col_e, col_f = st.columns(2)
                with col_e:
                    reg_password = st.text_input(
                        "Create Password *",
                        type="password",
                        placeholder="Min. 8 characters"
                    )
                with col_f:
                    confirm_password = st.text_input(
                        "Confirm Password *",
                        type="password",
                        placeholder="Re-enter password"
                    )

                terms = st.checkbox(
                    "I agree to the Terms of Service and Privacy Policy"
                )

                register_submit = st.form_submit_button(
                    "Create Account →",
                    use_container_width=True
                )

            if register_submit:

                if not all([
                    full_name,
                    username,
                    reg_email,
                    reg_password,
                    confirm_password
                ]):
                    st.warning("Please fill all required fields.")
                elif len(reg_password) < 8:
                    st.warning("Password must contain at least 8 characters.")
                elif reg_password != confirm_password:
                    st.error("Passwords do not match.")
                elif not terms:
                    st.warning("Please accept the terms and conditions.")
                else:
                    student_data = {
                        "username": username,
                        "email": reg_email,
                        "password": reg_password,
                        "full_name": full_name,
                        "phone": phone or None,
                        "course": course or None
                    }

                    try:
                        response = requests.post(
                            f"{API_URL}/register",
                            json=student_data,
                            timeout=10
                        )

                        if response.status_code == 201:
                            st.success("Account created successfully!")
                            st.info(
                                "Your student account is registered. "
                                "Switch to the Sign In tab to log in."
                            )
                        else:
                            show_api_error(response)

                    except requests.exceptions.ConnectionError:
                        st.error("FastAPI server is not running.")
                    except requests.exceptions.Timeout:
                        st.error("Request timed out. Try again.")

            st.write("")
            st.link_button(
                "🌐 Sign up with Google",
                f"{API_URL}/auth/google/login",
                use_container_width=True
            )


# ==================================================
#                 STUDENT DASHBOARD
# ==================================================

else:

    student = st.session_state.student
    display_name = student.get("name") or student.get("username") or "Student"
    initials = "".join([part[0].upper() for part in display_name.split()[:2]]) or "S"

    # ---------------- SIDEBAR ----------------

    with st.sidebar:

        st.markdown("""
        <div class="sidebar-brand">
            <div class="sidebar-brand-icon">🎓</div>
            <div class="sidebar-brand-text">
                <h2>Student Portal</h2>
                <span>Academic Workspace</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<div class="sidebar-section-label">Navigation</div>', unsafe_allow_html=True)

        menu_options = [
            "Dashboard",
            "My Profile",
            "Student Details"
        ]

        if student["role"] == "admin":
            menu_options.append("Manage Students")

        if "main_navigation" not in st.session_state:
            st.session_state["main_navigation"] = "Dashboard"

        if st.session_state["main_navigation"] not in menu_options:
            st.session_state["main_navigation"] = "Dashboard"

        page = st.radio(
            "Navigation",
            menu_options,
            key="main_navigation",
            label_visibility="collapsed"
        )

        st.markdown(f"""
        <div class="sidebar-user-card">
            <div class="user-avatar">{html.escape(initials)}</div>
            <div>
                <div class="user-meta-name">{html.escape(display_name)}</div>
                <div class="user-meta-role">{html.escape(str(student["role"]))}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        if st.button(
            "🚪 Sign Out",
            use_container_width=True
        ):
            logout()

    # ---------------- DASHBOARD ----------------

    if page == "Dashboard":

        st.markdown(f"""
        <div class="dashboard-hero">
            <div class="dashboard-pill">✨ ACADEMIC WORKSPACE</div>
            <h1>Welcome back, {html.escape(display_name)}! 👋</h1>
            <p>Your learning journey is moving forward. Review your account summary and manage your academic profile below.</p>
        </div>
        """, unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3, gap="medium")

        with col1:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-top">
                    <span class="kpi-label">Account User ID</span>
                    <div class="kpi-badge" style="background:#EFF6FF;color:#2563EB;">🪪</div>
                </div>
                <div class="kpi-value">#{html.escape(str(student.get('id', '—')))}</div>
                <div class="kpi-sub">Unique system identifier</div>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            st.markdown("""
            <div class="kpi-card">
                <div class="kpi-top">
                    <span class="kpi-label">Account Status</span>
                    <div class="kpi-badge" style="background:#ECFDF5;color:#059669;">✓</div>
                </div>
                <div class="kpi-value" style="color:#059669;">Active</div>
                <div class="kpi-sub">Verified authenticated session</div>
            </div>
            """, unsafe_allow_html=True)

        with col3:
            role_label = str(student.get("role", "student")).capitalize()
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-top">
                    <span class="kpi-label">Portal Access Role</span>
                    <div class="kpi-badge" style="background:#F5F3FF;color:#7C3AED;">🎯</div>
                </div>
                <div class="kpi-value">{html.escape(role_label)}</div>
                <div class="kpi-sub">Assigned permission level</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown('<div class="section-heading">Quick Actions</div>', unsafe_allow_html=True)
        st.markdown('<div class="section-sub">Jump directly to common student tasks.</div>', unsafe_allow_html=True)

        quick1, quick2 = st.columns(2, gap="medium")

        with quick1:
            st.markdown("""
            <div class="quick-card">
                <h4>👤 My Profile</h4>
                <p>Update your full name, contact phone number, and enrolled academic course details.</p>
            </div>
            """, unsafe_allow_html=True)
            st.button(
                "Edit My Profile →",
                key="dashboard_profile",
                use_container_width=True,
                on_click=go_to_profile
            )

        with quick2:
            st.markdown("""
            <div class="quick-card">
                <h4>📚 Student Details</h4>
                <p>Inspect your complete official registration card, student ID, and email record.</p>
            </div>
            """, unsafe_allow_html=True)
            st.button(
                "View Student Record →",
                key="dashboard_details",
                use_container_width=True,
                on_click=go_to_details
            )

        st.markdown("""
        <div class="info-banner">
            <span style="font-size:20px;">💡</span>
            <div>
                <strong>Keep your record up to date:</strong> Ensure your phone number and course details in <em>My Profile</em> remain current for academic notifications.
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ---------------- MY PROFILE ----------------

    elif page == "My Profile":

        st.markdown("""
        <div class="page-header-box">
            <h1>👤 My Profile</h1>
            <p>Manage your personal and academic contact information.</p>
        </div>
        """, unsafe_allow_html=True)

        try:
            response = requests.get(
                f"{API_URL}/students/me",
                headers=get_headers(),
                timeout=10
            )

            if response.status_code == 200:

                profile = response.json()

                left_form, right_summary = st.columns([1.4, 0.9], gap="large")

                with left_form:
                    with st.form("profile_form"):
                        st.markdown("#### Edit Personal Details")
                        st.caption("Changes will be saved directly to your student record.")

                        updated_name = st.text_input(
                            "Full Name",
                            value=profile["full_name"]
                        )

                        updated_phone = st.text_input(
                            "Phone Number",
                            value=profile.get("phone") or "",
                            placeholder="Enter phone number"
                        )

                        updated_course = st.text_input(
                            "Course / Program",
                            value=profile.get("course") or "",
                            placeholder="e.g., B.Tech CSE"
                        )

                        st.write("")
                        save = st.form_submit_button(
                            "Save Changes",
                            use_container_width=True
                        )

                    if save:
                        update_data = {
                            "full_name": updated_name,
                            "phone": updated_phone or None,
                            "course": updated_course or None
                        }

                        update_response = requests.put(
                            f"{API_URL}/students/me",
                            json=update_data,
                            headers=get_headers(),
                            timeout=10
                        )

                        if update_response.status_code == 200:
                            st.success("Profile updated successfully!")
                            st.session_state.student["name"] = updated_name
                            st.session_state.student["phone"] = updated_phone
                            st.session_state.student["course"] = updated_course
                            st.rerun()
                        else:
                            show_api_error(update_response)

                with right_summary:
                    st.markdown(f"""
                    <div class="details-card">
                        <div style="font-size:13px;font-weight:700;color:#64748B;text-transform:uppercase;letter-spacing:0.05em;margin-bottom:12px;">
                            Account Overview
                        </div>
                        <div class="detail-item" style="margin-bottom:12px;">
                            <div class="detail-item-label">Registered Email</div>
                            <div class="detail-item-value" style="font-size:14px;">{html.escape(str(student['email']))}</div>
                        </div>
                        <div class="detail-item" style="margin-bottom:12px;">
                            <div class="detail-item-label">Username</div>
                            <div class="detail-item-value" style="font-size:14px;">@{html.escape(str(student['username']))}</div>
                        </div>
                        <div class="detail-item">
                            <div class="detail-item-label">Student Record ID</div>
                            <div class="detail-item-value" style="font-size:14px;">#{html.escape(str(profile['id']))}</div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            elif response.status_code == 401:
                st.error("Session expired. Please login again.")
                if st.button("Return to Login"):
                    logout()
            else:
                show_api_error(response)

        except requests.exceptions.ConnectionError:
            st.error("Cannot connect to FastAPI backend.")
        except requests.exceptions.Timeout:
            st.error("Request timed out.")

    # ---------------- STUDENT DETAILS ----------------

    elif page == "Student Details":

        st.markdown("""
        <div class="page-header-box">
            <h1>📚 Student Details</h1>
            <p>Your official registered student record and enrollment summary.</p>
        </div>
        """, unsafe_allow_html=True)

        try:
            response = requests.get(
                f"{API_URL}/students/me",
                headers=get_headers(),
                timeout=10
            )

            if response.status_code == 200:

                profile = response.json()
                full_name_val = profile.get("full_name") or display_name
                phone_val = profile.get("phone") or "Not provided"
                course_val = profile.get("course") or "Not provided"

                st.markdown(f"""
                <div class="details-card">
                    <div class="details-header">
                        <div class="details-avatar">{html.escape(initials)}</div>
                        <div>
                            <h2 style="margin:0;font-size:22px;font-weight:800;color:#0F172A;">{html.escape(str(full_name_val))}</h2>
                            <div style="margin-top:4px;display:flex;align-items:center;gap:10px;">
                                <span style="font-size:13.5px;color:#64748B;">@{html.escape(str(student['username']))}</span>
                                <span class="role-pill">{html.escape(str(student['role']))}</span>
                            </div>
                        </div>
                    </div>
                    <div class="details-grid">
                        <div class="detail-item">
                            <div class="detail-item-label">Student ID</div>
                            <div class="detail-item-value">#{html.escape(str(profile['id']))}</div>
                        </div>
                        <div class="detail-item">
                            <div class="detail-item-label">Email Address</div>
                            <div class="detail-item-value">{html.escape(str(student['email']))}</div>
                        </div>
                        <div class="detail-item">
                            <div class="detail-item-label">Phone Number</div>
                            <div class="detail-item-value">{html.escape(str(phone_val))}</div>
                        </div>
                        <div class="detail-item">
                            <div class="detail-item-label">Enrolled Course</div>
                            <div class="detail-item-value">{html.escape(str(course_val))}</div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                st.write("")
                st.button(
                    "✏️ Update Information in My Profile",
                    on_click=go_to_profile
                )

            elif response.status_code == 401:
                st.error("Session expired. Please login again.")
                if st.button("Return to Login"):
                    logout()
            else:
                show_api_error(response)

        except requests.exceptions.ConnectionError:
            st.error("Cannot connect to FastAPI backend.")

    # ---------------- ADMIN STUDENT MANAGEMENT ----------------

    elif page == "Manage Students":

        st.markdown("""
        <div class="page-header-box">
            <h1>🛠️ Admin Student Directory</h1>
            <p>View, audit, and manage all registered student accounts.</p>
        </div>
        """, unsafe_allow_html=True)

        try:
            response = requests.get(
                f"{API_URL}/students/",
                headers=get_headers(),
                timeout=10
            )

            if response.status_code == 200:

                students = response.json()

                m1, m2 = st.columns([1, 2], gap="medium")
                with m1:
                    st.markdown(f"""
                    <div class="kpi-card">
                        <div class="kpi-top">
                            <span class="kpi-label">Total Registered Students</span>
                            <div class="kpi-badge" style="background:#EFF6FF;color:#2563EB;">👥</div>
                        </div>
                        <div class="kpi-value">{len(students)}</div>
                        <div class="kpi-sub">Active records in database</div>
                    </div>
                    """, unsafe_allow_html=True)

                st.write("")

                if students:
                    st.markdown('<div class="section-heading">Registered Student Records</div>', unsafe_allow_html=True)
                    st.dataframe(
                        students,
                        use_container_width=True,
                        hide_index=True
                    )

                    st.write("")
                    st.markdown('<div class="section-heading" style="color:#DC2626;">Danger Zone — Delete Student Record</div>', unsafe_allow_html=True)
                    st.caption("Permanently remove a student record from the database. This action cannot be undone.")

                    del_col1, del_col2 = st.columns([1, 1], gap="medium")
                    with del_col1:
                        student_ids = [s["id"] for s in students]
                        selected_id = st.selectbox(
                            "Select Student ID to Remove",
                            student_ids
                        )
                        confirm_delete = st.checkbox(
                            "I confirm that I want to permanently delete this student."
                        )

                        if st.button(
                            "🗑️ Delete Selected Student",
                            type="primary"
                        ):
                            if not confirm_delete:
                                st.warning("Please confirm before deleting.")
                            else:
                                delete_response = requests.delete(
                                    f"{API_URL}/students/{selected_id}",
                                    headers=get_headers(),
                                    timeout=10
                                )

                                if delete_response.status_code == 200:
                                    st.success("Student deleted successfully!")
                                    st.rerun()
                                else:
                                    show_api_error(delete_response)
                else:
                    st.info("No student records found.")

            elif response.status_code == 401:
                st.error("Session expired. Please login again.")
                if st.button("Return to Login"):
                    logout()
            else:
                show_api_error(response)

        except requests.exceptions.ConnectionError:
            st.error("Cannot connect to FastAPI backend.")
        except requests.exceptions.Timeout:
            st.error("Request timed out.")