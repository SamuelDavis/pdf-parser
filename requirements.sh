#!/bin/bash
set -e

if [ ! -d "$PWD/.venv/bin" ]; then
	python3 -m venv .venv
fi

source $PWD/.venv/bin/activate

if ! command -v deactivate >/dev/null 2>&1; then
  echo "Error: 'deactivate' command not found." >&2
  exit 1
fi

if [ "$1" == "uninstall" ]; then
	pip freeze > requirements.txt
	pip uninstall --yes --requirement requirements.txt
elif [ "$1" == "" ]; then
	pip install pdfminer.six
else
	echo "unknown option '$1'"
	exit 1
fi

