# Restaurant Reservations Group 33

A read-only restaurant lookup app for HKU COMP3278. Browse menus and dietary tags, check table capacity and reservation bills, and look up staff and ordering history using the sample database.

## Setup

Use Python 3.10 or newer and the SQLite command-line tool. Run the following from the project folder.

1. Create and activate a virtual environment.

   **macOS or Linux**

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   **Windows PowerShell**

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install the dependencies.

   ```sh
   python -m pip install -r requirements.txt
   ```

3. Start the app using one command.

   ```sh
   python app/app.py
   ```

   Open [http://127.0.0.1:5050](http://127.0.0.1:5050) in a browser. The app runs locally and requires no account or external service.

## Build the database

The included `database/app.db` was built from `database/schema.sql` and `database/seed.sql`. After changing either SQL file, stop the app, run the course build command from the project folder, then restart it.

```sh
sqlite3 -bail :memory: ".read database/build.sql"
```

If `sqlite3` is unavailable on Windows, place `sqlite3.exe` in the project folder and use `.\sqlite3.exe` in place of `sqlite3` above.

## Try the app

- Open **Restaurant menu** and select **Golden Lotus** to see its dishes sorted by price.
- Open **Dietary tags** and select **Vegan** to find **Green Fork** using a join.
- Open **Dish search** and enter **noodle** to find **Wonton Noodle Soup**.

Click a result column heading to sort, choose 10/25/50 rows per page and click **Apply**, or use **Download CSV** to export all returned rows (up to 500), including other pages. These controls work without JavaScript.

## Implementation

This is the project’s Option B Flask app. Each feature runs one parameterized result query from [`app/queries.py`](app/queries.py) against `database/app.db`. The app opens SQLite in read-only mode. See the [ER diagram](er_diagram.png) and [schema](database/schema.sql) for the database design.
