# React + Vite

This template provides a minimal setup to get React working in Vite with HMR and some ESLint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the ESLint configuration

If you are developing a production application, we recommend using TypeScript with type-aware lint rules enabled. Check out the [TS template](https://github.com/vitejs/vite/tree/main/packages/create-vite/template-react-ts) for information on how to integrate TypeScript and [`typescript-eslint`](https://typescript-eslint.io) in your project.


### Safety and Guardrails

- Explicit confirmation is required before placing an order.
- Budget limits are checked during order preview.
- Allergen information is treated cautiously.
- Dishes with unverified allergen information are not represented as allergen-safe.
- Restaurant and menu descriptions are treated as untrusted data.

### Production Verification

All nine MCP tools were manually tested using MCP Inspector against the deployed production server.

The order lifecycle test used a simulated order and ended with successful cancellation.

**Note:** These results verify the tested MCP operations. They do not imply that every possible user intent or edge case has been tested.