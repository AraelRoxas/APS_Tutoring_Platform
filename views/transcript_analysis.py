
import streamlit as st
from st_aggrid import (
    AgGrid,
    GridOptionsBuilder,
    DataReturnMode
)

from services.student_service import (
    get_student_by_id
)

from repositories.transcript_repository import (
    load_transcript_analysis
)

from services.transcript_service import (
    get_transcript_table,
    get_transcript_statistics
)

import pandas as pd

from repositories.transcript_repository import (
    save_transcript_analysis
)

from services.transcript_service import (
    create_empty_transcript,
    update_transcript_courses
)

# ==========================================
# Page Navigation
# ==========================================

if st.button(
    "返回学生详情",
    icon=":material/arrow_back:"
):

    st.switch_page(
        "views/student_detail.py"
    )


# ==========================================
# Get Selected Student
# ==========================================

student_id = st.session_state.get(
    "selected_student_id"
)

students = st.session_state.get(
    "students", []
)

student = get_student_by_id(
    students,
    student_id
)

if student is None:

    st.warning("请先选择学生。")

    st.stop()


# ==========================================
# Page Header
# ==========================================

st.title("学生成绩单分析")

st.caption("Transcript Analysis")

st.divider()


# ==========================================
# Load Transcript Analysis
# ==========================================

try:

    transcript = load_transcript_analysis(
        student
    )
    # Initialize an empty transcript for new students
    if transcript is None:

        transcript = create_empty_transcript(student)
except (ValueError, OSError) as error:

    st.error(
        f"成绩单读取失败：{error}"
    )

    st.stop()


# ==========================================
# Student Overview
# ==========================================

with st.container(border=True):

    student_code = student.get("student_code")

    display_name = (
        f"{student['name']} ({student_code})"
        if student_code
        else student["name"]
    )

    st.subheader(display_name)

    st.write(f"专业：{student['major']}")

    st.divider()

    statistics = get_transcript_statistics(
        transcript or {}
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Courses",
        statistics["total_courses"]
    )

    col2.metric(
        "Classified Courses",
        statistics["classified_courses"]
    )

    col3.metric(
        "Classification Progress",
        f"{statistics['classification_progress']:.1%}"
    )


# ==========================================
# Editable Transcript Table
# ==========================================

st.subheader("Course Analysis")

# Define standard table columns
TABLE_COLUMNS = [
    "Course No.",
    "Course Name",
    "Grade",
    "Course Category",
    "Course Tags",
    "Knowledge Domain",
    "Course Commonality",
    "Course Introduction",
    "Mind Map"
]

# Convert transcript data to DataFrame
table = get_transcript_table(transcript)

df = pd.DataFrame(
    table,
    columns=TABLE_COLUMNS
)

# Set explicit column data types
df["Course No."] = df["Course No."].astype("Int64")

for column in TABLE_COLUMNS[1:]:

    df[column] = df[column].astype("string")

# Initialize editor version
editor_version_key = (
    f"transcript_editor_version_{student_id}"
)

if editor_version_key not in st.session_state:

    st.session_state[editor_version_key] = 0

# ==========================================
# Initialize Transcript Draft
# ==========================================

draft_key = f"transcript_draft_{student_id}"

INPUT_COLUMNS = [
    "Course No.",
    "Course Name",
    "Grade"
]

if draft_key not in st.session_state:

    st.session_state[draft_key] = df[
        INPUT_COLUMNS
    ].copy()

    # Initialize one empty row for new students
    if st.session_state[draft_key].empty:

        st.session_state[draft_key] = pd.DataFrame(
            [{
                "Course No.": None,
                "Course Name": "",
                "Grade": ""
            }]
        )

# ==========================================
# Transcript Display Mode
# ==========================================

display_mode = st.segmented_control(
    label="Display Mode",
    options=[
        "Transcript Input",
        "Transcript Analysis"
    ],
    default="Transcript Input",
    selection_mode="single",
    label_visibility="collapsed",
    key=f"transcript_mode_{student_id}"
) or "Transcript Input"



# ==========================================
# Transcript Input Mode
# ==========================================

if display_mode == "Transcript Input":

    # Load current draft
    input_df = st.session_state[draft_key].copy()

    # Normalize grid data types
    input_df["Course No."] = (
        input_df["Course No."].astype(object)
    )

    for column in ["Course Name", "Grade"]:

        input_df[column] = (
            input_df[column]
            .fillna("")
            .astype(str)
        )

    # ======================================
    # Grid Configuration
    # ======================================

    gb = GridOptionsBuilder.from_dataframe(
        input_df
    )

    gb.configure_default_column(
        editable=True,
        sortable=False,
        filter=False,
        resizable=True
    )

    gb.configure_column(
        "Course No.",
        editable=False,
        hide=True
    )

    gb.configure_column(
        "Course Name",
        editable=True,
        flex=4,
        cellEditor="agTextCellEditor",
        cellDataType="text"
    )

    gb.configure_column(
        "Grade",
        editable=True,
        flex=1,
        cellEditor="agTextCellEditor",
        cellDataType="text"
    )

    # Enable multiple row selection
    gb.configure_grid_options(
        singleClickEdit=True,
        stopEditingWhenCellsLoseFocus=True,
        enterNavigatesVertically=True,
        enterNavigatesVerticallyAfterEdit=True,
        suppressMovableColumns=True
    )

    # ======================================
    # Create Editable Grid
    # ======================================

    grid_response = AgGrid(
        input_df,
        gridOptions=gb.build(),
        height=600,
        data_return_mode=DataReturnMode.AS_INPUT,
        update_on=["cellValueChanged"],
        allow_unsafe_jscode=False,
        key=(
            f"transcript_editor_{student_id}_"
            f"{st.session_state[editor_version_key]}"
        )
    )

    # Get edited course data
    edited_df = pd.DataFrame(
        grid_response["data"]
    ).reindex(
        columns=INPUT_COLUMNS
    )

    # Save current draft
    st.session_state[draft_key] = (
        edited_df.copy()
    )

    # ======================================
    # Grid Actions
    # ======================================

    count_col, add_col, space_col = st.columns(
        [1.2, 1.5, 6]
    )

    with count_col:

        rows_to_add = st.selectbox(
            "Rows to Add",
            options=[1, 5, 10, 20],
            label_visibility="collapsed",
            key=f"rows_to_add_{student_id}"
        )

    with add_col:

        if st.button(
            "Add Rows",
            icon=":material/add:",
            width="stretch"
        ):

            new_rows = pd.DataFrame(
                [
                    {
                        "Course No.": None,
                        "Course Name": "",
                        "Grade": ""
                    }
                    for _ in range(rows_to_add)
                ]
            )

            st.session_state[draft_key] = pd.concat(
                [edited_df, new_rows],
                ignore_index=True
            )

            st.session_state[editor_version_key] += 1

            st.rerun()

# ==========================================
# Transcript Analysis Mode
# ==========================================

else:

    st.dataframe(
        df,
        hide_index=True,
        width="stretch",
        height=600
    )

    edited_df = df.copy()

    st.caption(
        f"Total courses: {len(df)}"
    )

# ==========================================
# Transcript Actions
# ==========================================

message = st.session_state.pop(
    f"transcript_message_{student_id}",
    None
)

if message:

    st.success(message)

space_col, reset_col, save_col = st.columns(
    [6, 2, 2]
)

with reset_col:

    if st.button(
        "Reset Changes",
        icon=":material/restart_alt:",
        width="stretch",
        disabled=(display_mode != "Transcript Input")
    ):

        # Remove unsaved transcript draft
        st.session_state.pop(draft_key, None)

        # Refresh grid
        st.session_state[editor_version_key] += 1

        st.rerun()

with save_col:

    if st.button(
        "Save Transcript",
        icon=":material/save:",
        type="primary",
        width="stretch",
        disabled=(display_mode != "Transcript Input")
    ):

        try:

            # Convert pandas missing values to None
            clean_df = edited_df.astype(object).where(
                pd.notna(edited_df),
                None
            )

            edited_rows = clean_df.to_dict(
                orient="records"
            )

            # Merge edited data with original JSON
            updated_transcript = update_transcript_courses(
                transcript=transcript,
                edited_rows=edited_rows
            )

            # Synchronize current student major
            updated_transcript["major"] = student["major"]

            # Save transcript JSON
            save_transcript_analysis(
                student=student,
                transcript=updated_transcript
            )

            # Clear draft after successful save
            st.session_state.pop(draft_key, None)

            # Reset editor after successful save
            st.session_state[editor_version_key] += 1

            st.session_state[
                f"transcript_message_{student_id}"
            ] = (
                "成绩单保存成功，共 "
                f"{updated_transcript['course_count']} 门课程。"
            )

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(
                f"成绩单保存失败：{error}"
            )



# ==========================================
# Debug Output
# ==========================================

st.divider()

st.subheader("Output — JSON")

with st.expander(
    "查看成绩单原始数据",
    expanded=False
):

    if transcript is not None:

        st.json(transcript)

    else:

        st.info("No transcript data available.")
