
import ReactMarkdown from "react-markdown";
import { useState, useEffect, useRef } from "react";
import Auth from "./Auth";
import {
  mergeRestaurants, visibleRecommendations, groupToolActivity, isNearChatBottom
} from "./recommendationUtils";
import "./App.css";

const API = "";

const WELCOME = {
  role: "assistant",
  content:
    "Hi! I'm Twiggy Genie 🍽️ Your personal food-ordering assistant. Tell me what you're craving, and I'll help you find the perfect meal. Where would you like to order from?"
};

const QUICK_PROMPTS = [
  { icon: "🍛", title: "Find lunch", prompt: "Find me a delicious lunch within my budget." },
  { icon: "🥗", title: "Healthy food", prompt: "Suggest healthy food options for me." },
  { icon: "🍕", title: "Popular dishes", prompt: "Show me popular dishes available near me." },
  { icon: "💸", title: "Budget meals", prompt: "Find the best meals within my budget." }
];

const CATEGORIES = [
  { icon: "🍕", name: "Pizza", prompt: "Find pizza restaurants and available pizza dishes." },
  { icon: "🍔", name: "Burgers", prompt: "Find burgers available near me." },
  { icon: "🍜", name: "Noodles", prompt: "Find noodles and Chinese food near me." },
  { icon: "🍰", name: "Desserts", prompt: "Find desserts and sweet dishes near me." },
  { icon: "🥗", name: "Healthy", prompt: "Find healthy vegetarian meals near me." },
  { icon: "🍛", name: "Indian", prompt: "Find Indian meals and thalis near me." }
];

const EXPLORE_COLLECTIONS = [
  {
    name: "Indian favourites",
    subtitle: "Biryani, thalis & more",
    icon: "🍛",
    image: "https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=800&auto=format&fit=crop",
    prompt: "Find popular Indian food and biryani."
  },
  {
    name: "Pizza & more",
    subtitle: "Cheesy comfort food",
    icon: "🍕",
    image: "https://images.unsplash.com/photo-1579751626657-72bc17010498?w=800&auto=format&fit=crop",
    prompt: "Find delicious pizza options."
  },
  {
    name: "Fresh & healthy",
    subtitle: "Feel-good meals",
    icon: "🥗",
    image: "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=800&auto=format&fit=crop",
    prompt: "Find healthy fresh meals."
  },
  {
    name: "Sweet treats",
    subtitle: "Desserts & delights",
    icon: "🍰",
    image: "https://images.unsplash.com/photo-1488477181946-6428a0291777?w=800&auto=format&fit=crop",
    prompt: "Find desserts and sweet dishes."
  },
  {
    name: "Burgers & bites",
    subtitle: "Big bites, great taste",
    icon: "🍔",
    image: "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=800&auto=format&fit=crop",
    prompt: "Find burgers and fast food."
  },
  {
    name: "Noodles & bowls",
    subtitle: "Asian-inspired cravings",
    icon: "🍜",
    image: "https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=800&auto=format&fit=crop",
    prompt: "Find noodles and Asian food."
  }
];

const ALLERGEN_OPTIONS = [
  "peanuts", "milk", "gluten", "soy",
  "eggs", "shellfish", "tree_nut"
];

function getProfileLabel(profile) {
  if (!profile) return "";
  return profile.name || profile.full_name || profile.username ||
    profile.display_name || profile.email || "";
}

function getInitials(label) {
  const clean = String(label || "").trim();
  if (!clean) return "☺";
  const parts = clean.split(/[\s@._-]+/).filter(Boolean);
  return (parts.length > 1
    ? `${parts[0][0]}${parts[1][0]}`
    : parts[0].slice(0, 2)).toUpperCase();
}

function App() {
  const [city, setCity] = useState("Bengaluru");
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState([]);
  const [budget, setBudget] = useState(500);

  const [profileName, setProfileName] = useState("");
  const [profileEmail, setProfileEmail] = useState("");

  const [token, setToken] = useState(
    () => localStorage.getItem("twiggy_demo_token") || ""
  );
  const [connected, setConnected] = useState(
    () => Boolean(localStorage.getItem("twiggy_demo_token"))
  );

  const [loading, setLoading] = useState(false);
  const [profileLoading, setProfileLoading] = useState(false);

  const [messages, setMessages] = useState([WELCOME]);
  const [chatInput, setChatInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [chatLoading, setChatLoading] = useState(false);

  const [toolEvents, setToolEvents] = useState([]);
  const [recommendations, setRecommendations] = useState([]);

  const [pendingOrder, setPendingOrder] = useState(null);
  const [restrictionContext, setRestrictionContext] = useState(null);
  const [contextComplete, setContextComplete] = useState(false);
  const [placingOrder, setPlacingOrder] = useState(false);
  const [needsOverBudgetConfirm, setNeedsOverBudgetConfirm] = useState(false);

  const [cart, setCart] = useState({
    items: [],
    total: 0,
    item_count: 0
  });

  const [cartLoading, setCartLoading] = useState(false);
  const [error, setError] = useState("");
  const [preferenceNotice, setPreferenceNotice] = useState("");
  const [removingDishId, setRemovingDishId] = useState(null);
  const [addingDishId, setAddingDishId] = useState(null);

  const [activeView, setActiveView] = useState("assistant");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const chatMessagesRef = useRef(null);
  const followChatRef = useRef(true);
  const inputRef = useRef(null);
  const searchRef = useRef(null);

  const recommendedRestaurants = mergeRestaurants(recommendations);

  // Follow new messages only while the reader is near the bottom.
  useEffect(() => {
    if (activeView === "assistant" && followChatRef.current && chatMessagesRef.current) {
      const panel = chatMessagesRef.current;
      panel.scrollTop = panel.scrollHeight;
    }
  }, [messages, chatLoading, activeView]);

  async function readResponse(response) {
    let data;

    try {
      data = await response.json();
    } catch {
      throw new Error("The server returned an invalid response. Please try again.");
    }

    if (!response.ok) {
      const message =
        typeof data.detail === "string"
          ? data.detail
          : data.detail?.message || data.message || "Something went wrong.";

      throw new Error(message);
    }

    return data;
  }

  function applyProfile(profile) {
    if (!profile) return;

    setCity(profile.city || "Bengaluru");
    setDiet(profile.diet || "veg");
    setAllergens(Array.isArray(profile.allergens) ? profile.allergens : []);
    setBudget(Number(profile.default_budget ?? 500));

    const label = getProfileLabel(profile);
    if (label) setProfileName(label);
    if (profile.email) setProfileEmail(profile.email);
  }

  function normalizePendingOrder(order) {
    if (!order) return null;

    const total = Number(order.total || 0);
    const budgetLimit = Number(order.budget_limit ?? budget);

    return {
      ...order,
      total,
      budget_limit: budgetLimit,
      budget_exceeded: Boolean(order.budget_exceeded) || total > budgetLimit,
      requires_extra_confirmation:
        Boolean(order.requires_extra_confirmation) || total > 2000
    };
  }

  async function loadProfile(userToken = token) {
    if (!userToken) return;

    setProfileLoading(true);

    try {
      const response = await fetch(`${API}/api/auth/me`, {
        headers: { Authorization: `Bearer ${userToken}` }
      });

      const data = await readResponse(response);
      applyProfile(data);
      return data;
    } catch (err) {
      setError(err.message || "Unable to load your preferences.");
      throw err;
    } finally {
      setProfileLoading(false);
    }
  }

  async function loadCart(userToken = token) {
    if (!userToken) return;

    setCartLoading(true);

    try {
      const response = await fetch(`${API}/api/cart`, {
        headers: { Authorization: `Bearer ${userToken}` }
      });

      const data = await readResponse(response);

      setCart({
        items: data.items || [],
        total: data.total || 0,
        item_count: data.item_count || 0
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setCartLoading(false);
    }
  }

  useEffect(() => {
    if (!token) return;

    let active = true;

    async function restoreSession() {
      try {
        const [profileResponse, cartResponse] = await Promise.all([
          fetch(`${API}/api/auth/me`, {
            headers: { Authorization: `Bearer ${token}` }
          }),
          fetch(`${API}/api/cart`, {
            headers: { Authorization: `Bearer ${token}` }
          })
        ]);

        const [profile, cartData] = await Promise.all([
          readResponse(profileResponse),
          readResponse(cartResponse)
        ]);

        if (!active) return;

        applyProfile(profile);

        setCart({
          items: cartData.items || [],
          total: cartData.total || 0,
          item_count: cartData.item_count || 0
        });

        setConnected(true);
      } catch (err) {
        if (!active) return;

        setError(err.message || "Your session could not be restored.");
        setConnected(false);
        localStorage.removeItem("twiggy_demo_token");
        setToken("");
      }
    }

    restoreSession();

    return () => {
      active = false;
    };
  }, [token]);

  function handleAuthSuccess(userToken) {
    localStorage.setItem("twiggy_demo_token", userToken);
    setToken(userToken);
    setConnected(true);
    setError("");
    setPendingOrder(null);
    setNeedsOverBudgetConfirm(false);
    setToolEvents([]);
    setRecommendations([]);

    setMessages([
      WELCOME,
      {
        role: "assistant",
        content: "Welcome to Twiggy Genie! 🎉 Your account is connected. What would you like to eat today?"
      }
    ]);

    setActiveView("assistant");
  }

  async function savePreferences() {
    const selectedCity = city.trim();
    const selectedBudget = Number(budget);
    if (selectedCity.length < 2) return setError("Enter a valid delivery city.");
    if (!Number.isFinite(selectedBudget) || selectedBudget < 1) {
      return setError("Select a valid budget.");
    }
    setLoading(true);
    setError("");
    setPreferenceNotice("");
    try {
      const response = await fetch(`${API}/api/auth/preferences`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ city: selectedCity, diet, allergens, default_budget: selectedBudget })
      });
      const profile = await readResponse(response);
      applyProfile(profile);
      setPreferenceNotice("Preferences saved.");
      setPendingOrder(null);
    } catch (err) {
      setError(err.message || "Could not save preferences.");
    } finally {
      setLoading(false);
    }
  }

  async function sendMessage(optionalText) {
    const text = (optionalText ?? chatInput).trim();

    if (!text || chatLoading) return;
    if (!token) return setError("Please log in first.");
    followChatRef.current = true;

    const updatedMessages = [
      ...messages,
      { role: "user", content: text }
    ];

    setMessages(updatedMessages);
    setChatInput("");
    setSearchQuery("");
    setError("");
    setToolEvents([]);
    setRecommendations([]);
    setChatLoading(true);
    setActiveView("assistant");
    setMobileNavOpen(false);

    try {
      const response = await fetch(`${API}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          restriction_context: restrictionContext,
          context_complete: contextComplete,
          messages: updatedMessages
            .filter((message) => message !== WELCOME)
            .map(({ role, content }) => ({ role, content }))
        })
      });

      const data = await readResponse(response);

      setRestrictionContext(data.restriction_context ?? restrictionContext);

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.reply || "I couldn't process that request. Could you try again?"
        }
      ]);

      setToolEvents(data.tool_events || []);
      setRecommendations(
        Array.isArray(data.recommendations) ? data.recommendations : []
      );

      setPendingOrder(normalizePendingOrder(data.pending_order));
      setNeedsOverBudgetConfirm(false);

      await loadCart();
    } catch (err) {
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: "I'm having trouble connecting to my food-ordering service. Please try again."
        }
      ]);

      setError(err.message);
    } finally {
      setChatLoading(false);
      inputRef.current?.focus();
    }
  }

  function submitSearch(event) {
    event?.preventDefault();

    const query = searchQuery.trim();

    if (!query) {
      chooseView("explore");
      return;
    }

    sendMessage(
      `Find ${query} restaurants and available dishes in ${city}. Please respect my food preferences, allergen restrictions and budget.`
    );
  }

  async function addToCart(dish) {
    if (!token || !dish?.id) {
      return setError("Unable to add this dish. Please try again.");
    }

    setAddingDishId(dish.id);
    setError("");

    try {
      const response = await fetch(`${API}/api/cart/items`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          dish_id: dish.id,
          quantity: 1,
          restriction_context: restrictionContext
        })
      });

      await readResponse(response);
      setPendingOrder(null);
      await loadCart();
    } catch (err) {
      setError(err.message || "Could not add this dish to your cart.");
    } finally {
      setAddingDishId(null);
    }
  }

  async function removeFromCart(dishId) {
    if (!token) return;

    setRemovingDishId(dishId);
    setError("");

    try {
      const response = await fetch(
        `${API}/api/cart/items/${encodeURIComponent(dishId)}`,
        {
          method: "DELETE",
          headers: { Authorization: `Bearer ${token}` }
        }
      );

      await readResponse(response);

      setPendingOrder(null);
      setNeedsOverBudgetConfirm(false);

      await loadCart();
    } catch (err) {
      setError(err.message || "Could not remove this item.");
    } finally {
      setRemovingDishId(null);
    }
  }

  async function previewCart() {
    if (!token || chatLoading) return;
    const missing = !contextComplete || !restrictionContext;
    if (missing && !window.confirm(
      `Conversation restrictions may be missing. Confirm your saved profile and these additional restrictions apply to the whole cart: ${JSON.stringify(restrictionContext || {})}. Cancel to specify any missing restrictions first.`
    )) return;
    setError("");
    try {
      const response = await fetch(`${API}/api/orders/preview`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          restriction_context: restrictionContext,
          confirm_missing_restrictions: missing,
          context_complete: contextComplete
        })
      });
      const data = await readResponse(response);
      setRestrictionContext(data.restriction_context);
      setContextComplete(true);
      setPendingOrder(normalizePendingOrder(data));
      setNeedsOverBudgetConfirm(false);
    } catch (err) {
      setError(err.message || "Could not preview your order.");
    }
  }

  async function confirmOrder(confirmOverBudget = false) {
    if (!pendingOrder?.confirmation_id || placingOrder) return;

    setPlacingOrder(true);
    setError("");

    try {
      const response = await fetch(`${API}/api/orders/place`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          confirmation_id: pendingOrder.confirmation_id,
          confirm_over_budget: confirmOverBudget,
          confirm_order: true,
          restriction_context: pendingOrder.restriction_context
        })
      });

      const data = await readResponse(response);

      setPendingOrder(null);
      setRestrictionContext(null);
      setContextComplete(false);
      setNeedsOverBudgetConfirm(false);

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: `🎉 Your order has been placed successfully!\n\nOrder ID: ${data.order_id}\nStatus: ${data.status}\nTotal: ₹${data.total}\n\nYou can ask me to track your order anytime.`
        }
      ]);

      await loadCart();
      setActiveView("assistant");
    } catch (err) {
      setError(err.message || "Unable to place your order.");
    } finally {
      setPlacingOrder(false);
    }
  }

  function toggleAllergen(item) {
    setAllergens((current) =>
      current.includes(item)
        ? current.filter((value) => value !== item)
        : [...current, item]
    );
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage();
    }
  }

  function chooseView(view) {
    setActiveView(view);
    setMobileNavOpen(false);

    if (view === "cart") {
      loadCart();
    }
    if (view === "preferences") {
      setPreferenceNotice("");
      loadProfile().catch(() => {});
    }

    if (view === "assistant") {
      setTimeout(() => inputRef.current?.focus(), 100);
    }

    if (view === "explore") {
      setTimeout(() => searchRef.current?.focus(), 100);
    }
  }

  function newConversation() {
    setMessages([WELCOME]);
    setToolEvents([]);
    setRecommendations([]);
    setPendingOrder(null);
    setNeedsOverBudgetConfirm(false);
    setError("");

    chooseView("assistant");
  }

  function logout() {
    localStorage.removeItem("twiggy_demo_token");

    setToken("");
    setConnected(false);
    setProfileName("");
    setProfileEmail("");
    setMessages([WELCOME]);
    setChatInput("");
    setSearchQuery("");
    setToolEvents([]);
    setRecommendations([]);
    setPendingOrder(null);
    setRestrictionContext(null);
    setContextComplete(false);
    setNeedsOverBudgetConfirm(false);
    setCart({ items: [], total: 0, item_count: 0 });
    setError("");
    setActiveView("home");
    setMobileNavOpen(false);
  }

  function formatToolName(name) {
    return (name || "assistant").replaceAll("_", " ");
  }

  const displayName = profileName || profileEmail || "Your account";
  const avatarText = getInitials(profileName || profileEmail);
  const budgetProgress = Math.min(
    100,
    budget > 0 ? (Number(cart.total || 0) / budget) * 100 : 0
  );

  const remainingBudget = Math.max(0, Number(budget) - Number(cart.total || 0));

  if (!token) {
    return <Auth onAuthSuccess={handleAuthSuccess} />;
  }

  return (
    <main className="twiggy-app">

      {/* LEFT SIDEBAR */}

      <aside className={`app-sidebar ${mobileNavOpen ? "sidebar-open" : ""}`}>

        <a
          className="brand"
          href="#home"
          onClick={(event) => {
            event.preventDefault();
            chooseView("home");
          }}
        >
          <span className="brand-mark">t</span>
          <span>twiggy<span className="brand-light"> genie</span></span>
        </a>

        <button className="sidebar-new-chat" onClick={newConversation}>
          <span>＋</span> Start a new chat
        </button>

        <span className="nav-caption">MENU</span>

        <nav className="side-nav" aria-label="Main navigation">
          <button
            className={activeView === "home" ? "active" : ""}
            onClick={() => chooseView("home")}
          >
            <span>⌂</span> Home
          </button>

          <button
            className={activeView === "explore" ? "active" : ""}
            onClick={() => chooseView("explore")}
          >
            <span>◈</span> Explore food
          </button>

          <button
            className={activeView === "assistant" ? "active" : ""}
            onClick={() => chooseView("assistant")}
          >
            <span>✳</span> AI assistant
          </button>

          <button
            className={activeView === "cart" ? "active" : ""}
            onClick={() => chooseView("cart")}
          >
            <span>🛍</span> My cart
            <em>{cart.item_count || 0}</em>
          </button>
        </nav>

        <span className="nav-caption nav-caption-spaced">YOUR ACCOUNT</span>

        <nav className="side-nav">
          <button
            className={activeView === "preferences" ? "active" : ""}
            onClick={() => chooseView("preferences")}
          >
            <span>⚙</span> Preferences
          </button>

          <button onClick={logout}>
            <span>↪</span> Log out
          </button>
        </nav>

        <div className="sidebar-profile">
          <div className="sidebar-profile-avatar">{avatarText}</div>

          <div className="sidebar-profile-copy">
            <strong title={displayName}>{displayName}</strong>
            <small>
              {profileEmail && profileName
                ? profileEmail
                : "Twiggy Genie member"}
            </small>
          </div>
        </div>

        <div className="sidebar-bottom">
          <div className="sidebar-help-icon">✦</div>
          <strong>Food made personal.</strong>
          <p>Your cravings, your choices, your Twiggy.</p>
          <div className="sidebar-status">
            <i /> {connected ? "Account connected" : "Not connected"}
          </div>
        </div>

      </aside>

      {mobileNavOpen && (
        <button
          className="mobile-scrim"
          aria-label="Close navigation"
          onClick={() => setMobileNavOpen(false)}
        />
      )}

      {/* MIDDLE DASHBOARD */}

      <section className="dashboard-main">

        {/* HEADER */}

        <header className="dashboard-header">

          <button
            className="mobile-menu"
            onClick={() => setMobileNavOpen(!mobileNavOpen)}
            aria-label="Toggle menu"
          >
            ☰
          </button>

          <div className="header-location">
            <span className="location-pin">⌖</span>

            <div>
              <small>Delivering to</small>
              <strong>{city}</strong>
            </div>

            <button
              aria-label="Edit delivery location"
              onClick={() => chooseView("preferences")}
            >
              ⌄
            </button>
          </div>

          <form className="header-search" onSubmit={submitSearch} role="search">
            <span aria-hidden="true">⌕</span>

            <input
              ref={searchRef}
              type="search"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              onFocus={() => {
                if (activeView === "home") {
                  setActiveView("explore");
                }
              }}
              placeholder="Search dishes, restaurants or cuisines"
              aria-label="Search dishes, restaurants or cuisines"
            />

            <button type="submit" className="header-search-submit">
              Search
            </button>
          </form>

          <div className="header-actions">
            <div className="connection-status">
              <span className={`status-dot ${connected ? "online" : ""}`} />
              {connected ? "Connected" : "Offline"}
            </div>

            <button
              className="header-icon-button"
              onClick={() => chooseView("preferences")}
              aria-label="Preferences"
            >
              ⚙
            </button>

            <button
              className="header-avatar"
              onClick={() => chooseView("preferences")}
              aria-label={`Profile: ${displayName}`}
            >
              {avatarText}
            </button>
          </div>

        </header>

        {/* PAGE CONTENT */}

        <div className="dashboard-content">

          {/* HOME PAGE */}

          {activeView === "home" && (
            <>
              <section className="welcome-line">
                <div>
                  <span className="eyebrow">
                    YOUR PERSONAL FOOD COMPANION
                  </span>

                  <h1>
                    Good food, <span>great mood.</span>
                  </h1>

                  <p>
                    Discover something delicious today. What are you craving?
                  </p>
                </div>

                <div className="welcome-sparkle">✳</div>
              </section>

              <section className="hero-banner">

                <div className="hero-copy">
                  <span className="hero-pill">
                    ✦ A LITTLE MAGIC ON YOUR PLATE
                  </span>

                  <h2>
                    Your next favourite<br />
                    meal is just a chat away.
                  </h2>

                  <p>
                    Tell Twiggy what you love. We'll find tasty matches
                    that fit your preferences and budget.
                  </p>

                  <button onClick={() => chooseView("assistant")}>
                    Chat with Twiggy <span>→</span>
                  </button>
                </div>

                <div className="hero-image-wrap">
                  <img
                    src="/twiggy-assets/hero-friends.jpg"
                    alt="Friends enjoying a meal together"
                  />

                  <div className="hero-image-note">
                    <span>♡</span>
                    <div>
                      <strong>Made for your taste</strong>
                      <small>Personalized food picks</small>
                    </div>
                  </div>
                </div>

                <div className="hero-decoration hero-decoration-one" />
                <div className="hero-decoration hero-decoration-two" />

              </section>

              <section className="category-section">

                <div className="section-heading">
                  <div>
                    <span className="eyebrow">WHAT SOUNDS GOOD?</span>
                    <h2>Explore by category</h2>
                  </div>

                  <button onClick={() => chooseView("explore")}>
                    Explore all <span>→</span>
                  </button>
                </div>

                <div className="category-grid">
                  {CATEGORIES.map((category) => (
                    <button
                      className="category-card"
                      key={category.name}
                      onClick={() => {
                        setChatInput(category.prompt);
                        chooseView("assistant");
                      }}
                    >
                      <span className="category-icon">{category.icon}</span>
                      <strong>{category.name}</strong>
                      <small>Find options <span>↗</span></small>
                    </button>
                  ))}
                </div>

              </section>

              <section className="quick-start-section">

                <div className="section-heading">
                  <div>
                    <span className="eyebrow">
                      A FEW IDEAS TO GET STARTED
                    </span>
                    <h2>What are you in the mood for?</h2>
                  </div>
                </div>

                <div className="quick-prompt-grid">
                  {QUICK_PROMPTS.map((item) => (
                    <button
                      key={item.title}
                      onClick={() => {
                        setChatInput(item.prompt);
                        chooseView("assistant");
                      }}
                    >
                      <span>{item.icon}</span>
                      <strong>{item.title}</strong>
                      <i>→</i>
                    </button>
                  ))}
                </div>

              </section>

              <section className="bottom-tip">
                <span>✦</span>

                <div>
                  <strong>Have something specific in mind?</strong>
                  <p>
                    Ask Twiggy to find restaurants, compare dishes,
                    or help you stay within budget.
                  </p>
                </div>

                <button onClick={() => chooseView("assistant")}>
                  Ask Twiggy →
                </button>
              </section>
            </>
          )}

          {/* EXPLORE PAGE */}

          {activeView === "explore" && (
            <section className="explore-page">

              <div className="workspace-heading">
                <div className="workspace-avatar">◈</div>

                <div>
                  <span className="eyebrow">
                    DISCOVER SOMETHING DELICIOUS
                  </span>

                  <h1>Explore food</h1>

                  <p>
                    Find your next favourite meal.
                    Choose a collection or search for something specific.
                  </p>
                </div>
              </div>

              <form className="explore-search-form" onSubmit={submitSearch}>
                <input
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Try: dosa, biryani, pizza, healthy lunch..."
                  aria-label="Search food to explore"
                />

                <button type="submit">Find food →</button>
              </form>

              <div className="explore-discovery">

                <div className="explore-discovery-heading">
                  <div>
                    <span className="eyebrow">A WORLD OF FLAVOUR</span>
                    <h2>What are you craving today?</h2>
                    <p>
                      Explore something delicious, picked around your taste.
                    </p>
                  </div>

                  <span className="explore-heading-emoji">✦</span>
                </div>

                <div className="explore-food-grid">
                  {EXPLORE_COLLECTIONS.map((item) => (
                    <button
                      className="explore-food-card"
                      key={item.name}
                      onClick={() => sendMessage(item.prompt)}
                    >
                      <img
                        src={item.image}
                        alt={item.name}
                        loading="lazy"
                      />

                      <span className="explore-food-card-icon">
                        {item.icon}
                      </span>

                      <span className="explore-food-card-overlay">
                        <strong>{item.name}</strong>
                        <small>{item.subtitle}</small>
                      </span>

                      <span className="explore-food-card-arrow">↗</span>
                    </button>
                  ))}
                </div>

                <div className="explore-personal-note">
                  <span>✳</span>

                  <div>
                    <strong>Can't decide what to eat?</strong>
                    <p>
                      Let Twiggy discover meals based on your preferences
                      and budget.
                    </p>
                  </div>

                  <button onClick={() => chooseView("assistant")}>
                    Ask Twiggy →
                  </button>
                </div>

                <div className="explore-category-row">
                  {CATEGORIES.map((category) => (
                    <button
                      key={category.name}
                      onClick={() => sendMessage(category.prompt)}
                    >
                      {category.icon} {category.name}
                    </button>
                  ))}
                </div>

              </div>

            </section>
          )}

          {/* AI ASSISTANT PAGE */}

          {activeView === "assistant" && (
            <section className="assistant-workspace">

              <div className="workspace-heading">
                <div className="workspace-avatar">✳</div>

                <div>
                  <span className="eyebrow">
                    YOUR AI FOOD COMPANION
                  </span>

                  <h1>Chat with Twiggy</h1>

                  <p>
                    Tell me what you're craving. I'll take it from there.
                  </p>
                </div>

                <button
                  className="workspace-new-chat"
                  onClick={newConversation}
                >
                  ＋ New chat
                </button>
              </div>

              <div className="chat-panel">

                <div className="chat-panel-top">
                  <div>
                    <span className="assistant-live-dot" />
                    Twiggy Genie <small>· AI food assistant</small>
                  </div>

                  <span className="powered-label">POWERED BY MCP</span>
                </div>

                <div className="chat-messages" ref={chatMessagesRef}
                  onScroll={(event) => {
                    followChatRef.current = isNearChatBottom(event.currentTarget);
                  }}>

                  {messages.map((message, index) => (
                    <div
                      className={`message-row ${message.role === "user" ? "user-row" : ""
                        }`}
                      key={index}
                    >
                      {message.role === "assistant" && (
                        <div className="message-avatar">t</div>
                      )}

                      <div
                        className={`message-bubble ${message.role === "user"
                          ? "user-bubble"
                          : "assistant-bubble"
                          }`}
                      >
                        {message.role === "assistant" ? (
                          <ReactMarkdown
                            components={{
                              h1: ({ children }) => <h3>{children}</h3>,
                              h2: ({ children }) => <h3>{children}</h3>,
                              h3: ({ children }) => <h4>{children}</h4>,
                              p: ({ children }) => <p>{children}</p>,
                              ul: ({ children }) => <ul>{children}</ul>,
                              ol: ({ children }) => <ol>{children}</ol>,
                              li: ({ children }) => <li>{children}</li>,
                              strong: ({ children }) => <strong>{children}</strong>
                            }}
                          >
                            {String(message.content || "").replace(
                              /\\([*_])/g,
                              "$1"
                            )}
                          </ReactMarkdown>
                        ) : (
                          message.content
                        )}
                      </div>
                    </div>
                  ))}

                  {recommendedRestaurants.length > 0 && (
                    <Recommendations
                      restaurants={recommendedRestaurants}
                      addingDishId={addingDishId}
                      addToCart={addToCart}
                    />
                  )}

                  {toolEvents.length > 0 && (
                    <div className="tool-activity">
                      <details>
                        <summary>Genie used its tools ({toolEvents.length})</summary>
                        {groupToolActivity(toolEvents).map((event) => (
                          <p key={event.tool}>
                            {formatToolName(event.tool)} x {event.count}
                            {event.cached > 0 ? ` (${event.cached} reused)` : ""}
                          </p>
                        ))}
                      </details>
                    </div>
                  )}

                  {chatLoading && (
                    <div className="message-row">
                      <div className="message-avatar">t</div>

                      <div className="message-bubble assistant-bubble typing">
                        <span />
                        <span />
                        <span />
                        <small>Genie is thinking...</small>
                      </div>
                    </div>
                  )}

                </div>

                <div className="chat-composer">
                  <div className="composer-box">

                    <textarea
                      ref={inputRef}
                      aria-label="Ask Twiggy Genie"
                      value={chatInput}
                      onChange={(event) => setChatInput(event.target.value)}
                      onKeyDown={handleKeyDown}
                      placeholder="Ask Genie about restaurants, dishes, or your cravings..."
                      rows={2}
                      disabled={!connected || chatLoading}
                    />

                    <button
                      className="send-button"
                      onClick={() => sendMessage()}
                      disabled={
                        !connected || !chatInput.trim() || chatLoading
                      }
                      aria-label="Send message"
                    >
                      ➤
                    </button>

                  </div>

                  <p className="composer-hint">
                    Press Enter to send · Shift + Enter for a new line
                  </p>
                </div>

              </div>

            </section>
          )}

          {/* CART PAGE */}

          {activeView === "cart" && (
            <section className="cart-page">

              <span className="eyebrow">READY WHEN YOU ARE</span>

              <h1>Your cart</h1>

              <p>
                Review your selected dishes before placing your order.
              </p>

              <div className="cart-page-card">

                {cartLoading ? (
                  <div className="cart-empty">
                    <div className="loader" />
                    <p>Updating your cart...</p>
                  </div>
                ) : cart.items.length === 0 ? (
                  <div className="cart-empty">
                    <span>🛍️</span>

                    <h3>Your cart is waiting for something tasty</h3>

                    <p>
                      Ask Twiggy to discover dishes and add your favourites.
                    </p>

                    <button
                      className="primary-button"
                      onClick={() => chooseView("explore")}
                    >
                      Discover food →
                    </button>
                  </div>
                ) : (
                  <>
                    {cart.items.map((item) => (
                      <article
                        className="cart-page-item"
                        key={item.dish_id}
                      >
                        <div className="cart-food-icon">🍽️</div>

                        <div className="cart-item-details">
                          <h3>{item.dish_name}</h3>

                          <p className="cart-restaurant-name">
                            From {item.restaurant_name || "Restaurant"}
                          </p>

                          <p>₹{item.price} × {item.quantity}</p>
                        </div>

                        <strong>₹{item.subtotal}</strong>

                        <button
                          onClick={() => removeFromCart(item.dish_id)}
                          disabled={removingDishId === item.dish_id}
                        >
                          {removingDishId === item.dish_id
                            ? "Removing..."
                            : "Remove"}
                        </button>
                      </article>
                    ))}

                    <div className="cart-page-total">
                      <span>Subtotal</span>
                      <strong>₹{cart.total}</strong>
                    </div>

                    <p className="cart-disclaimer">
                      Delivery fees and taxes may be additional.
                    </p>

                        <button
                          className="primary-button cart-continue"
                          onClick={previewCart}
                          disabled={chatLoading}
                        >
                          {chatLoading ? "Reviewing your cart..." : "Review order with Twiggy →"}
                        </button>
                  </>
                )}

              </div>

              {/* ORDER CONFIRMATION */}

              {pendingOrder && (
                <div className="order-preview cart-order-preview">

                  <span className="eyebrow">REVIEW BEFORE PLACING</span>

                  <h3>Order preview</h3>

                  <p className="cart-restaurant-name">
                    Restaurant: {
                      pendingOrder.restaurant_name ||
                      pendingOrder.items?.[0]?.restaurant_name ||
                      cart.items?.[0]?.restaurant_name ||
                      "Restaurant"
                    }
                  </p>

                  {pendingOrder.items?.map((item, index) => (
                    <div
                      className="preview-line"
                      key={item.dish_id || index}
                    >
                      <span>
                        {item.dish_name} × {item.quantity}
                      </span>

                      <strong>
                        ₹{item.item_total ?? item.price * item.quantity}
                      </strong>
                    </div>
                  ))}

                  <div className="preview-total">
                    <strong>Total</strong>
                    <strong>₹{pendingOrder.total}</strong>
                  </div>

                  {pendingOrder.budget_exceeded && (
                    <p className="budget-warning">
                      ⚠️ This order exceeds your preferred budget of
                      ₹{pendingOrder.budget_limit}.
                    </p>
                  )}

                  <p className="preview-disclaimer">
                    Your order has not been placed yet. Review the details
                    before confirming.
                  </p>

                  {pendingOrder.requires_extra_confirmation &&
                    !needsOverBudgetConfirm && (
                      <button
                        className="primary-button full-button"
                        onClick={() => setNeedsOverBudgetConfirm(true)}
                        disabled={placingOrder}
                      >
                        Review additional confirmation
                      </button>
                    )}

                  {pendingOrder.requires_extra_confirmation &&
                    needsOverBudgetConfirm && (
                      <>
                        <p className="budget-warning">
                          This order is above ₹2,000. Please explicitly
                          confirm that you want to continue.
                        </p>

                        <button
                          className="primary-button full-button"
                          onClick={() => confirmOrder(true)}
                          disabled={placingOrder}
                        >
                          {placingOrder
                            ? "Placing order..."
                            : "I confirm — place my order"}
                        </button>
                      </>
                    )}

                  {!pendingOrder.requires_extra_confirmation && (
                    <button
                      className="primary-button full-button"
                      onClick={() => confirmOrder(false)}
                      disabled={placingOrder}
                    >
                      {placingOrder
                        ? "Placing order..."
                        : "Confirm and place order"}
                    </button>
                  )}

                  <button
                    className="secondary-button full-button"
                    onClick={() => {
                      setPendingOrder(null);
                      setNeedsOverBudgetConfirm(false);
                    }}
                    disabled={placingOrder}
                  >
                    Cancel confirmation
                  </button>

                </div>
              )}

              <div className="order-security">
                <span>🔒</span>
                <p>
                  Your order is never placed automatically.
                  Twiggy asks for your confirmation first.
                </p>
              </div>

            </section>
          )}

          {/* PREFERENCES PAGE */}

          {activeView === "preferences" && (
            <section className="preferences-page">

              <span className="eyebrow">YOUR ACCOUNT</span>

              <h1>Your preferences</h1>

              <p>
                Personalize Twiggy to discover food that matches your needs.
              </p>

              <div className="preferences-modal preferences-page-card">

                <div className="preferences-profile-heading">
                  <div className="sidebar-profile-avatar">
                    {avatarText}
                  </div>

                  <div>
                    <h2>{displayName}</h2>
                    <p>{profileEmail || "Twiggy Genie member"}</p>
                  </div>
                </div>

                <label className="form-label" htmlFor="city">
                  Delivery city
                </label>

                <input
                  id="city"
                  className="modal-input"
                  value={city}
                  onChange={(event) => setCity(event.target.value)}
                  placeholder="Enter your city"
                />

                <label className="form-label">
                  Dietary preference
                </label>

                <div className="diet-grid">
                  {[
                    ["veg", "🌿 Vegetarian"],
                    ["jain", "🥬 Jain"],
                    ["eggetarian", "🥚 Eggetarian"],
                    ["nonveg", "🍗 Non-vegetarian"]
                  ].map(([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      aria-pressed={diet === value}
                      className={`diet-choice ${diet === value ? "active" : ""
                        }`}
                      onClick={() => setDiet(value)}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                <label className="form-label">
                  Allergens to avoid
                </label>

                <div className="allergen-grid">
                  {ALLERGEN_OPTIONS.map((item) => (
                    <button
                      key={item}
                      type="button"
                      aria-pressed={allergens.includes(item)}
                      className={`allergen-choice ${allergens.includes(item) ? "active" : ""
                        }`}
                      onClick={() => toggleAllergen(item)}
                    >
                      {allergens.includes(item) ? "✓ " : "+ "}
                      {item.replace("_", " ")}
                    </button>
                  ))}
                </div>

                <div className="budget-title">
                  <label className="form-label">
                    Preferred budget
                  </label>

                  <strong>₹{budget}</strong>
                </div>

                <input
                  className="budget-range"
                  type="range"
                  aria-label="Preferred budget"
                  min="100"
                  max="2500"
                  step="50"
                  value={budget}
                  onChange={(event) =>
                    setBudget(Number(event.target.value))
                  }
                />
                <p className="preference-help">
                  Search uses this as a per-dish limit unless you specify another budget.
                  Cart totals may differ.
                </p>

                <button
                  type="button"
                  className="primary-button full-button"
                  onClick={savePreferences}
                  disabled={loading || !city.trim()}
                >
                  {loading ? "Saving..." : "Save preferences"}
                </button>
                {preferenceNotice && <p role="status" className="preference-notice">{preferenceNotice}</p>}

                {profileLoading && (
                  <p className="modal-description">
                    Loading saved preferences...
                  </p>
                )}

              </div>

            </section>
          )}

        </div>

        {/* FOOTER — INSIDE MIDDLE DASHBOARD */}

        <footer className="app-footer">
          <span>twiggy genie · Conversational food commerce</span>
          <span>POWERED BY MCP</span>
        </footer>

      </section>

      {/* RIGHT SIDE DASHBOARD */}

      <aside className="order-sidebar">

        <div className="right-panel-heading">
          <div>
            <span className="eyebrow">YOUR FOOD SPACE</span>
            <h2>A little something extra.</h2>
          </div>
          <span className="right-sparkle">✳</span>
        </div>

        {/* CART SUMMARY */}

        <section className="right-cart-card">

          <div className="right-card-heading">
            <div>
              <span className="right-card-icon">🛍️</span>
              <div>
                <h3>Your basket</h3>
                <p>{cart.item_count || 0} items selected</p>
              </div>
            </div>

            <button onClick={() => chooseView("cart")}>
              View all →
            </button>
          </div>

          {cartLoading ? (
            <p className="right-muted">Updating your basket...</p>
          ) : cart.items.length === 0 ? (
            <div className="right-empty-cart">
              <span>🥐</span>
              <strong>Your basket is waiting!</strong>
              <p>Discover delicious dishes and add your favourites.</p>
              <button onClick={() => chooseView("explore")}>
                Explore food →
              </button>
            </div>
          ) : (
            <>
              <div className="right-cart-items">
                {cart.items.slice(0, 4).map((item) => (
                  <div className="right-cart-item" key={item.dish_id}>
                    <div className="right-food-icon">🍽️</div>

                    <div className="right-cart-item-info">
                      <strong>{item.dish_name}</strong>

                      <span className="right-cart-restaurant">
                        From {item.restaurant_name || "Restaurant"}
                      </span>

                      <span>
                        {item.quantity} × ₹{item.price}
                      </span>
                    </div>

                    <div className="right-cart-item-actions">
                      <strong>₹{item.subtotal}</strong>
                      <button
                        aria-label={`Remove ${item.dish_name}`}
                        disabled={removingDishId === item.dish_id}
                        onClick={() => removeFromCart(item.dish_id)}
                      >
                        {removingDishId === item.dish_id ? "..." : "×"}
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              {cart.items.length > 4 && (
                <p className="right-muted">
                  + {cart.items.length - 4} more items in your basket
                </p>
              )}

              <div className="right-cart-total">
                <span>Subtotal</span>
                <strong>₹{cart.total}</strong>
              </div>

              <button
                className="right-primary-button"
                onClick={() => chooseView("cart")}
              >
                Review my basket →
              </button>
            </>
          )}

        </section>

        {/* BUDGET TRACKER */}

        <section className="right-budget-card">

          <div className="right-section-title">
            <div>
              <span className="eyebrow">SPEND SMART</span>
              <h3>Your budget</h3>
            </div>
            <span className="budget-icon">₹</span>
          </div>

          <div className="right-budget-amount">
            <strong>₹{cart.total}</strong>
            <span>of ₹{budget}</span>
          </div>

          <div className="right-budget-track">
            <div
              className={`right-budget-fill ${budgetProgress >= 100 ? "budget-full" : ""
                }`}
              style={{ width: `${budgetProgress}%` }}
            />
          </div>

          <div className="right-budget-footer">
            <span>
              {budgetProgress >= 100
                ? "Budget reached"
                : "Still available"}
            </span>

            <strong>
              ₹{remainingBudget}
            </strong>
          </div>

          {budgetProgress >= 100 && (
            <p className="right-budget-warning">
              You've reached your preferred budget. Review your basket
              before adding more.
            </p>
          )}

        </section>

        {/* PERSONAL FOOD PROFILE */}

        <section className="right-profile-card">

          <div className="right-section-title">
            <div>
              <span className="eyebrow">MADE FOR YOU</span>
              <h3>Your food profile</h3>
            </div>
            <span className="profile-sparkle">✦</span>
          </div>

          <div className="right-profile-row">
            <span>📍</span>
            <div>
              <small>Delivery city</small>
              <strong>{city}</strong>
            </div>
          </div>

          <div className="right-profile-row">
            <span>🌿</span>
            <div>
              <small>Diet preference</small>
              <strong>
                {{
                  veg: "Vegetarian",
                  jain: "Jain",
                  eggetarian: "Eggetarian",
                  nonveg: "Non-vegetarian"
                }[diet] || diet}
              </strong>
            </div>
          </div>

          <div className="right-profile-row">
            <span>💰</span>
            <div>
              <small>Preferred budget</small>
              <strong>₹{budget}</strong>
            </div>
          </div>

          <div className="right-allergen-area">
            <small>Allergens to avoid</small>

            <div className="right-allergen-tags">
              {allergens.length > 0 ? (
                allergens.map((item) => (
                  <span key={item}>{item.replace("_", " ")}</span>
                ))
              ) : (
                <span className="no-allergens">None selected</span>
              )}
            </div>
          </div>

          <button
            className="right-edit-button"
            onClick={() => chooseView("preferences")}
          >
            Edit my preferences <span>↗</span>
          </button>

        </section>

        {/* RESTAURANT RECOMMENDATIONS */}

        <section className="right-picks-card">

          <div className="right-section-title">
            <div>
              <span className="eyebrow">FROM YOUR DISCOVERIES</span>
              <h3>Twiggy's picks</h3>
            </div>
            <span>🍴</span>
          </div>

          {recommendedRestaurants.length > 0 ? (
            <div className="right-picks-list">
              {recommendedRestaurants.slice(0, 3).map((restaurant, index) => (
                <div
                  className="right-pick-item"
                  key={restaurant.id ?? index}
                >
                  <span className="right-pick-emoji">
                    {["🍛", "🥗", "🍜"][index % 3]}
                  </span>

                  <div>
                    <strong>{restaurant.name || "Restaurant"}</strong>
                    <small>
                      {restaurant.cuisine || "Food discovery"}
                    </small>
                  </div>

                  <span className="right-pick-arrow">↗</span>
                </div>
              ))}

              <button
                className="right-edit-button"
                onClick={() => chooseView("assistant")}
              >
                Explore recommendations →
              </button>
            </div>
          ) : (
            <div className="right-no-picks">
              <span>✨</span>
              <strong>Your next discovery awaits.</strong>
              <p>
                Ask Twiggy to find restaurants and dishes matching your taste.
              </p>
              <button onClick={() => chooseView("assistant")}>
                Discover with Twiggy →
              </button>
            </div>
          )}

        </section>

        {/* PERSONAL TIP */}

        <section className="right-tip-card">
          <span className="right-tip-star">✦</span>
          <span className="eyebrow">A TWIGGY LITTLE TIP</span>
          <h3>Good choices taste even better.</h3>
          <p>
            Tell Twiggy your cravings, dietary needs and budget.
            Your next meal starts with a conversation.
          </p>
          <button onClick={() => chooseView("assistant")}>
            Chat with Twiggy →
          </button>
        </section>

        <div className="right-panel-footer">
          <span>✳</span>
          Made with a little food magic.
        </div>

      </aside>

      {/* ERROR MESSAGE */}

      {error && (
        <div className="toast-error" role="alert">
          {error}
          <button onClick={() => setError("")}>×</button>
        </div>
      )}

    </main>
  );
}

function Recommendations({ restaurants, addingDishId, addToCart }) {
  const [expanded, setExpanded] = useState(false);
  if (!restaurants?.length) return null;
  const hasMore = restaurants.length > 3 ||
    restaurants.some((restaurant) => (restaurant.matching_dishes?.length || 0) > 3);

  return (
    <section className="recommendations-section">

      <div className="recommendations-heading">
        <span className="eyebrow">✦ PERSONALIZED PICKS</span>
        <h2>Delicious discoveries</h2>
        <p>Restaurants and dishes returned by Twiggy.</p>
      </div>

      <div className="recommendation-list">

        {visibleRecommendations(restaurants, expanded).map((restaurant, index) => (
          <article
            className="recommendation-card"
            key={restaurant.id ?? index}
          >

            <div className="recommendation-top">

              <div className="recommendation-restaurant-icon">
                🍽️
              </div>

              <div className="recommendation-restaurant-info">
                <span className="recommendation-label">
                  MATCHED FOR YOU
                </span>

                <h3>{restaurant.name || "Restaurant"}</h3>
                <p>{restaurant.cuisine || "Delicious food"}</p>
              </div>

              <div className="recommendation-rating">
                ⭐ {restaurant.rating ?? "New"}
              </div>

            </div>

            <div className="recommendation-meta">
              {restaurant.city && <span>📍 {restaurant.city}</span>}

              {restaurant.estimated_eta_minutes != null && (
                <span>🕒 {restaurant.estimated_eta_minutes} min</span>
              )}

              <span>
                {restaurant.is_open ? "🟢 Open" : "🔴 Closed"}
              </span>
            </div>

            {restaurant.description && (
              <p className="recommendation-description">
                {restaurant.description}
              </p>
            )}

            <div className="recommended-dishes">
              <h4>Recommended dishes</h4>

              {Array.isArray(restaurant.matching_dishes) &&
                restaurant.matching_dishes.length > 0 ? (
                (expanded ? restaurant.matching_dishes : restaurant.matching_dishes.slice(0, 3)).map((dish) => (
                  <div className="recommended-dish" key={dish.id}>

                    <div className="recommended-dish-icon">
                      🍛
                    </div>

                    <div className="dish-information">
                      <strong>{dish.name}</strong>

                      <span>
                        ₹{dish.price}
                        {dish.veg_type ? ` · ${dish.veg_type}` : ""}
                      </span>

                      <div className="dish-tags">
                        {dish.allergen_info_verified !== true && (
                          <small>Allergen information unverified</small>
                        )}
                        {dish.jain_friendly && (
                          <small>🌿 Jain friendly</small>
                        )}

                        {dish.spice_level && (
                          <small>🌶️ {dish.spice_level}</small>
                        )}

                        {dish.prep_minutes != null && (
                          <small>⏱ {dish.prep_minutes} min</small>
                        )}
                      </div>
                    </div>

                    <button
                      className="add-to-cart-button"
                      onClick={() => addToCart(dish)}
                      disabled={
                        addingDishId === dish.id || !restaurant.is_open
                      }
                    >
                      {addingDishId === dish.id
                        ? "Adding..."
                        : restaurant.is_open
                          ? "+ Add"
                          : "Closed"}
                    </button>

                  </div>
                ))
              ) : (
                <p className="no-dishes">
                  {restaurant.allergen_verification_pending
                    ? "Allergen information is unverified. No dishes can be recommended for your restrictions."
                    : "No matching dishes available for this restaurant."}
                </p>
              )}

            </div>

          </article>
        ))}

      </div>

      {hasMore && (
        <button type="button" className="secondary-button" onClick={() => setExpanded(!expanded)}>
          {expanded ? "Show less" : "Show more recommendations"}
        </button>
      )}
    </section>
  );
}

export default App;
