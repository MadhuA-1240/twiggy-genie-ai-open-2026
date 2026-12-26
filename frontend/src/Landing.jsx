
import React, { useState } from "react";
import "./Landing.css";

const ASSETS = "/twiggy-assets/";

const collections = [
    {
        title: "Comfort Food",
        tag: "FEEL-GOOD FAVOURITES",
        description: "The familiar flavours that always make your day better.",
        image: "feature-personal-food.jpg"
    },
    {
        title: "Fresh & Feel-Good",
        tag: "FRESH AND BALANCED",
        description: "Fresh, balanced meals that make eating well enjoyable.",
        image: "feature-food-fit.jpg"
    },
    {
        title: "Biryani Love",
        tag: "RICH IN FLAVOUR",
        description: "A little spice, a lot of flavour and every bite worth it.",
        image: "feature-ordering.jpg"
    }
];

const categories = [
    { name: "Biryani", icon: "🍛", note: "Full of flavour", image: "feature-ordering.jpg" },
    { name: "Pizza", icon: "🍕", note: "Cheesy favourites", image: "feature-personal-food.jpg" },
    { name: "South Indian", icon: "🥘", note: "Comfort classics", image: "feature-food-fit.jpg" },
    { name: "Burgers", icon: "🍔", note: "Big cravings", image: "feature-personal-food.jpg" },
    { name: "Desserts", icon: "🍰", note: "Sweet moments", image: "feature-ordering.jpg" },
    { name: "Healthy", icon: "🥗", note: "Fresh choices", image: "feature-food-fit.jpg" }
];

function Header({ page, setPage, onLogin, onGetStarted }) {
    const links = [
        { id: "discover", label: "Discover" },
        { id: "how", label: "How it works" },
        { id: "why", label: "Why Twiggy" }
    ];

    return (
        <header className="tg-nav">
            <button className="tg-logo" type="button" onClick={() => setPage("home")}>
                <span className="tg-logo-mark">t</span>
                <span>twiggy <b>genie</b></span>
            </button>

            <nav className="tg-nav-links">
                {links.map(link => (
                    <button
                        key={link.id}
                        type="button"
                        className={page === link.id ? "tg-nav-active" : ""}
                        onClick={() => setPage(link.id)}
                    >
                        {link.label}
                    </button>
                ))}
            </nav>

            <div className="tg-nav-actions">
                <button className="tg-login" type="button" onClick={onLogin}>
                    Sign in
                </button>
                <button className="tg-nav-cta" type="button" onClick={onGetStarted}>
                    Enter Twiggy <span>↗</span>
                </button>
            </div>
        </header>
    );
}

function Footer({ setPage, onLogin, onGetStarted }) {
    return (
        <footer className="tg-footer">
            <div className="tg-footer-main">
                <div className="tg-footer-brand">
                    <button className="tg-logo tg-footer-logo" type="button" onClick={() => setPage("home")}>
                        <span className="tg-logo-mark">t</span>
                        <span>twiggy <b>genie</b></span>
                    </button>
                    <p>
                        Good food should feel personal.
                        Discover meals that match your taste,
                        preferences and everyday mood.
                    </p>
                </div>

                <div className="tg-footer-column">
                    <strong>EXPLORE</strong>
                    <button onClick={() => setPage("home")}>Home</button>
                    <button onClick={() => setPage("discover")}>Discover</button>
                    <button onClick={() => setPage("how")}>How it works</button>
                    <button onClick={() => setPage("why")}>Why Twiggy</button>
                </div>

                <div className="tg-footer-column">
                    <strong>YOUR EXPERIENCE</strong>
                    <button onClick={() => setPage("discover")}>Explore food</button>
                    <button onClick={onGetStarted}>Meet your genie</button>
                    <button onClick={onGetStarted}>Get started</button>
                </div>

                <div className="tg-footer-column">
                    <strong>GET STARTED</strong>
                    <button onClick={onLogin}>Sign in</button>
                    <button onClick={onGetStarted}>Create account ↗</button>
                    <span>Made with care for food lovers.</span>
                </div>
            </div>

            <div className="tg-footer-bottom">
                <span>© 2026 TWIGGY GENIE</span>
                <span>GOOD FOOD. BETTER DECISIONS.</span>
            </div>
        </footer>
    );
}

function SectionLabel({ children }) {
    return (
        <span className="tg-section-label">
            <span className="tg-eyebrow-dot" />
            {children}
        </span>
    );
}

function HomePage({ setPage, onGetStarted }) {
    return (
        <>
            <section className="tg-hero">
                <div className="tg-hero-content">
                    <span className="tg-eyebrow">
                        <span className="tg-eyebrow-dot" />
                        A LITTLE MAGIC. A LOT OF FLAVOUR.
                    </span>

                    <h1>
                        Good food.<br />
                        Great <em>moods.</em>
                    </h1>

                    <p className="tg-hero-description">
                        Not another endless food scroll. Your food genie
                        helps you discover meals that match your cravings,
                        preferences and budget.
                    </p>

                    <div className="tg-hero-buttons">
                        <button className="tg-primary-btn" onClick={onGetStarted}>
                            Find my happy plate <span>↗</span>
                        </button>

                        <button className="tg-secondary-link" onClick={() => setPage("discover")}>
                            Explore food <span>→</span>
                        </button>
                    </div>

                    <div className="tg-hero-trust">
                        <span>✳</span>
                        YOUR CRAVINGS. YOUR CHOICES. YOUR WAY.
                    </div>
                </div>

                <div className="tg-hero-visual">
                    <div className="tg-hero-main-image">
                        <img src={`${ASSETS}hero-friends.jpg`} alt="Friends enjoying a meal together" />
                    </div>

                    <div className="tg-hero-small-image">
                        <img src={`${ASSETS}feature-personal-food.jpg`} alt="Delicious food selection" />
                    </div>

                    <div className="tg-floating-note">
                        <span className="tg-note-icon">✳</span>
                        <div>
                            <strong>Your food, your way</strong>
                            <small>Made around your preferences</small>
                        </div>
                    </div>

                    <span className="tg-image-caption">GOOD FOOD, GOOD COMPANY</span>
                </div>

                <div className="tg-hero-bottom">
                    <span>PERSONALISED DISCOVERY</span>
                    <span>SMARTER FOOD CHOICES</span>
                    <span>MADE FOR YOUR MOOD</span>
                </div>
            </section>

            <section className="tg-home-preview">
                <div>
                    <SectionLabel>A BETTER WAY TO CHOOSE</SectionLabel>
                    <h2>Food that feels <em>right.</em></h2>
                    <p>
                        Tell Twiggy what you love. Discover food that
                        works with your taste, budget and preferences.
                    </p>
                </div>

                <button className="tg-primary-btn" onClick={() => setPage("why")}>
                    Discover the Twiggy difference <span>→</span>
                </button>
            </section>

            <section className="tg-home-collections">
                <div className="tg-discover-heading">
                    <div>
                        <SectionLabel>MADE FOR EVERY CRAVING</SectionLabel>
                        <h2>A taste for <em>every mood.</em></h2>
                    </div>
                    <button className="tg-secondary-link" onClick={() => setPage("discover")}>
                        Discover all <span>→</span>
                    </button>
                </div>

                <div className="tg-collection-grid">
                    {collections.map((item, index) => (
                        <article className="tg-collection-card" key={item.title}>
                            <div className="tg-collection-image">
                                <img src={`${ASSETS}${item.image}`} alt={item.title} />
                                <span className="tg-collection-number">0{index + 1}</span>
                            </div>
                            <div className="tg-collection-details">
                                <span>{item.tag}</span>
                                <h3>{item.title}</h3>
                                <p>{item.description}</p>
                                <button onClick={() => setPage("discover")}>Explore collection →</button>
                            </div>
                        </article>
                    ))}
                </div>
            </section>

            <section className="tg-home-cta">
                <div>
                    <SectionLabel>YOUR NEXT MEAL STARTS HERE</SectionLabel>
                    <h2>Ready to meet your <em>food genie?</em></h2>
                    <p>Let's find something delicious for you.</p>
                </div>
                <button className="tg-primary-btn" onClick={onGetStarted}>
                    Get started <span>↗</span>
                </button>
            </section>
        </>
    );
}

function DiscoverPage({ onGetStarted }) {
    return (
        <section className="tg-page tg-discover">

            <div className="tg-mood-ribbon">
                <span>✳ A WORLD OF FLAVOUR</span>
                <div className="tg-mood-tags">
                    <span>🍕 Something cheesy</span>
                    <span>🍛 Feeling spicy</span>
                    <span>🍰 A little sweet</span>
                </div>
            </div>

            <div className="tg-page-intro">
                <SectionLabel>FIND YOUR NEXT FAVOURITE</SectionLabel>
                <h1>Discover something <em>delicious.</em></h1>
                <p>
                    From everyday comfort food to exciting new flavours,
                    find something that matches your mood.
                </p>
            </div>

            <div className="tg-discover-heading">
                <div>
                    <SectionLabel>EXPLORE BY CRAVING</SectionLabel>
                    <h2>What sounds <em>good?</em></h2>
                </div>
            </div>

            <div className="tg-category-list">
                {categories.map(category => (
                    <button
                        className="tg-category"
                        key={category.name}
                        onClick={onGetStarted}
                        style={{
                            backgroundImage: `linear-gradient(180deg, transparent 15%, rgba(15, 35, 25, .9) 100%), url("${ASSETS}${category.image}")`
                        }}
                    >
                        <span>{category.icon}</span>
                        <strong>{category.name}</strong>
                        <small>{category.note}</small>
                    </button>
                ))}
            </div>

            <div className="tg-discover-heading">
                <div>
                    <SectionLabel>CURATED FOR YOUR CRAVINGS</SectionLabel>
                    <h2>Explore our <em>collections.</em></h2>
                </div>
                <p>A little inspiration for whatever you're in the mood for.</p>
            </div>

            <div className="tg-collection-grid">
                {collections.map((item, index) => (
                    <article className="tg-collection-card" key={item.title}>
                        <div className="tg-collection-image">
                            <img src={`${ASSETS}${item.image}`} alt={item.title} />
                            <span className="tg-collection-number">0{index + 1}</span>
                            <button
                                className="tg-collection-arrow"
                                onClick={onGetStarted}
                                aria-label={`Explore ${item.title}`}
                            >
                                ↗
                            </button>
                        </div>
                        <div className="tg-collection-details">
                            <span>{item.tag}</span>
                            <h3>{item.title}</h3>
                            <p>{item.description}</p>
                            <button onClick={onGetStarted}>Explore food →</button>
                        </div>
                    </article>
                ))}
            </div>

            <div className="tg-discover-footer">
                <span>YOUR NEXT FAVOURITE MEAL IS WAITING.</span>
                <button onClick={onGetStarted}>Explore all food ↗</button>
            </div>
        </section>
    );
}

function HowPage({ onGetStarted }) {
    const steps = [
        {
            number: "01",
            icon: "💬",
            title: "Tell us what you're craving",
            description: "Share your mood, food preferences, budget and what you'd love to eat."
        },
        {
            number: "02",
            icon: "✨",
            title: "Discover your matches",
            description: "Twiggy helps find suitable meals based on your choices and requirements."
        },
        {
            number: "03",
            icon: "🛍️",
            title: "Choose and order",
            description: "Review your selection, check your cart and confirm when you're ready."
        }
    ];

    return (
        <section className="tg-page tg-how">
            <div className="tg-mood-ribbon tg-how-ribbon">
                <span>✳ YOUR FOOD JOURNEY</span>
                <div className="tg-mood-tags">
                    <span>01 · Tell us</span>
                    <span>02 · Discover</span>
                    <span>03 · Enjoy</span>
                </div>
            </div>

            <div className="tg-page-intro">
                <SectionLabel>FOOD DISCOVERY, MADE SIMPLE</SectionLabel>
                <h1>Three steps to <em>happy eating.</em></h1>
                <p>
                    Less searching. Better choices. A food experience
                    that starts with what you actually want.
                </p>
            </div>

            <div className="tg-steps">
                {steps.map((step, index) => (
                    <React.Fragment key={step.number}>
                        <article className="tg-step">
                            <span className="tg-step-number">STEP {step.number}</span>
                            <div className="tg-step-icon">{step.icon}</div>
                            <h3>{step.title}</h3>
                            <p>{step.description}</p>
                        </article>
                        {index !== steps.length - 1 && (
                            <div className="tg-step-connector">→</div>
                        )}
                    </React.Fragment>
                ))}
            </div>

            <div className="tg-how-cta">
                <h2>That's it. Your next meal is <em>closer.</em></h2>
                <button className="tg-primary-btn" onClick={onGetStarted}>
                    Start exploring <span>↗</span>
                </button>
            </div>
        </section>
    );
}

function WhyPage({ onGetStarted }) {
    const features = [
        {
            icon: "♡",
            title: "Your preferences matter",
            description: "Discover meals with your dietary choices and ingredients you want to avoid in mind."
        },
        {
            icon: "₹",
            title: "Choices that respect your budget",
            description: "Set your spending limit and find food options that work for your pocket."
        },
        {
            icon: "⌖",
            title: "Made for your location",
            description: "Explore restaurant options based on your selected city and delivery needs."
        }
    ];

    return (
        <>
            <section className="tg-page tg-promise">

                <div className="tg-promise-layout">

                    <div className="tg-promise-heading">
                        <SectionLabel>THE TWIGGY DIFFERENCE</SectionLabel>

                        <h1>
                            Your food.<br />
                            Your rules.<br />
                            <em>Your Twiggy.</em>
                        </h1>

                        <p>
                            Food discovery should fit your life, not the other
                            way around. Twiggy makes your preferences part of
                            every choice.
                        </p>
                    </div>

                    <div className="tg-promise-visual">
                        <img
                            src={`${ASSETS}feature-personal-food.jpg`}
                            alt="A delicious personalised food experience"
                        />

                        <div className="tg-promise-floating-card">
                            <span className="tg-promise-floating-icon">✳</span>
                            <div>
                                <strong>Made around you.</strong>
                                <small>Your taste. Your budget. Your choices.</small>
                            </div>
                        </div>

                        <span className="tg-promise-photo-caption">
                            GOOD FOOD SHOULD FEEL PERSONAL
                        </span>
                    </div>

                </div>

                <div className="tg-promise-items">
                    {features.map(feature => (
                        <article className="tg-promise-card" key={feature.title}>
                            <span className="tg-promise-icon">{feature.icon}</span>
                            <h3>{feature.title}</h3>
                            <p>{feature.description}</p>
                        </article>
                    ))}
                </div>
            </section>

            <section className="tg-genie-section">
                <div className="tg-genie-image">
                    <img src={`${ASSETS}feature-personal-food.jpg`} alt="A personalised food experience" />
                    <span className="tg-genie-image-label">A SMARTER WAY TO FIND YOUR NEXT MEAL</span>
                </div>

                <div className="tg-genie-content">
                    <SectionLabel>MEET YOUR FOOD COMPANION</SectionLabel>
                    <h2>A little help from your <em>genie.</em></h2>
                    <p>
                        Twiggy brings your food preferences and ordering
                        journey together. Find options, explore menus,
                        manage your cart and review your order before
                        confirming it.
                    </p>

                    <div className="tg-chat-preview">
                        <div className="tg-chat-top">
                            <span className="tg-chat-avatar">t</span>
                            <div>
                                <strong>Twiggy Genie</strong>
                                <small><span /> Your food companion</small>
                            </div>
                            <span className="tg-chat-sparkle">✳</span>
                        </div>

                        <div className="tg-chat-body">
                            <div className="tg-chat-message">Hey! What are you in the mood for today?</div>
                            <div className="tg-chat-user">Something tasty within my budget!</div>
                            <div className="tg-chat-message">Let's find something you'll love. ✨</div>
                        </div>

                        <div className="tg-chat-input">
                            <span>Tell Twiggy what you're craving...</span>
                            <button type="button" aria-label="Send">↗</button>
                        </div>
                    </div>

                    <button className="tg-primary-btn" onClick={onGetStarted}>
                        Meet your genie <span>↗</span>
                    </button>
                </div>
            </section>

            <section className="tg-why-bottom">
                <div>
                    <SectionLabel>READY WHEN YOU ARE</SectionLabel>
                    <h2>Make your next food choice a <em>good one.</em></h2>
                </div>
                <button className="tg-primary-btn" onClick={onGetStarted}>
                    Get started <span>↗</span>
                </button>
            </section>
        </>
    );
}

export default function Landing({ onGetStarted, onLogin }) {
    const [page, setPage] = useState("home");

    function navigate(nextPage) {
        setPage(nextPage);
        window.scrollTo({ top: 0, behavior: "instant" });
    }

    return (
        <main className="twiggy-home">
            <Header
                page={page}
                setPage={navigate}
                onLogin={onLogin}
                onGetStarted={onGetStarted}
            />

            {page !== "home" && (
                <div className="tg-back-home-wrap">
                    <button className="tg-back-home" onClick={() => navigate("home")}>
                        ← Back to Home
                    </button>
                </div>
            )}

            {page === "home" && (
                <HomePage setPage={navigate} onGetStarted={onGetStarted} />
            )}

            {page === "discover" && (
                <DiscoverPage onGetStarted={onGetStarted} />
            )}

            {page === "how" && (
                <HowPage onGetStarted={onGetStarted} />
            )}

            {page === "why" && (
                <WhyPage onGetStarted={onGetStarted} />
            )}

            <Footer
                setPage={navigate}
                onLogin={onLogin}
                onGetStarted={onGetStarted}
            />
        </main>
    );
}
