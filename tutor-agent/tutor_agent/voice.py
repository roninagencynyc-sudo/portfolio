from abc import ABC, abstractmethod

class SpeechToTextAdapter(ABC):
    @abstractmethod
    def transcribe(self, audio): ...
class WhisperSTTAdapter(SpeechToTextAdapter):
    def transcribe(self, audio): raise NotImplementedError('Live Whisper integration is not implemented')
class MockWhisperSTT(SpeechToTextAdapter):
    def transcribe(self, audio): return audio.decode('utf-8')
class TextToSpeechAdapter(ABC):
    @abstractmethod
    def synthesize(self, text): ...
class ElevenLabsTTSAdapter(TextToSpeechAdapter):
    def synthesize(self, text): raise NotImplementedError('Live ElevenLabs integration is not implemented')
class MockElevenLabsTTS(TextToSpeechAdapter):
    def synthesize(self, text): return text.encode('utf-8')
class VoiceTutorSession:
    def __init__(self, stt, tts, gate, engine): self.stt=stt; self.tts=tts; self.gate=gate; self.engine=engine
    def run(self, client_id, learner_id, audio):
        transcript=self.stt.transcribe(audio); gated=self.gate.validate(transcript, source='voice')
        if gated['has_secret'] or gated['injection']:
            reply=self.engine.respond(client_id,learner_id,transcript,source='voice'); return {'reply':reply,'audio':self.tts.synthesize(reply)}
        lesson=self.engine.run_session(client_id,learner_id,topic=gated['text']); return {'lesson':lesson,'audio':self.tts.synthesize(lesson['steps'][0]['content'])}
