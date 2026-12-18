
"""
SafeSocket Energy Audit

Reads saved sensor measurements and checks whether
the cumulative energy matches the recorded power
and time intervals.

This script does NOT modify the database.
"""

from datetime import datetime, timezone
from database import get_connection

MAX_INTERVAL_SECONDS = 10
TOLERANCE_WH = 0.0001


def parse_timestamp(value):
    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt.astimezone(timezone.utc)


def audit_energy():
    with get_connection() as connection:
       readings = connection.execute("""
    SELECT id, voltage, current, power,
           energy_wh, timestamp
    FROM (
        SELECT id, voltage, current, power,
               energy_wh, timestamp
        FROM readings
        ORDER BY id DESC
        LIMIT 100
    )
    ORDER BY id ASC
""").fetchall()

    if not readings:
        print("No readings available for auditing.")
        return

    print("\n========== SAFESOCKET ENERGY AUDIT ==========")
    print(f"Total readings: {len(readings)}")

    valid_intervals = 0
    stale_intervals = 0
    invalid_intervals = 0
    calculation_errors = 0

    expected_energy = 0.0
    actual_energy_change = 0.0
    maximum_error = 0.0

    first = readings[0]
    last = readings[-1]

    print(f"First reading: {first['timestamp']}")
    print(f"Last reading:  {last['timestamp']}")
    print(f"First stored energy: {first['energy_wh']:.6f} Wh")
    print(f"Last stored energy:  {last['energy_wh']:.6f} Wh")

    print("\nChecking consecutive readings...")

    for previous, current in zip(
        readings, readings[1:]
    ):
        previous_time = parse_timestamp(
            previous["timestamp"]
        )

        current_time = parse_timestamp(
            current["timestamp"]
        )

        interval = (
            current_time - previous_time
        ).total_seconds()

        # The backend should not integrate
        # duplicated or reversed timestamps.
        if interval <= 0:
            invalid_intervals += 1
            expected_increment = 0.0

        # Do not assume energy use during
        # long gaps with no sensor readings.
        elif interval > MAX_INTERVAL_SECONDS:
            stale_intervals += 1
            expected_increment = 0.0

        else:
            valid_intervals += 1

            average_power = (
                float(previous["power"]) +
                float(current["power"])
            ) / 2

            expected_increment = (
                average_power * interval / 3600
            )

        saved_increment = (
            float(current["energy_wh"]) -
            float(previous["energy_wh"])
        )

        expected_energy += expected_increment
        actual_energy_change += saved_increment

        error = abs(
            saved_increment - expected_increment
        )

        maximum_error = max(maximum_error, error)

        if error > TOLERANCE_WH:
            calculation_errors += 1

            if calculation_errors <= 10:
                print(
                    f"Mismatch at reading {current['id']}: "
                    f"expected {expected_increment:.6f} Wh, "
                    f"stored {saved_increment:.6f} Wh, "
                    f"interval {interval:.2f}s"
                )

    print("\n========== RESULTS ==========")

    print(f"Valid intervals: {valid_intervals}")
    print(f"Long gaps: {stale_intervals}")
    print(f"Invalid intervals: {invalid_intervals}")

    print(
        f"Expected energy increase: "
        f"{expected_energy:.6f} Wh"
    )

    print(
        f"Stored energy increase:   "
        f"{actual_energy_change:.6f} Wh"
    )

    print(
        f"Maximum interval error:   "
        f"{maximum_error:.6f} Wh"
    )

    print(
        f"Mismatched intervals:     "
        f"{calculation_errors}"
    )

    if calculation_errors == 0:
        print("\nPASS: Recorded energy increments match")
        print("the expected calculation within tolerance.")
    else:
        print("\nREVIEW REQUIRED:")
        print("Some stored energy increments differ")
        print("from the expected calculation.")
        print("Check the mismatch details above.")

    print(
        "\nNote: This audit assumes the current"
        " 10-second integration rule."
    )
    print(
        "It checks consistency, not physical"
        " sensor accuracy."
    )


if __name__ == "__main__":
    audit_energy()
