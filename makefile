.PHONY: all

all:
	python3 tools/fetch_build.py
	python3 -m http.server 8001 --bind 127.0.0.1
