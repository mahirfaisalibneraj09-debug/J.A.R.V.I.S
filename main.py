"""
main.py

Entry point for the J.A.R.V.I.S. desktop application.
"""

import logging
import sys
from datetime import datetime

from PySide6.QtCore import QThread, Signal, QObject
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from core import JarvisOrchestrator, AssistantResponse, UIAction
from memory.memory_engine import MemoryEngine
from google_calendar import CalendarService
from speech import speech as tts_speech
from briefing.briefing_engine import generate_time_aware_greeting

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class OrchestratorWorker(QThread):
    """Worker thread for orchestrator operations to keep UI responsive."""
    
    response_ready = Signal(AssistantResponse)
    error_occurred = Signal(str)
    
    def __init__(self, orchestrator, user_input: str):
        super().__init__()
        self.orchestrator = orchestrator
        self.user_input = user_input
    
    def run(self):
        """Process input through orchestrator."""
        try:
            logger.info(f"Worker processing: {self.user_input[:50]}")
            response = self.orchestrator.process_input(self.user_input)
            self.response_ready.emit(response)
        except Exception as e:
            logger.error(f"Worker error: {e}")
            self.error_occurred.emit(str(e))


class SpeechRecognitionWorker(QThread):
    """Worker thread for speech recognition to keep UI responsive."""
    
    speech_ready = Signal(str)
    error_occurred = Signal(str)
    
    def __init__(self):
        super().__init__()
    
    def run(self):
        """Perform speech recognition."""
        try:
            logger.info("Starting speech recognition...")
            from speech import listen
            text = listen()
            if text:
                logger.info(f"Speech recognized: {text[:50]}")
                self.speech_ready.emit(text)
            else:
                logger.warning("No speech recognized")
                self.error_occurred.emit("No speech recognized")
        except Exception as e:
            logger.error(f"Speech recognition error: {e}")
            self.error_occurred.emit(str(e))


class JarvisApplication:
    """Main application controller that coordinates startup and integration."""
    
    def __init__(self, app: QApplication):
        self.app = app
        self.orchestrator: JarvisOrchestrator | None = None
        self.window: MainWindow | None = None
        self.worker: OrchestratorWorker | None = None
        self.speech_worker: SpeechRecognitionWorker | None = None
        
        logger.info("J.A.R.V.I.S. Application initializing")
    
    def wait_for_wake_signal(self) -> bool:
        """Wait for double clap to wake Jarvis."""
        logger.info("Waiting for wake signal (double clap)...")
        try:
            from clap_detector import wait_for_double_clap
            wait_for_double_clap()
            logger.info("Wake signal detected - Jarvis waking up")
            return True
        except Exception as e:
            logger.error(f"Clap detector error: {e}")
            logger.info("Proceeding without clap detection")
            return True  # Continue even if clap fails
    
    def determine_time_period(self) -> str:
        """Determine current time period for greeting."""
        hour = datetime.now().hour
        if 5 <= hour < 12:
            return "morning"
        elif 12 <= hour < 18:
            return "afternoon"
        else:
            return "evening"
    
    def initialize_orchestrator(self) -> None:
        """Initialize the orchestrator with all services."""
        logger.info("Initializing orchestrator...")
        
        try:
            # Initialize services
            memory_engine = MemoryEngine()
            logger.info("Memory engine initialized")
            
            calendar_service = CalendarService()
            logger.info("Calendar service initialized")
            
            # Initialize AI engine (ai.py provides ask_jarvis function)
            ai_engine = None  # AI is stateless, we import functions directly
            logger.info("AI engine configured")
            
            # Initialize document service
            from document.document_reader import DocumentReader
            document_service = DocumentReader()
            logger.info("Document service initialized")
            
            # Initialize briefing engine (stateless, functions imported directly)
            briefing_engine = None
            logger.info("Briefing engine configured")
            
            # Create orchestrator with callbacks
            self.orchestrator = JarvisOrchestrator(
                ai_engine=ai_engine,
                memory_engine=memory_engine,
                calendar_service=calendar_service,
                document_service=document_service,
                briefing_engine=briefing_engine,
                speech_callback=self._speech_callback,
                ui_update_callback=self._ui_update_callback
            )
            
            logger.info("Orchestrator initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize orchestrator: {e}")
            raise
    
    def _speech_callback(self, text: str) -> None:
        """Callback for TTS - called by orchestrator."""
        logger.info(f"Speaking: {text[:50]}...")
        try:
            tts_speech(text)
        except Exception as e:
            logger.error(f"TTS error: {e}")
    
    def _ui_update_callback(self, response: AssistantResponse) -> None:
        """Callback for UI updates - called by orchestrator."""
        logger.info(f"UI update: {response.ui_action.value}")
        
        if not self.window:
            return
        
        # Update specific widgets based on ui_action
        if response.ui_action == UIAction.CALENDAR_UPDATE:
            self._update_calendar_widget(response.data)
        elif response.ui_action == UIAction.DOCUMENT_UPDATE:
            self._update_document_widget(response.data)
        elif response.ui_action == UIAction.MEMORY_UPDATE:
            self._update_memory_widget(response.data)
        elif response.ui_action == UIAction.DASHBOARD_UPDATE:
            self._update_dashboard()
        elif response.ui_action == UIAction.NONE:
            # No UI update needed
            pass
    
    def _update_calendar_widget(self, data: dict) -> None:
        """Update calendar widget with new data."""
        try:
            logger.info("Updating calendar widget...")
            
            # Get calendar events from service
            if self.orchestrator and self.orchestrator.command_router.calendar_service:
                events = self.orchestrator.command_router.calendar_service.get_today_events()
                logger.info(f"Fetched {len(events)} events from calendar service")
                
                # Convert to UI format
                from ui.models.calendar_event import CalendarEvent
                ui_events = [
                    CalendarEvent(
                        title=e.title,
                        start=e.start,
                        end=e.end,
                        color="#00D4FF",
                        location=e.location
                    )
                    for e in events
                ]
                
                # Update left sidebar
                if hasattr(self.window, 'left_column_frame'):
                    layout = self.window.left_column_frame.layout()
                    if layout:
                        # Get the first widget in the layout (LeftSidebar)
                        left_sidebar = layout.itemAt(0).widget()
                        if left_sidebar and hasattr(left_sidebar, 'update_events'):
                            left_sidebar.update_events(ui_events)
                            logger.info(f"Calendar widget updated with {len(ui_events)} events")
                        else:
                            logger.warning("LeftSidebar widget not found or has no update_events method")
                else:
                    logger.warning("Window has no left_column_frame attribute")
            else:
                logger.warning("Orchestrator or calendar service not available")
        except Exception as e:
            logger.error(f"Failed to update calendar widget: {e}")
    
    def _update_document_widget(self, data: dict) -> None:
        """Update document widget with new data."""
        logger.info(f"Document widget update: {data}")
        try:
            # Update right sidebar document panel if it exists
            if hasattr(self.window, 'right_column_frame'):
                layout = self.window.right_column_frame.layout()
                if layout:
                    # Get the right sidebar widget
                    right_sidebar = layout.itemAt(0).widget()
                    if right_sidebar and hasattr(right_sidebar, 'update_document'):
                        right_sidebar.update_document(data)
                        logger.info("Document widget updated")
                    else:
                        logger.warning("RightSidebar widget not found or has no update_document method")
        except Exception as e:
            logger.error(f"Failed to update document widget: {e}")
    
    def _update_memory_widget(self, data: dict) -> None:
        """Update memory widget with new data."""
        logger.info(f"Memory widget update: {data}")
        try:
            # Update right sidebar memory panel if it exists
            if hasattr(self.window, 'right_column_frame'):
                layout = self.window.right_column_frame.layout()
                if layout:
                    # Get the right sidebar widget
                    right_sidebar = layout.itemAt(0).widget()
                    if right_sidebar and hasattr(right_sidebar, 'update_memory'):
                        right_sidebar.update_memory(data)
                        logger.info("Memory widget updated")
                    else:
                        logger.warning("RightSidebar widget not found or has no update_memory method")
        except Exception as e:
            logger.error(f"Failed to update memory widget: {e}")
    
    def _update_dashboard(self) -> None:
        """Update entire dashboard."""
        logger.info("Dashboard update triggered")
        self._update_calendar_widget({})
    
    def load_calendar_events(self) -> None:
        """Load calendar events on startup."""
        logger.info("Loading calendar events...")
        try:
            if self.orchestrator and self.orchestrator.command_router.calendar_service:
                # Try to authenticate and fetch events
                calendar_service = self.orchestrator.command_router.calendar_service
                
                # Attempt authentication (will use cached token if available)
                try:
                    calendar_service.authenticate()
                    logger.info("Calendar authentication successful")
                except Exception as auth_error:
                    logger.warning(f"Calendar authentication failed: {auth_error}")
                    logger.info("Calendar will be available when user authenticates")
                    # Continue without calendar - UI will show placeholder data
                
                # Try to fetch events
                try:
                    events = calendar_service.get_today_events()
                    logger.info(f"Loaded {len(events)} calendar events")
                    self._update_calendar_widget({})
                except Exception as fetch_error:
                    logger.warning(f"Failed to fetch calendar events: {fetch_error}")
                    logger.info("Calendar widget will show placeholder data")
                    # UI will continue with placeholder data from left_sidebar
            else:
                logger.warning("Calendar service not available")
        except Exception as e:
            logger.error(f"Failed to load calendar events: {e}")
    
    def trigger_initial_briefing(self) -> None:
        """Trigger initial greeting/briefing based on time."""
        logger.info("Triggering initial briefing...")
        try:
            briefing = generate_time_aware_greeting()
            logger.info(f"Briefing generated: {briefing[:100]}...")
            
            # Speak the briefing
            self._speech_callback(briefing)
            
            # Also display in chat
            if self.window and hasattr(self.window, 'center_panel'):
                from ui.models.chat_message import ChatMessage, Sender
                self.window.center_panel.handle_incoming_message(
                    ChatMessage(briefing, Sender.JARVIS)
                )
        except Exception as e:
            logger.error(f"Failed to trigger briefing: {e}")
    
    def setup_ui_connections(self) -> None:
        """Connect UI signals to orchestrator."""
        if not self.window or not self.window.center_panel:
            return
        
        # Connect chat input to orchestrator
        self.window.center_panel.message_submitted.connect(self._handle_user_message)
        
        # Connect mic button to voice input
        self.window.center_panel._input_bar.mic_clicked.connect(self.start_voice_input)
        
        logger.info("UI chat and mic connected to orchestrator")
    
    def start_voice_input(self) -> None:
        """Start voice input recognition."""
        logger.info("Starting voice input...")
        
        if not self.orchestrator:
            logger.error("Orchestrator not initialized")
            return
        
        # Show listening indicator
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel.start_listening()
        
        # Disable input while listening
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel._input_bar.setEnabled(False)
        
        # Start speech recognition in worker thread
        self.speech_worker = SpeechRecognitionWorker()
        self.speech_worker.speech_ready.connect(self._handle_speech_result)
        self.speech_worker.error_occurred.connect(self._handle_speech_error)
        self.speech_worker.start()
    
    def _handle_speech_result(self, text: str) -> None:
        """Handle recognized speech."""
        logger.info(f"Speech result: {text[:50]}")
        
        # Hide listening indicator
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel.stop_listening()
        
        # Process the speech as user input
        self._handle_user_message(text)
    
    def _handle_speech_error(self, error: str) -> None:
        """Handle speech recognition error."""
        logger.error(f"Speech error: {error}")
        
        # Hide listening indicator
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel.stop_listening()
        
        # Re-enable input
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel._input_bar.setEnabled(True)
        
        # Show error in chat
        if self.window and hasattr(self.window, 'center_panel'):
            from ui.models.chat_message import ChatMessage, Sender
            self.window.center_panel.handle_incoming_message(
                ChatMessage(f"I couldn't hear you clearly. Could you try again?", Sender.JARVIS)
            )
    
    def _handle_user_message(self, text: str) -> None:
        """Handle user message from chat input."""
        logger.info(f"User message: {text[:50]}")
        
        if not self.orchestrator:
            logger.error("Orchestrator not initialized")
            return
        
        # Show typing indicator
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel.show_jarvis_typing()
        
        # Disable input while processing
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel._input_bar.setEnabled(False)
        
        # Process in worker thread
        self.worker = OrchestratorWorker(self.orchestrator, text)
        self.worker.response_ready.connect(self._handle_response)
        self.worker.error_occurred.connect(self._handle_error)
        self.worker.start()
    
    def _handle_response(self, response: AssistantResponse) -> None:
        """Handle response from orchestrator."""
        logger.info(f"Response received: {response.text[:50]}")
        
        # Hide typing indicator
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel.stop_listening()
        
        # Re-enable input
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel._input_bar.setEnabled(True)
        
        # Display response in chat
        if self.window and hasattr(self.window, 'center_panel'):
            from ui.models.chat_message import ChatMessage, Sender
            self.window.center_panel.handle_incoming_message(
                ChatMessage(response.text, Sender.JARVIS)
            )
        
        # TTS is handled by orchestrator callback
        # UI updates are handled by orchestrator callback
    
    def _handle_error(self, error: str) -> None:
        """Handle error from worker thread."""
        logger.error(f"Worker error: {error}")
        
        # Hide typing indicator
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel.stop_listening()
        
        # Re-enable input
        if self.window and hasattr(self.window, 'center_panel'):
            self.window.center_panel._input_bar.setEnabled(True)
        
        # Show error in chat
        if self.window and hasattr(self.window, 'center_panel'):
            from ui.models.chat_message import ChatMessage, Sender
            self.window.center_panel.handle_incoming_message(
                ChatMessage(f"I encountered an error: {error}", Sender.JARVIS)
            )
    
    def run(self) -> None:
        """Run the application."""
        try:
            # Step 1: Wait for wake signal
            self.wait_for_wake_signal()
            
            # Step 2: Determine time period
            time_period = self.determine_time_period()
            logger.info(f"Time period: {time_period}")
            
            # Step 3: Create and show UI
            self.window = MainWindow()
            self.window.show()
            logger.info("UI displayed")
            
            # Step 4: Initialize orchestrator
            self.initialize_orchestrator()
            
            # Step 5: Setup UI connections
            self.setup_ui_connections()
            
            # Step 6: Load calendar events
            self.load_calendar_events()
            
            # Step 7: Trigger initial briefing
            self.trigger_initial_briefing()
            
            # Step 8: Run event loop
            logger.info("Application ready, entering event loop")
            sys.exit(self.app.exec())
            
        except Exception as e:
            logger.error(f"Application error: {e}")
            sys.exit(1)


def main() -> None:
    """Main entry point."""
    app = QApplication(sys.argv)
    
    jarvis = JarvisApplication(app)
    jarvis.run()


if __name__ == "__main__":
    main()
