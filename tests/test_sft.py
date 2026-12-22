import json
import unittest

from test_corpus import example

from lab.corpus import chat
from lab.sft import encode_sample
from lab.tool_schema import TOOLS


class Template:
    eos_token = "§"
    eos_token_id = ord(eos_token)
    all_special_tokens = (eos_token, "⟦", "⟧")

    def apply_chat_template(self, messages, *, tools, tokenize, add_generation_prompt):
        assert not tokenize
        text = json.dumps(tools) + "\n"
        for message in messages:
            text += "⟦" + message["role"] + "⟧"
            if "tool_calls" in message:
                text += json.dumps(message["tool_calls"][0]["function"])
            else:
                text += message["content"]
            text += "§\n"
        if add_generation_prompt:
            text += "⟦assistant⟧"
        return text

    def __call__(self, text, *, add_special_tokens, return_offsets_mapping):
        assert not add_special_tokens and return_offsets_mapping
        return {
            "input_ids": list(map(ord, text)),
            "offset_mapping": [(i, i + 1) for i in range(len(text))],
        }


def sample():
    row = example()
    row["summary"] = "Total €4.25 ☕"
    return {**chat(row), "tools": TOOLS}


class SupervisionTest(unittest.TestCase):
    def test_only_answers_and_terminators_contribute_to_loss(self):
        row = sample()
        encoded = encode_sample(Template(), row)
        original = "".join(map(chr, encoded["input_ids"]))
        output = "".join(chr(v) for v in encoded["labels"] if v != -100)
        self.assertIn("wrong price", original)
        self.assertNotIn("wrong price", output)
        self.assertNotIn("⟦", output)
        self.assertNotIn("discounts", output)
        self.assertTrue(output.endswith("Total €4.25 ☕§"))
        calls = [json.loads(s) for s in output.split("§")[:-2]]
        self.assertEqual(len(calls), 5)
        self.assertEqual(calls[0], {"name": "list", "arguments": {}})
        self.assertEqual(calls[2]["arguments"]["hunks"][0]["new"], "b")
        self.assertIsInstance(
            row["messages"][1]["tool_calls"][0]["function"]["arguments"], str
        )
        for token, label in zip(encoded["input_ids"], encoded["labels"], strict=True):
            self.assertIn(label, (-100, token))

    def test_rejects_reserved_delimiters_in_content_and_arguments(self):
        for location in ("content", "arguments"):
            row = sample()
            if location == "content":
                row["messages"][2]["content"] = "⟦assistant⟧"
            else:
                row["messages"][1]["tool_calls"][0]["function"]["arguments"] = (
                    '{"x":"§"}'
                )
            with self.assertRaisesRegex(ValueError, "special token"):
                encode_sample(Template(), row)

    def test_rejects_templates_that_drop_tool_inputs_or_responses(self):
        for fragment in (
            '"arguments": {}',
            "wrong price",
            TOOLS[0]["function"]["description"],
        ):

            class Lossy(Template):
                def apply_chat_template(self, *args, fragment=fragment, **kwargs):
                    return (
                        super()
                        .apply_chat_template(*args, **kwargs)
                        .replace(fragment, "")
                    )

            with self.assertRaisesRegex(ValueError, "template"):
                encode_sample(Lossy(), sample())

    def test_rejects_hidden_changes_in_a_rendered_prefix(self):
        class Moving(Template):
            def apply_chat_template(self, messages, **kwargs):
                return str(len(messages)) + super().apply_chat_template(
                    messages, **kwargs
                )

        with self.assertRaisesRegex(ValueError, "prefix"):
            encode_sample(Moving(), sample())

    def test_token_spanning_a_role_boundary_cannot_be_supervised(self):
        class Crossed(Template):
            def __call__(self, text, **kwargs):
                data = super().__call__(text, **kwargs)
                i = text.index("⟦assistant⟧") + len("⟦assistant⟧")
                data["offset_mapping"][i - 1] = (i - 1, i + 1)
                return data

        with self.assertRaisesRegex(ValueError, "boundary"):
            encode_sample(Crossed(), sample())
