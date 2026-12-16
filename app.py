import streamlit as st
from supabase import create_client, Client
from postgrest.exceptions import APIError

st.set_page_config(
    page_title="AI Agent Portal",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.stApp { background: #f5f7fb; }
.block-container { max-width: 1320px; padding-top: 1.8rem; }
.portal-hero {
  padding: 1.6rem 1.8rem; border-radius: 18px; color: white;
  background: linear-gradient(110deg,#172554,#1d4ed8 65%,#0891b2);
  margin-bottom: 1rem;
}
.portal-hero h1 { margin:0; }
.portal-hero p { color:#dbeafe; margin:.4rem 0 0; }
.agent-card {
  background:white; border:1px solid #e2e8f0; border-radius:15px;
  padding:1rem; min-height:190px; box-shadow:0 4px 16px #0f172a0a;
}
.agent-card h3 { color:#172554; font-size:1.08rem; margin:.35rem 0; }
.agent-card p { color:#526079; min-height:48px; font-size:.9rem; }
.muted { color:#64748b; font-size:.82rem; }
</style>
""", unsafe_allow_html=True)


def get_supabase() -> Client:
    # Keep one client per Streamlit browser session. Do not share a mutable
    # authenticated Supabase client globally between different users.
    if "portal_supabase_client" not in st.session_state:
        try:
            url = st.secrets["SUPABASE_URL"]
            key = st.secrets["SUPABASE_ANON_KEY"]
        except Exception:
            st.error(
                "Supabase credentials are missing. Add SUPABASE_URL and "
                "SUPABASE_ANON_KEY under Streamlit app Secrets. See README.md."
            )
            st.stop()
        st.session_state["portal_supabase_client"] = create_client(url, key)
    return st.session_state["portal_supabase_client"]


supabase = get_supabase()


def logout():
    st.session_state.pop("portal_access_token", None)
    st.session_state.pop("portal_refresh_token", None)
    st.session_state.pop("portal_user", None)
    st.session_state.pop("portal_role", None)
    st.session_state.pop("portal_display_name", None)
    st.session_state.pop("portal_supabase_client", None)
    st.rerun()


def current_user():
    return st.session_state.get("portal_user")


def sign_in(email: str, password: str):
    response = supabase.auth.sign_in_with_password({"email": email, "password": password})
    session = response.session
    if not session:
        raise ValueError("Login did not return a valid session.")
    st.session_state["portal_access_token"] = session.access_token
    st.session_state["portal_refresh_token"] = session.refresh_token
    st.session_state["portal_user"] = {
        "id": response.user.id,
        "email": response.user.email,
    }
    # Set the authenticated JWT on this Supabase client for RLS-protected queries.
    supabase.auth.set_session(session.access_token, session.refresh_token)
    profile = (
        supabase.table("profiles")
        .select("role,display_name,active")
        .eq("user_id", response.user.id)
        .maybe_single()
        .execute()
    )
    if not profile.data or not profile.data.get("active", False):
        logout()
        raise ValueError("Your portal account is not activated. Contact the portal administrator.")
    st.session_state["portal_role"] = profile.data["role"]
    st.session_state["portal_display_name"] = profile.data.get("display_name") or response.user.email


def restore_session():
    access = st.session_state.get("portal_access_token")
    refresh = st.session_state.get("portal_refresh_token")
    if access and refresh:
        try:
            result = supabase.auth.set_session(access, refresh)
            if result and result.session:
                st.session_state["portal_access_token"] = result.session.access_token
                st.session_state["portal_refresh_token"] = result.session.refresh_token
                return True
        except Exception:
            logout()
    return False


def load_agents():
    return (
        supabase.table("agents")
        .select("id,name,url,category,description,icon,enabled")
        .eq("enabled", True)
        .order("category")
        .order("name")
        .execute()
        .data
    )


def admin_agents():
    return (
        supabase.table("agents")
        .select("id,name,url,category,description,icon,enabled")
        .order("category")
        .order("name")
        .execute()
        .data
    )


def valid_url(url):
    from urllib.parse import urlparse
    parsed = urlparse((url or "").strip())
    return parsed.scheme in ("https", "http") and bool(parsed.netloc)


def safe_error(err):
    # Avoid displaying tokens, secrets, or raw request headers to end users.
    return getattr(err, "message", None) or "The request could not be completed. Check the configuration and try again."


if not restore_session():
    st.markdown("""
    <div class="portal-hero">
      <h1>🤖 AI Agent Portal</h1>
      <p>One secure workspace to access approved AI agents and automation tools.</p>
    </div>
    """, unsafe_allow_html=True)
    st.subheader("Sign in")
    st.caption("Accounts are created by the portal administrator. Public self-registration is disabled.")
    with st.form("login_form"):
        email = st.text_input("Institutional email", placeholder="name@example.edu")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
    if submitted:
        if not email.strip() or not password:
            st.warning("Enter your email address and password.")
        else:
            try:
                sign_in(email.strip(), password)
                st.rerun()
            except Exception as exc:
                st.error("Sign-in failed. Check your credentials or contact the portal administrator.")
    st.stop()

role = st.session_state.get("portal_role", "student")
display_name = st.session_state.get("portal_display_name", "Portal user")

with st.sidebar:
    st.markdown("## 🤖 AI Agent Portal")
    st.caption(f"Signed in as {display_name}")
    st.caption(f"Role: {role.title()}")
    page_options = ["Agent Directory"]
    if role == "admin":
        page_options.append("Manage Agents")
    page = st.radio("Navigation", page_options)
    st.divider()
    if st.button("Sign out", use_container_width=True):
        logout()

if page == "Agent Directory":
    st.markdown("""
    <div class="portal-hero">
      <h1>AI Agent Workspace</h1>
      <p>Find and launch the tools approved for your role.</p>
    </div>
    """, unsafe_allow_html=True)
    try:
        agents = load_agents()
    except Exception:
        st.error("Unable to load agents. Please contact the portal administrator.")
        st.stop()

    categories = sorted({a["category"] for a in agents if a.get("category")})
    c1, c2 = st.columns([2, 1])
    with c1:
        search = st.text_input("🔎 Search agents", placeholder="Search name, description or category")
    with c2:
        category = st.selectbox("Category", ["All categories"] + categories)
    visible = [
        a for a in agents
        if search.lower() in f'{a["name"]} {a.get("description","")} {a.get("category","")}'.lower()
        and (category == "All categories" or a.get("category") == category)
    ]
    st.caption(f"{len(visible)} approved agent(s)")
    if not visible:
        st.info("No agents are currently available for your account.")
    else:
        for cat in sorted({a.get("category") or "General" for a in visible}):
            st.subheader(cat)
            group = [a for a in visible if (a.get("category") or "General") == cat]
            cols = st.columns(3)
            for i, agent in enumerate(group):
                with cols[i % 3]:
                    st.markdown(
                        f'<div class="agent-card"><div style="font-size:1.8rem">{agent.get("icon") or "🤖"}</div>'
                        f'<h3>{agent["name"]}</h3><p>{agent.get("description") or "Open this approved agent."}</p>'
                        f'<div class="muted">External agent link</div></div>',
                        unsafe_allow_html=True,
                    )
                    st.link_button("Launch agent ↗", agent["url"], use_container_width=True)

elif page == "Manage Agents" and role == "admin":
    st.title("Manage Agents")
    st.caption("Only administrator accounts can add, update, enable, disable, or delete agent links.")
    tab_add, tab_edit = st.tabs(["Add agent", "Edit / delete agents"])

    with tab_add:
        with st.form("add_agent", clear_on_submit=True):
            name = st.text_input("Agent name *")
            url = st.text_input("Agent URL *", placeholder="https://...")
            category = st.text_input("Category", value="General")
            icon = st.text_input("Icon / emoji", value="🤖", max_chars=8)
            description = st.text_area("Description")
            enabled = st.checkbox("Make visible in directory", value=True)
            save = st.form_submit_button("Add agent", type="primary")
        if save:
            if not name.strip() or not valid_url(url):
                st.error("Enter an agent name and a valid http:// or https:// URL.")
            else:
                try:
                    supabase.table("agents").insert({
                        "name": name.strip(), "url": url.strip(),
                        "category": category.strip() or "General",
                        "icon": icon.strip() or "🤖",
                        "description": description.strip(), "enabled": enabled,
                    }).execute()
                    st.success("Agent added.")
                    st.rerun()
                except Exception as exc:
                    st.error("Could not add the agent. Check your database policies and try again.")

    with tab_edit:
        try:
            rows = admin_agents()
        except Exception:
            rows = []
            st.error("Could not load agent records.")
        if rows:
            choices = {f'{a["name"]} (ID {a["id"]})': a for a in rows}
            selected = st.selectbox("Select agent", list(choices))
            agent = choices[selected]
            with st.form(f'edit_{agent["id"]}'):
                e_name = st.text_input("Agent name *", value=agent["name"])
                e_url = st.text_input("Agent URL *", value=agent["url"])
                e_category = st.text_input("Category", value=agent.get("category") or "General")
                e_icon = st.text_input("Icon / emoji", value=agent.get("icon") or "🤖", max_chars=8)
                e_desc = st.text_area("Description", value=agent.get("description") or "")
                e_enabled = st.checkbox("Visible in directory", value=agent["enabled"])
                update = st.form_submit_button("Save changes", type="primary")
            if update:
                if not e_name.strip() or not valid_url(e_url):
                    st.error("Enter an agent name and a valid URL.")
                else:
                    try:
                        supabase.table("agents").update({
                            "name": e_name.strip(), "url": e_url.strip(),
                            "category": e_category.strip() or "General",
                            "icon": e_icon.strip() or "🤖",
                            "description": e_desc.strip(), "enabled": e_enabled,
                        }).eq("id", agent["id"]).execute()
                        st.success("Agent updated.")
                        st.rerun()
                    except Exception:
                        st.error("Could not update the agent. Check database permissions.")
            with st.popover("Delete agent"):
                st.warning(f'Permanently delete "{agent["name"]}"?')
                if st.button("Confirm delete", type="primary", key=f'del_{agent["id"]}'):
                    try:
                        supabase.table("agents").delete().eq("id", agent["id"]).execute()
                        st.success("Agent deleted.")
                        st.rerun()
                    except Exception:
                        st.error("Could not delete the agent.")
        else:
            st.info("No agent records found.")

st.divider()
st.caption("AI Agent Portal • Secure access via Supabase Authentication and Row Level Security")
