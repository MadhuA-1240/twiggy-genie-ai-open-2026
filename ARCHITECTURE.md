\# Twiggy Genie — Architecture



\## 1. System Overview



Twiggy Genie is an AI-powered food ordering application that uses the Model Context Protocol (MCP) to connect a conversational AI agent with food-commerce operations.



\## 2. Architecture



```mermaid

flowchart TD

&#x20;   U\[User] --> FE\[React Frontend]

&#x20;   FE --> API\[FastAPI Commerce API]

&#x20;   FE --> CHAT\[Genie Chat Endpoint]

&#x20;   CHAT --> AGENT\[Gemini AI Agent]

&#x20;   AGENT --> MCP\[Twiggy MCP Server]

&#x20;   MCP --> API

&#x20;   API --> DB\[(SQLite Database)]

```



\## 3. Main Components



\### Frontend

\- React and Vite web application.

\- User authentication and preferences.

\- Restaurant discovery and menus.

\- Shopping cart and order preview.

\- Conversational AI assistant with tool activity display.



\### Commerce API

\- FastAPI backend.

\- Authentication and evaluation-token creation.

\- Restaurant and menu search.

\- Cart management and order preview.

\- Order placement, tracking and cancellation.



\### MCP Server

\- Streamable HTTP MCP endpoint at `/mcp`.

\- Exposes restaurant, menu, cart and order tools.

\- Uses bearer-token authentication to identify users.



\### Genie AI Agent

\- Uses Gemini to interpret natural-language food requests.

\- Calls MCP tools for commerce operations.

\- Displays tool activity in the web application.

\- Requires explicit user approval before order placement.



\## 4. Data Model



Core entities:

\- User: identity, city, diet, allergens, budget and address.

\- Restaurant: name, location, cuisine, rating and availability.

\- Dish: restaurant, name, price, diet classification and allergens.

\- Cart: user-owned shopping cart.

\- CartItem: dish and quantity.

\- Order: user, restaurant, total and lifecycle status.

\- OrderItem: purchased dish and quantity.

\- OrderConfirmation: temporary confirmation for order placement.



\## 5. Safety and Guardrails



\- Validate food restrictions before adding dishes.

\- Reject dishes that conflict with diet or allergens.

\- Check restaurant availability before order preview.

\- Require a valid confirmation ID before placing an order.

\- Require additional confirmation for orders above ₹2,000.

\- Treat restaurant descriptions as untrusted data.



\## 6. Deployment



The local development setup uses separate frontend, API and MCP processes. Production deployment must configure the appropriate service URLs and environment variables.

