def snapshot(user_context: dict, page_context: dict, interaction_context: dict, knowledge_context: dict) -> dict:
    return {
        "user_context": dict(user_context or {}),
        "page_context": dict(page_context or {}),
        "interaction_context": dict(interaction_context or {}),
        "knowledge_context": dict(knowledge_context or {}),
    }
