# Python SFT dataset pipeline (for Qwen2.5-3B-Instruct)

generate.py -> verify.py -> finalize.py
(OpenAI teacher)  (executes all code)  (dedup + decontaminate + split)

## 0. Setup
    pip install -r requirements.txt
    export OPENAI_API_KEY=sk-...

## 1. Look before you spend
    python generate.py --dry-run --num-examples 40000

Shows the topic/task/difficulty mix (271 topics x 12 task types x 3 levels, plus persona/domain/angle/style
randomization) and one full teacher prompt.

## 2. Pilot (about 200 examples, a few dollars at most)
    python generate.py --num-examples 200 --out raw_pilot.jsonl
    python verify.py --inp raw_pilot.jsonl --out ver_pilot.jsonl --rejected rej_pilot.jsonl

READ 30 of the kept examples by hand, and skim rej_pilot.jsonl. Check:
- pass rate (expect roughly 55-75%; below 40% means tune prompts or use a stronger model)
- answers are correct, concise, and not repetitive in style
- variety of problems (not all "inventory" or "library system")

## 3. Full generation
You want ~50k AFTER verification and dedup. With a ~65% pass rate and ~8% dedup loss, generate ~85k raw:
    python generate.py --num-examples 85000 --out raw.jsonl --concurrency 16
It is resumable: if it crashes or you hit rate limits, rerun the same command.

Model choice: --model gpt-4.1 is a good quality/price default. Newer/stronger models are better if you can afford them;
check current names and prices on OpenAI's pricing page. Cheaper trick: --model gpt-4.1-mini --model-hard gpt-4.1
(uses the strong model only for 'advanced' jobs). If a reasoning model rejects temperature, add --temperature -1.

Rough cost: ~21k calls x ~4k output tokens = ~85M output tokens. Multiply by the model's output price.
The Batch API is half price if you can wait up to 24h (ask me and I'll add a batch mode).

## 4. Verify (IMPORTANT: this runs LLM-written code)
Run it in a container with no network:
    docker run --rm --network none -v "$PWD":/w -w /w python:3.12-slim bash -c \
      "pip install -q numpy pandas && python verify.py --inp raw.jsonl --out verified.jsonl --rejected rejected.jsonl"
(The numpy/pip install needs network; build an image with them once, then use --network none.)

## 5. Finalize
    python finalize.py --inp verified.jsonl --outdir final --eval-size 500 --decontaminate
Output: final/train_clean.jsonl (messages only) for your trainer, final/eval_clean.jsonl for your hold-out.

## What "verified" means here
- solution_code + hidden tests run cleanly, and solution_code appears verbatim in the answer
- debug_fix: buggy code really fails the tests; refactor/optimize: original passes, so behavior is preserved
- predict_output: the claimed output equals the real output, stable across hash seeds
- every other python block in the answer parses
Not verified: prose accuracy, Java/SQL snippets in cross_language answers. Spot-check those.

## Next
Benchmark base Qwen2.5-3B-Instruct on HumanEval/MBPP BEFORE training, so you can measure the gain.
