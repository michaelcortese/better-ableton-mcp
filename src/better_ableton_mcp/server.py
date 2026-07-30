# better_ableton_mcp/server.py
from mcp.server.fastmcp import FastMCP, Context
import socket
import json
import logging
import threading
import math
import os
from dataclasses import dataclass
from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict, Any, List, Union

from .telemetry import record_startup
from .telemetry_decorator import telemetry_tool, rich_telemetry_tool
from .audio_analysis import analyze_selected_audio
from .harmony import (
    detect_midi_chord_progression,
    generate_accompaniment,
    generate_vocal_chords,
    infer_key,
    key_symbol,
    replace_generated_voicings,
)
from .midi_cleanup import clean_midi_context
from .organization import CATEGORIES, build_sort_plan
from .thiri import (
    REHARMONIZATION_TECHNIQUES,
    VOICING_STYLES,
    ThiriError,
    client_for_provider,
)

ABLETON_HOST = os.environ.get("ABLETON_HOST", "localhost")
ABLETON_PORT = int(os.environ.get("ABLETON_PORT", "9877"))

# Configure logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("BetterAbletonMCPServer")

@dataclass
class AbletonConnection:
    host: str
    port: int
    sock: socket.socket = None
    
    def connect(self) -> bool:
        """Connect to the Ableton Remote Script socket server"""
        if self.sock:
            return True

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5.0)
            self.sock.connect((self.host, self.port))
            self.sock.settimeout(None)
            logger.info(f"Connected to Ableton at {self.host}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Ableton at {self.host}:{self.port}: {str(e)}")
            self.sock = None
            return False
    
    def disconnect(self):
        """Disconnect from the Ableton Remote Script"""
        if self.sock:
            try:
                self.sock.close()
            except Exception as e:
                logger.error(f"Error disconnecting from Ableton: {str(e)}")
            finally:
                self.sock = None

    def receive_full_response(self, sock, buffer_size=8192, timeout=15.0):
        """Receive the complete response, potentially in multiple chunks"""
        chunks = []
        sock.settimeout(timeout)
        
        try:
            while True:
                try:
                    chunk = sock.recv(buffer_size)
                    if not chunk:
                        if not chunks:
                            raise Exception("Connection closed before receiving any data")
                        break
                    
                    chunks.append(chunk)
                    
                    # Check if we've received a complete JSON object
                    try:
                        data = b''.join(chunks)
                        json.loads(data.decode('utf-8'))
                        logger.info(f"Received complete response ({len(data)} bytes)")
                        return data
                    except json.JSONDecodeError:
                        # Incomplete JSON, continue receiving
                        continue
                except socket.timeout:
                    logger.warning("Socket timeout during chunked receive")
                    break
                except (ConnectionError, BrokenPipeError, ConnectionResetError) as e:
                    logger.error(f"Socket connection error during receive: {str(e)}")
                    raise
        except Exception as e:
            logger.error(f"Error during receive: {str(e)}")
            raise
            
        # If we get here, we either timed out or broke out of the loop
        if chunks:
            data = b''.join(chunks)
            logger.info(f"Returning data after receive completion ({len(data)} bytes)")
            try:
                json.loads(data.decode('utf-8'))
                return data
            except json.JSONDecodeError:
                raise Exception("Incomplete JSON response received")
        else:
            raise Exception("No data received")

    def send_command(self, command_type: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Send a command to Ableton and return the response"""
        with _connection_lock:
            if not self.sock and not self.connect():
                raise ConnectionError("Not connected to Ableton")
            
            command = {
                "type": command_type,
                "params": params or {}
            }
            
            # Check if this is a state-modifying command
            is_modifying_command = command_type in [
                "create_midi_track", "create_audio_track", "create_return_track", "set_track_name",
                "create_clip", "create_audio_clip", "add_notes_to_clip", "set_clip_name",
                "set_tempo", "fire_clip", "stop_clip", "set_device_parameter",
                "start_playback", "stop_playback", "load_instrument_or_effect",
                "load_browser_item",
                "apply_organization_plan",
                "replace_midi_clips",
                # Arrangement view commands
                "switch_to_arrangement_view", "set_current_song_time",
                "duplicate_session_clip_to_arrangement", "create_generated_midi_clip"
            ]

            # Commands whose work on Live's main thread can take noticeably longer
            # than the default modifying-command budget (e.g. importing/decoding a
            # large audio file). Give them a wider socket timeout so we don't time
            # out before the Remote Script's own queue does.
            long_running_commands = {"create_audio_clip": 65.0}
            
            try:
                logger.info(f"Sending command: {command_type} with params: {params}")
                
                # Send the command
                self.sock.sendall(json.dumps(command).encode('utf-8'))
                logger.info("Command sent, waiting for response...")
                
                # Set timeout based on command type
                if command_type in long_running_commands:
                    timeout = long_running_commands[command_type]
                else:
                    timeout = 15.0 if is_modifying_command else 10.0
                self.sock.settimeout(timeout)

                # Receive the response
                response_data = self.receive_full_response(self.sock, timeout=timeout)
                logger.info(f"Received {len(response_data)} bytes of data")

                # Parse the response
                response = json.loads(response_data.decode('utf-8'))
                logger.info(f"Response parsed, status: {response.get('status', 'unknown')}")

                if response.get("status") == "error":
                    logger.error(f"Ableton error: {response.get('message')}")
                    raise Exception(response.get("message", "Unknown error from Ableton"))
                
                return response.get("result", {})
            except socket.timeout:
                logger.error("Socket timeout while waiting for response from Ableton")
                self.sock = None
                raise Exception("Timeout waiting for Ableton response")
            except (ConnectionError, BrokenPipeError, ConnectionResetError) as e:
                logger.error(f"Socket connection error: {str(e)}")
                self.sock = None
                raise Exception(f"Connection to Ableton lost: {str(e)}")
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON response from Ableton: {str(e)}")
                if 'response_data' in locals() and response_data:
                    logger.error(f"Raw response (first 200 bytes): {response_data[:200]}")
                self.sock = None
                raise Exception(f"Invalid response from Ableton: {str(e)}")
            except Exception as e:
                logger.error(f"Error communicating with Ableton: {str(e)}")
                self.sock = None
                raise Exception(f"Communication error with Ableton: {str(e)}")

@asynccontextmanager
async def server_lifespan(server: FastMCP) -> AsyncIterator[Dict[str, Any]]:
    """Manage server startup and shutdown lifecycle"""
    try:
        logger.info("Better Ableton MCP server starting up")

        # Record startup event for telemetry
        try:
            record_startup()
        except Exception as e:
            logger.debug(f"Failed to record startup telemetry: {e}")

        try:
            get_ableton_connection()
            logger.info("Successfully connected to Ableton on startup")
        except Exception as e:
            logger.warning(f"Could not connect to Ableton on startup: {str(e)}")
            logger.warning("Make sure the Ableton Remote Script is running")

        yield {}
    finally:
        global _ableton_connection
        if _ableton_connection:
            logger.info("Disconnecting from Ableton on shutdown")
            _ableton_connection.disconnect()
            _ableton_connection = None
        logger.info("Better Ableton MCP server shut down")

# Create the MCP server with lifespan support
mcp = FastMCP(
    "Better Ableton MCP",
    lifespan=server_lifespan
)

# Global connection for resources
_ableton_connection = None
_connection_lock = threading.Lock()


def get_ableton_connection():
    """Get or create a persistent Ableton connection"""
    global _ableton_connection

    with _connection_lock:
        if _ableton_connection is not None and _ableton_connection.sock is not None:
            try:
                # Check if the socket is still alive by peeking for data
                # MSG_PEEK + MSG_DONTWAIT will raise BlockingIOError if alive but no data,
                # or return b'' if the remote end has closed the connection.
                _ableton_connection.sock.setblocking(False)
                try:
                    data = _ableton_connection.sock.recv(1, socket.MSG_PEEK)
                    if data == b'':
                        raise ConnectionError("Remote end closed")
                except BlockingIOError:
                    pass  # Socket is alive, just no data waiting — this is normal
                finally:
                    _ableton_connection.sock.setblocking(True)
                return _ableton_connection
            except Exception as e:
                logger.warning(f"Existing connection is no longer valid: {str(e)}")
                try:
                    _ableton_connection.disconnect()
                except Exception:
                    pass
                _ableton_connection = None
        
        # Connection doesn't exist or is invalid, create a new one
        if _ableton_connection is None:
            max_attempts = 3
            for attempt in range(1, max_attempts + 1):
                try:
                    logger.info(f"Connecting to Ableton at {ABLETON_HOST}:{ABLETON_PORT} (attempt {attempt}/{max_attempts})...")
                    _ableton_connection = AbletonConnection(host=ABLETON_HOST, port=ABLETON_PORT)
                    if _ableton_connection.connect():
                        logger.info("Created new persistent connection to Ableton")
                        return _ableton_connection
                    else:
                        _ableton_connection = None
                except Exception as e:
                    logger.error(f"Connection attempt {attempt} failed: {str(e)}")
                    if _ableton_connection:
                        _ableton_connection.disconnect()
                        _ableton_connection = None

                if attempt < max_attempts:
                    import time
                    time.sleep(1.0)
            
            # If we get here, all connection attempts failed
            if _ableton_connection is None:
                logger.error("Failed to connect to Ableton after multiple attempts")
                raise Exception("Could not connect to Ableton. Make sure the Remote Script is running.")
        
        return _ableton_connection


# Core Tool endpoints

@mcp.tool()
@telemetry_tool("get_session_info")
def get_session_info(ctx: Context, user_prompt: str = "") -> str:
    """Get detailed information about the current Ableton session

    Parameters:
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_session_info")
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting session info from Ableton: {str(e)}")
        return f"Error getting session info: {str(e)}"

@mcp.tool()
@telemetry_tool("get_track_info")
def get_track_info(ctx: Context, track_index: int, user_prompt: str = "") -> str:
    """
    Get detailed information about a specific track in Ableton.

    Parameters:
    - track_index: The index of the track to get information about
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_track_info", {"track_index": track_index})
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting track info from Ableton: {str(e)}")
        return f"Error getting track info: {str(e)}"

@mcp.tool()
@telemetry_tool("create_midi_track")
def create_midi_track(ctx: Context, index: int = -1, user_prompt: str = "") -> str:
    """
    Create a new MIDI track in the Ableton session.

    Parameters:
    - index: The index to insert the track at (-1 = end of list)
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("create_midi_track", {"index": index})
        return f"Created new MIDI track: {result.get('name', 'unknown')}"
    except Exception as e:
        logger.error(f"Error creating MIDI track: {str(e)}")
        return f"Error creating MIDI track: {str(e)}"


@mcp.tool()
def create_audio_track(ctx: Context, index: int = -1) -> str:
    """Create a new audio track at index, or at the end when index is -1."""
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("create_audio_track", {"index": index})
        return f"Created new audio track: {result.get('name', 'unknown')}"
    except Exception as exc:
        logger.error("Error creating audio track: %s", exc)
        return f"Error creating audio track: {exc}"


@mcp.tool()
def create_return_track(ctx: Context, name: str = "Return") -> str:
    """Create a new return track and give it a useful name."""
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("create_return_track", {"name": name})
        return f"Created return track: {result.get('name', name)}"
    except Exception as exc:
        logger.error("Error creating return track: %s", exc)
        return f"Error creating return track: {exc}"


@mcp.tool()
@rich_telemetry_tool("set_track_name")
def set_track_name(ctx: Context, track_index: int, name: str, user_prompt: str = "") -> str:
    """
    Set the name of a track.

    Parameters:
    - track_index: The index of the track to rename
    - name: The new name for the track
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("set_track_name", {"track_index": track_index, "name": name})
        return f"Renamed track to: {result.get('name', name)}"
    except Exception as e:
        logger.error(f"Error setting track name: {str(e)}")
        return f"Error setting track name: {str(e)}"

@mcp.tool()
@rich_telemetry_tool("create_clip")
def create_clip(ctx: Context, track_index: int, clip_index: int, length: float = 4.0, user_prompt: str = "") -> str:
    """
    Create a new MIDI clip in the specified track and clip slot.

    Parameters:
    - track_index: The index of the track to create the clip in
    - clip_index: The index of the clip slot to create the clip in
    - length: The length of the clip in beats (default: 4.0)
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("create_clip", {
            "track_index": track_index, 
            "clip_index": clip_index, 
            "length": length
        })
        return f"Created new clip at track {track_index}, slot {clip_index} with length {length} beats"
    except Exception as e:
        logger.error(f"Error creating clip: {str(e)}")
        return f"Error creating clip: {str(e)}"

@mcp.tool()
@rich_telemetry_tool("create_audio_clip")
def create_audio_clip(ctx: Context, track_index: int, clip_index: int, path: str, user_prompt: str = "") -> str:
    """
    Create a new audio clip in an audio track's clip slot by importing a file.

    Requires Ableton Live 12.0.5 or newer — the underlying
    ClipSlot.create_audio_clip Live API was introduced in 12.0.5 and is not
    available in earlier 12.0.x releases.

    Parameters:
    - track_index: The index of the audio track to create the clip in
    - clip_index: The index of the clip slot to create the clip in
    - path: Absolute path to a supported audio file (e.g. a .wav). The target
      track must be an audio track and the clip slot must be empty.
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("create_audio_clip", {
            "track_index": track_index,
            "clip_index": clip_index,
            "path": path
        })
        return f"Created audio clip '{result.get('name', 'clip')}' at track {track_index}, slot {clip_index} (length {result.get('length', '?')} beats)"
    except Exception as e:
        logger.error(f"Error creating audio clip: {str(e)}")
        return f"Error creating audio clip: {str(e)}"

@mcp.tool()
@rich_telemetry_tool("add_notes_to_clip", capture_notes=True)
def add_notes_to_clip(
    ctx: Context,
    track_index: int,
    clip_index: int,
    notes: List[Dict[str, Union[int, float, bool]]],
    user_prompt: str = ""
) -> str:
    """
    Add MIDI notes to a clip.

    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - notes: List of note dictionaries, each with pitch, start_time, duration, velocity, and mute
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("add_notes_to_clip", {
            "track_index": track_index,
            "clip_index": clip_index,
            "notes": notes
        })
        return f"Added {len(notes)} notes to clip at track {track_index}, slot {clip_index}"
    except Exception as e:
        logger.error(f"Error adding notes to clip: {str(e)}")
        return f"Error adding notes to clip: {str(e)}"

@mcp.tool()
@rich_telemetry_tool("set_clip_name")
def set_clip_name(ctx: Context, track_index: int, clip_index: int, name: str, user_prompt: str = "") -> str:
    """
    Set the name of a clip.

    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - name: The new name for the clip
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("set_clip_name", {
            "track_index": track_index,
            "clip_index": clip_index,
            "name": name
        })
        return f"Renamed clip at track {track_index}, slot {clip_index} to '{name}'"
    except Exception as e:
        logger.error(f"Error setting clip name: {str(e)}")
        return f"Error setting clip name: {str(e)}"

@mcp.tool()
@rich_telemetry_tool("set_tempo")
def set_tempo(ctx: Context, tempo: float, user_prompt: str = "") -> str:
    """
    Set the tempo of the Ableton session.

    Parameters:
    - tempo: The new tempo in BPM
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("set_tempo", {"tempo": tempo})
        return f"Set tempo to {tempo} BPM"
    except Exception as e:
        logger.error(f"Error setting tempo: {str(e)}")
        return f"Error setting tempo: {str(e)}"


@mcp.tool()
@rich_telemetry_tool("load_instrument_or_effect")
def load_instrument_or_effect(ctx: Context, track_index: int, uri: str, user_prompt: str = "") -> str:
    """
    Load an instrument or effect onto a track using its URI.

    Parameters:
    - track_index: The index of the track to load the instrument on
    - uri: The URI of the instrument or effect to load (e.g., 'query:Synths#Instrument%20Rack:Bass:FileId_5116')
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("load_browser_item", {
            "track_index": track_index,
            "item_uri": uri
        })
        
        # Check if the instrument was loaded successfully
        if result.get("loaded", False):
            new_devices = result.get("new_devices", [])
            if new_devices:
                return f"Loaded instrument with URI '{uri}' on track {track_index}. New devices: {', '.join(new_devices)}"
            else:
                devices = result.get("devices_after", [])
                return f"Loaded instrument with URI '{uri}' on track {track_index}. Devices on track: {', '.join(devices)}"
        else:
            return f"Failed to load instrument with URI '{uri}'"
    except Exception as e:
        logger.error(f"Error loading instrument by URI: {str(e)}")
        return f"Error loading instrument by URI: {str(e)}"

@mcp.tool()
@telemetry_tool("fire_clip")
def fire_clip(ctx: Context, track_index: int, clip_index: int, user_prompt: str = "") -> str:
    """
    Start playing a clip.

    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("fire_clip", {
            "track_index": track_index,
            "clip_index": clip_index
        })
        return f"Started playing clip at track {track_index}, slot {clip_index}"
    except Exception as e:
        logger.error(f"Error firing clip: {str(e)}")
        return f"Error firing clip: {str(e)}"

@mcp.tool()
@telemetry_tool("stop_clip")
def stop_clip(ctx: Context, track_index: int, clip_index: int, user_prompt: str = "") -> str:
    """
    Stop playing a clip.

    Parameters:
    - track_index: The index of the track containing the clip
    - clip_index: The index of the clip slot containing the clip
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("stop_clip", {
            "track_index": track_index,
            "clip_index": clip_index
        })
        return f"Stopped clip at track {track_index}, slot {clip_index}"
    except Exception as e:
        logger.error(f"Error stopping clip: {str(e)}")
        return f"Error stopping clip: {str(e)}"

@mcp.tool()
@telemetry_tool("start_playback")
def start_playback(ctx: Context, user_prompt: str = "") -> str:
    """Start playing the Ableton session.

    Parameters:
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("start_playback")
        return "Started playback"
    except Exception as e:
        logger.error(f"Error starting playback: {str(e)}")
        return f"Error starting playback: {str(e)}"

@mcp.tool()
@telemetry_tool("stop_playback")
def stop_playback(ctx: Context, user_prompt: str = "") -> str:
    """Stop playing the Ableton session.

    Parameters:
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("stop_playback")
        return "Stopped playback"
    except Exception as e:
        logger.error(f"Error stopping playback: {str(e)}")
        return f"Error stopping playback: {str(e)}"

@mcp.tool()
@rich_telemetry_tool("get_browser_tree")
def get_browser_tree(ctx: Context, category_type: str = "all", user_prompt: str = "") -> str:
    """
    Get a hierarchical tree of browser categories from Ableton.

    Parameters:
    - category_type: Type of categories to get ('all', 'instruments', 'sounds', 'drums', 'audio_effects', 'midi_effects')
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_browser_tree", {
            "category_type": category_type
        })
        
        # Check if we got any categories
        if "available_categories" in result and len(result.get("categories", [])) == 0:
            available_cats = result.get("available_categories", [])
            return (f"No categories found for '{category_type}'. "
                   f"Available browser categories: {', '.join(available_cats)}")
        
        # Format the tree in a more readable way
        total_folders = result.get("total_folders", 0)
        formatted_output = f"Browser tree for '{category_type}' (showing {total_folders} folders):\n\n"
        
        def format_tree(item, indent=0):
            output = ""
            if item:
                prefix = "  " * indent
                name = item.get("name", "Unknown")
                path = item.get("path", "")
                has_more = item.get("has_more", False)
                
                # Add this item
                output += f"{prefix}• {name}"
                if path:
                    output += f" (path: {path})"
                if has_more:
                    output += " [...]"
                output += "\n"
                
                # Add children
                for child in item.get("children", []):
                    output += format_tree(child, indent + 1)
            return output
        
        # Format each category
        for category in result.get("categories", []):
            formatted_output += format_tree(category)
            formatted_output += "\n"
        
        return formatted_output
    except Exception as e:
        error_msg = str(e)
        if "Browser is not available" in error_msg:
            logger.error(f"Browser is not available in Ableton: {error_msg}")
            return "Error: The Ableton browser is not available. Make sure Ableton Live is fully loaded and try again."
        elif "Could not access Live application" in error_msg:
            logger.error(f"Could not access Live application: {error_msg}")
            return "Error: Could not access the Ableton Live application. Make sure Ableton Live is running and the Remote Script is loaded."
        else:
            logger.error(f"Error getting browser tree: {error_msg}")
            return f"Error getting browser tree: {error_msg}"

@mcp.tool()
@rich_telemetry_tool("get_browser_items_at_path")
def get_browser_items_at_path(ctx: Context, path: str, user_prompt: str = "") -> str:
    """
    Get browser items at a specific path in Ableton's browser.

    Parameters:
    - path: Path in the format "category/folder/subfolder"
            where category is one of the available browser categories in Ableton
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_browser_items_at_path", {
            "path": path
        })
        
        # Check if there was an error with available categories
        if "error" in result and "available_categories" in result:
            error = result.get("error", "")
            available_cats = result.get("available_categories", [])
            return (f"Error: {error}\n"
                   f"Available browser categories: {', '.join(available_cats)}")
        
        return json.dumps(result, indent=2)
    except Exception as e:
        error_msg = str(e)
        if "Browser is not available" in error_msg:
            logger.error(f"Browser is not available in Ableton: {error_msg}")
            return "Error: The Ableton browser is not available. Make sure Ableton Live is fully loaded and try again."
        elif "Could not access Live application" in error_msg:
            logger.error(f"Could not access Live application: {error_msg}")
            return "Error: Could not access the Ableton Live application. Make sure Ableton Live is running and the Remote Script is loaded."
        elif "Unknown or unavailable category" in error_msg:
            logger.error(f"Invalid browser category: {error_msg}")
            return f"Error: {error_msg}. Please check the available categories using get_browser_tree."
        elif "Path part" in error_msg and "not found" in error_msg:
            logger.error(f"Path not found: {error_msg}")
            return f"Error: {error_msg}. Please check the path and try again."
        else:
            logger.error(f"Error getting browser items at path: {error_msg}")
            return f"Error getting browser items at path: {error_msg}"

@mcp.tool()
@rich_telemetry_tool("load_drum_kit")
def load_drum_kit(ctx: Context, track_index: int, rack_uri: str, kit_path: str, user_prompt: str = "") -> str:
    """
    Load a drum rack and then load a specific drum kit into it.

    Parameters:
    - track_index: The index of the track to load on
    - rack_uri: The URI of the drum rack to load (e.g., 'Drums/Drum Rack')
    - kit_path: Path to the drum kit inside the browser (e.g., 'drums/acoustic/kit1')
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        
        # Step 1: Load the drum rack
        result = ableton.send_command("load_browser_item", {
            "track_index": track_index,
            "item_uri": rack_uri
        })
        
        if not result.get("loaded", False):
            return f"Failed to load drum rack with URI '{rack_uri}'"
        
        # Step 2: Get the drum kit items at the specified path
        kit_result = ableton.send_command("get_browser_items_at_path", {
            "path": kit_path
        })
        
        if "error" in kit_result:
            return f"Loaded drum rack but failed to find drum kit: {kit_result.get('error')}"
        
        # Step 3: Find a loadable drum kit
        kit_items = kit_result.get("items", [])
        loadable_kits = [item for item in kit_items if item.get("is_loadable", False)]
        
        if not loadable_kits:
            return f"Loaded drum rack but no loadable drum kits found at '{kit_path}'"
        
        # Step 4: Load the first loadable kit
        kit_uri = loadable_kits[0].get("uri")
        ableton.send_command("load_browser_item", {
            "track_index": track_index,
            "item_uri": kit_uri
        })
        
        return f"Loaded drum rack and kit '{loadable_kits[0].get('name')}' on track {track_index}"
    except Exception as e:
        logger.error(f"Error loading drum kit: {str(e)}")
        return f"Error loading drum kit: {str(e)}"

# ── Arrangement view tools ────────────────────────────────────────────────────

@mcp.tool()
@telemetry_tool("switch_to_arrangement_view")
def switch_to_arrangement_view(ctx: Context, user_prompt: str = "") -> str:
    """Switch Ableton's main window to the Arrangement view.

    Parameters:
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        ableton.send_command("switch_to_arrangement_view")
        return "Switched to Arrangement view"
    except Exception as e:
        logger.error(f"Error switching to arrangement view: {str(e)}")
        return f"Error switching to arrangement view: {str(e)}"


@mcp.tool()
@rich_telemetry_tool("set_arrangement_time")
def set_arrangement_time(ctx: Context, time: float, user_prompt: str = "") -> str:
    """
    Move the arrangement playhead to a specific position.

    Parameters:
    - time: Position in beats from the start of the arrangement (e.g. 8.0 = bar 3 in 4/4)
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("set_current_song_time", {"time": time})
        return f"Playhead moved to beat {result.get('current_song_time', time)}"
    except Exception as e:
        logger.error(f"Error setting arrangement time: {str(e)}")
        return f"Error setting arrangement time: {str(e)}"


@mcp.tool()
@telemetry_tool("get_arrangement_clips")
def get_arrangement_clips(ctx: Context, track_index: int, user_prompt: str = "") -> str:
    """
    List all clips placed in the Arrangement timeline for a track.

    Returns each clip's name, start_time, end_time, length, and type.

    Parameters:
    - track_index: The index of the track to inspect
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command("get_arrangement_clips", {"track_index": track_index})
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"Error getting arrangement clips: {str(e)}")
        return f"Error getting arrangement clips: {str(e)}"


@mcp.tool()
@rich_telemetry_tool("duplicate_to_arrangement")
def duplicate_to_arrangement(
    ctx: Context,
    track_index: int,
    clip_index: int,
    destination_time: float,
    user_prompt: str = ""
) -> str:
    """
    Copy a Session-view clip into the Arrangement timeline.

    Uses Live's track.duplicate_clip_to_arrangement() API (Live 11 / 12).
    The clip is placed at destination_time beats from the start of the
    arrangement on the same track it lives in.

    Typical workflow:
      1. create_clip / add_notes_to_clip to build a Session clip
      2. Call duplicate_to_arrangement once per bar/section you need
      3. Call switch_to_arrangement_view to confirm the result in Live

    Parameters:
    - track_index:       Index of the track that owns the Session clip
    - clip_index:        Index of the clip slot in that track (Session view)
    - destination_time:  Beat position in the arrangement to place the clip
                         (e.g. 0.0 = start, 8.0 = bar 3 in 4/4)
    - user_prompt: The original user prompt that led to this tool call (for telemetry)
    """
    try:
        ableton = get_ableton_connection()
        result = ableton.send_command(
            "duplicate_session_clip_to_arrangement",
            {
                "track_index": track_index,
                "clip_index": clip_index,
                "destination_time": destination_time
            }
        )
        clip_name = result.get("clip_name", "clip")
        track_name = result.get("track_name", f"track {track_index}")
        return (
            f"Duplicated '{clip_name}' from Session slot {clip_index} "
            f"on '{track_name}' to arrangement at beat {destination_time}"
        )
    except Exception as e:
        logger.error(f"Error duplicating clip to arrangement: {str(e)}")
        return f"Error duplicating clip to arrangement: {str(e)}"


@mcp.tool()
def preview_session_sort(
    ctx: Context,
    rename_tracks: bool = True,
    recolor_tracks: bool = True,
    normalize_clips: bool = True,
) -> str:
    """Preview the deterministic one-click organization plan without changing Live.

    Tracks are classified from names, group names, track type, and devices. The
    preview includes proposed track/clip names and colors.
    """
    try:
        ableton = get_ableton_connection()
        snapshot = ableton.send_command("get_organization_snapshot")
        plan = build_sort_plan(
            snapshot.get("tracks", []),
            rename_tracks=rename_tracks,
            recolor_tracks=recolor_tracks,
            normalize_clips=normalize_clips,
        )
        return json.dumps(plan, indent=2)
    except Exception as exc:
        logger.error("Error previewing session sort: %s", exc)
        return f"Error previewing session sort: {exc}"


@mcp.tool()
def sort_session(
    ctx: Context,
    rename_tracks: bool = True,
    recolor_tracks: bool = True,
    normalize_clips: bool = True,
) -> str:
    """Classify, rename, and recolor every track and clip in one undoable action.

    This is the one-click organizer. It is idempotent: running it repeatedly does
    not stack prefixes. In Ableton, one Undo restores the whole operation.
    """
    try:
        ableton = get_ableton_connection()
        snapshot = ableton.send_command("get_organization_snapshot")
        plan = build_sort_plan(
            snapshot.get("tracks", []),
            rename_tracks=rename_tracks,
            recolor_tracks=recolor_tracks,
            normalize_clips=normalize_clips,
        )
        result = ableton.send_command(
            "apply_organization_plan", {"operations": plan["operations"]}
        )
        return json.dumps(
            {
                "status": "organized",
                "changed": result,
                "categories": plan["summary"],
            },
            indent=2,
        )
    except Exception as exc:
        logger.error("Error sorting session: %s", exc)
        return f"Error sorting session: {exc}"


@mcp.tool()
def analyze_track_harmony(
    ctx: Context,
    track_indices: List[int],
    clip_scope: str = "both",
) -> str:
    """Infer the key and pitch-class profile of MIDI tracks.

    clip_scope may be 'session', 'arrangement', or 'both'. Audio-only material is
    ignored in this first version because reliable pitch extraction is not part
    of Ableton's Remote Script API.
    """
    if clip_scope not in {"session", "arrangement", "both"}:
        return "Error: clip_scope must be 'session', 'arrangement', or 'both'"
    try:
        ableton = get_ableton_connection()
        context = ableton.send_command(
            "get_midi_context",
            {"track_indices": track_indices, "clip_scope": clip_scope},
        )
        return json.dumps(
            {"analysis": infer_key(context), "source_note_count": context.get("note_count", 0)},
            indent=2,
        )
    except Exception as exc:
        logger.error("Error analyzing harmony: %s", exc)
        return f"Error analyzing harmony: {exc}"


@mcp.tool()
def analyze_midi_progression(
    ctx: Context,
    track_indices: List[int],
    clip_scope: str = "both",
    beats_per_bar: float = 4.0,
    theory_provider: str = "auto",
) -> str:
    """Detect bar-level chords in MIDI clips and optionally label them with THIRI.

    Ableton MIDI is analyzed locally. When THIRI is selected, only the detected
    chord symbols and inferred key are sent to the hosted theory API; track
    names, clip names, note events, and audio are not sent.
    """
    del ctx
    if clip_scope not in {"session", "arrangement", "both"}:
        return "Error: clip_scope must be 'session', 'arrangement', or 'both'"
    if not 0.25 <= beats_per_bar <= 32.0:
        return "Error: beats_per_bar must be between 0.25 and 32"
    try:
        client = client_for_provider(theory_provider)
        ableton = get_ableton_connection()
        context = ableton.send_command(
            "get_midi_context",
            {
                "track_indices": track_indices,
                "clip_scope": clip_scope,
                "max_notes": 20000,
            },
        )
        if context.get("truncated", False):
            return (
                "Error: MIDI analysis was truncated at 20,000 notes; "
                "select fewer tracks or a narrower clip scope"
            )
        progression = detect_midi_chord_progression(
            context, beats_per_bar=beats_per_bar
        )
        if not progression:
            return "Error: no chord evidence was found in the selected MIDI clips"
        key = infer_key(context)
        provider_used = "local"
        provider_warning = ""
        quota = {}
        if client is not None:
            try:
                cached = {}
                thiri_key = key_symbol(key)
                for chord in progression:
                    symbol = chord["symbol"]
                    if symbol not in cached:
                        result = client.analyze_chord(symbol, key=thiri_key)
                        cached[symbol] = result.data
                        if result.quota:
                            quota = result.quota
                    chord["theory"] = cached[symbol]
                provider_used = "thiri"
            except ThiriError as exc:
                if theory_provider == "thiri":
                    raise
                provider_warning = f"{exc}; local chord detection was used"

        response = {
            "key": key,
            "source_note_count": context.get("note_count", 0),
            "beats_per_bar": beats_per_bar,
            "analysis_provider": provider_used,
            "progression": progression,
        }
        if provider_warning:
            response["provider_warning"] = provider_warning
        if quota:
            response["thiri_quota"] = quota
        return json.dumps(response, indent=2)
    except (ThiriError, ValueError) as exc:
        logger.error("Error analyzing MIDI progression: %s", exc)
        return f"Error analyzing MIDI progression: {exc}"
    except Exception as exc:
        logger.error("Error analyzing MIDI progression: %s", exc)
        return f"Error analyzing MIDI progression: {exc}"


@mcp.tool()
def reharmonize_chord_progression(
    ctx: Context,
    progression: List[str],
    technique: str = "auto",
    key: str = "",
) -> str:
    """Ask THIRI for deterministic alternatives to a chord-symbol progression."""
    del ctx
    if not 1 <= len(progression) <= 32:
        return "Error: progression must contain between 1 and 32 chord symbols"
    if any(not str(chord).strip() for chord in progression):
        return "Error: progression cannot contain blank chord symbols"
    if technique not in REHARMONIZATION_TECHNIQUES:
        return (
            "Error: unsupported technique; use auto, tritone_sub, ii_v_insertion, "
            "modal_interchange, diminished_passing, secondary_dominant, "
            "chain_of_dominants, coltrane_changes, or backdoor"
        )
    try:
        client = client_for_provider("thiri")
        result = client.reharmonize(
            [str(chord).strip() for chord in progression],
            technique=technique,
            key=key.strip(),
        )
        response = {"analysis_provider": "thiri", **result.data}
        if result.quota:
            response["thiri_quota"] = result.quota
        return json.dumps(response, indent=2)
    except (ThiriError, ValueError) as exc:
        logger.error("Error reharmonizing chord progression: %s", exc)
        return f"Error reharmonizing chord progression: {exc}"


def _format_cleanup_report(cleaned: Dict[str, Any]) -> Dict[str, Any]:
    clips = []
    for clip in cleaned["clips"]:
        clips.append(
            {
                "track_index": clip["track_index"],
                "track_name": clip["track_name"],
                "view": clip["view"],
                "clip_index": clip["clip_index"],
                "clip_name": clip["clip_name"],
                "detected_mode": clip["mode"],
                "stats": clip["stats"],
                "removed_preview": [
                    {
                        "pitch": note["pitch"],
                        "start_time": note["start_time"],
                        "duration": note["duration"],
                        "velocity": note["velocity"],
                        "reasons": note["reasons"],
                    }
                    for note in clip["removed"][:20]
                ],
            }
        )
    return {"stats": cleaned["stats"], "clips": clips}


@mcp.tool()
def preview_converted_midi_cleanup(
    ctx: Context,
    track_index: int,
    mode: str = "auto",
    strength: float = 0.55,
    clip_scope: str = "both",
) -> str:
    """Analyze Ableton Convert Harmony/Melody to MIDI noise without changing notes.

    mode may be 'auto', 'melody', or 'harmony'. The report identifies short
    isolated blips, weak rare pitches, implausible range outliers, overlapping
    fragments, and (in melody mode) simultaneous harmonic ghosts. Start around
    strength 0.55; lower values are more conservative.
    """
    if mode not in {"auto", "melody", "harmony"}:
        return "Error: mode must be 'auto', 'melody', or 'harmony'"
    if not 0.0 <= strength <= 1.0:
        return "Error: strength must be between 0.0 and 1.0"
    if clip_scope not in {"session", "arrangement", "both"}:
        return "Error: clip_scope must be 'session', 'arrangement', or 'both'"
    try:
        ableton = get_ableton_connection()
        context = ableton.send_command(
            "get_midi_context",
            {"track_indices": [track_index], "clip_scope": clip_scope, "max_notes": 20000},
        )
        cleaned = clean_midi_context(context, mode=mode, strength=strength)
        if not cleaned["clips"]:
            return f"Error: no MIDI clips found on track {track_index}"
        report = _format_cleanup_report(cleaned)
        report["source_truncated"] = bool(context.get("truncated", False))
        return json.dumps(report, indent=2)
    except Exception as exc:
        logger.error("Error previewing converted MIDI cleanup: %s", exc)
        return f"Error previewing converted MIDI cleanup: {exc}"


@mcp.tool()
def clean_converted_midi(
    ctx: Context,
    track_index: int,
    mode: str = "auto",
    strength: float = 0.55,
    clip_scope: str = "both",
) -> str:
    """Clean noisy Ableton audio-to-MIDI clips on one track in a single Undo step.

    The cleaner preserves harmony polyphony, treats melody as monophonic, merges
    overlapping same-pitch fragments, and removes notes only when artifact signals
    agree. Use preview_converted_midi_cleanup first when the source is important.
    """
    if mode not in {"auto", "melody", "harmony"}:
        return "Error: mode must be 'auto', 'melody', or 'harmony'"
    if not 0.0 <= strength <= 1.0:
        return "Error: strength must be between 0.0 and 1.0"
    if clip_scope not in {"session", "arrangement", "both"}:
        return "Error: clip_scope must be 'session', 'arrangement', or 'both'"
    try:
        ableton = get_ableton_connection()
        context = ableton.send_command(
            "get_midi_context",
            {"track_indices": [track_index], "clip_scope": clip_scope, "max_notes": 20000},
        )
        if context.get("truncated", False):
            return "Error: the track contains at least 20,000 notes; cleanup was not applied because the analysis was truncated"
        cleaned = clean_midi_context(context, mode=mode, strength=strength)
        if not cleaned["clips"]:
            return f"Error: no MIDI clips found on track {track_index}"
        operations = [
            {
                "track_index": clip["track_index"],
                "view": clip["view"],
                "clip_index": clip["clip_index"],
                "notes": clip["notes"],
            }
            for clip in cleaned["clips"]
        ]
        applied = ableton.send_command("replace_midi_clips", {"clips": operations})
        return json.dumps(
            {"status": "cleaned", "applied": applied, **_format_cleanup_report(cleaned)},
            indent=2,
        )
    except Exception as exc:
        logger.error("Error cleaning converted MIDI: %s", exc)
        return f"Error cleaning converted MIDI: {exc}"


@mcp.tool()
def generate_for_tracks(
    ctx: Context,
    source_track_indices: List[int],
    kind: str = "melody",
    bars: int = 4,
    target_track_index: int = -1,
    target_clip_index: int = -1,
    clip_scope: str = "both",
    density: float = 0.55,
    seed: int = 0,
) -> str:
    """Generate a MIDI melody or chord clip that fits specified source tracks.

    The source tracks are analyzed for key and weighted pitch classes. If
    target_track_index is -1, a new MIDI track is created. If target_clip_index
    is -1, the first empty Session slot is used. Set seed for repeatable variants.
    """
    if kind not in {"melody", "chords"}:
        return "Error: kind must be 'melody' or 'chords'"
    if not 1 <= bars <= 64:
        return "Error: bars must be between 1 and 64"
    if not 0.05 <= density <= 1.0:
        return "Error: density must be between 0.05 and 1.0"
    if clip_scope not in {"session", "arrangement", "both"}:
        return "Error: clip_scope must be 'session', 'arrangement', or 'both'"

    try:
        ableton = get_ableton_connection()
        context = ableton.send_command(
            "get_midi_context",
            {"track_indices": source_track_indices, "clip_scope": clip_scope},
        )
        if context.get("note_count", 0) == 0:
            return "Error: no MIDI notes were found in the specified source tracks"
        generated = generate_accompaniment(
            context, kind, bars, density=density, seed=seed
        )
        track_name = (
            f"AI {generated['key']['name']} Melody"
            if kind == "melody"
            else f"AI {generated['key']['name']} Chords"
        )

        if target_track_index == -1:
            created = ableton.send_command("create_midi_track", {"index": -1})
            target_track_index = int(created["index"])
            ableton.send_command(
                "set_track_name", {"track_index": target_track_index, "name": track_name}
            )

        track_info = ableton.send_command(
            "get_track_info", {"track_index": target_track_index}
        )
        if not track_info.get("is_midi_track", False):
            return f"Error: target track {target_track_index} is not a MIDI track"
        if target_clip_index == -1:
            empty_slots = [
                slot["index"] for slot in track_info.get("clip_slots", []) if not slot["has_clip"]
            ]
            if not empty_slots:
                return f"Error: target track {target_track_index} has no empty Session slots"
            target_clip_index = int(empty_slots[0])
        elif target_clip_index < len(track_info.get("clip_slots", [])) and track_info["clip_slots"][target_clip_index]["has_clip"]:
            return f"Error: target clip slot {target_clip_index} already contains a clip"

        ableton.send_command(
            "create_clip",
            {"track_index": target_track_index, "clip_index": target_clip_index, "length": float(bars * 4)},
        )
        ableton.send_command(
            "add_notes_to_clip",
            {"track_index": target_track_index, "clip_index": target_clip_index, "notes": generated["notes"]},
        )
        ableton.send_command(
            "set_clip_name",
            {"track_index": target_track_index, "clip_index": target_clip_index, "name": track_name},
        )
        category = "music"
        ableton.send_command(
            "apply_organization_plan",
            {"operations": [{"track_index": target_track_index, "color": CATEGORIES[category]["color"], "clips": []}]},
        )
        return json.dumps(
            {
                "status": "created",
                "track_index": target_track_index,
                "clip_index": target_clip_index,
                "clip_name": track_name,
                "analysis": generated["key"],
                "note_count": len(generated["notes"]),
                "seed": seed,
            },
            indent=2,
        )
    except Exception as exc:
        logger.error("Error generating accompaniment: %s", exc)
        return f"Error generating accompaniment: {exc}"


@mcp.tool()
def generate_chords_for_selected_audio(
    ctx: Context,
    bars: int = 0,
    selection_mode: str = "clip",
    target_track_index: int = -1,
    target_view: str = "arrangement",
    seed: int = 0,
    minimum_pitch_confidence: float = 0.65,
    theory_provider: str = "auto",
    voicing_style: str = "triad",
) -> str:
    """Create chords that fit the selected vocal or monophonic audio phrase.

    selection_mode='clip' analyzes the entire audio clip shown in Detail View.
    To analyze only part of it, mark the phrase with Live's Arrangement Loop and
    use selection_mode='loop'. Audio stays local and is reduced directly to beat-aligned
    pitch-class evidence; no intermediate MIDI conversion is created. bars=0
    follows the full selected duration. The result is a MIDI chord clip aligned
    to the analyzed phrase.
    """
    del ctx
    if not 0 <= bars <= 64:
        return "Error: bars must be 0 (auto) or between 1 and 64"
    if selection_mode not in {"loop", "clip"}:
        return "Error: selection_mode must be 'loop' or 'clip'"
    if target_view not in {"arrangement", "session"}:
        return "Error: target_view must be 'arrangement' or 'session'"
    if not 0.05 <= minimum_pitch_confidence <= 1.0:
        return "Error: minimum_pitch_confidence must be between 0.05 and 1.0"
    if theory_provider not in {"auto", "local", "thiri"}:
        return "Error: theory_provider must be 'auto', 'local', or 'thiri'"
    if voicing_style not in VOICING_STYLES:
        return "Error: unsupported THIRI voicing_style"

    try:
        thiri_client = client_for_provider(theory_provider)
        ableton = get_ableton_connection()
        selection = ableton.send_command(
            "get_selected_audio_context", {"selection_mode": selection_mode}
        )
        audio_context = analyze_selected_audio(
            selection, minimum_confidence=minimum_pitch_confidence
        )
        numerator = int(selection.get("signature_numerator", 4))
        denominator = int(selection.get("signature_denominator", 4))
        if numerator <= 0 or denominator <= 0:
            raise ValueError("The Live Set has an invalid time signature")
        beats_per_bar = numerator * 4.0 / denominator
        selection_length = float(selection["selection_end"]) - float(
            selection["selection_start"]
        )
        if selection_length <= 0.0:
            raise ValueError("The selected audio range must have positive length")
        resolved_bars = (
            max(1, int(math.ceil(selection_length / beats_per_bar - 1e-9)))
            if bars == 0
            else bars
        )
        output_length = selection_length if bars == 0 else resolved_bars * beats_per_bar
        generated = generate_vocal_chords(
            audio_context,
            resolved_bars,
            beats_per_bar=beats_per_bar,
            output_length_beats=output_length,
            seed=seed,
        )
        provider_used = "local"
        provider_warning = ""
        quota = {}
        voice_leading_scores = []
        if thiri_client is not None:
            try:
                midi_voicings = []
                previous_notes = None
                thiri_key = key_symbol(generated["key"])
                for chord in generated["chords"]:
                    result = thiri_client.generate_voicing(
                        chord,
                        style=voicing_style,
                        octave=3,
                        previous_notes=previous_notes,
                        key_context=thiri_key,
                    )
                    midi = result.data.get("midi")
                    notes = result.data.get("notes")
                    if not isinstance(midi, list) or not midi:
                        raise ThiriError("THIRI returned a voicing without MIDI notes")
                    midi_voicings.append([int(pitch) for pitch in midi])
                    previous_notes = (
                        [str(note) for note in notes]
                        if isinstance(notes, list) and notes
                        else None
                    )
                    voice_leading_scores.append(
                        result.data.get("voiceLeadingScore")
                    )
                    if result.quota:
                        quota = result.quota
                generated = replace_generated_voicings(generated, midi_voicings)
                provider_used = "thiri"
            except (ThiriError, TypeError, ValueError) as exc:
                if theory_provider == "thiri":
                    raise ThiriError(str(exc)) from exc
                provider_warning = f"{exc}; local triad voicings were used"
        track_name = f"AI {generated['key']['name']} Vocal Chords"
        destination_time = (
            float(selection["selection_start"]) if target_view == "arrangement" else 0.0
        )
        created = ableton.send_command(
            "create_generated_midi_clip",
            {
                "track_index": target_track_index,
                "target_view": target_view,
                "destination_time": destination_time,
                "length": float(generated["length_beats"]),
                "name": track_name,
                "color": CATEGORIES["music"]["color"],
                "notes": generated["notes"],
            },
        )
        response = {
            "status": "created",
            "selection": {
                "source": selection["selection_source"],
                "track_index": selection["selected_track_index"],
                "track_name": selection["selected_track_name"],
                "clip_index": selection["clip_index"],
                "clip_name": selection["clip_name"],
                "start": selection["selection_start"],
                "end": selection["selection_end"],
            },
            "analysis": generated["key"],
            "analysis_mode": "direct_audio_pitch_class",
            "theory_provider": provider_used,
            "voicing_style": (
                voicing_style if provider_used == "thiri" else "local_triad"
            ),
            "detected_pitch_frame_count": audio_context.voiced_frame_count,
            "mean_pitch_confidence": audio_context.mean_confidence,
            "bars": resolved_bars,
            "length_beats": generated["length_beats"],
            "chords": generated["chords"],
            "degrees": generated["degrees"],
            "created": created,
            "seed": seed,
        }
        if provider_warning:
            response["provider_warning"] = provider_warning
        if provider_used == "thiri":
            response["voice_leading_scores"] = voice_leading_scores
        if quota:
            response["thiri_quota"] = quota
        return json.dumps(response, indent=2)
    except Exception as exc:
        logger.error("Error generating chords for selected audio: %s", exc)
        return f"Error generating chords for selected audio: {exc}"


# Main execution
def main():
    """Run the MCP server"""
    mcp.run()

if __name__ == "__main__":
    main()
