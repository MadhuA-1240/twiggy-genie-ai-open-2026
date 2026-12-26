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



1\. `search\_restaurants`

2\. `get\_menu`

3\. `add\_to\_cart`

4\. `view\_cart`

5\. `preview\_order`

6\. `place\_order`

7\. `track\_order`

8\. `cancel\_order`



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



AI assistance was used for implementation guidance, debugging, documentation and testing. The application was integrated and tested locally.



\## Project



AccioJob India AI Open — Round 2, AI Engineer Build Challenge.

