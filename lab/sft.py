import json
from bisect import bisect_left
from copy import deepcopy


def adapt(sample):
    messages = deepcopy(sample["messages"])
    for i, message in enumerate(messages):
        if "tool_calls" not in message:
            continue
        (call,) = message["tool_calls"]
        function = call["function"]
        function["arguments"] = json.loads(function["arguments"])
        response = messages[i + 1]
        if response["role"] != "tool" or response["tool_call_id"] != call["id"]:
            raise ValueError("Mismatched tool response")
        response["name"] = function["name"]
    return messages


def check_answer(message, text):
    if "tool_calls" not in message:
        if message["content"] not in text:
            raise ValueError("Chat template dropped the final answer")
        return
    try:
        call, _ = json.JSONDecoder().raw_decode(text, text.index("{"))
    except ValueError as exc:
        raise ValueError("Chat template must emit JSON tool calls") from exc
    if call != message["tool_calls"][0]["function"]:
        raise ValueError("Chat template changed a tool call")


def render(tokenizer, sample):
    messages = adapt(sample)
    tools = sample["tools"]
    contents = json.dumps(messages, ensure_ascii=False)
    if any(token in contents for token in tokenizer.all_special_tokens if token):
        raise ValueError("Input contains a tokenizer special token")

    def format_prefix(count, prompt):
        return tokenizer.apply_chat_template(
            messages[:count], tools=tools, tokenize=False, add_generation_prompt=prompt
        )

    text = format_prefix(len(messages), False)
    spans = []
    previous = 0
    for i, message in enumerate(messages):
        if message["role"] != "assistant":
            continue
        prompt = format_prefix(i, True)
        answer = format_prefix(i + 1, False)
        if (
            not text.startswith(answer)
            or not answer.startswith(prompt)
            or previous >= len(prompt)
        ):
            raise ValueError("Chat template changes the conversation prefix")
        context = prompt[previous:]
        if i == 1 and any(t["function"]["description"] not in context for t in tools):
            raise ValueError("Chat template omitted tool definitions")
        if messages[i - 1]["content"] not in context:
            raise ValueError("Chat template changed a prompt or tool response")
        suffix = answer[len(prompt) :].rstrip()
        if (
            not suffix.endswith(tokenizer.eos_token)
            or suffix.count(tokenizer.eos_token) != 1
        ):
            raise ValueError("Chat template must end each answer with one EOS token")
        check_answer(message, suffix.removesuffix(tokenizer.eos_token))
        spans.append((len(prompt), len(prompt) + len(suffix)))
        previous = len(answer)
    if not spans or previous != len(text):
        raise ValueError(
            "Expected a complete conversation ending with an assistant answer"
        )
    return text, spans


def encode_sample(tokenizer, sample):
    text, spans = render(tokenizer, sample)
    data = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
    offsets = data["offset_mapping"]
    starts = [a for a, _ in offsets]
    ids = data["input_ids"]
    labels = [-100] * len(ids)
    for start, end in spans:
        left = bisect_left(starts, start)
        right = bisect_left(starts, end)
        if (
            left == right
            or offsets[left][0] != start
            or offsets[right - 1][1] != end
            or (left and offsets[left - 1][1] > start)
            or ids[right - 1] != tokenizer.eos_token_id
        ):
            raise ValueError("Tokenizer does not preserve the answer boundary")
        labels[left:right] = ids[left:right]
    return {"input_ids": ids, "labels": labels}
