.PHONY: check build
check:
	sh -n loader/init && sh -n loader/install
	python3 -c "from pathlib import Path; [compile(p.read_bytes(),str(p),'exec') for p in [Path('loader/art.py'),*Path('scripts').glob('*.py')]]"
build: check
	mkdir -p work out
	bash scripts/boot-ui.sh
