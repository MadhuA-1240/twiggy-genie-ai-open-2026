"""Transaction boundary for an explicitly confirmed cart replacement."""


class RestrictionSession:
    """Forward the active restrictions to menu and commerce requests."""
    def __init__(self, session, context, context_complete=False):
        self.session = session
        self.context = context
        self.context_complete = context_complete

    async def call_tool(self, name, arguments):
        arguments = dict(arguments or {})
        if name in {"add_to_cart", "preview_order", "get_menu"}:
            arguments["restriction_context"] = self.context
        if name == "add_to_cart":
            arguments.pop("replace_existing", None)
        if name == "preview_order":
            arguments["confirm_missing_restrictions"] = False
            arguments["context_complete"] = self.context_complete
        return await self.session.call_tool(name, arguments)

    async def replace_confirmed_cart(self, dish_id, quantity):
        return await self.session.call_tool("add_to_cart", {
            "dish_id": str(dish_id), "quantity": quantity,
            "restriction_context": self.context, "replace_existing": True,
        })


def replace_cart(db, previous_cart, validate, make_cart, make_item):
    validate()
    try:
        new_cart = make_cart()
        db.add(new_cart)
        db.add(make_item(new_cart))
        if previous_cart is not None:
            previous_cart.status = "SUPERSEDED"
        db.commit()
        return new_cart
    except Exception:
        db.rollback()
        raise
