"""Command-line interface for the Structured Output Agent."""

import asyncio
import re
from datetime import UTC, datetime, timedelta

import click

from structured_agent.logging.store import SQLAlchemyValidationFailureStore
from structured_agent.schemas.registry import default_registry


def parse_since_duration(since_str: str) -> datetime:
    """Parse relative duration strings like '24h', '7d', '30m' into UTC datetime."""
    match = re.match(r"^(\d+)\s*([smhd])$", since_str.strip().lower())
    now = datetime.now(UTC)
    if not match:
        # Attempt ISO datetime parse
        try:
            return datetime.fromisoformat(since_str).astimezone(UTC)
        except ValueError as err:
            raise click.BadParameter(
                f"Invalid duration format '{since_str}'. Expected format like '30m', '24h', '7d' or ISO timestamp."
            ) from err

    qty = int(match.group(1))
    unit = match.group(2)

    match unit:
        case "s":
            delta = timedelta(seconds=qty)
        case "m":
            delta = timedelta(minutes=qty)
        case "h":
            delta = timedelta(hours=qty)
        case "d":
            delta = timedelta(days=qty)
        case _:
            delta = timedelta(hours=24)

    return now - delta


@click.group()
def main() -> None:
    """Structured Output Agent Management & Telemetry CLI."""


@main.command(name="failures")
@click.option(
    "--since",
    default="24h",
    help="Time window to query (e.g. '30m', '24h', '7d'). Defaults to '24h'.",
)
@click.option(
    "--schema",
    default=None,
    help="Filter by schema identifier (e.g. 'invoice@v2' or 'invoice').",
)
@click.option(
    "--top-errors",
    is_flag=True,
    default=True,
    help="Display top failing fields and error types.",
)
@click.option(
    "--db-url",
    default="sqlite+aiosqlite:///validation_failures.db",
    help="Database connection URL.",
)
@click.option(
    "--limit",
    default=10,
    type=int,
    help="Maximum items to display per category.",
)
def failures(
    since: str,
    schema: str | None,
    top_errors: bool,
    db_url: str,
    limit: int,
) -> None:
    """Analyze model validation failures, failure rates, and retry recovery."""
    since_dt = parse_since_duration(since)

    parsed_schema_name: str | None = None
    parsed_schema_version: str | None = None

    if schema:
        try:
            parsed_schema_name, parsed_schema_version = default_registry.parse_identifier(schema)
        except ValueError:
            parsed_schema_name = schema

    async def _run_analysis() -> None:
        store = SQLAlchemyValidationFailureStore(db_url=db_url)
        await store.initialize()

        click.echo("=================================================================")
        click.echo("           VALIDATION FAILURE AUDIT & RECOVERY REPORT            ")
        click.echo("=================================================================")
        click.echo(f"Time Window   : Since {since_dt.strftime('%Y-%m-%d %H:%M:%S UTC')} ({since})")
        filter_desc = schema if schema else "All Schemas"
        click.echo(f"Schema Target : {filter_desc}")
        click.echo("-----------------------------------------------------------------")

        # 1. Retry Success Rate
        recovery_rate = await store.get_retry_success_rate(
            since=since_dt,
            schema_name=parsed_schema_name,
        )
        click.echo(f"Retry Success Rate : {recovery_rate:.1f}% of failed requests recovered")
        click.echo("-----------------------------------------------------------------")

        # 2. Per-Model Failure Rates
        model_failures = await store.get_per_model_failure_rates(
            since=since_dt,
            schema_name=parsed_schema_name,
        )
        click.echo("\n[ PER-MODEL FAILURE BREAKDOWN ]")
        if not model_failures:
            click.echo("  (No failures recorded in this time window)")
        else:
            total_fails = sum(model_failures.values())
            for model_name, count in model_failures.items():
                pct = (count / total_fails) * 100.0 if total_fails > 0 else 0.0
                click.echo(f"  • {model_name:<30} : {count:>5} failures ({pct:>5.1f}%)")

        if top_errors:
            # 3. Top Failing Fields
            top_fields = await store.get_top_failing_fields(
                since=since_dt,
                schema_name=parsed_schema_name,
                schema_version=parsed_schema_version,
                limit=limit,
            )
            click.echo("\n[ MOST COMMON FAILING FIELDS ]")
            if not top_fields:
                click.echo("  (No field failures recorded)")
            else:
                for rank, (field_path, count) in enumerate(top_fields, start=1):
                    click.echo(f"  {rank:>2}. {field_path:<35} : {count:>5} occurrences")

            # 4. Top Error Types
            top_types = await store.get_top_error_types(
                since=since_dt,
                schema_name=parsed_schema_name,
                schema_version=parsed_schema_version,
                limit=limit,
            )
            click.echo("\n[ MOST COMMON ERROR TYPES ]")
            if not top_types:
                click.echo("  (No error types recorded)")
            else:
                for rank, (err_type, count) in enumerate(top_types, start=1):
                    click.echo(f"  {rank:>2}. {err_type:<35} : {count:>5} occurrences")

        click.echo("=================================================================\n")
        await store.close()

    asyncio.run(_run_analysis())


if __name__ == "__main__":
    main()
