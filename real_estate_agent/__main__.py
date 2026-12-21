import argparse
import asyncio

from core.database.manager import DatabaseManager
from core.logger import logger
from core.ollama.client import OllamaClient
from core.scheduler import AgentScheduler
from core.scoring_engine import ScoringEngine
from core.sync_engine import SyncEngine
from providers.base import ProviderMetadata
from providers.gis_cupertino import CupertinoGISProvider
from providers.registry import registry
from providers.school_provider import SchoolProvider


async def run_properties_sync(args):
    """Handles 'properties sync' command."""
    db_path = "data/database/real_estate.db"
    base_url = "https://gis.cupertino.org/cupgis/rest/services/Public/Parcels/MapServer"

    db_manager = DatabaseManager(db_path)
    sync_engine = SyncEngine(db_manager)

    metadata = ProviderMetadata(
        name="CupertinoGIS", provider_type="gis", base_url=base_url
    )
    registry.register(CupertinoGISProvider(metadata))

    try:
        stats = await sync_engine.sync_properties(args.city, limit=args.limit)
        print("\nSync Successful!")
        print(f"Created: {stats['created']}")
        print(f"Skipped: {stats['skipped']}")
        print(f"Errors:  {stats['errors']}")
    except Exception as e:
        logger.exception(f"Sync failed: {e}")
        raise SystemExit(f"Error during sync: {e}") from e


async def run_schools_sync(args):
    """Handles 'schools sync' command."""
    db_path = "data/database/real_estate.db"

    db_manager = DatabaseManager(db_path)
    sync_engine = SyncEngine(db_manager)

    # Register School Provider
    metadata = ProviderMetadata(name="CupertinoSchoolProvider", provider_type="school")
    registry.register(SchoolProvider(metadata))

    try:
        stats = await sync_engine.sync_schools(args.city, limit=args.limit)
        print("\nSchool Sync Successful!")
        print(f"Districts Created: {stats['districts']}")
        print(f"Schools Created:   {stats['schools']}")
        print(f"Boundaries Added:  {stats['boundaries']}")
        print(f"Errors:            {stats['errors']}")
    except Exception as e:
        logger.exception(f"School sync failed: {e}")
        raise SystemExit(f"Error during school sync: {e}") from e


async def run_analyze_property(args):
    """Handles 'analyze --property <id>' command."""
    db_path = "data/database/real_estate.db"
    from core.aerial import create_engine

    sync_engine = create_engine(DatabaseManager(db_path))

    # Parse years from comma-separated string
    years = [int(y.strip()) for y in args.years.split(",")]

    try:
        print(
            f"🚀 Starting full historical analysis pipeline for Property ID {args.property}..."
        )
        results = await sync_engine.run_full_analysis_pipeline(args.property, years)

        print("\n--- Analysis Results ---")
        for res in results:
            if res["status"] == "success":
                print(f"✅ Year {res['year']}: Score {res['score']}")
            else:
                print(f"❌ Year {res['year']}: Failed ({res['error']})")
    except Exception as e:
        logger.exception(f"Analysis command failed: {e}")
        raise SystemExit(f"Error: {e}") from e


async def run_service():
    """Starts the background agent service."""
    db_path = "data/database/real_estate.db"
    # In a real app, these would be loaded from config/settings.yaml
    ollama_url = "http://localhost:11434"
    ollama_model = "gemma4:26b"

    db_manager = DatabaseManager(db_path)
    ollama_client = OllamaClient(base_url=ollama_url, model_name=ollama_model)
    scoring_engine = ScoringEngine(None)  # In production, pass real config
    sync_engine = SyncEngine(db_manager, ollama_client, scoring_engine)
    scheduler = AgentScheduler(db_manager)

    # Register providers for the service
    registry.register(
        CupertinoGISProvider(
            ProviderMetadata(
                name="CupertinoGIS",
                provider_type="gis",
                base_url="https://gis.cupertino.org/cupgis/rest/services/Public/Parcels/MapServer",
            )
        )
    )
    registry.register(
        SchoolProvider(
            ProviderMetadata(name="CupertinoSchoolProvider", provider_type="school")
        )
    )

    # Define background tasks
    async def daily_sync():
        logger.info("Running scheduled daily property sync...")
        await sync_engine.sync_properties("Cupertino", limit=50)

    async def nightly_analysis():
        logger.info("Running scheduled nightly analysis...")
        # Logic to find unanalyzed imagery and run analyze_property

    # Schedule tasks
    scheduler.add_job("daily_sync", daily_sync, "interval", days=1)
    scheduler.add_job("nightly_analysis", nightly_analysis, "cron", hour=2)

    await scheduler.start()
    try:
        await scheduler.run_until_interrupted()
    except KeyboardInterrupt:
        await scheduler.stop()


def main():
    parser = argparse.ArgumentParser(description="Real Estate AI Agent CLI")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Properties Subcommand
    prop_parser = subparsers.add_parser(
        "properties", help="Property management commands"
    )
    prop_subparsers = prop_parser.add_subparsers(
        dest="subcommand", help="Property subcommands"
    )

    # properties sync
    sync_parser = prop_subparsers.add_parser("sync", help="Sync properties from GIS")
    sync_parser.add_argument(
        "--city", type=str, default="Cupertino", help="City to sync"
    )
    sync_parser.add_argument(
        "--limit", type=int, default=100, help="Max number of properties"
    )

    # Schools Subcommand
    school_parser = subparsers.add_parser("schools", help="School management commands")
    school_subparsers = school_parser.add_subparsers(
        dest="subcommand", help="School subcommands"
    )

    # schools sync
    school_sync_parser = school_subparsers.add_parser(
        "sync", help="Sync schools from data source"
    )
    school_sync_parser.add_argument(
        "--city", type=str, default="Cupertino", help="City to sync"
    )
    school_sync_parser.add_argument(
        "--limit", type=int, default=50, help="Max number of schools"
    )

    # Analysis Subcommand (Phase 9 Integration)
    analyze_parser = subparsers.add_parser(
        "analyze", help="Run AI analysis on a property"
    )
    analyze_parser.add_argument(
        "--property", type=int, required=True, help="Property ID to analyze"
    )
    analyze_parser.add_argument(
        "--years",
        type=str,
        default="2024",
        help="Comma-separated years (e.g., 2023,2024)",
    )

    # Service Subcommand
    subparsers.add_parser("service", help="Start the background agent service")

    args = parser.parse_args()

    if args.command == "properties" and args.subcommand == "sync":
        asyncio.run(run_properties_sync(args))
    elif args.command == "schools" and args.subcommand == "sync":
        asyncio.run(run_schools_sync(args))
    elif args.command == "analyze":
        asyncio.run(run_analyze_property(args))
    elif args.command == "service":
        asyncio.run(run_service())
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
