
import asyncio
import os
import yaml
from telethon import TelegramClient, functions, types, errors
from telethon.sessions import StringSession

from database import DatabaseManager
from sms_provider import SMSActivate, SMSPool
from utils import logger, random_delay, parse_proxy

class UserbotManager:
    def __init__(self, config_path: str = "config.yaml"):
        self.config = self.load_config(config_path)
        self.db = DatabaseManager()
        
        provider_name = self.config.get("sms_provider", "sms-activate").lower()
        if provider_name == "smspool":
            self.sms = SMSPool(self.config['sms_api_key'])
        else:
            self.sms = SMSActivate(self.config['sms_api_key'])
        
        # Load proxies
        self.proxies = self.load_proxies(self.config.get('proxy_file'))
        self.proxy_cycle = iter(self.proxies) if self.proxies else None

    def load_config(self, path: str):
        with open(path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)

    def load_proxies(self, path: str):
        if not path or not os.path.exists(path):
            return []
        with open(path, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f if line.strip()]
        return [parse_proxy(p) for p in lines]

    def get_next_proxy(self):
        if not self.proxy_cycle:
            return None
        try:
            return next(self.proxy_cycle)
        except StopIteration:
            self.proxy_cycle = iter(self.proxies)
            return next(self.proxy_cycle)

    async def create_account(self):
        """Creates a new Telegram account using SMS Activate."""
        api_id = self.config['api_id']
        api_hash = self.config['api_hash']
        
        try:
            # 1. Get Number
            logger.info("Requesting new number from SMS Provider...")
            activation_id, phone = await self.sms.get_number()
            logger.info(f"Got number: {phone} (ID: {activation_id})")
            
            # 2. Init Client
            proxy = self.get_next_proxy()
            client = TelegramClient(StringSession(), api_id, api_hash, proxy=proxy)
            await client.connect()
            
            if not await client.is_user_authorized():
                # 3. Send Code
                try:
                    sent = await client.send_code_request(phone)
                except errors.FloodWaitError as e:
                    logger.error(f"FloodWait: {e.seconds}s. Cancelling number.")
                    await self.sms.set_status(activation_id, 8) # Cancel
                    return
                except Exception as e:
                    logger.error(f"Error sending code: {e}")
                    await self.sms.set_status(activation_id, 8)
                    return

                # 4. Wait for SMS
                try:
                    logger.info("Waiting for SMS code...")
                    # Notify provider we are ready (status 1) - SMS Activate specific?
                    # Usually getNumber is enough, but some flows require ready status.
                    # safe to send status 1
                    # await self.sms.set_status(activation_id, 1) 
                    
                    code = await self.sms.get_sms_code(activation_id)
                    logger.info(f"Received code: {code}")
                except Exception as e:
                    logger.error(f"Failed to receive code: {e}")
                    await self.sms.set_status(activation_id, 8)
                    return

                # 5. Sign Up/In
                try:
                    await client.sign_up(code=code, first_name="User", last_name="Bot")
                except errors.SessionPasswordNeededError:
                    logger.error("Two-step verification enabled. Cannot proceed.")
                    await self.sms.set_status(activation_id, 8)
                    return
                except errors.PhoneNumberOccupiedError:
                    await client.sign_in(phone, code)
                except Exception as e:
                     logger.error(f"Sign up failed: {e}")
                     # await self.sms.set_status(activation_id, 8) # Maybe banned?
                     return

            # 6. Save Session
            session_string = client.session.save()
            await self.db.add_account(phone, session_string, api_id, api_hash)
            await self.sms.set_status(activation_id, 6) # Success
            logger.info(f"Account {phone} created and saved successfully.")
            
            await client.disconnect()

        except Exception as e:
            logger.error(f"Error creating account: {e}")

    async def join_group(self, client: TelegramClient, group_link: str):
        try:
            # Check if already joined? 
            # simplest is just try to join
            if "joinchat" in group_link: 
                # Private invite link
                hash_part = group_link.split("/")[-1].replace("+", "")
                await client(functions.messages.ImportChatInviteRequest(hash_part))
            else:
                # Public username
                username = group_link.split("/")[-1]
                await client(functions.channels.JoinChannelRequest(username))
            
            logger.info(f"Joined group: {group_link}")
        except errors.UserAlreadyParticipantError:
             logger.info(f"Already in group: {group_link}")
        except Exception as e:
            logger.error(f"Failed to join group: {e}")

    async def react_to_message(self, client: TelegramClient, msg_link: str, reaction: str):
        try:
            # Format: t.me/c/123456789/123 or t.me/username/123
            parts = msg_link.split("/")
            msg_id = int(parts[-1])
            
            if "t.me/c/" in msg_link:
                chat_id = int("-100" + parts[-2]) # Private supergroup ID format
                entity = await client.get_entity(chat_id)
            else:
                username = parts[-2]
                entity = await client.get_entity(username)
            
            # Send reaction
            # Telethon reaction format might depend on version, but SendReactionRequest is standard
            # Ensure entity is resolved
            
            # Using reactions (Emoticon)
            await client(functions.messages.SendReactionRequest(
                peer=entity,
                msg_id=msg_id,
                reaction=[types.ReactionEmoji(emoticon=reaction)]
            ))
            logger.info(f"Reacted {reaction} to message {msg_id}")
            
        except Exception as e:
            logger.error(f"Failed to react: {e}")

    async def run_actions(self):
        """Runs the main joined/react loop for all active accounts."""
        accounts = await self.db.get_active_accounts()
        logger.info(f"Found {len(accounts)} active accounts.")
        
        target_group = self.config.get("target_group")
        video_link = self.config.get("video_message_link")
        reaction = self.config.get("reaction_emoji", "👍")
        
        join_delay_range = self.config.get("join_delay", [5, 30])
        react_delay_range = self.config.get("reaction_delay", [2, 10])

        for phone, session, api_id, api_hash in accounts:
            try:
                proxy = self.get_next_proxy()
                client = TelegramClient(StringSession(session), api_id, api_hash, proxy=proxy)
                await client.connect()
                
                if not await client.is_user_authorized():
                    logger.warning(f"Session invalid for {phone}. Marking as banned/invalid.")
                    await self.db.update_status(phone, "invalid")
                    await client.disconnect()
                    continue
                
                logger.info(f"Processing account: {phone}")
                
                # Join
                if target_group:
                    await self.join_group(client, target_group)
                    await random_delay(*join_delay_range)
                
                # React
                if video_link:
                    await self.react_to_message(client, video_link, reaction)
                    await random_delay(*react_delay_range)
                
                await client.disconnect()
                
            except Exception as e:
                logger.error(f"Error processing {phone}: {e}")

