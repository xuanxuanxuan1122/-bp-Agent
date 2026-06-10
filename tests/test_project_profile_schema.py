from app.schemas.project_schema import ProjectProfile


def test_project_profile_accepts_source_page_strings_and_ranges():
    profile = ProjectProfile.model_validate(
        {
            "project_name": "Demo",
            "source_pages": {
                "project_name": "第1页",
                "target_customers": "第41页, 第20页",
                "solution": "第7页, 第14-17页",
                "pricing": "未提及",
                "team": ["第10-12页", "15"],
            },
        }
    )

    assert profile.source_pages["project_name"] == [1]
    assert profile.source_pages["target_customers"] == [20, 41]
    assert profile.source_pages["solution"] == [7, 14, 15, 16, 17]
    assert profile.source_pages["team"] == [10, 11, 12, 15]
    assert "pricing" not in profile.source_pages
