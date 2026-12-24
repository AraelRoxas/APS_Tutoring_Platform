import streamlit as st
import pandas as pd

from ui.components import render_metric_cards

from repositories.student_repository import (
    load_all_students
)

from services.course_normalization_service import (
    generate_matching_key
)

from services.major_taxonomy_service import (
    load_major_taxonomy,
    get_student_major_mapping_table,
    get_unmapped_student_majors,
    get_student_major_mapping_summary,
    add_major_to_family,
    remove_major_from_family,
    move_major_to_family,
    create_major_family,
    update_major_family
)


# ==========================================
# Refresh Student Major Data
# ==========================================

def refresh_student_major_data():

    st.session_state.pop(
        "major_management_students",
        None
    )


# ==========================================
# Complete Major Family Action
# ==========================================

def complete_major_family_action(message: str):

    st.session_state[
        "major_family_message"
    ] = message

    st.session_state["major_family_version"] = (
        st.session_state.get(
            "major_family_version", 0
        ) + 1
    )

    st.rerun()


# ==========================================
# Format Major Family Name
# ==========================================

def format_family_name(family: dict) -> str:

    return (
        f"{family['family_id']} | "
        f"{family['name_en']} "
        f"({family['name_cn']})"
    )

# ==========================================
# Render Major Mapping Overview
# ==========================================

def render_major_mapping_overview(
    taxonomy: dict,
    summary: dict
):

    st.subheader('专业映射概览')

    render_metric_cards([
        {"label": '专业大类', "value": len(taxonomy['major_families'])},
        {"label": '学生专业数', "value": summary['total_majors']},
        {"label": '已映射专业', "value": summary['mapped_majors']},
        {"label": '未映射专业', "value": summary['unmapped_majors']},
    ])

    st.progress(
        float(summary["major_mapping_progress"]),
        text=(
            '专业映射进度：'
            f"{summary['major_mapping_progress']:.1%}"
        )
    )

    render_metric_cards([
        {"label": '专业信息有效的学生', "value": summary['total_students']},
        {"label": '已映射学生', "value": summary['mapped_students']},
        {"label": '未映射学生', "value": summary['unmapped_students']},
    ])

    st.progress(
        float(summary["student_mapping_progress"]),
        text=(
            '学生映射进度：'
            f"{summary['student_mapping_progress']:.1%}"
        )
    )

    st.caption(
        "缺少有效专业信息的学生不纳入映射统计。"
    )

# ==========================================
# Render Student Major Mapping Table
# ==========================================

def render_student_major_mapping_table(
    mapping_table: list
):

    st.subheader('学生专业映射')

    search_col, filter_col = st.columns([7, 3])

    search_text = search_col.text_input(
        '搜索专业',
        placeholder='搜索学生专业或专业大类…',
        key="major_mapping_search"
    ).strip().casefold()

    status_filter = filter_col.selectbox(
        '映射状态',
        options=[
            "All",
            "Mapped",
            "Unmapped"
        ],
        format_func=lambda value: {"All": "全部", "Mapped": "已映射", "Unmapped": "未映射"}.get(value, value),
        key="major_mapping_filter"
    )

    rows = []

    for item in mapping_table:

        if (
            status_filter != "All"
            and item["mapping_status"]
            != status_filter.lower()
        ):
            continue

        searchable_text = " ".join([
            item["major"],
            *item["family_names_cn"],
            *item["family_names_en"],
            *item["family_names_de"]
        ]).casefold()

        if (
            search_text
            and search_text not in searchable_text
        ):
            continue

        rows.append({

            "Student Major": item["major"],

            "Students": item["student_count"],

            "Major Families": (
                "; ".join(item["family_names_en"])
                or "—"
            ),

            "German Names": (
                "; ".join(item["family_names_de"])
                or "—"
            ),

            "Mapping Status": (
                {"mapped": "已映射", "unmapped": "未映射"}.get(
                    item["mapping_status"], item["mapping_status"]
                )
            )
        })

    df = pd.DataFrame(
        rows,
        columns=[
            "Student Major",
            "Students",
            "Major Families",
            "German Names",
            "Mapping Status"
        ]
    )

    st.caption(
        f"当前显示 {len(rows)} / {len(mapping_table)} 个学生专业"
    )

    st.dataframe(
        df,
        hide_index=True,
        width="stretch",
        column_config={
            "Student Major": "本科专业",
            "Students": "学生人数",
            "Major Families": "专业大类（英文）",
            "German Names": "专业大类（德文）",
            "Mapping Status": "映射状态",
        },
        height=350
    )

# ==========================================
# Render Unmapped Major Assignment
# ==========================================

def render_unmapped_major_assignment(
    taxonomy: dict,
    unmapped_majors: list
):

    st.subheader('分配未映射专业')

    if not unmapped_majors:

        st.success(
            '没有未映射的学生专业。'
        )

        return

    families = {
        family["family_id"]: family
        for family in taxonomy["major_families"]
    }

    if not families:

        st.warning(
            '请先创建专业大类。'
        )

        return

    major_options = {
        item["major"]: item
        for item in unmapped_majors
    }

    version = st.session_state.get(
        "major_family_version", 0
    )

    col1, col2 = st.columns(2)

    selected_major = col1.selectbox(
        '未映射的学生专业',
        options=list(major_options.keys()),
        format_func=lambda major: (
            f"{major} "
            f"({major_options[major]['student_count']} "
            f"人)"
        ),
        key=f"unmapped_major_{version}"
    )

    selected_family_id = col2.selectbox(
        '目标专业大类',
        options=list(families.keys()),
        index=None,
        placeholder='请选择专业大类…',
        format_func=lambda family_id: (
            format_family_name(
                families[family_id]
            )
        ),
        key=f"unmapped_target_family_{version}"
    )

    action_col, _ = st.columns([2, 6])

    if action_col.button(
        '分配专业',
        type="primary",
        icon=":material/add:",
        width="stretch",
        disabled=selected_family_id is None,
        key=f"assign_unmapped_major_{version}"
    ):

        try:

            add_major_to_family(
                family_id=selected_family_id,
                major=selected_major
            )

            complete_major_family_action(
                f"专业已分配：{selected_major} → "
                f"{families[selected_family_id]['name_en']}"
            )

        except (ValueError, OSError) as error:

            st.error(
                f"分配失败：{error}"
            )

# ==========================================
# Render Major Family Details
# ==========================================

def render_major_family_details(
    taxonomy: dict,
    mapping_table: list
):

    st.subheader('专业大类详情')

    families = {
        family["family_id"]: family
        for family in taxonomy["major_families"]
    }

    if not families:

        st.info('暂无专业大类。')

        return

    version = st.session_state.get(
        "major_family_version", 0
    )

    selected_family_id = st.selectbox(
        '选择专业大类',
        options=list(families.keys()),
        format_func=lambda family_id: (
            format_family_name(
                families[family_id]
            )
        ),
        key="major_family_selected"
    )

    family = families[selected_family_id]

    st.write('中文名称：', family["name_cn"])
    st.write('英文名称：', family["name_en"])
    st.write('德文名称：', family["name_de"])

    # --------------------------------------
    # Family Student Statistics
    # --------------------------------------

    family_students = sum(
        item["student_count"]
        for item in mapping_table
        if selected_family_id in item["family_ids"]
    )

    render_metric_cards([
        {"label": '已登记专业', "value": len(family['majors'])},
        {"label": '已映射学生', "value": family_students},
    ])

    # --------------------------------------
    # Registered Majors
    # --------------------------------------

    student_counts = {
        item["matching_key"]: item["student_count"]
        for item in mapping_table
    }

    implicit_key = generate_matching_key(
        family["name_cn"]
    )

    registered_majors = {
        implicit_key: family["name_cn"]
    }

    for major in family["majors"]:

        registered_majors[
            generate_matching_key(major)
        ] = major

    rows = [

        {
            "Major": major,

            "Students": student_counts.get(
                matching_key, 0
            ),

            "Mapping Type": (
                "大类名称（隐式映射）"
                if matching_key == implicit_key
                else "已登记"
            )
        }

        for matching_key, major
        in registered_majors.items()
    ]

    st.dataframe(
        pd.DataFrame(
            rows,
            columns=[
                "Major",
                "Students",
                "Mapping Type"
            ]
        ),
        hide_index=True,
        width="stretch",
        column_config={
            "Major": "本科专业",
            "Students": "学生人数",
            "Mapping Type": "映射类型",
        },
        height=300
    )

    st.caption(
        "专业大类的中文名称属于隐式映射，不可移除或移动。"
    )

    # --------------------------------------
    # Add Major Manually
    # --------------------------------------

    with st.expander('手动添加专业'):

        new_major = st.text_input(
            '专业名称',
            placeholder="请输入专业名称",
            key=(
                f"manual_major_name_"
                f"{selected_family_id}_{version}"
            )
        )

        if st.button(
            '添加专业',
            type="primary",
            disabled=not new_major.strip(),
            key=(
                f"manual_add_major_"
                f"{selected_family_id}_{version}"
            )
        ):

            try:

                add_major_to_family(
                    family_id=selected_family_id,
                    major=new_major
                )

                complete_major_family_action(
                    f"专业已添加：{new_major.strip()}"
                )

            except (ValueError, OSError) as error:

                st.error(str(error))

    # --------------------------------------
    # Removable Majors
    # --------------------------------------

    removable_majors = [
        major
        for major in family["majors"]
        if generate_matching_key(major)
        != implicit_key
    ]

    # --------------------------------------
    # Remove Major
    # --------------------------------------

    with st.expander('移除专业'):

        if not removable_majors:

            st.info('暂无可移除的专业。')

        else:

            major_to_remove = st.selectbox(
                '选择要移除的专业',
                options=removable_majors,
                key=(
                    f"remove_major_"
                    f"{selected_family_id}_{version}"
                )
            )

            confirmed = st.checkbox(
                '确认移除',
                key=(
                    f"confirm_remove_major_"
                    f"{selected_family_id}_"
                    f"{major_to_remove}_{version}"
                )
            )

            if st.button(
                '移除专业',
                disabled=not confirmed,
                key=(
                    f"remove_major_button_"
                    f"{selected_family_id}_{version}"
                )
            ):

                try:

                    remove_major_from_family(
                        family_id=selected_family_id,
                        major=major_to_remove
                    )

                    complete_major_family_action(
                        f"专业已移除："
                        f"{major_to_remove}"
                    )

                except (ValueError, OSError) as error:

                    st.error(str(error))

    # --------------------------------------
    # Move Major
    # --------------------------------------

    with st.expander('移动专业至其他大类'):

        target_families = [
            family_id
            for family_id in families
            if family_id != selected_family_id
        ]

        if not removable_majors or not target_families:

            st.info('暂无可执行的移动操作。')

        else:

            left, right = st.columns(2)

            major_to_move = left.selectbox(
                '选择专业',
                options=removable_majors,
                key=(
                    f"move_major_"
                    f"{selected_family_id}_{version}"
                )
            )

            target_family_id = right.selectbox(
                '目标专业大类',
                options=target_families,
                index=None,
                format_func=lambda family_id: (
                    format_family_name(
                        families[family_id]
                    )
                ),
                key=(
                    f"move_target_"
                    f"{selected_family_id}_{version}"
                )
            )

            if st.button(
                '移动专业',
                disabled=target_family_id is None,
                key=(
                    f"move_major_button_"
                    f"{selected_family_id}_{version}"
                )
            ):

                try:

                    move_major_to_family(
                        source_family_id=selected_family_id,
                        target_family_id=target_family_id,
                        major=major_to_move
                    )

                    complete_major_family_action(
                        f"专业已移动：{major_to_move} → "
                        f"{families[target_family_id]['name_en']}"
                    )

                except (ValueError, OSError) as error:

                    st.error(str(error))

# ==========================================
# Render Major Family Configuration
# ==========================================

def render_major_family_configuration(
    taxonomy: dict
):

    st.subheader('专业大类配置')

    version = st.session_state.get(
        "major_family_version", 0
    )

    # --------------------------------------
    # Create Major Family
    # --------------------------------------

    with st.expander('新增专业大类'):

        with st.form(
            f"create_major_family_form_{version}"
        ):

            name_cn = st.text_input(
                '中文名称'
            )

            name_en = st.text_input(
                '英文名称'
            )

            name_de = st.text_input(
                '德文名称'
            )

            majors_text = st.text_area(
                '已登记专业',
                placeholder='每行输入一个专业'
            )

            submitted = st.form_submit_button(
                '新增专业大类',
                type="primary"
            )

        if submitted:

            try:

                majors = [
                    line.strip()
                    for line in majors_text.splitlines()
                    if line.strip()
                ]

                created = create_major_family(
                    name_cn=name_cn,
                    name_en=name_en,
                    name_de=name_de,
                    majors=majors
                )

                complete_major_family_action(
                    f"专业大类已创建："
                    f"{created['family_id']} | "
                    f"{created['name_en']}"
                )

            except (ValueError, OSError) as error:

                st.error(str(error))

    # --------------------------------------
    # Edit Major Family
    # --------------------------------------

    with st.expander('编辑专业大类'):

        families = {
            family["family_id"]: family
            for family in taxonomy["major_families"]
        }

        if not families:

            st.info('暂无专业大类。')

            return

        selected_family_id = st.selectbox(
            '选择要编辑的专业大类',
            options=list(families.keys()),
            format_func=lambda family_id: (
                format_family_name(
                    families[family_id]
                )
            ),
            key="edit_major_family_selected"
        )

        family = families[selected_family_id]

        with st.form(
            f"edit_family_"
            f"{selected_family_id}_{version}"
        ):

            st.caption(
                f"专业大类编号：{selected_family_id}"
            )

            name_cn = st.text_input(
                '中文名称',
                value=family["name_cn"]
            )

            name_en = st.text_input(
                '英文名称',
                value=family["name_en"]
            )

            name_de = st.text_input(
                '德文名称',
                value=family["name_de"]
            )

            submitted = st.form_submit_button(
                '保存大类修改',
                type="primary"
            )

        if submitted:

            try:

                updated = update_major_family(
                    family_id=selected_family_id,
                    name_cn=name_cn,
                    name_en=name_en,
                    name_de=name_de
                )

                complete_major_family_action(
                    f"专业大类已更新："
                    f"{updated['family_id']} | "
                    f"{updated['name_en']}"
                )

            except (ValueError, OSError) as error:

                st.error(str(error))

# ==========================================
# Render Major Family Management
# ==========================================

def render_major_family_management():

    title_col, refresh_col = st.columns([6, 2])

    title_col.subheader(
        '专业大类管理'
    )

    if refresh_col.button(
        '刷新学生专业',
        icon=":material/refresh:",
        width="stretch",
        key="refresh_student_majors"
    ):

        refresh_student_major_data()

        st.rerun()

    st.caption(
        "维护学生原始本科专业与标准专业大类之间的映射关系。"
    )

    # --------------------------------------
    # Load Data
    # --------------------------------------

    try:

        taxonomy = load_major_taxonomy()

        if (
            "major_management_students"
            not in st.session_state
        ):

            with st.spinner(
                '正在加载学生专业信息…'
            ):

                st.session_state[
                    "major_management_students"
                ] = load_all_students()

        students = st.session_state[
            "major_management_students"
        ]

        mapping_table = (
            get_student_major_mapping_table(
                students=students,
                taxonomy=taxonomy
            )
        )

        unmapped_majors = (
            get_unmapped_student_majors(
                mapping_table=mapping_table
            )
        )

        summary = (
            get_student_major_mapping_summary(
                mapping_table=mapping_table
            )
        )

    except (ValueError, OSError) as error:

        st.error(
            f"专业大类加载失败：{error}"
        )

        return

    # --------------------------------------
    # Display Action Message
    # --------------------------------------

    message = st.session_state.pop(
        "major_family_message",
        None
    )

    if message:

        st.success(message)

    # --------------------------------------
    # Mapping Overview
    # --------------------------------------

    st.divider()

    with st.container(border=True, key="major_mapping_overview"):
        render_major_mapping_overview(
            taxonomy=taxonomy,
            summary=summary
        )

    # --------------------------------------
    # Student Major Mapping
    # --------------------------------------

    st.divider()

    render_student_major_mapping_table(
        mapping_table=mapping_table
    )

    # --------------------------------------
    # Assign Unmapped Majors
    # --------------------------------------

    st.divider()

    render_unmapped_major_assignment(
        taxonomy=taxonomy,
        unmapped_majors=unmapped_majors
    )

    # --------------------------------------
    # Major Family Details
    # --------------------------------------

    st.divider()

    render_major_family_details(
        taxonomy=taxonomy,
        mapping_table=mapping_table
    )

    # --------------------------------------
    # Major Family Configuration
    # --------------------------------------

    st.divider()

    render_major_family_configuration(
        taxonomy=taxonomy
    )

    st.caption(
        "专业大类修改不会自动重新计算课程共性统计。"
    )