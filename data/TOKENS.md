# Keep whole conversations

Choose a [training archive](../README.md#development-traces) and the tokenizer for the model you plan to train. A file edit, its failing tests and the final fix belong together. This converter measures the whole conversation with the tool definitions and your chat template. If a conversation exceeds the limit, the converter saves it intact under `overflow/`.

## Prepare one archive

Install [uv](https://docs.astral.sh/uv/) for this optional task. From a trusted checkout, point `--tokenizer` to an existing local directory with the tokenizer, configuration and chat template. The command loads no model weights. It disables remote code and asks Transformers to use local files only. The first run of uv may download its Python dependencies.

```sh
mise run tokens -- compact.zip --tokenizer ./tokenizer --limit 8192 --output prepared.zip
```

Replace `compact.zip` with your archive's name. Choose a new output file. For a Python environment with Transformers, tokenizers and Jinja installed, replace `mise run tokens --` with `python3 -m lab.tokens`.

## Load the result

- Use `train.jsonl` for updates, `validation.jsonl` for model selection and `test.jsonl` for the final measurement. Each line contains integer arrays called `input_ids` and `labels`.
- Pass the labels to a causal language model without shifting them yourself if your trainer shifts internally. Preserve the existing `-100` mask when batching. Pad new label positions with `-100` and build an attention mask for the padding. A collator that recreates labels from input IDs would train on tool responses.
- Keep the matching files under `overflow/` for longer contexts. Every source row has a single destination. Compare results on the same held-out rows if you change the context limit.
- Use `index.jsonl` to locate the source line and Git commits for any example. All line numbers start at one. The manifest includes per-file counts of examples, input tokens and supervised tokens, plus digests of the source manifest, tokenizer, template and generated files.

Inspect a decoded row before training. Only the assistant's calls, final answer and their end tokens should contribute to the loss. The template supplies its own role markers and may insert a default system message. Use the same template when you serve the model.

## Template requirements

The converter parses the recorded JSON argument strings into objects and pairs each response with its function name. It uses [the tokenizer's tool interface](https://huggingface.co/docs/transformers/chat_extras). It renders the full conversation, then checks each generation prompt and completed assistant turn against that exact text. Token offsets determine where supervision starts and stops.

This requires a fast tokenizer, stable prefixes, tool descriptions, unmodified prompts and observations, one JSON call containing the original name and arguments per tool turn, and a single end token per answer. A template that drops arguments or moves a role boundary inside a token fails the conversion. An input containing tokenizer control tokens also stops the build. These checks cover the format used here. Templates with different tool syntax need a matching adapter.

## Reproduce the reference measurement

For a concrete example, use the [Qwen2.5-Coder-7B-Instruct tokenizer at this revision](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/tree/c03e6d358207e414f1eca0bb1891e29f1db0e242). Save `config.json`, `tokenizer.json` and `tokenizer_config.json` in the same folder. The mise task pins the Python packages used for this check.

On the [1,874-task compact archive](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/traces-0008/blood-sft-1874-compact.zip), the 1,730 training examples contain 12,335,752 input tokens and 4,352,488 supervised tokens.

| Context limit | Training examples that fit | Saved in overflow |
| ---: | ---: | ---: |
| 8,192 | 1,191 | 539 |
| 16,384 | 1,691 | 39 |
| 32,768 | 1,727 | 3 |

[Download the result at 32,768 tokens](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/traces-0008/blood-qwen25-coder-1874.zip). The longest training example needs 46,657 tokens. These counts depend on the tokenizer and template. They do not predict model performance.
