import json
from datetime import date
import re

import streamlit as st
import google.generativeai as genai  # aktualne API Gemini

# ============================================
# KONFIGURACJA API GEMINI
# ============================================

if "GEMINI_API_KEY" not in st.secrets:
    st.error("Brak klucza API. Dodaj go do .streamlit/secrets.toml")
    st.stop()

genai.api_key = st.secrets["GEMINI_API_KEY"]
GEMINI_MODEL_NAME = "gemini-2.5-flash"  # przykład dostępnego modelu

# ============================================
# FUNKCJE
# ============================================

def analyze_meal_with_ai(meal_text: str):
    prompt = f"""
Jesteś asystentem dietetycznym. Użytkownik opisuje po polsku, co zjadł.
Opis posiłku:
\"\"\"{meal_text}\"\"\"

Oszacuj wartość energetyczną, makroskładniki i kilka mikroskładników.
ZWRÓĆ TYLKO CZYSTY JSON w formacie:

{{
  "calories_kcal": 500,
  "protein_g": 20,
  "fat_g": 15,
  "carbs_g": 60,
  "micros": {{
    "fiber_g": 8,
    "vitamin_c_mg": 40,
    "iron_mg": 3,
    "calcium_mg": 150,
    "sodium_mg": 500
  }}
}}

- Wartości numeryczne (int lub float)
- Jeśli czegoś nie da się oszacować, użyj 0
- NIE dodawaj tekstu przed ani po JSON
"""

    try:
        model = genai.GenerativeModel(GEMINI_MODEL_NAME)
        response = model.generate_content(prompt)
        raw_text = response.text.strip()

        # DEBUG – sprawdź co przychodzi z API
        st.write("DEBUG – surowa odpowiedź od Gemini:", raw_text)

        if not raw_text:
            st.error("Otrzymano pustą odpowiedź od modelu Gemini.")
            return None

        # USUNIĘCIE znaczników Markdown ```json … ```
        raw_text_clean = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.MULTILINE).strip()

        # parsowanie JSON
        data = json.loads(raw_text_clean)

        result = {
            "calories_kcal": float(data.get("calories_kcal", 0)),
            "protein_g": float(data.get("protein_g", 0)),
            "fat_g": float(data.get("fat_g", 0)),
            "carbs_g": float(data.get("carbs_g", 0)),
            "micros": {},
        }

        micros = data.get("micros", {}) or {}
        for key in ["fiber_g", "vitamin_c_mg", "iron_mg", "calcium_mg", "sodium_mg"]:
            result["micros"][key] = float(micros.get(key, 0))

        return result

    except json.JSONDecodeError:
        st.error("Otrzymano odpowiedź, która nie jest poprawnym JSON-em.")
        return None
    except Exception as e:
        st.error(f"Nie udało się przeanalizować posiłku: {e}")
        return None


def init_session_state():
    """Ustawia domyślne wartości w stanie aplikacji (jeśli jeszcze ich nie ma)."""
    if "meals" not in st.session_state:
        st.session_state.meals = []

    if "targets" not in st.session_state:
        st.session_state.targets = {
            "calories_kcal": 2200.0,
            "protein_g": 120.0,
            "fat_g": 70.0,
            "carbs_g": 250.0,
            "micros": {
                "fiber_g": 25.0,
                "vitamin_c_mg": 80.0,
                "iron_mg": 10.0,
                "calcium_mg": 1000.0,
                "sodium_mg": 2000.0,
            },
        }


def sum_meals(meals):
    totals = {
        "calories_kcal": 0.0,
        "protein_g": 0.0,
        "fat_g": 0.0,
        "carbs_g": 0.0,
        "micros": {},
    }

    for meal in meals:
        totals["calories_kcal"] += meal.get("calories_kcal", 0.0)
        totals["protein_g"] += meal.get("protein_g", 0.0)
        totals["fat_g"] += meal.get("fat_g", 0.0)
        totals["carbs_g"] += meal.get("carbs_g", 0.0)
        for m_name, m_val in meal.get("micros", {}).items():
            totals["micros"][m_name] = totals["micros"].get(m_name, 0.0) + float(m_val)

    return totals

# ============================================
# GŁÓWNA APLIKACJA STREAMLIT
# ============================================

def main():
    st.set_page_config(page_title="AI Licznik Kalorii", page_icon="🍎", layout="centered")
    init_session_state()
    targets = st.session_state.targets

    # SIDEBAR
    st.sidebar.title("⚙️ Ustawienia dziennych celów")
    st.sidebar.subheader("Makroskładniki")
    targets["calories_kcal"] = st.sidebar.number_input("Kalorie [kcal]", 0.0, 10000.0, targets["calories_kcal"], step=50.0)
    targets["protein_g"] = st.sidebar.number_input("Białko [g]", 0.0, 500.0, targets["protein_g"], step=5.0)
    targets["fat_g"] = st.sidebar.number_input("Tłuszcz [g]", 0.0, 500.0, targets["fat_g"], step=5.0)
    targets["carbs_g"] = st.sidebar.number_input("Węglowodany [g]", 0.0, 1000.0, targets["carbs_g"], step=10.0)

    st.sidebar.subheader("Mikroskładniki")
    micro_targets = targets["micros"]
    micro_targets["fiber_g"] = st.sidebar.number_input("Błonnik [g]", 0.0, 100.0, micro_targets["fiber_g"], step=1.0)
    micro_targets["vitamin_c_mg"] = st.sidebar.number_input("Witamina C [mg]", 0.0, 2000.0, micro_targets["vitamin_c_mg"], step=10.0)
    micro_targets["iron_mg"] = st.sidebar.number_input("Żelazo [mg]", 0.0, 100.0, micro_targets["iron_mg"], step=1.0)
    micro_targets["calcium_mg"] = st.sidebar.number_input("Wapń [mg]", 0.0, 3000.0, micro_targets["calcium_mg"], step=50.0)
    micro_targets["sodium_mg"] = st.sidebar.number_input("Sód [mg]", 0.0, 6000.0, micro_targets["sodium_mg"], step=50.0)

    st.sidebar.markdown("---")
    if st.sidebar.button("Wyzeruj dzisiejsze posiłki"):
        st.session_state.meals = []

    st.sidebar.caption("Ta aplikacja jest prostym MVP i nie zastępuje porady dietetyka.")

    # GŁÓWNA CZĘŚĆ
    st.title("🍎 AI Licznik Kalorii")
    st.write("Wpisz, co zjadłeś, a AI spróbuje oszacować kalorie, makro i mikroskładniki.")
    st.subheader(f"Dzisiejsza data: {date.today().strftime('%Y-%m-%d')}")

    # pole tekstowe – lokalna zmienna
    meal_text = st.text_area(
        "Co zjadłeś?", 
        placeholder="Np. 'dwie kanapki z serem, jabłko i kawa'", 
        height=120
    )

    if st.button("Dodaj posiłek i policz makro"):
        if not meal_text.strip():
            st.warning("Najpierw wpisz opis posiłku.")
        else:
            with st.spinner("Analizuję posiłek z pomocą AI..."):
                result = analyze_meal_with_ai(meal_text.strip())

            if result is not None:
                st.session_state.meals.append({
                    "description": meal_text.strip(),
                    "calories_kcal": result["calories_kcal"],
                    "protein_g": result["protein_g"],
                    "fat_g": result["fat_g"],
                    "carbs_g": result["carbs_g"],
                    "micros": result["micros"],
                })
                st.success("Posiłek dodany!")
                # bezpieczne czyszczenie pola
                meal_text = ""

    # PODSUMOWANIE DNIA
    meals = st.session_state.meals
    if meals:
        totals = sum_meals(meals)
        st.markdown("---")
        st.subheader("📊 Podsumowanie dnia – makroskładniki")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Kalorie [kcal]", f"{totals['calories_kcal']:.0f}", f"pozostało {max(targets['calories_kcal'] - totals['calories_kcal'], 0):.0f}")
        with col2:
            st.metric("Białko [g]", f"{totals['protein_g']:.1f}", f"pozostało {max(targets['protein_g'] - totals['protein_g'], 0):.1f}")
        with col3:
            st.metric("Tłuszcz [g]", f"{totals['fat_g']:.1f}", f"pozostało {max(targets['fat_g'] - totals['fat_g'], 0):.1f}")
        with col4:
            st.metric("Węglowodany [g]", f"{totals['carbs_g']:.1f}", f"pozostało {max(targets['carbs_g'] - totals['carbs_g'], 0):.1f}")

        st.subheader("🧬 Podsumowanie dnia – mikroskładniki")
        micro_totals = totals["micros"]
        for name, goal in micro_targets.items():
            consumed = micro_totals.get(name, 0.0)
            remaining = max(goal - consumed, 0.0)
            display_names = {
                "fiber_g": "Błonnik [g]",
                "vitamin_c_mg": "Witamina C [mg]",
                "iron_mg": "Żelazo [mg]",
                "calcium_mg": "Wapń [mg]",
                "sodium_mg": "Sód [mg]",
            }
            label = display_names.get(name, name)
            st.progress(min(consumed / goal, 1.0) if goal > 0 else 0.0, text=label)
            st.caption(f"{label}: zjedzone {consumed:.1f} / cel {goal:.1f}, pozostało {remaining:.1f}")

        st.markdown("---")
        st.subheader("📋 Dzisiejsze posiłki")
        for i, meal in enumerate(meals, start=1):
            with st.expander(f"Posiłek {i}: {meal['description']}"):
                st.write(f"**Kalorie:** {meal['calories_kcal']:.0f} kcal\n**Białko:** {meal['protein_g']:.1f} g\n**Tłuszcz:** {meal['fat_g']:.1f} g\n**Węglowodany:** {meal['carbs_g']:.1f} g")
                if meal["micros"]:
                    st.write("**Mikroskładniki (szacunkowo):**")
                    st.json(meal["micros"])
    else:
        st.info("Nie dodałeś jeszcze żadnego posiłku dzisiaj.")


# ============================================
# START APLIKACJI
# ============================================
if __name__ == "__main__":
    main()
