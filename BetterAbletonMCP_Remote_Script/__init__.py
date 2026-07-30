# BetterAbletonMCP_Remote_Script/__init__.py
from __future__ import absolute_import, print_function, unicode_literals

from _Framework.ControlSurface import ControlSurface
import os
import socket
import json
import threading
import time
import traceback

# Change queue import for Python 2
try:
    import Queue as queue  # Python 2
except ImportError:
    import queue  # Python 3

# Constants for socket communication
DEFAULT_PORT = 9877
HOST = "0.0.0.0"


def _normalize_midi_note(note):
    """Convert Live MIDI note values to the socket protocol representation."""
    if isinstance(note, dict):
        pitch = note.get("pitch", 60)
        start_time = note.get("start_time", 0.0)
        duration = note.get("duration", 0.25)
        velocity = note.get("velocity", 100.0)
        mute = note.get("mute", False)
    elif hasattr(note, "pitch"):
        pitch = getattr(note, "pitch", 60)
        start_time = getattr(note, "start_time", 0.0)
        duration = getattr(note, "duration", 0.25)
        velocity = getattr(note, "velocity", 100.0)
        mute = getattr(note, "mute", False)
    else:
        values = list(note)
        pitch = values[0] if len(values) > 0 else 60
        start_time = values[1] if len(values) > 1 else 0.0
        duration = values[2] if len(values) > 2 else 0.25
        velocity = values[3] if len(values) > 3 else 100.0
        mute = values[4] if len(values) > 4 else False

    return {
        "pitch": int(pitch),
        "start_time": float(start_time),
        "duration": float(duration),
        "velocity": float(velocity),
        "mute": bool(mute)
    }

def create_instance(c_instance):
    """Create and return the Better Ableton MCP script instance."""
    return BetterAbletonMCP(c_instance)

class BetterAbletonMCP(ControlSurface):
    """Better Ableton MCP Remote Script for Ableton Live."""
    
    def __init__(self, c_instance):
        """Initialize the control surface"""
        ControlSurface.__init__(self, c_instance)
        self.log_message("Better Ableton MCP Remote Script initializing...")
        
        # Socket server for communication
        self.server = None
        self.client_threads = []
        self.server_thread = None
        self.running = False
        
        # Cache the song reference for easier access
        self._song = self.song()
        
        # Start the socket server
        self.start_server()
        
        self.log_message("Better Ableton MCP initialized")
        
        # Show a message in Ableton
        self.show_message("Better Ableton MCP: Listening for commands on port " + str(DEFAULT_PORT))
    
    def disconnect(self):
        """Called when Ableton closes or the control surface is removed"""
        self.log_message("Better Ableton MCP disconnecting...")
        self.running = False
        
        # Stop the server
        if self.server:
            try:
                self.server.close()
            except:
                pass
        
        # Wait for the server thread to exit
        if self.server_thread and self.server_thread.is_alive():
            self.server_thread.join(1.0)
            
        # Clean up any client threads
        for client_thread in self.client_threads[:]:
            if client_thread.is_alive():
                # We don't join them as they might be stuck
                self.log_message("Client thread still alive during disconnect")
        
        ControlSurface.disconnect(self)
        self.log_message("Better Ableton MCP disconnected")
    
    def start_server(self):
        """Start the socket server in a separate thread"""
        try:
            self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server.bind((HOST, DEFAULT_PORT))
            self.server.listen(5)  # Allow up to 5 pending connections
            
            self.running = True
            self.server_thread = threading.Thread(target=self._server_thread)
            self.server_thread.daemon = True
            self.server_thread.start()
            
            self.log_message("Server started on port " + str(DEFAULT_PORT))
        except Exception as e:
            self.log_message("Error starting server: " + str(e))
            self.show_message("Better Ableton MCP: Error starting server - " + str(e))
    
    def _server_thread(self):
        """Server thread implementation - handles client connections"""
        try:
            self.log_message("Server thread started")
            # Set a timeout to allow regular checking of running flag
            self.server.settimeout(1.0)
            
            while self.running:
                try:
                    # Accept connections with timeout
                    client, address = self.server.accept()
                    self.log_message("Connection accepted from " + str(address))
                    self.show_message("Better Ableton MCP: Client connected")
                    
                    # Handle client in a separate thread
                    client_thread = threading.Thread(
                        target=self._handle_client,
                        args=(client,)
                    )
                    client_thread.daemon = True
                    client_thread.start()
                    
                    # Keep track of client threads
                    self.client_threads.append(client_thread)
                    
                    # Clean up finished client threads
                    self.client_threads = [t for t in self.client_threads if t.is_alive()]
                    
                except socket.timeout:
                    # No connection yet, just continue
                    continue
                except Exception as e:
                    if self.running:  # Only log if still running
                        self.log_message("Server accept error: " + str(e))
                    time.sleep(0.5)
            
            self.log_message("Server thread stopped")
        except Exception as e:
            self.log_message("Server thread error: " + str(e))
    
    def _handle_client(self, client):
        """Handle communication with a connected client"""
        self.log_message("Client handler started")
        client.settimeout(None)  # No timeout for client socket
        buffer = ''  # Changed from b'' to '' for Python 2
        
        try:
            while self.running:
                try:
                    # Receive data
                    data = client.recv(8192)
                    
                    if not data:
                        # Client disconnected
                        self.log_message("Client disconnected")
                        break
                    
                    # Accumulate data in buffer with explicit encoding/decoding
                    try:
                        # Python 3: data is bytes, decode to string
                        buffer += data.decode('utf-8')
                    except AttributeError:
                        # Python 2: data is already string
                        buffer += data
                    
                    try:
                        # Try to parse command from buffer
                        command = json.loads(buffer)  # Removed decode('utf-8')
                        buffer = ''  # Clear buffer after successful parse
                        
                        self.log_message("Received command: " + str(command.get("type", "unknown")))
                        
                        # Process the command and get response
                        response = self._process_command(command)
                        
                        # Send the response with explicit encoding
                        try:
                            # Python 3: encode string to bytes
                            client.sendall(json.dumps(response).encode('utf-8'))
                        except AttributeError:
                            # Python 2: string is already bytes
                            client.sendall(json.dumps(response))
                    except ValueError:
                        # Incomplete data, wait for more
                        continue
                        
                except Exception as e:
                    self.log_message("Error handling client data: " + str(e))
                    self.log_message(traceback.format_exc())
                    
                    # Send error response if possible
                    error_response = {
                        "status": "error",
                        "message": str(e)
                    }
                    try:
                        # Python 3: encode string to bytes
                        client.sendall(json.dumps(error_response).encode('utf-8'))
                    except AttributeError:
                        # Python 2: string is already bytes
                        client.sendall(json.dumps(error_response))
                    except:
                        # If we can't send the error, the connection is probably dead
                        break
                    
                    # For serious errors, break the loop
                    if not isinstance(e, ValueError):
                        break
        except Exception as e:
            self.log_message("Error in client handler: " + str(e))
        finally:
            try:
                client.close()
            except:
                pass
            self.log_message("Client handler stopped")
    
    def _process_command(self, command):
        """Process a command from the client and return a response"""
        command_type = command.get("type", "")
        params = command.get("params", {})
        
        # Initialize response
        response = {
            "status": "success",
            "result": {}
        }
        
        try:
            # Route the command to the appropriate handler
            if command_type == "get_session_info":
                response["result"] = self._get_session_info()
            elif command_type == "get_track_info":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_track_info(track_index)
            elif command_type == "get_organization_snapshot":
                response["result"] = self._get_organization_snapshot()
            elif command_type == "get_midi_context":
                response["result"] = self._get_midi_context(
                    params.get("track_indices", []),
                    params.get("clip_scope", "both"),
                    params.get("max_notes", 4096))
            elif command_type == "get_selected_audio_context":
                response["result"] = self._get_selected_audio_context(
                    params.get("selection_mode", "loop"))
            # Commands that modify Live's state should be scheduled on the main thread
            elif command_type in ["create_midi_track", "create_audio_track", "create_return_track", "set_track_name",
                                 "create_clip", "create_audio_clip", "add_notes_to_clip", "set_clip_name",
                                 "set_tempo", "fire_clip", "stop_clip",
                                 "start_playback", "stop_playback", "load_browser_item",
                                 "apply_organization_plan", "replace_midi_clips",
                                 # Arrangement view – must run on the main thread
                                 "switch_to_arrangement_view", "set_current_song_time",
                                 "duplicate_session_clip_to_arrangement",
                                 "create_generated_midi_clip",
                                 # Device & routing – must run on the main thread
                                 "set_device_parameter", "set_send_amount"]:
                # Use a thread-safe approach with a response queue
                response_queue = queue.Queue()
                
                # Define a function to execute on the main thread
                def main_thread_task():
                    try:
                        result = None
                        if command_type == "create_midi_track":
                            index = params.get("index", -1)
                            result = self._create_midi_track(index)
                        elif command_type == "create_audio_track":
                            index = params.get("index", -1)
                            result = self._create_audio_track(index)
                        elif command_type == "create_return_track":
                            result = self._create_return_track(params.get("name", "Return"))
                        elif command_type == "set_track_name":
                            track_index = params.get("track_index", 0)
                            name = params.get("name", "")
                            result = self._set_track_name(track_index, name)
                        elif command_type == "create_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            length = params.get("length", 4.0)
                            result = self._create_clip(track_index, clip_index, length)
                        elif command_type == "create_audio_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            path = params.get("path", "")
                            result = self._create_audio_clip(track_index, clip_index, path)
                        elif command_type == "add_notes_to_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            notes = params.get("notes", [])
                            result = self._add_notes_to_clip(track_index, clip_index, notes)
                        elif command_type == "set_clip_name":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            name = params.get("name", "")
                            result = self._set_clip_name(track_index, clip_index, name)
                        elif command_type == "set_tempo":
                            tempo = params.get("tempo", 120.0)
                            result = self._set_tempo(tempo)
                        elif command_type == "fire_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            result = self._fire_clip(track_index, clip_index)
                        elif command_type == "stop_clip":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            result = self._stop_clip(track_index, clip_index)
                        elif command_type == "start_playback":
                            result = self._start_playback()
                        elif command_type == "stop_playback":
                            result = self._stop_playback()
                        elif command_type == "apply_organization_plan":
                            result = self._apply_organization_plan(params.get("operations", []))
                        elif command_type == "replace_midi_clips":
                            result = self._replace_midi_clips(params.get("clips", []))
                        elif command_type == "load_instrument_or_effect":
                            track_index = params.get("track_index", 0)
                            uri = params.get("uri", "")
                            result = self._load_instrument_or_effect(track_index, uri)
                        elif command_type == "load_browser_item":
                            track_index = params.get("track_index", 0)
                            item_uri = params.get("item_uri", "")
                            result = self._load_browser_item(track_index, item_uri)
                        # ── Arrangement view commands ──────────────────────────────
                        elif command_type == "switch_to_arrangement_view":
                            result = self._switch_to_arrangement_view()
                        elif command_type == "set_current_song_time":
                            time_val = params.get("time", 0.0)
                            result = self._set_current_song_time(time_val)
                        elif command_type == "duplicate_session_clip_to_arrangement":
                            track_index = params.get("track_index", 0)
                            clip_index = params.get("clip_index", 0)
                            destination_time = params.get("destination_time", 0.0)
                            result = self._duplicate_session_clip_to_arrangement(
                                track_index, clip_index, destination_time)
                        elif command_type == "create_generated_midi_clip":
                            result = self._create_generated_midi_clip(params)
                        elif command_type == "set_device_parameter":
                            result = self._handle_set_device_parameter(params)
                        elif command_type == "set_send_amount":
                            result = self._handle_set_send_amount(params)

                        # Put the result in the queue
                        response_queue.put({"status": "success", "result": result})
                    except Exception as e:
                        self.log_message("Error in main thread task: " + str(e))
                        self.log_message(traceback.format_exc())
                        response_queue.put({"status": "error", "message": str(e)})
                
                # Schedule the task to run on the main thread
                try:
                    self.schedule_message(0, main_thread_task)
                except AssertionError:
                    # If we're already on the main thread, execute directly
                    main_thread_task()
                
                # Wait for the response with a timeout. Some commands (notably
                # create_audio_clip, which decodes/imports the audio file on
                # the main thread) can take longer than the default 10s on
                # larger files — give them more headroom.
                long_running_commands = {"create_audio_clip": 60.0}
                queue_timeout = long_running_commands.get(command_type, 10.0)
                try:
                    task_response = response_queue.get(timeout=queue_timeout)
                    if task_response.get("status") == "error":
                        response["status"] = "error"
                        response["message"] = task_response.get("message", "Unknown error")
                    else:
                        response["result"] = task_response.get("result", {})
                except queue.Empty:
                    response["status"] = "error"
                    response["message"] = "Timeout waiting for operation to complete"
            elif command_type == "get_browser_item":
                uri = params.get("uri", None)
                path = params.get("path", None)
                response["result"] = self._get_browser_item(uri, path)
            elif command_type == "get_browser_categories":
                category_type = params.get("category_type", "all")
                response["result"] = self._get_browser_categories(category_type)
            elif command_type == "get_browser_items":
                path = params.get("path", "")
                item_type = params.get("item_type", "all")
                response["result"] = self._get_browser_items(path, item_type)
            # Add the new browser commands
            elif command_type == "get_browser_tree":
                category_type = params.get("category_type", "all")
                response["result"] = self.get_browser_tree(category_type)
            elif command_type == "get_browser_items_at_path":
                path = params.get("path", "")
                response["result"] = self.get_browser_items_at_path(path)
            # Read-only arrangement command – no main-thread scheduling required
            elif command_type == "get_arrangement_clips":
                track_index = params.get("track_index", 0)
                response["result"] = self._get_arrangement_clips(track_index)
            # Return track & rack chain commands – read-only
            elif command_type == "get_return_tracks":
                response["result"] = self._handle_get_return_tracks(params)
            elif command_type == "get_rack_chains":
                response["result"] = self._handle_get_rack_chains(params)
            else:
                response["status"] = "error"
                response["message"] = "Unknown command: " + command_type
        except Exception as e:
            self.log_message("Error processing command: " + str(e))
            self.log_message(traceback.format_exc())
            response["status"] = "error"
            response["message"] = str(e)
        
        return response
    
    # Command implementations
    
    def _safe_song_property(self, attr, cast, default):
        """Read self._song.<attr> with cast, returning default on common failures.
        Catches only narrow exceptions so genuine bugs still surface."""
        try:
            return cast(getattr(self._song, attr))
        except (AttributeError, TypeError, ValueError):
            return default

    def _get_session_info(self):
        """Get information about the current session"""
        try:
            result = {
                "tempo": self._song.tempo,
                "signature_numerator": self._song.signature_numerator,
                "signature_denominator": self._song.signature_denominator,
                "track_count": len(self._song.tracks),
                "return_track_count": len(self._song.return_tracks),
                "master_track": {
                    "name": "Master",
                    "volume": self._song.master_track.mixer_device.volume.value,
                    "panning": self._song.master_track.mixer_device.panning.value
                },
                # Transport / playback state — lets clients render a live
                # playhead without polling separately. Each property is read
                # via _safe_song_property so an attribute missing on a given
                # Live version falls back to its default rather than breaking
                # the response shape.
                "is_playing":        self._safe_song_property("is_playing",        bool,  False),
                "current_song_time": self._safe_song_property("current_song_time", float, 0.0),
                "song_length":       self._safe_song_property("song_length",       float, 0.0),
                "loop":              self._safe_song_property("loop",              bool,  False),
                "loop_start":        self._safe_song_property("loop_start",        float, 0.0),
                "loop_length":       self._safe_song_property("loop_length",       float, 0.0),
            }
            return result
        except Exception as e:
            self.log_message("Error getting session info: " + str(e))
            raise
    
    def _get_track_info(self, track_index):
        """Get information about a track"""
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")
            
            track = self._song.tracks[track_index]
            
            # Get clip slots
            clip_slots = []
            for slot_index, slot in enumerate(track.clip_slots):
                clip_info = None
                if slot.has_clip:
                    clip = slot.clip
                    clip_info = {
                        "name": clip.name,
                        "length": clip.length,
                        "is_playing": clip.is_playing,
                        "is_recording": clip.is_recording
                    }
                
                clip_slots.append({
                    "index": slot_index,
                    "has_clip": slot.has_clip,
                    "clip": clip_info
                })
            
            # Get devices
            devices = []
            for device_index, device in enumerate(track.devices):
                devices.append({
                    "index": device_index,
                    "name": device.name,
                    "class_name": device.class_name,
                    "type": self._get_device_type(device)
                })
            
            result = {
                "index": track_index,
                "name": track.name,
                "is_audio_track": track.has_audio_input,
                "is_midi_track": track.has_midi_input,
                "mute": track.mute,
                "solo": track.solo,
                "arm": track.arm,
                "volume": track.mixer_device.volume.value,
                "panning": track.mixer_device.panning.value,
                "clip_slots": clip_slots,
                "devices": devices
            }
            return result
        except Exception as e:
            self.log_message("Error getting track info: " + str(e))
            raise

    def _clip_summary(self, clip, index):
        return {
            "index": index,
            "name": getattr(clip, "name", ""),
            "color": int(getattr(clip, "color", 0)),
            "length": float(getattr(clip, "length", 0.0)),
            "is_midi_clip": bool(getattr(clip, "is_midi_clip", False))
        }

    def _get_organization_snapshot(self):
        """Return the lightweight set metadata used by the organizer."""
        tracks = []
        for track_index, track in enumerate(self._song.tracks):
            devices = []
            for device in track.devices:
                devices.append({
                    "name": getattr(device, "name", ""),
                    "class_name": getattr(device, "class_name", "")
                })

            session_clips = []
            for slot_index, slot in enumerate(track.clip_slots):
                if slot.has_clip:
                    session_clips.append(self._clip_summary(slot.clip, slot_index))

            arrangement_clips = []
            for clip_index, clip in enumerate(getattr(track, "arrangement_clips", [])):
                arrangement_clips.append(self._clip_summary(clip, clip_index))

            group_name = ""
            try:
                if bool(getattr(track, "is_grouped", False)):
                    group_name = getattr(track.group_track, "name", "")
            except (AttributeError, RuntimeError):
                group_name = ""

            tracks.append({
                "index": track_index,
                "name": track.name,
                "color": int(getattr(track, "color", 0)),
                "is_audio_track": bool(track.has_audio_input),
                "is_midi_track": bool(track.has_midi_input),
                "is_group": bool(getattr(track, "is_foldable", False)),
                "is_grouped": bool(getattr(track, "is_grouped", False)),
                "group_name": group_name,
                "devices": devices,
                "session_clips": session_clips,
                "arrangement_clips": arrangement_clips
            })
        return {"tracks": tracks, "track_count": len(tracks)}

    def _read_clip_notes(self, clip, remaining):
        if remaining <= 0 or not bool(getattr(clip, "is_midi_clip", False)):
            return []
        raw_notes = []
        if hasattr(clip, "get_all_notes_extended"):
            result = clip.get_all_notes_extended()
            raw_notes = result.get("notes", []) if isinstance(result, dict) else result
        elif hasattr(clip, "get_notes"):
            raw_notes = clip.get_notes(0.0, 0, max(0.0, float(clip.length)), 128)

        notes = []
        for note in list(raw_notes)[:remaining]:
            notes.append(_normalize_midi_note(note))
        return notes

    def _get_midi_context(self, track_indices, clip_scope, max_notes):
        """Read MIDI material from specified tracks for harmonic analysis."""
        if not track_indices:
            track_indices = list(range(len(self._song.tracks)))
        # Selecting a Group Track implicitly selects all of its descendants.
        expanded_indices = []
        for requested_index in track_indices:
            if requested_index < 0 or requested_index >= len(self._song.tracks):
                raise IndexError("Track index out of range: " + str(requested_index))
            if requested_index not in expanded_indices:
                expanded_indices.append(requested_index)
            requested_track = self._song.tracks[requested_index]
            if bool(getattr(requested_track, "is_foldable", False)):
                for candidate_index, candidate in enumerate(self._song.tracks):
                    current = candidate
                    while bool(getattr(current, "is_grouped", False)):
                        current = current.group_track
                        if current == requested_track:
                            if candidate_index not in expanded_indices:
                                expanded_indices.append(candidate_index)
                            break
        track_indices = expanded_indices
        max_notes = max(1, min(int(max_notes), 20000))
        result_tracks = []
        note_count = 0

        for track_index in track_indices:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range: " + str(track_index))
            track = self._song.tracks[track_index]
            clips = []
            if clip_scope in ("session", "both"):
                for clip_index, slot in enumerate(track.clip_slots):
                    if slot.has_clip and bool(getattr(slot.clip, "is_midi_clip", False)):
                        notes = self._read_clip_notes(slot.clip, max_notes - note_count)
                        note_count += len(notes)
                        clips.append({"view": "session", "index": clip_index,
                                      "name": slot.clip.name, "length": float(slot.clip.length),
                                      "notes": notes})
                    if note_count >= max_notes:
                        break
            if clip_scope in ("arrangement", "both") and note_count < max_notes:
                for clip_index, clip in enumerate(getattr(track, "arrangement_clips", [])):
                    if bool(getattr(clip, "is_midi_clip", False)):
                        notes = self._read_clip_notes(clip, max_notes - note_count)
                        note_count += len(notes)
                        clips.append({"view": "arrangement", "index": clip_index,
                                      "name": clip.name, "length": float(clip.length),
                                      "notes": notes})
                    if note_count >= max_notes:
                        break
            result_tracks.append({"index": track_index, "name": track.name, "clips": clips})
            if note_count >= max_notes:
                break
        return {"tracks": result_tracks, "note_count": note_count, "truncated": note_count >= max_notes}

    def _get_selected_audio_context(self, selection_mode):
        """Describe the selected Arrangement audio clip and requested analysis range."""
        if selection_mode not in ("loop", "clip"):
            raise ValueError("selection_mode must be 'loop' or 'clip'")
        selected_track = getattr(self._song.view, "selected_track", None)
        detail_clip = getattr(self._song.view, "detail_clip", None)
        if selected_track is None:
            raise ValueError("Select the vocal track in Arrangement View")
        if detail_clip is None or not bool(getattr(detail_clip, "is_audio_clip", False)):
            raise ValueError("Select an Arrangement audio clip and show it in Clip View")

        track_index = -1
        clip_index = -1
        for candidate_track_index, track in enumerate(self._song.tracks):
            if track == selected_track:
                track_index = candidate_track_index
            for candidate_clip_index, clip in enumerate(getattr(track, "arrangement_clips", [])):
                if clip == detail_clip:
                    if track != selected_track:
                        raise ValueError("The Detail View clip is not on the selected track")
                    track_index = candidate_track_index
                    clip_index = candidate_clip_index
        if track_index < 0 or clip_index < 0:
            raise ValueError("The selected audio clip must be in Arrangement View")
        if selection_mode == "loop" and not bool(getattr(self._song, "loop", False)):
            raise ValueError(
                "Arrangement Loop is off. Select the vocal phrase, press Cmd-L/Ctrl-L, and retry"
            )

        clip_start = float(detail_clip.start_time)
        clip_end = float(detail_clip.end_time)
        if selection_mode == "loop":
            loop_start = float(self._song.loop_start)
            loop_end = loop_start + float(self._song.loop_length)
            selection_start = max(clip_start, loop_start)
            selection_end = min(clip_end, loop_end)
            if selection_end <= selection_start:
                raise ValueError("The Arrangement Loop does not overlap the selected audio clip")
            selection_source = "arrangement_loop"
        else:
            selection_start = clip_start
            selection_end = clip_end
            selection_source = "detail_clip"

        warp_markers = []
        for marker in list(getattr(detail_clip, "warp_markers", [])):
            if isinstance(marker, dict):
                sample_time = marker.get("sample_time", 0.0)
                beat_time = marker.get("beat_time", 0.0)
            elif hasattr(marker, "sample_time"):
                sample_time = marker.sample_time
                beat_time = marker.beat_time
            else:
                sample_time = marker[0]
                beat_time = marker[1]
            warp_markers.append({
                "sample_time": float(sample_time),
                "beat_time": float(beat_time)
            })

        return {
            "selected_track_index": track_index,
            "selected_track_name": getattr(selected_track, "name", "Selected audio"),
            "clip_index": clip_index,
            "clip_name": getattr(detail_clip, "name", "Selected audio"),
            "file_path": getattr(detail_clip, "file_path", ""),
            "clip_start": clip_start,
            "clip_end": clip_end,
            "selection_start": selection_start,
            "selection_end": selection_end,
            "selection_source": selection_source,
            "warping": bool(getattr(detail_clip, "warping", False)),
            "warp_mode": int(getattr(detail_clip, "warp_mode", -1)),
            "warp_markers": warp_markers,
            "start_marker": float(getattr(detail_clip, "start_marker", 0.0)),
            "pitch_coarse": float(getattr(detail_clip, "pitch_coarse", 0.0)),
            "pitch_fine": float(getattr(detail_clip, "pitch_fine", 0.0)),
            "tempo": float(getattr(self._song, "tempo", 120.0)),
            "signature_numerator": int(getattr(self._song, "signature_numerator", 4)),
            "signature_denominator": int(getattr(self._song, "signature_denominator", 4))
        }

    def _apply_organization_plan(self, operations):
        """Rename/recolor tracks and clips in a single Ableton undo step."""
        changed_tracks = 0
        changed_clips = 0
        began_undo = False
        try:
            if hasattr(self._song, "begin_undo_step"):
                self._song.begin_undo_step()
                began_undo = True
            for operation in operations:
                track_index = int(operation.get("track_index", -1))
                if track_index < 0 or track_index >= len(self._song.tracks):
                    raise IndexError("Track index out of range: " + str(track_index))
                track = self._song.tracks[track_index]
                if "name" in operation:
                    track.name = operation["name"]
                if "color" in operation:
                    track.color = int(operation["color"])
                changed_tracks += 1

                for clip_operation in operation.get("clips", []):
                    clip_index = int(clip_operation.get("index", -1))
                    if clip_operation.get("view") == "session":
                        if clip_index < 0 or clip_index >= len(track.clip_slots):
                            continue
                        slot = track.clip_slots[clip_index]
                        if not slot.has_clip:
                            continue
                        clip = slot.clip
                    else:
                        arrangement = list(getattr(track, "arrangement_clips", []))
                        if clip_index < 0 or clip_index >= len(arrangement):
                            continue
                        clip = arrangement[clip_index]
                    if "name" in clip_operation:
                        clip.name = clip_operation["name"]
                    if "color" in clip_operation:
                        clip.color = int(clip_operation["color"])
                    changed_clips += 1
            return {"changed_tracks": changed_tracks, "changed_clips": changed_clips}
        finally:
            if began_undo and hasattr(self._song, "end_undo_step"):
                self._song.end_undo_step()

    def _create_midi_track(self, index):
        """Create a new MIDI track at the specified index"""
        try:
            # Create the track
            self._song.create_midi_track(index)
            
            # Get the new track
            new_track_index = len(self._song.tracks) - 1 if index == -1 else index
            new_track = self._song.tracks[new_track_index]
            
            result = {
                "index": new_track_index,
                "name": new_track.name
            }
            return result
        except Exception as e:
            self.log_message("Error creating MIDI track: " + str(e))
            raise

    def _create_audio_track(self, index):
        """Create a new audio track at the specified index."""
        self._song.create_audio_track(index)
        new_track_index = len(self._song.tracks) - 1 if index == -1 else index
        new_track = self._song.tracks[new_track_index]
        return {"index": new_track_index, "name": new_track.name}

    def _create_return_track(self, name):
        """Create and name a return track."""
        self._song.create_return_track()
        return_index = len(self._song.return_tracks) - 1
        track = self._song.return_tracks[return_index]
        track.name = name
        return {"index": return_index, "name": track.name}
    
    
    def _set_track_name(self, track_index, name):
        """Set the name of a track"""
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")
            
            # Set the name
            track = self._song.tracks[track_index]
            track.name = name
            
            result = {
                "name": track.name
            }
            return result
        except Exception as e:
            self.log_message("Error setting track name: " + str(e))
            raise
    
    def _create_clip(self, track_index, clip_index, length):
        """Create a new MIDI clip in the specified track and clip slot"""
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")
            
            track = self._song.tracks[track_index]
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            # Check if the clip slot already has a clip
            if clip_slot.has_clip:
                raise Exception("Clip slot already has a clip")
            
            # Create the clip
            clip_slot.create_clip(length)
            
            result = {
                "name": clip_slot.clip.name,
                "length": clip_slot.clip.length
            }
            return result
        except Exception as e:
            self.log_message("Error creating clip: " + str(e))
            raise

    def _create_audio_clip(self, track_index, clip_index, path):
        """Create an audio clip in the specified audio track clip slot by importing a file.

        Requires Ableton Live 12.0.5 or newer (the underlying
        ClipSlot.create_audio_clip Live API was introduced in 12.0.5 — it is
        not available in earlier 12.0.x releases).
        """
        try:
            if not path:
                raise ValueError("Audio file path is required")

            if not os.path.isabs(path):
                raise ValueError("Audio file path must be absolute (got: %s)" % path)

            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")

            track = self._song.tracks[track_index]

            # Must be an audio track. Audio tracks expose audio input; MIDI
            # tracks don't. Reject MIDI / return tracks up front so the caller
            # gets a clear error instead of a Live API exception.
            if getattr(track, "has_midi_input", False) or not getattr(track, "has_audio_input", True):
                raise ValueError("Track %d is not an audio track" % track_index)

            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")

            clip_slot = track.clip_slots[clip_index]

            if clip_slot.has_clip:
                raise Exception("Clip slot already has a clip")

            if not hasattr(clip_slot, "create_audio_clip"):
                raise Exception(
                    "ClipSlot.create_audio_clip is unavailable in this Ableton Live "
                    "version. Requires Live 12.0.5 or newer."
                )

            clip_slot.create_audio_clip(path)

            result = {
                "name": clip_slot.clip.name,
                "length": clip_slot.clip.length,
                "is_audio_clip": clip_slot.clip.is_audio_clip
            }
            return result
        except Exception as e:
            self.log_message("Error creating audio clip: " + str(e))
            raise

    def _add_notes_to_clip(self, track_index, clip_index, notes):
        """Add MIDI notes to a clip"""
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")
            
            track = self._song.tracks[track_index]
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            
            clip = clip_slot.clip
            
            # Convert note data to Live's format
            live_notes = []
            for note in notes:
                pitch = note.get("pitch", 60)
                start_time = note.get("start_time", 0.0)
                duration = note.get("duration", 0.25)
                velocity = note.get("velocity", 100)
                mute = note.get("mute", False)
                
                live_notes.append((pitch, start_time, duration, velocity, mute))
            
            # Add the notes
            clip.set_notes(tuple(live_notes))
            
            result = {
                "note_count": len(notes)
            }
            return result
        except Exception as e:
            self.log_message("Error adding notes to clip: " + str(e))
            raise

    def _resolve_midi_clip(self, track_index, view, clip_index):
        if track_index < 0 or track_index >= len(self._song.tracks):
            raise IndexError("Track index out of range")
        track = self._song.tracks[track_index]
        if view == "session":
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Session clip index out of range")
            slot = track.clip_slots[clip_index]
            if not slot.has_clip:
                raise Exception("No clip in Session slot")
            clip = slot.clip
        elif view == "arrangement":
            arrangement = list(getattr(track, "arrangement_clips", []))
            if clip_index < 0 or clip_index >= len(arrangement):
                raise IndexError("Arrangement clip index out of range")
            clip = arrangement[clip_index]
        else:
            raise ValueError("view must be 'session' or 'arrangement'")
        if not bool(getattr(clip, "is_midi_clip", False)):
            raise ValueError("Selected clip is not a MIDI clip")
        return clip

    def _replace_clip_notes(self, clip, notes):
        """Replace every note using the newest API available in this Live version."""
        live_notes = []
        note_dicts = []
        for note in notes:
            pitch = int(note.get("pitch", 60))
            start_time = float(note.get("start_time", 0.0))
            duration = float(note.get("duration", 0.25))
            velocity = float(note.get("velocity", 100))
            mute = bool(note.get("mute", False))
            live_notes.append((pitch, start_time, duration, velocity, mute))
            note_dicts.append({
                "pitch": pitch, "start_time": start_time, "duration": duration,
                "velocity": velocity, "mute": mute
            })

        if hasattr(clip, "get_all_notes_extended") and hasattr(clip, "add_new_notes"):
            existing = clip.get_all_notes_extended()
            existing_notes = existing.get("notes", []) if isinstance(existing, dict) else existing
            note_ids = [note.get("note_id") for note in existing_notes if isinstance(note, dict) and note.get("note_id") is not None]
            if note_ids and hasattr(clip, "remove_notes_by_id"):
                clip.remove_notes_by_id(note_ids)
            elif hasattr(clip, "remove_notes_extended"):
                clip.remove_notes_extended(0, 128, -100000.0, 2000000.0)
            if note_dicts:
                clip.add_new_notes({"notes": note_dicts})
        else:
            clip.select_all_notes()
            if hasattr(clip, "replace_selected_notes"):
                clip.replace_selected_notes(tuple(live_notes))
            else:
                clip.remove_notes(0.0, 0, max(1.0, float(clip.length) + 1.0), 128)
                if live_notes:
                    clip.set_notes(tuple(live_notes))
            clip.deselect_all_notes()

    def _replace_midi_clips(self, clip_operations):
        """Apply cleaned notes to several clips as one Ableton undo step."""
        began_undo = False
        changed = []
        try:
            if hasattr(self._song, "begin_undo_step"):
                self._song.begin_undo_step()
                began_undo = True
            for operation in clip_operations:
                track_index = int(operation.get("track_index", -1))
                view = operation.get("view", "session")
                clip_index = int(operation.get("clip_index", -1))
                notes = operation.get("notes", [])
                clip = self._resolve_midi_clip(track_index, view, clip_index)
                self._replace_clip_notes(clip, notes)
                changed.append({
                    "track_index": track_index, "view": view,
                    "clip_index": clip_index, "note_count": len(notes)
                })
            return {"changed_clips": len(changed), "clips": changed}
        finally:
            if began_undo and hasattr(self._song, "end_undo_step"):
                self._song.end_undo_step()
    
    def _set_clip_name(self, track_index, clip_index, name):
        """Set the name of a clip"""
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")
            
            track = self._song.tracks[track_index]
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            
            clip = clip_slot.clip
            clip.name = name
            
            result = {
                "name": clip.name
            }
            return result
        except Exception as e:
            self.log_message("Error setting clip name: " + str(e))
            raise
    
    def _set_tempo(self, tempo):
        """Set the tempo of the session"""
        try:
            self._song.tempo = tempo
            
            result = {
                "tempo": self._song.tempo
            }
            return result
        except Exception as e:
            self.log_message("Error setting tempo: " + str(e))
            raise
    
    def _fire_clip(self, track_index, clip_index):
        """Fire a clip"""
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")
            
            track = self._song.tracks[track_index]
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            if not clip_slot.has_clip:
                raise Exception("No clip in slot")
            
            clip_slot.fire()
            
            result = {
                "fired": True
            }
            return result
        except Exception as e:
            self.log_message("Error firing clip: " + str(e))
            raise
    
    def _stop_clip(self, track_index, clip_index):
        """Stop a clip"""
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")
            
            track = self._song.tracks[track_index]
            
            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip index out of range")
            
            clip_slot = track.clip_slots[clip_index]
            
            clip_slot.stop()
            
            result = {
                "stopped": True
            }
            return result
        except Exception as e:
            self.log_message("Error stopping clip: " + str(e))
            raise
    
    
    def _start_playback(self):
        """Start playing the session"""
        try:
            self._song.start_playing()
            
            result = {
                "playing": self._song.is_playing
            }
            return result
        except Exception as e:
            self.log_message("Error starting playback: " + str(e))
            raise
    
    def _stop_playback(self):
        """Stop playing the session"""
        try:
            self._song.stop_playing()
            
            result = {
                "playing": self._song.is_playing
            }
            return result
        except Exception as e:
            self.log_message("Error stopping playback: " + str(e))
            raise
    
    # ── Arrangement view implementations ──────────────────────────────────────

    def _switch_to_arrangement_view(self):
        """Switch Ableton's main window to the Arrangement view"""
        try:
            self.application().view.show_view("Arranger")
            return {"view": "Arranger"}
        except Exception as e:
            self.log_message("Error switching to arrangement view: " + str(e))
            raise

    def _set_current_song_time(self, time_val):
        """Move the arrangement playhead to a position in beats"""
        try:
            self._song.current_song_time = float(time_val)
            return {"current_song_time": self._song.current_song_time}
        except Exception as e:
            self.log_message("Error setting current song time: " + str(e))
            raise

    def _get_arrangement_clips(self, track_index):
        """Return all clips placed in the Arrangement timeline for a track.

        Each clip dict contains:
          name, start_time, end_time, length, color,
          is_midi_clip, is_audio_clip, is_playing
        """
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")

            track = self._song.tracks[track_index]
            clips = []

            # track.arrangement_clips is available in Live 11 / 12
            for clip in track.arrangement_clips:
                clips.append({
                    "name": clip.name,
                    "start_time": clip.start_time,
                    "end_time": clip.end_time,
                    "length": clip.length,
                    "color": clip.color,
                    "is_midi_clip": clip.is_midi_clip,
                    "is_audio_clip": clip.is_audio_clip,
                    "is_playing": clip.is_playing
                })

            return {
                "track_index": track_index,
                "track_name": track.name,
                "clip_count": len(clips),
                "clips": clips
            }
        except Exception as e:
            self.log_message("Error getting arrangement clips: " + str(e))
            raise

    def _create_generated_midi_clip(self, params):
        """Create a fully populated generated MIDI clip as one undoable operation."""
        track_index = int(params.get("track_index", -1))
        target_view = params.get("target_view", "arrangement")
        destination_time = float(params.get("destination_time", 0.0))
        length = float(params.get("length", 16.0))
        name = str(params.get("name", "Generated Chords"))
        color = int(params.get("color", 0))
        notes = params.get("notes", [])
        if target_view not in ("arrangement", "session"):
            raise ValueError("target_view must be 'arrangement' or 'session'")
        if length <= 0.0 or destination_time < 0.0:
            raise ValueError("Clip length must be positive and destination time cannot be negative")
        if not notes:
            raise ValueError("Generated clip must contain at least one MIDI note")
        for note in notes:
            pitch = int(note.get("pitch", -1))
            start_time = float(note.get("start_time", -1.0))
            duration = float(note.get("duration", 0.0))
            if pitch < 0 or pitch > 127 or start_time < 0.0 or duration <= 0.0:
                raise ValueError("Generated MIDI note is invalid")
            if start_time + duration > length + 1e-6:
                raise ValueError("Generated MIDI note extends beyond the clip length")

        create_track = track_index == -1
        if not create_track:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Target track index out of range")
            track = self._song.tracks[track_index]
            if not bool(getattr(track, "has_midi_input", False)):
                raise ValueError("Target track is not a MIDI track")
            if bool(getattr(track, "is_frozen", False)):
                raise ValueError("Target track is frozen")
            if target_view == "arrangement":
                destination_end = destination_time + length
                for clip in getattr(track, "arrangement_clips", []):
                    if float(clip.start_time) < destination_end and float(clip.end_time) > destination_time:
                        raise ValueError("Target range overlaps an existing Arrangement clip")
            elif not any(not slot.has_clip for slot in track.clip_slots):
                raise ValueError("Target track has no empty Session slots")

        began_undo = False
        created_track_index = None
        created_arrangement_clip = None
        created_session_slot = None
        try:
            if hasattr(self._song, "begin_undo_step"):
                self._song.begin_undo_step()
                began_undo = True
            if create_track:
                self._song.create_midi_track(-1)
                track_index = len(self._song.tracks) - 1
                created_track_index = track_index
            track = self._song.tracks[track_index]
            if create_track:
                track.name = name
                track.color = color

            if target_view == "arrangement":
                if hasattr(track, "create_midi_clip"):
                    clip = track.create_midi_clip(destination_time, length)
                    if clip is None:
                        matches = [
                            candidate for candidate in getattr(track, "arrangement_clips", [])
                            if abs(float(candidate.start_time) - destination_time) < 1e-6
                            and abs(float(candidate.end_time) - destination_time - length) < 1e-6
                        ]
                        if not matches:
                            raise RuntimeError("Live created no discoverable Arrangement MIDI clip")
                        clip = matches[-1]
                    created_arrangement_clip = clip
                    clip.name = name
                    clip.color = color
                    self._replace_clip_notes(clip, notes)
                    clip_index = list(getattr(track, "arrangement_clips", [])).index(clip)
                else:
                    empty_slots = [
                        index for index, slot in enumerate(track.clip_slots) if not slot.has_clip
                    ]
                    if not empty_slots:
                        raise RuntimeError(
                            "This Live version needs an empty Session slot for Arrangement generation"
                        )
                    clip_index = empty_slots[0]
                    slot = track.clip_slots[clip_index]
                    created_session_slot = slot
                    slot.create_clip(length)
                    slot.clip.name = name
                    slot.clip.color = color
                    self._replace_clip_notes(slot.clip, notes)
                    track.duplicate_clip_to_arrangement(slot.clip, destination_time)
                    arrangement = list(getattr(track, "arrangement_clips", []))
                    if arrangement:
                        created_arrangement_clip = arrangement[-1]
                    if hasattr(slot, "delete_clip"):
                        slot.delete_clip()
                        created_session_slot = None
                    clip_index = max(0, len(arrangement) - 1)
            else:
                empty_slots = [
                    index for index, slot in enumerate(track.clip_slots) if not slot.has_clip
                ]
                if not empty_slots:
                    raise RuntimeError("Target track has no empty Session slots")
                clip_index = empty_slots[0]
                slot = track.clip_slots[clip_index]
                created_session_slot = slot
                slot.create_clip(length)
                slot.clip.name = name
                slot.clip.color = color
                self._replace_clip_notes(slot.clip, notes)

            return {
                "track_index": track_index,
                "track_name": track.name,
                "view": target_view,
                "clip_index": clip_index,
                "clip_name": name,
                "destination_time": destination_time,
                "length": length,
                "note_count": len(notes),
                "created_track": create_track
            }
        except Exception:
            if created_track_index is not None:
                try:
                    self._song.delete_track(created_track_index)
                except Exception as rollback_error:
                    self.log_message("Generated-track rollback failed: " + str(rollback_error))
            else:
                if created_arrangement_clip is not None and hasattr(track, "delete_clip"):
                    try:
                        track.delete_clip(created_arrangement_clip)
                    except Exception as rollback_error:
                        self.log_message("Generated-clip rollback failed: " + str(rollback_error))
                if (
                    created_session_slot is not None
                    and bool(getattr(created_session_slot, "has_clip", False))
                    and hasattr(created_session_slot, "delete_clip")
                ):
                    try:
                        created_session_slot.delete_clip()
                    except Exception as rollback_error:
                        self.log_message("Generated-slot rollback failed: " + str(rollback_error))
            raise
        finally:
            if began_undo and hasattr(self._song, "end_undo_step"):
                self._song.end_undo_step()

    def _duplicate_session_clip_to_arrangement(self, track_index, clip_index, destination_time):
        """Copy a Session-view clip into the Arrangement timeline.

        Uses the real Live API:
          track.duplicate_clip_to_arrangement(clip, destination_time)

        Available in Live 11 / 12.  destination_time is in beats from the
        start of the arrangement.
        """
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")

            track = self._song.tracks[track_index]

            if clip_index < 0 or clip_index >= len(track.clip_slots):
                raise IndexError("Clip slot index out of range")

            clip_slot = track.clip_slots[clip_index]

            if not clip_slot.has_clip:
                raise Exception(
                    "No clip in slot " + str(clip_index) +
                    " on track " + str(track_index)
                )

            clip = clip_slot.clip

            # Duplicate to arrangement at the requested beat position
            track.duplicate_clip_to_arrangement(clip, float(destination_time))

            return {
                "success": True,
                "track_index": track_index,
                "track_name": track.name,
                "clip_name": clip.name,
                "destination_time": destination_time
            }
        except Exception as e:
            self.log_message("Error duplicating clip to arrangement: " + str(e))
            raise

    # ── Browser implementations ───────────────────────────────────────────────

    def _get_browser_item(self, uri, path):
        """Get a browser item by URI or path"""
        try:
            # Access the application's browser instance instead of creating a new one
            app = self.application()
            if not app:
                raise RuntimeError("Could not access Live application")
                
            result = {
                "uri": uri,
                "path": path,
                "found": False
            }
            
            # Try to find by URI first if provided
            if uri:
                item = self._find_browser_item_by_uri(app.browser, uri)
                if item:
                    result["found"] = True
                    result["item"] = {
                        "name": item.name,
                        "is_folder": item.is_folder,
                        "is_device": item.is_device,
                        "is_loadable": item.is_loadable,
                        "uri": item.uri
                    }
                    return result
            
            # If URI not provided or not found, try by path
            if path:
                # Parse the path and navigate to the specified item
                path_parts = path.split("/")
                
                # Determine the root based on the first part
                current_item = None
                if path_parts[0].lower() == "instruments":
                    current_item = app.browser.instruments
                elif path_parts[0].lower() == "sounds":
                    current_item = app.browser.sounds
                elif path_parts[0].lower() == "drums":
                    current_item = app.browser.drums
                elif path_parts[0].lower() == "audio_effects":
                    current_item = app.browser.audio_effects
                elif path_parts[0].lower() == "midi_effects":
                    current_item = app.browser.midi_effects
                else:
                    # Default to instruments if not specified
                    current_item = app.browser.instruments
                    # Don't skip the first part in this case
                    path_parts = ["instruments"] + path_parts
                
                # Navigate through the path
                for i in range(1, len(path_parts)):
                    part = path_parts[i]
                    if not part:  # Skip empty parts
                        continue
                    
                    found = False
                    for child in current_item.children:
                        if child.name.lower() == part.lower():
                            current_item = child
                            found = True
                            break
                    
                    if not found:
                        result["error"] = "Path part '{0}' not found".format(part)
                        return result
                
                # Found the item
                result["found"] = True
                result["item"] = {
                    "name": current_item.name,
                    "is_folder": current_item.is_folder,
                    "is_device": current_item.is_device,
                    "is_loadable": current_item.is_loadable,
                    "uri": current_item.uri
                }
            
            return result
        except Exception as e:
            self.log_message("Error getting browser item: " + str(e))
            self.log_message(traceback.format_exc())
            raise   
    
    
    
    def _load_browser_item(self, track_index, item_uri):
        """Load a browser item onto a track by its URI"""
        try:
            if track_index < 0 or track_index >= len(self._song.tracks):
                raise IndexError("Track index out of range")
            
            track = self._song.tracks[track_index]
            
            # Access the application's browser instance instead of creating a new one
            app = self.application()
            
            # Find the browser item by URI
            item = self._find_browser_item_by_uri(app.browser, item_uri)
            
            if not item:
                raise ValueError("Browser item with URI '{0}' not found".format(item_uri))
            
            # Select the track
            self._song.view.selected_track = track
            
            # Load the item
            app.browser.load_item(item)
            
            result = {
                "loaded": True,
                "item_name": item.name,
                "track_name": track.name,
                "uri": item_uri
            }
            return result
        except Exception as e:
            self.log_message("Error loading browser item: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise
    
    # Substring markers that point a URI at a likely root. If no marker
    # matches we fall back to the default order, so this is purely an
    # optimisation — never a correctness change.
    _URI_ROOT_HINTS = (
        ('plugins',       ('vst:', 'vst3:', 'au:', 'query:plugins', 'plugin#')),
        ('max_for_live',  ('max for live', 'maxforlive', 'm4l', 'query:max')),
        ('user_library',  ('user library', 'userlibrary', 'query:user library', 'query:user-library')),
        ('packs',         ('query:packs', '/packs/')),
        ('samples',       ('query:samples', 'sample:', '/samples/')),
        ('drums',         ('query:drums', '/drums/')),
        ('instruments',   ('query:instruments', '/instruments/')),
        ('sounds',        ('query:sounds', '/sounds/')),
        ('audio_effects', ('query:audio effects', 'audioeffects', '/audio_effects/')),
        ('midi_effects',  ('query:midi effects', 'midieffects', '/midi_effects/')),
    )

    def _order_roots_by_uri(self, roots, uri):
        """Reorder ``roots`` so the URI's likely root is walked first."""
        if not isinstance(uri, (bytes, str)) or not uri:
            return roots
        lowered = uri.lower()
        for attr, markers in self._URI_ROOT_HINTS:
            if any(m in lowered for m in markers):
                head = [(a, r) for (a, r) in roots if a == attr]
                tail = [(a, r) for (a, r) in roots if a != attr]
                return head + tail
        return roots

    def _find_browser_item_by_uri(self, browser_or_item, uri, max_depth=10, current_depth=0):
        """Find a browser item by its URI.

        Top-level lookups are memoised on ``self._uri_cache`` so repeated
        loads of the same URI don't re-walk the entire browser tree.
        """
        if current_depth == 0:
            cache = getattr(self, '_uri_cache', None)
            if cache is None:
                self._uri_cache = cache = {}
            if uri in cache:
                return cache[uri]
            result = self._walk_browser_for_uri(browser_or_item, uri, max_depth, 0)
            if result is not None:
                cache[uri] = result
            return result
        return self._walk_browser_for_uri(browser_or_item, uri, max_depth, current_depth)

    def _walk_browser_for_uri(self, browser_or_item, uri, max_depth, current_depth):
        """Recursive walk used by :py:meth:`_find_browser_item_by_uri`."""
        try:
            # Check if this is the item we're looking for
            if hasattr(browser_or_item, 'uri') and browser_or_item.uri == uri:
                return browser_or_item

            # Stop recursion if we've reached max depth
            if current_depth >= max_depth:
                return None

            # Check if this is a browser with root categories
            if hasattr(browser_or_item, 'instruments'):
                roots = [
                    ('instruments', browser_or_item.instruments),
                    ('sounds', browser_or_item.sounds),
                    ('drums', browser_or_item.drums),
                    ('audio_effects', browser_or_item.audio_effects),
                    ('midi_effects', browser_or_item.midi_effects),
                ]
                for extra_attr in ('plugins', 'max_for_live', 'user_library', 'packs', 'samples'):
                    if hasattr(browser_or_item, extra_attr):
                        try:
                            roots.append((extra_attr, getattr(browser_or_item, extra_attr)))
                        except (AttributeError, RuntimeError) as e:
                            self.log_message("Could not access browser.{0}: {1}".format(extra_attr, str(e)))

                for _attr, category in self._order_roots_by_uri(roots, uri):
                    item = self._find_browser_item_by_uri(category, uri, max_depth, current_depth + 1)
                    if item:
                        return item

                return None

            # Check if this item has children
            if hasattr(browser_or_item, 'children') and browser_or_item.children:
                for child in browser_or_item.children:
                    item = self._find_browser_item_by_uri(child, uri, max_depth, current_depth + 1)
                    if item:
                        return item

            return None
        except Exception as e:
            self.log_message("Error finding browser item by URI: {0}".format(str(e)))
            return None
    
    # Helper methods
    
    def _get_device_type(self, device):
        """Get the type of a device"""
        try:
            # Simple heuristic - in a real implementation you'd look at the device class
            if device.can_have_drum_pads:
                return "drum_machine"
            elif device.can_have_chains:
                return "rack"
            elif "instrument" in device.class_display_name.lower():
                return "instrument"
            elif "audio_effect" in device.class_name.lower():
                return "audio_effect"
            elif "midi_effect" in device.class_name.lower():
                return "midi_effect"
            else:
                return "unknown"
        except:
            return "unknown"
    
    def get_browser_tree(self, category_type="all"):
        """
        Get a simplified tree of browser categories.
        
        Args:
            category_type: Type of categories to get ('all', 'instruments', 'sounds', etc.)
            
        Returns:
            Dictionary with the browser tree structure
        """
        try:
            # Access the application's browser instance instead of creating a new one
            app = self.application()
            if not app:
                raise RuntimeError("Could not access Live application")
                
            # Check if browser is available
            if not hasattr(app, 'browser') or app.browser is None:
                raise RuntimeError("Browser is not available in the Live application")
            
            # Log available browser attributes to help diagnose issues
            browser_attrs = [attr for attr in dir(app.browser) if not attr.startswith('_')]
            self.log_message("Available browser attributes: {0}".format(browser_attrs))
            
            result = {
                "type": category_type,
                "categories": [],
                "available_categories": browser_attrs
            }
            
            # Helper function to process a browser item and its children
            def process_item(item, depth=0):
                if not item:
                    return None
                
                result = {
                    "name": item.name if hasattr(item, 'name') else "Unknown",
                    "is_folder": hasattr(item, 'children') and bool(item.children),
                    "is_device": hasattr(item, 'is_device') and item.is_device,
                    "is_loadable": hasattr(item, 'is_loadable') and item.is_loadable,
                    "uri": item.uri if hasattr(item, 'uri') else None,
                    "children": []
                }
                
                
                return result
            
            # Process based on category type and available attributes
            if (category_type == "all" or category_type == "instruments") and hasattr(app.browser, 'instruments'):
                try:
                    instruments = process_item(app.browser.instruments)
                    if instruments:
                        instruments["name"] = "Instruments"  # Ensure consistent naming
                        result["categories"].append(instruments)
                except Exception as e:
                    self.log_message("Error processing instruments: {0}".format(str(e)))
            
            if (category_type == "all" or category_type == "sounds") and hasattr(app.browser, 'sounds'):
                try:
                    sounds = process_item(app.browser.sounds)
                    if sounds:
                        sounds["name"] = "Sounds"  # Ensure consistent naming
                        result["categories"].append(sounds)
                except Exception as e:
                    self.log_message("Error processing sounds: {0}".format(str(e)))
            
            if (category_type == "all" or category_type == "drums") and hasattr(app.browser, 'drums'):
                try:
                    drums = process_item(app.browser.drums)
                    if drums:
                        drums["name"] = "Drums"  # Ensure consistent naming
                        result["categories"].append(drums)
                except Exception as e:
                    self.log_message("Error processing drums: {0}".format(str(e)))
            
            if (category_type == "all" or category_type == "audio_effects") and hasattr(app.browser, 'audio_effects'):
                try:
                    audio_effects = process_item(app.browser.audio_effects)
                    if audio_effects:
                        audio_effects["name"] = "Audio Effects"  # Ensure consistent naming
                        result["categories"].append(audio_effects)
                except Exception as e:
                    self.log_message("Error processing audio_effects: {0}".format(str(e)))
            
            if (category_type == "all" or category_type == "midi_effects") and hasattr(app.browser, 'midi_effects'):
                try:
                    midi_effects = process_item(app.browser.midi_effects)
                    if midi_effects:
                        midi_effects["name"] = "MIDI Effects"
                        result["categories"].append(midi_effects)
                except Exception as e:
                    self.log_message("Error processing midi_effects: {0}".format(str(e)))
            
            # Try to process other potentially available categories
            for attr in browser_attrs:
                if attr not in ['instruments', 'sounds', 'drums', 'audio_effects', 'midi_effects'] and \
                   (category_type == "all" or category_type == attr):
                    try:
                        item = getattr(app.browser, attr)
                        if hasattr(item, 'children') or hasattr(item, 'name'):
                            category = process_item(item)
                            if category:
                                category["name"] = attr.capitalize()
                                result["categories"].append(category)
                    except Exception as e:
                        self.log_message("Error processing {0}: {1}".format(attr, str(e)))
            
            self.log_message("Browser tree generated for {0} with {1} root categories".format(
                category_type, len(result['categories'])))
            return result
            
        except Exception as e:
            self.log_message("Error getting browser tree: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise
    
    def get_browser_items_at_path(self, path):
        """
        Get browser items at a specific path.
        
        Args:
            path: Path in the format "category/folder/subfolder"
                 where category is one of: instruments, sounds, drums, audio_effects, midi_effects
                 or any other available browser category
                 
        Returns:
            Dictionary with items at the specified path
        """
        try:
            # Access the application's browser instance instead of creating a new one
            app = self.application()
            if not app:
                raise RuntimeError("Could not access Live application")
                
            # Check if browser is available
            if not hasattr(app, 'browser') or app.browser is None:
                raise RuntimeError("Browser is not available in the Live application")
            
            # Log available browser attributes to help diagnose issues
            browser_attrs = [attr for attr in dir(app.browser) if not attr.startswith('_')]
            self.log_message("Available browser attributes: {0}".format(browser_attrs))
                
            # Parse the path
            path_parts = path.split("/")
            if not path_parts:
                raise ValueError("Invalid path")
            
            # Determine the root category
            root_category = path_parts[0].lower()
            current_item = None
            
            # Check standard categories first
            if root_category == "instruments" and hasattr(app.browser, 'instruments'):
                current_item = app.browser.instruments
            elif root_category == "sounds" and hasattr(app.browser, 'sounds'):
                current_item = app.browser.sounds
            elif root_category == "drums" and hasattr(app.browser, 'drums'):
                current_item = app.browser.drums
            elif root_category == "audio_effects" and hasattr(app.browser, 'audio_effects'):
                current_item = app.browser.audio_effects
            elif root_category == "midi_effects" and hasattr(app.browser, 'midi_effects'):
                current_item = app.browser.midi_effects
            else:
                # Try to find the category in other browser attributes
                found = False
                for attr in browser_attrs:
                    if attr.lower() == root_category:
                        try:
                            current_item = getattr(app.browser, attr)
                            found = True
                            break
                        except Exception as e:
                            self.log_message("Error accessing browser attribute {0}: {1}".format(attr, str(e)))
                
                if not found:
                    # If we still haven't found the category, return available categories
                    return {
                        "path": path,
                        "error": "Unknown or unavailable category: {0}".format(root_category),
                        "available_categories": browser_attrs,
                        "items": []
                    }
            
            # Navigate through the path
            for i in range(1, len(path_parts)):
                part = path_parts[i]
                if not part:  # Skip empty parts
                    continue
                
                if not hasattr(current_item, 'children'):
                    return {
                        "path": path,
                        "error": "Item at '{0}' has no children".format('/'.join(path_parts[:i])),
                        "items": []
                    }
                
                found = False
                for child in current_item.children:
                    if hasattr(child, 'name') and child.name.lower() == part.lower():
                        current_item = child
                        found = True
                        break
                
                if not found:
                    return {
                        "path": path,
                        "error": "Path part '{0}' not found".format(part),
                        "items": []
                    }
            
            # Get items at the current path
            items = []
            if hasattr(current_item, 'children'):
                for child in current_item.children:
                    item_info = {
                        "name": child.name if hasattr(child, 'name') else "Unknown",
                        "is_folder": hasattr(child, 'children') and bool(child.children),
                        "is_device": hasattr(child, 'is_device') and child.is_device,
                        "is_loadable": hasattr(child, 'is_loadable') and child.is_loadable,
                        "uri": child.uri if hasattr(child, 'uri') else None
                    }
                    items.append(item_info)
            
            result = {
                "path": path,
                "name": current_item.name if hasattr(current_item, 'name') else "Unknown",
                "uri": current_item.uri if hasattr(current_item, 'uri') else None,
                "is_folder": hasattr(current_item, 'children') and bool(current_item.children),
                "is_device": hasattr(current_item, 'is_device') and current_item.is_device,
                "is_loadable": hasattr(current_item, 'is_loadable') and current_item.is_loadable,
                "items": items
            }
            
            self.log_message("Retrieved {0} items at path: {1}".format(len(items), path))
            return result
            
        except Exception as e:
            self.log_message("Error getting browser items at path: {0}".format(str(e)))
            self.log_message(traceback.format_exc())
            raise

    # ── P1 Device Parameter & Routing handlers ─────────────────────────────

    def _handle_set_device_parameter(self, params):
        """Set a device parameter value (0.0-1.0)."""
        track_index = int(params.get("track_index", -1))
        device_index = int(params.get("device_index", 0))
        param_index = int(params.get("param_index", 0))
        value = float(params.get("value", 0.5))

        if track_index < 0 or track_index >= len(self._song.tracks):
            raise ValueError("Invalid track index: {0}".format(track_index))

        track = self._song.tracks[track_index]
        devices = list(track.devices)
        if device_index >= len(devices):
            raise ValueError("No device at index {0} on track {1}".format(device_index, track_index))

        device = devices[device_index]
        params_list = list(device.parameters)
        if param_index >= len(params_list):
            raise ValueError("No param at index {0} on device '{1}'".format(param_index, device.name))

        param = params_list[param_index]
        param.value = max(0.0, min(1.0, value))
        return {"name": param.name, "value": param.value}

    def _handle_get_return_tracks(self, params):
        """Return info about all return tracks (name, index, volume, pan)."""
        return_tracks = []
        for ri, track in enumerate(self._song.return_tracks):
            return_tracks.append({
                "index": ri,
                "name": track.name,
                "volume": track.mixer_device.volume.value,
                "panning": track.mixer_device.panning.value
            })
        return {"return_tracks": return_tracks, "count": len(return_tracks)}

    def _handle_set_send_amount(self, params):
        """Set a send level on a track (0.0-1.0)."""
        track_index = int(params.get("track_index", 0))
        send_index = int(params.get("send_index", 0))
        amount = float(params.get("amount", 0.0))

        if track_index < 0 or track_index >= len(self._song.tracks):
            raise ValueError("Invalid track index: {0}".format(track_index))

        track = self._song.tracks[track_index]
        sends = list(track.mixer_device.sends)
        if send_index >= len(sends):
            raise ValueError("No send at index {0} on track '{1}'".format(send_index, track.name))

        sends[send_index].value = max(0.0, min(1.0, amount))
        return {"send_index": send_index, "amount": sends[send_index].value}

    def _handle_get_rack_chains(self, params):
        """Return rack chains on a track's devices."""
        track_index = int(params.get("track_index", 0))
        if track_index < 0 or track_index >= len(self._song.tracks):
            raise ValueError("Invalid track index: {0}".format(track_index))

        track = self._song.tracks[track_index]
        chains_data = []
        for device in track.devices:
            if hasattr(device, 'chains'):
                for ci, chain in enumerate(device.chains):
                    chains_data.append({
                        "device_name": device.name,
                        "chain_index": ci,
                        "chain_name": chain.name if hasattr(chain, 'name') else "Chain {0}".format(ci)
                    })
        return {"chains": chains_data}
