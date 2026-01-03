let sesionId = "";
const MCP_CHAT_URL = "/api/chat";

async function sendPayload(body, userVisibleText) {
    if (userVisibleText) addMsg("user", userVisibleText);
    renderActions([]);
    try {
        const userMessage = (body?.user_message || body?.message || "").trim();
        const ctx = buildContexts(userMessage);
        const res = await fetch(MCP_CHAT_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({
                sesionId: sesionId,
                message: userMessage,
                action: body?.action || "",
                context: {
                    variables: ctx?.userContext || {},
                    estado_sesion: "activo"
                }
            })
        });
        const