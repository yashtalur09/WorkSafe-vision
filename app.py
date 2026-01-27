from visionarmor.app import create_app


app = create_app()


if __name__ == "__main__":
    # Single Flask app serves UI + uploads + inference + live stream.
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
