from flask import Flask, render_template, jsonify

app = Flask(__name__)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/health")
def health():
    return jsonify({"status": "ok", "app": "SemAtraso"}), 200

@app.route("/api/resumo")
def resumo():
    return jsonify({
        "voos_analisados": 12500,
        "onibus_analisados": 8300,
        "atrasos_detectados": 2140,
        "principal_motivo": "Clima e logística"
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)