# Copyright (c) 2026-2027 offish

from flask import Flask, redirect, request

from express.gui import Panel
from express.types import SKU

app = Flask(__name__)
panel = Panel()


@app.route("/")
def dashboard() -> str:
    return panel.get_dashboard()


@app.route("/items")
def items() -> str:
    return panel.get_items()


@app.route("/item/<sku>")
def item_info(sku: SKU) -> str:
    return panel.get_item_info(sku)


@app.route("/add", methods=["POST"])
def add() -> str:
    panel.add_item(request)
    return redirect("/items")


@app.route("/autoprice/<sku>")
def autoprice(sku: SKU) -> str:
    panel.autoprice_item(sku)
    return redirect("/items")


@app.route("/edit", methods=["POST"])
def edit() -> str:
    panel.edit_item(request)
    return redirect("/items")


@app.route("/delete/<sku>")
def delete(sku: SKU) -> str:
    panel.database.delete_item(sku)
    return redirect("/items")


@app.route("/trades")
def trades() -> str:
    return panel.get_trades(request)


@app.route("/inventory")
def get_inventory() -> str:
    return panel.get_inventory()


@app.route("/prices/<sku>")
def get_prices(sku: SKU) -> str:
    return panel.get_prices(sku)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5010)
