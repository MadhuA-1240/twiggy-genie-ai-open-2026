\# Twiggy Genie 🍽️



\*\*AI-powered food ordering through natural conversation and the Model Context Protocol (MCP).\*\*



Twiggy Genie lets users discover restaurants, explore menus, manage their cart and prepare food orders using a conversational AI assistant.



\## Key Features



\- User signup, login and Google authentication.

\- Restaurant discovery and menu browsing.

\- Natural-language food search through the Genie assistant.

\- Diet and allergen-aware food recommendations.

\- User-specific shopping carts.

\- Order previews with temporary confirmation IDs.

\- Explicit approval before placing an order.

\- MCP tool integration with visible tool activity.

\- Order tracking and cancellation endpoints.



\## Technology Stack



| Component | Technology |

|---|---|

| Frontend | React, Vite |

| Backend | Python, FastAPI |

| AI | Google Gemini |

| AI Integration | Model Context Protocol |

| Database | SQLite |

| API | REST |



\## MCP Tools


1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `clear_cart`
6. `preview_order`
7. `place_order`
8. `track_order`
9. `cancel_order`


Order placement requires a valid confirmation ID. Additional confirmation is required for orders above ₹2,000.



\## Safety



\- Diet restrictions are checked before adding dishes.

\- Allergen conflicts are rejected.

\- Restaurant availability is checked before order preview.

\- Order placement requires explicit confirmation.

\- Restaurant descriptions are treated as untrusted content.



\## Dataset



\- 120 restaurants across six cities.

\- 3,000 dishes.

\- 40 sample user intents.



\## Local Setup



\### Backend



```powershell

cd backend

.\\venv\\Scripts\\Activate.ps1

pip install -r requirements.txt

python -m uvicorn main:app --reload

```



\### MCP Server



From the project root, open another terminal:



```powershell

python backend/mcp\_server/server.py

```



\### Frontend



Open another terminal:



```powershell

cd frontend

npm install

npm run dev

```



Open the local URL displayed by Vite.



\## Environment Variables



Use the `.env.example` templates to create your local environment files. Add your own Gemini and Google OAuth credentials. Never commit real API keys or secrets.



\## Evaluation



Run the evaluation script while the backend is running:



```powershell

cd backend

python evaluate.py

```



The script processes the supplied sample intents and saves its results under `evaluation/`.



HTTP success does not guarantee semantic task success. Review the individual results and verify constraint handling separately.



\## Project Documentation



See \[ARCHITECTURE.md](ARCHITECTURE.md) for the architecture, components, data model and guardrails.



\## AI Usage



AI assistance was used for implementation guidance, debugging, documentation and testing. The application was integrated and tested locally and in the deployed Vercel production environment.


\## Project



AccioJob India AI Open — Round 2, AI Engineer Build Challenge.


## Production MCP Verification

**Date:** 27 December 2026  
**Environment:** Vercel Production  
**Testing tool:** MCP Inspector

### MCP Tool Test Results

| MCP Tool | Result |
|---|---|
| search_restaurants | PASS |
| get_menu | PASS |
| add_to_cart | PASS |
| view_cart | PASS |
| preview_order | PASS |
| clear_cart | PASS |
| place_order | PASS |
| track_order | PASS |
| cancel_order | PASS |

**Result: 9 of 9 MCP tools tested successfully.**

### End-to-End Order Lifecycle

A complete simulated order workflow was tested:

1. Restaurant search.
2. Menu retrieval.
3. Add dish to cart.
4. View cart.
5. Generate order preview.
6. Explicit confirmation before order placement.
7. Place simulated order.
8. Retrieve order status.
9. Cancel simulated order.

### Test Order

- Restaurant: Chaat Hub 1
- Dish: Medu Vada
- Quantity: 1
- Total: ₹286
- Budget: ₹500
- Placement status: PLACED
- Final status: CANCELLED

### Safety Observations

- Order preview generated a confirmation ID.
- Order placement required that confirmation ID.
- The order was within the configured budget.
- Allergen information was marked unverified for the tested dish.
- Unverified allergen information must not be represented as allergen-safe.

These tests verify the listed operations and this specific workflow, not every possible edge case.

