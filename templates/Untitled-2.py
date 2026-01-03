@app.post("/api/chat")
def api_chat():
    payload = request.get_json(silent=True) or {}
    message = (payload.get("message") or "").strip()
    action_id = (payload.get("action") or "").strip()
    incoming_ctx = payload.get("context") if isinstance(payload.get("context"), dict) else None
    team = session.get("team")
    diagnosis = _compute_diagnosis(team) if team else None
    sc = _sesion_chat_get()
    history_dict = _historial_to_dicts(sc.historial)
    profile = session.get("chat_profile")
    session_ctx = session.get("chat_ctx") if isinstance(session.get("chat_ctx"), dict) else {}

    # Fast mode logic: scripted answer first
    if sc.fast_mode:
        scripted_answer = _chat_answer(message, team, diagnosis, history_dict, profile)
        if scripted_answer:
            ts_u = datetime.now(timezone.utc).isoformat()
            sc.historial.append(Mensaje("usuario", message, ts_u))
            sc.historial.append(Mensaje("bot", scripted_answer, datetime.now(timezone.utc).isoformat()))
            _save_history(sc)
            answers = _split_response(scripted_answer)
            intent = _chat_intent(message)
            focus = _chat_focus_from_text((message or "").lower()) or _last_user_focus(history_dict) or ""
            session_ctx["focus"] = focus
            session_ctx["intent"] = intent
            session_ctx["estado_sesion"] = "activo"
            session_ctx["variables"] = _aux_merge_session_vars(session_ctx, aux_entities)
            session_ctx["ultimo_intento"] = aux_intent
            session["chat_ctx"] = session_ctx
            actions = _chat_actions(intent, team, diagnosis, profile, session_ctx.get("focus"))
            ctx_payload = _chat_context_payload(team, diagnosis, profile, session_ctx.get("focus"), intent)
            _chat_log_write(message, scripted_answer)
            return jsonify({
                "answer": scripted_answer,
                "answers": answers,
                "actions": actions,
                "context": ctx_payload,
                "mcp": {"version": 1, "context": ctx_payload, "actions": actions},
                "respuestaBot": scripted_answer,
                "sesionId": sc.sesionId
            })
    # Rest of LLM logic...
    if not message:
        return jsonify({"error": "No message provided"}), 400
    if not sc.sesionId:
        sc.sesionId = _generate_sesionId()
    ts_u = datetime.now(timezone.utc).isoformat()
    sc.historial.append(Mensaje("usuario", message, ts_u))
    _save_history(sc)
    _chat_log_write(message, "")
    return jsonify({
        "answer": "",
        "answers": [],
        "actions": [],
        "context": {},
        "mcp": {"version": 1, "context": {}, "actions": []},
        "respuestaBot": "",
        "sesionId": sc.sesionId
    })  