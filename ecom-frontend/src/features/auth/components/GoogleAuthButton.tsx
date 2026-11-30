import { useEffect, useRef, useState } from "react";
import { authService } from "../../../lib/api";

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (options: {
            client_id: string;
            callback: (response: { credential?: string }) => void;
          }) => void;
          renderButton: (
            element: HTMLElement,
            options: Record<string, unknown>,
          ) => void;
        };
      };
    };
  }
}

const GSI_SCRIPT_SRC = "https://accounts.google.com/gsi/client";
let gsiScriptPromise: Promise<void> | null = null;

function loadGoogleIdentityScript(): Promise<void> {
  if (typeof window === "undefined") return Promise.resolve();
  if (window.google?.accounts?.id) return Promise.resolve();
  if (gsiScriptPromise) return gsiScriptPromise;

  gsiScriptPromise = new Promise<void>((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>(
      `script[src="${GSI_SCRIPT_SRC}"]`,
    );
    if (existing) {
      existing.addEventListener("load", () => resolve(), { once: true });
      existing.addEventListener("error", () => reject(new Error("Failed to load Google script")), { once: true });
      return;
    }
    const script = document.createElement("script");
    script.src = GSI_SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => {
      gsiScriptPromise = null;
      reject(new Error("Failed to load Google Identity Services"));
    };
    document.head.appendChild(script);
  });

  return gsiScriptPromise;
}

type Props = {
  onCredential: (credential: string) => void | Promise<void>;
  disabled?: boolean;
  text?: "signin_with" | "signup_with" | "continue_with";
};

export function GoogleAuthButton({
  onCredential,
  disabled = false,
  text = "continue_with",
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const callbackRef = useRef(onCredential);
  callbackRef.current = onCredential;

  const envClientId =
    (import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined)?.trim() || "";
  const [clientId, setClientId] = useState<string>(envClientId);
  const [status, setStatus] = useState<"loading" | "ready" | "unconfigured" | "error">(
    envClientId ? "loading" : "loading",
  );

  useEffect(() => {
    if (envClientId) {
      setClientId(envClientId);
      return;
    }
    let active = true;
    authService
      .getAuthProviders()
      .then((res) => {
        if (!active) return;
        const resolved = res.google_enabled && res.google_client_id ? res.google_client_id : "";
        setClientId(resolved);
        if (!resolved) setStatus("unconfigured");
      })
      .catch(() => {
        if (active) setStatus("unconfigured");
      });
    return () => {
      active = false;
    };
  }, [envClientId]);

  useEffect(() => {
    if (!clientId) return;
    let active = true;
    setStatus("loading");
    loadGoogleIdentityScript()
      .then(() => {
        if (!active || !containerRef.current || !window.google?.accounts?.id) return;
        window.google.accounts.id.initialize({
          client_id: clientId,
          callback: (response) => {
            if (response.credential) {
              void callbackRef.current(response.credential);
            }
          },
        });
        containerRef.current.innerHTML = "";
        window.google.accounts.id.renderButton(containerRef.current, {
          type: "standard",
          theme: "outline",
          size: "large",
          text,
          shape: "rectangular",
          width: Math.min(containerRef.current.clientWidth || 360, 400),
          locale: "vi",
        });
        setStatus("ready");
      })
      .catch(() => {
        if (active) setStatus("error");
      });
    return () => {
      active = false;
    };
  }, [clientId, text]);

  if (status === "unconfigured") {
    return (
      <button
        className="auth-google"
        type="button"
        disabled
        title="Cần cấu hình GOOGLE_CLIENT_ID trên máy chủ để bật đăng nhập Google"
      >
        <span className="auth-google-mark" aria-hidden="true">
          G
        </span>{" "}
        Google OAuth chưa cấu hình (GOOGLE_CLIENT_ID)
      </button>
    );
  }

  if (status === "error") {
    return (
      <button className="auth-google" type="button" disabled>
        <span className="auth-google-mark" aria-hidden="true">
          G
        </span>{" "}
        Không thể tải Google Sign-In
      </button>
    );
  }

  return (
    <div
      style={{
        display: "flex",
        justifyContent: "center",
        width: "100%",
        opacity: disabled ? 0.6 : 1,
        pointerEvents: disabled ? "none" : "auto",
      }}
    >
      <div ref={containerRef} style={{ width: "100%", minHeight: 44 }} />
    </div>
  );
}
