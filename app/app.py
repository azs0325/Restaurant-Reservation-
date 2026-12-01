"""Local restaurant reservation lookups for COMP3278."""

import argparse
import csv
import io
import math
import sqlite3
from contextlib import closing
from dataclasses import dataclass, replace

from flask import Flask, Response, abort, render_template, request, url_for

import db
import queries


MAX_RESULT_ROWS = 500
SQLITE_MAX_INTEGER = 2**63 - 1


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    type: str
    placeholder: str = ""
    hint: str = ""
    required: bool = True
    min: int | None = None
    max: int | None = None
    step: str | None = None
    options: tuple = ()


@dataclass(frozen=True)
class Feature:
    slug: str
    title: str
    description: str
    group: str
    advanced: bool
    fields: tuple[Field, ...]
    sql: str
    columns: tuple[str, ...]


RESTAURANT = Field("restaurant_id", "Restaurant", "select", "Choose a restaurant")
CUSTOMER = Field("email", "Customer", "select", "Choose a customer")
DIETARY_TAG = Field("tag", "Dietary tag", "select", "Choose a tag")
ALLERGEN = Field("allergen", "Allergen", "select", "Choose an allergen")
MIN_PRICE = Field("min_price", "Minimum price", "number", "e.g. 0", min=0, step="any")
MAX_PRICE = Field("max_price", "Maximum price", "number", "e.g. 100", min=0, step="any")
PARTY_SIZE = Field("party_size", "Party size", "number", "e.g. 4", min=1, step="1")
KEYWORD = Field("keyword", "Dish name", "text", "e.g. noodle")
MENU_ITEM_COLUMNS = ("Item ID", "Dish", "Price")
GROUPS = ("Dining", "Reservations", "Operations")

FEATURES = (
    Feature(
        "restaurant-menu", "Restaurant menu", "Browse a restaurant’s dishes from lowest to highest price.",
        "Dining", False, (RESTAURANT,), queries.RESTAURANT_MENU, ("Dish", "Price"),
    ),
    Feature(
        "dietary-tags", "Dietary tags", "Find restaurants that list a specific dietary tag.",
        "Dining", True, (DIETARY_TAG,), queries.RESTAURANTS_BY_DIETARY_TAG, ("Restaurant ID", "Restaurant", "City"),
    ),
    Feature(
        "allergen-filter", "Allergen filter", "Find menu items without a recorded match for the selected allergen.",
        "Dining", True, (RESTAURANT, ALLERGEN), queries.MENU_ITEMS_WITHOUT_ALLERGEN, MENU_ITEM_COLUMNS,
    ),
    Feature(
        "price-range", "Price range", "Find dishes at a restaurant between two prices.",
        "Dining", False, (RESTAURANT, MIN_PRICE, MAX_PRICE), queries.RESTAURANT_MENU_BY_PRICE_RANGE, MENU_ITEM_COLUMNS,
    ),
    Feature(
        "dish-search", "Dish search", "Search dish names across restaurant menus.",
        "Dining", False, (KEYWORD,), queries.SEARCH_DISHES_BY_KEYWORD, ("Item ID", "Restaurant ID", "Dish", "Price"),
    ),
    Feature(
        "customer-bills", "Reservation bills", "See the total for each of a customer’s reservations, including those without orders.",
        "Reservations", True, (CUSTOMER,), queries.CUSTOMER_BILLS, ("Reservation ID", "Restaurant", "Start time", "Total price"),
    ),
    Feature(
        "tables-for-party", "Tables by party size", "Find tables with enough seats for a group at a restaurant.",
        "Reservations", False, (RESTAURANT, PARTY_SIZE), queries.SUITABLE_TABLES_FOR_PARTY, ("Table", "Seats", "Zone"),
    ),
    Feature(
        "untried-items", "Untried dishes", "Find dishes a customer has yet to order in a completed reservation.",
        "Reservations", True, (RESTAURANT, CUSTOMER), queries.UNTRIED_ITEMS_AT_RESTAURANT, MENU_ITEM_COLUMNS,
    ),
    Feature(
        "staff-roster", "Staff roster", "View a restaurant’s staff, roles, and hire dates.",
        "Operations", False, (RESTAURANT,), queries.STAFF_ROSTER_BY_RESTAURANT, ("Staff ID", "Name", "Role", "Hire date"),
    ),
    Feature(
        "unsold-items", "Unsold dishes", "Find dishes that have never been ordered in a completed reservation.",
        "Operations", True, (RESTAURANT,), queries.UNSOLD_MENU_ITEMS_AT_RESTAURANT, MENU_ITEM_COLUMNS,
    ),
)


def load_catalog():
    """Read the fields' choices independently of feature execution."""
    with closing(db.connect()) as connection:
        return {
            field: tuple(connection.execute(sql))
            for field, sql in queries.CATALOG_QUERIES.items()
        }


def parse_value(field, raw):
    if not raw:
        if field.type == "select":
            raise ValueError(f"Choose a {field.label.lower()}.")
        raise ValueError(f"Enter a value for {field.label.lower()}.")

    if field.type == "select":
        selected = next(
            (value for value, _ in field.options if str(value).casefold() == raw.casefold()),
            None,
        )
        if selected is None:
            raise ValueError(f"Choose a {field.label.lower()} from the list.")
        return selected

    if field.name == "party_size":
        if not raw.isascii() or not raw.isdecimal() or len(raw) > 19:
            raise ValueError("Enter a positive whole number.")
        number = int(raw)
        if not 1 <= number <= SQLITE_MAX_INTEGER:
            raise ValueError("Enter a positive whole number the database can store.")
        return number

    if field.type == "number":
        try:
            amount = float(raw)
        except ValueError:
            amount = math.nan
        if not math.isfinite(amount) or amount < 0:
            raise ValueError("Enter a price of zero or more.")
        return amount

    return raw


def prepare_query(feature, values):
    parameters = {}
    errors = {}
    for field in feature.fields:
        try:
            parameters[field.name] = parse_value(field, values[field.name])
            if field.type == "select":
                values[field.name] = str(parameters[field.name])
        except ValueError as exc:
            errors[field.name] = str(exc)

    if errors:
        return parameters, errors

    if feature.slug == "price-range" and parameters["min_price"] > parameters["max_price"]:
        errors["max_price"] = "Maximum price must be at least the minimum price."

    if feature.slug == "dish-search":
        # Treat percent signs, underscores, and backslashes as literal characters.
        keyword = parameters.pop("keyword")
        escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        parameters["keyword_pattern"] = f"%{escaped}%"

    return parameters, errors


def create_app():
    app = Flask(__name__)
    database_error = None
    try:
        catalog = load_catalog()
    except sqlite3.Error:
        catalog = {}
        database_error = f"Run {db.BUILD_COMMAND} from the project folder, then restart the app."

    features = tuple(
        replace(
            feature,
            fields=tuple(
                replace(field, options=catalog.get(field.name, ()))
                for field in feature.fields
            ),
        )
        for feature in FEATURES
    )
    feature_by_slug = {feature.slug: feature for feature in features}
    feature_groups = tuple(
        (group, tuple(feature for feature in features if feature.group == group))
        for group in GROUPS
    )

    @app.context_processor
    def navigation_context():
        return {
            "features": features,
            "feature_groups": feature_groups,
            "database_ready": database_error is None,
            "database_error": database_error,
        }

    @app.get("/")
    def index():
        return render_template("index.html", feature=None)

    @app.get("/feature/<slug>")
    def feature(slug):
        selected = feature_by_slug.get(slug)
        if selected is None:
            abort(404)

        submitted = bool(request.args)
        values = {field.name: request.args.get(field.name, "").strip() for field in selected.fields}
        errors = {}
        rows = []
        error = database_error
        status = 503 if error else 200

        if submitted and error is None:
            parameters, errors = prepare_query(selected, values)
            if errors:
                status = 400
            else:
                try:
                    with closing(db.connect()) as connection:
                        rows = connection.execute(selected.sql, parameters).fetchmany(MAX_RESULT_ROWS + 1)
                except sqlite3.Error:
                    app.logger.exception("Failed to run lookup %s", selected.slug)
                    error = "The database could not run this lookup. Rebuild it if the problem persists."
                    status = 503

        truncated = len(rows) > MAX_RESULT_ROWS
        rows = rows[:MAX_RESULT_ROWS]
        sort = request.args.get("sort", type=int)
        order = "desc" if request.args.get("order") == "desc" else "asc"
        if sort is not None and 0 <= sort < len(selected.columns):
            def sort_key(row):
                value = row[sort]
                return (value is None, value.casefold() if isinstance(value, str) else value)
            rows.sort(key=sort_key, reverse=order == "desc")
        else:
            sort = None

        if request.args.get("download") == "csv" and not (error or errors):
            output = io.StringIO(newline="")
            writer = csv.writer(output)
            writer.writerow(selected.columns)
            writer.writerows(rows)
            return Response("\ufeff" + output.getvalue(), mimetype="text/csv",
                            headers={"Content-Disposition": f'attachment; filename="{slug}.csv"'})

        total = len(rows)
        per_page = request.args.get("per_page", 10, type=int)
        if per_page not in (10, 25, 50):
            per_page = 10
        pages = max(1, math.ceil(total / per_page))
        page = max(1, min(request.args.get("page", 1, type=int), pages))

        def result_url(**changes):
            return url_for("feature", slug=slug, **{
                **values, "sort": sort, "order": order, "per_page": per_page, **changes,
            })

        return render_template(
            "feature.html",
            feature=selected,
            values=values,
            rows=rows[(page - 1) * per_page:page * per_page],
            columns=selected.columns,
            error=error,
            field_errors=errors,
            submitted=submitted,
            truncated=truncated,
            total=total, page=page, pages=pages, per_page=per_page,
            sort=sort, order=order, result_url=result_url,
        ), status

    @app.errorhandler(404)
    def not_found(_error):
        return render_template(
            "error.html",
            feature=None,
            error_title="Page not found",
            error="Choose a lookup from the menu or return to the overview.",
        ), 404

    return app


app = create_app()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5050)
    arguments = parser.parse_args()
    app.run(host="127.0.0.1", port=arguments.port)
