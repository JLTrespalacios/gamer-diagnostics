import os
import csv
import html
import io
import json
import re
import secrets
import sqlite3
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Optional
from dataclasses import dataclass, field

from flask import Flask, jsonify, make_response, redirect, render_template, request, session, url_for

app = Flask(
    __name__,
    root_path=os.path.dirname(__file__),
    template_folder="templates",
    static_folder="static",
)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key")


def _normalize_ui_style(style: Optional[str]) -> str:
    allowed = {"minimal", "neon", "3d", "hybrid", "dark"}
    normalized = (style or "").strip().lower()
    if normalized == "hibrido":
        normalized = "hybrid"
    if normalized not in allowed:
        return "neon"
    return normalized


def _normalize_lang(lang: Optional[str]) -> str:
    normalized = (lang or "").strip().lower()
    if normalized.startswith("en"):
        return "en"
    if normalized.startswith("es"):
        return "es"
    if normalized in ["ing", "ingles", "english"]:
        return "en"
    if normalized in ["esp", "espanol", "español", "spanish"]:
        return "es"
    return "es"


def _current_lang() -> str:
    return _normalize_lang(request.cookies.get("lang"))


TRANSLATIONS: dict[str, dict[str, str]] = {
    "es": {
        "brand": "Gamer Support",
        "nav_register": "Registrar equipo",
        "nav_diagnosis": "Diagnóstico",
        "nav_chat": "Chat",
        "theme_label": "Tema",
        "language_label": "Idioma",
        "language_es": "Español",
        "language_en": "English",
        "step_1_3": "Paso 1/3",
        "step_2_3": "Paso 2/3",
        "step_3_3": "Paso 3/3",
        "flow_reg_diag_chat": "Registro → Diagnóstico → Chat",
        "home_h1": "Técnico gamer virtual",
        "home_desc": "Registra tu hardware, obtén un diagnóstico técnico con gráficas y recibe guías de mejora paso a paso.",
        "kpi_diagnosis_title": "Diagnóstico",
        "kpi_diagnosis_value": "Rendimiento + estabilidad",
        "kpi_bottlenecks_title": "Cuellos de botella",
        "kpi_bottlenecks_value": "CPU/GPU/RAM/SSD",
        "kpi_guides_title": "Guías",
        "kpi_guides_value": "Pasos + advertencias",
        "kpi_chat_title": "Chat",
        "kpi_chat_value": "Contexto del equipo",
        "home_problem_title": "Define tu problema con tu equipo gamer",
        "home_name": "Tu nombre",
        "home_need": "¿Qué necesitas?",
        "home_name_ph": "Ej: Alex",
        "home_problem_ph": "Ej: tirones, reinicios, temperaturas altas...",
        "home_send": "Enviar",
        "home_start_title": "Empezar en 2 minutos",
        "home_start_1": "Registra CPU/GPU/RAM/SSD, fuente y monitor.",
        "home_start_2": "Revisa estado general, fallos y cuellos de botella.",
        "home_start_3": "Aplica recomendaciones y sigue guías paso a paso.",
        "home_go_register": "Ir al registro",
        "result_title": "Resultado",
        "result_sub": "Recibimos tu solicitud.",
        "result_name": "Nombre",
        "result_game": "Juego",
        "result_detail": "Detalle",
        "back": "Volver",
        "register_team": "Registrar equipo",
        "reg_title": "Registro del equipo",
        "reg_sub": "Selecciona valores estándar o usa “Otro” para ingresar tu configuración.",
        "brand_label": "Marca",
        "brand_compat": "Compatibilidad de marca",
        "brand_os": "Sistemas",
        "brand_device_types": "Tipos de dispositivo",
        "brand_models": "Modelos",
        "brand_accessories": "Accesorios",
        "brand_refs": "Referencias",
        "os_label": "Sistema operativo",
        "os_ph": "Especifica el sistema operativo",
        "usage_label": "Uso principal",
        "usage_ph": "Especifica el uso",
        "cpu_label": "Procesador (CPU)",
        "cpu_ph": "Modelo de CPU (Otro)",
        "gpu_label": "Tarjeta gráfica (GPU)",
        "gpu_ph": "Modelo de GPU (Otro)",
        "ram_label": "Memoria RAM",
        "ram_ph": "Cantidad de RAM (Otro)",
        "psu_label": "Fuente de poder",
        "psu_ph": "Modelo/potencia de PSU (Otro)",
        "storage_type_label": "Almacenamiento (tipo)",
        "storage_type_ph": "Tipo de almacenamiento (Otro)",
        "storage_capacity_label": "Almacenamiento (capacidad)",
        "storage_capacity_ph": "Capacidad (Otro)",
        "resolution_label": "Resolución del monitor",
        "resolution_ph": "Resolución (Otro)",
        "hz_label": "Frecuencia (Hz)",
        "hz_ph": "Frecuencia (Otro)",
        "detect_hw": "Detectar hardware automáticamente",
        "generate_diagnosis": "Generar diagnóstico",
        "go_chat": "Ir al chat",
        "download_records": "Descargar registros (Excel)",
        "scan_authorize": "Para autocompletar el registro, puedo revisar el hardware desde esta PC (CPU/GPU/RAM/disco/monitor).\n\n¿Deseas autorizar el análisis local?",
        "scan_modal_title": "Autorización de análisis local",
        "scan_modal_body": "Para autocompletar el registro, Gamer Support puede leer información de hardware desde este equipo (CPU, GPU, RAM, almacenamiento y monitor). El análisis se ejecuta localmente en esta PC.\n\n¿Deseas continuar?",
        "scan_modal_accept": "Autorizar y continuar",
        "scan_modal_cancel": "Cancelar",
        "scan_auth_failed": "No se pudo autorizar la revisión.",
        "scan_scanning": "Revisando hardware…",
        "scan_failed": "No se pudo detectar el hardware.",
        "scan_generating": "Listo. Generando diagnóstico…",
        "net_error_retry": "Error de red. Intenta nuevamente.",
        "diag_title": "Diagnóstico",
        "diag_header": "Panel de diagnóstico",
        "diag_sub": "Lectura rápida de estado, balance y recomendaciones para tu uso.",
        "overall_title": "Estado general",
        "overall_label": "Aprovechamiento global",
        "overall_sub": "Rendimiento estimado y estabilidad para tu uso.",
        "score": "Puntaje",
        "component_health": "Salud del componente",
        "impact_cpu": "Impacta mínimos de FPS y multitarea.",
        "impact_gpu": "Impacta FPS, resolución y calidad.",
        "impact_ram": "Impacta stutter, cargas y estabilidad.",
        "impact_storage": "Impacta cargas y respuesta del sistema.",
        "hud_cpu": "Aprovechamiento CPU",
        "hud_gpu": "Aprovechamiento GPU",
        "hud_res": "Resolución objetivo",
        "hud_hz": "Tasa de refresco",
        "hw_detected": "Hardware detectado (automático)",
        "hw_disks": "Discos (detectados)",
        "hw_psu_note": "La fuente (PSU) no se puede detectar automáticamente.",
        "os_short": "SO",
        "monitor": "Monitor",
        "storage": "Almacenamiento",
        "disk": "Disco",
        "usage_short": "Uso",
        "bottlenecks": "Cuellos de botella",
        "edit_register": "Editar registro",
        "registered_team": "Equipo registrado",
        "dictamen": "Dictamen técnico",
        "no_critical": "No se detectan fallos críticos con la información ingresada.",
        "recs_guides": "Recomendaciones y guías",
        "best_practices": "Buenas prácticas",
        "warnings": "Advertencias",
        "guide_prefix": "Guía:",
        "ask_chat": "Preguntar en el chat",
        "update_hw": "Actualizar hardware",
        "chat_title": "Chat",
        "chat_header": "Chat de soporte",
        "chat_sub": "Haz preguntas técnicas y te respondo con contexto del equipo registrado.",
        "context": "Contexto",
        "status": "Estado",
        "no_team": "No hay un equipo registrado todavía.",
        "register_hw": "Registrar hardware",
        "send": "Enviar",
        "chat_input_ph": "Ej: ¿Qué mejora me conviene primero?",
        "chat_net_error": "Error de red. Intenta nuevamente.",
        "chat_no_reply": "No pude responder en este momento.",
        "action_view_hw": "Ver mi hardware",
        "action_register_hw": "Registrar hardware",
        "action_symptom_fps": "Bajones de FPS / tirones",
        "action_symptom_temps": "Temperaturas altas",
        "action_symptom_stability": "Reinicios / crasheos",
        "action_symptom_network": "Ping / red",
        "action_symptom_drivers": "Drivers",
        "action_upgrade_priorities": "¿Qué upgrade conviene primero?",
        "action_reset_chat": "Reiniciar chat",
        "action_review_drivers": "Revisar drivers",
        "action_review_temps": "Revisar temperaturas",
        "action_also_stutter": "También tengo stutter/FPS",
        "action_also_restart": "También se apaga/reinicia",
        "action_optimize_settings": "Optimizar configuración (juego/SO)",
        "action_streaming_setup": "Configurar streaming (OBS)",
        "action_monitor_calibration": "Calibrar monitor (Hz/HDR/Sync)",
        "action_audio_mic": "Audio/Micrófono",
        "action_security_malware": "Seguridad/anti‑malware",
        "action_maintenance_cleaning": "Mantenimiento/Limpieza",
        "action_os_clean_install": "Instalación limpia de SO",
        "action_storage_migration": "Migrar/clonar sistema a SSD",
        "action_undervolt_overclock": "Undervolt/Overclock (seguro)",
        "action_msg_show_context": "contexto",
        "action_msg_upgrade_priorities": "qué upgrade me conviene primero",
        "action_msg_symptom_fps": "tengo bajones de fps",
        "action_msg_symptom_temps": "tengo temperaturas altas",
        "action_msg_symptom_network": "tengo ping alto",
        "action_msg_symptom_stability": "se reinicia o crashea jugando",
        "action_msg_symptom_drivers": "problemas de drivers",
        "action_msg_help": "ayuda",
        "action_msg_reset": "reiniciar chat",
        "action_msg_optimize_settings": "optimizar configuración",
        "action_msg_streaming_setup": "configurar streaming",
        "action_msg_monitor_calibration": "calibrar monitor",
        "action_msg_audio_mic": "audio o micrófono",
        "action_msg_security_malware": "seguridad o malware",
        "action_msg_maintenance_cleaning": "mantenimiento o limpieza",
        "action_msg_os_clean_install": "instalación limpia del sistema",
        "action_msg_storage_migration": "migrar o clonar sistema a ssd",
        "action_msg_undervolt_overclock": "undervolt u overclock",
        "action_ask_budget": "Tengo presupuesto",
        "action_ask_country": "¿En qué país comprás?",
        "action_msg_ask_budget": "mi presupuesto es",
        "action_msg_ask_country": "estoy en el país",
        "summary_no_diagnosis": "Sin diagnóstico.",
        "summary_state": "Estado: {estado} · {overall}%.",
        "summary_bottlenecks": "Cuellos: {items}",
        "summary_alerts": "Alertas: {items}",
        "summary_priority": "Prioridad: {items}",
        "unspecified": "No especificado",
        "intro_who": "el ingeniero Leonardo Trespalacios",
        "intro_hi": "Hola, soy {who}. ¿En qué te puedo ayudar?",
        "intro_mode": "Modo: {mode}.",
        "mode_expert": "IA experto",
        "mode_local": "Asistente local",
        "intro_prompt_1": "¿Qué problema necesitas resolver? (FPS, temperatura, reinicios, red, drivers, upgrade)",
        "intro_prompt_2": "Indica: juego/app, qué pasa y desde cuándo (si no sabes datos exactos, no pasa nada).",
        "intro_prompt_2_short": "Indica qué pasa y desde cuándo (si no sabes datos exactos, no pasa nada).",
        "intro_state": "Estado actual: {estado} · {overall}%.",
        "profile_name": "Nombre",
        "profile_game": "Juego",
        "profile_objective": "Objetivo",

        "export_title": "Gamer Support · Reporte de equipos y diagnóstico",
        "export_generated": "Generado: {generated_at}",
        "export_total": "Total registros: {total}",
        "export_avg": "Promedio overall: {avg}%",
        "export_state": "Estado",
        "export_count": "Cantidad",
        "export_date": "Fecha",
        "export_os": "SO",
        "export_disk": "Disco",
        "export_capacity": "Capacidad",
        "export_resolution": "Resolución",
        "export_usage": "Uso",
        "export_source": "Origen",
        "export_overall": "Overall %",
        "export_cpu": "CPU %",
        "export_gpu": "GPU %",
        "export_ram": "RAM %",
        "export_storage": "Disco %",
        "export_bottlenecks": "Cuellos de botella",
        "export_alerts": "Alertas",
        "export_recs": "Recomendaciones",
    },
    "en": {
        "brand": "Gamer Support",
        "nav_register": "Register PC",
        "nav_diagnosis": "Diagnosis",
        "nav_chat": "Chat",
        "theme_label": "Theme",
        "language_label": "Language",
        "language_es": "Español",
        "language_en": "English",
        "step_1_3": "Step 1/3",
        "step_2_3": "Step 2/3",
        "step_3_3": "Step 3/3",
        "flow_reg_diag_chat": "Register → Diagnosis → Chat",
        "home_h1": "Virtual gaming technician",
        "home_desc": "Register your hardware, get a technical diagnosis with charts, and follow step-by-step improvement guides.",
        "kpi_diagnosis_title": "Diagnosis",
        "kpi_diagnosis_value": "Performance + stability",
        "kpi_bottlenecks_title": "Bottlenecks",
        "kpi_bottlenecks_value": "CPU/GPU/RAM/SSD",
        "kpi_guides_title": "Guides",
        "kpi_guides_value": "Steps + warnings",
        "kpi_chat_title": "Chat",
        "kpi_chat_value": "PC context",
        "home_problem_title": "Describe your gaming PC issue",
        "home_name": "Your name",
        "home_need": "What do you need?",
        "home_name_ph": "e.g. Alex",
        "home_problem_ph": "e.g. stutters, restarts, high temperatures...",
        "home_send": "Send",
        "home_start_title": "Start in 2 minutes",
        "home_start_1": "Register CPU/GPU/RAM/SSD, PSU and monitor.",
        "home_start_2": "Review overall status, issues and bottlenecks.",
        "home_start_3": "Apply recommendations and follow step-by-step guides.",
        "home_go_register": "Go to register",
        "result_title": "Result",
        "result_sub": "We received your request.",
        "result_name": "Name",
        "result_game": "Game",
        "result_detail": "Details",
        "back": "Back",
        "register_team": "Register PC",
        "reg_title": "PC registration",
        "reg_sub": "Pick standard values or use “Other” to enter your exact configuration.",
        "brand_label": "Brand",
        "brand_compat": "Brand compatibility",
        "brand_os": "Systems",
        "brand_device_types": "Device types",
        "brand_models": "Models",
        "brand_accessories": "Accessories",
        "brand_refs": "References",
        "os_label": "Operating system",
        "os_ph": "Specify the operating system",
        "usage_label": "Primary use",
        "usage_ph": "Specify the use",
        "cpu_label": "Processor (CPU)",
        "cpu_ph": "CPU model (Other)",
        "gpu_label": "Graphics card (GPU)",
        "gpu_ph": "GPU model (Other)",
        "ram_label": "Memory (RAM)",
        "ram_ph": "RAM amount (Other)",
        "psu_label": "Power supply (PSU)",
        "psu_ph": "PSU model/wattage (Other)",
        "storage_type_label": "Storage (type)",
        "storage_type_ph": "Storage type (Other)",
        "storage_capacity_label": "Storage (capacity)",
        "storage_capacity_ph": "Capacity (Other)",
        "resolution_label": "Monitor resolution",
        "resolution_ph": "Resolution (Other)",
        "hz_label": "Refresh rate (Hz)",
        "hz_ph": "Refresh rate (Other)",
        "detect_hw": "Auto-detect hardware",
        "generate_diagnosis": "Generate diagnosis",
        "go_chat": "Go to chat",
        "download_records": "Download records (Excel)",
        "scan_authorize": "To auto-fill the form, I can scan hardware from this PC (CPU/GPU/RAM/storage/monitor).\n\nDo you allow this local scan?",
        "scan_modal_title": "Local scan authorization",
        "scan_modal_body": "To auto-fill the form, Gamer Support can read hardware information from this computer (CPU, GPU, RAM, storage, and monitor). The scan runs locally on this PC.\n\nDo you want to continue?",
        "scan_modal_accept": "Authorize and continue",
        "scan_modal_cancel": "Cancel",
        "scan_auth_failed": "Authorization failed.",
        "scan_scanning": "Scanning hardware…",
        "scan_failed": "Hardware detection failed.",
        "scan_generating": "Done. Generating diagnosis…",
        "net_error_retry": "Network error. Please try again.",
        "diag_title": "Diagnosis",
        "diag_header": "Diagnosis dashboard",
        "diag_sub": "Quick view of status, balance, and recommendations for your use.",
        "overall_title": "Overall status",
        "overall_label": "Overall utilization",
        "overall_sub": "Estimated performance and stability for your use.",
        "score": "Score",
        "component_health": "Component health",
        "impact_cpu": "Affects FPS lows and multitasking.",
        "impact_gpu": "Affects FPS, resolution, and quality.",
        "impact_ram": "Affects stutter, loading, and stability.",
        "impact_storage": "Affects load times and responsiveness.",
        "hud_cpu": "CPU utilization",
        "hud_gpu": "GPU utilization",
        "hud_res": "Target resolution",
        "hud_hz": "Refresh rate",
        "hw_detected": "Detected hardware (automatic)",
        "hw_disks": "Disks (detected)",
        "hw_psu_note": "The PSU cannot be detected automatically.",
        "os_short": "OS",
        "monitor": "Monitor",
        "storage": "Storage",
        "disk": "Disk",
        "usage_short": "Use",
        "bottlenecks": "Bottlenecks",
        "edit_register": "Edit registration",
        "registered_team": "Registered PC",
        "dictamen": "Technical summary",
        "no_critical": "No critical issues detected with the provided info.",
        "recs_guides": "Recommendations and guides",
        "best_practices": "Best practices",
        "warnings": "Warnings",
        "guide_prefix": "Guide:",
        "ask_chat": "Ask in chat",
        "update_hw": "Update hardware",
        "chat_title": "Chat",
        "chat_header": "Support chat",
        "chat_sub": "Ask technical questions and get answers with your PC context.",
        "context": "Context",
        "status": "Status",
        "no_team": "No PC registered yet.",
        "register_hw": "Register hardware",
        "send": "Send",
        "chat_input_ph": "e.g. What should I upgrade first?",
        "chat_net_error": "Network error. Please try again.",
        "chat_no_reply": "I couldn't answer right now.",
        "action_view_hw": "View my hardware",
        "action_register_hw": "Register hardware",
        "action_symptom_fps": "FPS drops / stutters",
        "action_symptom_temps": "High temperatures",
        "action_symptom_stability": "Restarts / crashes",
        "action_symptom_network": "Ping / network",
        "action_symptom_drivers": "Drivers",
        "action_upgrade_priorities": "What should I upgrade first?",
        "action_reset_chat": "Reset chat",
        "action_review_drivers": "Check drivers",
        "action_review_temps": "Check temperatures",
        "action_also_stutter": "I also have stutters/FPS",
        "action_also_restart": "It also shuts down/restarts",
        "action_optimize_settings": "Optimize settings (game/OS)",
        "action_streaming_setup": "Set up streaming (OBS)",
        "action_monitor_calibration": "Calibrate monitor (Hz/HDR/Sync)",
        "action_audio_mic": "Audio/Microphone",
        "action_security_malware": "Security/anti‑malware",
        "action_maintenance_cleaning": "Maintenance/Cleaning",
        "action_os_clean_install": "Clean OS install",
        "action_storage_migration": "Migrate/clone system to SSD",
        "action_undervolt_overclock": "Undervolt/Overclock (safe)",
        "action_msg_show_context": "context",
        "action_msg_upgrade_priorities": "what should I upgrade first",
        "action_msg_symptom_fps": "I have FPS drops",
        "action_msg_symptom_temps": "I have high temperatures",
        "action_msg_symptom_network": "I have high ping",
        "action_msg_symptom_stability": "it restarts or crashes while gaming",
        "action_msg_symptom_drivers": "driver issues",
        "action_msg_help": "help",
        "action_msg_reset": "reset chat",
        "action_msg_optimize_settings": "optimize settings",
        "action_msg_streaming_setup": "set up streaming",
        "action_msg_monitor_calibration": "calibrate monitor",
        "action_msg_audio_mic": "audio or microphone",
        "action_msg_security_malware": "security or malware",
        "action_msg_maintenance_cleaning": "maintenance or cleaning",
        "action_msg_os_clean_install": "clean OS install",
        "action_msg_storage_migration": "migrate or clone system to ssd",
        "action_msg_undervolt_overclock": "undervolt or overclock",
        "action_ask_budget": "I have a budget",
        "action_ask_country": "Which country are you buying from?",
        "action_msg_ask_budget": "my budget is",
        "action_msg_ask_country": "I'm in",
        "summary_no_diagnosis": "No diagnosis.",
        "summary_state": "Status: {estado} · {overall}%.",
        "summary_bottlenecks": "Bottlenecks: {items}",
        "summary_alerts": "Alerts: {items}",
        "summary_priority": "Priority: {items}",
        "unspecified": "Not specified",
        "intro_who": "engineer Leonardo Trespalacios",
        "intro_hi": "Hi, I'm {who}. How can I help you?",
        "intro_mode": "Mode: {mode}.",
        "mode_expert": "Expert AI",
        "mode_local": "Local assistant",
        "intro_prompt_1": "What issue do you need to solve? (FPS, temperature, restarts, network, drivers, upgrade)",
        "intro_prompt_2": "Tell me: game/app, what happens and since when (if you don't know exact data, that's fine).",
        "intro_prompt_2_short": "Tell me what happens and since when (if you don't know exact data, that's fine).",
        "intro_state": "Current status: {estado} · {overall}%.",
        "profile_name": "Name",
        "profile_game": "Game",
        "profile_objective": "Goal",

        "export_title": "Gamer Support · Teams and diagnosis report",
        "export_generated": "Generated: {generated_at}",
        "export_total": "Total records: {total}",
        "export_avg": "Average overall: {avg}%",
        "export_state": "Status",
        "export_count": "Count",
        "export_date": "Date",
        "export_os": "OS",
        "export_disk": "Disk",
        "export_capacity": "Capacity",
        "export_resolution": "Resolution",
        "export_usage": "Usage",
        "export_source": "Source",
        "export_overall": "Overall %",
        "export_cpu": "CPU %",
        "export_gpu": "GPU %",
        "export_ram": "RAM %",
        "export_storage": "Disk %",
        "export_bottlenecks": "Bottlenecks",
        "export_alerts": "Alerts",
        "export_recs": "Recommendations",
    },
}


def _t_lang(lang: str, key: str, **kwargs: Any) -> str:
    base = TRANSLATIONS.get(lang, {})
    fallback = TRANSLATIONS.get("es", {})
    value = base.get(key) or fallback.get(key) or key
    try:
        return str(value).format(**kwargs)
    except Exception:
        return str(value)


@app.context_processor
def inject_ui_style():
    return {"ui": _normalize_ui_style(request.cookies.get("ui-style"))}


@app.context_processor
def inject_i18n():
    lang = _current_lang()

    def t(key: str) -> str:
        return _t_lang(lang, key)

    return {"lang": lang, "t": t}

OPTIONS: dict[str, list[str]] = {
    "so": ["macOS", "Windows 11", "Windows 10", "Linux (Ubuntu)", "Linux (Arch)", "Otro"],
    "cpu": [
        "Intel Core i3 (10ª gen o mejor)",
        "Intel Core i5 (10ª gen o mejor)",
        "Intel Core i7 (10ª gen o mejor)",
        "Intel Core i9 (10ª gen o mejor)",
        "AMD Ryzen 3 (3000 o mejor)",
        "AMD Ryzen 5 (3000 o mejor)",
        "AMD Ryzen 7 (3000 o mejor)",
        "AMD Ryzen 9 (3000 o mejor)",
        "Otro",
    ],
    "gpu": [
        "NVIDIA GTX 1650/1660",
        "NVIDIA RTX 2060/2070",
        "NVIDIA RTX 3060/3070",
        "NVIDIA RTX 4060/4070",
        "NVIDIA RTX 4080/4090",
        "AMD RX 6600/6650 XT",
        "AMD RX 6700 XT/6750 XT",
        "AMD RX 7600/7700 XT",
        "AMD RX 7800 XT/7900 XT",
        "Otro",
    ],
    "ram": ["8 GB", "16 GB", "32 GB", "64 GB", "Otro"],
    "almacenamiento_tipo": ["HDD (SATA)", "SSD (SATA)", "SSD (NVMe)", "Otro"],
    "almacenamiento_capacidad": ["256 GB", "512 GB", "1 TB", "2 TB", "4 TB", "Otro"],
    "psu": ["450 W", "550 W", "650 W", "750 W", "850 W", "1000 W+", "Otro"],
    "resolucion": ["1920×1080 (1080p)", "2560×1440 (1440p)", "3840×2160 (4K)", "Otro"],
    "hz": ["60 Hz", "120 Hz", "144 Hz", "165 Hz", "240 Hz", "360 Hz", "Otro"],
    "uso": [
        "Gaming competitivo (FPS/eSports)",
        "Gaming AAA (alta calidad)",
        "Streaming",
        "Edición (video/3D)",
        "Mixto",
        "Otro",
    ],
}

BRAND_CATALOG: list[dict[str, Any]] = [
    {
        "nombre": "Apple",
        "sistemasOperativos": ["macOS"],
        "tiposDispositivo": ["Laptop", "Desktop"],
        "modelos": [
            "MacBook Air M2",
            "MacBook Pro 14‑inch M2‑Pro",
            "MacBook Pro 16‑inch M2‑Max",
            "iMac 24‑inch M1",
            "Mac Mini M2",
        ],
        "accesorios": [
            "Magic Mouse",
            "Magic Keyboard",
            "AirPods Pro",
            "Magic Trackpad",
            "Apple TV 4K (para juegos Apple Arcade)",
        ],
        "referencias": ["Apple Store", "Apple Support", "Apple Arcade"],
    },
    {
        "nombre": "HP",
        "sistemasOperativos": ["Windows", "Linux"],
        "tiposDispositivo": ["Desktop", "Laptop", "Mini‑PC"],
        "modelos": [
            "HP Omen 16‑inch (RTX 4090)",
            "HP Omen 45L Desktop",
            "HP Victus 16‑inch (RTX 4070)",
            "HP Pavilion Gaming 15 (Ryzen 7)",
            "HP EliteDesk 800 G6 Mini",
        ],
        "accesorios": [
            "HP OMEN 300 Gaming Mouse",
            "OMEN 7.0 Mechanical Keyboard",
            "HP X4000b Wireless Mouse",
            "HP X2500 Gaming Headset",
        ],
        "referencias": ["HP Store", "HP Support", "HP Omen Community"],
    },
    {
        "nombre": "ASUS ROG",
        "sistemasOperativos": ["Windows"],
        "tiposDispositivo": ["Desktop", "Laptop", "Mini‑PC"],
        "modelos": [
            "ROG Strix Scar 18 (RTX 4090)",
            "ROG Zephyrus G18 (RTX 4080)",
            "ROG Flow X13 (RTX 4050)",
            "ROG Strix G35DX (Desktop)",
            "ROG Ally Portable Gaming Hand‑Held (Windows)",
        ],
        "accesorios": [
            "ROG Chakram Pro Mouse",
            "ROG Strix Scope TKL Keyboard",
            "ROG Delta S Headset",
            "ROG Kunai 3 Controller",
        ],
        "referencias": ["ASUS ROG Store", "ROG Forum", "ROG Support"],
    },
    {
        "nombre": "MSI Gaming",
        "sistemasOperativos": ["Windows"],
        "tiposDispositivo": ["Desktop", "Laptop", "Mini‑PC"],
        "modelos": [
            "MSI Raider GE78 (RTX 4090)",
            "MSI Stealth 15M (RTX 4070)",
            "MSI Summit E13 (AMD Ryzen 9 7950X)",
            "MSI Vector GP (Mini‑PC)",
        ],
        "accesorios": [
            "MSI Clutch Pro Mouse",
            "MSI GK70 Keyboard",
            "MSI Imposter GX71 Headset",
            "MSI DragonForm Gaming Chair",
        ],
        "referencias": ["MSI Store", "MSI Community", "MSI Support"],
    },
    {
        "nombre": "Alienware",
        "sistemasOperativos": ["Windows"],
        "tiposDispositivo": ["Desktop", "Laptop"],
        "modelos": [
            "Alienware Aurora R15 (RTX 4090)",
            "Alienware m18 (RTX 4080)",
            "Alienware x15 R2 (RTX 4070)",
            "Alienware Area‑51m (Desktop)",
        ],
        "accesorios": [
            "Alienware AW510K Mechanical Keyboard",
            "Alienware 51 Wired Mouse",
            "Alienware AW720H Headset",
            "Alienware Gaming Monitor 34‑inch 144 Hz",
        ],
        "referencias": ["Dell Store", "Alienware Support", "Alienware Community"],
    },
    {
        "nombre": "Acer Predator",
        "sistemasOperativos": ["Windows"],
        "tiposDispositivo": ["Desktop", "Laptop"],
        "modelos": [
            "Predator Orion 5000 (RTX 4090)",
            "Predator Helios 300 (RTX 4070)",
            "Predator Triton 500 (RTX 4080)",
            "Predator X34 (34‑inch 144 Hz)",
        ],
        "accesorios": [
            "Predator Cestus Pro Mouse",
            "Predator KILL Keyboard",
            "Predator THR 900 Gaming Headset",
            "Predator Gaming Chair",
        ],
        "referencias": ["Acer Store", "Predator Community", "Acer Support"],
    },
    {
        "nombre": "Lenovo Legion",
        "sistemasOperativos": ["Windows"],
        "tiposDispositivo": ["Desktop", "Laptop"],
        "modelos": [
            "Legion 7i (RTX 4090)",
            "Legion 5 Pro (AMD 5600H + RTX 3060)",
            "Legion Tower 7i (Desktop)",
            "Legion Slim 7 (RTX 3070)",
        ],
        "accesorios": [
            "Legion TrueStrike Keyboard",
            "Legion Recon Gaming Mouse",
            "Legion H500 Headset",
            "Legion 5i Monitor 165 Hz",
        ],
        "referencias": ["Lenovo Store", "Legion Forum", "Lenovo Support"],
    },
    {
        "nombre": "Gigabyte AORUS",
        "sistemasOperativos": ["Windows"],
        "tiposDispositivo": ["Desktop", "Laptop"],
        "modelos": [
            "AORUS 17X (RTX 4090)",
            "AORUS 15G (RTX 4080)",
            "AORUS 7090 (Desktop, RTX 4090)",
            "AORUS 34‑inch Curved Gaming Monitor",
        ],
        "accesorios": ["AORUS GK200 Keyboard", "AORUS F8 Mouse", "AORUS H2 Headset"],
        "referencias": ["Gigabyte Store", "AORUS Community", "Gigabyte Support"],
    },
    {
        "nombre": "Razer Blade",
        "sistemasOperativos": ["Windows"],
        "tiposDispositivo": ["Laptop", "Desktop (Razer Blade Desktop)"],
        "modelos": [
            "Razer Blade 18 (RTX 4090)",
            "Razer Blade 16 (RTX 4080)",
            "Razer Blade 14 (AMD Ryzen 9 + RTX 4060)",
        ],
        "accesorios": [
            "Razer BlackWidow V3 Pro Keyboard",
            "Razer Viper Ultimate Mouse",
            "Razer Kraken X Headset",
            "Razer Basilisk X HyperSpeed",
        ],
        "referencias": ["Razer Store", "Razer Support", "Razer Community"],
    },
    {
        "nombre": "Corsair One",
        "sistemasOperativos": ["Windows", "Linux"],
        "tiposDispositivo": ["Mini‑PC", "Desktop"],
        "modelos": [
            "Corsair One i300 (RTX 4090)",
            "Corsair One i200 (RTX 4080)",
        ],
        "accesorios": [
            "Corsair iCUE Keyboard",
            "Corsair M65 RGB Elite Mouse",
            "Corsair Virtuoso RGB Wireless Headset",
        ],
        "referencias": ["Corsair Store", "Corsair Support", "Corsair Community"],
    },
    {
        "nombre": "Nvidia",
        "sistemasOperativos": ["Windows", "Linux"],
        "tiposDispositivo": ["GPU"],
        "modelos": [
            "GeForce RTX 4090 Founders Edition",
            "GeForce RTX 4080",
            "GeForce RTX 4070 Ti",
        ],
        "accesorios": ["Nvidia Reflex Low‑Latency Kit", "Nvidia Broadcast Software"],
        "referencias": ["Nvidia Store", "Nvidia Support", "Nvidia Community"],
    },
    {
        "nombre": "AMD",
        "sistemasOperativos": ["Windows", "Linux"],
        "tiposDispositivo": ["GPU", "CPU"],
        "modelos": [
            "Radeon RX 7900 XT",
            "Radeon RX 7900 XTX",
            "Ryzen 9 7950X",
            "Ryzen 7 7700X",
        ],
        "accesorios": ["AMD Radeon Software", "AMD Link App"],
        "referencias": ["AMD Store", "AMD Support", "AMD Community"],
    },
    {
        "nombre": "PlayStation",
        "sistemasOperativos": ["PlayStation‑OS"],
        "tiposDispositivo": ["Consola"],
        "modelos": [
            "PlayStation 5",
            "PlayStation 5 Digital‑Edition",
            "PlayStation 5 Pro (rumorado 2024)",
        ],
        "accesorios": [
            "DualSense Wireless Controller",
            "DualSense Edge Pro",
            "PlayStation VR2",
            "Pulse 3D Headset",
        ],
        "referencias": ["PlayStation Store", "PlayStation Support", "PlayStation Community"],
    },
    {
        "nombre": "Xbox",
        "sistemasOperativos": ["Xbox‑OS"],
        "tiposDispositivo": ["Consola"],
        "modelos": ["Xbox Series X", "Xbox Series S", "Xbox Series X 2024 Refresh"],
        "accesorios": [
            "Xbox Wireless Controller",
            "Xbox Elite Series 2",
            "Xbox Game Pass Subscription",
            "Xbox Wireless Headset",
        ],
        "referencias": ["Microsoft Store", "Xbox Support", "Xbox Community"],
    },
    {
        "nombre": "Nintendo",
        "sistemasOperativos": ["Nintendo‑OS"],
        "tiposDispositivo": ["Consola", "Hand‑Held"],
        "modelos": ["Nintendo Switch OLED", "Nintendo Switch Lite"],
        "accesorios": [
            "Nintendo Switch Pro Controller",
            "Nintendo Joy‑Cons",
            "Nintendo Labo Kit",
        ],
        "referencias": ["Nintendo Store", "Nintendo Support", "Nintendo Community"],
    },
    {
        "nombre": "Meta",
        "sistemasOperativos": ["Android‑based (Quest)"],
        "tiposDispositivo": ["VR‑Headset"],
        "modelos": ["Meta Quest 3", "Meta Quest 2 (2022)"],
        "accesorios": ["Meta Touch Controllers", "Meta Elite Strap", "Meta VR Backpack"],
        "referencias": ["Meta Store", "Meta Support", "Meta Community"],
    },
    {
        "nombre": "Valve",
        "sistemasOperativos": ["SteamOS"],
        "tiposDispositivo": ["VR‑Headset"],
        "modelos": ["Valve Index"],
        "accesorios": ["Index Controllers (Knuckles)", "Index Base Stations", "Index Audio Strap"],
        "referencias": ["Valve Store", "Valve Support", "Valve Community"],
    },
]

def _brand_names() -> list[str]:
    return [str(b.get("nombre") or "") for b in BRAND_CATALOG]


def _db_path() -> str:
    return os.path.join(os.path.dirname(__file__), "gamer_support.sqlite3")


def _db_connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def _db_init() -> None:
    with _db_connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS team_records (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              created_at TEXT NOT NULL,
              so TEXT NOT NULL,
              cpu TEXT NOT NULL,
              gpu TEXT NOT NULL,
              ram TEXT NOT NULL,
              psu TEXT NOT NULL,
              almacenamiento_tipo TEXT NOT NULL,
              almacenamiento_capacidad TEXT NOT NULL,
              resolucion TEXT NOT NULL,
              hz TEXT NOT NULL,
              uso TEXT NOT NULL,
              source TEXT NOT NULL,
              ip TEXT NOT NULL
            )
            """.strip()
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_team_records_created_at ON team_records(created_at)")


def _db_insert_team(team: dict[str, str], source: str) -> None:
    _db_init()
    created_at = datetime.now(timezone.utc).isoformat()
    ip = (request.remote_addr or "").strip()[:64]
    values = (
        created_at,
        (team.get("so") or "").strip(),
        (team.get("cpu") or "").strip(),
        (team.get("gpu") or "").strip(),
        (team.get("ram") or "").strip(),
        (team.get("psu") or "").strip(),
        (team.get("almacenamiento_tipo") or "").strip(),
        (team.get("almacenamiento_capacidad") or "").strip(),
        (team.get("resolucion") or "").strip(),
        (team.get("hz") or "").strip(),
        (team.get("uso") or "").strip(),
        (source or "registro").strip()[:24],
        ip,
    )
    with _db_connect() as conn:
        conn.execute(
            """
            INSERT INTO team_records (
              created_at, so, cpu, gpu, ram, psu,
              almacenamiento_tipo, almacenamiento_capacidad, resolucion, hz, uso,
              source, ip
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """.strip(),
            values,
        )


def _db_all_teams(limit: int = 5000) -> list[dict[str, str]]:
    _db_init()
    with _db_connect() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, so, cpu, gpu, ram, psu,
                   almacenamiento_tipo, almacenamiento_capacidad, resolucion, hz, uso,
                   source, ip
            FROM team_records
            ORDER BY id DESC
            LIMIT ?
            """.strip(),
            (int(limit),),
        ).fetchall()
    out: list[dict[str, str]] = []
    for r in rows:
        out.append({k: str(r[k]) for k in r.keys()})
    return out


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/set-ui/<style>")
def set_ui(style: str):
    normalized = _normalize_ui_style(style)
    resp = make_response(redirect(request.referrer or url_for("index")))
    resp.set_cookie("ui-style", normalized, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@app.get("/set-lang/<lang>")
def set_lang(lang: str):
    normalized = _normalize_lang(lang)
    resp = make_response(redirect(request.referrer or url_for("index")))
    resp.set_cookie("lang", normalized, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@app.post("/resultado")
def resultado():
    nombre = request.form.get("nombre", "").strip()
    juego = request.form.get("juego", "").strip()
    problema = request.form.get("problema", "").strip()
    consulta = request.form.get("consulta", "").strip()

    if not problema and consulta:
        problema = consulta

    return render_template(
        "resultado.html",
        nombre=nombre,
        juego=juego,
        problema=problema,
    )


def _resolve_other(selected: str, other_value: str) -> str:
    selected = (selected or "").strip()
    other_value = (other_value or "").strip()
    if selected.lower() == "otro" and other_value:
        return other_value
    return selected


def _parse_watts(text: str) -> Optional[int]:
    if not text:
        return None
    match = re.search(r"(\d{3,4})", text)
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def _tier_from_choice(choice: str, tiers: dict[str, int], default: int = 3) -> int:
    if not choice:
        return default
    return tiers.get(choice, default)


def _team_from_form(form: Any) -> dict[str, str]:
    def _multi(name: str) -> list[str]:
        try:
            vals = form.getlist(name)
        except Exception:
            v = form.get(name)
            vals = [v] if v else []
        return [str(x).strip() for x in vals if str(x).strip()]
    so = _resolve_other(form.get("so"), form.get("so_otro"))
    marca = _resolve_other(form.get("marca"), form.get("marca_otro"))
    tipo = _resolve_other(form.get("tipo_dispositivo"), form.get("tipo_dispositivo_otro"))
    modelo = _resolve_other(form.get("modelo"), form.get("modelo_otro"))
    acc_list = _multi("accesorios")
    acc_other = (form.get("accesorios_otro") or "").strip()
    acc_list = [a for a in acc_list if a.lower() != "otro"]
    if acc_other:
        acc_list.append(acc_other)
    accesorio = acc_list[0] if acc_list else _resolve_other(form.get("accesorio"), form.get("accesorio_otro"))
    return {
        "so": so,
        "marca": marca,
        "tipo_dispositivo": tipo,
        "modelo": modelo,
        "accesorio": accesorio,
        "accesorios": ", ".join(acc_list),
        "cpu": _resolve_other(form.get("cpu"), form.get("cpu_otro")),
        "gpu": _resolve_other(form.get("gpu"), form.get("gpu_otro")),
        "ram": _resolve_other(form.get("ram"), form.get("ram_otro")),
        "almacenamiento_tipo": _resolve_other(
            form.get("almacenamiento_tipo"), form.get("almacenamiento_tipo_otro")
        ),
        "almacenamiento_capacidad": _resolve_other(
            form.get("almacenamiento_capacidad"), form.get("almacenamiento_capacidad_otro")
        ),
        "psu": _resolve_other(form.get("psu"), form.get("psu_otro")),
        "resolucion": _resolve_other(form.get("resolucion"), form.get("resolucion_otro")),
        "hz": _resolve_other(form.get("hz"), form.get("hz_otro")),
        "uso": _resolve_other(form.get("uso"), form.get("uso_otro")),
    }


def _compute_diagnosis(team: dict[str, str]) -> dict[str, Any]:
    cpu_tiers = {
        "Intel Core i3 (10ª gen o mejor)": 2,
        "Intel Core i5 (10ª gen o mejor)": 3,
        "Intel Core i7 (10ª gen o mejor)": 4,
        "Intel Core i9 (10ª gen o mejor)": 5,
        "AMD Ryzen 3 (3000 o mejor)": 2,
        "AMD Ryzen 5 (3000 o mejor)": 3,
        "AMD Ryzen 7 (3000 o mejor)": 4,
        "AMD Ryzen 9 (3000 o mejor)": 5,
    }
    gpu_tiers = {
        "NVIDIA GTX 1650/1660": 2,
        "NVIDIA RTX 2060/2070": 3,
        "NVIDIA RTX 3060/3070": 4,
        "NVIDIA RTX 4060/4070": 4,
        "NVIDIA RTX 4080/4090": 5,
        "AMD RX 6600/6650 XT": 3,
        "AMD RX 6700 XT/6750 XT": 4,
        "AMD RX 7600/7700 XT": 4,
        "AMD RX 7800 XT/7900 XT": 5,
    }
    ram_tiers = {"8 GB": 2, "16 GB": 3, "32 GB": 5, "64 GB": 5}
    storage_tiers = {"HDD (SATA)": 1, "SSD (SATA)": 3, "SSD (NVMe)": 5}
    res_tiers = {"1920×1080 (1080p)": 3, "2560×1440 (1440p)": 4, "3840×2160 (4K)": 5}

    cpu_tier = _tier_from_choice(team.get("cpu", ""), cpu_tiers, default=3)
    gpu_tier = _tier_from_choice(team.get("gpu", ""), gpu_tiers, default=3)
    ram_tier = _tier_from_choice(team.get("ram", ""), ram_tiers, default=3)
    storage_tier = _tier_from_choice(team.get("almacenamiento_tipo", ""), storage_tiers, default=3)
    res_tier = _tier_from_choice(team.get("resolucion", ""), res_tiers, default=3)

    psu_watts = _parse_watts(team.get("psu", ""))

    usage = (team.get("uso") or "").lower()
    usage_bias_gpu = "aaa" in usage or "competitivo" in usage or "gaming" in usage
    usage_bias_cpu = "edición" in usage or "edicion" in usage or "stream" in usage

    issues: list[dict[str, str]] = []
    bottlenecks: list[str] = []
    recommendations: list[dict[str, Any]] = []

    component_scores = {
        "CPU": int((cpu_tier / 5) * 100),
        "GPU": int((gpu_tier / 5) * 100),
        "RAM": int((ram_tier / 5) * 100),
        "Almacenamiento": int((storage_tier / 5) * 100),
    }

    balance_gap = abs(cpu_tier - gpu_tier)
    if balance_gap >= 2:
        if cpu_tier < gpu_tier:
            bottlenecks.append("CPU por debajo de la GPU (posible cuello de botella en cargas CPU-bound)")
        else:
            bottlenecks.append("GPU por debajo de la CPU (posible cuello de botella en juegos/3D)")

    if usage_bias_gpu and gpu_tier < res_tier:
        issues.append(
            {
                "titulo": "GPU limitada para la resolución objetivo",
                "detalle": "La GPU puede quedarse corta para mantener FPS estables a esa resolución.",
            }
        )
        recommendations.append(
            {
                "componente": "GPU",
                "por_que": "Subir un nivel de GPU mejora FPS y estabilidad a tu resolución.",
                "dificultad": "Media",
                "buenas_practicas": [
                    "Desinstala drivers anteriores con cuidado y reinstala drivers limpios.",
                    "Verifica el espacio del gabinete y conectores PCIe de la fuente.",
                ],
                "advertencias": [
                    "Asegura potencia suficiente en la fuente antes de actualizar GPU.",
                    "Controla temperaturas y flujo de aire después del cambio.",
                ],
            }
        )

    if usage_bias_cpu and cpu_tier < 3:
        issues.append(
            {
                "titulo": "CPU ajustada para multitarea/streaming",
                "detalle": "Streaming/edición suele requerir más hilos y caché para evitar stutter.",
            }
        )
        recommendations.append(
            {
                "componente": "CPU",
                "por_que": "Una CPU de gama media/alta mejora estabilidad en multitarea.",
                "dificultad": "Alta",
                "buenas_practicas": [
                    "Actualiza BIOS si es necesario para compatibilidad.",
                    "Revisa compatibilidad de socket/chipset y cooler.",
                ],
                "advertencias": [
                    "Cambios de plataforma pueden requerir nueva placa/RAM.",
                    "Verifica temperaturas y pasta térmica.",
                ],
            }
        )

    if ram_tier <= 2 and ("gaming" in usage or "aaa" in usage or "edición" in usage or "edicion" in usage):
        issues.append(
            {
                "titulo": "RAM baja para el uso principal",
                "detalle": "8 GB puede generar stutter, cierres o paginación a disco en juegos modernos.",
            }
        )
        recommendations.append(
            {
                "componente": "RAM",
                "por_que": "16–32 GB reduce stutter y mejora estabilidad general.",
                "dificultad": "Baja",
                "buenas_practicas": [
                    "Instala módulos en dual-channel si tu placa lo soporta.",
                    "Activa XMP/EXPO si corresponde y es estable.",
                ],
                "advertencias": [
                    "No mezcles kits con frecuencias/latencias muy distintas si puedes evitarlo."
                ],
            }
        )

    if storage_tier <= 1:
        issues.append(
            {
                "titulo": "Almacenamiento lento",
                "detalle": "Un HDD puede causar tiempos de carga altos y stutter por streaming de datos.",
            }
        )
        recommendations.append(
            {
                "componente": "Almacenamiento",
                "por_que": "SSD (ideal NVMe) mejora carga, respuesta y estabilidad.",
                "dificultad": "Baja",
                "buenas_practicas": [
                    "Clona el sistema o reinstala en SSD para mejor resultado.",
                    "Deja 10–15% libre para mantener rendimiento.",
                ],
                "advertencias": ["Revisa si tu placa soporta NVMe antes de comprar."],
            }
        )

    if psu_watts is not None:
        expected_psu_min = 450
        if gpu_tier >= 4:
            expected_psu_min = 650
        if gpu_tier >= 5:
            expected_psu_min = 750
        if psu_watts < expected_psu_min:
            issues.append(
                {
                    "titulo": "Fuente potencialmente insuficiente",
                    "detalle": "La potencia de la fuente puede limitar estabilidad bajo carga (picos).",
                }
            )
            recommendations.append(
                {
                    "componente": "Fuente de poder (PSU)",
                    "por_que": "Una PSU adecuada reduce reinicios, coil whine y caída de voltaje.",
                    "dificultad": "Media",
                    "buenas_practicas": [
                        "Prioriza certificación y calidad (no solo watts).",
                        "Usa cables correctos y evita adaptadores dudosos.",
                    ],
                    "advertencias": [
                        "No reutilices cables modulares de otra marca/fuente.",
                        "Corta energía y descarga estática antes de manipular.",
                    ],
                }
            )

    weights = {"CPU": 0.28, "GPU": 0.36, "RAM": 0.2, "Almacenamiento": 0.16}
    if usage_bias_cpu and not usage_bias_gpu:
        weights = {"CPU": 0.36, "GPU": 0.26, "RAM": 0.24, "Almacenamiento": 0.14}

    overall_score = int(
        component_scores["CPU"] * weights["CPU"]
        + component_scores["GPU"] * weights["GPU"]
        + component_scores["RAM"] * weights["RAM"]
        + component_scores["Almacenamiento"] * weights["Almacenamiento"]
    )

    if overall_score >= 80 and not issues:
        estado = "Óptimo"
    elif overall_score >= 55:
        estado = "Mejorable"
    else:
        estado = "Crítico"

    aprovechamiento = {
        "CPU": int(min(100, (cpu_tier / max(1, gpu_tier)) * 85)) if usage_bias_gpu else 70,
        "GPU": int(min(100, (gpu_tier / max(1, cpu_tier)) * 85)) if usage_bias_cpu else 80,
    }

    if not bottlenecks:
        bottlenecks.append("Sin cuellos de botella evidentes con la información ingresada")

    if not recommendations:
        recommendations.append(
            {
                "componente": "Mantenimiento",
                "por_que": "Mejoras de estabilidad y temperatura suelen dar resultados inmediatos.",
                "dificultad": "Baja",
                "buenas_practicas": [
                    "Limpia polvo y revisa flujo de aire.",
                    "Actualiza drivers GPU y chipset.",
                    "Monitorea temperaturas bajo carga.",
                ],
                "advertencias": ["Evita overclock agresivo si priorizas estabilidad."],
            }
        )

    return {
        "estado": estado,
        "overall_score": overall_score,
        "component_scores": component_scores,
        "bottlenecks": bottlenecks,
        "issues": issues,
        "recommendations": recommendations,
        "aprovechamiento": aprovechamiento,
    }


def _build_guide_steps(recommendation: dict[str, Any]) -> list[dict[str, str]]:
    componente = recommendation.get("componente", "")
    dificultad = recommendation.get("dificultad", "Media")
    base_steps = [
        {"titulo": "Preparación", "detalle": "Apaga el equipo, desconecta energía y descárgate estática."},
        {"titulo": "Verificación", "detalle": "Confirma compatibilidad física y de conectores antes del cambio."},
        {"titulo": "Instalación", "detalle": "Realiza el cambio con cuidado siguiendo el manual de tu placa/gabinete."},
        {"titulo": "Pruebas", "detalle": "Ejecuta pruebas de estabilidad y monitorea temperaturas."},
    ]
    if "Almacenamiento" in componente:
        base_steps.insert(
            2,
            {"titulo": "Migración", "detalle": "Clona el sistema o reinstala para mover el SO al SSD."},
        )
    if "CPU" in componente:
        base_steps.insert(
            1,
            {"titulo": "BIOS", "detalle": "Verifica versión de BIOS y soporte del CPU en tu placa madre."},
        )
    return [{"titulo": f"{componente} · {dificultad}", "detalle": ""}] + base_steps


def _clean_name(text: str) -> str:
    value = (text or "").strip()
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s'-]", "", value).strip()
    return value[:40]


def _extract_profile_updates(text: str) -> dict[str, str]:
    t = (text or "").strip()
    low = t.lower()
    updates: dict[str, str] = {}
    m = re.search(r"\bme llamo\s+([^\n,.]{2,40})", low, flags=re.IGNORECASE)
    if m:
        updates["nombre"] = _clean_name(m.group(1))
    m = re.search(r"\bmi nombre es\s+([^\n,.]{2,40})", low, flags=re.IGNORECASE)
    if m and "nombre" not in updates:
        updates["nombre"] = _clean_name(m.group(1))
    if any(w in low for w in ["fps", "rendimiento", "más fps", "mas fps"]):
        updates["objetivo"] = "FPS/fluidez"
    if any(w in low for w in ["temperatura", "calor", "throttle", "throttling"]):
        updates["objetivo"] = "Temperaturas/estabilidad"
    if any(w in low for w in ["ping", "latencia", "packet loss", "pérdida", "perdida"]):
        updates["objetivo"] = "Red/ping"
    if any(w in low for w in ["reinicia", "pantallazo", "bsod", "crash", "se apaga"]):
        updates["objetivo"] = "Estabilidad"
    m = re.search(r"\bjuego[:\s]+([^\n,.]{2,60})", t, flags=re.IGNORECASE)
    if m:
        updates["juego"] = (m.group(1) or "").strip()[:60]
    if "juego" not in updates:
        m = re.search(r"\bjuego(?:\s+principal)?\s*(?:es|:)?\s*([^\n,.]{2,60})", t, flags=re.IGNORECASE)
        if m:
            updates["juego"] = (m.group(1) or "").strip()[:60]
    if "juego" not in updates:
        m = re.search(r"\bestoy jugando\s+([^\n,.]{2,60})", t, flags=re.IGNORECASE)
        if m:
            updates["juego"] = (m.group(1) or "").strip()[:60]
    if "juego" not in updates:
        m = re.search(r"\bjugando\s+([^\n,.]{2,60})", t, flags=re.IGNORECASE)
        if m:
            updates["juego"] = (m.group(1) or "").strip()[:60]

    juego = updates.get("juego")
    if isinstance(juego, str) and juego.strip():
        cleaned = re.split(r"\s+(?:desde|hace)\s+", juego.strip(), maxsplit=1, flags=re.IGNORECASE)[0].strip()
        cleaned = re.sub(r"\s+(?:ayer|hoy)$", "", cleaned, flags=re.IGNORECASE).strip()
        updates["juego"] = cleaned[:60]

    return {k: v for k, v in updates.items() if v}


def _merge_profile(profile: Optional[dict[str, Any]], updates: dict[str, str]) -> dict[str, str]:
    base: dict[str, str] = {}
    if isinstance(profile, dict):
        for k, v in profile.items():
            if isinstance(k, str) and isinstance(v, str):
                base[k] = v
    for k, v in updates.items():
        base[k] = v
    return {k: v for k, v in base.items() if v} 


def _profile_line(profile: Optional[dict[str, Any]]) -> str:
    if not isinstance(profile, dict):
        return ""
    bits: list[str] = []
    lang = _current_lang()
    nombre = profile.get("nombre")
    if isinstance(nombre, str) and nombre.strip():
        bits.append(f"{_t_lang(lang, 'profile_name')}: {nombre.strip()}")
    juego = profile.get("juego")
    if isinstance(juego, str) and juego.strip():
        bits.append(f"{_t_lang(lang, 'profile_game')}: {juego.strip()}")
    objetivo = profile.get("objetivo")
    if isinstance(objetivo, str) and objetivo.strip():
        bits.append(f"{_t_lang(lang, 'profile_objective')}: {objetivo.strip()}")
    return " · ".join(bits)


def _chat_intro(
    team: Optional[dict[str, str]],
    diagnosis: Optional[dict[str, Any]],
    profile: Optional[dict[str, Any]],
) -> str:
    llm_enabled = bool(os.environ.get("OPENAI_API_KEY")) or _ollama_is_running()
    lang = _current_lang()
    who = _t_lang(lang, "intro_who")
    hi = _t_lang(lang, "intro_hi", who=who)
    mode = _t_lang(lang, "mode_expert") if llm_enabled else _t_lang(lang, "mode_local")
    mode_line = _t_lang(lang, "intro_mode", mode=mode)
    profile_bits = _profile_line(profile)
    profile_line = f"{profile_bits}\n\n" if profile_bits else ""
    if not team:
        return (
            f"{hi}\n"
            f"{mode_line}\n\n"
            f"{profile_line}"
            f"{_t_lang(lang, 'intro_prompt_1')}\n"
            f"{_t_lang(lang, 'intro_prompt_2')}"
        )
    estado = (diagnosis or {}).get("estado")
    overall = (diagnosis or {}).get("overall_score")
    estado_line = (
        _t_lang(lang, "intro_state", estado=estado, overall=overall) + "\n"
        if estado is not None and overall is not None
        else ""
    )
    return (
        f"{hi}\n"
        f"{mode_line}\n\n"
        f"{profile_line}"
        f"{estado_line}\n"
        f"{_t_lang(lang, 'intro_prompt_1')}\n"
        f"{_t_lang(lang, 'intro_prompt_2_short')}"
    )


def _chat_focus_from_text(t: str) -> Optional[str]:
    keys: list[tuple[str, list[str]]] = [
        ("gpu", ["gpu", "grafica", "gráfica", "tarjeta", "vram", "rtx", "gtx", "radeon"]),
        ("cpu", ["cpu", "procesador", "ryzen", "intel", "i5", "i7", "i9", "hilos"]),
        ("ram", ["ram", "memoria", "ddr", "xmp", "docp"]),
        ("storage", ["ssd", "nvme", "disco", "almacenamiento", "hdd", "sata"]),
        ("psu", ["psu", "fuente", "watt", "watts", "poder", "voltaje"]),
        ("temps", ["temp", "temper", "calor", "thermal", "throttle", "throttling"]),
        ("drivers", ["driver", "drivers", "nvidia", "amd", "ddu", "chipset"]),
        ("network", ["red", "ping", "latencia", "packet", "perdida", "pérdida", "wifi", "ethernet"]),
        ("fps", ["fps", "stutter", "tiron", "tirones", "lag", "microstutter", "frametime"]),
        ("stability", ["crash", "cuelga", "reinicia", "reinicio", "pantallazo", "bsod", "error"]),
        ("upgrade", ["upgrade", "mejorar", "mejora", "actualizar", "cambiar", "comprar"]),
        ("install", ["instalar", "instalacion", "instalación", "montar", "armar"]),
        ("settings", ["config", "ajustes", "settings", "optimizar", "optimization"]),
        ("streaming", ["stream", "obs", "twitch", "youtube", "grabacion", "grabación", "captura"]),
        ("monitor", ["monitor", "calibracion", "calibración", "hdr", "freesync", "gsync", "color"]),
        ("audio", ["audio", "mic", "microfono", "micrófono", "headset", "sonido"]),
        ("peripherals", ["perifericos", "periféricos", "mouse", "teclado", "gamepad", "control"]),
        ("os_install", ["instalacion limpia", "instalación limpia", "clean install", "reinstalar", "formatear"]),
        ("migration", ["migrar", "migración", "clonar", "clonación", "mover sistema", "mover so"]),
        ("security", ["virus", "malware", "seguridad", "proteccion", "protección", "antivirus"]),
        ("maintenance", ["limpieza", "mantenimiento", "polvo"]),
        ("undervolt", ["undervolt", "overclock", "oc", "uv"]),
    ]
    for key, words in keys:
        if any(w in t for w in words):
            return key
    return None


def _last_user_focus(history: list[dict[str, str]]) -> Optional[str]:
    for item in reversed(history or []):
        if item.get("role") != "user":
            continue
        focus = _chat_focus_from_text((item.get("text") or "").lower())
        if focus:
            return focus
    return None


def _team_line(team: dict[str, str]) -> str:
    lang = _current_lang()
    unspecified = _t_lang(lang, "unspecified")
    return (
        f"CPU: {team.get('cpu') or unspecified} · GPU: {team.get('gpu') or unspecified} · "
        f"RAM: {team.get('ram') or unspecified} · {_t_lang(lang, 'disk')}: {team.get('almacenamiento_tipo') or unspecified} · "
        f"{_t_lang(lang, 'monitor')}: {team.get('resolucion') or unspecified} @ {team.get('hz') or unspecified} · "
        f"{_t_lang(lang, 'usage_short')}: {team.get('uso') or unspecified}"
    )


def _pick_recommendations(diagnosis: Optional[dict[str, Any]], limit: int = 3) -> list[dict[str, Any]]:
    recs = (diagnosis or {}).get("recommendations") or []
    if not isinstance(recs, list):
        return []
    return [r for r in recs if isinstance(r, dict)][:limit]


def _is_greeting(t_norm: str) -> bool:
    greetings = [
        "hola",
        "hello",
        "hi",
        "hey",
        "buenas",
        "buenos dias",
        "buenos días",
        "buenas tardes",
        "buenas noches",
        "que tal",
        "qué tal",
    ]
    return t_norm in greetings or any(t_norm.startswith(g + " ") for g in greetings)


def _chat_intent(text: str) -> str:
    t = (text or "").lower()
    t_norm = re.sub(r"\s+", " ", t).strip()
    if not t_norm:
        return "empty"
    if _is_greeting(t_norm):
        return "greeting"
    if any(x in t_norm for x in ["gracias", "muchas gracias", "thx", "thanks"]):
        return "thanks"
    if any(w in t_norm for w in ["reset", "reiniciar", "borrar chat", "limpiar chat", "clear"]):
        return "reset"
    if any(
        w in t_norm
        for w in [
            "ayuda",
            "help",
            "menu",
            "menú",
            "opciones",
            "acciones",
            "botones",
            "qué puedes hacer",
            "que puedes hacer",
        ]
    ):
        return "help"
    if any(w in t_norm for w in ["adios", "adiós", "chau", "chao", "hasta luego", "nos vemos", "bye"]):
        return "goodbye"
    if any(w in t_norm for w in ["resumen", "equipo", "context", "contexto", "specs", "especificaciones"]):
        return "show_context"
    return "other"


def _chat_action_message(action_id: str) -> Optional[str]:
    lang = _current_lang()
    mapping: dict[str, str] = {
        "show_context": "action_msg_show_context",
        "upgrade_priorities": "action_msg_upgrade_priorities",
        "symptom_fps": "action_msg_symptom_fps",
        "symptom_temps": "action_msg_symptom_temps",
        "symptom_network": "action_msg_symptom_network",
        "symptom_stability": "action_msg_symptom_stability",
        "symptom_drivers": "action_msg_symptom_drivers",
        "help": "action_msg_help",
        "reset_chat": "action_msg_reset",
        "optimize_settings": "action_msg_optimize_settings",
        "streaming_setup": "action_msg_streaming_setup",
        "monitor_calibration": "action_msg_monitor_calibration",
        "audio_mic": "action_msg_audio_mic",
        "security_malware": "action_msg_security_malware",
        "maintenance_cleaning": "action_msg_maintenance_cleaning",
        "os_clean_install": "action_msg_os_clean_install",
        "storage_migration": "action_msg_storage_migration",
        "undervolt_overclock": "action_msg_undervolt_overclock",
        "ask_budget": "action_msg_ask_budget",
        "ask_country": "action_msg_ask_country",
    }
    action_norm = (action_id or "").strip().lower()
    key = mapping.get(action_norm)
    return _t_lang(lang, key) if key else None


def _chat_context_payload(
    team: Optional[dict[str, str]],
    diagnosis: Optional[dict[str, Any]],
    profile: Optional[dict[str, Any]],
    focus: Optional[str],
    intent: str,
) -> dict[str, Any]:
    from flask import session
    game = ""
    objective = ""
    if isinstance(profile, dict):
        if isinstance(profile.get("juego"), str):
            game = (profile.get("juego") or "").strip()
        if isinstance(profile.get("objetivo"), str):
            objective = (profile.get("objetivo") or "").strip()
    estado = (diagnosis or {}).get("estado") if isinstance(diagnosis, dict) else None
    overall = (diagnosis or {}).get("overall_score") if isinstance(diagnosis, dict) else None
    ctx: dict[str, Any] = {
        "version": 1,
        "intent": intent,
        "focus": focus or "",
        "game": game,
        "objective": objective,
        "has_team": bool(team),
    }
    if estado is not None:
        ctx["estado"] = estado
    if overall is not None:
        ctx["overall"] = overall
    session_ctx = session.get("chat_ctx") if isinstance(session.get("chat_ctx"), dict) else {}
    vars_map: dict[str, str] = {}
    incoming_vars = session_ctx.get("variables")
    if isinstance(incoming_vars, dict):
        for k, v in incoming_vars.items():
            if isinstance(k, str) and isinstance(v, str):
                ks = k.strip()[:48]
                vs = v.strip()[:160]
                if ks and vs:
                    vars_map[ks] = vs
    ctx["variables"] = vars_map
    estado_sesion = session_ctx.get("estado_sesion")
    ctx["estado_sesion"] = (estado_sesion if isinstance(estado_sesion, str) and estado_sesion.strip() else "activo")
    ctx["ultimo_intento"] = intent or (session_ctx.get("intent") if isinstance(session_ctx.get("intent"), str) else "") or ""
    return ctx


def _chat_actions(
    intent: str,
    team: Optional[dict[str, str]],
    diagnosis: Optional[dict[str, Any]],
    profile: Optional[dict[str, Any]],
    focus: Optional[str],
) -> list[dict[str, Any]]:
    lang = _current_lang()
    actions: list[dict[str, Any]] = []
    if team:
        actions.append({"id": "show_context", "label": _t_lang(lang, "action_view_hw"), "type": "postback"})
    else:
        actions.append({"id": "go_registro", "label": _t_lang(lang, "action_register_hw"), "type": "link", "href": "/registro"})

    if focus in [None, "", "unknown"] or intent in ["greeting", "help", "reset", "thanks"]:
        actions.extend(
            [
                {"id": "symptom_fps", "label": _t_lang(lang, "action_symptom_fps"), "type": "postback"},
                {"id": "symptom_temps", "label": _t_lang(lang, "action_symptom_temps"), "type": "postback"},
                {"id": "symptom_stability", "label": _t_lang(lang, "action_symptom_stability"), "type": "postback"},
                {"id": "symptom_network", "label": _t_lang(lang, "action_symptom_network"), "type": "postback"},
                {"id": "symptom_drivers", "label": _t_lang(lang, "action_symptom_drivers"), "type": "postback"},
                {"id": "optimize_settings", "label": _t_lang(lang, "action_optimize_settings"), "type": "postback"},
                {"id": "streaming_setup", "label": _t_lang(lang, "action_streaming_setup"), "type": "postback"},
                {"id": "monitor_calibration", "label": _t_lang(lang, "action_monitor_calibration"), "type": "postback"},
                {"id": "audio_mic", "label": _t_lang(lang, "action_audio_mic"), "type": "postback"},
                {"id": "security_malware", "label": _t_lang(lang, "action_security_malware"), "type": "postback"},
                {"id": "maintenance_cleaning", "label": _t_lang(lang, "action_maintenance_cleaning"), "type": "postback"},
                {"id": "os_clean_install", "label": _t_lang(lang, "action_os_clean_install"), "type": "postback"},
                {"id": "storage_migration", "label": _t_lang(lang, "action_storage_migration"), "type": "postback"},
                {"id": "undervolt_overclock", "label": _t_lang(lang, "action_undervolt_overclock"), "type": "postback"},
            ]
        )
        if team:
            actions.append(
                {"id": "upgrade_priorities", "label": _t_lang(lang, "action_upgrade_priorities"), "type": "postback"}
            )
    else:
        if focus == "fps":
            actions.extend(
                [
                    {"id": "symptom_drivers", "label": _t_lang(lang, "action_review_drivers"), "type": "postback"},
                    {"id": "symptom_temps", "label": _t_lang(lang, "action_review_temps"), "type": "postback"},
                ]
            )
        elif focus == "network":
            actions.append({"id": "symptom_fps", "label": _t_lang(lang, "action_also_stutter"), "type": "postback"})
        elif focus == "temps":
            actions.append(
                {"id": "symptom_stability", "label": _t_lang(lang, "action_also_restart"), "type": "postback"}
            )
        elif focus == "upgrade":
            actions.extend(
                [
                    {"id": "ask_budget", "label": _t_lang(lang, "action_ask_budget"), "type": "postback"},
                    {"id": "ask_country", "label": _t_lang(lang, "action_ask_country"), "type": "postback"},
                ]
            )

    actions.append({"id": "reset_chat", "label": _t_lang(lang, "action_reset_chat"), "type": "postback"})

    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for a in actions:
        a_id = a.get("id")
        if not isinstance(a_id, str) or not a_id.strip():
            continue
        if a_id in seen:
            continue
        seen.add(a_id)
        deduped.append(a)
        if len(deduped) >= 8:
            break
    return deduped


def _chat_answer(
    message: str,
    team: Optional[dict[str, str]],
    diagnosis: Optional[dict[str, Any]],
    history: Optional[list[dict[str, str]]],
    profile: Optional[dict[str, Any]],
) -> str:
    text = (message or "").strip()
    if not text:
        return "Escribe tu duda y te respondo con base técnica."

    t = text.lower()
    t_norm = re.sub(r"\s+", " ", t).strip()
    if _is_greeting(t_norm):
        if team:
            return "Hola. ¿Qué problema necesitas resolver?"
        return "Hola. ¿Qué problema necesitas resolver y qué juego/app estás usando?"
    if any(x in t_norm for x in ["gracias", "muchas gracias", "thx", "thanks"]):
        return "De nada. ¿Qué necesitas resolver ahora?"

    if any(w in t for w in ["reset", "reiniciar", "borrar chat", "limpiar chat", "clear"]):
        return "Listo. Reinicié la conversación. Dime el problema o el objetivo y empezamos."

    if any(w in t_norm for w in ["ayuda", "help", "menu", "menú", "opciones", "acciones", "botones"]):
        return (
            "Puedo ayudarte con: FPS/tirones, temperaturas, reinicios/crasheos, red/ping, drivers y upgrades.\n\n"
            "Dime qué te pasa (y el juego) o usa los botones de abajo."
        )

    if any(w in t_norm for w in ["adios", "adiós", "chau", "chao", "hasta luego", "nos vemos", "bye"]):
        return "Dale. Si te vuelve a pasar, escríbeme y lo resolvemos."

    concept_key, concept_item = _kb_find_concept(text)
    if isinstance(concept_item, dict) and isinstance(concept_key, str) and concept_key.strip():
        is_def = any(
            p in t_norm
            for p in [
                "que es",
                "qué es",
                "que significa",
                "qué significa",
                "significa",
                "define",
                "definicion",
                "definición",
                "explica",
                "para que sirve",
                "para qué sirve",
            ]
        )
        is_short = len(t_norm.split()) <= 2
        is_exact_concept = isinstance(_HW_CONCEPT_ALIASES.get(t_norm), str)
        looks_like_symptom = any(
            w in t_norm
            for w in [
                "tengo",
                "me pasa",
                "problema",
                "error",
                "crash",
                "crashea",
                "reinicia",
                "se apaga",
                "baja fps",
                "tirones",
                "stutter",
                "ping",
                "latencia",
                "temperatura",
                "temperaturas",
                "calienta",
                "calor",
            ]
        )
        if is_def:
            return _kb_format_concept(concept_key, concept_item)
        if is_short and is_exact_concept:
            if t_norm not in ["temperatura", "temperaturas", "temp", "calor", "fps", "ping", "latencia", "drivers", "driver"]:
                return _kb_format_concept(concept_key, concept_item)
        if is_short and not looks_like_symptom:
            return _kb_format_concept(concept_key, concept_item)

    if not team:
        if any(w in t for w in ["compat", "upgrade", "mejor", "mejora", "actualiza", "comprar"]):
            game = ""
            if isinstance(profile, dict) and isinstance(profile.get("juego"), str):
                game = (profile.get("juego") or "").strip()
            game_q = f" (¿te pasa en {game} o en otro?)" if game else ""
            return (
                "Para compatibilidad real necesito el registro del equipo.\n\n"
                f"1) ¿Qué síntoma tienes?{game_q}\n"
                "2) ¿Desde cuándo empezó?"
            )
        return (
            "Puedo ayudarte.\n\n"
            "1) ¿Cuál es el síntoma (FPS, reinicios, temperatura, ping, drivers)?\n"
            "2) ¿Qué CPU/GPU/RAM y resolución/Hz tienes?"
        )

    profile_game = ""
    profile_objetivo = ""
    if isinstance(profile, dict):
        if isinstance(profile.get("juego"), str):
            profile_game = (profile.get("juego") or "").strip()
        if isinstance(profile.get("objetivo"), str):
            profile_objetivo = (profile.get("objetivo") or "").strip()

    focus = _chat_focus_from_text(t) or _last_user_focus(history or [])
    last_bot = ""
    for item in reversed(history or []):
        if item.get("role") in ["bot", "assistant"]:
            last_bot = item.get("text") or ""
            break
    gpu = team.get("gpu", "No especificada")
    cpu = team.get("cpu", "No especificada")
    ram = team.get("ram", "No especificada")
    storage = team.get("almacenamiento_tipo", "No especificado")
    resolucion = team.get("resolucion", "No especificada")
    uso = team.get("uso", "No especificado")

    if any(w in t for w in ["resumen", "equipo", "context", "contexto", "specs", "especificaciones"]):
        base = _team_line(team)
        estado = (diagnosis or {}).get("estado")
        overall = (diagnosis or {}).get("overall_score")
        if estado is not None and overall is not None:
            return f"{base}\nEstado: {estado} · {overall}%."
        return base

    if focus in ["upgrade", "gpu", "cpu", "ram", "storage", "psu"] and any(
        w in t for w in ["upgrade", "mejor", "mejora", "actualiza", "cambiar", "comprar", "prioridad"]
    ):
        recs = _pick_recommendations(diagnosis, limit=3)
        estado = (diagnosis or {}).get("estado", "Mejorable")
        if recs:
            obj_line = f"Objetivo: {profile_objetivo}.\n" if profile_objetivo else ""
            lines = [f"Upgrade/Prioridades\n\nDiagnóstico\nPrioridad sugerida ({estado}):"]
            if obj_line:
                lines.append(obj_line.strip())
            for i, r in enumerate(recs, start=1):
                comp = r.get("componente", "Componente")
                por_que = r.get("por_que", "")
                lines.append(f"{i}) {comp}: {por_que}")
            if profile_objetivo:
                lines.append("\nPreguntas\n1) ¿Presupuesto?\n2) ¿País?")
            else:
                lines.append("\nPreguntas\n1) ¿Presupuesto?\n2) ¿Prioridad: FPS, calidad o estabilidad?")
            return "\n".join(lines)
        return (
            "Upgrade/Prioridades\n\n"
            "Diagnóstico\n"
            f"Con {resolucion} y uso {uso}, primero priorizo: SSD si vienes de HDD, luego RAM (si es baja), y GPU/CPU según objetivo.\n\n"
            "Preguntas\n"
            "1) ¿Presupuesto?\n"
            "2) ¿Juego/app principal?"
        )

    if focus == "fps":
        extra = f" · Juego: {profile_game}" if profile_game else ""
        q1 = f"1) ¿Te pasa solo en {profile_game} o también en otros juegos?" if profile_game else "1) ¿Qué juego/app?"
        return (
            "Tirones / Bajones de FPS\n\n"
            "Diagnóstico\n"
            f"Equipo: CPU {cpu}, GPU {gpu}, RAM {ram}, disco {storage}, {resolucion}{extra}.\n\n"
            "Qué hacer\n"
            "1) Actualiza drivers de la tarjeta de video (y de la placa) y reinicia.\n"
            "2) Cierra programas en segundo plano y overlays (Discord/Xbox Bar/GeForce/AMD).\n"
            "3) En el juego: baja texturas 1 nivel y limita FPS a tu Hz (ej. 144).\n"
            "\nPreguntas\n"
            f"{q1}\n"
            "2) ¿Empezó tras una actualización o cambio (drivers/Windows/juego)?"
        )

    if focus == "temps":
        extra = f" · Juego: {profile_game}" if profile_game else ""
        return (
            "Temperaturas\n\n"
            "Diagnóstico\n"
            f"Equipo: CPU {cpu}, GPU {gpu}, RAM {ram}, {storage}, {resolucion}{extra}.\n"
            "Lo importante es si hay caída de clocks o ‘thermal throttling’ (limitación por temperatura/potencia) cuando suben los °C.\n\n"
            "Qué medir (10–15 min en juego/benchmark)\n"
            "1) CPU: Package (máx) + clocks sostenidos.\n"
            "2) GPU: core + hotspot/junction (máx) + clocks + Power/Thermal limit.\n"
            "3) Ventiladores: RPM (CPU/GPU/case) y si el gabinete respira bien.\n\n"
            "Rangos guía (depende del modelo)\n"
            "1) CPU: ~70–85°C típico en juegos; >90°C sostenido suele recortar boost.\n"
            "2) GPU: ~65–85°C core; hotspot/junction puede ir 10–25°C más alto.\n\n"
            "Qué hacer (orden recomendado)\n"
            "1) Confirmar lectura: HWiNFO/Afterburner y mirar hotspot, no solo ‘GPU temp’.\n"
            "2) Limpieza + filtros + orientación: entrada frontal/abajo, salida trasera/arriba.\n"
            "3) Curva de ventiladores: subir RPM antes de 80–85°C (evita picos).\n"
            "4) Si es viejo: repaste CPU/GPU y revisar presión/montaje; en AIO, revisar RPM de bomba.\n"
            "5) Optimización: GPU undervolt o límite de potencia; CPU revisar límites de energía y cooler.\n\n"
            "Preguntas\n"
            "1) ¿CPU Package máx y GPU core/hotspot máx jugando?\n"
            "2) ¿Tras cuántos minutos cae el rendimiento (o se apaga)?"
        )

    if focus == "stability":
        return (
            "Estabilidad (reinicios/crasheos/BSOD)\n\n"
            "Diagnóstico\n"
            "Buscamos si es por drivers, RAM o temperatura/fuente.\n\n"
            "Qué hacer\n"
            "1) Si empezó tras actualizar drivers: reinstalación limpia del driver de video.\n"
            "2) Si reinicia al jugar: revisa temperaturas y la fuente (PSU).\n"
            "3) Si tienes XMP/DOCP activo (ajuste de RAM en BIOS): prueba desactivarlo.\n"
            "\nPreguntas\n"
            "1) ¿Qué pasa exactamente (se reinicia, se congela, sale al escritorio)?\n"
            "2) ¿Cuándo ocurre (solo jugando o también en escritorio)?"
        )

    if focus == "network":
        q2 = f"2) ¿Ping promedio + picos en {profile_game}?" if profile_game else "2) ¿Juego y ping promedio + picos?"
        return (
            "Red/Ping\n\n"
            "Diagnóstico\n"
            "Primero confirmamos si el problema está en tu Wi‑Fi/PC o en el proveedor.\n\n"
            "Qué hacer\n"
            "1) Si puedes: usa cable (Ethernet). Si no: Wi‑Fi 5 GHz.\n"
            "2) Pausa descargas/updates mientras juegas.\n"
            "3) Reinicia router y prueba de nuevo.\n\n"
            "Preguntas\n"
            "1) ¿Wi‑Fi o cable?\n"
            f"{q2}"
        )

    if focus == "drivers":
        return (
            "Drivers/Software\n\n"
            "Diagnóstico\n"
            "Muchas fallas se arreglan ordenando drivers y reduciendo programas extra.\n\n"
            "Qué hacer\n"
            "1) Actualiza el driver de video (NVIDIA/AMD).\n"
            "2) Si empeoró tras actualizar: reinstalación limpia.\n"
            "3) Desactiva overlays (Discord/Xbox Bar/GeForce/AMD) para probar.\n\n"
            "Preguntas\n"
            "1) ¿Windows 10/11 u otro?\n"
            "2) ¿Empezó tras actualizar drivers?"
        )

    if focus == "settings":
        return (
            "Optimización de configuración (juego/SO)\n\n"
            "Diagnóstico\n"
            "Ajustes desordenados impactan FPS, estabilidad y respuesta.\n\n"
            "Qué hacer\n"
            "1) En juego: limita FPS a tu Hz, baja sombras/pos‑procesado y texturas 1 nivel.\n"
            "2) En SO: desactiva apps en segundo plano y overlays; modo alto rendimiento.\n"
            "3) Revisa resolución y V‑Sync/G‑Sync/Freesync según tu monitor.\n\n"
            "Preguntas\n"
            "1) ¿Juego/app principal?\n"
            "2) ¿Resolución/Hz y objetivos (FPS/calidad)?"
        )

    if focus == "streaming":
        return (
            "Streaming (OBS)\n\n"
            "Diagnóstico\n"
            "La captura y codificación comparten recursos con juego/CPU/GPU.\n\n"
            "Qué hacer\n"
            "1) Si tienes GPU NVIDIA: NVENC (CBR, 6000‑8000 kbps 1080p60) y perfiles adecuados.\n"
            "2) Si CPU fuerte: x264 veryfast/superfast y baja cargas pesadas.\n"
            "3) Escena simple y fuentes optimizadas; cierra apps extra.\n\n"
            "Preguntas\n"
            "1) ¿Plataforma (Twitch/YouTube) y resolución objetivo?\n"
            "2) ¿GPU/CPU y bitrate actual?"
        )

    if focus == "monitor":
        return (
            "Monitor/Calibración\n\n"
            "Diagnóstico\n"
            "Configurar Hz/HDR/Sync mejora fluidez y calidad real.\n\n"
            "Qué hacer\n"
            "1) En SO: establece Hz nativo (120/144/165/240) y resolución correcta.\n"
            "2) Si HDR: activa solo si el panel lo hace bien; calibra brillo/contraste.\n"
            "3) Activa G‑Sync/Freesync si corresponde y usa V‑Sync con límite de FPS.\n\n"
            "Preguntas\n"
            "1) ¿Modelo de monitor y Hz?\n"
            "2) ¿HDR/G‑Sync/Freesync habilitado?"
        )

    if focus == "audio":
        return (
            "Audio/Micrófono\n\n"
            "Diagnóstico\n"
            "Drivers/mixers/latencias causan cortes o mala captura.\n\n"
            "Qué hacer\n"
            "1) Reinstala/actualiza drivers de audio; desactiva mejoras.\n"
            "2) Configura tasa 48 kHz en mic y desactiva exclusividad.\n"
            "3) En OBS: filtro de ganancia/compresor/limitador básico.\n\n"
            "Preguntas\n"
            "1) ¿Headset USB o jack 3.5?\n"
            "2) ¿App con problemas (Discord/OBS/Juego)?"
        )

    if focus == "peripherals":
        return (
            "Periféricos (mouse/teclado/control)\n\n"
            "Diagnóstico\n"
            "Configuraciones y polling afectan precisión/latencia.\n\n"
            "Qué hacer\n"
            "1) Mouse: DPI realista (800‑1600) y polling 1000 Hz si soporta.\n"
            "2) Teclado: desinstala software pesado que añada overlays.\n"
            "3) Control: desactiva duplicados (Steam Input vs sistema).\n\n"
            "Preguntas\n"
            "1) ¿Modelo(s) y software en uso?\n"
            "2) ¿Problema es latencia o compatibilidad?"
        )

    if focus == "os_install":
        return (
            "Instalación limpia de SO\n\n"
            "Diagnóstico\n"
            "Un sistema ‘limpio’ reduce conflictos y residuos de drivers.\n\n"
            "Qué hacer\n"
            "1) Respaldos y USB de instalación; borra particiones viejas.\n"
            "2) Instala drivers de chipset, red y GPU en ese orden.\n"
            "3) Ajusta energía y desactiva apps innecesarias.\n\n"
            "Preguntas\n"
            "1) ¿Windows 10/11, Linux o macOS?\n"
            "2) ¿Necesitas mantener programas/datos?"
        )

    if focus == "migration":
        return (
            "Migración/Clonado a SSD\n\n"
            "Diagnóstico\n"
            "Mover el SO a SSD mejora carga y respuesta.\n\n"
            "Qué hacer\n"
            "1) Si hay NVMe: úsalo; si no, SSD SATA.\n"
            "2) Clona con herramienta fiable (Macrium/Clonezilla) o reinstala limpio.\n"
            "3) Ajusta orden de arranque y verifica TRIM activo.\n\n"
            "Preguntas\n"
            "1) ¿Tipo de SSD (NVMe/SATA) y capacidad?\n"
            "2) ¿Prefieres clonar o reinstalar?"
        )

    if focus == "security":
        return (
            "Seguridad/Anti‑malware\n\n"
            "Diagnóstico\n"
            "Malware afecta rendimiento/red/estabilidad.\n\n"
            "Qué hacer\n"
            "1) Escaneo con Antivirus y herramienta anti‑malware confiable.\n"
            "2) Revisa arranque/servicios y desinstala adware.\n"
            "3) Actualiza SO y navegadores; evita extensiones sospechosas.\n\n"
            "Preguntas\n"
            "1) ¿Qué síntomas (pop‑ups, CPU alta, red saturada)?\n"
            "2) ¿Antivirus actual y última actualización?"
        )

    if focus == "maintenance":
        return (
            "Mantenimiento/Limpieza\n\n"
            "Diagnóstico\n"
            "Polvo y flujo de aire deficiente elevan temperaturas y ruido.\n\n"
            "Qué hacer\n"
            "1) Limpia polvo; revisa ventiladores y orientación.\n"
            "2) Organiza cables; mejora entrada/salida de aire.\n"
            "3) Si persiste: pasta térmica nueva.\n\n"
            "Preguntas\n"
            "1) ¿Gabinete/modelo y ventiladores instalados?\n"
            "2) ¿Temperaturas actuales en carga?"
        )

    if focus == "undervolt":
        return (
            "Undervolt/Overclock (seguro)\n\n"
            "Diagnóstico\n"
            "Ajustes mal hechos causan inestabilidad.\n\n"
            "Qué hacer\n"
            "1) GPU: prueba undervolt moderado con perfiles; valida estabilidad.\n"
            "2) CPU: no exceder voltajes seguros; monitorea temperaturas.\n"
            "3) Siempre con pruebas (bench/juego) y pasos pequeños.\n\n"
            "Preguntas\n"
            "1) ¿Modelo exacto de GPU/CPU?\n"
            "2) ¿Objetivo (silencio/FPS/temperatura)?"
        )

    if focus == "ram":
        if "8" in ram:
            return (
                "RAM\n\n"
                "Diagnóstico\n"
                "Con 8 GB es normal ver stutter, cargas pesadas y cierres por falta de memoria.\n\n"
                "Qué hacer\n"
                "1) Subir a 16 GB (ideal 2 memorias iguales).\n"
                "2) Cierra apps pesadas mientras juegas (Chrome/Discord/stream).\n\n"
                "Preguntas\n"
                "1) ¿DDR4 o DDR5?\n"
                "2) ¿1 o 2 módulos?"
            )
        if "16" in ram:
            q1 = f"1) ¿Qué juego/app (ahora: {profile_game})?" if profile_game else "1) ¿Qué juego/app?"
            return (
                "RAM\n\n"
                "Diagnóstico\n"
                "16 GB suele estar bien. Si se llena, aparecen tirones/cierres.\n\n"
                "Preguntas\n"
                f"{q1}\n"
                "2) ¿La RAM llega cerca de 100%?"
            )
        return "RAM: por capacidad estás bien. Si hay stutter, revisamos tiempos/dual‑channel y almacenamiento."

    if focus == "storage":
        if "hdd" in storage.lower():
            return (
                "Almacenamiento\n\n"
                "Diagnóstico\n"
                "De HDD a SSD: es el upgrade más notorio en respuesta, cargas y stutter por streaming de assets.\n\n"
                "Acciones (paso a paso)\n"
                "1) Si tu placa soporta NVMe: NVMe.\n"
                "2) Si no: SSD SATA igual mejora muchísimo.\n\n"
                "Preguntas\n"
                "1) ¿Tu placa tiene ranura M.2 NVMe?\n"
                "2) ¿Capacidad objetivo (GB/TB)?"
            )
        if "sata" in storage.lower():
            return (
                "Almacenamiento\n\n"
                "Diagnóstico\n"
                "SSD SATA está bien. NVMe mejora latencia/cargas, más notorio en tareas pesadas que en FPS.\n\n"
                "Preguntas\n"
                "1) ¿Tu objetivo es cargas o trabajo pesado?\n"
                "2) ¿Qué placa tienes?"
            )
        return "Almacenamiento: ya es rápido. Si buscas más FPS, prioriza GPU/CPU; si buscas estabilidad, revisa RAM/temperaturas."

    if focus == "gpu":
        return (
            "GPU\n\n"
            "Diagnóstico\n"
            f"Con {resolucion} y uso {uso}, la GPU suele mandar en FPS.\n\n"
            "Preguntas\n"
            "1) ¿Presupuesto y país?\n"
            "2) ¿FPS (competitivo) o calidad (AAA)?"
        )

    if focus == "cpu":
        return (
            "CPU\n\n"
            "Diagnóstico\n"
            "La CPU afecta mínimos de FPS, stutter y multitarea.\n\n"
            "Preguntas\n"
            "1) ¿Qué placa madre (chipset) tienes?\n"
            "2) ¿Tu objetivo es FPS, streaming o edición?"
        )

    if focus == "psu":
        psu = team.get("psu", "")
        return (
            "PSU/Fuente\n\n"
            "Diagnóstico\n"
            f"Actualmente: {psu}. Para validar si alcanza de verdad hace falta el modelo exacto.\n\n"
            "Preguntas\n"
            "1) ¿Modelo exacto de la fuente?\n"
            "2) ¿Qué GPU quieres instalar?"
        )

    if focus == "install":
        recs = _pick_recommendations(diagnosis, limit=1)
        if recs:
            steps = _build_guide_steps(recs[0])
            return "Guía rápida: " + " → ".join(s["titulo"] for s in steps[1:])
        return (
            "Instalación/Upgrade\n\n"
            "Preguntas\n"
            "1) ¿Qué vas a instalar o cambiar (GPU/RAM/SSD/CPU)?\n"
            "2) ¿PC de escritorio o laptop?"
        )

    return (
        "Entendido.\n\n"
        "Diagnóstico\n"
        "Necesito precisar el síntoma para darte un plan de acción.\n\n"
        "Preguntas\n"
        + (
            f"1) ¿Qué pasa exactamente y desde cuándo? (juego: {profile_game})\n2) ¿Qué objetivo buscas (FPS, estabilidad, temperaturas o red)?\n\n"
            if profile_game
            else "1) ¿Juego/app principal?\n2) ¿Qué pasa exactamente y desde cuándo?\n\n"
        )
        + f"Contexto actual: {cpu} + {gpu}, {ram}, {storage}, {resolucion}."
    )


def _llm_client():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except Exception:
        return None
    base_url = os.environ.get("OPENAI_BASE_URL")
    if base_url:
        return OpenAI(api_key=api_key, base_url=base_url)
    return OpenAI(api_key=api_key)


def _llm_model_name() -> str:
    return os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


def _diagnosis_summary(diagnosis: Optional[dict[str, Any]]) -> str:
    lang = _current_lang()
    if not diagnosis:
        return _t_lang(lang, "summary_no_diagnosis")
    estado = diagnosis.get("estado", "Mejorable")
    overall = diagnosis.get("overall_score", "N/A")
    issues = diagnosis.get("issues") or []
    bottlenecks = diagnosis.get("bottlenecks") or []
    recs = diagnosis.get("recommendations") or []
    parts: list[str] = [_t_lang(lang, "summary_state", estado=estado, overall=overall)]
    if isinstance(bottlenecks, list) and bottlenecks:
        parts.append(_t_lang(lang, "summary_bottlenecks", items="; ".join(str(x) for x in bottlenecks[:3])))
    if isinstance(issues, list) and issues:
        parts.append(
            _t_lang(
                lang,
                "summary_alerts",
                items="; ".join(str(x.get("titulo", "")) for x in issues[:3] if isinstance(x, dict)),
            )
        )
    if isinstance(recs, list) and recs:
        parts.append(
            _t_lang(
                lang,
                "summary_priority",
                items=", ".join(str(x.get("componente", "")) for x in recs[:3] if isinstance(x, dict)),
            )
        )
    return "\n".join(p for p in parts if p.strip())


def _llm_messages(
    message: str,
    team: Optional[dict[str, str]],
    diagnosis: Optional[dict[str, Any]],
    history: Optional[list[dict[str, str]]],
    profile: Optional[dict[str, Any]],
) -> list[dict[str, str]]:
    lang = _current_lang()
    if lang == "en":
        role = "You are an expert in PC gaming hardware and software."
        style = (
            "Respond in English with a professional tone. Be clear and concrete. "
            "Explain for a gamer who is not a hardware expert (simple language). "
            "Start with the plan, then ask only what's necessary to proceed. "
            "Avoid long answers: max 6–10 lines. "
            "If critical info is missing, ask 1–2 questions. "
            "Avoid jargon; if you use any, explain it in 3–5 words. "
            "Do not invent information.\n\n"
            "Format:\n"
            "TITLE\n"
            "Diagnosis (1–2 lines)\n"
            "What to do (1–3 steps)\n"
            "Questions (0–2)"
        )
        safety = "Do not invent exact models. If unsure, say so and ask for data."
    else:
        role = "Eres un experto técnico en hardware y software para PC gamer."
        style = (
            "Responde en español con tono profesional. Sé claro y concreto. "
            "Explica para un gamer que no es experto en hardware (lenguaje simple). "
            "Primero da la solución/plan, luego pregunta solo lo mínimo para avanzar. "
            "Evita respuestas largas: máximo 6–10 líneas. "
            "Si faltan datos críticos, haz 1–2 preguntas. "
            "Evita siglas y jerga; si usas alguna, explícala en 3–5 palabras. "
            "No inventes información.\n\n"
            "Formato:\n"
            "TÍTULO\n"
            "Diagnóstico (1–2 líneas)\n"
            "Qué hacer (1–3 pasos)\n"
            "Preguntas (0–2)"
        )
        safety = "No inventes modelos exactos. Si no sabes, dilo y pide datos."
    context_lines: list[str] = []
    profile_line = _profile_line(profile)
    if profile_line:
        context_lines.append("Preferencias/recuerdos del usuario:")
        context_lines.append(profile_line)
    if team:
        context_lines.append("Equipo del usuario:")
        context_lines.append(_team_line(team))
    if diagnosis:
        context_lines.append("Diagnóstico del usuario:")
        context_lines.append(_diagnosis_summary(diagnosis))
    context = "\n".join(context_lines).strip() or "Sin contexto del equipo."
    msgs: list[dict[str, str]] = [
        {"role": "system", "content": f"{role}\n{style}\n{safety}\n\nContexto:\n{context}"},
    ]
    for item in (history or [])[-5:]:
        r = item.get("role")
        txt = item.get("text") or ""
        if r == "user":
            msgs.append({"role": "user", "content": txt})
        elif r in ["bot", "assistant"]:
            msgs.append({"role": "assistant", "content": txt})
    msgs.append({"role": "user", "content": message})
    return msgs


def _llm_chat_answer(
    message: str,
    team: Optional[dict[str, str]],
    diagnosis: Optional[dict[str, Any]],
    history: Optional[list[dict[str, str]]],
    profile: Optional[dict[str, Any]],
) -> Optional[str]:
    client = _llm_client()
    if not client:
        return None
    model = _llm_model_name()
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=_llm_messages(message, team, diagnosis, history, profile),
            temperature=0.7,
        )
    except Exception:
        return None
    text = ""
    try:
        text = (resp.choices[0].message.content or "").strip()
    except Exception:
        text = ""
    return text or None


def _http_post_json(url: str, payload: dict[str, Any], timeout_s: float) -> Optional[dict[str, Any]]:
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return None


def _split_response(text: str) -> list[str]:
    normalized = (text or "").replace("\r\n", "\n").strip()
    if not normalized:
        return []
    normalized = normalized.replace("\n\n---\n\n", "\n\n")
    parts = [p.strip() for p in re.split(r"\n{2,}", normalized) if p.strip()]
    final: list[str] = []
    for p in parts:
        if len(p) <= 700:
            final.append(p)
            continue
        lines = p.split("\n")
        chunk = ""
        for line in lines:
            nxt = (chunk + "\n" + line).strip() if chunk else line.strip()
            if len(nxt) > 700 and chunk:
                final.append(chunk.strip())
                chunk = line.strip()
            else:
                chunk = nxt
        if chunk.strip():
            final.append(chunk.strip())
    return final[:6]


def _ollama_base_url() -> str:
    return (os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")


def _ollama_model_name() -> str:
    return os.environ.get("OLLAMA_MODEL", "llama3.2:3b")


def _ollama_is_running() -> bool:
    payload = {"model": _ollama_model_name(), "messages": [{"role": "system", "content": "ping"}], "stream": False}
    url = f"{_ollama_base_url()}/api/chat"
    return _http_post_json(url, payload, timeout_s=0.35) is not None


def _ollama_chat_answer(
    message: str,
    team: Optional[dict[str, str]],
    diagnosis: Optional[dict[str, Any]],
    history: Optional[list[dict[str, str]]],
    profile: Optional[dict[str, Any]],
) -> Optional[str]:
    url = f"{_ollama_base_url()}/api/chat"
    payload = {
        "model": _ollama_model_name(),
        "messages": _llm_messages(message, team, diagnosis, history, profile),
        "stream": False,
        "options": {"temperature": 0.7},
    }
    data = _http_post_json(url, payload, timeout_s=_ollama_timeout_s())
    if not data:
        return None
    msg = data.get("message") or {}
    content = (msg.get("content") or "").strip()
    return content or None


def _structured_fallback(text: str) -> str:
    normalized = (text or "").replace("\r\n", "\n").strip()
    if not normalized:
        return ""
    if "\n\n" in normalized:
        return normalized
    if "\n" in normalized:
        return normalized.replace("\n", "\n\n", 1)
    return normalized


def _fact_check_enabled() -> bool:
    if _fast_mode_enabled():
        return False
    raw = (os.environ.get("CHAT_FACT_CHECK") or "").strip().lower()
    if raw in ["0", "false", "no"]:
        return False
    return True


def _aux_preprocess(text: str) -> list[str]:
    t = (text or "").strip().lower()
    t = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\s]", " ", t)
    toks = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]+", t)
    return toks[:200]

def _fast_mode_enabled() -> bool:
    ctx = session.get("chat_ctx") if isinstance(session.get("chat_ctx"), dict) else {}
    v = ctx.get("fast_mode")
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        raw_s = v.strip().lower()
        if raw_s in ["1", "true", "yes", "on"]:
            return True
        if raw_s in ["0", "false", "no", "off"]:
            return False
    raw = (os.environ.get("CHAT_FAST_MODE") or os.environ.get("CHAT_FAST") or "").strip().lower()
    return raw not in ["0", "false", "no", "off"]

def _ollama_timeout_s() -> float:
    return 3.0 if _fast_mode_enabled() else 12.0

def _should_use_llm(intent: str) -> bool:
    if _fast_mode_enabled():
        return False
    return intent in ["other", "consulta_hardware", "consulta_software"]


def _aux_intent_and_entities(text: str) -> tuple[str, dict[str, str]]:
    toks = _aux_preprocess(text)
    low = " ".join(toks)
    intent = "general"
    if _is_greeting(re.sub(r"\s+", " ", low).strip()):
        intent = "saludo"
    elif any(w in low for w in ["adios", "adiós", "chau", "chao", "hasta luego", "bye"]):
        intent = "despedida"
    else:
        hw_words = ["gpu", "rtx", "gtx", "radeon", "rx", "cpu", "ryzen", "intel", "i5", "i7", "i9", "ram", "ssd", "nvme", "hdd", "sata", "psu", "fuente", "fps", "temperatura", "ping"]
        sw_words = ["windows", "linux", "ubuntu", "arch", "macos", "driver", "drivers", "software", "instalar", "actualizar"]
        if any(w in low for w in hw_words):
            intent = "consulta_hardware"
        elif any(w in low for w in sw_words):
            intent = "consulta_software"
    entities: dict[str, str] = {}
    if "windows 11" in low:
        entities["os"] = "Windows 11"
    elif "windows 10" in low:
        entities["os"] = "Windows 10"
    elif "macos" in low:
        entities["os"] = "macOS"
    elif "ubuntu" in low:
        entities["os"] = "Linux (Ubuntu)"
    elif "arch" in low or "linux" in low:
        entities["os"] = "Linux (Arch)"
    if any(w in low for w in ["rtx 4090", "4090"]):
        entities["gpu"] = "NVIDIA RTX 4090"
    elif any(w in low for w in ["rtx 4080", "4080"]):
        entities["gpu"] = "NVIDIA RTX 4080"
    elif any(w in low for w in ["rtx 4070", "4070"]):
        entities["gpu"] = "NVIDIA RTX 4070"
    elif "radeon" in low or "rx" in low:
        entities["gpu"] = "AMD Radeon"
    if "ryzen 9" in low:
        entities["cpu"] = "AMD Ryzen 9"
    elif "ryzen 7" in low:
        entities["cpu"] = "AMD Ryzen 7"
    elif "intel i9" in low or "i9" in low:
        entities["cpu"] = "Intel Core i9"
    elif "intel i7" in low or "i7" in low:
        entities["cpu"] = "Intel Core i7"
    elif "intel i5" in low or "i5" in low:
        entities["cpu"] = "Intel Core i5"
    if "precio" in low or "presupuesto" in low:
        entities["precio"] = "consultar"
    if "comparar" in low or "comparación" in low or "comparacion" in low:
        entities["comparar"] = "sí"
    if "fps" in low:
        entities["objetivo"] = "FPS/fluidez"
    if "ping" in low or "latencia" in low:
        entities["objetivo"] = "Red/ping"
    c_key, c_item = _kb_find_concept(text)
    if isinstance(c_item, dict) and isinstance(c_key, str) and c_key.strip():
        entities["concept"] = c_key.strip()
    return intent, {k: v for k, v in entities.items() if isinstance(k, str) and isinstance(v, str)}


def _aux_consultar_kb(intent: str, entidades: dict[str, str], team: Optional[dict[str, str]], diagnosis: Optional[dict[str, Any]]) -> str:
    if intent == "consulta_hardware":
        bits = []
        if team:
            bits.append(_team_line(team))
        if diagnosis:
            bits.append(_diagnosis_summary(diagnosis))
        kb = _kb_get("hardware")
        concept = entidades.get("concept")
        if concept:
            ref = _kb_search_text(kb, concept)
            if ref:
                bits.append(ref)
        for k in ["gpu", "cpu", "ram", "os"]:
            v = entidades.get(k)
            ref = _kb_search_text(kb, v or "")
            if ref:
                bits.append(ref)
        return "\n".join([b for b in bits if b])
    if intent == "consulta_software":
        os_sel = entidades.get("os", "")
        base = f"SO identificado: {os_sel}. Prioriza drivers actualizados y estabilidad del sistema." if os_sel else "SO no especificado. Revisa versión, updates y drivers."
        kb = _kb_get("software")
        ref = _kb_search_text(kb, os_sel or "")
        return base + (("\n" + ref) if ref else "")
    kb = _kb_get("general")
    ref = ""
    for v in entidades.values():
        ref = _kb_search_text(kb, v or "")
        if ref:
            break
    return ref


def _aux_generate_response_llm(pregunta: str, contexto_hist: list[dict[str, str]], kb_text: str) -> Optional[str]:
    last_msgs = []
    for m in (contexto_hist or [])[-5:]:
        role = m.get("role")
        text = (m.get("text") or "").strip()
        if role in ["user", "bot", "assistant"] and text:
            last_msgs.append(f"{'usuario' if role=='user' else 'bot'}: {text}")
    prompt = []
    prompt.append("Eres un ingeniero de sistemas con más de 20 años de experiencia.")
    prompt.append("Responde de forma clara, precisa y basada en hechos.")
    if last_msgs:
        prompt.append("Conversación previa:")
        prompt.extend(last_msgs)
    if kb_text.strip():
        prompt.append("Datos relevantes:")
        prompt.append(kb_text.strip())
    prompt.append(f"Usuario pregunta: {pregunta.strip()}")
    prompt.append("Respuesta:")
    client = _llm_client()
    if client:
        try:
            resp = client.chat.completions.create(
                model=_llm_model_name(),
                messages=[{"role": "system", "content": "\n".join(prompt[:-2])}, {"role": "user", "content": prompt[-2] + "\n" + prompt[-1]}],
                temperature=0.7,
            )
            text = (resp.choices[0].message.content or "").strip()
            return text or None
        except Exception:
            pass
    try:
        data = _http_post_json(
            f"{_ollama_base_url()}/api/chat",
            {"model": _ollama_model_name(), "messages": [{"role": "system", "content": "\n".join(prompt[:-2])}, {"role": "user", "content": prompt[-2] + "\n" + prompt[-1]}], "stream": False, "options": {"temperature": 0.7}},
            timeout_s=_ollama_timeout_s(),
        )
        msg = data.get("message") if isinstance(data, dict) else {}
        content = (msg.get("content") or "").strip() if isinstance(msg, dict) else ""
        return content or None
    except Exception:
        return None


def _aux_fact_check(text: str) -> bool:
    t = (text or "").lower()
    if not t.strip():
        return False
    return True


def _chat_log_write(user_text: str, bot_text: str) -> None:
    try:
        ts = datetime.now(timezone.utc).isoformat()
        lines = [
            f"[{ts}] USUARIO: {(user_text or '').strip()}\n",
            f"[{ts}] BOT   : {(bot_text or '').strip()}\n",
        ]
        p = (os.environ.get("CHAT_LOG_PATH") or "").strip()
        if not p:
            p = os.path.join(tempfile.gettempdir(), "gamer_support_chat_log.txt")
        with open(p, "a", encoding="utf-8") as f:
            f.writelines(lines)
    except Exception:
        pass


def _aux_merge_session_vars(session_ctx: dict, entidades: dict[str, str]) -> dict:
    base_vars = session_ctx.get("variables") if isinstance(session_ctx.get("variables"), dict) else {}
    merged: dict[str, str] = {}
    for k, v in {**base_vars, **(entidades or {})}.items():
        if isinstance(k, str) and isinstance(v, str):
            ks = k.strip()[:48]
            vs = v.strip()[:160]
            if ks and vs:
                merged[ks] = vs
    return merged

KB_HARDWARE_PATH = os.environ.get("KB_HARDWARE_PATH") or ""
KB_SOFTWARE_PATH = os.environ.get("KB_SOFTWARE_PATH") or ""
KB_GENERAL_PATH = os.environ.get("KB_GENERAL_PATH") or ""
KB_CACHE: dict[str, Any] = {}

_HW_CONCEPTS: dict[str, dict[str, Any]] = {
    "hardware": {
        "aliases": ["componentes", "pc", "computador", "ordenador", "sistema de computo", "sistema de cómputo"],
        "definicion": "Conjunto de componentes físicos que ejecutan y soportan el software.",
        "profundo": "El rendimiento real depende de la cadena completa: CPU↔RAM↔almacenamiento↔GPU↔monitor, más el sistema de energía/temperatura (PSU, VRM, disipación).",
        "impacto": ["Cuellos de botella se manifiestan como stutter, bajos FPS, tiempos de carga, reinicios o throttling."],
        "medicion": ["FPS 1% low, frame time (ms), uso de CPU/GPU, uso de VRAM, temperaturas, consumo."],
        "herramientas": ["MSI Afterburner + RivaTuner, HWiNFO, GPU‑Z, CPU‑Z, Windows Task Manager"],
        "librerias": ["psutil", "py-cpuinfo", "pynvml", "GPUtil"],
    },
    "placa base": {
        "aliases": ["motherboard", "tarjeta madre", "mainboard", "placa madre"],
        "definicion": "Tarjeta principal que conecta CPU, RAM, GPU, almacenamiento y periféricos.",
        "profundo": "La calidad del VRM (etapas de potencia) y el diseño de pistas impactan estabilidad bajo carga, OC/XMP, y capacidad de sostener boosts. El chipset define líneas PCIe, puertos, y a veces límites funcionales.",
        "impacto": ["VRM débil puede causar thermal throttling en VRM, caída de clocks, reinicios bajo carga."],
        "medicion": ["Temperatura VRM/placa (HWiNFO), estabilidad en stress, límites de energía en BIOS."],
        "herramientas": ["HWiNFO, CPU‑Z (mainboard), BIOS/UEFI"],
        "librerias": ["wmi (Windows)", "pywin32 (Windows)"],
    },
    "cpu": {
        "aliases": ["procesador", "unidad central de procesamiento"],
        "definicion": "Ejecuta instrucciones, coordina tareas y procesa datos del sistema.",
        "profundo": "Rendimiento depende de IPC, frecuencia, latencias de memoria/caché, número de núcleos/hilos, y límites térmicos/energéticos (PL1/PL2/PPT/TDC/EDC). En juegos importan especialmente los mínimos (1% low) y la consistencia de frame time.",
        "impacto": ["CPU limitada: FPS bajos en escenas con mucha IA, físicas, jugadores; stutter por picos de frame time."],
        "medicion": ["Uso por hilo, clocks sostenidos, temperatura, power limit, frametime."],
        "herramientas": ["HWiNFO, CapFrameX, PresentMon, Task Manager (gráficas por núcleo)"],
        "librerias": ["psutil", "py-cpuinfo"],
    },
    "nucleo": {
        "aliases": ["core", "núcleo"],
        "definicion": "Unidad de ejecución dentro de la CPU capaz de procesar instrucciones.",
        "profundo": "Juegos suelen depender de uno o pocos hilos críticos (game thread/render thread). Por eso, ‘más núcleos’ ayuda hasta cierto punto, pero el rendimiento por núcleo (IPC+clock) y latencias a memoria pueden pesar más.",
        "impacto": ["Bajo rendimiento por núcleo: CPU al 30–50% pero FPS bajos y 1% lows pobres."],
        "medicion": ["Uso por hilo y tiempos de frame; detectar hilos al 90–100% mientras otros están bajos."],
        "herramientas": ["Task Manager, Process Explorer, CapFrameX"],
        "librerias": ["psutil"],
    },
    "hilos": {
        "aliases": ["threads", "thread", "subprocesos"],
        "definicion": "Secuencias de ejecución que un núcleo alterna o ejecuta simultáneamente (SMT/HT).",
        "profundo": "SMT/Hyper‑Threading mejora throughput en cargas paralelas, pero no siempre mejora FPS si el hilo principal ya está limitado por latencia. En casos raros, desactivar SMT puede mejorar consistencia por reducir contención.",
        "impacto": ["Stutter por contención de recursos o por scheduling cuando hay muchos procesos en segundo plano."],
        "medicion": ["Uso por hilo, contexto/switches, procesos en background, DPC latency (audio/input)."],
        "herramientas": ["Task Manager, LatencyMon (Windows)"],
        "librerias": ["psutil"],
    },
    "gpu": {
        "aliases": ["tarjeta grafica", "tarjeta gráfica", "unidad de procesamiento grafico", "unidad de procesamiento gráfico"],
        "definicion": "Procesador paralelo para renderizar gráficos y ejecutar cómputo masivo.",
        "profundo": "El rendimiento depende de shaders/ROPs/TMUs, clocks, ancho de banda de memoria, cachés, y límites de potencia/temperatura. En juegos, GPU limita cuando el uso está alto y el frame time escala con calidad/resolución.",
        "impacto": ["GPU limitada: uso 95–99%, bajar resolución o calidad sube FPS notablemente."],
        "medicion": ["Uso de GPU, clocks, power limit, temperatura hotspot, uso de VRAM."],
        "herramientas": ["MSI Afterburner/RTSS, GPU‑Z, HWiNFO"],
        "librerias": ["pynvml (NVIDIA)", "GPUtil"],
    },
    "vram": {
        "aliases": ["memoria de video", "memoria de vídeo"],
        "definicion": "Memoria dedicada de GPU para texturas, buffers y datos de render.",
        "profundo": "Cuando VRAM se llena, el motor pagina a RAM/almacenamiento y aparecen stutter severo y caídas de 1% lows. El síntoma típico es que bajar texturas reduce stutter más que bajar sombras.",
        "impacto": ["Stutter al girar cámara/entrar zonas nuevas; micro‑parones; pop‑in."],
        "medicion": ["Uso de VRAM en overlay; eventos de paginación; comparar con ajuste de texturas."],
        "herramientas": ["Afterburner/RTSS, GPU‑Z"],
        "librerias": ["pynvml"],
    },
    "ram": {
        "aliases": ["memoria", "memoria principal"],
        "definicion": "Memoria volátil para datos temporales en ejecución.",
        "profundo": "Más allá de capacidad, influyen frecuencia y latencias (CL/timings). Dual‑channel aumenta ancho de banda; en iGPU es crítico. RAM insuficiente fuerza swap y causa stutter/cierres.",
        "impacto": ["Con 8 GB: stutter y cierres; con single‑channel: iGPU y algunos juegos pierden FPS."],
        "medicion": ["Uso de RAM, commit charge, pagefile, ancho de banda, dual vs single."],
        "herramientas": ["Task Manager, HWiNFO, CPU‑Z (SPD/memory)"],
        "librerias": ["psutil"],
    },
    "frecuencia de reloj": {
        "aliases": ["clock", "mhz", "ghz", "frecuencia"],
        "definicion": "Velocidad de operación de un componente (ciclos por segundo).",
        "profundo": "Frecuencia efectiva depende de carga, temperatura, voltaje y límites de energía. Lo importante es el clock sostenido bajo carga real (no solo boost pico).",
        "impacto": ["Clocks cayendo bajo carga: throttle o power limit; FPS inconsistente."],
        "medicion": ["Clocks sostenidos, power draw, temperatura, límites PL/PPT."],
        "herramientas": ["HWiNFO, Afterburner, CPU‑Z (bench)"],
        "librerias": ["psutil"],
    },
    "overclock": {
        "aliases": ["oc", "overclocking", "subir frecuencia"],
        "definicion": "Aumento manual de frecuencia/voltaje por encima de valores de fábrica.",
        "profundo": "OC útil si el sistema térmico y la PSU/VRM lo soportan. En GPUs modernas, suele ser más efectivo un undervolt bien hecho (misma performance con menos calor) que subir clocks agresivo.",
        "impacto": ["Inestabilidad: crasheos, pantallazos, artefactos; degradación si voltajes son altos."],
        "medicion": ["Validar con stress y juegos; errores WHEA; artifacts; estabilidad en frametime."],
        "herramientas": ["OCCT, 3DMark, Cinebench, MSI Afterburner"],
        "librerias": ["N/A (control suele ser propietario)"],
    },
    "chipset": {
        "aliases": ["chip set"],
        "definicion": "Conjunto de controladores en la placa que gestionan comunicación y E/S.",
        "profundo": "Determina puertos, lanes PCIe, SATA/USB, y a veces el comportamiento de energía. Drivers de chipset afectan scheduling, latencia y estabilidad.",
        "impacto": ["Drivers viejos: problemas USB/red/almacenamiento; stutter raro por interrupciones."],
        "medicion": ["Eventos del sistema, DPC latency, estabilidad de dispositivos."],
        "herramientas": ["Administrador de dispositivos, LatencyMon"],
        "librerias": ["wmi (Windows)"],
    },
    "fuente de poder": {
        "aliases": ["psu", "fuente", "power supply", "fuente de alimentación", "fuente de alimentacion"],
        "definicion": "Convierte AC a DC estable (12V/5V/3.3V) para los componentes.",
        "profundo": "Más que watts, importa calidad (protecciones, ripple, regulación) y capacidad real del riel 12V. Transitorios de GPU modernas pueden disparar protecciones si la PSU es débil.",
        "impacto": ["Reinicios bajo carga, apagones, coil whine más notable, inestabilidad con OC."],
        "medicion": ["Reinicios solo en carga, logs WHEA/Kernel‑Power 41; pruebas con limitadores de power."],
        "herramientas": ["HWiNFO (sensores), OCCT PSU test (con cuidado)"],
        "librerias": ["N/A"],
    },
    "certificacion 80 plus": {
        "aliases": ["80plus", "80 plus", "bronze", "gold", "platinum", "titanium"],
        "definicion": "Indicador de eficiencia energética de una PSU bajo cargas estandarizadas.",
        "profundo": "No certifica calidad completa (ripple/protecciones). Una Gold puede ser mala y una Bronze puede ser decente; es un indicador parcial.",
        "impacto": ["A mayor eficiencia: menos calor y ruido, pero no garantiza estabilidad."],
        "medicion": ["Revisar reviews con pruebas de ripple/regulación/protecciones."],
        "herramientas": ["Cybenetics/Aris reviews (referencias), PSU tier lists (con criterio)"],
        "librerias": ["N/A"],
    },
    "ssd": {
        "aliases": ["solid state drive", "unidad de estado sólido", "unidad de estado solido"],
        "definicion": "Almacenamiento flash con baja latencia y alta velocidad.",
        "profundo": "Más allá de MB/s, importan latencia y rendimiento aleatorio. En juegos, reduce stutter por streaming de assets frente a HDD; NVMe mejora cargas más que FPS.",
        "impacto": ["HDD: cargas largas y stutter; SSD: mejora respuesta del sistema y tiempos de carga."],
        "medicion": ["Lectura aleatoria 4K, cola QD1, temperaturas, ‘throttling’ del SSD."],
        "herramientas": ["CrystalDiskMark, CrystalDiskInfo, HWiNFO"],
        "librerias": ["psutil (uso básico)"],
    },
    "hdd": {
        "aliases": ["disco duro", "hard disk drive"],
        "definicion": "Almacenamiento magnético con platos; mayor latencia y menor IOPS.",
        "profundo": "El cuello es acceso aleatorio; juegos modernos hacen muchas lecturas pequeñas (assets), lo que produce stutter y pop‑in.",
        "impacto": ["Stutter al cargar zonas, texturas tardan, 100% disco en Task Manager."],
        "medicion": ["Tiempo de respuesta del disco, cola alta, 100% uso con pocos MB/s."],
        "herramientas": ["Task Manager (Disco), CrystalDiskInfo"],
        "librerias": ["psutil"],
    },
    "nvme": {
        "aliases": ["m.2", "m2", "pcie ssd", "nvme ssd"],
        "definicion": "Protocolo de baja latencia para SSD sobre PCIe.",
        "profundo": "Beneficia cargas y transferencias; en juegos, el salto de HDD→SSD es enorme, de SATA→NVMe es moderado. En laptops, cuidado con temperatura y throttling del módulo.",
        "impacto": ["Cargas más rápidas; si se calienta: caídas de velocidad sostenida."],
        "medicion": ["Temperatura NVMe, rendimiento sostenido en copia/bench."],
        "herramientas": ["CrystalDiskInfo, HWiNFO"],
        "librerias": ["psutil"],
    },
    "pci express": {
        "aliases": ["pcie", "pci-e", "pci"],
        "definicion": "Interfaz de alta velocidad para GPU y expansión (incluye NVMe).",
        "profundo": "Generación (3.0/4.0/5.0) y ancho (x16/x8/x4) importan. Una GPU en x8 3.0 puede perder rendimiento en algunos casos; NVMe en líneas compartidas puede reducir ancho disponible.",
        "impacto": ["GPU en slot incorrecto: pierde ancho; stutter por saturación rara en escenarios específicos."],
        "medicion": ["Link speed y lane width (GPU‑Z), revisar BIOS y slots."],
        "herramientas": ["GPU‑Z, HWiNFO, manual de la placa"],
        "librerias": ["wmi (Windows)"],
    },
    "socket": {
        "aliases": ["zócalo", "zocalo", "am4", "am5", "lga1700", "lga1200"],
        "definicion": "Interfaz física/eléctrica donde se instala la CPU en la placa base.",
        "profundo": "Define compatibilidad de CPU, soporte de memoria y, con BIOS adecuada, compatibilidad generacional. También condiciona rutas de upgrade realistas.",
        "impacto": ["CPU incompatible o BIOS vieja: no arranca o es inestable."],
        "medicion": ["Ver compatibilidad oficial + versión BIOS/AGESA."],
        "herramientas": ["CPU‑Z (mainboard), sitio del fabricante"],
        "librerias": ["N/A"],
    },
    "bios/uefi": {
        "aliases": ["bios", "uefi", "firmware de placa"],
        "definicion": "Firmware que inicializa hardware y arranca el sistema.",
        "profundo": "Actualizaciones mejoran compatibilidad (CPU/RAM), microcódigo, seguridad y estabilidad. Configuraciones XMP/DOCP/EXPO afectan RAM y estabilidad.",
        "impacto": ["RAM inestable, boot loops, errores WHEA, rendimiento inconsistente."],
        "medicion": ["Versiones BIOS, estabilidad con XMP on/off, logs WHEA."],
        "herramientas": ["BIOS setup, Event Viewer (WHEA)"],
        "librerias": ["N/A"],
    },
    "firmware": {
        "aliases": ["microcodigo", "microcódigo"],
        "definicion": "Software interno que controla funciones básicas de un componente.",
        "profundo": "Firmware de SSD puede corregir problemas de estabilidad/performance; firmware de GPU/placa corrige compatibilidad. Mantenerlo actualizado reduce fallos difíciles de diagnosticar.",
        "impacto": ["Cuelgues, pérdida de rendimiento, fallos de detección de dispositivos."],
        "medicion": ["Versión firmware y notas de release del fabricante."],
        "herramientas": ["Utilidades del fabricante (SSD Toolbox, BIOS updater)"],
        "librerias": ["N/A"],
    },
    "disipador": {
        "aliases": ["cooler", "heatsink", "radiador"],
        "definicion": "Sistema que transfiere calor de CPU/GPU al aire o a un líquido.",
        "profundo": "La capacidad se mide en ‘headroom’ térmico: si el disipador no puede, el componente baja clocks (throttling). El montaje y presión importan tanto como el modelo.",
        "impacto": ["Temperaturas altas, throttling, ruido."],
        "medicion": ["Temperaturas en carga y clocks sostenidos."],
        "herramientas": ["HWiNFO, Afterburner"],
        "librerias": ["N/A"],
    },
    "pasta termica": {
        "aliases": ["pasta térmica", "thermal paste", "compound"],
        "definicion": "Material que mejora contacto térmico entre chip y disipador.",
        "profundo": "Una mala aplicación o envejecimiento aumenta resistencia térmica. En laptops, el ‘pump‑out’ puede elevar temperaturas con el tiempo.",
        "impacto": ["Subida gradual de temperatura, fans al máximo, throttling."],
        "medicion": ["Comparar temperaturas antes/después; delta T bajo carga."],
        "herramientas": ["HWiNFO; kits de mantenimiento"],
        "librerias": ["N/A"],
    },
    "ventilacion": {
        "aliases": ["flujo de aire", "airflow"],
        "definicion": "Movimiento de aire en el gabinete para extraer calor.",
        "profundo": "Balance presión positiva/negativa y rutas claras (entrada frontal/abajo, salida trasera/arriba). Filtros sucios y cables mal gestionados elevan temperaturas.",
        "impacto": ["Hotspots, GPU/CPU más calientes, ruido."],
        "medicion": ["Temperaturas de GPU hotspot/CPU package; comparar con panel lateral abierto."],
        "herramientas": ["HWiNFO, Afterburner"],
        "librerias": ["N/A"],
    },
    "refrigeracion liquida": {
        "aliases": ["aio", "watercooling", "refrigeración líquida", "refrigeracion líquida"],
        "definicion": "Sistema que usa líquido para mover calor a un radiador.",
        "profundo": "AIO puede mejorar picos térmicos y ruido, pero introduce bomba (desgaste) y montaje crítico (posición del radiador para evitar burbujas en la bomba).",
        "impacto": ["Si falla bomba: temperaturas suben rápido y hay throttling/apagado."],
        "medicion": ["RPM bomba/fans, temperatura en carga, ruido anormal."],
        "herramientas": ["HWiNFO, software del fabricante"],
        "librerias": ["N/A"],
    },
    "temperatura operativa": {
        "aliases": ["temperaturas", "temp", "°c", "celsius"],
        "definicion": "Rango de temperatura seguro donde el componente opera estable.",
        "profundo": "Cada chip tiene límites: CPU package/junction y GPU hotspot. Lo clave es sostener clocks sin rebasar límites.",
        "impacto": ["Más temperatura: menor boost, más ruido, menor vida útil."],
        "medicion": ["CPU package y GPU hotspot; comparar idle vs carga."],
        "herramientas": ["HWiNFO, Afterburner"],
        "librerias": ["N/A"],
    },
    "thermal throttling": {
        "aliases": ["throttling", "limitador térmico", "thermal throttle"],
        "definicion": "Reducción automática de rendimiento por sobrecalentamiento.",
        "profundo": "No siempre se ve como 100°C; puede activarse por hotspot, VRM, SSD o power limit. Se identifica por caída de clocks coincidiendo con picos de temperatura o flags de limitación.",
        "impacto": ["FPS cae tras 5–15 min; stutter; clocks oscilan."],
        "medicion": ["Flags ‘Thermal/Power limit’, clocks vs temperatura, frametime."],
        "herramientas": ["HWiNFO, Afterburner, CapFrameX"],
        "librerias": ["N/A"],
    },
    "latencia de memoria": {
        "aliases": ["latencia ram", "timings", "cl", "cas", "tcl", "trcd", "trp", "tras"],
        "definicion": "Tiempo que tarda la RAM en responder a una solicitud.",
        "profundo": "Frecuencia alta no siempre gana si los timings son peores. En juegos CPU‑bound, latencia y ancho de banda afectan 1% lows. Infinity Fabric (AMD) y gear modes (Intel) cambian la relación frecuencia/latencia.",
        "impacto": ["Stutter y 1% lows pobres incluso con ‘CPU fuerte’."],
        "medicion": ["Bench de memoria (AIDA64), comparar perfiles XMP/EXPO."],
        "herramientas": ["AIDA64, CPU‑Z, HWiNFO"],
        "librerias": ["N/A"],
    },
    "dual channel": {
        "aliases": ["doble canal", "2x8", "2x16", "dual-channel", "dualchannel"],
        "definicion": "Modo de memoria que duplica el ancho de banda usando módulos emparejados.",
        "profundo": "Crítico en iGPU y beneficioso en algunos juegos y cargas. Single‑channel reduce ancho de banda y puede aumentar frametime spikes.",
        "impacto": ["FPS menor y stutter en iGPU; cargas de texturas más irregulares."],
        "medicion": ["CPU‑Z muestra Channel # Dual/Single; comparar FPS."],
        "herramientas": ["CPU‑Z, HWiNFO"],
        "librerias": ["N/A"],
    },
    "gabinete": {
        "aliases": ["case", "chasis", "torre"],
        "definicion": "Estructura que aloja y protege componentes.",
        "profundo": "Diseño de malla frontal, espacio para radiadores, y rutas de cableado determinan airflow. Buen case reduce temperatura y ruido sin cambiar hardware.",
        "impacto": ["Case cerrado/mal ventilado: más throttling."],
        "medicion": ["Comparar temperaturas con panel abierto."],
        "herramientas": ["HWiNFO"],
        "librerias": ["N/A"],
    },
    "factor de forma": {
        "aliases": ["atx", "matx", "itx", "mini itx", "micro atx"],
        "definicion": "Estándar de tamaño/compatibilidad física de placas, gabinetes y PSU.",
        "profundo": "Afecta expansión, número de slots, airflow y compatibilidad de refrigeración. En ITX, temperaturas y VRM suelen ser más críticas.",
        "impacto": ["Menos expansión; mayor densidad térmica."],
        "medicion": ["Compatibilidad física y térmica según componentes."],
        "herramientas": ["Especificaciones del fabricante"],
        "librerias": ["N/A"],
    },
    "perifericos": {
        "aliases": [
            "periféricos",
            "peripherals",
            "mouse",
            "raton",
            "ratón",
            "teclado",
            "keyboard",
            "control",
            "mando",
            "gamepad",
            "joystick",
            "headset",
            "microfono",
            "micrófono",
        ],
        "definicion": "Dispositivos externos de entrada/salida como mouse, teclado, control y audio.",
        "profundo": "Impactan latencia percibida (input lag) y estabilidad: polling rate alto exige USB/CPU; drivers y hubs pueden introducir DPC latency (tirones y cortes de audio). En competitivo, el ‘frame pacing’ y la ruta USB (puerto, controlador, hub) importan tanto como los FPS.",
        "impacto": ["Input lag, microcortes de audio, desconexiones USB, stutter por DPC/ISR altos."],
        "medicion": ["Polling real, DPC latency, eventos USB, pruebas de input y estabilidad bajo carga."],
        "herramientas": ["LatencyMon, USBView, MouseTester, Event Viewer"],
        "librerias": ["pyusb", "hidapi", "inputs"],
    },
    "monitor": {
        "aliases": ["pantalla", "display"],
        "definicion": "Dispositivo de salida visual.",
        "profundo": "Panel (IPS/VA/OLED), tiempo de respuesta, VRR (G‑Sync/Freesync) y overdrive impactan blur, input lag y tearing. La experiencia depende tanto de FPS como de frame pacing.",
        "impacto": ["Tearing si no hay VRR/V‑Sync; ghosting si overdrive mal."],
        "medicion": ["Hz real, VRR activo, frame time, pruebas UFO."],
        "herramientas": ["OSD del monitor, TestUFO, RTSS"],
        "librerias": ["N/A"],
    },
    "tasa de refresco": {
        "aliases": ["hz", "refresh rate", "frecuencia de refresco"],
        "definicion": "Número de actualizaciones por segundo del panel (Hz).",
        "profundo": "Para suavidad, importa alinear FPS con Hz y evitar picos de frametime. En competitivo, 144/240 Hz reduce latencia percibida; VRR ayuda a suavidad sin tearing.",
        "impacto": ["Hz mal configurado (ej. 60 Hz) limita fluidez aunque la GPU haga 200 FPS."],
        "medicion": ["Configurar Hz en SO; verificar con test de navegador/OSD."],
        "herramientas": ["Configuración de pantalla, OSD, TestUFO"],
        "librerias": ["N/A"],
    },
    "resolucion nativa": {
        "aliases": ["resolución nativa", "resolucion", "native resolution"],
        "definicion": "Resolución óptima del monitor donde el panel muestra píxeles 1:1.",
        "profundo": "Usar resoluciones no nativas fuerza escalado (borrosidad/artefactos). Técnicas como DLSS/FSR renderizan interno menor y escalan; eso es distinto de usar resolución incorrecta en escritorio.",
        "impacto": ["Imagen borrosa o escalado incorrecto; rendimiento cambia con resolución."],
        "medicion": ["Verificar resolución en SO y en juego; revisar escalado."],
        "herramientas": ["Panel de control GPU, configuración del juego"],
        "librerias": ["N/A"],
    },
    "bus de datos": {
        "aliases": ["bus", "ancho de banda", "bandwidth"],
        "definicion": "Canal de transferencia entre componentes.",
        "profundo": "Cuellos por bus aparecen cuando la tasa de datos excede capacidad (PCIe, memoria, almacenamiento). En GPUs, PCIe rara vez limita en x16 moderno, pero puede en x4/x1 o eGPU.",
        "impacto": ["Stutter al mover grandes assets; degradación en eGPU o enlaces reducidos."],
        "medicion": ["Link speed/width, métricas de transferencia, frametime."],
        "herramientas": ["GPU‑Z, HWiNFO"],
        "librerias": ["N/A"],
    },
    "cache": {
        "aliases": ["caché", "l1", "l2", "l3", "3d v-cache", "v-cache"],
        "definicion": "Memoria rápida en CPU para datos frecuentes.",
        "profundo": "Más caché reduce accesos a RAM y baja latencias. En juegos, caché grande (ej. 3D V‑Cache) puede mejorar 1% lows y FPS en escenarios CPU‑bound.",
        "impacto": ["Mejor consistencia; menor sensibilidad a latencia RAM en algunos casos."],
        "medicion": ["Benchmarks y frame time; comparar escenarios CPU‑bound."],
        "herramientas": ["CapFrameX, benchmarks por juego"],
        "librerias": ["N/A"],
    },
    "controlador": {
        "aliases": ["controller", "controlador de almacenamiento", "controlador usb", "controlador de red"],
        "definicion": "Componente lógico/físico que gestiona un dispositivo (con driver).",
        "profundo": "Drivers de controlador influyen en latencia (DPC), estabilidad y throughput. Un driver defectuoso puede causar stutter, audio pops o desconexiones.",
        "impacto": ["Cortes de audio, tirones, desconexiones USB, ping inestable."],
        "medicion": ["DPC latency, eventos del sistema, pruebas aisladas por driver."],
        "herramientas": ["LatencyMon, Event Viewer, Device Manager"],
        "librerias": ["wmi (Windows)"],
    },
    "sensores termicos": {
        "aliases": ["sensores térmicos", "sensor", "hotspot", "junction"],
        "definicion": "Sensores que miden temperaturas en CPU/GPU/VRM/SSD.",
        "profundo": "No todos los sensores son iguales: GPU hotspot puede ser 10–25°C más que GPU core. En CPU importa package. Interpretar bien evita diagnósticos incorrectos.",
        "impacto": ["Throttle por hotspot/VRM aunque ‘CPU core’ no se vea tan alto."],
        "medicion": ["Comparar core vs hotspot vs VRM; revisar flags de limitación."],
        "herramientas": ["HWiNFO, Afterburner"],
        "librerias": ["N/A"],
    },
    "vida util": {
        "aliases": ["vida útil", "durabilidad", "degradación"],
        "definicion": "Tiempo estimado de funcionamiento óptimo antes de fallos o degradación.",
        "profundo": "Se acelera por temperatura alta sostenida, voltaje excesivo, polvo, ciclos térmicos y mala energía (ripple). En SSD importa TBW y temperatura.",
        "impacto": ["Mayor tasa de fallos; thermal issues; errores de almacenamiento."],
        "medicion": ["SMART en discos, temperaturas históricas, estabilidad."],
        "herramientas": ["CrystalDiskInfo (SMART), HWiNFO"],
        "librerias": ["psutil (básico)"],
    },
    "mantenimiento preventivo": {
        "aliases": ["mantenimiento", "limpieza", "preventivo"],
        "definicion": "Acciones para evitar fallas: limpieza, revisión térmica, drivers/firmware y verificación de energía.",
        "profundo": "La mayor ganancia suele venir de controlar polvo/airflow, actualizar drivers/chipset, y validar temperaturas/voltajes bajo carga. Planificar cada 3–6 meses reduce throttling y fallos.",
        "impacto": ["Mejor consistencia de FPS, menos crasheos, menos ruido."],
        "medicion": ["Antes/después: temperaturas, clocks sostenidos, 1% lows."],
        "herramientas": ["Aire comprimido, brocha antiestática, HWiNFO, Afterburner"],
        "librerias": ["N/A"],
    },
}

_HW_CONCEPT_ALIASES: dict[str, str] = {}
for _k, _v in _HW_CONCEPTS.items():
    _HW_CONCEPT_ALIASES[_k] = _k
    aliases = _v.get("aliases") if isinstance(_v, dict) else None
    if isinstance(aliases, list):
        for a in aliases:
            if isinstance(a, str) and a.strip():
                _HW_CONCEPT_ALIASES[a.strip().lower()] = _k

def _kb_format_concept(topic_key: str, item: dict[str, Any]) -> str:
    title = topic_key.strip().title()
    definicion = str(item.get("definicion") or "").strip()
    profundo = str(item.get("profundo") or "").strip()
    impacto = item.get("impacto") if isinstance(item.get("impacto"), list) else []
    medicion = item.get("medicion") if isinstance(item.get("medicion"), list) else []
    herramientas = item.get("herramientas") if isinstance(item.get("herramientas"), list) else []
    librerias = item.get("librerias") if isinstance(item.get("librerias"), list) else []
    lines: list[str] = [f"{title}"]
    if definicion:
        lines.append(f"Definición: {definicion}")
    if profundo:
        lines.append(f"Profundización: {profundo}")
    if impacto:
        lines.append("Impacto típico: " + "; ".join(str(x) for x in impacto if str(x).strip()))
    if medicion:
        lines.append("Cómo medir/verificar: " + "; ".join(str(x) for x in medicion if str(x).strip()))
    if herramientas:
        lines.append("Herramientas: " + "; ".join(str(x) for x in herramientas if str(x).strip()))
    if librerias:
        lines.append("Librerías (Python): " + "; ".join(str(x) for x in librerias if str(x).strip()))
    return "\n".join([l for l in lines if l.strip()])

def _kb_find_concept(query: str) -> tuple[str, dict[str, Any]] | tuple[str, None]:
    q = (query or "").strip().lower()
    if not q:
        return ("", None)
    if q in _HW_CONCEPT_ALIASES:
        k = _HW_CONCEPT_ALIASES[q]
        return (k, _HW_CONCEPTS.get(k))
    q2 = re.sub(r"\s+", " ", q).strip()
    if q2 in _HW_CONCEPT_ALIASES:
        k = _HW_CONCEPT_ALIASES[q2]
        return (k, _HW_CONCEPTS.get(k))
    for alias, key in _HW_CONCEPT_ALIASES.items():
        if alias and alias in q2:
            return (key, _HW_CONCEPTS.get(key))
    return ("", None)

def _kb_load(path: str) -> Any:
    p = (path or "").strip()
    if not p or not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

def _kb_get(kind: str) -> Any:
    if kind in KB_CACHE:
        return KB_CACHE.get(kind)
    path = KB_HARDWARE_PATH if kind == "hardware" else KB_SOFTWARE_PATH if kind == "software" else KB_GENERAL_PATH
    data = _kb_load(path)
    if data is None and kind == "hardware":
        data = {"conceptos": _HW_CONCEPTS}
    KB_CACHE[kind] = data
    return data

def _kb_search_text(data: Any, query: str) -> str:
    if not isinstance(query, str) or not query.strip():
        return ""
    q = query.strip()
    if isinstance(data, dict) and isinstance(data.get("conceptos"), dict):
        concepts = data.get("conceptos")
        if isinstance(concepts, dict):
            key, item = _kb_find_concept(q)
            if isinstance(item, dict) and key:
                return _kb_format_concept(key, item)
    if isinstance(data, dict) and isinstance(data.get("conceptos"), dict) and isinstance(data["conceptos"].get("hardware"), dict):
        key, item = _kb_find_concept(q)
        if isinstance(item, dict) and key:
            return _kb_format_concept(key, item)
    try:
        raw = json.dumps(data, ensure_ascii=False)
        if q.lower() in raw.lower():
            return f"Referencia encontrada: {q}"
        return ""
    except Exception:
        return ""

@dataclass
class Mensaje:
    remitente: str
    texto: str
    timestamp: str

@dataclass
class ContextoConversacion:
    historial: list[Mensaje] = field(default_factory=list)
    variables: dict[str, str] = field(default_factory=dict)
    ultimo_intento: str = ""
    estado_sesion: str = "activo"

@dataclass
class SesionChat:
    sesionId: str
    historial: list[Mensaje] = field(default_factory=list)
    variables: dict[str, str] = field(default_factory=dict)
    estado: str = "activo"

def _ctx_from_session() -> ContextoConversacion:
    hlist: list[Mensaje] = []
    history = session.get("chat_history") or []
    for item in history[-30:]:
        role = str(item.get("role") or "")
        text = str(item.get("text") or "")
        ts = datetime.now(timezone.utc).isoformat()
        hlist.append(Mensaje("usuario" if role == "user" else "bot", text, ts))
    ctx_raw = session.get("chat_ctx") if isinstance(session.get("chat_ctx"), dict) else {}
    vars_map = ctx_raw.get("variables") if isinstance(ctx_raw.get("variables"), dict) else {}
    ultimo = str(ctx_raw.get("ultimo_intento") or "")
    estado = str(ctx_raw.get("estado_sesion") or "activo")
    return ContextoConversacion(historial=hlist, variables={str(k): str(v) for k, v in vars_map.items() if isinstance(k, str) and isinstance(v, str)}, ultimo_intento=ultimo, estado_sesion=estado)

def _ctx_to_session(ctx: ContextoConversacion) -> None:
    session_ctx = session.get("chat_ctx") if isinstance(session.get("chat_ctx"), dict) else {}
    session_ctx["variables"] = {str(k): str(v) for k, v in (ctx.variables or {}).items() if isinstance(k, str) and isinstance(v, str)}
    session_ctx["estado_sesion"] = ctx.estado_sesion or "activo"
    session_ctx["ultimo_intento"] = ctx.ultimo_intento or ""
    session["chat_ctx"] = session_ctx
 
def _sesion_chat_get() -> SesionChat:
    sid = session.get("chat_session_id")
    if not isinstance(sid, str) or not sid.strip():
        sid = secrets.token_urlsafe(16)
        session["chat_session_id"] = sid
    hist_raw = session.get("chat_history") or []
    h: list[Mensaje] = []
    for item in hist_raw[-20:]:
        role = str(item.get("role") or "")
        text = str(item.get("text") or "")
        ts = datetime.now(timezone.utc).isoformat()
        h.append(Mensaje("usuario" if role == "user" else "bot", text, ts))
    ctx_raw = session.get("chat_ctx") if isinstance(session.get("chat_ctx"), dict) else {}
    vars_map = ctx_raw.get("variables") if isinstance(ctx_raw.get("variables"), dict) else {}
    vars_map = {str(k): str(v) for k, v in vars_map.items() if isinstance(k, str) and isinstance(v, str)}
    estado = str(ctx_raw.get("estado_sesion") or "activo")
    return SesionChat(sesionId=sid, historial=h, variables=vars_map, estado=estado)

def _historial_to_dicts(historial: list[Mensaje]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for m in (historial or [])[-20:]:
        out.append({"role": "user" if m.remitente == "usuario" else "bot", "text": m.texto})
    return out

def _save_history(sc: SesionChat) -> None:
    hist_dicts = [{"role": "user" if m.remitente == "usuario" else "bot", "text": m.texto} for m in (sc.historial or [])[-20:]]
    session["chat_history"] = hist_dicts

@app.get("/registro")
def registro():
    if not isinstance(session.get("hw_scan_nonce"), str) or not session.get("hw_scan_nonce"):
        session["hw_scan_nonce"] = secrets.token_urlsafe(24)
    return render_template(
        "registro.html",
        options=OPTIONS,
        team=session.get("team"),
        hw_scan_nonce=session["hw_scan_nonce"],
        brand_catalog=BRAND_CATALOG,
        brand_names=_brand_names(),
    )


@app.post("/registro")
def registro_post():
    team = _team_from_form(request.form)
    session["team"] = team
    try:
        _db_insert_team(team, source="registro")
    except Exception:
        pass
    return redirect(url_for("diagnostico"))


@app.get("/export/equipos.csv")
def export_equipos_csv():
    rows = _db_all_teams(limit=5000)
    export_format = (request.args.get("format") or "csv").strip().lower()
    download = (request.args.get("download") or "").strip() in ["1", "true", "yes"]

    if export_format in ["xls", "excel", "html"]:
        lang = _current_lang()

        def t(key: str, **kwargs: Any) -> str:
            return _t_lang(lang, key, **kwargs)

        enriched: list[dict[str, Any]] = []
        estado_counts: dict[str, int] = {}
        total_overall = 0
        overall_n = 0
        for r in rows:
            team = {k: str(r.get(k, "")) for k in r.keys()} if hasattr(r, "keys") else dict(r)
            diagnosis = _compute_diagnosis(team)
            estado = str(diagnosis.get("estado") or "N/A")
            overall = diagnosis.get("overall_score")
            try:
                overall_i = int(overall)
            except Exception:
                overall_i = None
            estado_counts[estado] = estado_counts.get(estado, 0) + 1
            if overall_i is not None:
                total_overall += overall_i
                overall_n += 1
            component_scores = diagnosis.get("component_scores") if isinstance(diagnosis.get("component_scores"), dict) else {}
            bottlenecks = diagnosis.get("bottlenecks") if isinstance(diagnosis.get("bottlenecks"), list) else []
            issues = diagnosis.get("issues") if isinstance(diagnosis.get("issues"), list) else []
            recs = diagnosis.get("recommendations") if isinstance(diagnosis.get("recommendations"), list) else []

            issues_s = "; ".join(
                str(i.get("titulo") or "").strip() for i in issues if isinstance(i, dict) and str(i.get("titulo") or "").strip()
            )
            bottlenecks_s = "; ".join(str(b).strip() for b in bottlenecks if str(b).strip())
            recs_s = "; ".join(
                str(rc.get("componente") or "").strip()
                for rc in recs
                if isinstance(rc, dict) and str(rc.get("componente") or "").strip()
            )
            enriched.append(
                {
                    **{k: str(r.get(k, "")) for k in r.keys()},
                    "estado": estado,
                    "overall_score": str(overall_i) if overall_i is not None else "",
                    "score_cpu": str(component_scores.get("CPU") or ""),
                    "score_gpu": str(component_scores.get("GPU") or ""),
                    "score_ram": str(component_scores.get("RAM") or ""),
                    "score_storage": str(component_scores.get("Almacenamiento") or ""),
                    "bottlenecks": bottlenecks_s,
                    "issues": issues_s,
                    "recomendaciones": recs_s,
                }
            )

        avg_overall = int(round(total_overall / overall_n)) if overall_n else 0
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

        def esc(v: Any) -> str:
            return html.escape(str(v or ""))

        out = io.StringIO()
        out.write("<html><head><meta charset='utf-8' />")
        out.write(
            "<style>"
            "body{font-family:Calibri,Arial,sans-serif;font-size:11pt;color:#111;}"
            ".title{font-size:16pt;font-weight:700;color:#1f4e79;margin:0 0 6px 0;}"
            ".sub{color:#555;margin:0 0 14px 0;}"
            "table{border-collapse:collapse;width:100%;}"
            "th,td{border:1px solid #d0d7de;padding:6px 8px;vertical-align:top;}"
            "th{background:#1f4e79;color:#fff;font-weight:700;}"
            "tr:nth-child(even) td{background:#f6f8fa;}"
            ".kpi td{background:#fff !important;}"
            ".kpi th{background:#0b2e4d;}"
            ".num{text-align:right;}"
            "</style></head><body>"
        )
        out.write(f"<div class='title'>{esc(t('export_title'))}</div>")
        out.write(
            f"<div class='sub'>{esc(t('export_generated', generated_at=generated_at))} · "
            f"{esc(t('export_total', total=len(enriched)))} · {esc(t('export_avg', avg=avg_overall))}</div>"
        )

        out.write(f"<table class='kpi'><tr><th>{esc(t('export_state'))}</th><th class='num'>{esc(t('export_count'))}</th></tr>")
        for estado, cnt in sorted(estado_counts.items(), key=lambda x: (-x[1], x[0])):
            out.write(f"<tr><td>{esc(estado)}</td><td class='num'>{esc(cnt)}</td></tr>")
        out.write("</table><br/>")

        cols = [
            ("id", "ID"),
            ("created_at", t("export_date")),
            ("so", t("export_os")),
            ("cpu", "CPU"),
            ("gpu", "GPU"),
            ("ram", "RAM"),
            ("almacenamiento_tipo", t("export_disk")),
            ("almacenamiento_capacidad", t("export_capacity")),
            ("psu", "PSU"),
            ("resolucion", t("export_resolution")),
            ("hz", "Hz"),
            ("uso", t("export_usage")),
            ("source", t("export_source")),
            ("estado", t("export_state")),
            ("overall_score", t("export_overall")),
            ("score_cpu", t("export_cpu")),
            ("score_gpu", t("export_gpu")),
            ("score_ram", t("export_ram")),
            ("score_storage", t("export_storage")),
            ("bottlenecks", t("export_bottlenecks")),
            ("issues", t("export_alerts")),
            ("recomendaciones", t("export_recs")),
        ]

        out.write("<table><tr>")
        for _, label in cols:
            out.write(f"<th>{esc(label)}</th>")
        out.write("</tr>")
        for row in enriched:
            out.write("<tr>")
            for key, _ in cols:
                v = row.get(key, "")
                cls = "num" if key.startswith("score_") or key in ["id", "overall_score"] else ""
                out.write(f"<td class='{cls}'>{esc(v)}</td>")
            out.write("</tr>")
        out.write("</table></body></html>")

        content = "\ufeff" + out.getvalue()
        resp = make_response(content)
        resp.headers["Content-Type"] = "application/vnd.ms-excel; charset=utf-8"
        if download:
            resp.headers["Content-Disposition"] = 'attachment; filename="equipos_analisis.xls"'
        return resp

    out = io.StringIO()
    writer = csv.writer(out)
    header = [
        "id",
        "created_at",
        "so",
        "cpu",
        "gpu",
        "ram",
        "psu",
        "almacenamiento_tipo",
        "almacenamiento_capacidad",
        "resolucion",
        "hz",
        "uso",
        "source",
        "ip",
    ]
    writer.writerow(header)
    for r in rows:
        writer.writerow([r.get(k, "") for k in header])
    content = "\ufeff" + out.getvalue()
    resp = make_response(content)
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    if download:
        resp.headers["Content-Disposition"] = 'attachment; filename="equipos.csv"'
    return resp


def _is_local_request() -> bool:
    ip = (request.remote_addr or "").strip()
    return ip in ["127.0.0.1", "::1"]


def _powershell_json(command: str, timeout_s: float = 5.0) -> Optional[dict[str, Any]]:
    if not command.strip():
        return None
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", command],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except Exception:
        return None
    if proc.returncode != 0:
        return None
    raw = (proc.stdout or "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def _closest_choice(value: int, choices: list[int]) -> int:
    if not choices:
        return value
    best = choices[0]
    best_d = abs(value - best)
    for c in choices[1:]:
        d = abs(value - c)
        if d < best_d:
            best = c
            best_d = d
    return best


def _storage_type_from_disks(disks: Optional[list[dict[str, Any]]]) -> str:
    disks = disks or []
    bus = " ".join(str(d.get("bus") or "") for d in disks).lower()
    model = " ".join(str(d.get("model") or "") for d in disks).lower()
    media = " ".join(str(d.get("media") or "") for d in disks).lower()
    if "nvme" in bus or "nvme" in model:
        return "SSD (NVMe)"
    if "ssd" in media or "ssd" in model:
        return "SSD (SATA)"
    return "HDD (SATA)"


def _storage_capacity_choice(size_bytes: Optional[int]) -> str:
    if not isinstance(size_bytes, int) or size_bytes <= 0:
        return "Otro"
    gb = int(round(size_bytes / (1024 ** 3)))
    if gb < 384:
        return "256 GB"
    if gb < 768:
        return "512 GB"
    if gb < 1536:
        return "1 TB"
    if gb < 3072:
        return "2 TB"
    return "4 TB"


def _ram_choice(total_bytes: Optional[int]) -> str:
    if not isinstance(total_bytes, int) or total_bytes <= 0:
        return "Otro"
    gb = total_bytes / (1024 ** 3)
    if gb < 12:
        return "8 GB"
    if gb < 24:
        return "16 GB"
    if gb < 48:
        return "32 GB"
    return "64 GB"


def _resolution_choice(w: Optional[int], h: Optional[int]) -> str:
    if not isinstance(w, int) or not isinstance(h, int) or w <= 0 or h <= 0:
        return "Otro"
    if w >= 3500 or h >= 2000:
        return "3840×2160 (4K)"
    if w >= 2400 or h >= 1300:
        return "2560×1440 (1440p)"
    return "1920×1080 (1080p)"


def _hz_choice(hz: Optional[int]) -> str:
    if not isinstance(hz, int) or hz <= 0:
        return "Otro"
    choices = [60, 120, 144, 165, 240, 360]
    c = _closest_choice(hz, choices)
    return f"{c} Hz"


def _map_cpu_to_choice(cpu_name: str) -> tuple[str, str]:
    raw = (cpu_name or "").strip()
    if not raw:
        return ("", "")
    t = raw.lower()
    if "intel" in t:
        if re.search(r"\bi3\b", t):
            return ("Intel Core i3 (10ª gen o mejor)", "")
        if re.search(r"\bi5\b", t):
            return ("Intel Core i5 (10ª gen o mejor)", "")
        if re.search(r"\bi7\b", t):
            return ("Intel Core i7 (10ª gen o mejor)", "")
        if re.search(r"\bi9\b", t):
            return ("Intel Core i9 (10ª gen o mejor)", "")
    if "ryzen" in t:
        if re.search(r"\bryzen\s*3\b", t):
            return ("AMD Ryzen 3 (3000 o mejor)", "")
        if re.search(r"\bryzen\s*5\b", t):
            return ("AMD Ryzen 5 (3000 o mejor)", "")
        if re.search(r"\bryzen\s*7\b", t):
            return ("AMD Ryzen 7 (3000 o mejor)", "")
        if re.search(r"\bryzen\s*9\b", t):
            return ("AMD Ryzen 9 (3000 o mejor)", "")
    if "threadripper" in t:
        return ("AMD Ryzen 9 (3000 o mejor)", "")
    return ("Otro", raw[:160])


def _map_gpu_to_choice(gpu_name: str) -> tuple[str, str]:
    raw = (gpu_name or "").strip()
    if not raw:
        return ("", "")
    t = raw.lower()
    if any(x in t for x in ["nvidia", "geforce", "rtx", "gtx"]):
        m = re.search(r"\b(1[6-9]\d{2}|2\d{3}|3\d{3}|4\d{3})\b", t)
        if m:
            n = int(m.group(1))
            if 4080 <= n <= 4090:
                return ("NVIDIA RTX 4080/4090", "")
            if 4060 <= n <= 4070:
                return ("NVIDIA RTX 4060/4070", "")
            if 3060 <= n <= 3070:
                return ("NVIDIA RTX 3060/3070", "")
            if 2060 <= n <= 2070:
                return ("NVIDIA RTX 2060/2070", "")
            if 1650 <= n <= 1660:
                return ("NVIDIA GTX 1650/1660", "")
        if "gtx 16" in t:
            return ("NVIDIA GTX 1650/1660", "")
        if "rtx 20" in t:
            return ("NVIDIA RTX 2060/2070", "")
        if "rtx 30" in t:
            return ("NVIDIA RTX 3060/3070", "")
        if "rtx 40" in t:
            return ("NVIDIA RTX 4060/4070", "")
    if any(x in t for x in ["amd", "radeon", "rx"]):
        m = re.search(r"\brx\s*(\d{4})\b", t)
        if m:
            n = int(m.group(1))
            if 7800 <= n <= 7900:
                return ("AMD RX 7800 XT/7900 XT", "")
            if 7600 <= n <= 7700:
                return ("AMD RX 7600/7700 XT", "")
            if 6700 <= n <= 6750:
                return ("AMD RX 6700 XT/6750 XT", "")
            if 6600 <= n <= 6650:
                return ("AMD RX 6600/6650 XT", "")
    return ("Otro", raw[:160])


def _hw_scan_summary(
    cpu: str,
    gpus: list[str],
    total_ram: Optional[int],
    os_caption: str,
    w: Optional[int],
    h: Optional[int],
    hz: Optional[int],
    disks: list[dict[str, Any]],
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if cpu:
        out["cpu"] = cpu[:140]
    g_list = [g.strip()[:140] for g in (gpus or []) if isinstance(g, str) and g.strip()]
    if g_list:
        out["gpus"] = g_list[:3]
        out["gpu"] = g_list[0]
    if isinstance(total_ram, int) and total_ram > 0:
        out["ram_gb"] = int(round(total_ram / (1024 ** 3)))
    if os_caption:
        out["os"] = os_caption[:140]
    if isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0:
        out["display"] = {"w": w, "h": h, "hz": int(hz) if isinstance(hz, int) and hz > 0 else 0}
    disks_typed = [d for d in (disks or []) if isinstance(d, dict)]
    compact_disks: list[dict[str, Any]] = []
    for d in disks_typed[:3]:
        size = d.get("size")
        gb = int(round(size / (1024 ** 3))) if isinstance(size, int) and size > 0 else 0
        compact_disks.append(
            {
                "model": str(d.get("model") or "")[:80],
                "media": str(d.get("media") or "")[:40],
                "bus": str(d.get("bus") or "")[:40],
                "gb": gb,
            }
        )
    if compact_disks:
        out["disks"] = compact_disks
    st = _storage_type_from_disks(disks_typed)
    if st:
        out["storage_type"] = st
    return out


@app.post("/api/hardware/scan")
def api_hardware_scan():
    payload = request.get_json(silent=True) or {}
    nonce = (payload.get("nonce") or "").strip()
    if not nonce or nonce != (session.get("hw_scan_nonce") or ""):
        return jsonify({"ok": False, "error": "Autorización inválida."}), 403
    web_client = payload.get("web_client") or payload.get("client") or payload.get("browser")
    if not _is_local_request() and isinstance(web_client, dict):
        ua = str(web_client.get("userAgent") or web_client.get("ua") or "")
        platform = str(web_client.get("platform") or "")
        dm = web_client.get("deviceMemory")
        hc = web_client.get("hardwareConcurrency")
        sw = web_client.get("screenWidth")
        sh = web_client.get("screenHeight")
        rf = web_client.get("refreshHz")
        vendor = str(web_client.get("webglVendor") or "")
        renderer = str(web_client.get("webglRenderer") or "")
        os_caption = ""
        l_ua = ua.lower()
        l_pl = platform.lower()
        if "windows" in l_ua or "win" in l_pl:
            os_caption = "Microsoft Windows"
            resolved_so = "Windows 11"
        elif "mac" in l_ua or "mac" in l_pl:
            os_caption = "Apple macOS"
            resolved_so = "macOS"
        elif "linux" in l_ua or "linux" in l_pl:
            os_caption = "GNU/Linux"
            resolved_so = "Linux (Ubuntu)"
        else:
            os_caption = (ua or platform or "Otro")
            resolved_so = "Otro"
        try:
            ram_gb = int(dm) if isinstance(dm, (int, float)) else None
        except Exception:
            ram_gb = None
        total_ram = int(ram_gb * (1024 ** 3)) if isinstance(ram_gb, int) and ram_gb > 0 else None
        try:
            w = int(sw) if isinstance(sw, (int, float)) else None
        except Exception:
            w = None
        try:
            h = int(sh) if isinstance(sh, (int, float)) else None
        except Exception:
            h = None
        try:
            hz = int(rf) if isinstance(rf, (int, float)) else None
        except Exception:
            hz = None
        cpu_hint = "Intel Core i5"
        lv = vendor.lower()
        if "intel" in lv:
            cpu_hint = "Intel Core i5"
        elif any(x in lv for x in ["nvidia", "amd"]):
            cpu_hint = "AMD Ryzen 5"
        if isinstance(hc, (int, float)):
            c = int(hc)
            if c >= 12:
                cpu_hint = "Intel Core i7"
            elif c >= 8:
                cpu_hint = "AMD Ryzen 5"
            elif c >= 4:
                cpu_hint = "Intel Core i5"
            else:
                cpu_hint = "Intel Core i3"
        cpu_choice, cpu_other = _map_cpu_to_choice(cpu_hint)
        gpu_choice, gpu_other = _map_gpu_to_choice(renderer or vendor)
        result = {
            "ok": True,
            "detected": {
                "so": resolved_so,
                "so_otro": os_caption if resolved_so == "Otro" else "",
                "cpu": cpu_choice or "Otro",
                "cpu_otro": cpu_other,
                "gpu": gpu_choice or "Otro",
                "gpu_otro": gpu_other,
                "ram": _ram_choice(total_ram),
                "ram_otro": "",
                "almacenamiento_tipo": "Otro",
                "almacenamiento_tipo_otro": "",
                "almacenamiento_capacidad": "Otro",
                "almacenamiento_capacidad_otro": "",
                "resolucion": _resolution_choice(w, h),
                "resolucion_otro": "",
                "hz": _hz_choice(hz),
                "hz_otro": "",
            },
        }
        gpus = [s for s in [renderer, vendor] if isinstance(s, str) and s.strip()]
        result["hardware"] = _hw_scan_summary(cpu_hint, gpus, total_ram, os_caption, w, h, hz, [])
        apply_now = bool(payload.get("apply"))
        if apply_now:
            team: dict[str, str] = dict(result["detected"])
            uso = str(payload.get("uso") or "").strip()
            if uso not in OPTIONS.get("uso", []):
                uso = "Mixto"
            psu = str(payload.get("psu") or "").strip()
            if psu not in OPTIONS.get("psu", []):
                psu = "Otro"
            team["uso"] = uso
            team["psu"] = psu
            for k in ["so_otro", "cpu_otro", "gpu_otro", "ram_otro", "almacenamiento_tipo_otro", "almacenamiento_capacidad_otro", "resolucion_otro", "hz_otro"]:
                team.pop(k, None)
            session["team"] = team
            try:
                _db_insert_team(team, source="hw_scan_web")
            except Exception:
                pass
            result["applied_team"] = team
            try:
                result["diagnosis"] = _compute_diagnosis(team)
            except Exception:
                result["diagnosis"] = None
            result["redirect_url"] = url_for("diagnostico")
        return jsonify(result)
    if not _is_local_request():
        return jsonify({"ok": False, "error": "Solo disponible en modo local."}), 403

    ps = r"""
$ErrorActionPreference = 'SilentlyContinue'
$cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)
$gpus = @(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name)
$ram = (Get-CimInstance Win32_ComputerSystem | Select-Object -ExpandProperty TotalPhysicalMemory)
$os = (Get-CimInstance Win32_OperatingSystem | Select-Object -ExpandProperty Caption)
$w = 0; $h = 0; $hz = 0
try {
  $vc = Get-CimInstance Win32_VideoController | Select-Object -First 1 -Property CurrentHorizontalResolution, CurrentVerticalResolution, CurrentRefreshRate
  $w = [int]($vc.CurrentHorizontalResolution)
  $h = [int]($vc.CurrentVerticalResolution)
  $hz = [int]($vc.CurrentRefreshRate)
} catch {}
if ($w -le 0 -or $h -le 0) {
  Add-Type -AssemblyName System.Windows.Forms
  $scr = [System.Windows.Forms.Screen]::PrimaryScreen
  $w = [int]$scr.Bounds.Width
  $h = [int]$scr.Bounds.Height
}
if ($hz -le 0) {
  try {
    $dc = Get-CimInstance Win32_VideoController | Select-Object -First 1 -Property CurrentRefreshRate
    $hz = [int]($dc.CurrentRefreshRate)
  } catch {}
}
$disks = @()
try {
  $pds = Get-PhysicalDisk | Select-Object FriendlyName, MediaType, BusType, Size
  foreach ($d in $pds) {
    $disks += [pscustomobject]@{ model=$d.FriendlyName; media=$d.MediaType; bus=$d.BusType; size=[int64]$d.Size }
  }
} catch {
  $dds = Get-CimInstance Win32_DiskDrive | Select-Object Model, MediaType, Size
  foreach ($d in $dds) {
    $disks += [pscustomobject]@{ model=$d.Model; media=$d.MediaType; bus=''; size=[int64]$d.Size }
  }
}
[pscustomobject]@{
  cpu=$cpu;
  gpus=$gpus;
  ram=[int64]$ram;
  os=$os;
  display=[pscustomobject]@{
    w=$w;
    h=$h;
    hz=$hz
  };
  disks=$disks
} | ConvertTo-Json -Compress -Depth 6
"""
    data = _powershell_json(ps, timeout_s=7.5) or {}
    cpu = (data.get("cpu") or "").strip() if isinstance(data.get("cpu"), str) else ""
    gpus = data.get("gpus") if isinstance(data.get("gpus"), list) else []
    gpu_primary = ""
    for g in gpus:
        if isinstance(g, str) and g.strip():
            gpu_primary = g.strip()
            break
    total_ram = data.get("ram") if isinstance(data.get("ram"), int) else None
    os_caption = (data.get("os") or "").strip() if isinstance(data.get("os"), str) else ""
    display = data.get("display") if isinstance(data.get("display"), dict) else {}
    w = display.get("w") if isinstance(display.get("w"), int) else None
    h = display.get("h") if isinstance(display.get("h"), int) else None
    hz = display.get("hz") if isinstance(display.get("hz"), int) else None
    disks = data.get("disks") if isinstance(data.get("disks"), list) else []
    disks_typed: list[dict[str, Any]] = [d for d in disks if isinstance(d, dict)]
    best_size = None
    for d in disks_typed:
        s = d.get("size")
        if isinstance(s, int) and s > 0:
            if best_size is None or s > best_size:
                best_size = s

    resolved_so = "Otro"
    so_l = os_caption.lower()
    if "windows 11" in so_l:
        resolved_so = "Windows 11"
    elif "windows 10" in so_l:
        resolved_so = "Windows 10"
    elif "ubuntu" in so_l:
        resolved_so = "Linux (Ubuntu)"
    elif "arch" in so_l:
        resolved_so = "Linux (Arch)"

    cpu_choice, cpu_other = _map_cpu_to_choice(cpu)
    gpu_choice, gpu_other = _map_gpu_to_choice(gpu_primary)

    result = {
        "ok": True,
        "detected": {
            "so": resolved_so,
            "so_otro": os_caption if resolved_so == "Otro" else "",
            "cpu": cpu_choice,
            "cpu_otro": cpu_other,
            "gpu": gpu_choice,
            "gpu_otro": gpu_other,
            "ram": _ram_choice(total_ram),
            "ram_otro": "",
            "almacenamiento_tipo": _storage_type_from_disks(disks_typed),
            "almacenamiento_tipo_otro": "",
            "almacenamiento_capacidad": _storage_capacity_choice(best_size),
            "almacenamiento_capacidad_otro": "",
            "resolucion": _resolution_choice(w, h),
            "resolucion_otro": "",
            "hz": _hz_choice(hz),
            "hz_otro": "",
        },
    }
    result["hardware"] = _hw_scan_summary(cpu, gpus, total_ram, os_caption, w, h, hz, disks_typed)

    try:
        session["hw_scan_summary"] = dict(result["hardware"])
    except Exception:
        pass

    apply_now = bool(payload.get("apply"))
    if apply_now:
        team: dict[str, str] = dict(result["detected"])
        uso = str(payload.get("uso") or "").strip()
        if uso not in OPTIONS.get("uso", []):
            uso = "Mixto"
        psu = str(payload.get("psu") or "").strip()
        if psu not in OPTIONS.get("psu", []):
            psu = "Otro"
        team["uso"] = uso
        team["psu"] = psu
        for k in ["so_otro", "cpu_otro", "gpu_otro", "ram_otro", "almacenamiento_tipo_otro", "almacenamiento_capacidad_otro", "resolucion_otro", "hz_otro"]:
            team.pop(k, None)
        session["team"] = team
        try:
            _db_insert_team(team, source="hw_scan")
        except Exception:
            pass
        result["applied_team"] = team
        try:
            result["diagnosis"] = _compute_diagnosis(team)
        except Exception:
            result["diagnosis"] = None
        result["redirect_url"] = url_for("diagnostico")
    return jsonify(result)


@app.get("/diagnostico")
def diagnostico():
    team = session.get("team")
    if not team:
        return redirect(url_for("registro"))
    if not isinstance(session.get("hw_scan_nonce"), str) or not session.get("hw_scan_nonce"):
        session["hw_scan_nonce"] = secrets.token_urlsafe(24)
    diagnosis = _compute_diagnosis(team)
    hw_scan = session.get("hw_scan_summary") if isinstance(session.get("hw_scan_summary"), dict) else None
    guides = []
    for rec in diagnosis.get("recommendations", []):
        guides.append({"componente": rec.get("componente", ""), "steps": _build_guide_steps(rec)})
    return render_template(
        "diagnostico.html",
        team=team,
        diagnosis=diagnosis,
        guides=guides,
        hw_scan=hw_scan,
        hw_scan_nonce=session["hw_scan_nonce"],
    )


@app.get("/chat")
def chat():
    team = session.get("team")
    diagnosis = _compute_diagnosis(team) if team else None
    profile = session.get("chat_profile")
    ctx = session.get("chat_ctx") if isinstance(session.get("chat_ctx"), dict) else {}
    focus = ctx.get("focus") if isinstance(ctx, dict) and isinstance(ctx.get("focus"), str) else None
    actions = _chat_actions("intro", team, diagnosis, profile, focus)
    return render_template(
        "chat.html",
        team=team,
        diagnosis=diagnosis,
        chat_intro=_chat_intro(team, diagnosis, profile),
        chat_actions=actions,
    )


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

    if any(w in (message or "").lower() for w in ["salir", "adios", "adiós", "bye", "quit"]):
        ts = datetime.now(timezone.utc).isoformat()
        sc.historial.append(Mensaje("usuario", message, ts))
        session_ctx["estado_sesion"] = "terminado"
        session["chat_ctx"] = session_ctx
        answer = "¡Hasta luego! Fue un placer ayudar."
        sc.historial.append(Mensaje("bot", answer, datetime.now(timezone.utc).isoformat()))
        _save_history(sc)
        actions = [{"id": "reset_chat", "label": _t_lang(_current_lang(), "action_reset_chat"), "type": "postback"}]
        ctx_payload = _chat_context_payload(team, diagnosis, profile, session_ctx.get("focus"), "goodbye")
        _chat_log_write(message, answer)
        return jsonify({"sesionId": sc.sesionId, "respuestaBot": answer, "answer": answer, "answers": _split_response(answer), "actions": actions, "context": ctx_payload, "mcp": {"version": 1, "context": ctx_payload, "actions": actions}})

    if action_id:
        if action_id.lower() == "reset_chat":
            session.pop("chat_history", None)
            session.pop("chat_profile", None)
            session.pop("chat_ctx", None)
            answer = _chat_answer("reset", team, diagnosis, [], None)
            focus = None
            intent = "reset"
            actions = _chat_actions(intent, team, diagnosis, None, focus)
            ctx_payload = _chat_context_payload(team, diagnosis, None, focus, intent)
            return jsonify({"sesionId": sc.sesionId, "respuestaBot": answer, "answer": answer, "answers": _split_response(answer), "actions": actions, "context": ctx_payload, "mcp": {"version": 1, "context": ctx_payload, "actions": actions}})

        mapped = _chat_action_message(action_id)
        if mapped:
            message = mapped

    if any(w in (message or "").lower() for w in ["reset", "reiniciar", "borrar chat", "limpiar chat", "clear"]):
        session.pop("chat_history", None)
        session.pop("chat_profile", None)
        session.pop("chat_ctx", None)
        answer = _chat_answer(message, team, diagnosis, [], None)
        focus = None
        intent = "reset"
        actions = _chat_actions(intent, team, diagnosis, None, focus)
        ctx_payload = _chat_context_payload(team, diagnosis, None, focus, intent)
        return jsonify({"sesionId": sc.sesionId, "respuestaBot": answer, "answer": answer, "answers": _split_response(answer), "actions": actions, "context": ctx_payload, "mcp": {"version": 1, "context": ctx_payload, "actions": actions}})

    if incoming_ctx:
        if isinstance(incoming_ctx.get("focus"), str) and incoming_ctx.get("focus").strip():
            session_ctx["focus"] = incoming_ctx.get("focus").strip()[:40]
        if isinstance(incoming_ctx.get("estado_sesion"), str) and incoming_ctx.get("estado_sesion").strip():
            session_ctx["estado_sesion"] = incoming_ctx.get("estado_sesion").strip()[:24]
        fm_val = incoming_ctx.get("fast_mode")
        if isinstance(fm_val, bool):
            session_ctx["fast_mode"] = fm_val
        elif isinstance(fm_val, str) and fm_val.strip():
            fm_norm = fm_val.strip().lower()
            if fm_norm in ["1", "true", "yes", "on"]:
                session_ctx["fast_mode"] = True
            elif fm_norm in ["0", "false", "no", "off"]:
                session_ctx["fast_mode"] = False
        inc_vars = None
        if isinstance(incoming_ctx.get("variables"), dict):
            inc_vars = incoming_ctx.get("variables")
        elif isinstance(incoming_ctx.get("userContext"), dict):
            inc_vars = incoming_ctx.get("userContext")
        if isinstance(inc_vars, dict):
            base_vars = session_ctx.get("variables") if isinstance(session_ctx.get("variables"), dict) else {}
            merged: dict[str, str] = {}
            for k, v in {**base_vars, **inc_vars}.items():
                if isinstance(k, str) and isinstance(v, str):
                    ks = k.strip()[:48]
                    vs = v.strip()[:160]
                    if ks and vs:
                        merged[ks] = vs
            session_ctx["variables"] = merged
        session["chat_ctx"] = session_ctx

    ts_u = datetime.now(timezone.utc).isoformat()
    sc.historial.append(Mensaje("usuario", message, ts_u))
    history_dict = _historial_to_dicts(sc.historial)
    profile = _merge_profile(profile, _extract_profile_updates(message))
    session["chat_profile"] = profile
    aux_intent, aux_entities = _aux_intent_and_entities(message)
    kb_text = _aux_consultar_kb(aux_intent, aux_entities, team, diagnosis)
    use_fast = _fast_mode_enabled()
    if use_fast:
        answer = _chat_answer(message, team, diagnosis, history_dict, profile) or _aux_generate_response_llm(message, history_dict, kb_text) or _llm_chat_answer(message, team, diagnosis, history_dict, profile) or _ollama_chat_answer(message, team, diagnosis, history_dict, profile)
    else:
        answer = _aux_generate_response_llm(message, history_dict, kb_text) or _llm_chat_answer(message, team, diagnosis, history_dict, profile) or _ollama_chat_answer(message, team, diagnosis, history_dict, profile) or _chat_answer(message, team, diagnosis, history_dict, profile)
    answer = _structured_fallback(answer)
    if _fact_check_enabled() and not _aux_fact_check(answer):
        answer = _structured_fallback(("Según la información disponible, " + (kb_text or "").strip()).strip() + "\n" + "Si necesitas más detalle, por favor indícame.")
    sc.historial.append(Mensaje("bot", answer, datetime.now(timezone.utc).isoformat()))
    _save_history(sc)
    answers = _split_response(answer)
    intent = _chat_intent(message)
    focus = _chat_focus_from_text((message or "").lower()) or _last_user_focus(history_dict) or ""
    if focus:
        session_ctx["focus"] = focus
    session_ctx["intent"] = intent
    session_ctx["estado_sesion"] = session_ctx.get("estado_sesion") if isinstance(session_ctx.get("estado_sesion"), str) and session_ctx.get("estado_sesion").strip() else "activo"
    session_ctx["variables"] = _aux_merge_session_vars(session_ctx, aux_entities)
    session_ctx["ultimo_intento"] = aux_intent
    session["chat_ctx"] = session_ctx
    actions = _chat_actions(intent, team, diagnosis, profile, session_ctx.get("focus"))
    ctx_payload = _chat_context_payload(team, diagnosis, profile, session_ctx.get("focus"), intent)
    _chat_log_write(message, answer)
    return jsonify(
        {
            "sesionId": sc.sesionId,
            "respuestaBot": answer,
            "answer": answer,
            "answers": answers,
            "actions": actions,
            "context": ctx_payload,
            "mcp": {"version": 1, "context": ctx_payload, "actions": actions},
        }
    )


@app.get("/@vite/client")
def vite_client():
    return (
        """
(() => {
  const el = document.documentElement;
  if (!el) return;
  const name = (el.nodeName || "").toLowerCase();
  const ns = el.namespaceURI || "";
  if (name === "svg" || ns.includes("svg")) return;
})();
""".lstrip(),
        200,
        {"Content-Type": "application/javascript; charset=utf-8", "Cache-Control": "no-store"},
    )

@app.get("/health")
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=True)

