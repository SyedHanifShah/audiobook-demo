import streamlit as st
from audio_generator import generate_full_audiobook

# --- Page Configuration ---
st.set_page_config(
    page_title="Cinematic Audiobook Generator",
    page_icon="🎬",
    layout="wide"
)

# --- UI Components ---
st.title("🎬 Cinematic Audiobook Generator (Demo)")
st.markdown("This demo showcases the ability to convert a formatted script into a multi-voice audio clip with sound effects.")

# Sample script to guide the client
sample_script = "[Luca] (sad): I can't believe it's over. *soft_rain*\n[Maria] (angry): You did this! You ruined everything! *door_creak*"

st.write("Enter a script below using the format: `[Character] (emotion): Dialogue. *sound_effect_name*`")
script_input = st.text_area(
    "Script Input",
    height=200,
    value=sample_script,
    help="Each line should represent one piece of dialogue."
)

# --- Button and Processing Logic ---
if st.button("Generate Audio Demo", type="primary", use_container_width=True):
    if script_input:
        with st.spinner("Generating audio... This may take a moment."):
            try:
                # Call the main function from our audio_generator module.
                final_audio_path = generate_full_audiobook(script_input)
                
                with open(final_audio_path, 'rb') as audio_file:
                    audio_bytes = audio_file.read()
                
                st.success("Audio generated successfully!", icon="✅")
                st.audio(audio_bytes, format='audio/mp3')
                
                st.download_button(
                    label="Download MP3",
                    data=audio_bytes,
                    file_name="cinematic_audio_demo.mp3",
                    mime="audio/mpeg",
                    use_container_width=True
                )
            except Exception as e:
                st.error(f"An error occurred: {e}", icon="🔥")
    else:
        st.warning("Please enter a script to generate audio.", icon="⚠️")
