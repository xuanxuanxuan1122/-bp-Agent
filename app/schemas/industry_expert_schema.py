from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class IndustryQuestionUnderstanding(BaseModel):
    question_type: str = "industry_judgment"
    target_subject: str = "未明确"
    user_focus: list[str] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    should_ask_clarifying: bool = False
    clarifying_question: str = ""


class IndustryAnalysisPlan(BaseModel):
    target_subject: str
    core_question: str
    analysis_dimensions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    output_focus: list[str] = Field(default_factory=list)


class DecisionModeSelection(BaseModel):
    mode: str = "quick_judgment"
    reason: str = ""
    expert_nodes_required: list[str] = Field(default_factory=list)
    expert_execution_mode: str = "fast"
    evidence_mode: str = "user_context_only"
    answer_depth: str = "medium"


class IndustryAnswerStrategy(BaseModel):
    question_type: str = "direction_judgment"
    target_subject: str
    user_goal: str = ""
    answer_mode: str = "direction_brief"
    answer_depth: str = "medium"
    answer_shape: str = "focused_answer"
    required_angles: list[str] = Field(default_factory=list)
    skip_angles: list[str] = Field(default_factory=list)
    selected_cards: list[str] = Field(default_factory=list)
    need_followup_question: bool = False
    followup_question: str = ""
    commercial_judgment_mode: str = "quick_judgment"
    answer_style: str = "direct"
    should_use_full_report: bool = False
    opening_instruction: str = ""


class IndustryOpportunityItem(BaseModel):
    point: str
    explanation: str
    implication: str = ""


class IndustryOpportunityAnalysis(BaseModel):
    opportunities: list[IndustryOpportunityItem] = Field(default_factory=list)
    suggested_entry_points: list[str] = Field(default_factory=list)
    early_validation_signals: list[str] = Field(default_factory=list)


class IndustryRiskItem(BaseModel):
    risk: str
    explanation: str
    mitigation: str = ""


class IndustryRiskAnalysis(BaseModel):
    risks: list[IndustryRiskItem] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)


class CustomerDemandAnalysis(BaseModel):
    customer_clarity: str = "medium"
    user: str = ""
    payer: str = ""
    decision_maker: str = ""
    pain_strength: str = "medium"
    current_alternatives: list[str] = Field(default_factory=list)
    why_now: str = ""
    willingness_to_pay: str = "uncertain"
    red_flags: list[str] = Field(default_factory=list)
    validation_questions: list[str] = Field(default_factory=list)
    confidence: str = "medium"


class BusinessModelAnalysis(BaseModel):
    first_transaction: str = ""
    pricing_model: str = "未明确"
    delivery_model: str = ""
    repeatability: str = "medium"
    scalability: str = "medium"
    assetization_potential: str = "medium"
    time_for_money_risk: str = ""
    asset_for_money_path: str = ""
    main_bottleneck: str = ""
    confidence: str = "medium"


class RiskDisconfirmationAnalysis(BaseModel):
    fatal_risk: str = ""
    risk_level: str = "medium"
    disconfirming_evidence: list[str] = Field(default_factory=list)
    stop_conditions: list[str] = Field(default_factory=list)
    reversible_risks: list[str] = Field(default_factory=list)
    irreversible_risks: list[str] = Field(default_factory=list)
    validation_tests: list[str] = Field(default_factory=list)
    recommended_action: str = ""
    confidence: str = "medium"


class InvestorSynthesis(BaseModel):
    judgment_level: str = "谨慎关注"
    action_attitude: str = "小额验证"
    one_line_judgment: str = ""
    core_reasons: list[str] = Field(default_factory=list)
    key_assumptions: list[str] = Field(default_factory=list)
    key_assumption: str = ""
    fatal_risk: str = ""
    disconfirming_signal: str = ""
    bet_condition: str = ""
    stop_condition: str = ""
    next_action: str = ""
    next_validation_action: str = ""
    confidence: str = "medium"


class IndustryExpertAnswer(BaseModel):
    industry: str
    judgment_level: str
    confidence: str
    one_sentence: str
    reasons: list[str] = Field(default_factory=list)
    opportunities: list[IndustryOpportunityItem] = Field(default_factory=list)
    risks: list[IndustryRiskItem] = Field(default_factory=list)
    suitable_team: str
    validation_questions: list[str] = Field(default_factory=list)
    suggested_entry_point: str
    final_suggestion: str
    disclaimer: str = "以上为基于当前信息的初步判断，不构成投资建议或融资承诺。"


class IndustryExpertQA(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    passed: bool = Field(default=True, alias="pass")
    issues: list[str] = Field(default_factory=list)
    score: int = 100
    score_breakdown: dict[str, int] = Field(default_factory=dict)
    need_rewrite: bool = False
    rewrite_instruction: str = ""


class IndustryExpertResult(BaseModel):
    understanding: IndustryQuestionUnderstanding
    plan: IndustryAnalysisPlan | None = None
    decision_mode: DecisionModeSelection | None = None
    customer_analysis: CustomerDemandAnalysis | None = None
    business_model_analysis: BusinessModelAnalysis | None = None
    risk_disconfirmation_analysis: RiskDisconfirmationAnalysis | None = None
    investor_synthesis: InvestorSynthesis | None = None
    opportunity_analysis: IndustryOpportunityAnalysis | None = None
    risk_analysis: IndustryRiskAnalysis | None = None
    answer: IndustryExpertAnswer | None = None
    qa: IndustryExpertQA | None = None
    markdown: str
    metadata: dict[str, Any] = Field(default_factory=dict)
