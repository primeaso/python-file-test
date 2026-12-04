from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route("/")
def home():
    return "Python Test Server is Online!"

@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file"}), 400

    file = request.files["file"]

    if file.filename != "cockies.txt":
        return jsonify({"error": "Invalid filename"}), 400

    content = file.read().decode("utf-8")

    print("\n========== NEW TEST FILE ==========")
    print("Filename:", file.filename)
    print("Content:")
    print(content)
    print("===================================")

    return jsonify({
        "status": "success",
        "filename": file.filename,
        "content": content
    })

if __name__ == "__main__":
    app.run()
