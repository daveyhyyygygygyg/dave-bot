from flask import Flask, request, jsonify
import os
app = Flask(__name__)
@app.route("/")
def home():
....return "Dave is Online! Go to /ask?q=hello"
@app.route("/ask")
def ask():
q = request.args.get("q", "")
return jsonify({"answer": "You said: " + q})
if __name__ == "__main__":
port = int(os.environ.get("PORT", 5000))
app.run(host="0.0.0.0", port=port)
