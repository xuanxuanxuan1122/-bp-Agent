from enum import Enum


class ConversationState(str, Enum):
    idle = "idle"
    industry_judging = "industry_judging"
    waiting_bp_upload = "waiting_bp_upload"
    bp_uploaded = "bp_uploaded"
    bp_parsing = "bp_parsing"
    bp_parse_failed = "bp_parse_failed"
    project_profile_ready = "project_profile_ready"
    bp_analyzing = "bp_analyzing"
    bp_analysis_ready = "bp_analysis_ready"
    asking_missing_info = "asking_missing_info"


class ParseStatus(str, Enum):
    pending = "pending"
    parsing = "parsing"
    success = "success"
    failed = "failed"
