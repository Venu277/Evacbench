.PHONY: install test demo full eval docker
install:
	pip install -e .
test:
	python -m unittest discover -s tests -v
demo:            # ~10 s: generate -> validate PNGs -> mutation test -> stats
	python -m evacbench demo --out data/demo
full:            # 96 images / 384 tasks over the 32-cell factorial grid
	python -m evacbench generate --out data/full --per-cell 3 --seed 0
	python -m evacbench validate --data data/full
	python -m evacbench mutate --data data/full --n 60
	python -m evacbench stats --data data/full
eval:            # usage: make eval MODEL=anthropic:<model-name>
	python -m evacbench evaluate --data data/full --model $(MODEL) --conditions image,blank,shuffled
	python -m evacbench analyze --data data/full
docker:
	docker build -t evacbench . && docker run --rm evacbench
