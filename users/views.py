from django.shortcuts import render, redirect
from .models import RegisteredUser
from django.core.files.storage import FileSystemStorage

def register_view(request):
    msg = ''
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        mobile = request.POST.get('mobile')
        password = request.POST.get('password')
        image = request.FILES.get('image')

        # Basic validation
        if not (name and email and mobile and password and image):
            msg = "All fields are required."
        else:
            # Save image manually
            fs = FileSystemStorage()
            filename = fs.save(image.name, image)
            img_url = fs.url(filename)

            # Save user with is_active=False
            RegisteredUser.objects.create(
                name=name,
                email=email,
                mobile=mobile,
                password=password,
                image=filename,
                is_active=False
            )
            msg = "Registered successfully! Wait for admin approval."

    return render(request, 'register.html', {'msg': msg})

from django.utils import timezone

from django.utils import timezone
import pytz

def user_login(request):
    msg = ''
    if request.method == 'POST':
        name = request.POST.get('name')
        password = request.POST.get('password')

        try:
            user = RegisteredUser.objects.get(name=name, password=password)
            if user.is_active:
                # Convert current time to IST
                ist = pytz.timezone('Asia/Kolkata')
                local_time = timezone.now().astimezone(ist)

                # Save user info in session
                request.session['user_id'] = user.id
                request.session['user_name'] = user.name
                request.session['user_image'] = user.image.url  # image URL
                request.session['login_time'] = local_time.strftime('%I:%M:%S %p')

                return redirect('user_homepage')
            else:
                msg = "Your account is not activated yet."
        except RegisteredUser.DoesNotExist:
            msg = "Invalid credentials."

    return render(request, 'user_login.html', {'msg': msg})

def admin_login(request):
    msg = ''
    if request.method == 'POST':
        name = request.POST.get('name')
        password = request.POST.get('password')

        if name == 'admin' and password == 'admin':
            return redirect('admin_home')
        else:
            msg = "Invalid admin credentials."

    return render(request, 'admin_login.html', {'msg': msg})

def admin_home(request):
    return render(request, 'admin_home.html')
    
def admin_dashboard(request):
    users = RegisteredUser.objects.all()
    return render(request, 'admin_dashboard.html', {'users': users})

def activate_user(request, user_id):
    user = RegisteredUser.objects.get(id=user_id)
    user.is_active = True
    user.save()
    return redirect('admin_dashboard')

def deactivate_user(request, user_id):
    user = RegisteredUser.objects.get(id=user_id)
    user.is_active = False
    user.save()
    return redirect('admin_dashboard')

def delete_user(request, user_id):
    user = RegisteredUser.objects.get(id=user_id)
    user.delete()
    return redirect('admin_dashboard')



def home(request):
    return render(request, 'home.html')

def user_homepage(request):
    if 'user_id' not in request.session:
        # User not logged in, redirect to login page
        return redirect('user_login')

    user_name = request.session.get('user_name')
    user_image = request.session.get('user_image')
    login_time = request.session.get('login_time')

    context = {
        'user_name': user_name,
        'user_image': user_image,
        'login_time': login_time,
    }
    return render(request, 'users/user_homepage.html', context)

def user_logout(request):
    request.session.flush()  # Clears all session data
    return redirect('user_login')



import random
from django.shortcuts import render, redirect
from django.core.mail import send_mail
from django.contrib import messages
from .models import RegisteredUser

otp_storage = {}  # Temporary dictionary to store OTPs

def send_otp(email):
    otp = random.randint(100000, 999999)  # Generate a 6-digit OTP
    otp_storage[email] = otp

    subject = "Password Reset OTP"
    message = f"Your OTP for password reset is: {otp}"
    from_email = "karthikgutti44@gmail.com"  # Change this to your email
    send_mail(subject, message, from_email, [email])

    return otp

def forgot_password(request):
    if request.method == "POST":
        email = request.POST.get("email")

        if RegisteredUser.objects.filter(email=email).exists():
            send_otp(email)
            request.session["reset_email"] = email  # Store email in session
            return redirect("verify_otp")
        else:
            messages.error(request, "Email not registered!")

    return render(request, "forgot_password.html")

def verify_otp(request):
    if request.method == "POST":
        otp_entered = request.POST.get("otp")
        email = request.session.get("reset_email")

        if otp_storage.get(email) and str(otp_storage[email]) == otp_entered:
            return redirect("reset_password")
        else:
            messages.error(request, "Invalid OTP!")

    return render(request, "verify_otp.html")

def reset_password(request):
    if request.method == "POST":
        new_password = request.POST.get("new_password")
        email = request.session.get("reset_email")

        if RegisteredUser.objects.filter(email=email).exists():
            user = RegisteredUser.objects.get(email=email)
            user.password = new_password  # Updating password
            user.save()
            messages.success(request, "Password reset successful! Please log in.")
            return redirect("user_login")

    return render(request, "reset_password.html")





## ACTUAL PROJECT CODE

from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains import LLMChain
from langchain.prompts import PromptTemplate

# Gemini setup
llm = ChatGoogleGenerativeAI(
    model="gemini-3.1-pro-preview",
    google_api_key=settings.GOOGLE_API_KEY,
    convert_system_message_to_human=True
)

# Classification prompt
email_prompt = PromptTemplate(
    input_variables=["email"],
    template="""
You are a cybersecurity expert. Analyze the following email and classify it strictly as:

- Phishing
- Legitimate

Respond in this exact format:
**Result:** [Phishing or Legitimate]
**Reason:** [One or two line reason why it was classified that way]

Email Content:
{email}
"""
)

email_chain = LLMChain(llm=llm, prompt=email_prompt)


@csrf_exempt
def analyze_email(request):
    if request.method == 'POST':
        email_text = request.POST.get('email', '')
        if not email_text.strip():
            return render(request, 'users/analyze.html', {
                'result': "⚠️ Please enter an email to analyze.",
                'chat_enabled': False
            })

        try:
            response = email_chain.run(email=email_text)

            if "**Result:**" not in response:
                response = "**Result:** Unknown\n**Reason:** Unable to classify."

            # Save to session
            request.session['last_email'] = email_text
            request.session['last_result'] = response

            return render(request, 'users/analyze.html', {
                'result': response,
                'chat_enabled': True
            })

        except Exception as e:
            return render(request, 'users/analyze.html', {
                'result': f"❌ Error during analysis: {str(e)}",
                'chat_enabled': False
            })

    return render(request, 'users/analyze.html')


@csrf_exempt
def chatbot_response(request):
    if request.method == 'POST':
        user_question = request.POST.get('question', '')
        last_email = request.session.get('last_email', '')
        last_result = request.session.get('last_result', '')

        if not last_email or not last_result:
            return render(request, 'users/analyze.html', {
                'result': "⚠️ No email analyzed yet. Analyze an email first.",
                'chat_enabled': False
            })

        prompt = f"""
You are an AI cybersecurity assistant. Based on the following email and its classification result, answer the user's question.

Email:
{last_email}

Classification Result:
{last_result}

User Question:
{user_question}

Answer:
"""

        try:
            response = llm.invoke(prompt)
            return render(request, 'users/analyze.html', {
                'result': last_result,
                'chat_enabled': True,
                'chat_response': response.content
            })
        except Exception as e:
            return render(request, 'users/analyze.html', {
                'result': last_result,
                'chat_enabled': True,
                'chat_response': f"❌ Error: {str(e)}"
            })

    return render(request, 'users/analyze.html')


#### QR detection and analysis

import os
import cv2 # pyright: ignore[reportMissingImports]
from django.conf import settings
from django.shortcuts import render
from django.core.files.storage import FileSystemStorage

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser


os.environ["GOOGLE_API_KEY"] = "AIzaSyDKrjHbYu0x2Y_HfXHDlpK3e35wlj9uXv0"  # <-- Replace this with your key

# 📌 Function to decode QR using OpenCV
def decode_qr_opencv(image_path):
    img = cv2.imread(image_path)
    detector = cv2.QRCodeDetector()
    data, _, _ = detector.detectAndDecode(img)
    return data

# 📌 LangChain + Gemini-based URL classification
def classify_url_with_langchain(url):
    llm = ChatGoogleGenerativeAI(model="gemini-3.1-pro-preview", temperature=0)
    
    template = """You are a cybersecurity expert.
    Classify the following URL as:
    - Safe
    - Phishing
    - Malicious

    URL: {url}

    Only reply with one of: Safe / Phishing / Malicious and a short reason.
    """
    prompt = PromptTemplate.from_template(template)
    chain = prompt | llm | StrOutputParser()

    result = chain.invoke({"url": url})
    return result

# 📌 Main QR scan view
def qr_scan_view(request):
    if request.method == 'POST' and request.FILES['qr_image']:
        img = request.FILES['qr_image']
        fs = FileSystemStorage()
        filename = fs.save(img.name, img)
        uploaded_file_path = fs.path(filename)

        # Step 1: Decode QR
        decoded_url = decode_qr_opencv(uploaded_file_path)

        # Step 2: Classify via Gemini + LangChain
        if decoded_url:
            classification = classify_url_with_langchain(decoded_url)
        else:
            classification = "❌ QR Code not detected."

        return render(request, 'users/qr_result.html', {
            'qr_data': decoded_url,
            'classification': classification
        })

    return render(request, 'users/qr_form.html')
