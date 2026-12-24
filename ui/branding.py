
import streamlit as st

from ui.theme import ASSETS_DIR


# ==========================================
# Application Identity
# ==========================================

APP_NAME = "APS 辅导平台"

APP_SHORT_NAME = "APS 辅导平台"

APP_SUBTITLE = "APS Tutoring Platform"

APP_DESCRIPTION = "学术准备与知识管理"

APP_VERSION = "1.0.0"

LOGO_FILE = ASSETS_DIR / "logo.svg"


# ==========================================
# Sidebar Branding
# ==========================================

def render_sidebar_branding():

    with st.sidebar:

        logo_col, title_col = st.columns(
            [1, 4],
            gap="small",
            vertical_alignment="center"
        )

        with logo_col:

            if LOGO_FILE.is_file():

                st.image(
                    LOGO_FILE.read_text(
                        encoding="utf-8"
                    ),
                    width=44
                )

            else:

                st.warning("Logo 文件缺失")

        with title_col:

            st.html(
                f"""
                <div class="aps-brand-content">

                    <div class="aps-brand-title">
                        {APP_SHORT_NAME}
                    </div>

                    <div class="aps-brand-subtitle">
                        {APP_SUBTITLE}
                    </div>

                </div>
                """
            )

        st.html(
            """
            <div class="aps-brand-divider"></div>

            <div class="aps-navigation-label">
                WORKSPACE
            </div>
            """
        )
# ==========================================
# Sidebar Footer
# ==========================================

def render_sidebar_footer():

    with st.sidebar:

        st.html(
            f"""
            <div class="aps-sidebar-footer">

                <div class="aps-footer-version">
                    版本 {APP_VERSION}
                </div>

            </div>
            """
        )
