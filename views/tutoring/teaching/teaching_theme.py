
import streamlit as st


# ==========================================
# 1. Theme Constants
# ==========================================

TEACHING_COLORS = {
    "background": "#F4F7FC",
    "surface": "#FFFFFF",
    "primary": "#2563EB",
    "heading": "#17365D",
    "text": "#334155",
    "secondary_text": "#64748B",
    "border": "#DCE5F0",
    "light_blue": "#E8F0FC",
}

REFERENCE_WIDTH = 1920
REFERENCE_HEIGHT = 1080


# ==========================================
# 2. Teaching Theme CSS
# ==========================================

TEACHING_THEME_CSS = """
<style>

/* ========================================
   Theme Variables
   ======================================== */

.st-key-aps_teaching_canvas {
    --aps-background: #F4F7FC;
    --aps-surface: #FFFFFF;
    --aps-primary: #2563EB;
    --aps-heading: #17365D;
    --aps-text: #334155;
    --aps-secondary: #64748B;
    --aps-border: #DCE5F0;
    --aps-light-blue: #E8F0FC;

    --aps-title-size: clamp(26px, 2.2vw, 42px);
    --aps-card-title-size: clamp(17px, 1.35vw, 26px);
    --aps-body-size: clamp(14px, 1.05vw, 20px);
    --aps-en-size: clamp(12px, 0.85vw, 16px);

    background: var(--aps-background);
    border-radius: 12px;
    padding: clamp(12px, 1.5vw, 28px);
    box-sizing: border-box;
    color: var(--aps-text);
}


/* ========================================
   Slide Header
   ======================================== */

.st-key-aps_teaching_canvas .aps-slide-brand {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--aps-border);
    font-size: var(--aps-en-size);
    font-weight: 600;
    color: var(--aps-heading);
}

.st-key-aps_teaching_canvas .aps-slide-phase {
    color: var(--aps-secondary);
    text-align: right;
}

.st-key-aps_teaching_canvas .aps-slide-title {
    color: var(--aps-heading);
    font-size: var(--aps-title-size);
    font-weight: 750;
    line-height: 1.2;
    margin-top: 12px;
}

.st-key-aps_teaching_canvas .aps-slide-title-en {
    color: var(--aps-secondary);
    font-size: clamp(15px, 1.2vw, 23px);
    line-height: 1.3;
    margin-top: 4px;
}

.st-key-aps_teaching_canvas .aps-title-accent {
    width: 58px;
    height: 4px;
    background: var(--aps-primary);
    border-radius: 4px;
    margin-top: 12px;
    margin-bottom: 8px;
}

.st-key-aps_teaching_canvas .aps-slide-subtitle {
    font-size: var(--aps-body-size);
    color: var(--aps-text);
    margin-top: 8px;
}


/* ========================================
   Bilingual Text
   ======================================== */

.st-key-aps_teaching_canvas .aps-text-cn {
    color: var(--aps-text);
    font-size: var(--aps-body-size);
    line-height: 1.5;
    overflow-wrap: anywhere;
}

.st-key-aps_teaching_canvas .aps-text-en {
    color: var(--aps-secondary);
    font-size: var(--aps-en-size);
    line-height: 1.4;
    margin-top: 4px;
    overflow-wrap: anywhere;
}

.st-key-aps_teaching_canvas .aps-bilingual-text {
    margin-bottom: 4px;
}


/* ========================================
   Cards
   ======================================== */

.st-key-aps_teaching_canvas
[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--aps-surface);
    border-color: var(--aps-border);
    border-radius: 12px;
}

.st-key-aps_teaching_canvas .aps-card-title {
    font-size: var(--aps-card-title-size);
    font-weight: 700;
    line-height: 1.3;
    color: var(--aps-heading);
    overflow-wrap: anywhere;
}

.st-key-aps_teaching_canvas .aps-card-title-en {
    font-size: var(--aps-en-size);
    line-height: 1.35;
    color: var(--aps-secondary);
    margin-top: 4px;
    margin-bottom: 8px;
}

.st-key-aps_teaching_canvas .aps-card-icon {
    font-size: clamp(22px, 2vw, 36px);
    line-height: 1.2;
    color: var(--aps-primary);
}


/* ========================================
   Process Steps
   ======================================== */

.st-key-aps_teaching_canvas .aps-step-number {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 38px;
    height: 38px;
    padding: 0 8px;
    border-radius: 50px;
    background: var(--aps-light-blue);
    color: var(--aps-primary);
    font-size: 17px;
    font-weight: 700;
}


/* ========================================
   Bullet Lists
   ======================================== */

.st-key-aps_teaching_canvas .aps-bullet-list {
    padding-left: 24px;
    margin: 0;
}

.st-key-aps_teaching_canvas .aps-bullet-item {
    margin-bottom: 12px;
    padding-left: 4px;
}

.st-key-aps_teaching_canvas .aps-bullet-item::marker {
    color: var(--aps-primary);
}


/* ========================================
   Teaching Tables
   ======================================== */

.st-key-aps_teaching_canvas .aps-table-wrapper {
    width: 100%;
    overflow-x: auto;
}

.st-key-aps_teaching_canvas .aps-teaching-table {
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    table-layout: fixed;
    background: var(--aps-surface);
    font-size: var(--aps-body-size);
}

.st-key-aps_teaching_canvas .aps-teaching-table th {
    background: var(--aps-heading);
    color: #FFFFFF;
    padding: 12px;
    text-align: left;
    overflow-wrap: anywhere;
}

.st-key-aps_teaching_canvas .aps-teaching-table td {
    padding: 10px 12px;
    border-bottom: 1px solid var(--aps-border);
    color: var(--aps-text);
    vertical-align: top;
    overflow-wrap: anywhere;
}

.st-key-aps_teaching_canvas
.aps-teaching-table tr:nth-child(even) td {
    background: #F8FAFC;
}


/* ========================================
   Callouts
   ======================================== */

.st-key-aps_teaching_canvas .aps-callout {
    padding: 12px 18px;
    border-radius: 8px;
    border-left: 4px solid var(--aps-primary);
    background: var(--aps-light-blue);
}

.st-key-aps_teaching_canvas .aps-callout-title {
    font-size: var(--aps-card-title-size);
    font-weight: 700;
    color: var(--aps-heading);
    margin-bottom: 4px;
}

.st-key-aps_teaching_canvas .aps-callout-info {
    background: #E8F0FC;
    border-left-color: #2563EB;
}

.st-key-aps_teaching_canvas .aps-callout-tip {
    background: #EAF6F0;
    border-left-color: #22A06B;
}

.st-key-aps_teaching_canvas .aps-callout-important {
    background: #17365D;
    border-left-color: #2563EB;
}

.st-key-aps_teaching_canvas
.aps-callout-important .aps-callout-title,
.st-key-aps_teaching_canvas
.aps-callout-important .aps-text-cn {
    color: #FFFFFF;
}

.st-key-aps_teaching_canvas
.aps-callout-important .aps-text-en {
    color: #DCE7F5;
}

.st-key-aps_teaching_canvas .aps-callout-warning {
    background: #FFF4E5;
    border-left-color: #E6A23C;
}


/* ========================================
   Mind Maps
   ======================================== */

.st-key-aps_teaching_canvas .aps-mind-map {
    width: 100%;
    padding: 12px 0;
}

.st-key-aps_teaching_canvas .aps-mind-map-root {
    width: fit-content;
    max-width: 100%;
    margin: 0 auto 24px;
    padding: 14px 28px;
    background: var(--aps-heading);
    color: #FFFFFF;
    font-size: var(--aps-card-title-size);
    font-weight: 700;
    text-align: center;
    border-radius: 10px;
}

.st-key-aps_teaching_canvas
.aps-mind-map-root .aps-text-en {
    color: #DCE7F5;
}

.st-key-aps_teaching_canvas .aps-mind-map-branches {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: flex-start;
    gap: 16px;
}

.st-key-aps_teaching_canvas .aps-mind-map-branch {
    flex: 1 1 180px;
    min-width: 0;
    position: relative;
}

.st-key-aps_teaching_canvas .aps-mind-map-branch::before {
    content: "";
    position: absolute;
    top: -16px;
    left: 50%;
    height: 16px;
    border-left: 2px solid #B5C9E1;
}

.st-key-aps_teaching_canvas .aps-mind-map-topic {
    padding: 12px;
    border-radius: 8px;
    background: var(--aps-light-blue);
    color: var(--aps-heading);
    font-weight: 700;
    text-align: center;
}

.st-key-aps_teaching_canvas .aps-mind-map-child {
    margin-top: 8px;
    padding: 10px;
    background: var(--aps-surface);
    border: 1px solid var(--aps-border);
    border-radius: 6px;
    text-align: center;
}


/* ========================================
   Images
   ======================================== */

.st-key-aps_teaching_canvas
[data-testid="stImage"] img {
    max-width: 100%;
    max-height: 30vh;
    object-fit: contain;
}


/* ========================================
   Slide Footer
   ======================================== */

.st-key-aps_teaching_canvas .aps-slide-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 10px 18px;
    background: var(--aps-heading);
    color: #FFFFFF;
    border-radius: 8px;
    font-size: var(--aps-en-size);
}


/* ========================================
   Compact Viewport
   ======================================== */

@media (max-height: 850px) {

    .st-key-aps_teaching_canvas {
        padding: 12px 18px;

        --aps-title-size: clamp(24px, 2vw, 34px);
        --aps-card-title-size: clamp(16px, 1.2vw, 22px);
        --aps-body-size: clamp(13px, 1vw, 17px);
        --aps-en-size: clamp(11px, 0.8vw, 14px);
    }

    .st-key-aps_teaching_canvas .aps-slide-title {
        margin-top: 8px;
    }

    .st-key-aps_teaching_canvas .aps-bullet-item {
        margin-bottom: 6px;
    }

    .st-key-aps_teaching_canvas .aps-callout {
        padding: 8px 14px;
    }

    .st-key-aps_teaching_canvas
    [data-testid="stImage"] img {
        max-height: 24vh;
    }
}


/* ========================================
   Responsive Card Grid
   ======================================== */

.st-key-aps_teaching_canvas .aps-card-grid {
    display: grid;
    gap: clamp(8px, 1vw, 18px);
    align-items: stretch;
    grid-auto-rows: 1fr;
    width: 100%;
    min-width: 0;
}

.st-key-aps_teaching_canvas .aps-grid-cols-1 {
    grid-template-columns: minmax(0, 1fr);
    grid-auto-rows: auto;
}

.st-key-aps_teaching_canvas .aps-grid-cols-2 {
    grid-template-columns: repeat(2, minmax(0, 1fr));
}

.st-key-aps_teaching_canvas .aps-grid-cols-3 {
    grid-template-columns: repeat(3, minmax(0, 1fr));
}

.st-key-aps_teaching_canvas .aps-grid-cols-4 {
    grid-template-columns: repeat(4, minmax(0, 1fr));
}

.st-key-aps_teaching_canvas .aps-grid-cols-5 {
    grid-template-columns: repeat(5, minmax(0, 1fr));
}


/* ========================================
   Equal Height Cards
   ======================================== */

.st-key-aps_teaching_canvas .aps-teaching-card {
    display: flex;
    flex-direction: column;
    gap: 6px;

    min-width: 0;
    height: 100%;

    padding: clamp(10px, 1.1vw, 20px);

    background: var(--aps-surface);
    border: 1px solid var(--aps-border);
    border-radius: 12px;

    box-sizing: border-box;
    overflow-wrap: anywhere;
}

.st-key-aps_teaching_canvas .aps-card-description {
    flex: 1;
    min-width: 0;
}

.st-key-aps_teaching_canvas
.aps-teaching-card .aps-card-title-en {
    margin-top: 0;
    margin-bottom: 4px;
}


/* ========================================
   Compact Five Column Grid
   ======================================== */

.st-key-aps_teaching_canvas
.aps-compact-grid .aps-teaching-card {
    padding: clamp(8px, 0.8vw, 15px);
    gap: 5px;
}

.st-key-aps_teaching_canvas
.aps-compact-grid .aps-card-title {
    font-size: clamp(16px, 1.2vw, 23px);
}

.st-key-aps_teaching_canvas
.aps-compact-grid .aps-text-cn {
    font-size: clamp(14px, 0.95vw, 18px);
    line-height: 1.45;
}

.st-key-aps_teaching_canvas
.aps-compact-grid .aps-text-en {
    font-size: clamp(12px, 0.75vw, 14px);
    line-height: 1.35;
}


/* ========================================
   Process Grid
   ======================================== */

.st-key-aps_teaching_canvas
.aps-process-grid .aps-teaching-card {
    border-top: 4px solid var(--aps-primary);
}

.st-key-aps_teaching_canvas
.aps-process-grid .aps-step-number {
    align-self: flex-start;
    margin-bottom: 6px;
}


/* ========================================
   Card Illustrations
   ======================================== */

.st-key-aps_teaching_canvas .aps-card-asset {
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
}

.st-key-aps_teaching_canvas .aps-card-asset img {
    display: block;
    width: 100%;
    max-height: 16vh;
    object-fit: contain;
}


/* ========================================
   Stacked Resource Cards
   ======================================== */

.st-key-aps_teaching_canvas
.aps-stacked-grid .aps-teaching-card {
    padding: 10px 14px;
    gap: 4px;
}

.st-key-aps_teaching_canvas
.aps-stacked-grid .aps-card-icon {
    font-size: 22px;
}


/* ========================================
   Reduce Streamlit Internal Spacing
   ======================================== */

.st-key-aps_teaching_canvas
[data-testid="stVerticalBlock"] {
    gap: clamp(6px, 0.7vh, 12px);
}

.st-key-aps_teaching_canvas
[data-testid="stHorizontalBlock"] {
    align-items: stretch;
}


/* ========================================
   Short Viewport Adaptation
   ======================================== */

@media (max-height: 850px) {

    .st-key-aps_teaching_canvas .aps-card-grid {
        gap: 8px;
    }

    .st-key-aps_teaching_canvas .aps-teaching-card {
        padding: 10px;
        gap: 4px;
    }

    .st-key-aps_teaching_canvas .aps-card-asset img {
        max-height: 12vh;
    }

    .st-key-aps_teaching_canvas .aps-step-number {
        min-width: 30px;
        height: 30px;
        font-size: 14px;
    }
}


/* ========================================
   Narrow Screen Fallback
   ======================================== */

@media (max-width: 1100px) {

    .st-key-aps_teaching_canvas .aps-grid-cols-5 {
        grid-template-columns:
            repeat(3, minmax(0, 1fr));
    }

    .st-key-aps_teaching_canvas .aps-grid-cols-4 {
        grid-template-columns:
            repeat(2, minmax(0, 1fr));
    }
}

@media (max-width: 700px) {

    .st-key-aps_teaching_canvas .aps-card-grid {
        grid-template-columns: minmax(0, 1fr);
        grid-auto-rows: auto;
    }
}


/* ========================================
   Common Navigation Page Indicator
   ======================================== */

.aps-navigation-page {
    display: flex;
    align-items: center;
    justify-content: center;

    min-height: 38px;

    color: #17365D;
    font-size: 19px;
    font-weight: 700;

    font-variant-numeric: tabular-nums;
}


/* ========================================
   Teacher Navigation
   ======================================== */

.st-key-aps_teacher_navigation {
    padding: 14px 18px;

    background: #FFFFFF;

    border: 1px solid #DCE5F0;
    border-radius: 12px;
}

.st-key-aps_teacher_navigation
[data-testid="stVerticalBlock"] {
    gap: 10px;
}


/* ========================================
   Presentation Navigation
   ======================================== */

.st-key-aps_presentation_slide_navigation {
    padding: 8px 16px;

    background: #17365D;

    border-radius: 8px;
}

.st-key-aps_presentation_slide_navigation
.aps-navigation-page {
    color: #FFFFFF;

    font-size: 20px;
    font-weight: 700;
}

.st-key-aps_presentation_slide_navigation
button {
    background: transparent;

    color: #FFFFFF;

    border: 1px solid transparent;
    border-radius: 6px;

    font-weight: 600;
}

.st-key-aps_presentation_slide_navigation
button:hover {
    background: #294B75;

    color: #FFFFFF;

    border-color: #527EB7;
}

.st-key-aps_presentation_slide_navigation
button:disabled {
    background: transparent;

    color: #8196B0;

    border-color: transparent;

    opacity: 0.6;
}

.st-key-aps_presentation_slide_navigation
[data-testid="stHorizontalBlock"] {
    align-items: center;
}

.st-key-aps_presentation_slide_navigation
[data-testid="stVerticalBlock"] {
    gap: 4px;
}


/* ========================================
   Compact Navigation
   ======================================== */

@media (max-height: 850px) {

    .st-key-aps_presentation_slide_navigation {
        padding: 4px 10px;
    }

    .st-key-aps_presentation_slide_navigation
    .aps-navigation-page {
        min-height: 32px;
        font-size: 16px;
    }
}


/* ========================================
   Compact Presentation Header
   ======================================== */

.st-key-aps_presentation_header {
    background: #FFFFFF;

    border: 1px solid #DCE5F0;
    border-radius: 8px;

    padding: 6px 14px;
}

.st-key-aps_presentation_header
[data-testid="stVerticalBlock"] {
    gap: 2px;
}

.st-key-aps_presentation_header
[data-testid="stHorizontalBlock"] {
    align-items: center;
}

.st-key-aps_presentation_header
[data-testid="stCaptionContainer"] {
    font-size: 12px;
    color: #64748B;
}

.st-key-aps_presentation_header
[data-testid="stRadio"] {
    margin: 0;
}

.st-key-aps_presentation_header button {
    min-height: 34px;
    font-size: 13px;
}


/* ========================================
   Presentation Stage
   ======================================== */

.st-key-aps_presentation_stage {
    width: 100%;
    min-width: 0;

    box-sizing: border-box;
}

.st-key-aps_presentation_stage
[data-testid="stVerticalBlock"] {
    gap: clamp(5px, 0.8vh, 12px);
}


/* ========================================
   Presentation Canvas
   ======================================== */

.st-key-aps_presentation_stage
.st-key-aps_teaching_canvas {

    width: 100%;
    min-width: 0;

    min-height: calc(100dvh - 180px);

    height: auto;
    max-height: none;

    padding: clamp(12px, 1.4vw, 26px);

    box-sizing: border-box;

    overflow: visible;

    background: #FFFFFF;

    border: 1px solid #DCE5F0;
    border-radius: 10px;
}


/* ========================================
   Presentation Slide Header
   ======================================== */

.st-key-aps_presentation_stage
.aps-slide-brand {
    font-size: clamp(11px, 0.8vw, 15px);
    margin-bottom: 8px;
}

.st-key-aps_presentation_stage
.aps-slide-title {
    font-size: clamp(28px, 2.5vw, 46px);
    line-height: 1.2;
    margin-top: 4px;
    margin-bottom: 4px;
}

.st-key-aps_presentation_stage
.aps-slide-title-en {
    font-size: clamp(14px, 1.2vw, 23px);
    line-height: 1.3;
    margin-bottom: 6px;
}

.st-key-aps_presentation_stage
.aps-title-accent {
    margin-top: 6px;
    margin-bottom: 8px;
}

.st-key-aps_presentation_stage
.aps-slide-subtitle {
    margin-top: 4px;
    margin-bottom: 4px;
}


/* ========================================
   Presentation Navigation
   ======================================== */

.st-key-aps_presentation_stage
.st-key-aps_presentation_slide_navigation {

    width: 100%;

    box-sizing: border-box;

    margin-top: 0;

    padding: 6px 14px;

    background: #17365D;
    border-radius: 8px;
}

.st-key-aps_presentation_stage
.st-key-aps_presentation_slide_navigation
button {
    min-height: 32px;
}


/* ========================================
   Short Viewport Adaptation
   ======================================== */

@media (max-height: 850px) {

    .st-key-aps_presentation_header {
        padding: 4px 10px;
    }

    .st-key-aps_presentation_stage
    .st-key-aps_teaching_canvas {
        min-height: calc(100dvh - 160px);
        padding: 12px;
    }

    .st-key-aps_presentation_stage
    .aps-slide-title {
        font-size: clamp(24px, 2.1vw, 36px);
    }

    .st-key-aps_presentation_stage
    .aps-slide-title-en {
        font-size: clamp(13px, 1vw, 18px);
    }

    .st-key-aps_presentation_stage
    .aps-title-accent {
        margin-top: 4px;
        margin-bottom: 6px;
    }

    .st-key-aps_presentation_stage
    .st-key-aps_presentation_slide_navigation {
        padding: 4px 10px;
    }
}


/* ========================================
   Narrow Screen Fallback
   ======================================== */

@media (max-width: 1000px) {

    .st-key-aps_presentation_stage
    .st-key-aps_teaching_canvas {
        min-height: 0;
        height: auto;
    }
}


</style>
"""


# ==========================================
# 3. Apply Teaching Theme
# ==========================================

def apply_teaching_theme() -> None:
    """Apply scoped CSS to the teaching canvas."""

    st.html(TEACHING_THEME_CSS)
