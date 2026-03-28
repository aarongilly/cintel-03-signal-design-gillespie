"""
signal_design_dj.py

Author: Aaron Gillespie
Date: 2026-03

Data Journal Data

- Data is taken my own data journal, where I record observations about a system over time.
- The data is structured and static for this example.
- Each row representes the aggregation of behavioral data over one month.

Purpose

- Read Data Journal metrics from a CSV (comma-separated values) file.
- Design useful signals from the raw measurements.
- Save the resulting signals as a new CSV artifact.
- Log the pipeline process to assist with debugging and transparency.

Questions to Consider

- What should we measure to understand personal & systemic behavior?
- Which signals are more informative than the raw input values?
- How can derived signals help us detect problems more clearly?

Paths (relative to repo root)

    INPUT FILE: data/dj_months.csv
    OUTPUT FILE: artifacts/signals_dj.csv

Terminal command to run this file from the root project folder

    uv run python -m cintel.signal_design_dj
"""

# === DECLARE IMPORTS (packages we will use in this project) ===

# First from the Python standard library (no installation needed)
import logging
from pathlib import Path
from typing import Final

import polars as pl
from datafun_toolkit.logger import get_logger, log_header, log_path

# === CONFIGURE LOGGER ONCE PER MODULE (FILE) ===

LOG: logging.Logger = get_logger("P3", level="DEBUG")

# === DECLARE GLOBAL CONSTANTS FOR FOLDER PATHS (directories) ===

ROOT_DIR: Final[Path] = Path.cwd()
DATA_DIR: Final[Path] = ROOT_DIR / "data"
ARTIFACTS_DIR: Final[Path] = ROOT_DIR / "artifacts"

# === DECLARE GLOBAL CONSTANTS FOR FILE PATHS ===

DATA_FILE: Final[Path] = DATA_DIR / "dj_months.csv"
OUTPUT_FILE: Final[Path] = ARTIFACTS_DIR / "signals_dj.csv"


# === DEFINE THE MAIN FUNCTION ===


def main() -> None:
    """Run the pipeline.

    log_header() logs a standard run header.
    log_path() logs repo-relative paths (privacy-safe).
    """
    log_header(LOG, "CINTEL")

    LOG.info("========================")
    LOG.info("START main()")
    LOG.info("========================")

    # Log the constants to help with debugging and transparency.
    log_path(LOG, "ROOT_DIR", ROOT_DIR)
    log_path(LOG, "DATA_FILE", DATA_FILE)
    log_path(LOG, "OUTPUT_FILE", OUTPUT_FILE)

    # Call the mkdir() method to ensure it exists
    # The parents=True argument allows it to create any necessary parent directories.
    # The exist_ok=True argument prevents an error if the directory already exists.
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    log_path(LOG, "ARTIFACTS_DIR", ARTIFACTS_DIR)

    # ----------------------------------------------------
    # STEP 1: READ CSV DATA FILE INTO A POLARS DATAFRAME (TABLE)
    # ----------------------------------------------------
    # Polars is great for tabular data.
    # We will use the polars package to
    # read CSV (comma-separated values) files
    # into a two-dimensional table called a DataFrame.

    # Call the Polars library read_csv() method.
    # Pass in (provide) the DATA_FILE path of the CSV file.
    # Name the result "df" as is customary.
    df: pl.DataFrame = pl.read_csv(DATA_FILE)

    # Visually inspect the file in the data/ folder.
    # The DataFrame height attribute returns the number of rows.
    LOG.info(f"Loaded {df.height} Data Journal records")

    # ----------------------------------------------------
    # STEP 2: DESIGN SIGNALS FROM RAW METRICS
    # ----------------------------------------------------
    # Analysts often create derived values that are more useful than
    # the original raw columns alone.
    LOG.info("Designing signals from the raw metrics...")

    # ----------------------------------------------------
    # STEP 2.1: ADD A SIGNAL CALULATING THE NUMBER OF DAYS IN THE MONTH
    # ----------------------------------------------------
    # To begin, we will create a signal that counts the number of days in each month.
    # This is a simple example of a signal that is a new calculation based on the raw data.
    # It is also a useful signal because it provides context for interpreting the other metrics.
    # We can use the pl.col() function to access the "month" column and then
    # apply a transformation to calculate the number of days.
    days_in_month_signal: pl.Expr = (
        pl.col("month")
        .str.to_date("%Y-%m")
        .dt.month_end()
        .dt.day()
        .alias("days_in_month")
    )

    # ----------------------------------------------------
    # STEP 2.2: DEFINE THE TRACKING CONSISTENCY SIGNAL
    # ----------------------------------------------------
    # This creates an expression for:
    #     tracked days / days in month
    # It is only a calculation recipe at this point.
    calculated_tracking_consistency: pl.Expr = pl.col("tracked_days") / pl.col(
        "days_in_month"
    )

    # ----------------------------------------------------
    # STEP 2.3: AGGREGATE ALL FORMS OF MEDIA
    # ----------------------------------------------------
    # This signal sums up the time spent on all forms of media (books, videogames, movies, tv).
    media_signal_recipe: pl.Expr = (
        pl.col("book") + pl.col("videogame") + pl.col("movie") + pl.col("tv")
    ).alias("total_media_consumption_events")

    # ----------------------------------------------------
    # STEP 2.4: CREATE EXTRAPOLATED MEDIA CONSUMPTION
    # ----------------------------------------------------
    # Taking into account the calculated tracking consistency,
    # we can create a signal that estimates the extrapolated
    # media consumption for the month by extrapolating the tracked days to the full month.
    extrapolated_media_signal: pl.Expr = (
        pl.col("total_media_consumption_events") * (1 / pl.col("tracking_consistency"))
    ).alias("extrapolated_media_signal")

    # ----------------------------------------------------
    # STEP 2.5: CREATE EXTRAPOLATED DINING OUT
    # ----------------------------------------------------
    # Taking into account the calculated tracking consistency,
    # we can create a signal that estimates the extrapolated
    # dining out for the month by extrapolating the tracked days to the full month.
    extrapolated_dining_out_signal: pl.Expr = (
        pl.col("dine_out") * (1 / pl.col("tracking_consistency"))
    ).alias("extrapolated_dining_out_signal")

    # ----------------------------------------------------
    # STEP 2.8: APPLY THE SIGNAL RECIPES TO THE DATAFRAME
    # ----------------------------------------------------
    # Now we use with_columns() to apply all the recipes
    # and create a new DataFrame with the added signal columns.
    df_with_signals = (
        df
        # First, add the base signals that only rely on raw data
        .with_columns(
            [
                days_in_month_signal,  # This creates "days_in_month"
                media_signal_recipe,  # This creates "total_media_consumption_events"
            ]
        )
        # Next, add signals that rely on the columns we just created above
        .with_columns(
            [
                calculated_tracking_consistency.alias("tracking_consistency"),
            ]
        )
        # Finally, add signals that rely on tracking_consistency
        .with_columns(
            [
                extrapolated_media_signal,
                extrapolated_dining_out_signal,
            ]
        )
        # Round all numeric columns to 2 decimal places
        .with_columns(
            [
                pl.col("tracking_consistency").round(2),
                pl.col("extrapolated_media_signal").round(2),
                pl.col("extrapolated_dining_out_signal").round(2),
            ]
        )
    )

    LOG.info(
        "Created signal columns: days_in_month, tracking_consistency, total_media_consumption_events, extrapolated_media_signal, extrapolated_dining_out_signal"
    )

    # ----------------------------------------------------
    # STEP 3: SELECT THE COLUMNS WE WANT TO SAVE
    # ----------------------------------------------------
    # Keep the original columns and the new signal columns together.
    # And use the select() method to choose which columns
    # to include in the final output.
    signals_df = df_with_signals.select(
        [
            "month",
            "tracked_days",
            "ave_satisfaction",
            "ave_health",
            "bedtime",
            "wake",
            "sleep_duration",
            "pains",
            "workouts",
            "dine_out",
            "other_outings",
            "drinks",
            "quotes",
            "events",
            "book",
            "tv",
            "movie",
            "videogame",
            "days_in_month",
            "tracking_consistency",
            "total_media_consumption_events",
            "extrapolated_media_signal",
            "extrapolated_dining_out_signal",
        ]
    )

    LOG.info(f"Enhanced signals table has {signals_df.height} rows")

    # ----------------------------------------------------
    # STEP 4: SAVE THE SIGNALS TABLE AS AN ARTIFACT
    # ----------------------------------------------------
    # We call generated files artifacts.
    # Use the write_csv() method to save the signals_df DataFrame
    # as a CSV file at the OUTPUT_FILE path.
    signals_df.write_csv(OUTPUT_FILE)
    LOG.info(f"Wrote signals file: {OUTPUT_FILE}")

    LOG.info("========================")
    LOG.info("Pipeline executed successfully!")
    LOG.info("========================")
    LOG.info("END main()")


# === CONDITIONAL EXECUTION GUARD ===

if __name__ == "__main__":
    main()
