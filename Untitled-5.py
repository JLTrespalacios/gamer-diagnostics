@app.get("/health")
def health():
    return jsonify({"ok": True})