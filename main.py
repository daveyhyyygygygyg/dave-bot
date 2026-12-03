from flask import Flask, request, jsonify
import os

app = Flask(__name__)

@app.route("/")
def home():
return """
<h1>Dave is Online!</h1>
<p>Ask Dave anything:</p>
<input id="q" placeholder="Type here..." style="width:300px;padding:10px">
<button onclick="ask()" style="padding:10px">Ask Dave</button>
<p id="a"></p>
<script>
async function ask(){
let q = document.getElementById('q').value;
let res = await fetch('/ask?q=' + q);
let data = await res.json();
document.getElementById('a').innerText = data.answer;
}
</script>
"""

@app.route("/ask")
def ask():
q = request.args.get("q", "").lower()
if "hello" in q or "hi" in q:
answer = "Hello! I'm Dave, how can I help you?"
elif "who are you" in q:
answer = "I'm Dave, your AI assistant built by you!"
else:
answer = "You said: " + q + " - Dave heard you!"
return jsonify({"answer": answer})

if __name__ == "__main__":
port = int(os.environ.get("PORT", 5000))
app.run(host="0.0.0.0", port=port)
