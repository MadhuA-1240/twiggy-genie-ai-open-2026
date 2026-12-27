from contextvars import ContextVar

import requests
import uvicorn
import os
import json
from mcp.server.fastmcp import FastMCP


# ==================================================
# MCP SERVER CONFIGURATION
# ==================================================

mcp = FastMCP(
    "Twiggy Genie",
    host="0.0.0.0",
    port=8001,
    stateless_http=True
)

API_URL = (
    os.getenv("BACKEND_SERVICE_URL")
    or os.getenv("API_URL")
    or "http://127.0.0.1:8000"
).rstrip("/")

auth_header = ContextVar("auth_header", default=None)


# ==================================================
# AUTHENTICATION MIDDLEWARE
# ==================================================

class AuthHeaderMiddleware:
    """Capture the user's Authorization header."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization")

        token = auth_header.set(
            authorization.decode("utf-8") if authorization else None
        )

        try:
            await self.app(scope, receive, send)
        finally:
            auth_header.reset(token)


def get_auth_headers() -> dict:
    """Forward the authenticated user's token to the backend."""

    authorization = auth_header.get()

    if not authorization:
        raise ValueError(
            "Authentication required. Please provide a Bearer token."
        )

    return {"Authorization": authorization}


# ==================================================
# API REQUEST HELPER
# ==================================================

def api_request(method: str, path: str, **kwargs) -> dict:
    """
    Send a request to the FastAPI backend.

    Preserve backend error details so the chat agent can distinguish
    a restaurant conflict from other cart errors.
    """

    try:
        response = requests.request(
            method=method,
            url=f"{API_URL}{path}",
            headers=get_auth_headers(),
            timeout=20,
            **kwargs
        )

    except requests.RequestException as exc:
        raise RuntimeError(
            f"Could not connect to the Twiggy backend: {exc}"
        ) from exc

    if not response.ok:
        try:
            error_data = response.json()
            if isinstance(error_data, dict):
                detail = (
                    error_data.get("detail")
                    or error_data.get("message")
                    or error_data.get("error")
                    or str(error_data)
                )
            else:
                detail = str(error_data)
        except ValueError:
            detail = response.text.strip() or response.reason

        raise RuntimeError(
            f"Backend returned HTTP {response.status_code}: {detail}"
        )

    if response.content:
        try:
            return response.json()
        except ValueError:
            return {"message": response.text}

    return {"message": "Operation completed successfully."}


# ==================================================
# TOOL 1: SEARCH RESTAURANTS
# ==================================================

@mcp.tool()
def search_restaurants(
    city: str,
    cuisine: str = "",
    veg_only: bool = False,
    max_price: int = 0,
    min_rating: float = 0,
    max_eta: int = 0,
    dish_name: str = "",
    exclude_allergens: list[str] | None = None,
    requested_diet: str = ""
) -> dict:
    """Search restaurants using city, cuisine and filters."""

    params = {"city": city}

    if cuisine:
        params["cuisine"] = cuisine

    if veg_only:
        params["veg_only"] = True

    if max_price > 0:
        params["max_price"] = max_price

    if min_rating > 0:
        params["min_rating"] = min_rating

    if max_eta > 0:
        params["max_eta"] = max_eta

    if dish_name:
        params["dish_name"] = dish_name
    if exclude_allergens:
        params["exclude_allergens"] = exclude_allergens
    if requested_diet:
        params["requested_diet"] = requested_diet

    return api_request(
        "GET",
        "/api/restaurants/search",
        params=params
    )


# ==================================================
# TOOL 2: GET RESTAURANT MENU
# ==================================================

@mcp.tool()
def get_menu(restaurant_id: str, restriction_context: dict | None = None) -> dict:
    """Get the complete menu of a restaurant."""

    return api_request(
        "GET",
        f"/api/restaurants/{restaurant_id}/menu",
        params={"restriction_context": json.dumps(restriction_context)} if restriction_context is not None else {}
    )


# ==================================================
# TOOL 3: ADD DISH TO CART
# ==================================================

@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    restriction_context: dict | None = None,
    replace_existing: bool = False
) -> dict:
    """
    Add a dish to the authenticated user's cart.

    Return backend validation errors as structured data instead of
    raising an MCP tool exception. This allows the chat agent to detect
    a different-restaurant cart conflict and ask the user for permission.
    """

    try:
        result = api_request(
            "POST",
            "/api/cart/items",
            json={
                "dish_id": dish_id,
                "quantity": quantity,
                "restriction_context": restriction_context,
                "replace_existing": replace_existing
            }
        )
        if isinstance(result, dict):
            result.setdefault("success", True)
        return result

    except Exception as exc:
        message = str(exc)

        # Keep the original backend response visible to the chat agent.
        return {
            "success": False,
            "error": message,
            "detail": message,
            "http_status": 400 if "HTTP 400" in message else None,
        }


# ==================================================
# TOOL 4: VIEW CART
# ==================================================

@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's current cart."""

    return api_request(
        "GET",
        "/api/cart"
    )


# ==================================================
# TOOL 5: CLEAR CART
# ==================================================

@mcp.tool()
def clear_cart() -> dict:
    """
    Clear the authenticated user's active cart.

    The chat agent must call this tool only after the user has
    explicitly confirmed that the existing cart can be cleared.
    """

    cart = api_request(
        "GET",
        "/api/cart"
    )

    items = cart.get("items", [])

    if not isinstance(items, list):
        raise ValueError("Could not read the current cart items.")

    if not items:
        return {
            "message": "Cart is already empty.",
            "removed_count": 0,
            "items": []
        }

    # Use the backend's cart-level DELETE endpoint.
    result = api_request(
        "DELETE",
        "/api/cart"
    )

    # Verify that the cart is empty before reporting success.
    updated_cart = api_request(
        "GET",
        "/api/cart"
    )

    remaining_items = updated_cart.get("items", [])

    if remaining_items:
        raise RuntimeError(
            "The backend did not clear every cart item. "
            "Please check the cart before continuing."
        )

    return {
        "message": "Cart cleared successfully.",
        "removed_count": len(items),
        "removed_items": items,
        "clear_result": result,
        "remaining_items": remaining_items,
        "total": updated_cart.get("total", 0)
    }


# ==================================================
# TOOL 6: PREVIEW ORDER
# ==================================================

@mcp.tool()
def preview_order(restriction_context: dict | None = None,
                  confirm_missing_restrictions: bool = False,
                  context_complete: bool = False) -> dict:
    """Preview the cart and generate an order confirmation ID."""

    return api_request(
        "POST",
        "/api/orders/preview",
        json={"restriction_context": restriction_context,
              "confirm_missing_restrictions": confirm_missing_restrictions,
              "context_complete": context_complete}
    )


# ==================================================
# TOOL 7: PLACE ORDER
# ==================================================

@mcp.tool()
def place_order(
    confirmation_id: str,
    confirm_over_budget: bool = False,
    restriction_context: dict | None = None,
    confirm_order: bool = False
) -> dict:
    """Place an order using a valid confirmation ID.

    Never call this without explicit user approval.
    """

    return api_request(
        "POST",
        "/api/orders/place",
        json={
            "confirmation_id": confirmation_id,
            "confirm_over_budget": confirm_over_budget,
            "confirm_order": confirm_order,
            "restriction_context": restriction_context
        }
    )


# ==================================================
# TOOL 8: TRACK ORDER
# ==================================================

@mcp.tool()
def track_order(order_id: str) -> dict:
    """Track an order belonging to the current user."""

    return api_request(
        "GET",
        f"/api/orders/{order_id}"
    )


# ==================================================
# TOOL 9: CANCEL ORDER
# ==================================================

@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """Cancel an eligible order belonging to the current user."""

    return api_request(
        "POST",
        f"/api/orders/{order_id}/cancel"
    )


# ==================================================
# MCP APPLICATION
# ==================================================

app = mcp.streamable_http_app()

app.add_middleware(AuthHeaderMiddleware)


# ==================================================
# START MCP SERVER LOCALLY
# ==================================================

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8001
    )
