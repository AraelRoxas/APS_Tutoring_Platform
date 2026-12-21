import json
from copy import deepcopy

import streamlit as st
import pandas as pd

from repositories.course_repository import (
    load_all_courses, load_course, save_course, COURSE_LOCK
)

from models.course import (normalize_course_name, validate_course,
                           COURSE_CATEGORIES, COURSE_STATUSES)
from services.course_service import (
    get_course_by_id,
    get_course_statistics,
    get_course_table,
    filter_courses,
    add_course,
    delete_course
)

# ==========================================
# Initialize Knowledge Base
# ==========================================

if "knowledge_base_courses" not in st.session_state:

    try:

        with st.spinner("Loading course knowledge base..."):

            st.session_state[
                "knowledge_base_courses"
            ] = load_all_courses()

    except (ValueError, OSError) as error:

        st.error(f"Knowledge base loading failed: {error}")

        st.stop()

if "course_table_version" not in st.session_state:

    st.session_state[
        "course_table_version"
    ] = 0

courses = st.session_state["knowledge_base_courses"]


# ==========================================
# Reset Course Selection
# ==========================================

def reset_course_selection():

    st.session_state["course_table_version"] += 1


# ==========================================
# Edit Course Dialog
# ==========================================

@st.dialog("Edit Course", width="large")
def edit_course_dialog(course):
    course_id = course["course_id"]
    st.caption(f"Course ID: {course_id} | Schema: {course['schema_version']}")
    mode = st.radio("Editing Mode", ["Form", "Raw JSON"], horizontal=True,
                    key=f"edit_mode_{course_id}")
    st.caption("Save before switching modes. Unsaved input may be lost.")

    def lines(values):
        return "\n".join(values)

    def parse_lines(value):
        return list(dict.fromkeys(x.strip() for x in value.splitlines() if x.strip()))

    with st.form(f"edit_course_form_{course_id}_{mode}"):
        if mode == "Form":
            basic, content = st.tabs(["Basic Information", "Course Content"])
            with basic:
                name = st.text_input("Course Name", course["course_name"])
                name_en = st.text_input("English Course Name", course["course_name_en"] or "")
                legacy = course["legacy_reference"]
                major = st.text_input("Major (Legacy)", legacy.get("major") or "")
                legacy_category = st.text_input("Legacy Category", legacy.get("category") or "")
                category = course["course_category"]
                # Independent selectors; validate the combination on save.
                primary_options = [None, *COURSE_CATEGORIES]
                secondary_options = [None, *dict.fromkeys(
                    item for items in COURSE_CATEGORIES.values() for item in items)]
                left, right = st.columns(2)
                with left:
                    primary = st.selectbox("Primary Category", primary_options,
                        index=primary_options.index(category["primary"]),
                        format_func=lambda x: x or "Unclassified")
                with right:
                    secondary = st.selectbox("Secondary Category", secondary_options,
                        index=secondary_options.index(category["secondary"]),
                        format_func=lambda x: x or "Unclassified")
                tags = st.text_area("Course Tags", lines(course["course_tags"]))
                domains = st.text_area("Knowledge Domains", lines(course["knowledge_domains"]))
                aliases = st.text_area("Aliases", lines(course["aliases"]))
                verified = st.text_area("Verified Aliases", lines(course["verified_aliases"]))
                st.caption("Enter one item per line. Verified aliases are manually confirmed.")
                status = st.selectbox("Data Status", COURSE_STATUSES,
                    index=COURSE_STATUSES.index(course["data_status"]))
            with content:
                introduction = st.text_area("Course Introduction / Content",
                    course["course_introduction"] or "", height=180)
                mind_map_text = st.text_area("Mind Map (JSON array)",
                    json.dumps(course["mind_map"], ensure_ascii=False, indent=4), height=320)
        else:
            raw = st.text_area("Complete Course JSON",
                json.dumps(course, ensure_ascii=False, indent=4), height=520)
        st.caption("Course ID and schema version cannot be changed. Status is manually selected.")
        left, right = st.columns(2)
        with left:
            submitted = st.form_submit_button("Save Changes", type="primary", width="stretch")
        with right:
            cancelled = st.form_submit_button("Cancel", width="stretch")

    if cancelled:
        st.rerun()
    if not submitted:
        return

    try:
        if mode == "Raw JSON":
            candidate = json.loads(raw)
        else:
            candidate = deepcopy(course)
            candidate.update({
                "course_name": name.strip(),
                "course_name_en": name_en.strip() or None,
                "course_category": {**category, "primary": primary, "secondary": secondary},
                "course_tags": parse_lines(tags),
                "knowledge_domains": parse_lines(domains),
                "aliases": parse_lines(aliases),
                "verified_aliases": parse_lines(verified),
                "course_introduction": introduction.strip() or None,
                "mind_map": json.loads(mind_map_text),
                "data_status": status,
                "legacy_reference": {**legacy, "major": major.strip() or None,
                                     "category": legacy_category.strip() or None},
            })
        validate_edited_course(candidate, course)
        # Reject stale edits before writing (not a cross-process transaction).
        with COURSE_LOCK:
            if load_course(course_id) != course:
                raise ValueError("Course changed on disk. Cancel and refresh before editing.")
            saved = save_course(candidate)
        course.update(saved)
        reset_course_selection()
        st.session_state["knowledge_base_message"] = f"Course updated: {saved['course_name']} ({course_id})"
        st.rerun()
    except (ValueError, OSError, TypeError, KeyError) as error:
        st.error(f"Update failed: {error}")


def validate_edited_course(candidate, original):
    if not isinstance(candidate, dict):
        raise ValueError("Course JSON must be an object.")
    for key in ("course_id", "schema_version"):
        if candidate.get(key) != original[key]:
            raise ValueError(f"{key} cannot be changed.")
    validate_course(candidate)
    category = candidate["course_category"]
    if category["secondary"] is not None and category["secondary"] not in COURSE_CATEGORIES.get(category["primary"], []):
        raise ValueError("Secondary category does not belong to primary category.")
    for key in ("major", "category"):
        value = candidate["legacy_reference"].get(key)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"legacy_reference.{key} must be a string or null.")
    def require_text(item, key):
        if not isinstance(item.get(key), str) or not item[key].strip():
            raise ValueError(f"Mind map requires non-empty {key}.")
    for branch in candidate["mind_map"]:
        if not isinstance(branch, dict) or not isinstance(branch.get("children"), list):
            raise ValueError("Each mind map branch must contain a children array.")
        for key in ("topic", "topic_en"):
            require_text(branch, key)
        for child in branch["children"]:
            if not isinstance(child, dict):
                raise ValueError("Mind map child must be an object.")
            for key in ("name", "name_en"):
                require_text(child, key)
    json.dumps(candidate, allow_nan=False)


# ==========================================
# Delete Course Dialog
# ==========================================

@st.dialog("Delete Course")
def delete_course_dialog(course):

    course_id = course["course_id"]

    st.warning(
        f"Are you sure you want to delete "
        f"'{course['course_name']}'?"
    )

    st.write(
        f"Course ID: {course_id}"
    )

    st.caption(
        "The course will be moved to the "
        "deleted directory. "
        "The original JSON file will be preserved."
    )

    confirmed = st.checkbox(
        "I confirm the deletion.",
        key=f"confirm_delete_{course_id}"
    )

    delete_col, cancel_col = st.columns(2)

    with delete_col:

        if st.button(
            "Confirm Delete",
            type="primary",
            disabled=not confirmed,
            width="stretch",
            key=f"delete_confirm_{course_id}"
        ):

            try:

                delete_course(
                    courses=st.session_state[
                        "knowledge_base_courses"
                    ],
                    course_id=course_id
                )

                # Reset course table selection
                reset_course_selection()

                st.session_state[
                    "knowledge_base_message"
                ] = (
                    f"Course deleted: "
                    f"{course['course_name']}"
                )

                st.rerun()

            except (ValueError, OSError) as error:

                st.error(
                    f"Deletion failed: {error}"
                )

    with cancel_col:

        if st.button(
            "Cancel",
            width="stretch",
            key=f"cancel_delete_{course_id}"
        ):

            st.rerun()


# ==========================================
# Page Header
# ==========================================

title_col, refresh_col = st.columns([8, 2])

with title_col:

    st.title("课程知识库管理")

    st.caption("Course Knowledge Base Management")

with refresh_col:

    if st.button(
        "Refresh",
        icon=":material/refresh:",
        width="stretch",
        key="refresh_knowledge_base"
    ):

        try:

            with st.spinner("Refreshing knowledge base..."):

                refreshed_courses = load_all_courses()

                st.session_state[
                    "knowledge_base_courses"
                ] = refreshed_courses

            reset_course_selection()

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(f"Refresh failed: {error}")


# Display action message
message = st.session_state.pop(
    "knowledge_base_message",
    None
)

if message:

    st.success(message)

st.divider()

# ==========================================
# Knowledge Base Statistics
# ==========================================

statistics = get_course_statistics(courses)

col1, col2, col3, col4 = st.columns(4)

with col1:

    st.metric(
        "Total Courses",
        statistics["total_courses"]
    )

with col2:

    st.metric(
        "Total Aliases",
        statistics["total_aliases"]
    )

with col3:

    st.metric(
        "Pending Courses",
        statistics["pending_courses"]
    )

with col4:

    st.metric(
        "Completed Courses",
        statistics["completed_courses"]
    )

st.divider()


# ==========================================
# Functional Tabs
# ==========================================

(
    overview_tab,
    cleaning_tab,
    generation_tab,
    management_tab
) = st.tabs([
    "Overview",
    "Data Cleaning",
    "Course Generation",
    "Course Management"
])

# ==========================================
# Tab 1: Knowledge Base Overview
# ==========================================

with overview_tab:

    st.subheader("Knowledge Base Progress")

    total_courses = statistics["total_courses"]

    generated_courses = statistics["generated_courses"]

    reviewed_courses = statistics["reviewed_courses"]

    completed_courses = statistics["completed_courses"]

    review_progress = (
        reviewed_courses / total_courses
        if total_courses else 0.0
    )

    with st.container(border=True):

        st.markdown("**Generation Progress**")

        st.progress(
            float(statistics["generation_progress"]),
            text=f"{generated_courses} / {total_courses}"
        )

        st.markdown("**Review Progress**")

        st.progress(
            float(review_progress),
            text=f"{reviewed_courses} / {total_courses}"
        )

        st.markdown("**Completion Progress**")

        st.progress(
            float(statistics["completion_progress"]),
            text=f"{completed_courses} / {total_courses}"
        )

    st.divider()

    left_col, right_col = st.columns(2)

    with left_col:

        with st.container(border=True):

            st.markdown("**Course Status Distribution**")

            status_df = pd.DataFrame(
                [
                    {
                        "Status": status.capitalize(),
                        "Count": count
                    }
                    for status, count
                    in statistics["status_counts"].items()
                ]
            )

            st.bar_chart(
                status_df,
                x="Status",
                y="Count",
                horizontal=True
            )

    with right_col:

        with st.container(border=True):

            st.markdown("**Course Category Distribution**")

            category_df = pd.DataFrame(
                [
                    {
                        "Category": category,
                        "Count": count
                    }
                    for category, count
                    in statistics["category_distribution"].items()
                ]
            )

            if not category_df.empty:

                st.bar_chart(
                    category_df,
                    x="Category",
                    y="Count",
                    horizontal=True
                )

            else:

                st.info("No course categories available.")

    st.divider()

    st.subheader("Alias Statistics")

    alias_col1, alias_col2, alias_col3 = st.columns(3)

    total_aliases = statistics["total_aliases"]

    verified_aliases = statistics["verified_aliases"]

    verification_progress = (
        verified_aliases / total_aliases
        if total_aliases else 0.0
    )

    with alias_col1:

        st.metric(
            "Total Aliases",
            total_aliases
        )

    with alias_col2:

        st.metric(
            "Verified Aliases",
            verified_aliases
        )

    with alias_col3:

        st.metric(
            "Verification Progress",
            f"{verification_progress:.1%}"
        )

# ==========================================
# Tab 2: Data Cleaning
# ==========================================

with cleaning_tab:

    st.subheader("Data Quality Assessment")

    st.caption(
        "Detect and resolve course data quality issues."
    )

    cleaning_tasks = [
        "Course Name Validation",
        "Duplicate Course Detection",
        "Alias Conflict Detection",
        "Invalid Alias Detection",
        "Alias Verification"
    ]

    with st.container(border=True):

        for task in cleaning_tasks:

            task_col, status_col = st.columns([4, 1])

            with task_col:

                st.write(task)

            with status_col:

                st.caption("Pending")

    st.button(
        "Run Data Cleaning",
        icon=":material/cleaning_services:",
        type="primary",
        disabled=True,
        key="run_course_cleaning_button"
    )

    st.divider()

    st.subheader("Data Quality Issues")

    st.info("No data quality assessment available.")

# ==========================================
# Tab 3: Course Generation
# ==========================================

with generation_tab:

    st.subheader("Course Content Generation")

    st.caption(
        "Generate standardized APS course content."
    )

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Pending Generation",
            statistics["pending_courses"]
        )

    with col2:

        st.metric(
            "Generated Courses",
            statistics["generated_courses"]
        )

    with col3:

        st.metric(
            "Completed Courses",
            statistics["completed_courses"]
        )

    st.divider()

    st.markdown("**Content Generation Fields**")

    generation_fields = [
        "English Course Name",
        "Course Category",
        "Course Tags",
        "Knowledge Domains",
        "Course Introduction",
        "Mind Map"
    ]

    with st.container(border=True):

        for field in generation_fields:

            st.checkbox(
                field,
                value=True,
                disabled=True,
                key=f"generation_field_{field}"
            )

    st.button(
        "Generate Course Content",
        icon=":material/auto_awesome:",
        type="primary",
        disabled=True,
        key="generate_course_content_button"
    )

    st.divider()

    st.subheader("Pending Course List")

    pending_courses = filter_courses(
        courses,
        status="pending"
    )

    if pending_courses:

        pending_df = pd.DataFrame(
            get_course_table(pending_courses)
        )

        st.dataframe(
            pending_df[
                [
                    "Course ID",
                    "Course Name",
                    "Aliases",
                    "Data Status"
                ]
            ],
            hide_index=True,
            width="stretch",
            height=400
        )

    else:

        st.info("No pending courses.")


# ==========================================
# Tab 4: Course Management
# ==========================================

with management_tab:

    st.subheader("Standard Course Management")

    # ======================================
    # Add New Course
    # ======================================

    with st.expander(
        "Add New Course",
        icon=":material/add_circle:",
        expanded=False
    ):

        with st.form(
            "add_course_form",
            clear_on_submit=True
        ):

            new_course_name = st.text_input(
                "Course Name",
                placeholder="请输入标准课程名称"
            )

            submitted = st.form_submit_button(
                "Create Course",
                icon=":material/add:",
                type="primary"
            )

            if submitted:

                try:

                    new_course = add_course(
                        courses=courses,
                        course_name=new_course_name
                    )

                    st.session_state[
                        "knowledge_base_message"
                    ] = (
                        f"Course created: "
                        f"{new_course['course_name']} "
                        f"({new_course['course_id']})"
                    )

                    reset_course_selection()

                    st.rerun()

                except (ValueError, OSError) as error:

                    st.error(
                        f"Course creation failed: {error}"
                    )

    st.divider()

    # ======================================
    # Search and Filter
    # ======================================

    search_col, filter_col = st.columns([7, 3])

    with search_col:

        search_text = st.text_input(
            "Search Course",
            placeholder="Search course name or alias...",
            label_visibility="collapsed",
            key="knowledge_base_course_search",
            on_change=reset_course_selection
        )

    with filter_col:

        status_filter = st.selectbox(
            "Data Status",
            options=[
                "All",
                "pending",
                "generated",
                "reviewed",
                "completed"
            ],
            format_func=lambda value: value.capitalize(),
            label_visibility="collapsed",
            key="knowledge_base_status_filter",
            on_change=reset_course_selection
        )

    filtered_courses = filter_courses(
        courses=courses,
        search_text=search_text,
        status=(
            None
            if status_filter == "All"
            else status_filter
        )
    )

    st.caption(
        f"Showing {len(filtered_courses)} "
        f"of {len(courses)} courses"
    )

    # ======================================
    # Course List
    # ======================================

    table_columns = [
        "Course ID", "Course Name", "Course Name EN", "Major",
        "Course Category", "Tags", "Knowledge Domains", "Content",
        "Mind Map", "Data Status", "Aliases"
    ]

    def format_mind_map(mind_map):
        branches = []
        for branch in mind_map or []:
            if not isinstance(branch, dict):
                branches.append(str(branch))
                continue
            topic = " / ".join(filter(None, [
                branch.get("topic"), branch.get("topic_en")
            ]))
            children = []
            for child in branch.get("children", []):
                if isinstance(child, dict):
                    children.append(" / ".join(filter(None, [
                        child.get("name"), child.get("name_en")
                    ])))
                else:
                    children.append(str(child))
            branches.append(f"{topic}: {', '.join(children)}" if children else topic)
        return " | ".join(branches)

    def format_aliases(course):
        aliases = []
        seen = {normalize_course_name(course["course_name"])}
        for alias in course.get("aliases", []) + course.get("verified_aliases", []):
            normalized = normalize_course_name(alias)
            if normalized and normalized not in seen:
                aliases.append(alias)
                seen.add(normalized)
        return "; ".join(aliases)

    course_rows = []
    for course in filtered_courses:
        category = course.get("course_category") or {}
        course_rows.append({
            "Course ID": course["course_id"],
            "Course Name": course["course_name"],
            "Course Name EN": course.get("course_name_en") or "",
            "Major": (course.get("legacy_reference") or {}).get("major") or "",
            "Course Category": " / ".join(filter(None, [
                category.get("primary"), category.get("secondary")
            ])),
            "Tags": "; ".join(course.get("course_tags", [])),
            "Knowledge Domains": "; ".join(course.get("knowledge_domains", [])),
            "Content": course.get("course_introduction") or "",
            "Mind Map": format_mind_map(course.get("mind_map", [])),
            "Data Status": course["data_status"],
            "Aliases": format_aliases(course)
        })

    course_df = pd.DataFrame(course_rows, columns=table_columns)

    # ======================================
    # Selectable Course Table and Actions
    # ======================================

    table_col, actions_col = st.columns([7, 3])

    with table_col:

        table_event = st.dataframe(
            course_df,
            hide_index=True,
            width="stretch",
            height=500,

            key=(
                "knowledge_base_course_table_"
                + str(
                    st.session_state[
                        "course_table_version"
                    ]
                )
            ),

            on_select="rerun",

            selection_mode="single-row",

            column_config={
                "Course ID": st.column_config.TextColumn(width="small"),
                "Course Name": st.column_config.TextColumn(width="medium"),
                "Content": st.column_config.TextColumn(width="large"),
                "Mind Map": st.column_config.TextColumn(width="large"),
                "Aliases": st.column_config.TextColumn(width="large")
            }
        )

    selected_course = None
    selected_rows = table_event.selection.rows

    if selected_rows:
        selected_index = selected_rows[0]

        if 0 <= selected_index < len(course_df):
            selected_course_id = course_df.iloc[selected_index]["Course ID"]
            selected_course = get_course_by_id(courses, selected_course_id)

    with actions_col:
        with st.container(border=True):
            st.subheader("Course Actions")

            if selected_course is None:
                st.info("Select a course from the table.")

            else:
                st.write(selected_course["course_name"])
                st.caption(f"Course ID: {selected_course['course_id']}")
                st.write(f"Status: {selected_course['data_status'].capitalize()}")
                st.write("Aliases:", format_aliases(selected_course) or "—")

            st.divider()

            if st.button(
                "Edit Course",
                icon=":material/edit:",
                width="stretch",
                disabled=selected_course is None,
                key="edit_selected_course"
            ):
                edit_course_dialog(selected_course)

            if st.button(
                "Delete Course",
                icon=":material/delete:",
                width="stretch",
                disabled=selected_course is None,
                key="delete_selected_course"
            ):
                delete_course_dialog(selected_course)

            if selected_course is not None:
                with st.expander("Course Details", expanded=False):
                    st.write("Major:", (selected_course.get("legacy_reference") or {}).get("major") or "—")
                    st.write("Tags:", "; ".join(selected_course.get("course_tags", [])) or "—")
                    st.write("Knowledge Domains:", "; ".join(selected_course.get("knowledge_domains", [])) or "—")
                    st.markdown("**Content**")
                    st.write(selected_course.get("course_introduction") or "—")
                    st.markdown("**Mind Map**")
                    for branch in selected_course.get("mind_map", []):
                        st.write(format_mind_map([branch]))


# ==========================================
# Debug Output
# ==========================================

st.divider()

st.subheader("Output — JSON")

with st.expander(
    "查看课程知识库原始数据",
    expanded=False
):

    if courses:

        course_options = {
            course["course_id"]:
                course["course_name"]
            for course in courses
        }

        selected_course_id = st.selectbox(
            "Select Course",
            options=list(course_options.keys()),
            format_func=lambda course_id: (
                f"{course_id} | "
                f"{course_options[course_id]}"
            ),
            key="knowledge_base_debug_course"
        )

        selected_course = get_course_by_id(
            courses,
            selected_course_id
        )

        if selected_course is not None:

            st.json(selected_course)

    else:

        st.info("No course JSON data available.")

