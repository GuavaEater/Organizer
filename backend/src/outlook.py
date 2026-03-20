"""
Outlook COM/MAPI integration module.
Reads emails from Microsoft Outlook using win32com automation.

NOTE: This module requires desktop Outlook to be installed and configured.
It uses COM automation which requires proper thread initialization.
"""

import html2text
import pythoncom
from datetime import datetime
from typing import Any, Generator, Optional

# HTML to text converter
_h2t = html2text.HTML2Text()
_h2t.ignore_links = False
_h2t.ignore_images = True
_h2t.body_width = 0  # Don't wrap lines


class OutlookReader:
    """
    Reads emails from Outlook using COM automation.
    
    Usage:
        with OutlookReader() as reader:
            folders = reader.get_folders()
            emails = list(reader.get_emails(["Inbox"], limit=50))
    """
    
    def __init__(self) -> None:
        self._outlook: Any = None
        self._namespace: Any = None
        self._com_initialized = False
    
    def __enter__(self) -> "OutlookReader":
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.disconnect()
    
    def connect(self) -> None:
        """Initialize COM and connect to Outlook."""
        # Initialize COM for this thread
        pythoncom.CoInitialize()
        self._com_initialized = True
        
        import win32com.client
        
        try:
            # Try to connect to running Outlook instance
            self._outlook = win32com.client.Dispatch("Outlook.Application")
        except Exception:
            # Start a new instance if not running
            self._outlook = win32com.client.DispatchEx("Outlook.Application")
        
        self._namespace = self._outlook.GetNamespace("MAPI")
    
    def disconnect(self) -> None:
        """Clean up COM resources."""
        self._namespace = None
        self._outlook = None
        
        if self._com_initialized:
            pythoncom.CoUninitialize()
            self._com_initialized = False
    
    def get_folders(self, parent: Any = None, path: str = "") -> list[dict[str, Any]]:
        """
        Get all mail folders from Outlook.
        
        Returns:
            List of folder dicts with 'path' and 'entry_id' keys.
        """
        folders: list[dict[str, Any]] = []
        
        if parent is None:
            # Start from the default inbox's parent (usually the main mailbox)
            try:
                inbox = self._namespace.GetDefaultFolder(6)  # 6 = olFolderInbox
                parent = inbox.Parent
                path = ""
            except Exception as e:
                print(f"Could not get default inbox: {e}")
                return folders
        
        try:
            for folder in parent.Folders:
                folder_path = f"{path}/{folder.Name}" if path else folder.Name
                
                # Only include mail folders (folder class = 0 or mail items)
                try:
                    default_item_type = folder.DefaultItemType
                    if default_item_type == 0:  # olMailItem
                        folders.append({
                            "path": folder_path,
                            "entry_id": folder.EntryID,
                            "name": folder.Name,
                            "unread_count": getattr(folder, "UnReadItemCount", 0),
                        })
                except Exception:
                    pass
                
                # Recurse into subfolders
                try:
                    subfolders = self.get_folders(folder, folder_path)
                    folders.extend(subfolders)
                except Exception:
                    pass
        except Exception as e:
            print(f"Error enumerating folders: {e}")
        
        return folders
    
    def _get_folder_by_path(self, folder_path: str) -> Any:
        """Get a folder object by its path."""
        # Handle special default folders
        default_folders = {
            "Inbox": 6,
            "Sent Items": 5,
            "Drafts": 16,
            "Deleted Items": 3,
            "Outbox": 4,
            "Junk Email": 23,
        }
        
        if folder_path in default_folders:
            return self._namespace.GetDefaultFolder(default_folders[folder_path])
        
        # Navigate the folder tree
        parts = folder_path.split("/")
        
        try:
            inbox = self._namespace.GetDefaultFolder(6)
            root = inbox.Parent
            
            current = root
            for part in parts:
                if not part:
                    continue
                current = current.Folders[part]
            
            return current
        except Exception as e:
            print(f"Could not find folder '{folder_path}': {e}")
            return None
    
    def get_emails(
        self,
        folder_paths: list[str],
        since: Optional[datetime] = None,
        limit: int = 50,
        processed_ids: Optional[set[str]] = None,
    ) -> Generator[dict[str, Any], None, None]:
        """
        Get emails from specified folders.
        
        Args:
            folder_paths: List of folder paths to read from (e.g., ["Inbox", "Inbox/Subfolder"])
            since: Only get emails received after this datetime
            limit: Maximum number of emails to return
            processed_ids: Set of email IDs to skip (already processed)
        
        Yields:
            Email dicts with id, subject, sender, sender_email, received_at, body_text, body_html
        """
        processed_ids = processed_ids or set()
        count = 0
        
        for folder_path in folder_paths:
            if count >= limit:
                break
            
            folder = self._get_folder_by_path(folder_path)
            if folder is None:
                continue
            
            try:
                items = folder.Items
                items.Sort("[ReceivedTime]", True)  # Sort by newest first
                
                for item in items:
                    if count >= limit:
                        break
                    
                    try:
                        # Check if it's a mail item
                        if item.Class != 43:  # 43 = olMail
                            continue
                        
                        # Get email ID
                        email_id = item.EntryID
                        
                        # Skip if already processed
                        if email_id in processed_ids:
                            continue
                        
                        # Get received time
                        received_time: datetime = item.ReceivedTime
                        
                        # Skip if before 'since' date
                        if since and received_time < since:
                            continue
                        
                        # Extract email data
                        sender_name = ""
                        sender_email = ""
                        
                        try:
                            sender = item.Sender
                            if sender:
                                sender_name = sender.Name or ""
                                # Try to get SMTP address
                                try:
                                    if sender.AddressEntryUserType == 0:  # Exchange user
                                        exchange_user = sender.GetExchangeUser()
                                        if exchange_user:
                                            sender_email = exchange_user.PrimarySmtpAddress or ""
                                    else:
                                        sender_email = sender.Address or ""
                                except Exception:
                                    sender_email = item.SenderEmailAddress or ""
                        except Exception:
                            sender_name = getattr(item, "SenderName", "") or ""
                            sender_email = getattr(item, "SenderEmailAddress", "") or ""
                        
                        # Get body
                        body_html = getattr(item, "HTMLBody", "") or ""
                        body_text = getattr(item, "Body", "") or ""
                        
                        # Convert HTML to text if we only have HTML
                        if body_html and not body_text:
                            body_text = _h2t.handle(body_html)
                        elif body_html:
                            # Use the cleaner text version but keep HTML available
                            clean_text = _h2t.handle(body_html)
                            if len(clean_text) > len(body_text) * 0.5:
                                body_text = clean_text
                        
                        yield {
                            "id": email_id,
                            "subject": item.Subject or "(No Subject)",
                            "sender": sender_name,
                            "sender_email": sender_email,
                            "received_at": received_time.isoformat(),
                            "body_text": body_text.strip()[:10000],  # Limit body size
                            "body_html": body_html[:50000] if body_html else "",
                            "folder": folder_path,
                            "has_attachments": item.Attachments.Count > 0,
                            "importance": item.Importance,  # 0=low, 1=normal, 2=high
                        }
                        
                        count += 1
                        
                    except Exception as e:
                        print(f"Error processing email: {e}")
                        continue
                        
            except Exception as e:
                print(f"Error reading folder '{folder_path}': {e}")
                continue


def get_outlook_folders() -> list[dict[str, Any]]:
    """Convenience function to get all Outlook folders."""
    try:
        with OutlookReader() as reader:
            return reader.get_folders()
    except Exception as e:
        print(f"Could not connect to Outlook: {e}")
        return []


def get_outlook_emails(
    folder_paths: list[str],
    since: Optional[datetime] = None,
    limit: int = 50,
    processed_ids: Optional[set[str]] = None,
) -> list[dict[str, Any]]:
    """Convenience function to get emails from Outlook."""
    try:
        with OutlookReader() as reader:
            return list(reader.get_emails(folder_paths, since, limit, processed_ids))
    except Exception as e:
        print(f"Could not read emails from Outlook: {e}")
        return []
