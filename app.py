# app.py
from flask import Flask, request, jsonify, render_template
import os

from query_engine import top_m_crops_by_state, compare_average_rainfall, district_extremes_for_crop, production_trend_and_correlation

app = Flask(__name__)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/ask", methods=["POST"])
def ask():
    """
    Simple router for natural language queries.
    For now we attempt a very small rule-based parse:
    - If query contains 'top' and 'crop' and a state name -> call top_m_crops_by_state
    - If query contains 'compare' and 'rain' or 'rainfall' -> call compare_average_rainfall
    - If query contains 'district' and 'highest' or 'lowest' -> call district_extremes_for_crop
    - If query contains 'trend' or 'correl' -> call production_trend_and_correlation
    This is a simple shim; you can replace with an actual NLP parser later.
    """
    data = request.get_json() or {}
    q = data.get("query", "")
    ql = q.lower()

    # Very simple rules:
    if "top" in ql and "crop" in ql:
        # try to extract state name (fallback: expect "in <State>")
        if " in " in ql:
            state = ql.split(" in ")[1].strip().split()[0:3]  # grab up to 3 tokens
            state = " ".join(state)
        else:
            state = ql
        res, prov = top_m_crops_by_state(state, M=5)
        return jsonify({"answer": res, "provenance": prov})

    if ("compare" in ql and ("rain" in ql or "rainfall" in ql)) or ("average rain" in ql):
        # expect two states e.g., "compare rainfall in stateA and stateB for 2010-2019"
        tokens = ql.replace(",", " ").split()
        if " and " in ql:
            parts = ql.split(" and ")
            # naive extraction
            sa = parts[0].split()[-1]
            sb = parts[1].split()[0]
        else:
            sa, sb = ql.split()[-2], ql.split()[-1]
        # optional N years or year range detection
        # for now call compare_average_rainfall with basic args
        res, prov = compare_average_rainfall(sa, sb)
        return jsonify({"answer": res, "provenance": prov})

    if "district" in ql and ("highest" in ql or "lowest" in ql or "max" in ql or "min" in ql):
        # naive parse - expects: "district with highest production of <crop> in <StateX> and lowest in <StateY>"
        # fallback: return error if parsing fails
        # Very fragile — for robust behavior replace with NLP slot-filling
        try:
            # crude extraction
            parts = ql.split(" of ")
            crop = parts[1].split(" in ")[0]
            states = ql.split(" in ")[1]
            if " and " in states:
                sx, sy = [s.strip() for s in states.split(" and ")[:2]]
            else:
                sx = sy = states.strip()
            res, prov = district_extremes_for_crop(sx, sy, crop)
            return jsonify({"answer": res, "provenance": prov})
        except Exception as e:
            return jsonify({"error": "Could not parse district extreme query", "detail": str(e)}), 400

    if "trend" in ql or "correl" in ql or "correlation" in ql:
        # expect: "trend of <crop> in <state> from 2010 to 2020"
        # naive parsing:
        try:
            # attempt to get crop and state
            if " of " in ql and " in " in ql:
                crop = ql.split(" of ")[1].split(" in ")[0]
                state = ql.split(" in ")[1].split()[0:3]
                state = " ".join(state)
                res, prov = production_trend_and_correlation(state, crop)
                return jsonify({"answer": res, "provenance": prov})
        except Exception as e:
            return jsonify({"error": "Could not parse trend query", "detail": str(e)}), 400

    return jsonify({"answer": "Sorry, I cannot answer that question yet. Try: 'Top crop in Maharashtra' or 'Compare rainfall in Tamil Nadu and Andhra Pradesh'"})


# Direct demo endpoints (bypass NL router)
@app.route("/demo/top_crops", methods=["GET"])
def demo_top_crops():
    state = request.args.get("state", "Maharashtra")
    m = int(request.args.get("m", 5))
    res, prov = top_m_crops_by_state(state, M=m)
    return jsonify({"result": res, "provenance": prov})

@app.route("/demo/compare_rain", methods=["GET"])
def demo_compare_rain():
    a = request.args.get("a", "Tamil Nadu")
    b = request.args.get("b", "Andhra Pradesh")
    res, prov = compare_average_rainfall(a, b)
    return jsonify({"result": res, "provenance": prov})

@app.route("/demo/district_extremes", methods=["GET"])
def demo_district_extremes():
    sx = request.args.get("sx", "Punjab")
    sy = request.args.get("sy", "Haryana")
    crop = request.args.get("crop", "Wheat")
    res, prov = district_extremes_for_crop(sx, sy, crop)
    return jsonify({"result": res, "provenance": prov})

@app.route("/demo/trend_corr", methods=["GET"])
def demo_trend_corr():
    state = request.args.get("state", "Maharashtra")
    crop = request.args.get("crop", "Sugarcane")
    res, prov = production_trend_and_correlation(state, crop)
    return jsonify({"result": res, "provenance": prov})


if __name__ == "__main__":
    # ensure FLASK_ENV variable or pass debug True as needed
    app.run(host="0.0.0.0", port=5000, debug=True)
