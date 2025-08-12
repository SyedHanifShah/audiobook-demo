# audio_generator.py
import re
import io
import os
import streamlit as st
from elevenlabs import Voice, VoiceSettings
from elevenlabs.client import ElevenLabs
from pydub import AudioSegment
from config import VOICE_MAP, SFX_PATH, PAUSE_BETWEEN_LINES

AMBIENT_SOUNDS = {"soft_rain", "windy_forest", "city_traffic"}

# Initialize client
try:
    client = ElevenLabs(api_key=st.secrets["elevenlabs_api_key"])
except KeyError:
    st.error("ElevenLabs API key not found! Please add it to your Streamlit secrets.", icon="🚨")
    st.stop()

def _parse_line(line):
    match = re.search(r"\[(.*?)\]\s*\((.*?)\):\s*(.*?)(?:\s*\*([^*]+)\*)?$", line)
    if match:
        character, emotion, dialogue, sfx = match.groups()
        return {
            "character": character.strip(),
            "emotion": emotion.strip(),
            "dialogue": dialogue.strip(),
            "sfx": sfx.strip() if sfx else None
        }
    return None

def _generate_voice_clip(character, dialogue, emotion):
    # Base defaults
    stability = 0.5
    similarity_boost = 0.75
    style = 0.2  # 0.0–1.0: emphasis on emotional delivery

    # Emotion tuning
    if emotion.lower() == "angry":
        stability = 0.35              # more variability in delivery
        similarity_boost = 0.85       # keep voice identity strong
        style = 0.85                   # much higher emotional intensity
    elif emotion.lower() == "sad":
        stability = 0.65
        style = 0.4
    elif emotion.lower() == "happy":
        stability = 0.45
        style = 0.7

    voice_id = VOICE_MAP.get(character)
    if not voice_id:
        raise ValueError(f"Voice ID for character '{character}' not found in config.py.")

    response = client.text_to_speech.convert(
        text=dialogue,
        voice_id=voice_id,
        model_id="eleven_multilingual_v2",
        output_format="mp3_44100_128",
        voice_settings=VoiceSettings(
            stability=stability,
            similarity_boost=similarity_boost,
            style=style
        )
    )

    audio_bytes = b"".join(chunk for chunk in response)
    return audio_bytes


def _layer_audio(voice_audio_bytes, sfx_name):
    """
    Returns (AudioSegment line_audio, ambient_name_or_None).
    - tries multiple extensions for the sfx file
    - short one-shot SFX (like door creak) -> placed at start, slightly boosted
    - long one-shot SFX -> placed near end, mildly reduced
    - if sfx longer than voice, pad voice so the full sfx plays
    - ambient SFX are signaled back for global overlay
    """
    voice_segment = AudioSegment.from_file(io.BytesIO(voice_audio_bytes), format="mp3")

    if not sfx_name:
        return voice_segment, None

    # try common file extensions
    sfx_path = None
    for ext in ("mp3", "wav", "ogg"):
        candidate = os.path.join(SFX_PATH, f"{sfx_name}.{ext}")
        if os.path.exists(candidate):
            sfx_path = candidate
            break

    if not sfx_path:
        st.warning(f"SFX file not found for '{sfx_name}'. Checked mp3/wav/ogg in {SFX_PATH}.")
        return voice_segment, None

    sfx_segment = AudioSegment.from_file(sfx_path)

    # Ambient — signal caller to overlay globally later
    if sfx_name in AMBIENT_SOUNDS:
        return voice_segment, sfx_name

    # One-shot logic (door_creak etc.)
    sfx_len_ms = len(sfx_segment)
    voice_len_ms = len(voice_segment)

    # Short, punchy effects: put at start and boost so they're audible
    if sfx_len_ms <= 2000:
        sfx_segment = sfx_segment + 3  # boost transient
        pos = 0
    else:
        # longer fx: reduce a little and place near the end of the line
        sfx_segment = sfx_segment - 6
        pos = max(voice_len_ms - 500, 0)

    # If SFX is longer than the voice, pad the voice with silence so the SFX isn't cut off
    if sfx_len_ms > voice_len_ms:
        voice_segment = voice_segment + AudioSegment.silent(duration=(sfx_len_ms - voice_len_ms))

    combined = voice_segment.overlay(sfx_segment, position=pos)
    return combined, None


def generate_full_audiobook(script_text):
    lines = [l.strip() for l in script_text.strip().split("\n") if l.strip()]
    full_audio = AudioSegment.silent(duration=1000)
    ambient_used = set()

    for line in lines:
        parsed_data = _parse_line(line)
        if not parsed_data:
            continue

        voice_bytes = _generate_voice_clip(
            parsed_data["character"],
            parsed_data["dialogue"],
            parsed_data["emotion"]
        )
        if not voice_bytes:
            continue

        line_audio, ambient_name = _layer_audio(voice_bytes, parsed_data["sfx"])
        if ambient_name:
            ambient_used.add(ambient_name)

        full_audio += line_audio + AudioSegment.silent(duration=PAUSE_BETWEEN_LINES)

    # If ambient SFX present, loop them to full length and overlay quietly (so one-shots remain audible)
    final_audio = full_audio
    for ambient_name in ambient_used:
        sfx_file = None
        for ext in ("mp3", "wav", "ogg"):
            candidate = os.path.join(SFX_PATH, f"{ambient_name}.{ext}")
            if os.path.exists(candidate):
                sfx_file = candidate
                break
        if not sfx_file:
            continue

        sfx_segment = AudioSegment.from_file(sfx_file)
        ambient_track = AudioSegment.silent(duration=0)
        while len(ambient_track) < len(final_audio):
            ambient_track += sfx_segment
        ambient_track = ambient_track[:len(final_audio)]
        quiet_ambient = ambient_track - 22  # make ambient fairly quiet so SFX and voice cut through
        final_audio = final_audio.overlay(quiet_ambient)

    output_path = "final_audio_demo.mp3"
    final_audio.export(output_path, format="mp3")
    return output_path