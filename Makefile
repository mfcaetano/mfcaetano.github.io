XML ?= /home/mfcaetano/dados/4932411097202754.xml

.PHONY: import sigaa photos dev build check preview serve deploy

import:
	python3 scripts/import_lattes.py --xml $(XML)

sigaa:
	python3 scripts/import_sigaa.py --fetch

photos:
	node scripts/prepare_photo.mjs

dev:
	npm run dev

build:
	npm run build

check:
	npm run check

preview:
	npm run preview

serve:
	node scripts/serve.mjs --root dist --port 4321

deploy:
	git push origin main
