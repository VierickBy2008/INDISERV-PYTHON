import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  Play,
  Eye,
  EyeOff,
  KeyRound,
  ShieldCheck,
  ArrowLeft,
  Minus,
  Square,
  X,
  Laptop,
  Check,
  Loader2,
} from "lucide-react";
import { callApi, subscribeEvent } from "../lib/bridge";
import { onTitlebarDoubleClick, onTitlebarMouseDown, WindowResizeHandles } from "../lib/windowChrome";
import { Badge, Button, OrbitalLoader } from "./Primitives";
import { useI18n } from "../i18n/context";
import LanguageSelector from "../i18n/LanguageSelector";

function GoogleIcon() {
  return (
    <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24">
      <path fill="#4285F4" d="M23.745 12.27c0-.79-.07-1.54-.19-2.27h-11.3v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z" />
      <path fill="#34A853" d="M12.255 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96h-3.98v3.09C3.515 21.3 7.565 24 12.255 24z" />
      <path fill="#FBBC05" d="M5.525 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62h-3.98a11.86 11.86 0 000 10.76l3.98-3.09z" />
      <path fill="#EA4335" d="M12.255 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C18.205 1.19 15.495 0 12.255 0c-4.69 0-8.74 2.7-10.71 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z" />
    </svg>
  );
}

function GitHubIcon() {
  return (
    <svg className="w-4 h-4 shrink-0 fill-current" viewBox="0 0 24 24">
      <path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.57.1.78-.25.78-.55v-1.93c-3.2.7-3.87-1.54-3.87-1.54-.52-1.33-1.28-1.69-1.28-1.69-1.04-.71.08-.7.08-.7 1.15.08 1.76 1.18 1.76 1.18 1.03 1.76 2.7 1.25 3.36.96.1-.75.4-1.25.73-1.54-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.29 1.18-3.09-.12-.29-.51-1.46.11-3.05 0 0 .97-.31 3.16 1.18a10.94 10.94 0 015.76 0c2.19-1.49 3.16-1.18 3.16-1.18.62 1.59.23 2.76.11 3.05.74.8 1.18 1.83 1.18 3.09 0 4.42-2.69 5.39-5.26 5.68.42.36.79 1.07.79 2.15v3.19c0 .31.21.66.79.55A11.51 11.51 0 0023.5 12C23.5 5.65 18.35.5 12 .5z" />
    </svg>
  );
}

export default function AuthPortal({
  boot,
  checkingSession,
  onAuthenticated,
  onOpenLegal,
  pushToast,
}) {
  const { t } = useI18n();
  const [mode, setMode] = useState("login"); // login | register | recover | otp
  const [dni, setDni] = useState("");
  const [nickname, setNickname] = useState("");
  const [correo, setCorreo] = useState("");
  const [password, setPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [showPass, setShowPass] = useState(false);
  const [acceptPolicy, setAcceptPolicy] = useState(false);
  const [busy, setBusy] = useState(false);
  const [oauthWaiting, setOauthWaiting] = useState(false);
  const [error, setError] = useState("");
  const [otpCtx, setOtpCtx] = useState(null); // { flow, challenge_id, masked_email, expLeft, resendLeft }
  const [otpCode, setOtpCode] = useState("");

  useEffect(() => {
    return subscribeEvent("oauth_done", (res) => {
      setOauthWaiting(false);
      setBusy(false);
      if (res?.ok && res?.user) {
        onAuthenticated(res.user, res.active_theme);
      } else if (res?.error || res?.error_conexion) {
        setError(res.error || res.error_conexion);
      }
    });
  }, [onAuthenticated]);

  useEffect(() => {
    if (mode !== "otp" || !otpCtx) return;
    const t = setInterval(() => {
      setOtpCtx((prev) =>
        prev
          ? {
              ...prev,
              expLeft: Math.max(0, prev.expLeft - 1),
              resendLeft: Math.max(0, prev.resendLeft - 1),
            }
          : prev
      );
    }, 1000);
    return () => clearInterval(t);
  }, [mode, otpCtx?.challenge_id]);

  const themeMeta = boot?.themes_meta?.[boot?.active_theme || "windows"] || {
    display_name: "Windows 11 · Fluent",
  };

  async function handleLogin(e) {
    e?.preventDefault();
    setError("");
    if (!dni.trim() || !correo.trim() || !password) {
      setError("Completa DNI, correo corporativo y contraseña.");
      return;
    }
    setBusy(true);
    const res = await callApi("auth_login", dni.trim(), correo.trim(), password);
    setBusy(false);
    if (res?.ok && res?.user) {
      onAuthenticated(res.user, res.active_theme);
    } else if (res?.challenge_id) {
      setOtpCtx({
        flow: "login",
        challenge_id: res.challenge_id,
        masked_email: res.masked_email || correo,
        expLeft: Number(res.expires_in_sec || 600),
        resendLeft: Number(res.resend_cooldown_sec || 60),
      });
      setOtpCode("");
      setMode("otp");
    } else {
      setError(res?.error || res?.error_conexion || "Credenciales inválidas.");
    }
  }

  async function handleRegister(e) {
    e?.preventDefault();
    setError("");
    if (!acceptPolicy) {
      setError("Debes aceptar la Política de Privacidad v2.0 antes de registrarte.");
      return;
    }
    if (!dni.trim() || !nickname.trim() || !correo.trim() || !password) {
      setError("Completa todos los campos del registro.");
      return;
    }
    setBusy(true);
    const res = await callApi("auth_register", dni.trim(), nickname.trim(), correo.trim(), password);
    setBusy(false);
    if (res?.challenge_id) {
      setOtpCtx({
        flow: "register",
        challenge_id: res.challenge_id,
        masked_email: res.masked_email || correo,
        expLeft: Number(res.expires_in_sec || 600),
        resendLeft: Number(res.resend_cooldown_sec || 60),
      });
      setOtpCode("");
      setMode("otp");
    } else {
      setError(res?.error || res?.error_conexion || "No se pudo iniciar el registro.");
    }
  }

  async function handleRecover(e) {
    e?.preventDefault();
    setError("");
    if (!dni.trim() || !correo.trim()) {
      setError("Ingresa tu DNI y correo registrado.");
      return;
    }
    setBusy(true);
    const res = await callApi("auth_recover_password", dni.trim(), correo.trim());
    setBusy(false);
    if (res?.challenge_id) {
      setOtpCtx({
        flow: "recover",
        challenge_id: res.challenge_id,
        masked_email: res.masked_email || correo,
        expLeft: Number(res.expires_in_sec || 600),
        resendLeft: Number(res.resend_cooldown_sec || 60),
      });
      setOtpCode("");
      setNewPassword("");
      setMode("otp");
    } else {
      setError(res?.error || res?.error_conexion || "No se pudo enviar el código OTP.");
    }
  }

  async function handleVerifyOtp(e) {
    e?.preventDefault();
    if (!otpCtx) return;
    setError("");
    if (otpCode.trim().length < 6) {
      setError("Ingresa el código OTP de 6 dígitos enviado a tu correo.");
      return;
    }
    setBusy(true);
    let res;
    if (otpCtx.flow === "login") {
      res = await callApi("auth_verify_login_otp", otpCtx.challenge_id, otpCode.trim());
    } else if (otpCtx.flow === "register") {
      res = await callApi("auth_verify_register_otp", otpCtx.challenge_id, otpCode.trim());
    } else {
      if (newPassword.length < 8) {
        setBusy(false);
        setError("La nueva contraseña debe tener al menos 8 caracteres.");
        return;
      }
      res = await callApi(
        "auth_verify_recover_password",
        dni.trim(),
        otpCtx.challenge_id,
        otpCode.trim(),
        newPassword
      );
    }
    setBusy(false);
    if (res?.ok && res?.user) {
      onAuthenticated(res.user, res.active_theme);
    } else if (res?.ok && otpCtx.flow === "recover") {
      pushToast("Contraseña actualizada. Inicia sesión con tu nueva clave.", "ok");
      setMode("login");
      setPassword("");
    } else {
      setError(res?.error || res?.error_conexion || "Código incorrecto o expirado.");
    }
  }

  async function handleOAuth(provider) {
    setError("");
    if (mode === "register" && !acceptPolicy) {
      setError("Acepta la Política de Privacidad antes de continuar con OAuth.");
      return;
    }
    setOauthWaiting(true);
    setBusy(true);
    const res = await callApi("auth_oauth_start", provider, dni.trim(), mode);
    if (!res?.ok) {
      setOauthWaiting(false);
      setBusy(false);
      setError(res?.error || "No se pudo abrir el flujo OAuth.");
    }
  }

  async function cancelOAuth() {
    await callApi("auth_oauth_cancel");
    setOauthWaiting(false);
    setBusy(false);
  }

  const mm = otpCtx ? String(Math.floor(otpCtx.expLeft / 60)).padStart(2, "0") : "00";
  const ss = otpCtx ? String(otpCtx.expLeft % 60).padStart(2, "0") : "00";

  return (
    <div className="relative h-full w-full flex flex-col overflow-hidden bg-[var(--bg)]">
      <WindowResizeHandles />
      {/* Fondo cityscape con overlay limpio */}
      <img
        src="./fondo.jpg"
        alt=""
        className="absolute inset-0 w-full h-full object-cover opacity-55 scale-[1.01] pointer-events-none"
      />
      <div className="absolute inset-0 bg-gradient-to-b from-[#070a0f]/75 via-[#090d14]/65 to-[#06090e]/85 pointer-events-none" />

      {/* Barra superior frameless con Aero Snap nativo + doble clic para maximizar */}
      <div
        onMouseDown={onTitlebarMouseDown}
        onDoubleClick={onTitlebarDoubleClick}
        className="relative z-20 h-10 px-4 flex items-center justify-between select-none"
      >
        <div className="flex items-center gap-2 text-[12px] font-semibold text-white/85">
          <Laptop className="w-4 h-4 text-[var(--accent)]" />
          <span>IndiServ Analytica</span>
          <Badge tone="info" className="ml-1">{themeMeta.display_name}</Badge>
        </div>
        <div className="flex items-center gap-1 no-drag">
          <LanguageSelector compact />
          <button
            onClick={() => callApi("window_minimize")}
            className="w-8 h-7 rounded hover:bg-white/10 flex items-center justify-center text-white/75 hover:text-white cursor-pointer"
            title={t("header.minimize")}
          >
            <Minus className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => callApi("window_toggle_maximize")}
            className="w-8 h-7 rounded hover:bg-white/10 flex items-center justify-center text-white/75 hover:text-white cursor-pointer"
            title={t("header.maximize")}
          >
            <Square className="w-3 h-3" />
          </button>
          <button
            onClick={() => callApi("window_close")}
            className="w-8 h-7 rounded hover:bg-red-500/80 flex items-center justify-center text-white/75 hover:text-white cursor-pointer"
            title={t("header.closeWindow")}
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Contenido central */}
      <div className="relative z-10 flex-1 flex items-center justify-center p-6 overflow-y-auto">
        {checkingSession ? (
          <motion.div
            key="checking"
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.16, ease: [0.23, 1, 0.32, 1] }}
            className="w-full max-w-[420px] rounded-2xl bg-[var(--card)] border border-[var(--border-strong)] p-7 shadow-2xl flex flex-col items-center text-center"
            style={{ backgroundColor: "color-mix(in srgb, var(--card) 94%, transparent)", backdropFilter: "blur(14px)" }}
          >
            <OrbitalLoader size={74} />
            <h2 className="text-[16px] font-semibold text-[var(--text)] mt-4">
              {t("auth.verifyingSession")}
            </h2>
            <p className="text-[12px] text-[var(--text-sec)] mt-1">
              Validando token y huella de dispositivo en Supabase…
            </p>
            <div className="w-full h-1.5 rounded-full bg-[var(--surface)] overflow-hidden mt-5">
              <div className="topbar-activity-runner" />
            </div>
          </motion.div>
        ) : (
          <motion.div
            key={mode}
            initial={{ opacity: 0, y: 8, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.16, ease: [0.23, 1, 0.32, 1] }}
            className="w-full max-w-[445px] rounded-2xl bg-[var(--card)] border border-[var(--border-strong)] shadow-2xl overflow-hidden"
            style={{ backgroundColor: "color-mix(in srgb, var(--card) 95%, transparent)", backdropFilter: "blur(14px)" }}
          >
              {/* Encabezado de tarjeta */}
              <div className="px-6 pt-5 pb-4 bg-[var(--header)] border-b border-[var(--border)]">
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[11px] font-bold tracking-wider text-[var(--accent)]">
                    INDISERV ANALYTICA
                  </span>
                  <Badge tone="info">{themeMeta.display_name}</Badge>
                </div>
                <h1 className="text-[18px] font-bold text-[var(--text)] tracking-tight">
                  {mode === "login" && "Portal de Seguridad Técnica"}
                  {mode === "register" && "Registro de Nuevo Operador"}
                  {mode === "recover" && "Recuperar Acceso por OTP"}
                  {mode === "otp" && "Verificación en Dos Pasos (OTP)"}
                </h1>
                <p className="text-[12px] text-[var(--text-sec)] mt-0.5">
                  {mode === "login" && "Autenticación de operador para telemetría y diagnóstico experto."}
                  {mode === "register" && "Crea tu perfil verificado con protección ARCO y nube privada."}
                  {mode === "recover" && "Enviaremos un código temporal de 6 dígitos a tu correo registrado."}
                  {mode === "otp" && `Código enviado a ${otpCtx?.masked_email || correo}`}
                </p>
              </div>

              {/* Formularios */}
              <div className="p-6">
                {mode === "login" && (
                  <form onSubmit={handleLogin} className="space-y-3">
                    <div>
                      <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">
                        DNI del operador
                      </label>
                      <input
                        value={dni}
                        onChange={(e) => setDni(e.target.value)}
                        placeholder="Ej. 75509123"
                        className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] placeholder:text-[var(--text-dim)] focus:outline-none focus:border-[var(--accent)]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">
                        Correo corporativo / institucional
                      </label>
                      <input
                        type="email"
                        value={correo}
                        onChange={(e) => setCorreo(e.target.value)}
                        placeholder="operador@indiserv.pe"
                        className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] placeholder:text-[var(--text-dim)] focus:outline-none focus:border-[var(--accent)]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">
                        Contraseña de acceso
                      </label>
                      <div className="flex gap-2">
                        <input
                          type={showPass ? "text" : "password"}
                          value={password}
                          onChange={(e) => setPassword(e.target.value)}
                          placeholder="••••••••"
                          className="flex-1 h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] placeholder:text-[var(--text-dim)] focus:outline-none focus:border-[var(--accent)]"
                        />
                        <Button
                          type="button"
                          variant="surface"
                          size="md"
                          onClick={() => setShowPass((v) => !v)}
                        >
                          {showPass ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                        </Button>
                      </div>
                    </div>

                    {error && (
                      <div className="text-[12px] text-[var(--err)] bg-[var(--err-soft)] border border-[var(--err)]/30 rounded-lg px-3 py-2">
                        {error}
                      </div>
                    )}

                    <Button type="submit" variant="primary" size="lg" className="w-full" disabled={busy}>
                      {busy && !oauthWaiting ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <Play className="w-3.5 h-3.5" />
                      )}
                      {t("auth.loginBtn")}
                    </Button>

                    <div className="flex items-center gap-3 py-1">
                      <div className="flex-1 h-px bg-[var(--border)]" />
                      <span className="text-[11px] text-[var(--text-dim)]">o ingresa tu DNI y continúa con</span>
                      <div className="flex-1 h-px bg-[var(--border)]" />
                    </div>

                    {oauthWaiting ? (
                      <div className="space-y-2">
                        <div className="flex items-center justify-center gap-2 text-[12px] text-[var(--accent)] py-1.5">
                          <Loader2 className="w-4 h-4 animate-spin" />
                          Esperando confirmación en tu navegador…
                        </div>
                        <Button type="button" variant="danger" size="md" className="w-full" onClick={cancelOAuth}>
                          Cancelar espera en navegador
                        </Button>
                      </div>
                    ) : (
                      <div className="grid grid-cols-2 gap-2">
                        <Button type="button" variant="surface" size="md" onClick={() => handleOAuth("google")} disabled={busy}>
                          <GoogleIcon /> {t("auth.googleBtn")}
                        </Button>
                        <Button type="button" variant="surface" size="md" onClick={() => handleOAuth("github")} disabled={busy}>
                          <GitHubIcon /> {t("auth.githubBtn")}
                        </Button>
                      </div>
                    )}

                    <div className="pt-1 flex items-center justify-between text-[12px]">
                      <button
                        type="button"
                        onClick={() => { setError(""); setMode("register"); }}
                        className="text-[var(--accent)] hover:underline cursor-pointer"
                      >
                        {t("auth.registerTab")}
                      </button>
                      <button
                        type="button"
                        onClick={() => { setError(""); setMode("recover"); }}
                        className="text-[var(--text-sec)] hover:text-[var(--text)] inline-flex items-center gap-1 cursor-pointer"
                      >
                        <KeyRound className="w-3 h-3" /> {t("auth.recoverTab")}
                      </button>
                    </div>
                  </form>
                )}

                {mode === "register" && (
                  <form onSubmit={handleRegister} className="space-y-3">
                    <div className="grid grid-cols-2 gap-2.5">
                      <div>
                        <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">DNI</label>
                        <input
                          value={dni}
                          onChange={(e) => setDni(e.target.value)}
                          placeholder="8 dígitos"
                          className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">Alias / Nickname</label>
                        <input
                          value={nickname}
                          onChange={(e) => setNickname(e.target.value)}
                          placeholder="Ej. TechPro"
                          className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
                        />
                      </div>
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">Correo electrónico</label>
                      <input
                        type="email"
                        value={correo}
                        onChange={(e) => setCorreo(e.target.value)}
                        placeholder="operador@indiserv.pe"
                        className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">Contraseña (mín. 8 caracteres)</label>
                      <input
                        type="password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="••••••••"
                        className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
                      />
                    </div>

                    <label className="flex items-start gap-2 text-[11.5px] text-[var(--text-sec)] cursor-pointer pt-1">
                      <input
                        type="checkbox"
                        checked={acceptPolicy}
                        onChange={(e) => setAcceptPolicy(e.target.checked)}
                        className="mt-0.5 accent-[var(--accent)]"
                      />
                      <span>
                        Acepto la{" "}
                        <button
                          type="button"
                          onClick={onOpenLegal}
                          className="text-[var(--accent)] hover:underline cursor-pointer"
                        >
                          Política de Privacidad ({boot?.legal_version || "v2.0"})
                        </button>
                      </span>
                    </label>

                    {error && (
                      <div className="text-[12px] text-[var(--err)] bg-[var(--err-soft)] border border-[var(--err)]/30 rounded-lg px-3 py-2">
                        {error}
                      </div>
                    )}

                    <Button type="submit" variant="primary" size="lg" className="w-full" disabled={busy}>
                      {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <ShieldCheck className="w-4 h-4" />}
                      Enviar código OTP de registro
                    </Button>

                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="w-full"
                      onClick={() => { setError(""); setMode("login"); }}
                    >
                      <ArrowLeft className="w-3.5 h-3.5" /> Volver al inicio de sesión
                    </Button>
                  </form>
                )}

                {mode === "recover" && (
                  <form onSubmit={handleRecover} className="space-y-3">
                    <div>
                      <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">DNI registrado</label>
                      <input
                        value={dni}
                        onChange={(e) => setDni(e.target.value)}
                        placeholder="Ej. 75509123"
                        className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">Correo electrónico</label>
                      <input
                        type="email"
                        value={correo}
                        onChange={(e) => setCorreo(e.target.value)}
                        placeholder="operador@indiserv.pe"
                        className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
                      />
                    </div>
                    {error && (
                      <div className="text-[12px] text-[var(--err)] bg-[var(--err-soft)] border border-[var(--err)]/30 rounded-lg px-3 py-2">
                        {error}
                      </div>
                    )}
                    <Button type="submit" variant="accent" size="lg" className="w-full" disabled={busy}>
                      {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <KeyRound className="w-4 h-4" />}
                      Enviar código de recuperación
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="w-full"
                      onClick={() => { setError(""); setMode("login"); }}
                    >
                      <ArrowLeft className="w-3.5 h-3.5" /> Volver al inicio de sesión
                    </Button>
                  </form>
                )}

                {mode === "otp" && (
                  <form onSubmit={handleVerifyOtp} className="space-y-3">
                    <div>
                      <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">
                        Código de verificación (6 dígitos)
                      </label>
                      <input
                        value={otpCode}
                        onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                        placeholder="000000"
                        className="w-full h-11 px-4 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] font-mono-tabular text-center text-[20px] tracking-[0.4em] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
                      />
                    </div>
                    {otpCtx?.flow === "recover" && (
                      <div>
                        <label className="block text-[11px] font-semibold text-[var(--text-dim)] mb-1">
                          Nueva contraseña
                        </label>
                        <input
                          type="password"
                          value={newPassword}
                          onChange={(e) => setNewPassword(e.target.value)}
                          placeholder="Mínimo 8 caracteres"
                          className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
                        />
                      </div>
                    )}
                    <div className="text-[11.5px] text-[var(--text-dim)] text-center font-mono-tabular">
                      {otpCtx?.expLeft > 0 ? `Expira en ${mm}:${ss} · Máx. 5 intentos` : "Código expirado."}
                    </div>
                    {error && (
                      <div className="text-[12px] text-[var(--err)] bg-[var(--err-soft)] border border-[var(--err)]/30 rounded-lg px-3 py-2">
                        {error}
                      </div>
                    )}
                    <Button type="submit" variant="primary" size="lg" className="w-full" disabled={busy}>
                      {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
                      Verificar y continuar
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="w-full"
                      onClick={() => { setError(""); setMode("login"); }}
                    >
                      <ArrowLeft className="w-3.5 h-3.5" /> Cancelar y volver al Login
                    </Button>
                  </form>
                )}
              </div>
            </motion.div>
          )}
      </div>
    </div>
  );
}
