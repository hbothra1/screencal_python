.PHONY: build run test clean app dmg

build:
	python3 -m pip install --upgrade pip
	python3 -m pip install -r requirements.txt

run:
	@if [ "$(GOOGLE_CAL)" = "1" ]; then \
		if [ "$(STUB)" = "noevent" ]; then \
			USE_GOOGLE_CALENDAR=1 USE_STUB_NOEVENT=1 python3 -m src.app; \
		elif [ "$(STUB)" = "1" ]; then \
			USE_GOOGLE_CALENDAR=1 USE_STUB=1 python3 -m src.app; \
		else \
			USE_GOOGLE_CALENDAR=1 python3 -m src.app; \
		fi; \
	elif [ "$(STUB)" = "noevent" ]; then \
		USE_STUB_NOEVENT=1 python3 -m src.app; \
	elif [ "$(STUB)" = "1" ]; then \
		USE_STUB=1 python3 -m src.app; \
	else \
		python3 -m src.app; \
	fi

test:
	python3 -m pytest tests/ -v

app:
	python3 setup.py py2app

dmg:
	@./build_dmg.sh $${NAME:-ScreenCal_1}

clean:
	find . -type d -name __pycache__ -exec rm -r {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name ".DS_Store" -delete 2>/dev/null || true

