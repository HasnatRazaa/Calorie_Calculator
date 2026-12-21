import io
import itertools
import json
import re
import smtplib
import time
from email.message import EmailMessage

import streamlit as st
from google import genai
from gradio_client import Client
from google.genai import errors, types
from PIL import Image, ImageOps

# Fastest models first; the larger model is only a backup
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash"]
FORMAT = """Reply only with JSON:
{"items":[{"name":"string","portion":"string","calories":0,"protein_g":0,"carbs_g":0,"fat_g":0}]}
If there is no food, return {"items":[]}. Consider South Asian dishes."""
ASSISTANT = """You are the assistant of a Calorie Calculator website. Answer questions about
food, calories and healthy eating clearly and briefly. Reply in English by default. Use another
language only if the user's typed or spoken words are clearly in that language or they ask for it.
Never choose the language from a photo or a dish name. You are not a
doctor: for medical conditions, pregnancy or eating difficulties, refer the user to a
professional. Never encourage extreme dieting. When you suggest foods or recipes, write each dish name in
**bold** and do not use bold for anything else."""
ABOUT = """Calorie Calculator was built by a final-year Robotics & AI student at SZABIST University,
Karachi. It estimates calories from a photo, your voice or typed text using Google Gemini."""

st.set_page_config(page_title="Calorie Calculator", page_icon="🥗", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=swap');
h1,h2,h3,.hero,.card,.nav,.band{font-family:Outfit,sans-serif!important}
.stApp{background:radial-gradient(circle at 10% 0%,#d9f99d55,transparent 35%),radial-gradient(circle at 95% 25%,#fed7aa66,transparent 30%),#f7fbf6}
.block-container{max-width:1040px;padding-top:2.5rem}
.nav{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;font-weight:800;font-size:1.3rem;color:#14532d}
.nav span{font-size:.85rem;font-weight:600;background:#dcfce7;border-radius:99px;padding:6px 14px}
.hero{display:flex;flex-wrap:wrap;align-items:center;gap:24px;color:#fff;padding:48px;border-radius:32px;background:linear-gradient(120deg,#052e16,#166534,#0f766e,#14532d);background-size:300% 300%;animation:flow 12s ease infinite,rise .7s ease both;box-shadow:0 24px 50px rgba(5,46,22,.28)}
.hero>div:first-child{flex:1 1 320px}
.hero h1{color:#fff;font-size:clamp(2.2rem,5vw,3.6rem);line-height:1.05;margin:0;font-weight:800}
.hero h1 em{font-style:normal;color:#bef264}
.hero p{font-size:1.1rem;opacity:.9;margin:16px 0 0}
.plate{margin:auto;width:220px;height:220px;border-radius:50%;background:#ffffff1f;border:2px dashed #bef264;display:grid;place-items:center;font-size:6.5rem;animation:float 4s ease-in-out infinite}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px;margin:22px 0}
.grid:has(>:nth-child(4)){grid-template-columns:repeat(2,1fr)}
@media(min-width:1000px){.grid:has(>:nth-child(4)){grid-template-columns:repeat(4,1fr)}}
header[data-testid="stHeader"]{background:transparent}
.card{background:#fff;border:1px solid #d5ecdb;border-radius:22px;padding:22px;color:#14261a;height:100%;box-shadow:0 8px 24px rgba(21,128,61,.08);animation:rise .8s ease both;transition:transform .25s,box-shadow .25s}
.card:hover{transform:translateY(-6px);box-shadow:0 18px 34px rgba(21,128,61,.2)}
.card i{font-style:normal;font-size:2rem;display:block}
.card b{display:block;font-size:1.15rem;color:#15803d;margin:4px 0}
.stTabs [role="tablist"]{gap:8px;background:#fff;padding:8px;border-radius:99px;box-shadow:0 6px 20px rgba(21,128,61,.1);overflow-x:auto}
.stTabs [role="tab"]{border-radius:99px;padding:8px 20px;transition:background .25s}
.stTabs [role="tab"]:hover{background:#ecfccb}
.stTabs [role="tab"][aria-selected="true"]{background:#bbf7d0}
.stTabs [role="tabpanel"]{animation:rise .5s ease both}
.stButton button,[data-testid="stFormSubmitButton"] button{border-radius:99px;font-weight:700;padding:.7rem 1.6rem;transition:transform .2s,box-shadow .2s}
.stButton button:hover:enabled,[data-testid="stFormSubmitButton"] button:hover{transform:translateY(-2px);box-shadow:0 10px 22px rgba(21,128,61,.3)}
[data-testid="stMetric"]{background:#fff;border:2px solid #bbf7d0;border-radius:18px;padding:16px;animation:rise .5s ease both}
[data-testid="stForm"]{background:#fff;border-radius:22px}
.band{background:#14532d;color:#fff;border-radius:28px;padding:30px;text-align:center;margin-top:30px}
.band b{display:block;font-size:1.6rem}
.foot{text-align:center;opacity:.65;margin-top:24px;font-size:.85rem}
@keyframes rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
@keyframes float{50%{transform:translateY(-14px) rotate(6deg)}}
@keyframes flow{50%{background-position:100% 50%}}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#052e16,#14532d)}
[data-testid="stSidebar"] h2,[data-testid="stSidebar"] p{color:#ecfccb}
[data-testid="stSidebar"] button{justify-content:flex-start;background:#ffffff14;border:1px solid #ffffff26;border-radius:14px;padding:.75rem 1rem}
[data-testid="stSidebar"] button:hover:enabled{background:#ffffff30;border-color:#bef264;transform:translateX(5px)}
[data-testid="stSidebar"] button[kind="primary"]{background:#bef264;border-color:#bef264}
[data-testid="stSidebar"] button[kind="primary"] p{color:#14532d;font-weight:800}
.owner{margin-top:28px;padding:16px;border-radius:18px;background:#ffffff12;border:1px solid #bef26455;color:#ecfccb;display:flex;flex-direction:column;gap:5px}
.owner b{font-size:1.1rem;color:#fff}
.owner a{color:#bef264!important;text-decoration:none;font-size:.82rem;overflow-wrap:anywhere}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
<div class="nav">🥗 Calorie Calculator<span>AI nutrition estimates</span></div>
<div class="hero"><div><h1>Know what's on <em>your plate</em></h1>
<p>Snap it, say it or type it. Get calories and macros, then ask our AI assistant for meal ideas with pictures.</p></div>
<div class="plate">🥑</div></div>""", unsafe_allow_html=True)


@st.cache_resource
def client():
    return genai.Client(api_key=st.secrets["GEMINI_API_KEY"],
                        http_options=types.HttpOptions(timeout=20_000))  # milliseconds


def generate(contents, config, stream=False):
    """Try each model in turn when one is busy, limited or too slow."""
    for number, model in enumerate(MODELS):
        start = time.time()
        try:
            if stream:
                chunks = iter(client().models.generate_content_stream(
                    model=model, contents=contents, config=config))
                first = next(chunks)  # fails here if the model is unavailable
                print(f"{model}: started in {time.time() - start:.1f}s")
                return (chunk.text or "" for chunk in itertools.chain([first], chunks))
            result = client().models.generate_content(model=model, contents=contents, config=config)
            print(f"{model}: answered in {time.time() - start:.1f}s")
            return result
        except Exception as error:  # includes timeouts
            print(f"{model}: failed after {time.time() - start:.1f}s: {error}")
            busy = "Timeout" in type(error).__name__ or (
                isinstance(error, errors.APIError) and error.code in (429, 500, 503, 504))
            if not busy or number == len(MODELS) - 1:
                raise


def estimate(part, instruction):
    result = generate(
        contents=[part, f"{instruction}\n{FORMAT}"],
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(result.text)["items"]


IMAGE_SPACE = "black-forest-labs/FLUX.1-schnell"  # free public Space on Hugging Face
MAX_IMAGES = 5  # per visitor session, to protect the free daily quota


@st.cache_resource
def image_client():
    return Client(IMAGE_SPACE, token=st.secrets.get("HF_TOKEN"), verbose=False)


def dish_image(answer):
    """Generate a picture of the first dish named in bold. Returns bytes, or None."""
    dishes = re.findall(r"\*\*(.+?)\*\*", answer)
    used = st.session_state.get("image_count", 0)
    if not dishes or used >= MAX_IMAGES:
        return None
    try:
        with st.spinner("Creating a picture... this can take a little while."):
            job = image_client().submit(
                prompt=f"Appetizing realistic food photograph of {dishes[0]}, on a plate, no text",
                seed=0, randomize_seed=True, width=768, height=768,
                num_inference_steps=4, api_name="/infer")
            image = job.result(timeout=90)[0]
        path = image["path"] if isinstance(image, dict) else image
        st.session_state.image_count = used + 1
        with open(path, "rb") as file:
            return file.read()
    except Exception as error:
        print("image:", error)
        st.caption("Picture unavailable right now. The free service may be busy or at its limit.")
    return None


def transcribe(audio):
    part = types.Part.from_bytes(data=audio.getvalue(), mime_type="audio/wav")
    return generate([part, "Write down exactly what is said. Reply with the words only."], None).text.strip()


def send_message(name, email, message):
    """Email the message if SMTP secrets exist, otherwise save it to a local file."""
    text = f"From: {name} <{email}>\n\n{message}"
    if "SMTP_EMAIL" in st.secrets:
        mail = EmailMessage()
        mail["Subject"] = "Calorie Calculator contact form"
        mail["From"] = mail["To"] = st.secrets["SMTP_EMAIL"]
        mail["Reply-To"] = email
        mail.set_content(text)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
            server.login(st.secrets["SMTP_EMAIL"], st.secrets["SMTP_PASSWORD"])
            server.send_message(mail)
    else:
        with open("messages.txt", "a", encoding="utf-8") as file:
            file.write(text + "\n---\n")


def cards(entries):
    html = "".join(f'<div class="card"><b>{title}</b>{body}</div>' for title, body in entries)
    st.markdown(f'<div class="grid">{html}</div>', unsafe_allow_html=True)


def calculate(make_request):
    st.session_state.pop("items", None)
    try:
        with st.spinner("Calculating..."):
            st.session_state.items = estimate(*make_request())
    except Exception as error:
        print(error)
        st.error("Could not calculate. Please try again in a minute.")


def photo_request(file):
    image = ImageOps.exif_transpose(Image.open(file)).convert("RGB")
    image.thumbnail((800, 800))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    part = types.Part.from_bytes(data=buffer.getvalue(), mime_type="image/jpeg")
    return part, "Estimate the nutrition of the food in this photo."


PAGES = {"Calculator": "🍽️", "AI Trainer": "🏋️", "AI Assistant": "💬", "About Us": "ℹ️", "Contact Us": "✉️"}
page = st.session_state.setdefault("page", "Calculator")


def go(name):
    st.session_state.page = name


with st.sidebar:
    st.header("🥗 Menu")
    for title, icon in PAGES.items():
        st.button(f"{icon}  {title}", key=f"nav_{title}", on_click=go, args=(title,),
                  type="primary" if page == title else "secondary", width="stretch")
    st.markdown("""<div class="owner"><small>Designed and built by</small>
<b>Mian Hasnat Tasneem</b><span>AI Engineer</span>
<a href="mailto:mianhasnattasneemraza@gmail.com">✉️ mianhasnattasneemraza@gmail.com</a>
<a href="tel:+923313030803">📞 +92 331 3030803</a>
<small>© 2026 All rights reserved</small></div>""", unsafe_allow_html=True)

if page == "Calculator":
    cards([("<i>📷</i>Snap", "Upload or take a photo of your meal"),
           ("<i>🎙️</i>Speak", "Just say what you ate"),
           ("<i>📊</i>Understand", "See calories, protein, carbs and fat"),
           ("<i>💬</i>Ask", "Get recipe ideas with AI pictures")])

if page == "Calculator":
    mode = st.radio("How do you want to add your food?",
                    ["📁 Upload", "📷 Camera", "🎙️ Voice", "⌨️ Type"], horizontal=True,
                    on_change=lambda: st.session_state.pop("items", None))
    if "Upload" in mode or "Camera" in mode:
        if "Upload" in mode:
            photo = st.file_uploader("Food photo", type=["jpg", "jpeg", "png", "webp"])
            if photo:
                st.image(photo, width=320)
        else:
            photo = st.camera_input("Take a photo")
        if st.button("Calculate calories", type="primary", disabled=not photo):
            calculate(lambda: photo_request(photo))
    elif "Voice" in mode:
        audio = st.audio_input("Say what you ate, for example: two rotis and a bowl of daal")
        if st.button("Calculate calories", type="primary", disabled=not audio):
            calculate(lambda: (
                types.Part.from_bytes(data=audio.getvalue(), mime_type="audio/wav"),
                "Estimate the nutrition of the food described in this recording."))
    else:
        text = st.text_input("What did you eat?", placeholder="1 plate chicken biryani")
        if st.button("Calculate calories", type="primary", disabled=not text):
            calculate(lambda: (text, "Estimate the nutrition of this food."))

    items = st.session_state.get("items")
    if items == []:
        st.warning("No food found. Please try again.")
    elif items:
        portion = st.slider("Portion size", 0.25, 3.0, 1.0, 0.25)
        columns = st.columns(4)
        for column, (label, key, unit) in zip(columns, [
                ("Calories", "calories", "kcal"), ("Protein", "protein_g", "g"),
                ("Carbs", "carbs_g", "g"), ("Fat", "fat_g", "g")]):
            column.metric(label, f"{sum(i[key] for i in items) * portion:.0f} {unit}")
        for i in items:
            st.write(f"**{i['name']}** ({i['portion']}): {i['calories'] * portion:.0f} kcal")
        st.caption("These are estimates. Oil, sugar and weight can change them a lot.")

if page == "AI Assistant":
    history = st.session_state.setdefault("chat", [])
    images = st.session_state.setdefault("images", {})
    box = st.container(height=520)
    prompt = st.chat_input("Type, speak or attach a food photo...", accept_audio=True,
                           accept_file=True, file_type=["jpg", "jpeg", "png", "webp"])
    with box:
        if not history and not prompt:
            st.info("Ask me something, such as: Give me a healthy dinner recipe.")
        for index, (role, message) in enumerate(history):
            with st.chat_message(role):
                if index in images:
                    st.image(images[index], width=360)
                st.write(message)
        if prompt:
            try:
                question = prompt.text.strip()
                if prompt.audio:
                    with st.spinner("Listening..."):
                        question = f"{question} {transcribe(prompt.audio)}".strip()
                photo = prompt.files[0] if prompt.files else None
                if photo and not question:
                    question = "Tell me what this food is and give me its recipe."
                if question:
                    with st.chat_message("user"):
                        if photo:
                            st.image(photo, width=260)
                        st.write(question)
                    contents = [types.Content(role="user" if role == "user" else "model",
                                              parts=[types.Part.from_text(text=message)])
                                for role, message in history[-10:] + [("user", question)]]
                    if photo:
                        contents[-1].parts.append(photo_request(photo)[0])
                    with st.chat_message("assistant"):
                        picture_slot = st.empty()  # the picture appears above the recipe
                        with st.spinner("Thinking..."):
                            reply = generate(
                                contents=contents,
                                config=types.GenerateContentConfig(system_instruction=ASSISTANT),
                                stream=True)
                        answer = st.write_stream(reply)
                        history += [("user", question), ("assistant", answer)]
                        if photo:
                            images[len(history) - 2] = photo.getvalue()
                        with picture_slot.container():
                            picture = None if photo else dish_image(answer)
                            if picture:
                                st.image(picture, width=360)
                                images[len(history) - 1] = picture
            except Exception as error:
                print(error)
                st.error("The assistant is unavailable. Please try again.")

TRAINER = """You are a careful fitness and nutrition coach. Write a balanced one-day diet plan
(breakfast, lunch, dinner, two snacks) with portions and approximate calories and protein, using
affordable South Asian foods, followed by three simple exercise tips. Never suggest crash diets,
fasting, supplements or drugs, or fewer than 1500 kcal a day. Weight change must be gradual.
Say that this is general guidance and not medical advice."""

if page == "AI Trainer":
    st.subheader("🏋️ AI Trainer")
    st.write("Tell us about yourself to get a sample diet plan.")
    with st.form("trainer"):
        left, right = st.columns(2)
        weight = left.number_input("Weight (kg)", 30.0, 250.0, None, 0.5)
        height = right.number_input("Height (cm)", 120.0, 230.0, None, 1.0)
        age = left.number_input("Age", 10, 100, None, 1)
        sex = right.selectbox("Sex", ["Male", "Female"])
        goal = left.selectbox("Goal", ["Stay healthy", "Lose weight gradually", "Gain weight", "Build muscle"])
        activity = right.selectbox("Activity", ["Mostly sitting", "Lightly active", "Very active"])
        avoid = st.text_input("Foods you avoid or are allergic to (optional)")
        medical = st.checkbox("I have a medical condition, an eating disorder, or I am pregnant or breastfeeding")
        create = st.form_submit_button("Create my plan", type="primary")
    if create:
        st.session_state.pop("plan", None)
        if not (weight and height and age):
            st.warning("Please enter your weight, height and age.")
        elif age < 18 or medical:
            st.info("For your safety, please get a diet plan from a doctor or registered dietitian.")
        else:
            bmi = weight / (height / 100) ** 2
            if goal == "Lose weight gradually" and bmi < 20:
                st.info("Weight loss isn't recommended at your height and weight. Please speak to a doctor.")
            else:
                details = (f"Weight {weight} kg, height {height} cm, BMI {bmi:.1f}, age {age}, {sex}. "
                           f"Goal: {goal}. Activity: {activity}. Avoid: {avoid or 'nothing'}.")
                try:
                    with st.spinner("Preparing your plan..."):
                        st.session_state.plan = generate(
                            details, types.GenerateContentConfig(system_instruction=TRAINER)).text
                except Exception as error:
                    print("trainer:", error)
                    st.error("Could not create the plan. Please try again in a minute.")
    if plan := st.session_state.get("plan"):
        st.markdown(plan)
        st.download_button("Download plan", plan, "diet-plan.txt")

if page == "About Us":
    st.subheader("About Us")
    st.write(ABOUT)
    cards([("Our aim", "Make food choices easier to understand"),
           ("How it works", "AI reads your food and estimates nutrition"),
           ("Please note", "Results are estimates, not medical advice")])

if page == "Contact Us":
    st.subheader("Contact Us")
    with st.form("contact", clear_on_submit=True):
        name = st.text_input("Name")
        email = st.text_input("Email")
        message = st.text_area("Message")
        sent = st.form_submit_button("Send message", type="primary")
    if sent:
        if not (name.strip() and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) and message.strip()):
            st.warning("Please enter your name, a valid email and a message.")
        else:
            try:
                send_message(name, email, message)
                st.success("Thank you! Your message has been received.")
            except Exception as error:
                print("contact:", error)
                st.error("Your message could not be sent. Please try again.")

st.markdown('<div class="band"><b>Eat with more awareness</b>Check your next meal in three steps: add it, calculate, adjust the portion.</div>', unsafe_allow_html=True)
st.markdown('<div class="foot">© 2026 Mian Hasnat Tasneem · Calorie Calculator · Results are estimates, not medical advice</div>', unsafe_allow_html=True)
