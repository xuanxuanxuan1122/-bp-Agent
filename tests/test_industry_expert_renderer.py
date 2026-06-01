from app.schemas.industry_expert_schema import IndustryExpertAnswer, IndustryOpportunityItem, IndustryRiskItem
from app.utils.markdown_renderer import render_industry_expert_answer


def test_render_industry_expert_answer_contains_required_sections():
    answer = IndustryExpertAnswer(
        industry="企业 AI 培训",
        judgment_level="谨慎关注",
        confidence="medium",
        one_sentence="这个方向可以看，但要从具体岗位提效场景切入。",
        reasons=["企业有 AI 应用压力", "泛培训容易同质化"],
        opportunities=[
            IndustryOpportunityItem(
                point="岗位场景明确",
                explanation="销售、客服、运营等岗位更容易看到效率改善。",
                implication="第一版应聚焦单岗位工作流。",
            )
        ],
        risks=[
            IndustryRiskItem(
                risk="交付容易变重",
                explanation="企业培训往往需要定制课件和陪跑。",
                mitigation="先产品化标准模块。",
            )
        ],
        suitable_team="适合懂企业培训、AI 应用落地和 B 端销售的团队。",
        validation_questions=["客户是否愿意为岗位提效结果付费？", "培训后是否能带来可量化行为变化？", "获客是否依赖强关系？"],
        suggested_entry_point="先从一个岗位的 AI 工作流训练营切入。",
        final_suggestion="建议小范围验证付费意愿和复购可能。",
    )

    markdown = render_industry_expert_answer(answer)

    assert "# 初步判断：企业 AI 培训" in markdown
    assert "## 一句话结论" in markdown
    assert "## 主要机会点" in markdown
    assert "## 主要风险点" in markdown
    assert "## 最应该验证的 3 个问题" in markdown
    assert "不构成投资建议或融资承诺" in markdown
