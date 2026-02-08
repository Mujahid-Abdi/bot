import logging
import sys
import random
import asyncio
from typing import Optional

def setup_logger(name: str = "TelegramBot") -> logging.Logger:
    """Sets up a logger with console and file output."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    # Check if handlers already exist to avoid duplicates
    if not logger.handlers:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # Console Handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        # File Handler
        try:
            file_handler = logging.FileHandler("bot.log", encoding='utf-8')
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except Exception as e:
            print(f"Failed to set up file logging: {e}")

    return logger

logger = setup_logger()

async def random_delay(min_seconds: int, max_seconds: int, task_name: str = "Action"):
    """Sleeps for a random amount of time."""
    delay = random.uniform(min_seconds, max_seconds)
    logger.info(f"{task_name}: Waiting for {delay:.2f} seconds...")
    await asyncio.sleep(delay)

def parse_proxy(proxy_str: str) -> Optional[dict]:
    """
    Parses a proxy string into a dictionary suitable for Telethon.
    Format: protocol://user:pass@ip:port or protocol://ip:port
    Examples:
        socks5://user:pass@1.2.3.4:1080
        http://1.2.3.4:8080
    """
    import urllib.parse
    
    if not proxy_str:
        return None

    try:
        parsed = urllib.parse.urlparse(proxy_str)
        
        # Mapping scheme to python-socks constants if needed, 
        # but Telethon handles strings dicts well.
        # python-socks/Telethon expects specific dict format via `proxy=` argument.
        
        proxy_type = parsed.scheme.lower()
        import socks
        if 'socks5' in proxy_type:
            p_type = socks.SOCKS5
        elif 'socks4' in proxy_type:
            p_type = socks.SOCKS4
        elif 'http' in proxy_type:
            p_type = socks.HTTP
        else:
            return None # Unsupported or invalid

        proxy_dict = {
            'proxy_type': p_type,
            'addr': parsed.hostname,
            'port': parsed.port,
            'rdns': True # Good for privacy
        }

        if parsed.username:
            proxy_dict['username'] = parsed.username
        if parsed.password:
            proxy_dict['password'] = parsed.password
            
        return proxy_dict

    except Exception as e:
        logger.error(f"Error parsing proxy '{proxy_str}': {e}")
        return None
