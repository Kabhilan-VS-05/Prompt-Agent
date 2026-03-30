def classify_task_type(user_input: str) -> str:
    text = user_input.lower()

    if "@" in text and any(word in text for word in ["send", "email", "mail", "message"]):
        return "action"
    if any(word in text for word in ["decide", "recommend", "rank", "best option", "shortlist"]):
        return "decision"
    if any(word in text for word in ["summarize", "analyze", "analysis", "compare", "extract"]):
        return "analysis"
    if any(word in text for word in ["question", "faq", "reply", "respond", "support"]):
        return "interaction"
    if any(word in text for word in ["workflow", "automate", "pipeline", "step by step"]):
        return "workflow"
    if any(word in text for word in ["policy", "document", "knowledge", "guideline", "context", "notes", "from the file", "from the document"]):
        return "knowledge"
    if any(word in text for word in ["remember", "history", "previous"]):
        return "memory"
    if any(word in text for word in ["email", "write", "rewrite", "draft", "status update"]):
        return "generation"
    return "generation"
