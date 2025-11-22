from django.shortcuts import render
from django.http import JsonResponse
import re
import math

chat_history = []
tutor_mode = False

def home(request):
    return render(request, "bot/index.html")

def safe_eval(expr):
    try:
        return eval(expr, {"__builtins__": None}, {"math": math})
    except Exception:
        raise

def arithmetic_steps(expression):
    expr = expression.replace("^", "**")
    expr = re.sub(r"\s+", "", expr)
    steps = []
    try:
        paren_pattern = r"\([^()]*\)"
        while re.search(paren_pattern, expr):
            part = re.search(paren_pattern, expr).group(0)
            val = str(safe_eval(part))
            steps.append(f"Evaluate {part} -> {val}")
            expr = expr.replace(part, val, 1)
        final = str(safe_eval(expr))
        steps.append(f"Evaluate {expr} -> {final}")
        return final, steps
    except ZeroDivisionError:
        return None, ["Error: division by zero"]
    except Exception:
        return None, ["Unable to evaluate expression safely"]

def parse_linear(equation):
    eq = equation.replace(" ", "").replace("^", "**")
    if "=" not in eq:
        return None
    left, right = eq.split("=", 1)
    def collect_terms(side):
        s = side
        s = s.replace("-", "+-")
        if s.startswith("+-"):
            s = "-" + s[2:]
        parts = [p for p in s.split("+") if p != ""]
        coeff_x = 0.0
        const = 0.0
        for p in parts:
            if "x" in p:
                coef = p.replace("x", "")
                if coef in ("", "+"):
                    coef = "1"
                if coef == "-":
                    coef = "-1"
                try:
                    coeff_x += float(coef)
                except:
                    return None
            else:
                try:
                    const += float(p)
                except:
                    return None
        return coeff_x, const
    left_terms = collect_terms(left)
    right_terms = collect_terms(right)
    if left_terms is None or right_terms is None:
        return None
    a_left, b_left = left_terms
    a_right, b_right = right_terms
    a = a_left - a_right
    b = b_right - b_left
    if a == 0:
        return None
    x_value = b / a
    steps = []
    steps.append(f"Original equation: {equation}")
    steps.append(f"Move terms so that variable terms are on left and constants on right.")
    steps.append(f"Left side: {a_left}*x + {b_left}; Right side: {a_right}*x + {b_right}")
    steps.append(f"Combine variable terms: ({a_left} - {a_right})*x = {b_right} - {b_left}")
    steps.append(f"Simplified: {a}*x = {b}")
    steps.append(f"Divide both sides by {a}: x = {b} / {a}")
    steps.append(f"Solution: x = {x_value}")
    return x_value, steps

def detect_help_request(text):
    t = text.lower()
    triggers = [
        "can you help", "can you help me", "will you help", "help me", "please help",
        "could you help", "i need help"
    ]
    for phrase in triggers:
        if phrase in t:
            return True
    return False

def get_response(request):
    global tutor_mode
    user_message = request.GET.get("message", "").strip()
    if not user_message:
        return JsonResponse({"response": "Please type something."})
    chat_history.append({"user": user_message})
    low = user_message.lower()
    if detect_help_request(user_message):
        tutor_mode = True
        bot_reply = "Yes — I can help you. Tell me what you need help with (math, explanation, or problem)."
        chat_history.append({"bot": bot_reply})
        return JsonResponse({"response": bot_reply, "tutor_mode": tutor_mode, "memory": chat_history[-10:]})
    if any(phrase in low for phrase in ("stop tutoring", "stop tutor", "exit tutor", "end tutoring")):
        tutor_mode = False
        bot_reply = "Tutor mode turned off. I can still chat or solve problems."
        chat_history.append({"bot": bot_reply})
        return JsonResponse({"response": bot_reply, "tutor_mode": tutor_mode, "memory": chat_history[-10:]})
    if re.search(r"solve\s+for\s+[a-zA-Z]", low) or ("=" in user_message and ("x" in user_message.lower() or re.search(r"[a-zA-Z]", user_message))):
        parsed = parse_linear(user_message)
        if parsed is not None:
            x_value, steps = parsed
            bot_reply = f"I solved it. x = {x_value}"
            chat_history.append({"bot": bot_reply})
            return JsonResponse({"response": bot_reply, "steps": steps, "memory": chat_history[-20:]})
        else:
            try:
                val, steps = arithmetic_steps(user_message)
                if val is not None:
                    bot_reply = f"The answer is: {val}"
                    chat_history.append({"bot": bot_reply})
                    return JsonResponse({"response": bot_reply, "steps": steps, "memory": chat_history[-20:]})
            except:
                pass
    ar_match = re.fullmatch(r"[0-9+\-*/(). ^]+", user_message.replace(" ", ""))
    if ar_match:
        val, steps = arithmetic_steps(user_message)
        if val is not None:
            bot_reply = f"The answer is: {val}"
            chat_history.append({"bot": bot_reply})
            return JsonResponse({"response": bot_reply, "steps": steps, "memory": chat_history[-20:]})
    simple_q = {
        "hi": "Hello! I can help with math and explanations. Ask me a problem.",
        "hello": "Hi! Ask me a math problem or say 'can you help me'.",
        "how are you": "I'm ready to help!",
        "what is your name": "I'm your Math Tutor Bot."
    }
    for k, v in simple_q.items():
        if k in low:
            bot_reply = v
            chat_history.append({"bot": bot_reply})
            return JsonResponse({"response": bot_reply, "memory": chat_history[-10:]})
    fallback = "I can solve math problems step-by-step and help explain. Try typing '2+2', '(3+4)*5', or '2x+5=11'."
    chat_history.append({"bot": fallback})
    return JsonResponse({"response": fallback, "memory": chat_history[-10:]})
