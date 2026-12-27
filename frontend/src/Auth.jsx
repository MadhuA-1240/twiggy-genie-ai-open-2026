
import { useState } from "react";
import { GoogleOAuthProvider, GoogleLogin } from "@react-oauth/google";
import Landing from "./Landing";
import "./Auth.css";

const API = "";

// Default profile values are sent quietly to keep compatibility
// with the existing backend. Users can personalise these later.
const DEFAULT_PROFILE = {
    city: "Bengaluru",
    address: "",
    diet: "veg",
    allergens: [],
    default_budget: 500
};

function AuthScreen({ onAuthSuccess }) {
    const [screen, setScreen] = useState("landing");
    const [mode, setMode] = useState("signup");

    const [form, setForm] = useState({
        name: "",
        email: "",
        password: ""
    });

    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [showPassword, setShowPassword] = useState(false);

    function update(field, value) {
        setForm(previous => ({
            ...previous,
            [field]: value
        }));
    }

    function openSignup() {
        setMode("signup");
        setError("");
        setShowPassword(false);
        setScreen("auth");
    }

    function openLogin() {
        setForm({
            name: "",
            email: "",
            password: ""
        });

        setMode("login");
        setError("");
        setShowPassword(false);
        setScreen("auth");
    }

    async function submit(event) {
        event.preventDefault();
        setError("");
        setLoading(true);

        try {
            const endpoint =
                mode === "signup"
                    ? "/api/auth/signup"
                    : "/api/auth/login";

            const payload =
                mode === "signup"
                    ? {
                        name: form.name.trim(),
                        email: form.email.trim(),
                        password: form.password,
                        ...DEFAULT_PROFILE
                    }
                    : {
                        email: form.email.trim(),
                        password: form.password
                    };

            const response = await fetch(`${API}${endpoint}`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : data.detail?.message ||
                        data.message ||
                        "Authentication failed."
                );
            }

            if (!data.token) {
                throw new Error(
                    "The server did not return an authentication token."
                );
            }

            onAuthSuccess(data.token);

        } catch (err) {
            const message = err.message || "Authentication failed.";

            if (
                mode === "signup" &&
                /already exists|already registered|email.*exists/i.test(message)
            ) {
                setMode("login");
                setError(
                    "This email already has an account. Please log in with your password."
                );
            } else {
                setError(message);
            }
        } finally {
            setLoading(false);
        }
    }

    async function finishGoogleSignIn(credential) {
        setError("");
        setLoading(true);

        try {
            // First try Google sign-in with the credential.
            let response = await fetch(`${API}/api/auth/google`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    credential
                })
            });

            let data = await response.json();

            // If the backend requires a city/profile, retry using defaults.
            if (
                response.status === 422 &&
                typeof data.detail === "string" &&
                data.detail.toLowerCase().includes("city")
            ) {
                response = await fetch(`${API}/api/auth/google`, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        credential,
                        ...DEFAULT_PROFILE
                    })
                });

                data = await response.json();
            }

            if (!response.ok) {
                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : data.detail?.message ||
                        "Google sign-in failed. Please try again."
                );
            }

            if (!data.token) {
                throw new Error(
                    "The server did not return an authentication token."
                );
            }

            onAuthSuccess(data.token);

        } catch (err) {
            setError(err.message || "Google sign-in failed.");
        } finally {
            setLoading(false);
        }
    }

    function handleGoogleSuccess(response) {
        if (!response.credential) {
            setError(
                "Google did not return a sign-in credential. Please try again."
            );
            return;
        }

        finishGoogleSignIn(response.credential);
    }

    if (screen === "landing") {
        return (
            <Landing
                onGetStarted={openSignup}
                onLogin={openLogin}
            />
        );
    }

    return (
        <GoogleOAuthProvider
            clientId={import.meta.env.VITE_GOOGLE_CLIENT_ID}
        >
            <main className="auth-page">
                <section className="auth-shell">

                    {/* LEFT BRANDING SECTION */}
                    <div className="auth-visual">
                        <div className="auth-logo">
                            <span className="auth-logo-icon">t</span>
                            <span>twiggy <b>genie</b></span>
                        </div>

                        <div className="auth-visual-content">
                            <span className="auth-kicker">
                                YOUR FOOD. YOUR WAY.
                            </span>

                            <h1>
                                Good food.<br />
                                Great moods.
                            </h1>

                            <p>
                                Discover delicious meals, order with your AI
                                companion and enjoy food that matches your
                                preferences.
                            </p>

                            <div className="auth-feature">
                                <span>✳</span>
                                <div>
                                    <strong>Meet your food genie</strong>
                                    <small>
                                        Smart recommendations, safer choices.
                                    </small>
                                </div>
                            </div>
                        </div>

                        <div className="auth-visual-footer">
                            FRESH CHOICES · SMARTER ORDERS
                        </div>
                    </div>

                    {/* RIGHT AUTHENTICATION SECTION */}
                    <div className="auth-form-side">
                        <div className="auth-form-container">

                            <button
                                type="button"
                                className="auth-back-button"
                                onClick={() => {
                                    setScreen("landing");
                                    setError("");
                                    window.scrollTo({
                                        top: 0,
                                        behavior: "smooth"
                                    });
                                }}
                            >
                                ← Back to home
                            </button>

                            <div className="auth-mobile-logo">
                                <span className="auth-logo-icon">t</span>
                                twiggy <b>genie</b>
                            </div>

                            <div className="auth-heading">
                                <span className="auth-kicker">
                                    {mode === "signup"
                                        ? "GET STARTED"
                                        : "WELCOME BACK"}
                                </span>

                                <h2>
                                    {mode === "signup"
                                        ? "Create your account"
                                        : "Good to see you again!"}
                                </h2>

                                <p>
                                    {mode === "signup"
                                        ? "A delicious experience is just one step away."
                                        : "Log in to continue your food journey."}
                                </p>
                            </div>

                            {/* GOOGLE SIGN-IN */}
                            <div className="google-signin">
                                <GoogleLogin
                                    onSuccess={handleGoogleSuccess}
                                    onError={() =>
                                        setError(
                                            "Google sign-in was unsuccessful. Please try again."
                                        )
                                    }
                                    text="continue_with"
                                    shape="pill"
                                    theme="outline"
                                    size="large"
                                    width="320"
                                />
                            </div>

                            <div className="auth-divider">
                                <span>OR CONTINUE WITH EMAIL</span>
                            </div>

                            {/* SIGNUP / LOGIN TABS */}
                            <div className="auth-tabs">
                                <button
                                    type="button"
                                    className={mode === "signup" ? "active" : ""}
                                    onClick={() => {
                                        setMode("signup");
                                        setError("");
                                        setShowPassword(false);
                                    }}
                                >
                                    Sign up
                                </button>

                                <button
                                    type="button"
                                    className={mode === "login" ? "active" : ""}
                                    onClick={() => {
                                        setMode("login");
                                        setError("");
                                        setShowPassword(false);
                                    }}
                                >
                                    Log in
                                </button>
                            </div>

                            {/* EMAIL AUTH FORM */}
                            <form
                                className="auth-form"
                                onSubmit={submit}
                            >

                                {mode === "signup" && (
                                    <div className="auth-field">
                                        <label htmlFor="auth-name">Full name</label>

                                        <input
                                            id="auth-name"
                                            autoComplete="name"
                                            required
                                            minLength={2}
                                            value={form.name}
                                            onChange={e =>
                                                update("name", e.target.value)
                                            }
                                            placeholder="Enter your full name"
                                        />
                                    </div>
                                )}

                                <div className="auth-field">
                                    <label htmlFor="auth-email">Email address</label>

                                    <input
                                        id="auth-email"
                                        autoComplete="email"
                                        required
                                        type="email"
                                        value={form.email}
                                        onChange={e =>
                                            update("email", e.target.value)
                                        }
                                        placeholder="you@example.com"
                                    />
                                </div>

                                <div className="auth-field">
                                    <label htmlFor="auth-password">Password</label>

                                    <div className="password-wrap">
                                        <input
                                            id="auth-password"
                                            autoComplete={mode === "signup" ? "new-password" : "current-password"}
                                            required
                                            type={
                                                showPassword
                                                    ? "text"
                                                    : "password"
                                            }
                                            minLength={8}
                                            value={form.password}
                                            onChange={e =>
                                                update("password", e.target.value)
                                            }
                                            placeholder="At least 8 characters"
                                        />

                                        <button
                                            type="button"
                                            aria-pressed={showPassword}
                                            onClick={() =>
                                                setShowPassword(!showPassword)
                                            }
                                        >
                                            {showPassword ? "Hide" : "Show"}
                                        </button>
                                    </div>
                                </div>

                                {error && (
                                    <div className="auth-error" role="alert">
                                        {error}
                                    </div>
                                )}

                                <button
                                    className="auth-submit"
                                    disabled={loading}
                                >
                                    {loading
                                        ? "Please wait..."
                                        : mode === "signup"
                                            ? "Create my account →"
                                            : "Log in to Twiggy →"}
                                </button>
                            </form>

                            <p className="auth-bottom-note">
                                By continuing, you agree to use Twiggy Genie
                                responsibly.
                            </p>

                        </div>
                    </div>
                </section>
            </main>
        </GoogleOAuthProvider>
    );
}

export default function Auth({ onAuthSuccess }) {
    return (
        <AuthScreen onAuthSuccess={onAuthSuccess} />
    );
}
