import argparse
import asyncio
import logging
from core import UserbotManager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("Main")

async def main():
    parser = argparse.ArgumentParser(description="Telegram Userbot Manager")
    parser.add_argument("--create", type=int, help="Number of accounts to create", default=0)
    parser.add_argument("--run", action="store_true", help="Run actions (join, react) for all active accounts")
    parser.add_argument("--config", type=str, default="config.yaml", help="Path to config file")
    
    args = parser.parse_args()
    
    manager = UserbotManager(args.config)
    
    # Initialize DB
    await manager.db.init_db()

    if args.create > 0:
        logger.info(f"Starting creation of {args.create} accounts...")
        for i in range(args.create):
            logger.info(f"Creating account {i+1}/{args.create}")
            await manager.create_account()
            # Delay between creations causing rate limits? 
            # Best to wait a bit if creating many
            if i < args.create - 1:
                await asyncio.sleep(10) 

    if args.run:
        logger.info("Starting execution loop...")
        await manager.run_actions()

    if not args.create and not args.run:
        parser.print_help()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Stopped by user.")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
